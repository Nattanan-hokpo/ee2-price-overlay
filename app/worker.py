"""Background loop: look at the game a few times per second and publish what should be drawn."""
import os, threading, time, traceback
import numpy as np, cv2
from ctypes import wintypes as W
import names, stats, win
from bounty import Bounties
from follow import Camera, Follower
from ground import Ground, unique
from ocr import Ocr
from paths import DATA
from panels import CELL, INV, STASH
from prices import Prices, rough
from recipes import Recipes
from exchange import Exchange
from scan import Book, Scanner
from store import Store
from text import t as T

H = 1080
# worn items: x from the right edge of the window, y from the top. The game shows a tooltip for each of them.
WORN = [(-658, -598, 125, 228), (-592, -484, 121, 334), (-466, -407, 211, 271), (-466, -407, 276, 336), (-388, -277, 106, 218), (-388, -277, 226, 389), (-259, -199, 211, 271), (-259, -199, 276, 336),
        (-181, -69, 121, 334), (-68, -12, 125, 228), (-518, -409, 342, 454), (-388, -277, 394, 453), (-259, -149, 342, 454), (-491, -432, 462, 569), (-231, -172, 462, 569), (-411, -251, 489, 541)]
STASH_TITLES, OTHER_TITLES = ('คลังเก็บของ', 'stash'), ('คลังเก็บของกิลด์', 'คลังกิลด์', 'guild stash', 'ค้าขาย')


def tally(items):
    d = {}
    for i in items: d[i['name']] = d.get(i['name'], 0) + i['n']
    return d


class Worker(threading.Thread):
    def __init__(self, cfg, publish, log):
        super().__init__(daemon=True); self.cfg, self.publish, self.log = cfg, publish, log
        self.stop, self.reload = threading.Event(), threading.Event(); self.status = T('starting'); self.want = None; self.prices = None; self.forget = False; self.book_version = -1; self.now = False; self.making = self.made = None          # book_version: of the prices the pictures and names in use belong to
        self.caches, self.inv_cache, self.cur, self.settle, self.last = {}, {}, None, 0, None; self.enabled = True
        self.title_ok = None; self.store = None; self.game = None; self.ms = 0; self.logged = set(); self.cam = Camera(log); self.follow = Follower(self.cam, log)
        self.uniques = {}; self.frame, self.tip, self.nudge, self.preview, self.mid = None, False, threading.Event(), False, (0., False); self.pick, self.picks, self.asked, self.rush, self.exchange = None, {}, 0., False, None          # pick: slots to choose from in the middle (what panels.offer says, and the place of the red cross)

    def visible(self):
        """Is there a game to draw on at this moment? Asked by the window, which must not wait for the next look."""
        h = self.game; return bool(h) and self.enabled and win.on_screen(h, win.rect(h), self.preview)

    # ---- prices ------------------------------------------------------------------------------------------------
    def value(self, items):
        b = self.prices.by_name; return sum(b[k]['value'] * n for k, n in items.items() if k in b)

    def tag(self, name):
        """The price beside a label: (value, is it an estimate, lowest value if it can be several things) or None. '?' in front: an unidentified unique with this base."""
        if name[0] != '?': i = self.prices.by_name.get(name); return i and (i['value'], rough(i), None)
        v = [i['value'] for _, i in self.prices.maybe(name[1:], self.uniques.get(name[1:], ())) if i]; return (v[0], True, v[-1] if v[0] > 1.5 * v[-1] else None) if v else None

    def _label(self, img, i):
        """A label with the name of a base is worth something when it is a unique. The title of a description looks the same, but it is much wider than its text."""
        n = i['name']; x, y, w, h = (max(0, int(i[k])) for k in 'xywh')
        if n[0] != '?' and (n in self.uniques or n in self.prices.on_base) and w < .45 * h * len(n) + 20 and unique(img[y:y + h, x:x + w]): return dict(i, name='?' + n)
        return i if n[0] == '?' or n in self.prices.by_name else None

    def _price_loop(self):
        """Runs as long as the program is open, with or without the game: new prices every refresh_minutes, sooner after a failure."""
        checked = time.time()
        while not self.stop.is_set():
            p = self.prices
            self.reload.clear()
            if self.now or time.time() >= p.due(self.cfg['refresh_minutes']): self.now = False; p.update()
            if time.time() - checked > 3600 and self.cfg.get('auto_league'):          # a new league has started, or EE2 was set to another one
                checked = time.time(); lg = self.cfg['auto_league']()
                if lg and lg != p.league: self.want = lg
            self.reload.wait(max(1, min(60, p.due(self.cfg['refresh_minutes']) - time.time())))

    def wake(self): self.reload.set()                      # look at the schedule again

    def refresh_now(self): self.now = True; self.reload.set()

    def _switch(self):
        lg, self.want = self.want, None
        if not lg or lg == self.prices.league: return
        self.store.save(); self.log('league: ' + lg); self.cfg['league'] = lg; self.store = Store(lg); self.prices = Prices(lg, self.log); self.book_version = -1
        self.cur, self.caches, self.inv_cache = None, {}, {}; self.reload.set()

    def _waiting(self):
        p = self.prices; return T('icons', p.todo) if p.todo > 0 else T('no_prices') if p.fails else T('loading')

    def _book(self):
        """The pictures and names that go with the prices. For newer prices they are made on the side: until they are ready everything goes on with the old ones, and no price goes away in between."""
        p, v = self.prices, self.prices.version
        if v == self.book_version: return
        if self.book_version < 0: self._make(p, v)
        elif self.making != (p, v): self.making = (p, v); threading.Thread(target=self._make, args=(p, v), daemon=True).start()
        m = self.made
        if not m or m[0] is not p or m[1] <= self.book_version or self.tip and self.book_version >= 0: return          # a description hides slots: these could not be read again now
        self.made = None; old = getattr(self, 'ground', None); self.scan.book, index, self.book_version = m[2], m[3], m[1]
        self.ground = Ground(self.ocr, index); self.ground.known = [k for k in old.known if k[2]] if old else []; lang = self.cfg['language']
        self.recipes = getattr(self, 'recipes', None) or Recipes(self.ocr, os.path.join(DATA, 'rows.npz'), lang); self.exchange = getattr(self, 'exchange', None) or Exchange(self.ocr, os.path.join(DATA, 'words.npz'), lang); self.bounty = getattr(self, 'bounty', None) or Bounties(self.ocr, os.path.join(DATA, 'bounty.npz'), lang); self.caches, self.inv_cache = {}, {}
        self.store.note(self.value); self.log(f'book ready: {self.scan.book.one.K} icons')

    def _make(self, p, v):
        try: self.made = (p, v, Book(p, p.decoys(self.icon_names)), names.NameIndex({**names.BOUNTY, **self.names}, p.by_name))
        except Exception:
            if self.book_version < 0: raise
            self.log(traceback.format_exc())          # the old ones stay until the next prices

    # ---- main loop ---------------------------------------------------------------------------------------------
    def run(self):
        try:
            cv2.setNumThreads(2); win.k.SetPriorityClass(W.HANDLE(-1), 0x4000)          # below normal: the game goes first
            self.ocr = Ocr(); self.scan = Scanner(self.ocr); self.names, self.icon_names = names.load(self.cfg['ee2_dir'], self.cfg['language']); self.uniques = stats.on_base(stats.load(self.cfg['ee2_dir'], self.cfg['language']))
            self.prices = Prices(self.cfg['league'], self.log); self.store = Store(self.cfg['league']); self.book_version = -1
            threading.Thread(target=self._price_loop, daemon=True).start()
        except Exception: self.log(traceback.format_exc()); self.status = T('failed'); return
        hwnd, errs, shown = None, 0, 0.; self.follow.start(); self.saved = time.time()
        while not self.stop.is_set():
            wait, seen = .3, False
            try:
                if self.want: self._switch()
                if self.forget: self.forget = False; self.store.clear(); self.caches.clear(); self.cur = None
                if not self.prices.time: self.status = self._waiting(); self._out(None); time.sleep(.5); continue
                self._book(); self.store.roll()
                if not hwnd or not win.u.IsWindow(hwnd): hwnd = win.find_game()
                self.game = hwnd
                r = win.rect(hwnd) if hwnd else None
                if not r: self.status = T('wait_game'); self._save(); self._out(None); time.sleep(1.5); continue
                if not self.enabled or not win.on_screen(hwnd, r, self.preview): self.status = T('ready'); self._save(); self._out(None); time.sleep(.25); continue
                t = time.perf_counter(); f = self.cam.grab(hwnd, r, None, max(shown, t - .06), .25, True)
                if f is not None:
                    raw, shown = f; img = raw; seen = True
                    s = r[3] / H
                    if r[3] != H: img = cv2.resize(img, (round(r[2] / s), H), interpolation=cv2.INTER_AREA if s > 1 else cv2.INTER_CUBIC)
                    cx, cy = win.cursor(); st = self.look(img, ((cx - r[0]) / s, (cy - r[1]) / s), (raw, shown, s, (hwnd, r))); st['rect'], st['scale'] = r, s
                    self.status = T('ready'); self._out(st); self.ms = .8 * self.ms + .2 * (time.perf_counter() - t) * 1e3
                    wait = .03 if self.rush else .11 if st['stash'] or st['inv'] else .15              # between two looks the follower keeps the prices on their labels
                self._save()
                errs = 0
            except Exception:
                errs += 1
                if errs < 4: self.log(traceback.format_exc())
                if not seen: hwnd = None; wait = 1; self.cam.failed()          # the camera; anything else is no reason to give up the fast one
            self.nudge.wait(wait * self.cfg['slow']); self.nudge.clear()
        self.follow.stop.set(); self.follow.go.set(); self.follow.join(1); self.store.save(); self._words(); self.cam.close()

    def _save(self):
        if time.time() - self.saved > 10: self.store.save(); self._words(); self.saved = time.time()

    def _words(self):
        for x in (self.exchange, getattr(self, 'recipes', None), getattr(self, 'bounty', None)):
            try: x and x.save()
            except Exception as e: self.log(f'names not saved: {e!r}')

    def _out(self, st):
        if st is None: self.frame = self.pick = None; self.follow.clear()
        if st is not None or self.last is not None: self.last = st; self.publish(st)

    def over_item(self, cur):
        """Is the mouse on an item of an open panel? Then the game draws its tooltip, which must stay readable. Also called by the window
        between two looks, so it works on the last picture."""
        f, t, o = self.frame, self.cur, self.pick
        if f is None: return False
        img, so, io = f; x, y = cur; W = img.shape[1]
        if o and self._on(o, cur): return self._hovering(img, cur, o[0], o[1], self.picks)
        if so and 5 < x < 655 and 125 < y < 765: return bool(self.title_ok) and self._hovering(img, cur, STASH['x0'], STASH['y0'], self.caches.get(t['id'], {}) if t else {})
        if not io or x < W - 660 or x >= W: return False
        if W + INV['x0'] < x and INV['y0'] < y < INV['y0'] + 5 * CELL: return self._hovering(img, cur, W + INV['x0'], INV['y0'], self.inv_cache)
        return any(W + a < x < W + b and c < y < d for a, b, c, d in WORN)

    # ---- one frame ---------------------------------------------------------------------------------------------
    def look(self, img, cur, src=None):
        """img: the game at a height of 1080. src: (original picture, its moment, scale, (window, client area)) for the labels on the ground."""
        W = img.shape[1]; P = self.scan.panels; st = dict(stash=None, inv=None, pick=None, ground=[])
        so = P.is_open(img, 'stash'); io = P.is_open(img, 'inv'); self.frame = (img, so, io)
        if so: self._title(img, so == 2)
        else: self.cur = None; self.title_ok = None
        mid = self._window(img, bool(so or io)); self.tip = self.over_item(cur); st.update(bags=bool(io), left='' if not so else '?' if self.title_ok is None else 'stash' if self.title_ok else 'other', window=mid, list=bool(so and self.title_ok) and P.tab_list(img))
        if so and self.cfg['show_stash']: st['stash'] = self._stash(img, cur)
        if io and self.cfg['show_inventory']: st['inv'] = self._inv(img, cur, W)
        self.rush = False; swap = None if so else self._exchange(img)
        if swap is not None:
            self.pick = None
            if self.cfg.get('show_offer', True): st['pick'] = dict(items=swap)
        if self.pick and self.cfg.get('show_offer', True): o = self.pick; st['pick'] = dict(items=self._priced(self._slots(img, *o[:3], self.picks, cur, self.tip, self._on(o, cur), .6)))
        if swap is not None: self.follow.clear()
        elif self.cfg['show_ground'] and not (so and io) and not self.tip and not self.pick:              # the words of a tooltip are no labels
            x0, x1, y0, y1 = 668 if so else 0, W - 665 if io else W, 40, 880; raw, t, s, view = src or (img, 0., 1., (0, (0, 0, W, H))); sure = [(q[0] / s - x0, q[1] / s - y0, q[2] / s, q[3] / s, *q[4:]) for q in self.follow.known(t)]
            combos, at = self.recipes.read(img, self.ground.index); bounties = self.bounty.read(img, self.ground.index); mask = None; done = [at] * bool(at) + [[i[k] for k in 'xywh'] for i in bounties]
            if done:
                mask = np.ones(img.shape[:2], np.uint8)
                for x, y, w, h in done: mask[max(0, y):y + h, max(0, x):x + w] = 0          # strips of paper and bounties on the world map are no labels on the ground
                mask = mask[y0:y1, x0:x1]
            res = [dict(i, x=i['x'] + x0, y=i['y'] + y0) for i in self.ground.read(img[y0:y1, x0:x1], mask, sure=sure)] if x1 - x0 > 60 else []
            self.ground.fresh += ['combination: ' + q for q in self.recipes.fresh] + ['bounty: ' + q for q in self.bounty.fresh]; self.recipes.fresh = []; self.bounty.fresh = []
            for q in self.ground.fresh:
                if q not in self.logged and len(self.logged) < 3000: self.logged.add(q); self.log('label: ' + q)
            self.ground.fresh = []; st['ground'] = [i for i in (self._label(img, i) for i in res) if i] + [i for i in combos + bounties if i['name'] in self.prices.by_name]
            self.follow.offer(view, raw, t, [dict(i, x=i['x'] * s, y=i['y'] * s, w=i['w'] * s, h=i['h'] * s) for i in st['ground']])
        elif not self.cfg['show_ground'] or so and io or self.pick: self.follow.clear()
        if self.cfg['show_session'] and self.store.base_inv is not None: st['session'] = (self.store.gain(self.value), time.time() - self.store.start)
        return st

    def _window(self, img, panel=True):
        """Has the game opened a window in the middle (rewards of a ritual, shop, currency exchange, price of a sale)? Looks 4 times a second, without an open panel once.
        Its slots with things to choose from, if it has any, are kept in self.pick."""
        now = time.monotonic(); P = self.scan.panels; o = self.pick
        if P.at or now - self.mid[0] > (.25 if panel or o else 1.): self.mid = (now, P.dialog(img))
        if not P.at:
            if o and not P.offer_stays(img, o): self.pick = None                     # else a tooltip hides the red cross
            return self.pick is not None or panel and self.mid[1]
        if o and max(abs(a - b) for a, b in zip(P.at, o[4])) > 2: o = self.pick = None
        if now - self.asked > (1. if o else .25):
            self.asked = now; n = P.offer(img)
            if not o or n and n[2] > o[2]: self.pick = n and (*n, P.at); self.picks = {}          # more rows than before: a tooltip had hidden them
        return True

    def _exchange(self, img):
        """Prices of one piece on the icons of the window in which a currency is chosen for the exchange. None: it is not open"""
        x = self.exchange
        if x is None: return None
        r = x.read(img, self.scan.panels.at, self.ground.index); self.rush = r is not None and (x.moved or x.left > 0)          # scrolled, or not all names read yet: look again soon
        for q in x.fresh:
            if q not in self.logged and len(self.logged) < 3000: self.logged.add(q); self.log('exchange: ' + q)
        x.fresh = []; b = self.prices.by_name; return r and [dict(i, value=b[i['name']]['value'], approx=rough(b[i['name']]), named=True) for i in r if i['name'] in b] if r is not None else None

    @staticmethod
    def _on(o, cur): return 0 <= cur[0] - o[0] < 12 * CELL and 0 <= cur[1] - o[1] < o[2] * CELL

    def _title(self, img, header):
        if self.title_ok is None:
            if not header: return                                               # a tooltip hides the title: wait until it can be read
            t = names.norm(self.ocr.read([img[60:87, 236:428]])[0][0]); n = names.difflib.SequenceMatcher
            sim = lambda l: max(n(None, t, names.norm(x)).ratio() for x in l); a = sim(STASH_TITLES); self.title_ok = a > .7 and a > sim(OTHER_TITLES); self.log(f'panel title "{t}" stash={self.title_ok}')

    def _stash(self, img, cur):
        P = self.scan.panels
        if not self.title_ok: return None                                       # vendor, guild stash, ...
        r = P.active_tab(img); tip = 5 < cur[0] < 655 and 125 < cur[1] < 765
        if r is not None and tip and self.cur and not self.store.known(cv2.cvtColor(img[98:117, r[0]:r[1]], cv2.COLOR_BGR2GRAY)): r = None     # strip partly hidden
        if r is None and tip and self.cur: return self._tab_state(img, cur, self.cur)
        if r is None: return self._stash_state(None, [])
        lab = cv2.cvtColor(img[98:117, r[0]:r[1]], cv2.COLOR_BGR2GRAY)
        t = self.store.tab(lab, lambda: self.ocr.read([cv2.resize(img[97:119, r[0]:r[1]], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)])[0][0].strip(' |[]()') or '?')
        if self.cur is None or self.cur['id'] != t['id']: self.cur, self.settle = t, time.time(); self.caches.setdefault(t['id'], {}).pop('gmax', None)
        return self._tab_state(img, cur, t)

    def _tab_state(self, img, cur, t):
        P = self.scan.panels; c = self.caches.setdefault(t['id'], {}); over = 5 < cur[0] < 655 and 90 < cur[1] < 765; tip = self.tip           # also a wide tooltip of the inventory reaches the stash
        if tip and c.get('done'):                                                # a tooltip hides cells: keep what we know
            return self._stash_state(t, self._still(img, c, cur))
        g = cv2.cvtColor(img[120:765, :660], cv2.COLOR_BGR2GRAY); blank = float(g[20:, 20:640].std()) < 6
        if blank:                                                                # still loading, or really empty
            if time.time() - self.settle > 2.5 and c.get('done'): c['items'] = []; self.store.put(t, {}, 0)
            return self._stash_state(t, [])
        if P.is_grid(g, STASH['x0'], STASH['y0'] - 120, 12, 12) > .6: c['grid'] = True
        elif over and c.get('grid'): return self._stash_state(t, self._still(img, c, cur) if c.get('done') else [])     # a tooltip hides the lines
        else: c['grid'] = False
        quad = c['grid'] and P.is_grid(g, STASH['x0'], STASH['y0'] - 120, 12, 12, True) > .6
        if quad: return dict(self._stash_state(t, []), quad=True)                   # its numbers are too small to be read reliably: no value is better than a wrong one
        if c['grid']: items = self.scan.grid(img, STASH['x0'], STASH['y0'], 12, 12, c); got = tally(items)
        else:
            items = self.scan.slots(img, c); got = tally(items)
            if len(items) + c.get('unpriced', 0) < 6:
                gem = self.scan.gem_tab(img, c)
                if len(gem) >= len(items): items = gem; got = dict(c.get('gmax', {})); c['unpriced'] = 0
        if over and c.get('done') and self._lost(c['items'], items): return self._stash_state(t, self._still(img, c, cur))
        c['items'], c['done'] = items, not tip
        for i in items: i['ref'] = self._thumb(img, i)
        if time.time() - self.settle > .25 and not tip: self.store.put(t, got, c.get('unpriced', 0)); self.store.note(self.value)
        return self._stash_state(t, items)

    @staticmethod
    def _lost(old, new):
        """Several items gone in one look while the mouse is on the panel: something is drawn over them, nobody moves items that fast."""
        n = {(round(i['x']), round(i['y'])) for i in new}; return sum((round(i['x']), round(i['y'])) not in n for i in old) >= 3

    def _hovering(self, img, cur, x0, y0, c):
        """The mouse is on an item, so its tooltip may hide other slots (with or without a price of its own)."""
        if c.get('occ') is None and c.get('sres') is not None:                   # a special tab: its slots are in other places
            if any(abs(cur[0] - 8 * i) < 29 and abs(cur[1] - 8 * j) < 29 for i, j in list(c['sres'])) or any(self._inside(cur, i) for i in c.get('items', [])): return True
            X, Y = int(cur[0]), int(cur[1])
            if not (30 < X < 638 and 142 < Y < 748): return False
            a = img[Y - 20:Y + 20, X - 20:X + 20]
            if self.scan.occupied(a[6:-6, 6:-6].astype(np.float32)): return True
            a = a.max(2); return bool(a[12:-12, 12:-12].min() < 22 and np.percentile(a, 10) < 22 and np.percentile(a, 96) > 35)       # an empty slot is dark, with a faint picture of its item
        x, y = (int(round(o + int((q - o) // CELL) * CELL)) for q, o in zip(cur, (x0, y0))); k = int(CELL)
        a = img[max(0, y) + 3:y + k - 3, max(0, x) + 3:x + k - 3]
        return a.size > 0 and bool(self.scan.occupied(a.astype(np.float32)))

    @staticmethod
    def _thumb(img, i):
        x, y, w, h = (int(round(i[k])) for k in 'xywh'); return cv2.resize(img[max(0, y):y + h, max(0, x):x + w], (6, 6), interpolation=cv2.INTER_AREA).astype(np.float32)

    @staticmethod
    def _inside(cur, i): return i['x'] <= cur[0] < i['x'] + i['w'] and i['y'] <= cur[1] < i['y'] + i['h']

    def _still(self, img, c, cur):
        """The known items that can be seen now, while a tooltip hides others. It never hides the item it belongs to."""
        return [i for i in c['items'] if self._inside(cur, i) or 'ref' in i and np.abs(self._thumb(img, i) - i['ref']).mean() < 9]

    def _stash_state(self, t, items):
        b = self.prices.by_name; tabs = [(x['name'], self.value(x['items']), x is t) for x in self.store.tabs if x['time']]; al = {}
        for x in self.store.tabs:
            for k, n in x['items'].items(): al[k] = al.get(k, 0) + n
        top = sorted(((b[k]['value'] * n, k, n) for k, n in al.items() if k in b), reverse=True)
        return dict(items=self._priced(items), tabs=tabs, total=sum(v for _, v, _ in tabs), unpriced=sum(x['unpriced'] for x in self.store.tabs),
                    top=[(k, n, v, b[k]['icon'], b[k].get('chg')) for v, k, n in top[:8]], more=(max(0, len(top) - 8), sum(v for v, _, _ in top[8:])),
                    today=self.store.gain_today(self.value), hist=[p for p in self.store.hist if time.time() - p[0] < 7 * 86400], age=time.time() - self.prices.time)

    def _priced(self, items):
        b = self.prices.by_name; return [dict(x=i['x'], y=i['y'], w=i['w'], h=i['h'], value=b[i['name']]['value'] * i['n'], approx=i['approx'] or bool(b[i['name']].get('est')), low=i.get('low')) for i in items if i['name'] in b]

    def _slots(self, img, x0, y0, rows, c, cur, tip, near, wait=1e9):
        """The items in plain slots. While a tooltip hides some of them, what is known stays.
        near: the mouse is where a tooltip may cover them, seen or not. wait: after so long, items that are gone are gone (new rewards)."""
        if tip and c.get('done'): return self._still(img, c, cur)
        items = self.scan.grid(img, x0, y0, 12, rows, c)
        if c.get('done') and near and self._lost(c['items'], items):
            if time.monotonic() - c.setdefault('gone', time.monotonic()) < wait: return self._still(img, c, cur)
        c.pop('gone', None); c['items'], c['done'] = items, not tip
        for i in items: i['ref'] = self._thumb(img, i)
        return items

    def _inv(self, img, cur, W):
        c = self.inv_cache; x0 = W + INV['x0']; worn = W - 660 < cur[0] < W and 95 < cur[1] < 585                  # tooltips of worn items can reach down to the slots
        tip = worn or self.tip
        items = self._slots(img, x0, INV['y0'], 5, c, cur, tip, cur[0] > x0 - 20)
        if c['items'] is items and not tip: self.store.put_inv(tally(items))
        b = self.prices.by_name; al = self.store.inv or {}; top = sorted(((b[k]['value'] * n, k, n) for k, n in al.items() if k in b), reverse=True)
        return dict(items=self._priced(items), total=self.value(al), unpriced=c.get('unpriced', 0), top=[(k, n, v, b[k]['icon'], None) for v, k, n in top[:6]],
                    more=(max(0, len(top) - 6), sum(v for v, _, _ in top[6:])))
