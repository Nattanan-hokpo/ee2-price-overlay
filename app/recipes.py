"""The list of rune combinations: strips of paper one above the other, runes on the left, "3x Regal Orb" in dark letters at the right end.
All strips are found and read at once. What has been read is known again by its picture, also after a restart of the program, so it is there at once the next time."""
import os, re
import numpy as np, cv2

HIGH, TALL = (33, 43), (66, 80)                  # height of a strip, and of a row with two of them
COUNT = re.compile(r'^(.{0,8}?)([0-9IilL|!]{1,4})\s*[xX×%]{1,2}\s*(\S.*)$')          # the edge of a rune can stand before the number; "1x" is also read as "IXx", "I1x" or "1%"
FORMAT, LOOKS = 1, ((3, 9), (5, 7), (4, 11))          # LOOKS: margins around the text, other ones each time, for the same picture is always read in the same way


def count(t):
    """"3x Regal Orb" -> (the numbers it can be, is it sure, the rest) or None"""
    m = COUNT.search(t)
    if not m: return None
    left, raw, rest = m.groups()
    if raw.isdigit() and (not left or left[-1].isspace()): return {int(raw)}, True, rest
    raw = re.sub(r'\D', '1', raw); return {int(q) for q in (raw, raw[1:]) if q and len(q) < 4 and int(q)}, False, rest          # a stroke may be a 1 or nothing


def _rows(v, low):
    """v: brightness of the paper column, one value for each line of the picture; below low it is no paper. -> [[(y0, y1)] or [(y0, y1), (y0, y1)]] for each row
    With many runes a row is two strips high: runes in the upper one, the text in the lower one, and hardly a line between them."""
    p = cv2.morphologyEx((v > low).astype(np.uint8).reshape(-1, 1), cv2.MORPH_CLOSE, np.ones((5, 1), np.uint8)).ravel()          # the frames of the runes are thin dark lines
    q = np.flatnonzero(np.diff(np.r_[0, p, 0].astype(np.int8))); out = []
    for y, z in zip(q[::2].tolist(), q[1::2].tolist()):
        if z - y < HIGH[0]: continue
        a, b = .8 * np.median(v[y + 6:y + 14]), .8 * np.median(v[z - 14:z - 6])          # the frame above the first row is nearly as bright as low: the paper itself says where it begins
        y += next((i for i in range(6) if v[y + i] >= a), 0); z -= next((i for i in range(6) if v[z - 1 - i] >= b), 0)
        if HIGH[0] <= z - y <= HIGH[1]: out.append([(y, z)])
        elif TALL[0] <= z - y <= TALL[1]: m = y + 37 + int(np.argmin(v[y + 37:y + 43])); out.append([(y, m), (m + 1, z)])
    return out


def _paper(img, g, x0, y, z):
    """Is this paper, a little yellow? -> where it really ends (the run may have gone on, or stopped at a letter) or None
    Beyond the end all of it is dark; the marks above Thai letters are dark in some lines only."""
    t = np.maximum(np.percentile(g[y + 2:y + 9, x0:x0 + 560], 80, 0), np.percentile(g[z - 8:z - 2, x0:x0 + 560], 80, 0)); low = t < .8 * np.median(t[8:200]); end = np.flatnonzero(low[100:-2] & low[101:-1] & low[102:])
    if not len(end): return None
    x1 = x0 + 100 + int(end[0]); c = np.median(img[y + 3:y + 9, x0 + 8:x1 - 12].reshape(-1, 3), 0); return x1 if 6 < c[2] - c[0] < 60 and c[2] >= c[1] >= c[0] else None


def strips(img):
    """-> [(x0, x1, y0, y1)] of the strips, x0: about where the free part right of the runes begins. img: BGR at a height of 1080."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); m = (g[:, ::4] > 142).astype(np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, 5), np.uint8)), cv2.MORPH_OPEN, np.ones((1, 70), np.uint8))          # bright without a gap for 280 pixels: above and below the letters
    if not m.any(): return []
    e = np.diff(np.pad(m, ((0, 0), (1, 1))).astype(np.int8), axis=1); at, a = np.nonzero(e == 1); a, b = a * 4, np.nonzero(e == -1)[1] * 4; ok = b - a < 560; at, a, b = at[ok], a[ok], b[ok]; out = []
    while len(b):
        k = np.bincount(b // 4); r = int((k[:-1] + k[1:]).argmax() if len(k) > 1 else 0) * 4; near = np.abs(b - r - 2) <= 8
        if near.sum() < 6: break
        x1 = int(np.median(b[near])); x0 = max(x1 - 330, int(np.percentile(a[near], 60))); v = np.percentile(g[:, x0 + 8:x1 - 12:3], 62, 1); low = .76 * np.median(v[at[near]]); at, a, b = at[~near], a[~near], b[~near]          # low: between the paper and the page, on a bright screen and on a dark one
        for row in _rows(v, low):
            E = [_paper(img, g, x0, *s) for s in row]
            if None in E or max(E) - min(E) > 6 or E[-1] < 330: continue
            x1 = E[-1]; y, z = row[0][0], row[-1][1]                          # darker right above and below
            if np.median(g[max(0, y - 4):y - 1, x0 + 8:x1 - 12]) < .8 * np.median(v[y + 2:y + 10]) and np.median(g[z + 1:z + 4, x0 + 8:x1 - 12]) < .8 * np.median(v[z - 10:z - 2]): out += [(x1 - 330, x1, *s) for s in row]
    out = sorted(out, key=lambda t: t[2]); return [t for i, t in enumerate(out) if not any(abs(o[1] - t[1]) < 12 and o[2] < t[3] and t[2] < o[3] for o in out[:i])]


def _word(g, x0, x1, y0, y1):
    """The text at the right end of a strip, black on white. -> (picture, its left edge) or None"""
    a = max(0, x1 - 400); c = g[y0 + 4:y1 - 4, a:x1 - 4].astype(np.float32); paper = np.percentile(c, 70); ink = np.clip((paper - 22 - c) * 255 / max(60., paper - 40), 0, 255).astype(np.uint8)
    on = np.flatnonzero((ink > 90).sum(0) > 1); on = on[on < ink.shape[1] - 1]
    if not len(on) or on[-1] < ink.shape[1] - 40: return None
    gap = np.flatnonzero(np.diff(on) > 15); l = int(on[gap[-1] + 1]) if len(gap) else int(on[0]); return (ink[:, max(0, l - 5):on[-1] + 5], a + l) if on[-1] - l > 30 else None


def _same(a, b): return a.shape == b.shape and float(cv2.blur(cv2.absdiff(a, b), (4, 5)).max()) < 60


class Recipes:
    def __init__(self, ocr, file=None, language=''):
        self.ocr, self.file, self.language, self.fresh, self.dirty = ocr, file, language, [], False
        self.known = {}                                                       # shape of the picture -> [[picture, name, count, tries, [what was read]]]
        try: self._load()
        except Exception as e: self.fresh.append(f'saved rows not used: {e!r}')

    def _load(self):
        if not self.file or not os.path.exists(self.file): return
        with np.load(self.file, allow_pickle=False) as z:
            if str(z['made']) != f'{FORMAT} {self.language}': return
            data, o = z['data'], 0
            for n, c, (h, w) in zip(z['names'], z['count'], z['size'].tolist()): self._keep([data[o:o + h * w].reshape(h, w), str(n), int(c), 0, []]); o += h * w

    def save(self):
        if not self.dirty or not self.file: return
        self.dirty = False; E = [k for l in self.known.values() for k in l if k[1]]; t = self.file + '.tmp'
        with open(t, 'wb') as f: np.savez_compressed(f, made=f'{FORMAT} {self.language}', names=np.array([k[1] for k in E]), count=np.array([k[2] for k in E], int), size=np.array([k[0].shape for k in E], int).reshape(-1, 2), data=np.concatenate([k[0].ravel() for k in E]) if E else np.zeros(0, np.uint8))
        os.replace(t, self.file)

    def _keep(self, k): self.known.setdefault(k[0].shape, []).append(k)

    def read(self, img, index):
        """-> ([dict(name, n, x, y, w, h)], the part of the picture they are in (x, y, w, h) or None). index: names.NameIndex"""
        S = strips(img)
        if not S: return [], None
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); new, rows = [], []
        for i, (x0, x1, y0, y1) in enumerate(S):
            w = None if any(abs(o[1] - x1) < 12 and 0 <= o[2] - y1 <= 3 for o in S[i + 1:]) else _word(g, x0, x1, y0, y1)          # the upper half of a row has only runes
            if not w: continue
            k = next((k for k in self.known.get(w[0].shape, ()) if _same(k[0], w[0])), None)
            if k is None: k = [w[0].copy(), None, 0, 0, []]; self._keep(k)
            if not k[1] and k[3] < len(LOOKS) and all(k is not q for q in new): new.append(k)
            rows.append((k, w[1], x1, y0, y1))
        for t in sorted({k[3] for k in new}): self._names([k for k in new if k[3] == t], index, LOOKS[t])
        if sum(map(len, self.known.values())) > 1500: self.known = {s: [k for k in l if k[1]][-20:] for s, l in self.known.items()}
        res = [dict(name=k[1], n=k[2], x=a, y=y0, w=b - a, h=y1 - y0) for k, a, b, y0, y1 in rows if k[1]]
        return (res, (min(s[1] for s in S) - 500, S[0][2] - 6, 512, S[-1][3] - S[0][2] + 12)) if res else ([], None)

    def _names(self, new, index, look):
        """Reads each text in two sizes. A count only counts when two readings agree, or a third look at the number alone settles it."""
        for m in look:
            P = [cv2.cvtColor(255 - cv2.copyMakeBorder(k[0], m, m, m + 3, m + 3, cv2.BORDER_CONSTANT), cv2.COLOR_GRAY2BGR) for k in new]
            for k, q in zip(new, self.ocr.read(P, 2)): k[4].append(q[0].strip())
        for k in new:
            k[3] += 1; C = [(index.find(c[2]), *c[:2]) for c in map(count, k[4]) if c]; N = [n for n, _, _ in C if n]; name = max(N, key=N.count) if N else None; C = [(o, s) for n, o, s in C if not n or n == name]
            if name:
                sure = [o for o, s in C if s]; both = set.intersection(*(o for o, _ in C)) if C else set(); n = both if len(C) > 1 and len(both) == 1 and (sure or both == {1}) else set()
                if not n: c = self._count(k[0]); n = c & (set.union(*sure) if sure else both)
                if len(n) == 1: k[1], k[2] = name, n.pop(); self.dirty = True
            self.fresh.append(' | '.join(k[4][-2:]) + f' -> {k[2]} x {k[1]}')
            if k[1]: k[4] = []

    def _count(self, ink):
        """The number before the first space, read on its own. -> {number} or nothing"""
        on = np.flatnonzero(ink.max(0) > 90); gap = np.flatnonzero(np.diff(on) > 5)
        if not len(gap): return set()
        p = cv2.resize(255 - ink[:, :on[gap[0]] + 4], None, fx=1.35, fy=1, interpolation=cv2.INTER_CUBIC); t = self.ocr.read([cv2.cvtColor(cv2.copyMakeBorder(p, 3, 3, 8, 8, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)], 1, '0123456789xX')[0][0]
        m = re.fullmatch(r'(\d{1,3})[xX]+', t.strip()); return {int(m.group(1))} if m else set()
