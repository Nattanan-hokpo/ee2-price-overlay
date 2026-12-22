"""Draws pictures that look like the game (stash tabs, labels on the ground), so recognition can be tested without the game.
Needs downloaded prices and icons: start the program once first."""
import random, re
import cv2, numpy as np
from icons import BG, load_icon
from panels import CELL, STASH

FRAME = (22, 34, 44)


def stamp(cell, gl, text, x, y):
    """Put digits or numerals on a cell with the game's own letter shapes."""
    for fill in (False, True):                     # all outlines first, then the letters
        X = x
        for ch in text:
            a = gl.t[ch][0][:, :, None]; h, w = a.shape[:2]; X = min(X, cell.shape[1] - w); c = cell[y:y + h, X:X + w]
            cell[y:y + h, X:X + w] = np.where(a >= 100, np.maximum(c, a), c) if fill else np.where(a < 100, np.minimum(c, a), c); X += gl.t[ch][3] + 1


def item(cell_px, w, h, path, gl=None, n=1, tier=0):
    im = np.empty((round(cell_px * h), round(cell_px * w), 3), np.float32); im[:] = BG; W, H = im.shape[1], im.shape[0]
    k = 4; rgb, a = load_icon(path, w, h, 16 * k); rgb, a = cv2.resize(rgb, (W, H), interpolation=cv2.INTER_AREA), cv2.resize(a, (W, H), interpolation=cv2.INTER_AREA)
    im[:] = rgb
    if gl is not None:
        if n > 1: stamp(im, gl, str(n), 4, 5)
        if tier: s = ['', 'I', 'II', 'III', 'IV', 'V'][tier] if tier < 6 else roman(tier); stamp(im, gl, s, im.shape[1] - 6 - sum(gl.t[c][3] + 1 for c in s), 33)
    return im


def roman(n):
    s = ''
    for v, c in ((10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):
        while n >= v: s += c; n -= v
    return s


def stash(book, data, gl, quad=False, seed=1, fill=.5):
    """-> (1080p picture, {(col, row): (name, n)})"""
    r = random.Random(seed); cols = 24 if quad else 12; x0, y0 = (0, 0) if quad else (STASH['x0'], STASH['y0']); big = np.full((1300, 1920, 3), 14, np.float32); want = {}
    used = np.zeros((cols, cols), bool); pool = [(k, v) for k, v in book.by_icon.items()]; uni = [p for p in pool if p[1][0]['kind'] != 'x']; cur = [p for p in pool if p[1][0]['kind'] == 'x']
    e = [round(o + cols * CELL) for o in (x0, y0)]                 # everything sits on whole pixels, as in the game
    for i in range(cols + 1):
        q, z = round(x0 + i * CELL), round(y0 + i * CELL); big[round(y0):e[1], max(0, q - 1):q + 1] = FRAME; big[max(0, z - 1):z + 1, round(x0):e[0]] = FRAME
    for _ in range(int(cols * cols * fill)):
        k, v = r.choice(uni if r.random() < .15 else cur); w, h = v[0]['w'], v[0]['h']; c, y = r.randrange(cols - w + 1), r.randrange(cols - h + 1)
        if used[y:y + h, c:c + w].any(): continue
        i = r.choice(v); n, t = 1, 0
        if i['kind'] == 'x':
            n = r.choice([1, 2, 7, 13, 40, 268, 1035]); m = re.search(r'\(Level (\d+)\)', i['name']); t = int(m.group(1)) if m else ('Greater ' in i['name']) * 2 + ('Perfect ' in i['name']) * 3 if len(v) > 1 else 0
            if m: n = 1
        used[y:y + h, c:c + w] = True; a = item(CELL, w, h, f'{data}/{k}', gl if i['kind'] == 'x' else None, n, t); X, Y = round(x0 + c * CELL), round(y0 + y * CELL); a = a[1:round(CELL * h) - 1, 1:round(CELL * w) - 1]; big[Y + 1:Y + 1 + a.shape[0], X + 1:X + 1 + a.shape[1]] = a
        res = book.resolve(k, t); want[c, y] = (res[0] if res else i['name'], n)
    img = np.full((1080, 1920, 3), 18, np.float32)
    if quad: big = cv2.resize(big[:e[1], :e[0]], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); X, Y = round(STASH['x0']), round(STASH['y0']); img[Y:Y + big.shape[0], X:X + big.shape[1]] = big
    else: img[:1080] = big[:1080]
    return np.clip(img + np.random.default_rng(seed).normal(0, 1.5, img.shape), 0, 255).astype(np.uint8), want
