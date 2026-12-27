"""Notices that the mouse rests on an item, reads its description from the picture and passes it on to the price card."""
import threading, time, traceback
import cv2
import stats, tooltip, trade, win
from names import NameIndex
from ocr import Ocr
from panels import CELL, Panels

H = 1080
LOOKS = (0, .25, .6, 1.2, 2.)          # seconds after the mouse came to rest (and FIRST): the game shows the description after a moment
FIRST = .2
READ, ASK = 1.6, .6                    # so long before the card is due the description is read and the market asked: the waiting time is used, and the card comes with its price
RITUAL = lambda o, W: ((o[0] - 10, o[1] - 85, 652, o[2] * CELL + 190), (W - 660, 588, 660, 268))          # its slots and buttons, and the bags
WOBBLE = 26                            # half a slot: this far the mouse may move while it waits


class Hover(threading.Thread):
    def __init__(self, worker, tell, cfg, log):
        """worker: worker.Worker (camera, names, prices). tell(event): None = the description is gone, 'click' or 'shop' = a click in the game ('shop': while a panel other than the stash is open), else what panel.Panel.open takes."""
        super().__init__(daemon=True); self.wk, self.tell, self.cfg, self.log = worker, tell, cfg, log; self.reader = None; self.panels = Panels(); self.known = {}; self.count = 0          # known: what has been read, by the lengths of the lines
        self.rest = self.since = self.pos = self.at = None; self.seen = 0; self.shown = self.due = self.asked = None; self.beat = 0.; self.inside = lambda: False          # rest, pos: since when and where it waits; since, at: the same, but for the smallest movement
        self.early = self.forget = lambda x: None                              # panel.Panel.early(event), .forget(key): the market is asked while the mouse still waits

    def _ready(self):
        """Loads the tables with the first item, not with the program."""
        if self.reader: return True
        if not getattr(self.wk, 'names', None): return False
        lang = self.cfg['language']; tb = stats.load(self.cfg['ee2_dir'], lang); self.table = tb; self.stats = stats.StatIndex(tb, lang); self.ocr = Ocr(4)
        self.reader = tooltip.Reader(self.ocr, self.stats, tb, NameIndex(self.wk.names, self.wk.prices.by_name), lang); self.log(f'price check ready: {len(self.stats.rows)} stat texts'); return True

    def run(self):
        errs = 0
        while not self.wk.stop.wait(.05):
            self.beat = time.monotonic()
            try:
                if not self.cfg['show_check'] or not self.wk.enabled or not self.wk.prices or not self.wk.prices.time: self._gone(); time.sleep(.3); continue
                w = win.u.GetForegroundWindow()
                r = win.rect(w) if w and 'pathofexile' in self._exe(w) else None
                if not r or not win.in_view(w, r): self._gone(); time.sleep(.2); continue          # not in front, or behind another program
                self.step(w, time.monotonic())
            except Exception:
                errs += 1
                if errs < 5: self.log(traceback.format_exc())
                time.sleep(1)

    def holds(self):
        """Is there still a description that the card belongs to?"""
        return self.shown is not None and time.monotonic() - self.beat < 8

    def _exe(self, w):
        if getattr(self, 'last', (0, ''))[0] != w: self.last = (w, win.exe_of(w))
        return self.last[1]

    def _gone(self):
        self._drop()
        if self.shown: self.shown = None; self.tell(None)

    def _drop(self):
        """Nothing is about to be shown any more."""
        k, self.due, self.asked = self.asked, None, None
        if k is not None: self.forget(k)

    def _wait(self): return max(FIRST, self.cfg.get('check_delay', 0))

    def _again(self, cur, now, seen=0): self.pos = self.at = cur; self.rest = self.since = now; self.seen = seen; self._drop()

    def step(self, w, now):
        cur = win.cursor(); click = win.clicked(); wait = self._wait(); off = lambda p: max(abs(cur[0] - p[0]), abs(cur[1] - p[1]))
        if self.inside(): self._again(cur, now, len(LOOKS)); self._gone(); return          # the mouse is on our own card
        if click:                                                              # the player does something with the item: out of the way, and wait again
            self._again(cur, now); self.shown = None; self.tell('shop' if getattr(self.wk, 'title_ok', None) is False else 'click')
            return
        if self.pos is None or (off(self.pos) > WOBBLE if now - self.rest < wait or not self.seen else off(self.at) > 4): self._again(cur, now)
        elif off(self.at) > 4:                                                 # the waiting time goes on. What was read stays: _same() finds out whether it is still there, except in a list, which shows all its descriptions
            self.at = cur; a = self.due and self.due[0][5]
            if not self.due or a and not (a[0] < cur[0] < a[2] and a[1] < cur[1] < a[3]): self.since, self.seen, self.due = now, 0, None
        elif self.due:
            if now >= self.rest + wait:
                if self._same(w, self.due[0]): self._show()
                else: self._drop(); self.since, self.seen = now - FIRST, 0          # something else is there: look again at once
                return
            if self.asked != self.due[0][0] and now >= self.rest + wait - ASK:
                k = self.due[0][0]
                if self.asked is not None: self.forget(self.asked)
                self.asked = k; self.early(self.due[1])
        elif self.seen < len(LOOKS) and now >= max(self.since + FIRST, self.rest + wait - READ) + LOOKS[self.seen]:
            self.seen += 1
            if self.look(w, cur): self.seen = len(LOOKS)
            return
        if not self.shown: return
        a = self.shown[5]
        if a and not (a[0] < cur[0] < a[2] and a[1] < cur[1] < a[3]): self._gone()          # a list shows its descriptions all the time: this one counts while the mouse is on it
        elif now - self.shown[2] > .15: self.shown[2] = now; self._still(w)

    def _picture(self, w, r, box=None):
        f = self.wk.cam.grab(w, r, box, time.perf_counter() - .05, .12, True); return f and f[0]

    def _same(self, w, q):
        """Is this description still on the screen? Its title bar is enough. q: as self.shown"""
        r = win.rect(w); f = self._picture(w, r, q[1]) if r and r == q[3] else None; old = q[4]
        return f is not None and f.shape == old.shape and f.std() >= .5 * old.std() and float(cv2.matchTemplate(f, old, cv2.TM_CCOEFF_NORMED)[0, 0]) > .8

    def _still(self, w):
        if not self._same(w, self.shown): self._gone()

    def _out(self, shown, ev):
        """To the card, or kept until the mouse has rested long enough."""
        self.due = shown, ev
        if time.monotonic() >= (self.rest or 0) + self._wait(): self._show()

    def _show(self):
        (self.shown, ev), self.due, self.asked = self.due, None, None; self.shown[2] = time.monotonic(); self.tell(dict(ev, shop=getattr(self.wk, 'title_ok', None) is False, rest=self.rest))

    def look(self, w, cur):
        """-> True when there is nothing more to find out here"""
        r = win.rect(w)
        if not r or not self._ready(): return False
        raw = self._picture(w, r)
        if raw is None: return False
        s = r[3] / H; img = raw if r[3] == H else cv2.resize(raw, (round(r[2] / s), H), interpolation=cv2.INTER_AREA if s > 1 else cv2.INTER_CUBIC); c = ((cur[0] - r[0]) / s, (cur[1] - r[1]) / s); t = tooltip.find(img, c)
        o = getattr(self.wk, 'pick', None); o = o if o and o[3] else None          # the rewards of a ritual: the only window in the middle where the card is wanted
        if t is None or t.get('part') or not o and self.panels.dialog(img, t['rect']): self._gone(); return False
        x, y, tw, th = t['rect']; W = img.shape[1]; far = not t['column'] and max(x - c[0], c[0] - x - tw, y - c[1], c[1] - y - th, 0) > 230; corner = far and x + tw > W - 8          # corner: of an item on the ground, which the game describes at the right edge
        if far and not corner: self._gone(); return False                                                                                   # the header of some other window
        k = tooltip.print_of(t); pic = tooltip.look_of(img, t); d = next((q for q in self.known.get(k, ()) if tooltip.same(q['pic'], pic)), None)
        if d is None:
            it = self.reader.title(img, t)
            if it is None:
                if t['rarity'] in ('unique', 'rare', 'magic', 'normal'): self.log(f'item: not known: {t["rarity"]} {self.reader.last}')
                self._gone(); return self._keep(k, dict(item=None, pic=pic))
            self.count += 1; d = dict(item=it, search=None, full=False, pic=pic, n=self.count)
        elif d['item'] is None: self._gone(); return True
        self.wk_info(d); key = d['n']; box = [int(q * s) for q in (max(0, x + 30), y + 6, min(W, x + tw - 30), y + 44)]
        more = trade.gear(d['item']) or d['info'] is None and d['item']['cls'] in trade.SOLD
        if not d['info'] and not more: self._gone(); return self._keep(k, d)
        shown = [key, box, 0., r, raw[box[1]:box[3], box[0]:box[2]].copy(), t['column'] and (r[0] + (x - 330) * s, r[1] + (y - 12) * s, r[0] + (x + tw + 340) * s, r[1] + (y + th + 24) * s)]
        ev = dict(key=key, shop=getattr(self.wk, 'title_ok', None) is False, tip=t['rect'], cur=c, view=(tuple(r), s), keep=RITUAL(o, W) if o else ((t['column'][0] - 330, t['column'][1], t['column'][2] + 670, t['column'][3]),) if t['column'] else () if corner else ((W - 628, 588, 622, 268),) if c[0] > W - 660 else ((14, 130, 640, 640),) if c[0] < 660 else ())
        if corner: ev.update(tip=(x - 56, y, tw + 56, th), cur=(W - 14, y + 30), foot=y - 6)          # the card stands on it, out of the way of the fight
        if d['full'] or self.cfg.get('check_delay', 0) < FIRST: self._out(shown, dict(ev, item=d['item'], search=d['search'], info=d['info'], count=d.get('count', 1), expect=more))          # the name first, when it is to be quick
        if not d['full']:
            t0 = time.perf_counter(); it = self.reader.body(img, t, d['item'])
            if it['rarity'] in ('rare', 'magic') and it['identified'] and not it['mods'] and more: self._gone(); return False          # not all of it is on the screen yet: a search would find anything
            it['bases'] = self.table['uniques'].get(it['name'], []); d['full'] = True; d['count'] = int(it['props'].get('stack', 1)) or 1
            maybe = self.maybe(it) if it['rarity'] == 'unique' and not it['identified'] else []
            if len(maybe) == 1: it.update(name=maybe[0][0], guess=True, bases=self.table['uniques'].get(maybe[0][0], [])); d['info'] = maybe[0][1]; maybe = []

            def make(n=None, close=None, it=it, info=d['info']):
                if n is not None: info = maybe[n][1]; it = dict(it, name=maybe[n][0], guess=True, bases=self.table['uniques'].get(maybe[n][0], []))
                own = self.cfg.get('as_is', True); s = trade.plan(it, self.stats, info, own if close is None else close, own); return s and dict(s, fresh=lambda: make(n), loose=lambda: make(n, False), make=make, maybe=maybe, choice=n, item=it, info=info)
            if more: d['search'] = make()
            self.log(f'item: {it["rarity"]} {it["name"]} | {it["base"]} | {len(it["mods"])} stats, {sum(m["stat"] is None for m in it["mods"])} unknown, {(time.perf_counter() - t0) * 1e3:.0f} ms')
            odd = [m['text'] for m in it['mods'] if m['stat'] is None]
            if odd: self.log('item: lines not known: ' + ' | '.join(odd[:4]))
            self._out(shown, dict(ev, item=it, search=d['search'], info=d['info'], count=d['count'], expect=more))
        return self._keep(k, d)

    def maybe(self, it):
        """The uniques an unidentified one can be. Its description already shows the skill it grants, which not all of them have."""
        if not hasattr(self, 'on_base'): self.on_base = stats.on_base(self.table)
        c = self.wk.prices.maybe(it['base'], self.on_base.get(it['base'], ())); S = [m for m in it['mods'] if m['kind'] == 'skill']; T = {t for m in S if m['stat'] is not None for t, _ in self.stats.english.get(m['stat'], ())}
        if any(m['stat'] is None for m in it['mods']): return c
        has = lambda i: any(k in T for k in i['mods']) if S else not any(k.startswith('grantsskill') for k in i['mods'])
        fit = [q for q in c if q[1] is None or has(q[1])]; return fit if any(q[1] for q in fit) else c

    def wk_info(self, d):
        """The entry on poe.ninja: this unique with this base when there is one."""
        it, p = d['item'], self.wk.prices; i = p.exact.get((it['name'], it['base'])) if it['rarity'] == 'unique' else None
        d['info'] = i or (p.by_name.get(it['name']) if it['rarity'] not in ('rare', 'magic') or it['cls'] == 'TowerAugment' else None)
        if d['info'] is None and it['cls'] == 'TowerAugment': d['info'] = p.by_name.get(it['base'])
        if it['rarity'] == 'unique' and it['name'] == it['base'] in self.table['bases']: d['info'] = None          # not identified: the price of a common one with this name says nothing

    def _keep(self, k, d):
        if len(self.known) > 250: self.known.clear()
        q = self.known.setdefault(k, [])
        if not any(x is d for x in q): q.append(d)
        return True
