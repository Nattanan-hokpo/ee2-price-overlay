"""EE2 Price Overlay: poe.ninja values for the ground, the stash and the inventory, next to Exiled Exchange 2."""
import json, os, subprocess, sys, threading, time, webbrowser, winreg
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '0'
os.environ['OPENBLAS_NUM_THREADS'] = '2'             # more threads only fight with the game for the processor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text, win
from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QLabel, QMenu, QMessageBox, QSystemTrayIcon, QVBoxLayout
from hover import Hover
from overlay import Guard, Overlay, Tags
from panel import Panel
from paths import APP, DATA, FROZEN, LOGS, ROOT
from text import t as T
from trade import Market
from update import Updater, installed, latest, newer
from version import REPO, VERSION
from worker import Worker

NAME = 'EE2 Price Overlay'
CFG = os.path.join(ROOT, 'config.json'); IDLE = 60          # seconds without the game before a new version is put in
DEFAULTS = dict(league='auto', language='auto', ee2_dir='auto', unit='div', show_ground=True, show_stash=True, show_inventory=True, show_offer=True, show_session=True,
                show_graph=True, card_stash=True, card_inv=True, hide_below_ex=0, refresh_minutes=15, slow=1.0, hotkey='Ctrl+Shift+E', check_updates=True, auto_update=True,
                show_check=True, check_auto=True, as_is=True, check_delay=1, trade_status='securable', settings=2)
LIMITS = dict(refresh_minutes=(5, 1440), check_delay=(0, 30), slow=(.5, 10), hide_below_ex=(0, 1e9))


def log(msg):
    p = os.path.join(LOGS, 'overlay.log')
    try:
        if os.path.exists(p) and os.path.getsize(p) > 500_000: os.replace(p, p + '.old')
        open(p, 'a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + str(msg) + '\n')
    except OSError: pass


def load_cfg():
    c = dict(DEFAULTS)
    try:
        d = json.load(open(CFG, encoding='utf-8-sig')); old = d.get('settings', 1) != DEFAULTS['settings']
        for k, v in d.items():
            if k in c and (type(v) is type(c[k]) or isinstance(c[k], (int, float)) and not isinstance(c[k], bool) and isinstance(v, (int, float)) and not isinstance(v, bool)): c[k] = v
            elif k in c: log(f'config.json: {k} is not usable, using the default')
        if old:                                                               # up to 1.7 the card came after three seconds, and only then began to read and to ask
            c['settings'] = DEFAULTS['settings']; c['check_delay'] = DEFAULTS['check_delay'] if c['check_delay'] == 3 else c['check_delay']; save_cfg(c)
    except FileNotFoundError: save_cfg(c)
    except (OSError, ValueError, AttributeError) as e: log('config.json is not valid, using defaults: ' + str(e))
    for k, (lo, hi) in LIMITS.items(): c[k] = max(lo, min(hi, c[k]))
    if c['trade_status'] not in ('securable', 'available', 'any'): c['trade_status'] = 'securable'
    return c


def save_cfg(c):
    try:
        with open(CFG + '.tmp', 'w', encoding='utf-8') as f: json.dump({k: c[k] for k in DEFAULTS}, f, indent=2, ensure_ascii=False)
        os.replace(CFG + '.tmp', CFG)
    except OSError as e: log('config.json not saved: ' + str(e))


def ee2_settings():
    """The settings file of Exiled Exchange 2 (read only); empty when it is not installed."""
    try: return json.load(open(os.path.join(os.environ['APPDATA'], 'exiled-exchange-2', 'apt-data', 'config.json'), encoding='utf-8'))
    except Exception: return {}


def game_ini():
    """The game's own settings file as {key: value} (read only); empty when it is not there."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k: docs = os.path.expandvars(winreg.QueryValueEx(k, 'Personal')[0])
        with open(os.path.join(docs, 'My Games', 'Path of Exile 2', 'poe2_production_Config.ini'), encoding='utf-8-sig', errors='ignore') as f:
            return {k.strip().lower(): v.strip().lower() for k, s, v in (line.partition('=') for line in f) if s}
    except OSError: return {}


def game_language(): return game_ini().get('language', '')


def obstacle(ini):
    """A setting of the game that keeps the prices from showing -> key of the text that explains it, or ''."""
    if ini.get('fullscreen') == 'true': return 'bad_fullscreen'
    return 'bad_language' if ini.get('language', 'en')[:2] not in ('th', 'en') else ''


def pick_league():
    """The league set in EE2 when it has prices, else the newest one on poe.ninja. '' when poe.ninja cannot be reached."""
    import prices
    try: names = prices.leagues()
    except Exception as x: log('league list: ' + repr(x)); return ''
    mine = ee2_settings().get('leagueId'); return mine if mine in names else names[0] if names else ''


def find_ee2():
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r'Software\Microsoft\Windows\CurrentVersion\Uninstall') as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        with winreg.OpenKey(k, winreg.EnumKey(k, i)) as s:
                            if winreg.QueryValueEx(s, 'DisplayName')[0].startswith('Exiled Exchange 2'):
                                d = os.path.dirname(winreg.QueryValueEx(s, 'UninstallString')[0].split('"')[1])
                                if os.path.exists(os.path.join(d, 'resources', 'app.asar')): return d
                    except (OSError, IndexError): pass
        except OSError: pass
    d = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Exiled Exchange 2'); return d if os.path.isdir(d) else ''


def last_league():
    """Offline start: the league whose prices were saved last."""
    import glob
    from paths import DATA
    for p in sorted(glob.glob(os.path.join(DATA, 'prices_*.json')), key=os.path.getmtime, reverse=True): return os.path.basename(p)[7:-5].replace('_', ' ')
    return ''


def resolve(c):
    """Fill the 'auto' values."""
    r = dict(c)
    if r['language'] == 'auto': r['language'] = ee2_settings().get('language') or game_language() or 'auto'
    text.use('auto' if r['language'] == 'auto' else 'th' if r['language'] == 'th' else 'en')
    if r['language'] == 'auto': r['language'] = 'th' if text._lang == 0 else 'en'
    if r['league'] == 'auto': r['league'] = pick_league() or ee2_settings().get('leagueId') or last_league() or 'Standard'
    if r['ee2_dir'] == 'auto': r['ee2_dir'] = find_ee2()
    r['auto_league'] = pick_league if c['league'] == 'auto' else None
    return r


RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'


def autostart(on=None):
    """Read or change 'Start with Windows' (this user only)."""
    cmd = f'"{sys.executable}"' if FROZEN else f'"{sys.executable}" "{os.path.abspath(__file__)}"'
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
            if on: winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, cmd)
            elif on is not None: winreg.DeleteValue(k, NAME)
            return bool(winreg.QueryValueEx(k, NAME)[0])
    except OSError: return False


class Menu(QMenu):
    """A menu that stays open while options are switched on and off; a click outside, Esc or a plain entry closes it."""
    def stays(self, a): return bool(a and a.isEnabled() and (a.isCheckable() or a.property('stay')))

    def mouseReleaseEvent(self, e):
        a = self.actionAt(e.position().toPoint())
        if self.stays(a): a.trigger(); e.accept()
        else: super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and self.stays(self.activeAction()): self.activeAction().trigger(); e.accept()
        else: super().keyPressEvent(e)

    def sub(self, title): m = Menu(title, self); self.addMenu(m); return m


class Guide(QDialog):
    """How to get from the installation to prices on the screen, with the present state. Shown at the first start and from the menu."""
    def __init__(self, hotkey):
        super().__init__(None, Qt.WindowStaysOnTopHint | Qt.WindowCloseButtonHint); self.setWindowTitle(f'{NAME} {VERSION}'); v = QVBoxLayout(self); v.setContentsMargins(22, 18, 22, 16); v.setSpacing(14)
        self.head, self.state = QLabel(T('guide', hotkey)), QLabel(); self.state.setStyleSheet('padding: 9px 11px; background: #23262b; color: #f2e35c;')
        for x in (self.head, self.state): x.setWordWrap(True); x.setTextFormat(Qt.RichText); x.setMinimumWidth(500); v.addWidget(x)
        b = QDialogButtonBox(); b.addButton(T('guide_ok'), QDialogButtonBox.AcceptRole); b.accepted.connect(self.accept); v.addWidget(b)

    def say(self, s):
        if self.isVisible() and self.state.text() != s: self.state.setText(s); self.adjustSize()


class Bus(QObject): state, release, hover, trade = Signal(object), Signal(str, bool), Signal(object), Signal(object, object)


class Hotkey(QAbstractNativeEventFilter):
    """The hotkey is only taken while the game is in front, so other programs keep it."""
    MODS = dict(alt=1, ctrl=2, shift=4, win=8)

    def __init__(self, text, fn):
        super().__init__(); self.fn, self.on = fn, False; self.mod = 0x4000; self.vk = 0
        for p in text.lower().split('+'):
            p = p.strip()
            if p in self.MODS: self.mod |= self.MODS[p]
            elif len(p) == 1: self.vk = ord(p.upper())
            elif p[:1] == 'f' and p[1:].isdigit(): self.vk = 0x6F + int(p[1:])

    def set(self, on):
        if on != self.on and self.vk:
            self.on = bool(win.u.RegisterHotKey(None, 0xE2, self.mod, self.vk)) if on else (win.u.UnregisterHotKey(None, 0xE2), False)[1]

    def nativeEventFilter(self, kind, msg):
        if kind == b'windows_generic_MSG':
            m = win.W.MSG.from_address(int(msg))
            if m.message == 0x0312 and m.wParam == 0xE2: self.fn(); return True, 0
        return False, 0


def main():
    sys.setswitchinterval(.001)                              # reading names must not hold up the moving prices
    app = QApplication(sys.argv); app.setQuitOnLastWindowClosed(False); app.setApplicationName(NAME); app.setWindowIcon(QIcon(os.path.join(APP, 'overlay.ico')))
    new = not os.path.exists(CFG); cfg = load_cfg()
    if not win.single_instance():
        text.use(cfg['language'] if cfg['language'] in ('th', 'en') else ee2_settings().get('language') or game_language() or 'auto'); QMessageBox.information(None, NAME, T('already')); return
    run = resolve(cfg); log(f'start {VERSION}: league={run["league"]} language={run["language"]} ee2={"found" if run["ee2_dir"] else "not found"} frozen={FROZEN}')
    up, can = Updater(log), installed(); was = up.start()
    if can and was == 'ready' and cfg['check_updates'] and cfg['auto_update'] and up.install(run['language']): log('exit'); os._exit(0)          # loaded the last time: now nothing is in the way
    bus = Bus(); ov = Overlay(run); wk = Worker(run, bus.state.emit, log); tags = Tags(ov, wk.follow, wk.tag)
    draw = lambda s: (ov.update_state(s, wk.prices.rates if wk.prices else {}), tags.wake(s))
    tray = QSystemTrayIcon(QIcon(os.path.join(APP, 'overlay.ico'))); menu = Menu(); found, click = ['', False], [None]          # found: the newer version, and whether it is loaded
    ov.probe, ov.nudge = wk.over_item, wk.nudge.set
    market = Market(lambda: wk.prices.league, bus.trade.emit, log, os.path.join(DATA, 'trade_wait.json')); card = Panel(ov, market, lambda: wk.prices, run); eye = Hover(wk, bus.hover.emit, run, log)
    bus.hover.connect(lambda d: card.open(d) if isinstance(d, dict) else card.clicked(d == 'shop') if d else card.leave()); bus.trade.connect(card.answer); eye.inside = lambda: card.isVisible() and card.near == 0; eye.early, eye.forget, card.note = card.early, card.forget, log; card.held = eye.holds; ov.hold = card.isVisible
    guard = Guard(wk.visible, lambda: draw(None) if ov.st or tags.view else None, [ov, tags, card, *ov.keys.values()], log); bus.state.connect(lambda s: draw(guard.passes(s))); guard.start()

    def toggle(): wk.enabled = not wk.enabled; act_on.setChecked(wk.enabled); wk.nudge.set()

    def setv(k, v):
        cfg[k] = run[k] = v; save_cfg(cfg)
        if k == 'refresh_minutes': wk.wake()
        wk.nudge.set(); ov.update(); ov.arrange()            # the change is seen at once

    def choice(title, key, opts, fn=None):
        sub = menu.sub(title); grp = QActionGroup(sub)
        for v, s in opts:
            a = QAction(s, grp, checkable=True, checked=cfg[key] == v); a.triggered.connect(lambda _, v=v: (fn or setv)(key, v)); sub.addAction(a)
        return sub
    head = menu.addAction('...'); head.setEnabled(False)
    get = menu.addAction(''); get.setVisible(False); get.triggered.connect(lambda: upgrade()); menu.addSeparator()
    act_on = QAction(T('show', cfg['hotkey']), menu, checkable=True, checked=True); act_on.triggered.connect(lambda c: (setattr(wk, 'enabled', c), wk.nudge.set())); menu.addAction(act_on)
    acts = {}
    for k in ('show_check', 'show_ground', 'show_stash', 'show_inventory', 'show_offer', '', 'card_stash', 'card_inv', 'show_session', 'show_graph', ''):          # prices on the items / everything that can be closed without losing them
        if not k: menu.addSeparator(); continue
        a = acts[k] = QAction(T(k), menu, checkable=True, checked=cfg[k]); a.triggered.connect(lambda c, k=k: setv(k, c)); menu.addAction(a)

    def closed(k, v): setv(k, v); acts[k].setChecked(v)          # with the buttons on the game
    ov.save = closed
    cm = choice(T('check'), 'trade_status', (('securable', T('securable')), ('available', T('available')), ('any', T('offline')))); cm.insertSeparator(cm.actions()[0])
    a = QAction(T('check_auto'), cm, checkable=True, checked=cfg['check_auto']); a.triggered.connect(lambda c: setv('check_auto', c)); cm.insertAction(cm.actions()[0], a)
    a = QAction(T('as_is'), cm, checkable=True, checked=cfg['as_is']); a.triggered.connect(lambda c: (setv('as_is', c), eye.known.clear())); cm.insertAction(cm.actions()[1], a)
    choice(T('check_delay'), 'check_delay', [(0, T('at_once'))] + [(n, T('sec', n)) for n in (.5, 1, 2, 3, 4, 5)])
    choice(T('unit'), 'unit', (('div', T('unit_div')), ('chaos', 'Chaos Orb'), ('ex', 'Exalted Orb'), ('auto', T('unit_auto'))))
    choice(T('hide_below'), 'hide_below_ex', ((0, T('hide_none')), (1, '1 ex'), (5, '5 ex'), (20, '20 ex'), (100, '100 ex')))
    choice(T('speed'), 'slow', ((1.0, T('normal')), (2.0, T('slow'))))
    choice(T('refresh_every'), 'refresh_minutes', [(m, T('min', m)) for m in (10, 15, 30, 60)])

    def league(_, v):
        cfg['league'] = v; save_cfg(cfg); run['auto_league'] = pick_league if v == 'auto' else None
        if v != 'auto': wk.want = v
        else: threading.Thread(target=lambda: setattr(wk, 'want', pick_league() or None), daemon=True).start()
    lm = menu.sub(T('league')); lg = QActionGroup(lm); leagues = []

    def fill_leagues():
        lm.clear()
        for v, s in [('auto', T('auto_league', run['league']) if cfg['league'] == 'auto' else T('auto'))] + [(n, n) for n in leagues or [run['league']]]:
            a = QAction(s, lg, checkable=True, checked=cfg['league'] == v); a.triggered.connect(lambda _, v=v: league(_, v)); lm.addAction(a)
    lm.aboutToShow.connect(fill_leagues); fill_leagues()

    def language(k, v): setv(k, v); restart()
    choice(T('language'), 'language', (('auto', T('auto')), ('th', 'ไทย'), ('en', 'English')), language); menu.addSeparator()

    def restart():
        """Start again with the new language. The new process waits until this one has ended."""
        env = {k: v for k, v in os.environ.items() if not k.startswith('_PYI') and k != '_MEIPASS2'}; env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'; env['EE2PO_WAIT'] = '1'
        subprocess.Popen([sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)], env=env, close_fds=True); app.quit()
    again = menu.addAction(T('refresh_now')); again.setProperty('stay', True); again.triggered.connect(wk.refresh_now)
    menu.addAction(T('reset_session')).triggered.connect(lambda: wk.store and wk.store.reset_session())

    def export():
        p = wk.store and wk.prices and wk.store.export(wk.prices.by_name, wk.prices.rates.get('exalted') or 0, T('csv_head'), T('bags'))
        if p: subprocess.Popen(['explorer', '/select,', p])
        else: QMessageBox.information(None, NAME, T('export_empty'))
    menu.addAction(T('export')).triggered.connect(export)

    def clear():
        if QMessageBox.question(None, NAME, T('clear_ask')) == QMessageBox.Yes: wk.forget = True
    menu.addAction(T('clear')).triggered.connect(clear); menu.addSeparator()
    if can: a = QAction(T('auto_update'), menu, checkable=True, checked=cfg['auto_update']); a.triggered.connect(lambda c: (setv('auto_update', c), look.set())); menu.addAction(a)
    auto = QAction(T('autostart'), menu, checkable=True, checked=autostart()); auto.triggered.connect(lambda c: auto.setChecked(autostart(c))); menu.addAction(auto)
    menu.addAction(T('how')).triggered.connect(lambda: show_guide()); menu.addAction(T('folder')).triggered.connect(lambda: os.startfile(ROOT)); menu.addAction(T('quit')).triggered.connect(app.quit)
    seen = dict(ready=False, first=False, bad='', ini=0, idle=0.); guide = []; look = threading.Event()

    def show_guide():
        if not guide: guide.append(Guide(cfg['hotkey']))
        g = guide[0]; g.show(); g.raise_(); g.activateWindow(); tick()

    def preview(on): wk.preview = on; wk.nudge.set()          # the game stays covered with prices while the menu is open, so every change can be seen
    menu.aboutToShow.connect(lambda: preview(True)); menu.aboutToHide.connect(lambda: preview(False))
    ov.raised = tags.raised = card.raised = lambda: [m.raise_() for m in [*ov.keys.values(), card, menu] + menu.findChildren(QMenu) if m.isVisible()]

    bye = win.quit_event()

    def say(s, ms, act=None): click[0] = act; tray.showMessage(NAME, s, tray.icon(), ms)          # act: what a click on the message does

    def upgrade():
        """Put the loaded version in, or open the page where it can be downloaded."""
        if found[1] and up.install(run['language']): app.quit()
        else: webbrowser.open(f'https://github.com/{REPO}/releases/latest')

    def tick():
        if win.is_set(bye): app.quit(); return
        p = wk.prices; hm = lambda x: time.strftime('%H:%M', time.localtime(x)); s = wk.status
        if p and p.time: s += ' · ' + T('price_at', hm(p.time), hm(max(time.time(), p.due(run['refresh_minutes']))))
        head.setText(f'{run["league"]} · {s}'); tray.setToolTip(f'{NAME} {VERSION}\n{s}'[:127]); g = win.u.GetForegroundWindow(); hk.set(bool(g) and 'pathofexile' in win.exe_of(g))
        if time.time() - seen['ini'] > 15:                  # a setting of the game that hides everything: say so once, when the game is running
            seen['ini'] = time.time(); bad = obstacle(game_ini())
            if bad and bad != seen['bad'] and s.startswith(T('ready')): say(T(bad), 12000); log(bad)
            if not bad or s.startswith(T('ready')): seen['bad'] = bad
            seen['now'] = bad
        if wk.status != T('wait_game') or not (found[1] and up.ready and cfg['auto_update']) or menu.isVisible() or guide and guide[0].isVisible(): seen['idle'] = 0.
        elif not seen['idle']: seen['idle'] = time.monotonic()
        elif time.monotonic() - seen['idle'] > IDLE:                              # the game has been closed for a while
            if up.install(run['language']): app.quit(); return
            release(found[0], False)
        if guide: guide[0].say(f'<b>{T("state")}</b> {T(seen["now"]) if seen["now"] else T("guide_ready") if wk.status == T("ready") else wk.status}')
        if not seen['ready'] and p and p.time and wk.book_version >= 0:
            seen['ready'] = True
            if seen['first'] and not (guide and guide[0].isVisible()): say(T('hello'), 8000)
        elif not seen['first'] and p and not p.time: seen['first'] = True; say(T('first'), 6000)

    def background():
        """League list for the menu, and a few times a day a look for a newer version, which is loaded at once when this copy can put it in by itself."""
        wk.stop.wait(20 if was == 'done' else 0); up.tidy()
        while not wk.stop.is_set():
            try:
                import prices; leagues[:] = prices.leagues()
            except Exception: pass
            look.clear(); r = latest() if cfg['check_updates'] else None; again = not leagues
            if r and newer(r['version'], VERSION):
                mine = can and cfg['auto_update'] and up.fetch(r, wk.stop, lambda: bool(wk.game)); again |= bool(can and cfg['auto_update'] and not mine and up.state.get('tries', 0) == 0)
                if not wk.stop.is_set(): bus.release.emit(r['version'], bool(mine))
            end = time.monotonic() + (600 if again else 21600)
            while not wk.stop.is_set() and not look.is_set() and time.monotonic() < end: wk.stop.wait(2)

    def release(v, mine):
        """v is out. mine: it is loaded and will be put in when the game is closed."""
        get.setText(T('put_in' if mine else 'get_version', v.lstrip('v'))); get.setVisible(True); new = found != [v, mine]; found[:] = v, mine
        if new: say(T('update_ready' if mine else 'new_version', v.lstrip('v')), 8000, upgrade)
    bus.release.connect(release); tray.messageClicked.connect(lambda: click[0] and click[0]())
    hk = Hotkey(cfg['hotkey'], toggle); app.installNativeEventFilter(hk); tm = QTimer(); tm.timeout.connect(tick); tm.start(700); menu.aboutToShow.connect(tick)
    tray.setContextMenu(menu); tray.show(); wk.start(); market.start(); eye.start(); threading.Thread(target=background, daemon=True).start(); log('running')
    if was == 'done': say(T('updated', VERSION), 6000)
    if new: show_guide()
    app.exec(); hk.set(False); wk.stop.set(); market.stop.set(); wk.reload.set(); wk.join(5); tray.hide(); log('exit')
    os._exit(0)                                              # everything is saved; background threads must not outlive the window system


def self_test():
    """--self-test: load every part once without a window or the network, to check a build. Exit code 0 = good."""
    import numpy as np, names
    from ocr import Ocr
    from scan import Scanner
    n, i = names.load('', 'th'); s = Scanner(Ocr()); im = np.zeros((1080, 1920, 3), np.uint8)
    import gzip, stats, tooltip; tb = json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read()); x = stats.StatIndex(tb, 'en').lines(['+38% to Fire Resistance'])[0]          # the price check
    ok = x['values'] == [38.] and tooltip.find(im) is None and len(tb['bases']) > 1000 and len(n) > 1000 and s.panels.is_open(im, 'stash') == 0 and isinstance(s.ocr.read([im[:48, :200]])[0][0], str) and os.path.exists(os.path.join(APP, 'overlay.ico'))
    log(f'self-test {VERSION}: names={len(n)} ok={ok}'); return 0 if ok else 1


if __name__ == '__main__':
    try:
        if '--self-test' in sys.argv: sys.exit(self_test())
        if '--quit' in sys.argv: sys.exit(0 if win.ask_to_quit() else 1)
        if os.environ.pop('EE2PO_WAIT', ''):
            for _ in range(40):                                  # restarted from the menu: let the old one finish
                if win.free(): break
                time.sleep(.25)
        main()
    except Exception:
        import traceback; log(traceback.format_exc()); raise
