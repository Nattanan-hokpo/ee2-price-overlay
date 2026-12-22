"""How well are drawn stash tabs recognised? Usage: python tests/check_vision.py [pictures]"""
import glob, os, sys, time
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'), os.path.dirname(os.path.abspath(__file__))]
import cv2, draw, main
from ocr import Ocr
from panels import CELL, STASH
from paths import DATA
from prices import Prices
from scan import Book, Scanner


def run(count):
    P = Prices(main.last_league()); s = Scanner(Ocr()); s.book = Book(P, []); tot = name = num = extra = 0; ms = []; bad = []
    for seed in range(count):
        im, want = draw.stash(s.book, DATA, s.gl, False, seed); g = cv2.cvtColor(im[120:765, :660], cv2.COLOR_BGR2GRAY)
        assert s.panels.is_grid(g, STASH['x0'], STASH['y0'] - 120, 12, 12) > .6 >= s.panels.is_grid(g, STASH['x0'], STASH['y0'] - 120, 12, 12, True), 'grid not recognised'
        t = time.perf_counter(); r = s.grid(im, STASH['x0'], STASH['y0'], 12, 12, {}); ms.append((time.perf_counter() - t) * 1e3)
        got = {(round((i['x'] - STASH['x0']) / CELL), round((i['y'] - STASH['y0']) / CELL)): (i['name'], i['n']) for i in r}
        for p, w in want.items():
            tot += 1; h = got.pop(p, None); name += bool(h and h[0] == w[0]); num += h == w
            if h != w: bad.append((w, h))
        extra += len(got)
    for seed in range(3):                                                    # a quad tab must be noticed, its numbers are too small
        g = cv2.cvtColor(draw.stash(s.book, DATA, s.gl, True, seed)[0][120:765, :660], cv2.COLOR_BGR2GRAY); assert s.panels.is_grid(g, STASH['x0'], STASH['y0'] - 120, 12, 12, True) > .6, 'quad tab not noticed'
    return tot, name, num, extra, sorted(ms)[len(ms) // 2], bad


if __name__ == '__main__':
    tot, name, num, extra, ms, bad = run(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    print(f'{tot} items, name right {name / tot:.1%}, name and count right {num / tot:.1%}, false {extra}, {ms:.0f} ms for a new tab')
    for b in bad[:14]: print('  ', b)
