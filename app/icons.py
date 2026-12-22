"""Match item cells against the poe.ninja icons with an alpha-weighted correlation."""
import os
import numpy as np, cv2

N = 32                                  # every 1x1 cell is resampled to N x N
BG = np.array([38, 6, 6], np.float32)   # navy cell background (BGR)


def load_icon(path, w=1, h=1, N=N):
    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None:
        return None
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    if im.shape[2] == 3:
        im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
    a = im[:, :, 3:].astype(np.float32) / 255
    pm = np.dstack([im[:, :, :3].astype(np.float32) * a, a])      # premultiplied, so edges do not bleed
    # keep the aspect ratio: some icons are not drawn to the full cell
    W, H = w * N, h * N; s = min(W / im.shape[1], H / im.shape[0])
    nw, nh = max(1, round(im.shape[1] * s)), max(1, round(im.shape[0] * s))
    r = cv2.resize(pm, (nw, nh), interpolation=cv2.INTER_AREA)
    out = np.zeros((H, W, 4), np.float32); y, x = (H - nh) // 2, (W - nw) // 2
    out[y:y + nh, x:x + nw] = r
    return out[:, :, :3] + BG * (1 - out[:, :, 3:]), out[:, :, 3]


class Matcher:
    """entries: list of (key, path). All entries of one Matcher have the same w x h."""

    def __init__(self, entries, w=1, h=1, N=N, counts=True):
        self.w, self.h, self.N, self.keys = w, h, N, []
        T, W = [], []
        ex = np.ones((h * N, w * N), np.float32)
        if counts:
            ex[:int(N * .40), :int(N * .62)] = .12                   # stack count, top left
            ex[int(-N * .36):, int(-N * .72):] = .12                  # tier numeral / uses, bottom right
        for key, path in entries:
            r = load_icon(path, w, h, N)
            if r is None:
                continue
            rgb, a = r
            self.keys.append(key); T.append(rgb.reshape(-1))
            W.append(np.repeat(((.18 + .82 * a) * ex).reshape(-1), 3))
        if not T:
            self.K = 0; return
        T, W = np.array(T, np.float32), np.array(W, np.float32); self.K = len(T)
        self.sw = W.sum(1); self.mt = (W * T).sum(1) / self.sw
        self.vt = (W * T * T).sum(1) - self.sw * self.mt ** 2
        self.WT, self.Wt = (W * T).T.copy(), W.T.copy()

    def match(self, cells, top=3):
        """cells: (n, h*N+2, w*N+2, 3) float32, one pixel of margin on every side."""
        n = len(cells); N = self.N; best = np.full((n, self.K), -1, np.float32)
        H, W = self.h * N, self.w * N
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                X = cells[:, dy:dy + H, dx:dx + W].reshape(n, -1)
                mx = X @ self.Wt / self.sw; xx = (X * X) @ self.Wt; xt = X @ self.WT
                vx = np.maximum(xx - self.sw * mx * mx, 1e-3)
                np.maximum(best, (xt - self.sw * mx * self.mt) / np.sqrt(vx * self.vt), out=best)
        idx = np.argsort(-best, 1)[:, :top]
        return [[(self.keys[j], float(best[i, j])) for j in idx[i]] for i in range(n)]


def grid_cells(img, x0, y0, cell, cols, rows, N=N):
    """Resample a grid so each cell is N px and return (rows, cols, N+2, N+2, 3) with margins."""
    s = N / cell
    M = np.array([[s, 0, 1 - x0 * s], [0, s, 1 - y0 * s]], np.float32)
    # area-like downsampling: blur slightly first
    src = cv2.GaussianBlur(img, (0, 0), .42 / s * .9) if s < 1 else img
    g = cv2.warpAffine(src, M, (cols * N + 2, rows * N + 2), flags=cv2.INTER_LINEAR).astype(np.float32)
    return g


def cut(g, c, r, w=1, h=1, N=N):
    return g[r * N:(r + h) * N + 2, c * N:(c + w) * N + 2]


FN = 48          # resolution of the fine pass


class Fine:
    """Second pass for look-alikes (essence tiers and hues): full resolution, true colour, count text masked."""

    def __init__(self, paths):
        self.paths, self.cache = paths, {}

    def _icon(self, key):
        r = self.cache.get(key)
        if r is None:
            im = cv2.imdecode(np.fromfile(self.paths[key], np.uint8), cv2.IMREAD_UNCHANGED)
            if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
            if im.shape[2] == 3: im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
            a = im[:, :, 3:].astype(np.float32) / 255
            pm = cv2.resize(np.dstack([im[:, :, :3] * a, a]), (FN, FN), interpolation=cv2.INTER_AREA)
            r = self.cache[key] = ((pm[:, :, :3] + BG * (1 - pm[:, :, 3:])).astype(np.float32), pm[:, :, 3])
        return r

    def score(self, img, x0, y0, cell, key):
        """img: float32 BGR frame region, (x0, y0): top-left of the cell. Returns (score, colour error)."""
        ref, a = self._icon(key); s = FN / cell; P = 2
        M = np.array([[s, 0, P - x0 * s], [0, s, P - y0 * s]], np.float32)
        c = cv2.warpAffine(img, M, (FN + 2 * P, FN + 2 * P), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        txt = (c.min(2) > 205).astype(np.uint8)
        txt[int(FN * .45):int(FN * .60)] = 0
        txt = 1 - cv2.dilate(txt, np.ones((7, 7), np.uint8))[P:P + FN, P:P + FN]
        w = (np.where(a > .5, a, .12) * txt).astype(np.float32)
        r = cv2.matchTemplate(c, ref, cv2.TM_CCOEFF_NORMED, mask=np.dstack([w, w, w]))
        r = np.nan_to_num(r, nan=-1, posinf=-1, neginf=-1); _, sc, _, (dx, dy) = cv2.minMaxLoc(r)
        ww = (w * (a > .5))[:, :, None]; n = ww.sum() + 1e-3; v = c[dy:dy + FN, dx:dx + FN]
        cv_, ct = (v * ww).sum((0, 1)) / n, (ref * ww).sum((0, 1)) / n
        cv_, ct = cv_ / (cv_.sum() + 1), ct / (ct.sum() + 1)              # chroma only, brightness-free
        return float(sc), float(np.abs(cv_ - ct).sum())
