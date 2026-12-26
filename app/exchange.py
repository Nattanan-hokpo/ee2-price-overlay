"""The window in which a currency is chosen for the currency exchange: three columns of cells, each with an icon and a name, under headings, and the list can be scrolled.
A name is read once. After that its picture is known, also after a restart of the program, so the prices are there as soon as the window opens."""
import os
import numpy as np, cv2
from recipes import _same

COLS, PAIR, WIDE, HIGH, ICON = (-649, -426, -203), (-538, -313), 214, (38, 42), 39          # columns from the red cross of the window, and those of the favourites, two in one frame; size of a cell; width of its icon
TOP, END = 26, 806                                                      # the part that is scrolled, from the red cross
BOX = (-474, 826, 225, 20)                                              # inside of the search field below the list
FORMAT, AT_ONCE = 1, 16


def field(img, at):
    """Is the dark field for the search where it belongs?"""
    x, y = at[0] + BOX[0], at[1] + BOX[1]
    if x < 0 or y < 20 or y + BOX[3] + 12 > img.shape[0] or x + BOX[2] > img.shape[1]: return False
    g = cv2.cvtColor(img[y - 10:y + BOX[3], x:x + BOX[2]], cv2.COLOR_BGR2GRAY); a = g[10:]; m = np.median(a); return bool(m < 14 and np.percentile(a, 60) < 18 and np.median(g[:4]) > m + 8)


def _side(m, x, inner, outer): return np.median(m[:, x + 6 + outer:x + 9 + outer] - m[:, x + 6 + inner:x + 9 + inner])


def cells(g, at):
    """-> [(x, y, h)] of the cells that can be seen as a whole. g: the picture in gray, at: the red cross"""
    y0, y1 = at[1] + TOP, min(at[1] + END, g.shape[0] - 3); out = []
    for c in (*COLS, PAIR[0]):
        x = at[0] + c
        if x < 6 or x + WIDE + 6 > g.shape[1]: continue
        L = np.log(g[y0 - 3:y1 + 3, x - 6:x + WIDE + 6].astype(np.float32) + 6); d = L[:-3] - L[3:]          # a cell is the page, darkened: the same step in light and in dark parts
        s = d[:, 52:WIDE]; up, low = (s > .17).mean(1), (s < -.17).mean(1); y = 0
        while y < len(up) - HIGH[0]:
            if up[y] < .7: y += 1; continue
            y += int(up[y:y + 4].argmax()); k = low[y + HIGH[0]:y + HIGH[1] + 3]
            if len(k) and k.max() >= .7:
                h = HIGH[0] + int(k.argmax()); m = L[y + 6:y + h - 3]
                if c == PAIR[0]:
                    far = np.log(g[y0 + y + 6:y0 + y + h - 6, x + PAIR[1] - c - 6:x + PAIR[1] - c + WIDE + 10].astype(np.float32) + 6)
                    if _side(m, 0, 2, -5) > .25 and _side(far, 0, 180, WIDE + 2) > .25: out += [(x, y0 - 1 + y, h), (x + PAIR[1] - c, y0 - 1 + y, h)]; y += h
                    y += 1; continue
                if np.median(m[:, WIDE + 8:WIDE + 11] - m[:, WIDE - 1:WIDE + 2]) > .25 and np.median(L[y + 4:y + 9, 5] - L[y + 4:y + 9, 6:8].min(1)) > .12: out.append((x, y0 - 3 + y + 2, h)); y += h; continue          # both sides: no description lies over it
            y += 1
    rows = [[q[1] for q in out if abs(q[1] - c[1]) < 4] for c in out]; return [(x, sorted(r)[len(r) // 2], h) for (x, _, h), r in zip(out, rows)]          # the cells of a row stand at one height


def _lines(g, x, y, h, wide=WIDE - 1):
    """The name in a cell, bright on black, cut close to its letters. -> [picture of each line]; a long name has two lines, which reach out of the cell"""
    a = g[max(0, y - 6):y + h + 9, x + ICON + 1:x + wide].astype(np.float32); top = np.percentile(a, 99.3); paper = np.median(a)
    if top - paper < 45: return []
    ink = np.clip((a - paper - .25 * (top - paper)) * 255 / (.7 * (top - paper)), 0, 255).astype(np.uint8); rows = (ink > 110).sum(1); return [p for p in (_cut(ink[i:j]) for i, j in _runs(rows)) if p is not None]


def _runs(rows):
    on = np.r_[0, (rows > 1).astype(np.int8), 0]; e = np.flatnonzero(np.diff(on)); r = [[int(i), int(j)] for i, j in zip(e[::2], e[1::2])]; out = []
    for i, j in r:                                                          # marks above and below Thai letters belong to their line
        if out and (i - out[-1][1] <= 3 and j - out[-1][0] <= 30): out[-1][1] = j
        else: out.append([i, j])
    return [(i, j) for i, j in out if j - i >= 9]


def _cut(ink):
    on = np.flatnonzero((ink > 110).any(0)); return ink[:, on[0]:on[-1] + 1] if len(on) and on[-1] - on[0] > 12 else None


def alike(a, b):
    """The same word? One may be a pixel larger or lie a pixel off."""
    if abs(a.shape[0] - b.shape[0]) > 2 or abs(a.shape[1] - b.shape[1]) > 2: return False
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    if a.shape == b.shape and _same(a, b): return True
    c = a[:h, :w]; q = cv2.copyMakeBorder(b, 1, 1, 1, 1, cv2.BORDER_CONSTANT); _, m, _, p = cv2.minMaxLoc(cv2.matchTemplate(q, c, cv2.TM_CCOEFF_NORMED)); return m > .9 and _same(q[p[1]:p[1] + h, p[0]:p[0] + w], c)


class Exchange:
    def __init__(self, ocr, file=None, language=''):
        self.ocr, self.file, self.language, self.at, self.fresh, self.dirty, self.seen, self.moved = ocr, file, language, None, [], False, [], False; self.last, self.left = None, 0          # last: where the cross was, left: names not read yet
        self.known = {}                                                       # known: width -> [[pictures of the lines, name, tries]]
        try: self._load()
        except Exception as e: self.fresh.append(f'saved names not used: {e!r}')

    # ---- names that were read before -----------------------------------------------------------------------------
    def _load(self):
        if not self.file or not os.path.exists(self.file): return
        with np.load(self.file, allow_pickle=False) as z:
            if str(z['made']) != f'{FORMAT} {self.language}': return
            self.last = tuple(int(v) for v in z['at']) or None; names, count, size, data = z['names'], z['count'], z['size'], z['data']; k = o = 0
            for n, c in zip(names, count):
                p = []
                for h, w in size[k:k + c]: p.append(data[o:o + int(h) * int(w)].reshape(int(h), int(w))); o += int(h) * int(w)
                k += int(c); self._keep([p, str(n), 0])

    def save(self):
        if not self.dirty or not self.file: return
        self.dirty = False; E = [e for l in self.known.values() for e in l if e[1]]; P = [p for e in E for p in e[0]]; t = self.file + '.tmp'
        with open(t, 'wb') as f: np.savez_compressed(f, made=f'{FORMAT} {self.language}', at=np.array(self.last or (), int), names=np.array([e[1] for e in E]), count=np.array([len(e[0]) for e in E]), size=np.array([p.shape for p in P]), data=np.concatenate([p.ravel() for p in P]) if P else np.zeros(0, np.uint8))
        os.replace(t, self.file)

    def _keep(self, e): self.known.setdefault(e[0][0].shape[1], []).append(e)

    def _find(self, L):
        w = L[0].shape[1]
        for d in (0, -1, 1, -2, 2):
            for e in self.known.get(w + d, ()):
                if len(e[0]) == len(L) and all(alike(a, b) for a, b in zip(L, e[0])): return e

    # ---- reading --------------------------------------------------------------------------------------------------
    def read(self, img, at, index):
        """-> [dict(name, x, y, w, h)], the place of the icon of every cell whose name is known, or None: this window is not open. at: the red cross, or None when it cannot be seen"""
        p = next((p for p in (at, self.at, self.last) if p and field(img, p)), None); box = p is not None; p = p or self.at
        if not p: return None
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); C = cells(g, p)
        if len(C) < (1 if box else 3): self.at = None; self.seen = []; return None          # a description may hide the field, but not all the rest
        if self.last != p: self.last = p; self.dirty = True
        self.at = p; todo, got, self.left = [], [], 0
        for x, y, h in C:
            L = _lines(g, x, y, h, 196 if x - p[0] in PAIR else WIDE - 1)          # a star ends the frame of the favourites
            if not L or len(L) > 2: continue
            e = self._find(L)
            if e is None: e = [[p.copy() for p in L], None, 0]; self._keep(e)
            if not e[1] and e[2] < 3 and all(e is not t for t in todo):
                if len(todo) < AT_ONCE: todo.append(e)
                else: self.left += 1
            got.append((e, x, y, h))
        if todo: self._names(todo, index)
        if sum(map(len, self.known.values())) > 3000: self.known = {w: [e for e in l if e[1]][-60:] for w, l in self.known.items()}
        self.moved = [(x, y) for x, y, h in C] != self.seen; self.seen = [(x, y) for x, y, h in C]
        return [dict(name=e[1], x=x, y=y, w=ICON, h=h) for e, x, y, h in got if e[1]]

    def _names(self, todo, index):
        def look(E, m):
            P = [cv2.cvtColor(255 - cv2.copyMakeBorder(p, m, m, 2 * m, 2 * m, cv2.BORDER_CONSTANT), cv2.COLOR_GRAY2BGR) for e in E for p in e[0]]; T = [t[0].strip() for t in self.ocr.read(P, 2)]; out = []
            for e in E: out.append(' '.join(T[:len(e[0])])); T = T[len(e[0]):]
            return out
        sure = []
        for e, t in zip(todo, look(todo, 4)):
            e[2] += 1; n = index.find(t)
            if n and index.is_exact(t): e[1] = n; self.dirty = True
            else: sure.append((e, t, n))
        if sure:                                                                # not letter by letter: a second look has to say the same
            for (e, a, n), b in zip(sure, look([s[0] for s in sure], 7)):
                m = index.find(b)
                if m and (index.is_exact(b) or m == n): e[1] = m; self.dirty = True
                self.fresh.append(f'{a} | {b} -> {e[1]}')
