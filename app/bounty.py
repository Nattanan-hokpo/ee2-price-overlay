"""The world map while the maps of a Rite of the Nameless are chosen: "Foretold Bounty: Chaos Orb 4x" on black labels, in small violet letters.
Two parts of the text are underlined, the words in front and the name of the item, with the picture of the item between them. These lines are looked for: no other text has such a pair.
Names and counts are read once and then known by their picture, as in recipes.py."""
import difflib, re
import numpy as np, cv2
from names import norm
from recipes import LOOKS, Recipes, _same

WORDS = 'รางวัลที่ทำนายไว้', 'Foretold Bounty'
UP, DOWN = 21, 4                                   # the label around the line, in pixels
STEP, HEAD, GAP = 8, (55, 130), (18, 62)          # HEAD: length of the first line; GAP: from there to the second
FRONT, NUM = '#', '='                              # stand for a name in the memory of pictures: the words in front, and a count


def _violet(c):
    c = c.astype(np.int16); b, g, r = c[..., 0], c[..., 1], c[..., 2]; d = b - np.maximum(g, r)
    return (b > 70) & (np.abs(g - r) * 8 < b + 32) & (d * 10 > b) & (d * 2 < b)


def _runs(m, least, close=3):
    """-> [(first, last)] of the stretches in a row of yes and no; holes up to close do not count"""
    q = np.flatnonzero(m)
    if not len(q): return []
    k = np.flatnonzero(np.diff(q) > close + 1); return [(int(a), int(b)) for a, b in zip(q[np.r_[0, k + 1]], q[np.r_[k, len(q) - 1]]) if b - a + 1 >= least]


def lines(img):
    """-> [(y, x0, x1)] of thin violet lines on something dark"""
    t = img[:, ::STEP].copy(); b, g, r = cv2.split(t); top = cv2.max(g, r); v = cv2.max(top, b); d = cv2.subtract(b, top); m = np.zeros(v.shape, np.uint8); half = cv2.convertScaleAbs(v, alpha=.5)
    m[3:-3] = (v[:-6] < half[3:-3]) & (v[6:] < half[3:-3]) & (d[3:-3] > 7) & (b[3:-3] > 70) & (cv2.absdiff(g, r)[3:-3] < 36); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((1, 4), np.uint8)); out = []          # every 8th column first
    for y in np.flatnonzero(m.any(1)).tolist():
        row = img[y]; f = _violet(row)
        for a, b in _runs(f, 36):
            s = float(np.median(row[a:b + 1, 0])); q = np.flatnonzero(row[a:b + 1, 0] > .7 * s); a, b = a + int(q[0]), a + int(q[-1])
            if b - a > 35 and m[y, a // STEP:b // STEP + 1].any(): out.append((s, y, a, b))
    out.sort(reverse=True); return [q[1:] for i, q in enumerate(out) if not any(abs(o[1] - q[1]) < 3 and o[2] < q[3] and q[2] < o[3] for o in out[:i])]


def labels(img):
    """-> [(y, (x0, x1) of the words, (x0, x1) of the name, right edge, is there something after the name)]"""
    L, out = lines(img), []
    for y, a, b in L:
        if not HEAD[0] <= b - a <= HEAD[1] or y < UP or y + DOWN >= len(img): continue
        n = min((q for q in L if abs(q[0] - y) < 2 and GAP[0] <= q[1] - b <= GAP[1]), key=lambda q: q[1], default=None)
        if not n: continue
        c = img[y - UP + 1:y + DOWN]; v = c.max(2); dark = np.percentile(v[:, a:b], 25)
        if dark > 60: continue
        e = n[2] + 1; far = v[:, e:e + 90]; rim = np.minimum(far[-3:].max(0), far[:2].max(0)); out_ = _runs(rim > dark + 14, 3, 0); edge = out_[0][0] if out_ else far.shape[1]          # the label ends where the scenery begins
        ink = np.flatnonzero((_violet(c[2:-4, e:e + edge]) & (far[2:-4, :edge] > dark + 60)).any(0)); ink = ink[ink > 1]; last = 0
        for q in ink.tolist():
            if q - last > 12: break
            last = q
        x1 = e + last + 3
        if a < 4 or x1 > img.shape[1] - 6 or any(q is not n and abs(q[0] - y) <= UP + DOWN and q[2] > n[2] + 4 and q[1] - 9 <= x1 <= q[2] + 9 for q in L): continue          # cut off by the edge of the picture, or another label may lie over its end: "Chaos Orb" could be the beginning of something else
        out.append((y, (a, b), n[1:], x1, last > 6))
    return out


def _pic(img, y, x0, x1):
    """The letters above the line, white on black."""
    c = img[y - UP + 2:y - 1, max(0, x0):x1].max(2).astype(np.float32); d = np.percentile(c, 25) + 20; return np.clip((c - d) * 255 / max(50., np.percentile(c, 97) - d), 0, 255).astype(np.uint8)


class Bounties(Recipes):
    def _keep(self, k):
        if len(k) < 6: k.append(k[1] if k[1] in (FRONT, NUM) else None)          # from the file
        super()._keep(k)

    def read(self, img, index):
        """-> [dict(name, n, x, y, w, h)]; index: names.NameIndex"""
        L, new = labels(img), []; front = [self._known(_pic(img, y, a - 1, b + 2), FRONT, new) for y, (a, b), *_ in L]; self._look(new, index); new, res = [], []
        for f, (y, (a, b), (c, d), e, more) in zip(front, L):
            if not f[1]: continue          # other underlined words, in the description of an item
            k = self._known(_pic(img, y, c - 2, d + 3), None, new)
            m = self._known(_pic(img, y, d + 2, e) if more else _pic(img, y, b + 5, c - 21), NUM, new) if more or c - b > 36 else None          # English has the number in front of the picture
            res.append((k, m, dict(x=a - 3, y=y - UP, w=e - a + 4, h=UP + DOWN + 1)))
        self._look(new, index)
        if sum(map(len, self.known.values())) > 900: self.known = {s: [k for k in l if k[1]][-20:] for s, l in self.known.items()}
        return [dict(q, name=k[1], n=m[2] if m else 1) for k, m, q in res if k[1] and (not m or m[1])]

    def _known(self, pic, kind, new):
        k = next((k for k in self.known.get(pic.shape, ()) if k[5] == kind and (_alike if kind == NUM else _same)(k[0], pic)), None)
        if k is None: k = [pic.copy(), None, 0, 0, [], kind]; self._keep(k)
        if not k[1] and k[3] < len(LOOKS) and all(k is not q for q in new): new.append(k)
        return k

    def _look(self, new, index):
        """Every text is read in two sizes. A count, and a name that is not letter by letter the one in the list, needs two readings that agree."""
        for t in sorted({k[3] for k in new}):
            now = [k for k in new if k[3] == t]
            for m in LOOKS[t]:
                P = [cv2.cvtColor(cv2.copyMakeBorder(k[0], m, m, m + 5, m + 5, cv2.BORDER_CONSTANT), cv2.COLOR_GRAY2BGR) for k in now]
                for k, q in zip(now, self.ocr.read(P, 4)): k[4].append(q[0].strip())
        for k in new:
            k[3] += 1; T = k[4]
            if k[5] == FRONT: ok = any(difflib.SequenceMatcher(None, norm(t), norm(w)).ratio() > .75 for t in T for w in WORDS); k[1] = FRONT if ok else None
            elif k[5] == NUM:
                N = [int(m.group(1)) for m in (re.match(r'\D?(\d{1,3})(?!\d)', t) for t in T) if m and int(m.group(1))]; one = self._digits(k[0]); N += [one] if one else []
                best = max(N, key=N.count) if N else 0
                if best and N.count(best) > 1 and N.count(best) * 3 >= len(N) * 2: k[1], k[2] = NUM, best
            else:
                N = [index.find(t) for t in T]; sure = [index.find(t) for t in T if index.is_exact(t)]; G = [n for n in N if n]; best = max(sure or G, key=(sure or G).count) if G else None
                if best and (sure and len(set(sure)) == 1 or G.count(best) > 1 and len(set(G)) == 1): k[1], k[2] = best, 1
            if k[1]: self.dirty = True
            self.fresh.append(' | '.join(T[-2:]) + f' -> {k[2] if k[5] == NUM else k[1]}')
            if k[1]: k[4] = []

    def _digits(self, ink):
        """The number before the first space, read on its own -> number or 0"""
        on = np.flatnonzero(ink.max(0) > 90); gap = np.flatnonzero(np.diff(on) > 3); p = ink[:, max(0, on[0] - 2):(on[gap[0]] if len(gap) else on[-1]) + 3] if len(on) else ink
        t = self.ocr.read([cv2.cvtColor(cv2.copyMakeBorder(p, 4, 4, 10, 10, cv2.BORDER_CONSTANT), cv2.COLOR_GRAY2BGR)], 1, True)[0][0]; return int(t) if t and len(t) < 4 else 0


def _alike(a, b): return a.shape == b.shape and float(cv2.blur(cv2.absdiff(a, b), (3, 3)).max()) < 50          # for counts: 6 and 8 differ in one stroke
