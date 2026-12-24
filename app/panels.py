"""Find the stash / inventory panels, the active tab and the item slots in a 1080p-high frame."""
import os
import numpy as np, cv2
from paths import APP

LM = os.path.join(APP, 'landmarks.npz')
CELL = 52.67
STASH = dict(x0=17.0, y0=125.6, cols=12, rows=12)
INV = dict(x0=-648.5, y0=590.0, cols=12, rows=5)      # x0 is relative to the right edge of the window


def ncc(a, b):
    a, b = a.astype(np.float32), b.astype(np.float32); a = a - a.mean(); b = b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-3))


class Panels:
    def __init__(self):
        z = np.load(LM); self.lm = {}
        for k in z.files:
            side, x, y = k.split(':'); self.lm.setdefault(side, []).append((int(x), int(y), z[k]))
        self.lock = self.lm.pop('list')[0]; self.at = None

    def _hits(self, gray, key, y0=0):
        W = gray.shape[1]; n = 0
        for x, y, p in self.lm[key]:
            X = x if key.startswith('stash') else W + x
            if X < 1 or X + p.shape[1] + 1 > W: continue
            win = gray[y - y0 - 1:y - y0 + p.shape[0] + 1, X - 1:X + p.shape[1] + 1]
            n += cv2.matchTemplate(win, p, cv2.TM_CCOEFF_NORMED).max() > .86
        return n

    def dialog(self, img, tip=(0, 0, 0, 0)):
        """Is a window open in the middle, such as an NPC's shop or the one for the price of an item to sell? It has the same red cross as the panels, and
        everything behind it is darker. tip: the description on the screen (x, y, w, h), which darkens what it covers as well."""
        W = img.shape[1]; x = next(p for a, _, p in self.lm['stash'] if a == 612)[5:27, 5:27]; light = []; at = self.at
        for a in ([(at[0] - 3, at[1] - 3, 28, 28)] if at else []) + [(690, 85, max(30, W - 1190), 675)]:          # first where it was a moment ago
            r = cv2.minMaxLoc(cv2.matchTemplate(cv2.cvtColor(img[a[1]:a[1] + a[3], a[0]:a[0] + a[2]], cv2.COLOR_BGR2GRAY), x, cv2.TM_CCOEFF_NORMED)); self.at = (a[0] + r[3][0], a[1] + r[3][1]) if r[1] > .8 else None
            if r[1] > .8: return True
        for k, L in self.lm.items():
            for x, y, p in L:
                X = x if k.startswith('stash') else W + x; h, w = p.shape
                if X < 1 or X + w + 1 > W or X < tip[0] + tip[2] + 8 and X + w > tip[0] - 8 and y < tip[1] + tip[3] + 8 and y + h > tip[1] - 8: continue
                g = cv2.cvtColor(img[max(0, y - 1):y + h + 1, X - 1:X + w + 1], cv2.COLOR_BGR2GRAY); m, _, at, _ = [cv2.minMaxLoc(cv2.matchTemplate(g, p, cv2.TM_CCOEFF_NORMED))[n] for n in (1, 0, 3, 2)]
                if m > .75: light.append(float(g[at[1]:at[1] + h, at[0]:at[0] + w].std() / (p.std() + 1e-3)))
        return len(light) > 1 and float(np.median(light)) < .7

    def tab_list(self, img):
        """Is the list of all tabs open, to the right of the stash? It has a lock above it. The lower part alone counts as well: the shackle moves."""
        x, y, p = self.lock; g = cv2.cvtColor(img[y - 3:y + p.shape[0] + 3, x - 3:x + p.shape[1] + 3], cv2.COLOR_BGR2GRAY)
        return any(cv2.matchTemplate(g, q, cv2.TM_CCOEFF_NORMED).max() > .75 for q in (p, p[14:]))

    def is_open(self, img, side):
        """-> 2: the header is visible, 1: open but a tooltip hides the header, 0: closed. Any two landmarks count."""
        if self._hits(cv2.cvtColor(img[:110], cv2.COLOR_BGR2GRAY), side) >= 2: return 2
        return int(self._hits(cv2.cvtColor(img[840:920], cv2.COLOR_BGR2GRAY), side + 'low', 840) >= 2)

    @staticmethod
    def active_tab(img):
        """The open tab is the only one whose body reaches the panel border. Returns (x0, x1) or None."""
        v = img[117:126, 14:660].max(2).astype(np.float32)          # rows 117..125; the border is row 124
        on = (v[6] > .85 * v[7]) & (v[6] > .92 * v[3]) & (v[6] > 50)
        on = cv2.morphologyEx(on.astype(np.uint8)[None], cv2.MORPH_CLOSE, np.ones((1, 5), np.uint8))[0] > 0
        best, s = None, None
        for i, v in enumerate(np.append(on, False)):
            if v and s is None: s = i
            elif not v and s is not None:
                if i - s >= 34 and (best is None or i - s > best[1] - best[0]): best = (s, i)
                s = None
        return None if best is None else (best[0] + 14, best[1] + 14)

    @staticmethod
    def is_grid(gray, x0, y0, cols, rows, quad=False):
        """Regular 12-column grid? Compare the grid lines with the pixels beside them. quad: only the lines between the usual ones."""
        ok = n = 0
        for i in range(1, cols + quad):
            x = int(round(x0 + (i - .5 * quad) * CELL)); seg = gray[int(y0) + 4:int(y0 + rows * CELL) - 4]
            a = seg[:, x - 1:x + 2].astype(np.float32).max(1); b = seg[:, [x - 7, x + 7]].astype(np.float32).max(1)
            n += 1; ok += np.mean(a > b + 3) > .34
        return ok / n

    @staticmethod
    def slots(img, x0=20, y0=135, x1=648, y1=758):
        """Item slots of a special tab: squares with the navy (or red / green) item background."""
        r = img[y0:y1, x0:x1].astype(np.int16); b, g, d = r[:, :, 0], r[:, :, 1], r[:, :, 2]
        navy = (b - np.maximum(g, d) > 14) & (b < 110) & (g < 40)
        red = (d - np.maximum(g, b) > 26) & (d < 90) & (g < 22) & (b < 22)
        m = (navy | red).astype(np.uint8)
        # a slot border is brown/dark: close only inside a slot, then keep squares
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, _, st, _ = cv2.connectedComponentsWithStats(m, connectivity=4); boxes = []
        for i in range(1, n):
            X, Y, W, H, A = st[i]
            if A > 60: boxes.append([X, Y, X + W, Y + H])
        # merge pieces that belong to the same slot (an icon can split the background)
        ch = True
        while ch:
            ch = False
            for i in range(len(boxes)):
                for j in range(i + 1, len(boxes)):
                    a, c = boxes[i], boxes[j]
                    u = [min(a[0], c[0]), min(a[1], c[1]), max(a[2], c[2]), max(a[3], c[3])]
                    if u[2] - u[0] <= 58 and u[3] - u[1] <= 58: boxes[i] = u; boxes.pop(j); ch = True; break
                if ch: break
        return [(a[0] + x0, a[1] + y0, a[2] - a[0], a[3] - a[1]) for a in boxes if 40 <= a[2] - a[0] <= 60 and 40 <= a[3] - a[1] <= 60]
