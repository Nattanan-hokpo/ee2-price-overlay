"""Does an installed copy bring itself up to date? For the build on GitHub: python tools/check_update.py <new installer> <ISCC.exe>

Builds an old version (0.0.1) that looks for releases on this computer, installs it, lets one update fail half-way (the old version
must be back and open) and one succeed (the new version must be open, with the old settings). Installs for real: not for your own PC."""
import functools, hashlib, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); NAME, OLD, PORT = 'EE2 Price Overlay', '0.0.1', 8123
sys.path.insert(0, os.path.join(ROOT, 'app')); import version
NEW = version.VERSION; setup, iscc = map(os.path.abspath, sys.argv[1:3]); T = tempfile.mkdtemp(prefix='ee2po-'); HOME = os.path.join(T, 'installed', NAME); EXE = os.path.join(HOME, NAME + '.exe'); LOG = os.path.join(HOME, 'logs', 'overlay.log')


def log():
    try: return open(LOG, encoding='utf-8').read()
    except OSError: return ''


def until(what, sec, since=0):
    end = time.time() + sec
    while time.time() < end:
        if what in log()[since:]: print(f'  ok: {what}', flush=True); return True
        time.sleep(1)
    return False


def need(ok, text):
    if not ok: print('FAILED: ' + text, '--- log', log()[-3000:], '--- setup', *(open(p, encoding='utf-8', errors='replace').read()[-4000:] for p in (os.path.join(HOME, 'data', 'update', 'setup.log'), os.path.join(T, 'setup.log')) if os.path.exists(p)), sep='\n', flush=True); sys.exit(1)


def build_old():
    src = os.path.join(T, 'src'); shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns('.git', '.venv', 'dist', 'build', 'data', 'logs', 'work', 'exports'))
    def change(p, a, b): p = os.path.join(src, p); s = open(p, encoding='utf-8', newline='').read(); s, n = re.subn(a, lambda m: b, s); assert n == 1, (p, a, n); open(p, 'w', encoding='utf-8', newline='').write(s)
    change('app/version.py', r"VERSION = '[\d.]+'", f"VERSION = '{OLD}'"); change('app/update.py', r"API = f'[^']+'", f"API = 'http://127.0.0.1:{PORT}/latest.json'"); change('app/update.py', r"FILES = f'[^']+'", f"FILES = 'http://127.0.0.1:{PORT}/'")
    change('tools/installer.iss', 'Compression=lzma2/max', 'Compression=lzma2/fast'); change('tools/installer.iss', 'SolidCompression=yes', 'SolidCompression=no')
    subprocess.run(['pyinstaller', '--noconfirm', '--log-level', 'WARN', '--distpath', 'dist', '--workpath', 'build', 'tools/overlay.spec'], cwd=src, check=True); subprocess.run([iscc, '/Q', f'/DAppVersion={OLD}', r'tools\installer.iss'], cwd=src, check=True)
    return os.path.join(src, 'dist', f'EE2-Price-Overlay-Setup-{OLD}.exe')


print('old version', flush=True); old = build_old(); quiet = ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', f'/DIR={HOME}', f'/LOG={os.path.join(T, "setup.log")}']
need(subprocess.run([old, *quiet, '/TASKS=']).returncode == 0 and os.path.exists(EXE), 'the old version cannot be installed')
json.dump(dict(unit='chaos', language='th', league='Standard', settings=2), open(os.path.join(HOME, 'config.json'), 'w')); need(subprocess.run([EXE, '--self-test']).returncode == 0, 'the old version does not run')

print('an update that fails half-way', flush=True); at = len(log())
import msvcrt, _winapi
h = _winapi.CreateFile(os.path.join(HOME, 'README.txt'), 0x80000000, 0, 0, 3, 0, 0)          # nobody else may touch it: the last file cannot be replaced
r = subprocess.run([setup, *quiet, '/RELAUNCH=1', '/MERGETASKS=!desktopicon,!autostart']).returncode; _winapi.CloseHandle(h)
need(r != 0 and until(f'start {OLD}:', 60, at) and until('running', 60, at), f'the old version is not back (setup said {r})'); need(not os.path.exists(EXE + '.old') and not os.path.exists(os.path.join(HOME, '_internal.old')), 'old files are left')
need(subprocess.run([EXE, '--quit']).returncode == 0, 'it cannot be ended'); need(subprocess.run([EXE, '--self-test']).returncode == 0, 'the old version is damaged')

print('an update that works', flush=True); web = os.path.join(T, 'web'); os.makedirs(web); n = os.path.basename(setup); shutil.copy(setup, web); b = open(setup, 'rb').read()
json.dump(dict(tag_name='v' + NEW, assets=[dict(name=n, size=len(b), digest='sha256:' + hashlib.sha256(b).hexdigest(), browser_download_url=f'http://127.0.0.1:{PORT}/{n}')]), open(os.path.join(web, 'latest.json'), 'w'))
threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(http.server.SimpleHTTPRequestHandler, directory=web)).serve_forever, daemon=True).start()
at = len(log()); subprocess.Popen([EXE]); need(until('loaded and checked', 180, at), 'the update was not loaded')
if not until(f'start {NEW}:', 150, at):          # by itself, as no game is open; needs prices, and poe.ninja may refuse this computer
    print('  not by itself, so at the next start', flush=True); subprocess.run([EXE, '--quit']); subprocess.Popen([EXE]); need(until(f'start {NEW}:', 120, at), 'the new version was not put in')
need(until('running', 60, log().rindex(f'start {NEW}:')), 'the new version does not run'); c = json.load(open(os.path.join(HOME, 'config.json'), encoding='utf-8')); need(c['unit'] == 'chaos' and c['language'] == 'th', 'the settings are lost')
end = time.time() + 60
while time.time() < end and os.path.exists(os.path.join(HOME, 'data', 'update')): time.sleep(1)
need(not os.path.exists(os.path.join(HOME, 'data', 'update')) and not os.path.exists(os.path.join(HOME, '_internal.old')), 'the installer is still there'); need(log()[at:].count(f'start {NEW}:') == 1, 'it was started more than once')
need(subprocess.run([EXE, '--quit']).returncode == 0 and subprocess.run([EXE, '--self-test']).returncode == 0, 'the new version is damaged')
need(subprocess.run([os.path.join(HOME, 'unins000.exe'), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART']).returncode == 0, 'it cannot be removed'); print(f'{OLD} -> {NEW}: good')
os._exit(0)
