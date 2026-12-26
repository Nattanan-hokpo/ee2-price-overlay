"""Keeps an installed copy up to date: looks at the releases on GitHub, loads the installer, compares it with the checksum GitHub names, and runs it when nobody is playing.

Only for the installed program. The portable one and a copy that runs from the source get a hint in the menu, nothing else."""
import ctypes, hashlib, json, os, shutil, subprocess, sys, tempfile, time, urllib.request
from paths import DATA, FROZEN
from version import REPO, VERSION

API = f'https://api.github.com/repos/{REPO}/releases/latest'; FILES = f'https://github.com/{REPO}/releases/download/'          # nothing from anywhere else is ever run
HOME = os.path.dirname(sys.executable); DIR = os.path.join(DATA, 'update'); STATE = os.path.join(DIR, 'state.json')
TRIES, MOST = 2, 400 << 20                       # an installer that did not help twice is left alone; no installer is that large


def newer(a, b):
    n = lambda s: [int(x) for x in ''.join(c if c.isdigit() or c == '.' else ' ' for c in s).split()[0].split('.') if x] if any(c.isdigit() for c in s) else [0]
    return n(a) > n(b)


def installed(): return FROZEN and os.path.exists(os.path.join(HOME, 'unins000.exe'))


def _open(url): return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'price-overlay', 'Accept': '*/*'}), timeout=30)


def latest():
    """-> dict(version, name, url, size, sha) of the newest release, url '' when its installer cannot be checked; None: offline, or there is none"""
    try:
        with _open(API) as r: d = json.loads(r.read())
        v = str(d['tag_name']); a = next((a for a in d.get('assets', ()) if a['name'] == f'EE2-Price-Overlay-Setup-{v.lstrip("v")}.exe'), {})
        url = str(a.get('browser_download_url', '')); how, _, sha = str(a.get('digest') or '').lower().partition(':'); size = int(a.get('size') or 0)
        good = url.startswith(FILES) and how == 'sha256' and len(sha) == 64 and 0 < size < MOST; return dict(version=v, name=a.get('name', ''), url=url if good else '', size=size, sha=sha)
    except Exception: return None


def _sum(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


class Updater:
    def __init__(self, log): self.log, self.ready = log, None; self.state = self._load()          # ready: the version that is loaded, checked and can be put in

    def _load(self):
        try:
            with open(STATE, encoding='utf-8') as f: d = json.load(f)
            return d if isinstance(d, dict) and isinstance(d.get('tries', 0), int) and all(isinstance(d.get(k), str) for k in ('version', 'name', 'sha')) else {}
        except (OSError, ValueError): return {}

    def _save(self):
        os.makedirs(DIR, exist_ok=True)
        with open(STATE + '.tmp', 'w', encoding='utf-8') as f: json.dump(self.state, f)
        os.replace(STATE + '.tmp', STATE)

    def _file(self): return os.path.join(DIR, os.path.basename(self.state['name']))

    def start(self):
        """Once at the start of the program. -> 'done': it has just been brought up to date, 'ready': a newer version lies here and can be put in, '': neither"""
        s = self.state
        if not s: return ''
        if not newer(s['version'], VERSION): return 'done' if s.get('tries') and not newer(VERSION, s['version']) else ''
        try:
            if s.get('tries', 0) < TRIES and _sum(self._file()) == s['sha']: self.ready = s['version']; return 'ready'
        except OSError: pass
        return ''

    def tidy(self):
        """Throw away what is no longer needed. The installer may still be busy for a moment after it has started the program: then it goes the next time."""
        if not self.state or not newer(self.state['version'], VERSION): shutil.rmtree(DIR, ignore_errors=True); self.state = self._load()

    def fetch(self, r, stop, gently=lambda: False):
        """Load the installer of release r. stop: threading.Event; gently: is somebody playing? Then slowly, a game needs the line more. -> True when it can be put in"""
        s = self.state; same = s.get('version') == r['version'] and s['sha'] == r['sha']
        if self.ready == r['version']: return True
        if not r['url'] or same and s.get('tries', 0) >= TRIES: return False
        try:
            if same and os.path.exists(self._file()) and _sum(self._file()) == r['sha']: self.ready = r['version']; return True          # it is still here
            shutil.rmtree(DIR, ignore_errors=True); os.makedirs(DIR, exist_ok=True); self.ready = None; self.state = dict(version=r['version'], name=os.path.basename(r['name']), sha=r['sha'], tries=s.get('tries', 0) if same else 0); p = self._file(); n, h = 0, hashlib.sha256()
            with _open(r['url']) as q, open(p + '.part', 'wb') as f:
                while b := q.read(1 << 16):
                    n += len(b); h.update(b); f.write(b)
                    if n > r['size']: break
                    if stop.wait(.06 if gently() else 0): return False
            if n != r['size'] or h.hexdigest() != r['sha']: raise ValueError(f'{n} bytes, checksum {h.hexdigest()[:12]}: not the file GitHub names')
            os.replace(p + '.part', p); self._save(); self.ready = r['version']; self.log(f'update {r["version"]}: loaded and checked'); return True
        except Exception as e:
            self.log(f'update {r["version"]}: {e!r}'); shutil.rmtree(DIR, ignore_errors=True); self.state = {}; return False

    def install(self, lang='en'):
        """Run the installer that is ready; it ends this program, puts the new version in its place and starts it again. -> True: it runs, so end now"""
        v, self.ready = self.ready, None
        if not v: return False
        try:
            self.state['tries'] = self.state.get('tries', 0) + 1; self._save(); p = self._file()
            if _sum(p) != self.state['sha']: raise ValueError('the installer has changed')
            env = {k: x for k, x in os.environ.items() if not k.startswith('_PYI') and k != '_MEIPASS2'}; env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
            ctypes.windll.kernel32.SetDllDirectoryW(None)                     # else the installer would look for its libraries among ours
            subprocess.Popen([p, '/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', '/RELAUNCH=1', '/MERGETASKS=!desktopicon,!autostart', f'/LANG={lang}', f'/DIR={HOME}', f'/LOG={os.path.join(DIR, "setup.log")}'],
                             env=env, cwd=tempfile.gettempdir(), close_fds=True)          # icons and the start with Windows stay as they are
            self.log(f'update {v}: installer started'); return True
        except Exception as e: self.log(f'update {v}: {e!r}'); return False
