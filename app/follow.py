"""Keeps the prices glued to the item labels while the character walks.

Reading all labels takes too long to do it for every picture, so the worker only finds and reads them a few times per second. Between two looks this
thread follows each known label by its own picture, as fast as the game draws, and works out how fast it moves. The window then draws the price
where the label will be when the picture reaches the screen."""
import threading, time
from collections import Counter, deque
import numpy as np, cv2
import wgc, win

GOOD = .6                 # how alike a label must stay
FAR, NEAR = 48, 12        # pixels searched around the expected place: alone, and once another label has shown the movement


class Camera:
    """The picture of the game for two threads. -> (picture, moment on the clock of time.perf_counter())"""
    def __init__(self, log=print): self.log, self.lock, self.fast, self.slow, self.hwnd, self.ready, self.fails = log, threading.Lock(), None, None, None, threading.local(), 0

    def _open(self, hwnd):
        self.shut(); self.hwnd = hwnd
        try:
            if self.fails > 3: raise OSError('it failed several times')
            self.fast = wgc.WindowCapture(hwnd)
        except Exception as x: self.log(f'fast capture is not available ({x}), using the slower one'); self.slow = win.Capture()

    def grab(self, hwnd, r, box=None, since=0., wait=.25, old=False):
        """r: the client area on the screen. box: only this part of it. Waits for a picture newer than `since`; old=True takes the last one if there is none."""
        if not getattr(self.ready, 'on', False): wgc.combase.RoInitialize(1); self.ready.on = True
        end = time.perf_counter() + wait; x0, y0, x1, y1 = box or (0, 0, r[2], r[3])
        while True:
            late = time.perf_counter() > end
            with self.lock:
                if self.hwnd != hwnd: self._open(hwnd)
                if self.fast is None:
                    im = self.slow.grab(hwnd, r[2], r[3]); return None if im is None else (im[y0:y1, x0:x1], time.perf_counter() - .015)
                c = self.fast; c.poll()
                if c.tex and (c.time > since or late and old):
                    ox, oy = win.frame_offset(hwnd, r); im = c.copy((x0 + ox, y0 + oy, x1 + ox, y1 + oy)); return None if im is None or im.shape[:2] != (y1 - y0, x1 - x0) else (im, c.time)
            if late: return None
            time.sleep(.001)

    def shut(self):
        for c in (self.fast, self.slow):
            if c: c.close()
        self.fast = self.slow = self.hwnd = None

    def close(self):
        with self.lock: self.shut()

    def failed(self): self.fails += 1; self.close()          # start afresh (the graphics driver was reset, ...)


def soft(im): return cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (3, 3), 0)          # labels sit between whole pixels while they move


class Track:
    def __init__(self, name, n, t, x, y, pic, guess):
        self.votes, self.pic, self.h, self.w = Counter([(name, n)]), pic, *pic.shape; self.hist = deque([(t, x, y)], 8); self.guess, self.miss, self.born, self.v = guess, 0, t, (0., 0.)

    @property
    def what(self): return self.votes.most_common(1)[0][0]

    def settled(self):
        """Names with a number in them (gem levels, stacks) are read three times: one wrong digit is another price."""
        name, n = self.what; return n == 1 and not any(c.isdigit() for c in name) or sum(self.votes.values()) >= 3

    def at(self, t):
        h = list(self.hist); T = [q[0] for q in h]; return float(np.interp(t, T, [q[1] for q in h])), float(np.interp(t, T, [q[2] for q in h]))

    def speed(self):
        """Pixels per second over the last four pictures."""
        h = np.array(list(self.hist)[-4:]); t = h[:, 0] - h[-1, 0]
        if len(h) < 2 or t[0] < -.2: return 0., 0.
        t = t - t.mean(); v = (t[:, None] * (h[:, 1:] - h[:, 1:].mean(0))).sum(0) / (t @ t + 1e-9); return (float(v[0]), float(v[1])) if np.hypot(*v) > 12 else (0., 0.)


def find(im, off, tr, x, y, m):
    """Best place of a label within m pixels of (x, y). im: a picture whose corner is at off. -> (likeness, x, y)"""
    X, Y = int(round(x)) - m - off[0], int(round(y)) - m - off[1]; a, b = max(0, X), max(0, Y); reg = im[b:Y + 2 * m + tr.h, a:X + 2 * m + tr.w]
    if reg.shape[0] < tr.h or reg.shape[1] < tr.w: return 0., x, y
    r = cv2.matchTemplate(soft(reg), tr.pic, cv2.TM_CCOEFF_NORMED); gy, gx = np.ogrid[:r.shape[0], :r.shape[1]]
    q = r - .003 * np.maximum(np.abs(gx + a + off[0] - x), np.abs(gy + b + off[1] - y))                    # an equal label next to it must not take over
    k, i = divmod(int(q.argmax()), r.shape[1]); s = float(r[k, i]); fx = fy = 0.
    if 0 < i < r.shape[1] - 1: l, c, n = map(float, r[k, i - 1:i + 2]); fx = (l - n) / (2 * (l - 2 * c + n) - 1e-9)
    if 0 < k < r.shape[0] - 1: l, c, n = map(float, r[k - 1:k + 2, i]); fy = (l - n) / (2 * (l - 2 * c + n) - 1e-9)
    return s, a + off[0] + i + max(-.5, min(.5, fx)), b + off[1] + k + max(-.5, min(.5, fy))


class Follower(threading.Thread):
    def __init__(self, camera, log=print):
        super().__init__(daemon=True); self.cam, self.log = camera, log; self.tracks, self.shot, self.lock = [], (), threading.Lock(); self.view = None; self.go, self.stop = threading.Event(), threading.Event()
        self.path = deque([(0., 0., 0.)], 60); self.time = 0.; self.ms = 0.

    # ---- called by the worker ----------------------------------------------------------------------------------
    def known(self, t):
        """Labels whose name is certain, at the moment t: they need not be read again. -> [(x, y, w, h, name, n)]"""
        with self.lock: return [(*q.at(t), q.w, q.h, *q.what) for q in self.tracks if q.settled()]

    def offer(self, view, im, t, labels):
        """labels: [dict(name, n, x, y, w, h)] found in the full picture im of the moment t."""
        with self.lock:
            if self.view != view: self.tracks.clear(); self.view = view
            gx, gy = self.moved(t)
            for i in labels:
                x, y, w, h = (int(round(i[k])) for k in 'xywh'); near = [q for q in self.tracks if abs(q.at(t)[0] - x) < 14 and abs(q.at(t)[1] - y) < 14]
                if near:
                    q = near[0]
                    if (i['name'], i['n']) != q.what and abs(q.w - w) > 6: self.tracks.remove(q); near = []          # only a part of it could be seen before
                if near:
                    if not q.settled(): q.votes[i['name'], i['n']] += 1
                    continue
                pic = im[y:y + h, x:x + w]
                if pic.shape[:2] == (h, w) and h > 8 and w > 20: self.tracks.append(Track(i['name'], i['n'], t, x, y, soft(pic), (x + gx, y + gy)))
            del self.tracks[40:]
        if self.tracks: self.go.set()

    def clear(self):
        with self.lock: self.tracks.clear(); self.view = None; self.shot = ()

    def moved(self, t):
        """How far the scenery has moved between the moment t and the last picture."""
        p = list(self.path); T = [q[0] for q in p]
        return (0., 0.) if t < T[0] else tuple(p[-1][k] - float(np.interp(t, T, [q[k] for q in p])) for k in (1, 2))

    # ---- its own loop ------------------------------------------------------------------------------------------
    def run(self):
        import traceback; errs = 0; win.k.SetThreadPriority(win.k.GetCurrentThread(), 1)                   # above the reading of labels, still below the game
        while not self.stop.is_set():
            if not self.tracks: self.shot = (); self.go.wait(.5); self.go.clear(); continue
            try:
                if not self.step(): time.sleep(.004)
            except Exception:
                errs += 1; self.clear()
                if errs < 4: self.log(traceback.format_exc())
                time.sleep(.3)

    def step(self):
        """Follow every label into the next picture."""
        with self.lock: tr, view = list(self.tracks), self.view
        if not tr or not view: return False
        hwnd, r = view; now = time.perf_counter(); exp = {}
        for q in tr:
            t, x, y = q.hist[-1]; d = min(.1, max(0., now - t)); exp[q] = q.guess or (x + q.v[0] * d, y + q.v[1] * d)
        box = (max(0, int(min(p[0] for p in exp.values())) - 70), max(0, int(min(p[1] for p in exp.values())) - 60),
               min(r[2], int(max(p[0] + q.w for q, p in exp.items())) + 70), min(r[3], int(max(p[1] + q.h for q, p in exp.items())) + 60))
        if box[2] - box[0] < 20 or box[3] - box[1] < 10: self.clear(); return False
        f = self.cam.grab(hwnd, r, box, max(self.time, now - .06), .1)
        if f is None:
            if now - self.time > .4: self.clear()
            return False
        a = time.perf_counter(); im, t = f; self.time = t; delta, steps, gone = None, [], []
        for q in sorted(tr, key=lambda q: (q.guess is not None, q.miss)):
            pt, px, py = q.hist[-1]; d = min(.1, max(0., t - pt)); x, y = q.guess or (px + q.v[0] * d, py + q.v[1] * d); m = FAR
            if delta is not None: x += delta[0]; y += delta[1]; m = NEAR
            s, fx, fy = find(im, box[:2], q, x, y, m)
            if s < GOOD and m == NEAR: s, fx, fy = find(im, box[:2], q, x, y, FAR)
            if s >= GOOD:
                if q.guess is None: steps.append((fx - px, fy - py)); delta = delta or (fx - x, fy - y)
                else: q.hist.clear()
                q.guess, q.miss = None, 0; q.hist.append((t, fx, fy)); q.v = q.speed()
            else:
                q.miss += 1
                if q.miss > 2: gone.append(q)
                elif delta is not None and q.guess is None: q.hist.append((t, x, y))                       # hidden for a moment: goes with the others
        if steps: g = np.median(np.array(steps), 0); self.path.append((t, self.path[-1][1] + float(g[0]), self.path[-1][2] + float(g[1])))
        with self.lock:
            keep = []
            for q in self.tracks:
                x, y = q.hist[-1][1:]
                if q in gone or any(abs(x - o.hist[-1][1]) < 8 and abs(y - o.hist[-1][2]) < 8 for o in keep): continue
                keep.append(q)
            if self.view == view: self.tracks = keep; self.shot = tuple((*q.what, q.hist[-1][1], q.hist[-1][2], q.w, q.h, *q.v, t) for q in keep if q.guess is None and not q.miss)
        self.ms = .9 * self.ms + .1 * (time.perf_counter() - a) * 1e3; return True


LEAD = .005        # until a picture drawn now is on the screen, less the age of the game's own picture; measured on the finished screen while walking


def place(s, now):
    """Where a label of Follower.shot is when a picture drawn now reaches the screen."""
    d = max(0., min(.06, now - s[8] + LEAD)); return s[2] + s[6] * d, s[3] + s[7] * d
