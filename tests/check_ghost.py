"""Run with: python tests/check_ghost.py   Real windows in the corner of the screen for a few seconds: are the prices gone when another program
covers the game, and when another program brings back what was hidden? Takes no keyboard focus."""
import os, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))
import win
from overlay import Guard, Overlay
from PySide6.QtWidgets import QApplication

WINDOW = '''
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget
a = QApplication([]); w = QWidget(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus); w.setAttribute(Qt.WA_ShowWithoutActivating)
w.setStyleSheet('background: ' + sys.argv[1]); w.setGeometry(0, 0, 400, 300); w.show(); print(int(w.winId()), flush=True); a.exec()
'''
app = QApplication([]); kids = []; bad = []


def pump(s, until=lambda: False):
    a = time.perf_counter()
    while time.perf_counter() - a < s and not until(): app.processEvents(); time.sleep(.002)
    return (time.perf_counter() - a) * 1e3


def window(colour):
    p = subprocess.Popen([sys.executable, '-c', WINDOW, colour], stdout=subprocess.PIPE, text=True); kids.append(p); h = int(p.stdout.readline()); pump(.3); return p, h


def other(cmd, hs):
    """Another process hides or shows windows of ours, while ours go on working."""
    p = subprocess.Popen([sys.executable, '-c', f'import ctypes\nfor h in {hs}: ctypes.windll.user32.ShowWindow(h, {cmd})']); pump(8, lambda: p.poll() is not None)


def tell(ok, text):
    print('ok  ' if ok else 'BAD ', text)
    if not ok: bad.append(text)


try:
    _, game = window('#204060'); front = [game]
    seen = lambda: front[0] == game and win.on_screen(game, win.rect(game), True)          # who has the focus is only played here
    look = Overlay(dict(unit='div', hide_below_ex=0, show_session=False)); it = dict(x=100, y=100, w=200, h=200, value=2., approx=False, low=0)
    st = dict(rect=(0, 0, 400, 300), scale=1., stash=None, inv=None, pick=dict(items=[it]), window=True, ground=[]); rates = dict(exalted=300, chaos=25)
    h = int(look.winId()); log = []; guard = Guard(seen, lambda: look.update_state(None, rates) if look.st else None, [look, *look.keys.values()], log.append); draw = lambda s: look.update_state(guard.passes(s), rates); shown = lambda: bool(win.u.IsWindowVisible(h)); guard.start()
    draw(st); pump(.2); tell(shown(), 'prices on the game')
    other(0, [h]); look.update_state(None, rates); pump(.1); tell(not shown(), 'hidden by another program, then by ourselves')
    guard.stop(); other(8, [h]); tell(shown() and not look.isVisible(), 'without the guard: brought back by another program and left there'); guard.start(); ms = pump(1, lambda: not shown()); tell(not shown(), f'gone after {ms:.0f} ms'); tell(len(log) == 1, f'log: {log}')
    draw(st); pump(.2); tell(shown(), 'prices again when the game is back')
    p, _ = window('#a03030'); ms = pump(1, lambda: not shown()); tell(not shown(), 'another program lies over the game, which still has the focus'); draw(st); pump(.1); tell(not shown(), 'a late look of the worker brings nothing back')
    p.kill(); p.wait(); pump(.2); draw(st); pump(.2); tell(shown(), 'prices again when it is gone')
    front[0] = 0; ms = pump(1, lambda: not shown()); tell(not shown() and ms < 120, f'another program gets the focus: gone after {ms:.0f} ms')
finally:
    for p in kids: p.kill()
print('all good' if not bad else f'{len(bad)} failed'); sys.exit(bool(bad))
