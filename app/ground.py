"""Item labels on the ground: flat coloured boxes. Finds the boxes, reads them, matches the name."""
import re, time
import numpy as np, cv2

RUN = 44          # shortest label edge that counts
S = 2             # only every S-th column is looked at to find the edges


def _runs(m):
    """Horizontal runs of at least RUN pixels, every row on its own -> x, y, w (sorted by y)."""
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((1, RUN // S), np.uint8))
    e = np.diff(np.pad(m, ((0, 0), (1, 1))).astype(np.int8), axis=1); y, a = np.nonzero(e == 1); b = np.nonzero(e == -1)[1]
    return a * S, y, (b - a) * S


def _frames(img, thin, mask):
    """Labels with a border: one-pixel lines in one colour above and below, solid lines left and right."""
    mx = lambda d: cv2.max(cv2.max(d[:, :, 0], d[:, :, 1]), d[:, :, 2])
    v = mx(cv2.absdiff(thin[2:], thin[:-2])) > 28            # differs from the pixel two rows away, both ways
    line = np.zeros(thin.shape[:2], np.uint8); line[2:-2] = v[2:] & v[:-2]
    line[:, 1:] &= (mx(cv2.absdiff(thin[:, 1:], thin[:, :-1])) <= 26)
    if mask is not None: line &= mask
    runs = [(int(x), int(y), int(w)) for x, y, w in zip(*_runs(cv2.morphologyEx(line, cv2.MORPH_CLOSE, np.ones((1, 5), np.uint8))))]; out = []
    col = [np.median(img[y, x + 2:x + w - 2].astype(int), 0) for x, y, w in runs]
    for i, (ax, ay, aw) in enumerate(runs):
        if col[i].max() < 45: continue
        for j in range(i + 1, len(runs)):
            bx, by, bw = runs[j]; dy = by - ay
            if dy > 48: break
            if dy < 19 or min(ax + aw, bx + bw) - max(ax, bx) < RUN - 8 or np.abs(col[i] - col[j]).max() > 60: continue
            # the vertical sides are pure, the horizontal ones can be blended with the scenery by half a pixel
            x0, x1 = max(0, min(ax, bx) - 10), min(img.shape[1], max(ax + aw, bx + bw) + 10)
            c = img[ay + 2:by - 1, x0:x1].astype(np.int16); s = np.flatnonzero((np.abs(c - np.maximum(col[i], col[j])).max(2) < 60).mean(0) > .88) + x0
            hit = False
            for l, r in zip(s[:-1], s[1:]):
                if r - l >= RUN and max(ax, bx) - 10 < r and l < min(ax + aw, bx + bw) + 10:
                    bb = (int(l), ay, int(r - l + 1), dy + 1); hit = True
                    if not any(abs(o[0] - bb[0]) < 4 and abs(o[1] - ay) < 4 for o in out): out.append(bb)
            if hit: break
    return out


def _bars(m):
    """Runs with the same ends on 3 to 22 consecutive rows, joined -> [(x, y, w, h)]."""
    x, y, w = _runs(m); o = np.lexsort((y, w, x)); x, y, w = x[o], y[o], w[o]
    if not len(x): return []
    new = np.concatenate(([True], (np.diff(x) != 0) | (np.diff(w) != 0) | (np.diff(y) != 1))); a = np.flatnonzero(new); h = np.diff(np.append(a, len(x)))
    k = (h >= 3) & (h <= 22); a, h = a[k], h[k]
    return sorted(((int(x[i]), int(y[i]), int(w[i]), int(n)) for i, n in zip(a, h)), key=lambda b: b[1])


def _alike(c, ca):
    """Is it the background colour ca? The game shades its labels towards the edges, so the colour may be a little darker or brighter."""
    c = np.asarray(c, np.float32); m = max(float(np.max(ca)), 1.); k = np.clip(c.max(-1, keepdims=True) / m, .7, 1.25) if m > 40 else 1.
    return np.abs(c - k * np.asarray(ca, np.float32)).max(-1) <= 9


def find_boxes(img, tol=3, mask=None):
    """-> [(x, y, w, h)] of the item labels in a picture of the game."""
    thin = img[:, ::S].copy(); mask = None if mask is None else mask[:, ::S].copy()
    out = []
    # labels with a solid background: flat colour above and below the text
    d = cv2.absdiff(thin[:, 1:], thin[:, :-1]); d = cv2.max(cv2.max(d[:, :, 0], d[:, :, 1]), d[:, :, 2]); m = (d <= tol).astype(np.uint8)
    if mask is not None: m &= mask[:, 1:]
    bars = []
    for x, y, w, h in _bars(m):
        ca = np.median(img[y + h // 2, x + 2:x + w - 2].astype(int), 0)
        while h > 3 and (_alike(img[y, x + 4:x + w - 4:4], ca).mean() < .6 if ca.max() > 40 else np.abs(img[y, x + 4:x + w - 4:4].astype(int) - ca).max(1).mean() > 4): y += 1; h -= 1      # the border row itself
        row = _alike(img[y + h // 2], ca); a, b = x, x + w - 1                       # the exact ends: only every S-th column was looked at
        while a > 0 and x - a < 4 and row[a - 1]: a -= 1
        while b < len(row) - 1 and b - x - w < 3 and row[b + 1]: b += 1
        while a < b and not row[a]: a += 1
        while a < b and not row[b]: b -= 1
        bars.append((a, y, b - a + 1, h, ca))
    for k, (x, y, w, h, ca) in enumerate(bars):
        # the margins left and right of the text keep the colour down to the bottom edge; they are only 3 or 4 pixels wide
        n = [int(np.append(np.flatnonzero(~_alike(img[y:y + 52, a:a + 2], ca).all(1)), 99)[0]) for a in (x + 1, x + w - 3)]; H = min(n) if abs(n[0] - n[1]) <= 1 else 0
        if not H and 19 <= max(n) <= 50 and any(19 <= Y + h2 - y <= max(n) + 1 and abs(X - x) <= 2 and abs(W - w) <= 3 and _alike(cb, ca) for X, Y, W, h2, cb in bars[k + 1:]): H = max(n)       # a health bar covers one side: the strip below the text counts too
        if not 19 <= H <= 50 or w < 1.2 * H: continue
        if any(x < o[0] + o[2] and o[0] < x + w and y < o[1] + o[3] - 2 and o[1] + 2 < y + H for o in out): continue
        ink = np.mean(np.abs(img[y:y + H, x:x + w].astype(np.int16) - ca).max(2) > 60)
        if .04 < ink < .6: out.append((x, y, w, H))
    for x, y, w, h in _frames(img, thin, mask):        # what is left: labels one can see through, with a border
        if not any(x < o[0] + o[2] and o[0] < x + w and y < o[1] + o[3] - 2 and o[1] + 2 < y + h for o in out): out.append((x, y, w, h))
    return out


def unique(c):
    """Is this the label of a unique? Its text, border or background is the orange of uniques; the filters show the dearest in red on white. c: picture of the label"""
    c = c[2:-2, 2:-2].reshape(-1, 3).astype(np.float32); m = c.max(1); r, g, b = c[:, 2], c[:, 1], c[:, 0]
    orange = (m > 120) & (np.abs(g - .51 * r) < .1 * r) & (np.abs(b - .2 * r) < .12 * r); return bool(orange.mean() > .035 or (c.min(1) > 225).mean() > .5 and ((r > 200) & (g < 90) & (b < 90)).mean() > .02)


class Ground:
    COUNT = r'^\s*(\d[\d,.]*)\s*[xX×]\s*(.+)$'; FINE = re.compile(r'^\W*Superior\s+(?=\w)')          # FINE: stands before the name of an unidentified item with quality

    def __init__(self, ocr, index):
        self.ocr, self.index, self.known, self.fresh = ocr, index, [], []

    @staticmethod
    def _ink(c):
        """0..255 text strength: distance from the background colour, frame removed."""
        c = c[3:-3, 3:-3].astype(np.int16); bg = np.median(c.reshape(-1, 3), 0); d = np.abs(c - bg.astype(np.int16)).max(2)
        return np.clip((d - 40) * 255. / max(60, np.percentile(d, 97) - 40), 0, 255).astype(np.uint8)

    @classmethod
    def _sig(cls, c):
        g = cv2.resize(cls._ink(c), (72, 10), interpolation=cv2.INTER_AREA).astype(np.float32)
        g -= g.mean(); return (g / (np.linalg.norm(g) + 1e-3)).ravel()

    def read(self, img, mask=None, limit=14, tol=3, sure=(), now=None):
        """-> [dict(name, n, x, y, w, h)]; at most `limit` labels are read per call.
        sure: [(x, y, w, h, name, n)] labels that are being followed and need no reading."""
        boxes = find_boxes(img, tol, mask); res, new = [], []; now = time.monotonic() if now is None else now
        K = np.array([k[0] for k in self.known]) if self.known else None; wide = np.array([k[1] for k in self.known])
        for b in boxes:
            x, y, w, h = b; q = next((q for q in sure if abs(q[0] - x) < 12 and abs(q[1] - y) < 12 and abs(q[2] - w) < 12), None)
            if q: res.append(dict(name=q[4], n=q[5], x=x, y=y, w=w, h=h)); continue
            c = img[y:y + h, x:x + w]; s = self._sig(c); hit = None
            if K is not None:
                v = K @ s; v[np.abs(wide - w) > 4] = -1; j = int(v.argmax())
                if v[j] > .90: hit = self.known[j]
            if hit is None: new.append((b, s, c, None))
            elif hit[2] and not self._digits(hit): res.append(dict(name=hit[2], n=hit[3], x=x, y=y, w=w, h=h))
            elif hit[2] or now >= hit[5]: new.append((b, s, c, hit))              # "Level 8" and "Level 9" look the same here; and what could not be read is tried again
        new = sorted(new, key=lambda q: q[3] is not None and not q[3][2])[:limit]
        if new:
            for (b, s, c, old), (t, cf) in zip(new, self.ocr.read([self._prep(q[2]) for q in new], 4)):
                t = self.FINE.sub('', t.strip()); m = re.match(self.COUNT, t); n = int(re.sub(r'\D', '', m.group(1))) if m else 1
                name = self.index.find(m.group(2) if m else t) if cf > .5 else None
                if not name and cf > .4 and len(re.findall(r'[A-Za-z]', t)) > 5:      # nearly a name: read it once more in the original colours
                    t2 = self.ocr.read([cv2.copyMakeBorder(cv2.resize(c, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC), 2, 2, 4, 4, cv2.BORDER_REPLICATE)], 1)[0][0].strip(); t2 = self.FINE.sub('', t2)
                    m = re.match(self.COUNT, t2); n = int(re.sub(r'\D', '', m.group(1))) if m else 1; name = self.index.find(m.group(2) if m else t2); t += ' | ' + t2
                if name: res.append(dict(name=name, n=n, x=b[0], y=b[1], w=b[2], h=b[3]))
                if old and not old[2] and not name: old[4] += 1; old[5] = now + min(30, .3 * 2 ** old[4]); continue        # behind a health bar, in an explosion: soon again, then less often
                if old and old[2] and name: continue
                e = [s, b[2], name, n, 0, now + .3]
                at = next((i for i, k in enumerate(self.known) if k is old), None)                    # two labels can look like the same old one: the first has taken its place
                if at is None: self.known.append(e)
                else: self.known[at] = e
                if name or len(re.findall(r'[A-Za-z]', t)) > 7: self.fresh.append(f'{t} -> {n} x {name}')
            if len(self.known) > 400: self.known = self.known[-250:]
        return res

    @staticmethod
    def _digits(k): return k[3] != 1 or any(c.isdigit() for c in k[2])

    @classmethod
    def _prep(cls, c):
        return cv2.cvtColor(cv2.copyMakeBorder(cls._ink(c), 3, 3, 6, 6, cv2.BORDER_CONSTANT), cv2.COLOR_GRAY2BGR)
