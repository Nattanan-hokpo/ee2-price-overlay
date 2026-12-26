"""The list of rune combinations: strips of paper one above the other, runes on the left, "3x Regal Orb" in dark letters at the right end.
All strips are found and read at once. What has been read is known again by its picture, so it is there at once the next time."""
import re
import numpy as np, cv2

HIGH, TALL = (33, 43), (66, 80)                  # height of a strip, and of a row with two of them
COUNT = re.compile(r'(?:^|\s)(\d{1,3})\s*[xX×]\s*(\S.*)$')


def _rows(v):
    """v: brightness of the paper column, one value for each line of the picture. -> [[(y0, y1)] or [(y0, y1), (y0, y1)]] for each row
    With many runes a row is two strips high: runes in the upper one, the text in the lower one, and hardly a line between them."""
    p = cv2.morphologyEx((v > 134).astype(np.uint8).reshape(-1, 1), cv2.MORPH_CLOSE, np.ones((5, 1), np.uint8)).ravel()          # the frames of the runes are thin dark lines
    q = np.flatnonzero(np.diff(np.r_[0, p, 0].astype(np.int8))); out = []
    for y, z in zip(q[::2].tolist(), q[1::2].tolist()):
        if HIGH[0] <= z - y <= HIGH[1]: out.append([(y, z)])
        elif TALL[0] <= z - y <= TALL[1]: m = y + 37 + int(np.argmin(v[y + 37:y + 43])); out.append([(y, m), (m + 1, z)])
    return out


def _paper(img, g, x0, y, z):
    """Is this paper, a little yellow? -> where it really ends (the run may have gone on, or stopped at a letter) or None"""
    t = np.median(g[y + 3:y + 9, x0:x0 + 560], 0); low = t < .8 * np.median(t[8:200]); end = np.flatnonzero(low[100:-2] & low[101:-1] & low[102:])
    if not len(end): return None
    x1 = x0 + 100 + int(end[0]); c = np.median(img[y + 3:y + 9, x0 + 8:x1 - 12].reshape(-1, 3), 0); return x1 if 6 < c[2] - c[0] < 60 and c[2] >= c[1] >= c[0] else None


def strips(img):
    """-> [(x0, x1, y0, y1)] of the strips, x0: about where the free part right of the runes begins. img: BGR at a height of 1080."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); m = (g[:, ::4] > 142).astype(np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, 5), np.uint8)), cv2.MORPH_OPEN, np.ones((1, 70), np.uint8))          # bright without a gap for 280 pixels: above and below the letters
    if not m.any(): return []
    e = np.diff(np.pad(m, ((0, 0), (1, 1))).astype(np.int8), axis=1); a, b = np.nonzero(e == 1)[1] * 4, np.nonzero(e == -1)[1] * 4; ok = b - a < 560; a, b = a[ok], b[ok]; out = []
    while len(b):
        k = np.bincount(b // 4); r = int((k[:-1] + k[1:]).argmax() if len(k) > 1 else 0) * 4; near = np.abs(b - r - 2) <= 8
        if near.sum() < 6: break
        x1 = int(np.median(b[near])); x0 = max(x1 - 330, int(np.percentile(a[near], 60))); a, b = a[~near], b[~near]
        for row in _rows(np.percentile(g[:, x0 + 8:x1 - 12:3], 62, 1)):
            E = [_paper(img, g, x0, *s) for s in row]
            if None in E or max(E) - min(E) > 6 or E[-1] < 330: continue
            x1 = E[-1]; y, z = row[0][0], row[-1][1]                          # darker right above and below
            if np.median(g[max(0, y - 4):y - 1, x0 + 8:x1 - 12]) < 128 and np.median(g[z + 1:z + 4, x0 + 8:x1 - 12]) < 128: out += [(x1 - 330, x1, *s) for s in row]
    out = sorted(out, key=lambda t: t[2]); return [t for i, t in enumerate(out) if not any(abs(o[1] - t[1]) < 12 and o[2] < t[3] and t[2] < o[3] for o in out[:i])]


def _word(g, x0, x1, y0, y1):
    """The text at the right end of a strip, black on white. -> (picture, its left edge) or None"""
    a = max(0, x1 - 400); c = g[y0 + 4:y1 - 4, a:x1 - 4].astype(np.float32); paper = np.percentile(c, 70); ink = np.clip((paper - 22 - c) * 255 / max(60., paper - 40), 0, 255).astype(np.uint8)
    on = np.flatnonzero((ink > 90).sum(0) > 1); on = on[on < ink.shape[1] - 1]
    if not len(on) or on[-1] < ink.shape[1] - 40: return None
    gap = np.flatnonzero(np.diff(on) > 15); l = int(on[gap[-1] + 1]) if len(gap) else int(on[0]); return (ink[:, max(0, l - 5):on[-1] + 5], a + l) if on[-1] - l > 30 else None


def _same(a, b): return a.shape == b.shape and float(cv2.blur(cv2.absdiff(a, b), (4, 5)).max()) < 60


class Recipes:
    def __init__(self, ocr): self.ocr, self.known, self.fresh = ocr, [], []          # known: [picture, name, count, tries]

    def read(self, img, index):
        """-> ([dict(name, n, x, y, w, h)], the part of the picture they are in (x, y, w, h) or None). index: names.NameIndex"""
        S = strips(img)
        if not S: return [], None
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); new, rows = [], []
        for i, (x0, x1, y0, y1) in enumerate(S):
            w = None if any(abs(o[1] - x1) < 12 and 0 <= o[2] - y1 <= 3 for o in S[i + 1:]) else _word(g, x0, x1, y0, y1)          # the upper half of a row has only runes
            if not w: continue
            k = next((k for k in self.known if _same(k[0], w[0])), None)
            if k is None: k = [w[0], None, 0, 0]; self.known.append(k)
            if not k[1] and k[3] < 3: k[3] += 1; new.append(k)
            rows.append((k, w[1], x1, y0, y1))
        if new: self._names(new, index)
        if len(self.known) > 200: self.known = self.known[-120:]
        res = [dict(name=k[1], n=k[2], x=a, y=y0, w=b - a, h=y1 - y0) for k, a, b, y0, y1 in rows if k[1]]
        return (res, (min(s[1] for s in S) - 500, S[0][2] - 6, 512, S[-1][3] - S[0][2] + 12)) if res else ([], None)

    def _names(self, new, index):
        """Reads each text twice, as it is and a little larger: a count only counts when both agree, or a third look at the number alone does."""
        P = [cv2.cvtColor(255 - cv2.copyMakeBorder(k[0], 3, 3, 6, 6, cv2.BORDER_CONSTANT), cv2.COLOR_GRAY2BGR) for k in new]; both = [[q[0].strip() for q in self.ocr.read(p, 2)] for p in (P, [cv2.copyMakeBorder(p, 6, 6, 4, 4, cv2.BORDER_REPLICATE) for p in P])]
        for k, a, b in zip(new, *both):
            m = [COUNT.search(t) for t in (a, b)]; name = next((n for n in (index.find(q.group(2)) for q in m if q) if n), None); n = {int(q.group(1)) for q in m if q}
            if name and n and not (len(n) == 1 and all(m)): n &= self._count(k[0])
            if name and len(n) == 1: k[1], k[2] = name, n.pop()
            self.fresh.append(f'{a} | {b} -> {k[2]} x {k[1]}')

    def _count(self, ink):
        """The number before the first space, read on its own. -> {number} or nothing"""
        on = np.flatnonzero(ink.max(0) > 90); gap = np.flatnonzero(np.diff(on) > 5)
        if not len(gap): return set()
        p = cv2.resize(255 - ink[:, :on[gap[0]] + 4], None, fx=1.35, fy=1, interpolation=cv2.INTER_CUBIC); t = self.ocr.read([cv2.cvtColor(cv2.copyMakeBorder(p, 3, 3, 8, 8, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)], 1, '0123456789xX')[0][0]
        m = re.fullmatch(r'(\d{1,3})[xX]+', t.strip()); return {int(m.group(1))} if m else set()
