"""Turn a frame of the game into priced items: stash tabs, inventory and labels on the ground."""
import os, re
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2
import icons
from icons import N, Fine, Matcher, cut, grid_cells
from glyphs import Glyphs
from panels import CELL, INV, STASH, Panels
from paths import DATA

COLOUR_W, MIN_SCORE, MIN_UNIQUE = 2.0, .70, .80
UN = 14                     # resolution per cell for items larger than one cell
GEM_CELL = 48.05


class Book:
    """Everything that depends on the price list: icon matchers and icon -> item rules."""

    def __init__(self, prices, decoys):
        self.by_icon, self.big, paths = {}, {}, {}
        for i in prices.items:
            p = os.path.join(DATA, i['icon'])
            if not os.path.exists(p): continue
            if i['w'] == i['h'] == 1:
                self.by_icon.setdefault(i['icon'], []).append(i); paths[i['icon']] = p
            else:
                self.by_icon.setdefault(i['icon'], []).append(i); self.big.setdefault((i['w'], i['h']), {})[i['icon']] = p
        self.gems = {k: v for k, v in paths.items() if any(re.match(r'Uncut .* \(Level', i['name']) for i in self.by_icon[k])}
        for f in decoys: paths['decoy:' + f] = f
        self.one = Matcher(list(paths.items())); self.fine = Fine(paths)
        self.multi = {k: Matcher(list(v.items()), *k, N=UN, counts=False) for k, v in self.big.items()}

    def resolve(self, icon, tier):
        """-> (name, approx, ref) of the item behind an icon, using the numeral drawn on it."""
        v = self.by_icon.get(icon)
        if not v: return None
        if v[0]['kind'] == 'x':
            if len(v) == 1: return v[0]['name'], False
            lv = {int(m.group(1)): i for i in v for m in [re.search(r'\(Level (\d+)\)', i['name'])] if m}
            if lv: return (lv[tier]['name'], False) if tier in lv else None
            tiers = {('Greater ' in i['name']) * 2 + ('Perfect ' in i['name']) * 3: i for i in v}
            if len(tiers) == len(v): return (tiers[tier]['name'], False) if tier in tiers else None
            return min(v, key=lambda i: i['value'])['name'], True
        good = [i for i in v if i.get('n', 0) >= 3 or i['kind'] == 't'] or v
        b = min(good, key=lambda i: i['value'])
        return b['name'], True


class Scanner:
    def __init__(self, ocr):
        self.ocr, self.gl, self.panels, self.book = ocr, Glyphs(), Panels(), None
        self.pool = ThreadPoolExecutor(4)

    # ---- cells -------------------------------------------------------------------------------------------------
    @staticmethod
    def occupied(cell):
        """cell: (N, N, 3) float32."""
        b, g, r = cell[..., 0], cell[..., 1], cell[..., 2]; mx = cell.max(2)
        tint = np.mean((b - np.maximum(g, r) > 12) | (r - np.maximum(g, b) > 16) | (g - np.maximum(r, b) > 14))
        return tint > .22 or np.percentile(mx, 96) > 72

    def _one(self, img, items):
        """items: [(x, y, size)] single slots. -> [None | dict]"""
        if not items: return []
        f = img.astype(np.float32)
        cells = np.array([grid_cells(img, x, y, s, 1, 1) for x, y, s in items]); out = []

        def fine(a):
            (x, y, s), m = a; top = m[0]
            if top[1] <= .5: return None
            if top[1] > .82 and top[1] - m[1][1] > .15: return top[1] - .03, top[0]
            x0, y0 = int(max(0, x - 6)), int(max(0, y - 6)); sub = f[y0:int(y + s + 7), x0:int(x + s + 7)]; best = None
            for k, v in m:
                if v < top[1] - .12: break
                a, c = self.book.fine.score(sub, x - x0, y - y0, s, k); q = a - COLOUR_W * c
                if k.startswith('decoy:'): q -= .04                    # same art as something with a price: trust the price
                if best is None or q > best[0]: best = (q, k)
            return best
        for (x, y, s), best in zip(items, self.pool.map(fine, zip(items, self.book.one.match(cells, 8)))):
            if best is None or best[0] < MIN_SCORE or best[1].startswith('decoy:'):
                out.append(None); continue
            cell = img[int(round(y)):int(round(y + s)), int(round(x)):int(round(x + s))]; v = self.book.by_icon[best[1]]
            tier = 0
            if len(v) > 1 and v[0]['kind'] == 'x':
                tier = self.gl.roman(cell)[0]
                if not tier: tier = self.gl.roman(np.dstack([cell[:, :, 2]] * 3))[0]          # red numerals
            r = self.book.resolve(best[1], tier)
            if r is None: out.append(None); continue
            n = 1
            if v[0]['kind'] == 'x': n = self.gl.count(cell)[0] or 1
            out.append(dict(name=r[0], approx=r[1], n=n, score=round(best[0], 3), kind=v[0]['kind'], low=24 if v[0]['kind'] == 't' else 16 if tier else 0))
        return out

    def grid(self, img, x0, y0, cols, rows, cache):
        """cache: dict kept per open tab; unchanged cells are not analysed again. -> list of items"""
        g = grid_cells(img, x0, y0, CELL, cols, rows); th = cache.setdefault('thumb', {}); res = cache.setdefault('res', {})
        occ = np.zeros((rows, cols), bool); todo = []
        for r in range(rows):
            for c in range(cols):
                a = cut(g, c, r)[1:-1, 1:-1]; occ[r, c] = self.occupied(a)
                t = cv2.resize(a, (8, 8), interpolation=cv2.INTER_AREA)
                if (r, c) in th and np.abs(th[r, c] - t).max() < 14: continue
                th[r, c] = t; res.pop((r, c), None)
                if occ[r, c]: todo.append((r, c))
        if todo:
            for (r, c), m in zip(todo, self._one(img, [(x0 + c * CELL, y0 + r * CELL, CELL) for r, c in todo])):
                res[r, c] = m
            cache['big'] = self._big(img, x0, y0, occ, {k for k, v in res.items() if v})
        for k in [k for k in res if not occ[k]]: res.pop(k)
        if todo or cache.get('occ') is None or (cache['occ'] != occ).any():
            if not todo: cache['big'] = [b for b in cache.get('big', []) if occ[b['r']:b['r'] + b['h'], b['c']:b['c'] + b['w']].all()]
        cache['occ'] = occ; items = []; used = np.zeros_like(occ)
        for (r, c), v in res.items():
            if v: items.append(dict(v, x=x0 + c * CELL, y=y0 + r * CELL, w=CELL, h=CELL)); used[r, c] = True
        for b in cache.get('big', []):
            items.append(dict(name=b['name'], approx=True, n=1, kind='u', score=b['score'], x=x0 + b['c'] * CELL, y=y0 + b['r'] * CELL,
                              w=b['w'] * CELL, h=b['h'] * CELL)); used[b['r']:b['r'] + b['h'], b['c']:b['c'] + b['w']] = True
        cache['unpriced'] = int((occ & ~used).sum())
        return items

    def _big(self, img, x0, y0, occ, taken):
        rows, cols = occ.shape; free = occ.copy()
        for k in taken: free[k] = False
        if not free.any(): return []
        g = grid_cells(img, x0, y0, CELL, cols, rows, N=UN); hits = []
        for (w, h), M in self.book.multi.items():
            pos = [(r, c) for r in range(rows - h + 1) for c in range(cols - w + 1) if free[r:r + h, c:c + w].all()]
            if not pos or not M.K: continue
            for (r, c), m in zip(pos, M.match(np.array([cut(g, c, r, w, h, UN) for r, c in pos]), 1)):
                if m[0][1] >= MIN_UNIQUE: hits.append((m[0][1] + .01 * w * h, r, c, w, h, m[0][0]))
        out = []
        for s, r, c, w, h, k in sorted(hits, reverse=True):
            if free[r:r + h, c:c + w].all():
                free[r:r + h, c:c + w] = False; n = self.book.resolve(k, 0)
                if n: out.append(dict(name=n[0], r=r, c=c, w=w, h=h, score=round(s, 3)))
        return out

    def slots(self, img, cache):
        """Special tabs (currency, essence, ...): free-standing slots, found by their background."""
        th = cache.setdefault('sthumb', {}); res = cache.setdefault('sres', {}); keys, todo = [], []
        for x, y, w, h in self.panels.slots(img):
            cx, cy = x + w / 2, y + h / 2; k = (round(cx / 8), round(cy / 8)); keys.append(k)
            t = cv2.resize(img[y:y + h, x:x + w], (8, 8), interpolation=cv2.INTER_AREA).astype(np.float32)
            if k in th and np.abs(th[k] - t).max() < 14: continue
            th[k] = t; todo.append((k, (cx - CELL / 2, cy - CELL / 2, CELL)))
        for (k, b), m in zip(todo, self._one(img, [b for _, b in todo])):
            res[k] = dict(m, x=b[0], y=b[1], w=CELL, h=CELL) if m else None
        for k in [k for k in res if k not in keys]: res.pop(k); th.pop(k, None)
        cache['unpriced'] = sum(v is None for v in res.values())
        return [v for v in res.values() if v]

    def gem_tab(self, img, cache):
        """The gem tab scrolls: every visible uncut gem is read, and the best count per gem level is remembered."""
        y0, y1, x0, x1 = 185, 752, 26, 622; reg = img[y0:y1, x0:x1]
        t = cv2.resize(reg, (60, 56), interpolation=cv2.INTER_AREA).astype(np.float32)
        if 'gthumb' in cache and np.abs(cache['gthumb'] - t).max() < 14: return cache['gitems']
        s = int(round(GEM_CELL)); pts = []
        for k, p in self.book.gems.items():
            r = icons.load_icon(p, 1, 1, s)
            if r is None: continue
            ref, a = r; a = a.copy(); a[int(s * .40):int(s * .92), int(s * .2):] *= .1
            m = cv2.matchTemplate(reg, np.clip(ref, 0, 255).astype(np.uint8), cv2.TM_CCOEFF_NORMED, mask=np.dstack([a.astype(np.float32)] * 3))
            m = np.nan_to_num(m, nan=-1, posinf=-1, neginf=-1)
            for y, x in zip(*np.where((m > .74) & (m == cv2.dilate(m, np.ones((15, 15)))))): pts.append((float(m[y, x]), x + x0, y + y0, k))
        items, used = [], []
        for sc, x, y, k in sorted(pts, reverse=True):
            if any(abs(x - a) < 24 and abs(y - b) < 24 for a, b in used): continue
            used.append((x, y)); lv = self.gl.roman(img[y - 2:y + s + 2, x - 2:x + s + 2])[0]; r = self.book.resolve(k, lv)
            if r: items.append(dict(name=r[0], approx=False, n=1, kind='x', low=16, score=round(sc, 3), x=x, y=y, w=s, h=s))
        cache['gthumb'], cache['gitems'] = t, items; seen = cache.setdefault('gmax', {}); now = {}
        for i in items: now[i['name']] = now.get(i['name'], 0) + 1
        for k, v in now.items(): seen[k] = max(seen.get(k, 0), v)
        return items
