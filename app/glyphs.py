"""Pixel templates for the stack counts (0-9) and tier numerals (I V X) the game draws on item icons."""
import os
import numpy as np, cv2
from paths import APP

FILE = os.path.join(APP, 'glyphs.npz')


class Glyphs:
    def __init__(self):
        z = np.load(FILE); self.t = {}
        for k in z.files:
            avg = z[k]                                  # (13, w + 2): glyph plus a one-pixel outline
            m = np.where(avg > 150, 1.0, np.where(avg < 85, .8, .15)).astype(np.float32)
            self.t[k] = (avg.astype(np.float32), m, float(m.sum()), avg.shape[1] - 2)

    def _maps(self, g, chars):
        out = {}
        for ch in chars:
            t, m, s, w = self.t[ch]
            out[ch] = np.sqrt(np.maximum(cv2.matchTemplate(g, t, cv2.TM_SQDIFF, mask=m), 0) / s)
        return out

    def _chain(self, maps, y, x, chars, right, limit):
        txt, errs = '', []
        while len(txt) < 6:
            best = None
            for ch in chars:
                E = maps[ch]; w = self.t[ch][3]
                rng = range(x, x + 1) if not txt else range(x, x + 3)
                for q in rng:
                    if 0 <= q < E.shape[1] and (best is None or E[y, q] < best[0]):
                        best = (float(E[y, q]), ch, q + w)
            if best is None or best[0] > limit:
                break
            txt += best[1]; errs.append(best[0]); x = best[2]
        return txt, (float(np.mean(errs)) if errs else 999.), x

    def count(self, cell, limit=62):
        """cell: BGR crop whose origin is the cell's top-left corner (at 1080p). Returns (int | None, error)."""
        g = cell[:26, :52].min(2).astype(np.float32); ch = '0123456789'; M = self._maps(g, ch); best = ('', 999.)
        for y in range(5, 12):
            if y >= M['0'].shape[0]: break
            for x in range(1, 9):
                if min(M[c][y, x] for c in ch) > limit: continue
                t, e, _ = self._chain(M, y, x, ch, None, limit)
                if t and t[0] != '0' and e - 6 * len(t) < best[1] - 6 * len(best[0]): best = (t, e)
        return (int(best[0]) if best[0] else None), best[1]

    def roman(self, cell, limit=62):
        """Tier numeral in the bottom right corner -> int (0 when there is none)."""
        g = cell[22:54].min(2).astype(np.float32); ch = 'IVX'; M = self._maps(g, ch); best = ('', 999.)
        for y in range(M['V'].shape[0]):
            for x in range(4, g.shape[1] - 5):
                if min(M[c][y, x] if x < M[c].shape[1] else 999 for c in ch) > limit: continue
                t, e, xe = self._chain(M, y, x, ch, None, limit)
                if t and xe >= g.shape[1] - 14 and e - 8 * len(t) < best[1] - 8 * len(best[0]): best = (t, e)
        v = {'I': 1, 'V': 5, 'X': 10}; n = 0; s = best[0]
        for i, c in enumerate(s):
            n += -v[c] if i + 1 < len(s) and v[s[i + 1]] > v[c] else v[c]
        return n, best[1]
