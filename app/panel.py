"""The price check next to the item under the mouse: what it is worth, with conditions that can be switched and changed by mouse.

The window never takes the keyboard focus, so the game stays in front. Clicks on the card do not reach the game."""
import time, webbrowser
import numpy as np
import trade, win
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget
from overlay import CARD, DIM, DOWN, GOLD, INK, LINE
from text import span, t as T

WIDE = 392
PRICE_WINDOW = (-260, 378, 520, 322)          # where the game asks for the price of an item to sell; x from the middle of the screen
NAME = dict(unique=QColor('#e8853f'), rare=QColor('#f2e35c'), magic=QColor('#9a9aff'), normal=INK, currency=QColor('#cdbf95'), gem=QColor('#3fc4bb'))
BACK, SOFT, MARK, LIT = QColor(14, 16, 19, 225), QColor(255, 255, 255, 20), QColor(242, 227, 92, 60), QColor(255, 255, 255, 34)


def spot(tip, cur, size, W, H, keep=()):
    """Where the card goes: near the mouse, never on the description or the item, not on other items if there is another place.
    tip, keep: (x, y, w, h); all at a height of 1080. -> (x, y)"""
    w, h = size; X, Y = np.meshgrid(np.arange(6, max(7, W - w - 5), 6), np.arange(6, max(7, H - h - 5), 6))
    over = lambda r, p: np.clip(np.minimum(X + w, r[0] + r[2] + p) - np.maximum(X, r[0] - p), 0, None) * np.clip(np.minimum(Y + h, r[1] + r[3] + p) - np.maximum(Y, r[1] - p), 0, None)
    d = np.hypot(np.maximum(np.maximum(X - cur[0], cur[0] - X - w), 0), np.maximum(np.maximum(Y - cur[1], cur[1] - Y - h), 0)) + .02 * np.abs(Y + h / 2 - cur[1])
    d = d + 60. * over(tip, 5) + 90. * over((cur[0] - 34, cur[1] - 34, 68, 68), 0)
    for r in keep: d = d + over(r, 0) / 25.                                      # the slots stay free: the mouse goes on to the next item there
    i = np.unravel_index(d.argmin(), d.shape); return int(X[i]), int(Y[i])


class Panel(QWidget):
    def __init__(self, look, market, prices, cfg):
        """look: the Overlay (fonts, icons). prices: () -> prices.Prices"""
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.setMouseTracking(True); self.setWindowTitle('EE2 Price Overlay - item')
        self.look, self.market, self.prices, self.cfg = look, market, prices, cfg; self.key = self.it = self.s = self.ans = self.info = None; self.pin = False; self.hits, self.ops, self.under = [], [], None; self.busy = ''
        self.scale, self.gone, self.near = 1., 0., 1e9; self.began, self.came, self.note = None, 0., lambda t: None; self.foot = None; self.later = QTimer(self); self.later.setSingleShot(True); self.later.timeout.connect(self.ask)
        self.eye = QTimer(self); self.eye.setInterval(50); self.eye.timeout.connect(self.watch); self.raised = None; self.away = self.rest = False; self.held = lambda: True; self.front = (0, True, False)

    # ---- what is shown -----------------------------------------------------------------------------------------
    def open(self, d):
        """d: from hover.Hover: dict(key, item, search, info, count, tip, cur, view=(window rect, scale), keep)"""
        if self.pin and d['key'] != self.key: return
        new = d['key'] != self.key or not self.isVisible(); self.it, self.info, self.count = d['item'], d['info'], d['count']; self.gone = 0.
        if new: self.key, self.s, self.ans, self.busy, self.pin = d['key'], None, None, '', False; self.later.stop()
        if d['search'] is not None and self.s is None:
            self.s = d['search']; trade.free(self.s); self.rest = False
            if not self.take() and self.cfg['check_auto'] and self.s['auto']:
                self.rest = not self.market.doing(d['key']) and not self.market.room(d.get('shop'))
                if not self.rest: self.ask()
        if new and d.get('rest') is not None: self.began, self.came = d['rest'], time.monotonic(); self._timed()
        self.compose(); self.last = d
        if new or d['view'] != self.view:
            self.view = d['view']; r, s = self.view; self.scale = s; room = (WIDE, self.high + (0 if not d['expect'] or self.ans else 70 if self.s else 220)); x, y = spot(d['tip'], d['cur'], room, r[2] / s, r[3] / s, d['keep']); self.at = (x, y)
            self.foot = d['foot'] if d.get('foot') and y + room[1] <= d['foot'] + 6 else None          # stands on the description: grow upwards
        self.fit(); self.eye.start()

    def early(self, d):
        """From the thread of hover.Hover, before the card is shown: asks the market, unless this one is known or too much was asked lately.
        Not when poe.ninja has a price, which is there at once: the few searches are kept for the others, and for cards that are really shown."""
        s, st = d['search'], self.cfg['trade_status']
        if self.pin or not s or d['info'] or not s['auto'] or not self.cfg['check_auto'] or self.market.doing(d['key']): return
        trade.free(s)
        if not self.market.look(s, st) and self.market.room(d.get('shop'), True): self.market.ask(d['key'], s, st)

    def forget(self, key):
        """The mouse went on before the card was shown."""
        if key != self.key: self.market.cancel(key)

    def take(self):
        """The answer that is known already. -> is there one?"""
        self.ans = a = self.market.look(self.s, self.cfg['trade_status'])
        if a: self.busy = ''; self.s['need'] = a.get('need', self.s['need'])
        return bool(a)

    def _timed(self):
        """How long the player waited, for the log."""
        if self.began is not None and self.ans: self.note(f'card after {self.came - self.began:.1f} s, price of the market after {time.monotonic() - self.began:.1f} s'); self.began = None

    def fit(self):
        r, s = self.view; y = self.foot - self.high if self.foot else min(self.at[1], r[3] / s - self.high - 6); self.setGeometry(round(r[0] + self.at[0] * s), round(r[1] + max(4, y) * s), round(WIDE * s), round(self.high * s))
        if not self.isVisible():
            self.show()
            if self.raised: self.raised()
        self.update()

    def leave(self):
        """The game no longer shows the description."""
        if not self.gone: self.gone = time.monotonic()

    def ours(self):
        """Is the game or this program in front, and no other program over the game?"""
        g = win.u.GetForegroundWindow()
        if g != self.front[0]: self.front = (g, not g or win.own(g), bool(g) and 'pathofexile' in win.exe_of(g))
        r = win.rect(g) if self.front[2] else None; return self.front[1] or bool(r) and win.in_view(g, r)

    def clicked(self, shop=False):
        """A click in the game: the player does something, so out of the way. A pinned card only makes room for the window with the price of a sale."""
        if self.key is None: return
        if self.far() == 0: self.leave()                                       # the card came up under the mouse: it goes when the mouse does
        elif not self.pin: self.shut()
        elif shop and self.isVisible():
            r, s = self.view; d = self.last; W = r[2] / s; self.foot = None; self.at = spot(d['tip'], d['cur'], (WIDE, self.high), W, r[3] / s, (*d['keep'], (W / 2 + PRICE_WINDOW[0], *PRICE_WINDOW[1:]))); self.fit()

    def shut(self):
        self.eye.stop(); self.later.stop(); self.pin = self.away = False; k, self.key = self.key, None; self.market.cancel(k); self.hide()
        if self.began is not None and self.s: self.note(f'card after {self.came - self.began:.1f} s, closed after {time.monotonic() - self.began:.1f} s without a price of the market: {self.busy or "resting"}')
        self.began = None

    def far(self):
        x, y = win.cursor(); g = self.geometry(); return max(g.left() - x, x - g.right(), g.top() - y, y - g.bottom(), 0)

    def watch(self):
        if not self.ours():                                                  # the player went to another program: a pinned card comes back with the game
            if self.pin: self.away = True; self.hide()
            else: self.shut()
            return
        if self.away: self.away = False; self.show()
        d = self.far()
        if not self.pin and not self.gone and not self.held(): self.leave()          # whatever was missed: no card without its item
        if d == 0:
            self.gone = time.monotonic() + .25 if self.gone else 0.
            self.near = 0; return
        if self.pin or not self.gone: self.near = d; return
        if d < self.near - 1: self.gone = max(self.gone, time.monotonic() - .45)                  # on the way to the card
        self.near = d
        if time.monotonic() - self.gone > (.9 if d < 700 else .5): self.shut()

    def ask(self, force=False):
        if self.s: self.busy = '...'; self.market.ask(self.key, self.s, self.cfg['trade_status'], force); self.redo()

    def answer(self, key, a):
        if key != self.key or not self.s: return
        if a['state'] == 'done':
            self.busy = ''; self.ans = a; self._timed()
            if a['need'] != self.s['need']: self.s['need'] = a['need']
        else: self.busy = T('trade_wait', T('sec', round(a['left']) or 1) if a['left'] < 90 else span(a['left'] + 59)) if a['state'] in ('wait', 'limit') else T('trade_busy') if a['state'] == 'busy' else T('trade_less') if a['state'] == 'less' else T('trade_error', a.get('text', ''))
        self.redo()

    def redo(self): self.compose(); self.fit() if self.isVisible() else None

    def change(self):
        """A condition was changed: search again when the hand rests."""
        self.s['touched'] = True; self.s['relax'] = False; a = self.market.look(self.s, self.cfg['trade_status'])
        if a: self.ans = a; self.busy = ''; self.later.stop()
        else: self.busy = '...'; self.later.start(650)
        self.redo()

    # ---- money ---------------------------------------------------------------------------------------------------
    def value(self, name):
        p = self.prices()
        if name == 'Divine Orb': return 1.
        k = {'Exalted Orb': 'exalted', 'Chaos Orb': 'chaos'}.get(name)
        if k and p.rates.get(k): return 1 / p.rates[k]
        i = p.by_name.get(name); return i and i['value']

    def unit(self):
        """The currency most of the offers use."""
        n = {}
        for r in (self.ans or {}).get('rows', []):
            if r['cur'] in ('divine', 'exalted', 'chaos'): n[r['cur']] = n.get(r['cur'], 0) + 1
        return max(n, key=n.get) if n else None

    def money(self, v, own=False):
        """-> (text, name of the currency). own: in the currency that suits this value, not in that of the offers"""
        ex, ch = (self.prices().rates.get(k) or 0 for k in ('exalted', 'chaos')); u = not own and self.unit() or ('divine' if v >= .5 else 'chaos' if v * ch >= 5 else 'exalted')
        x = v * dict(divine=1, exalted=ex, chaos=ch)[u]; return (f'{x:,.0f}' if x >= 10 else f'{x:.1f}'.rstrip('0').rstrip('.') if x >= 1 else f'{x:.2g}'), trade.MONEY[u]

    def icon(self, name):
        i = self.prices().by_name.get(name); i = i['icon'] if i else {'Divine Orb': 'icons/stackablecurrency_currencymodvalues.webp', 'Exalted Orb': 'icons/stackablecurrency_currencyaddmodtorare.webp', 'Chaos Orb': 'icons/stackablecurrency_currencyrerollrare.webp'}.get(name)
        return self.look.icon(i) if i else None

    # ---- layout ----------------------------------------------------------------------------------------------------
    def compose(self):
        """Works out all lines once: self.ops are drawn, self.hits can be clicked."""
        L, o, hit, w = self.look, [], [], WIDE; self.ops, self.hits = o, hit; it, s, a = self.it, self.s, self.ans; y = 10
        say = lambda *q, **k: o.append(lambda p: L.text(p, *q, **k)); wide = lambda t, px, b=False: QFontMetricsF(L.font(px, b)).horizontalAdvance(t)

        def coin(x, cy, t, name, px, col, bold=True):
            """Amount with its currency. -> right end"""
            tw = wide(t, px, bold); say(x, cy - px, tw + 3, 2 * px, t, px, col, bold); im = self.icon(name); k = px * 1.25
            if im: o.append(lambda p: p.drawImage(QRectF(x + tw + 4, cy - k / 2, k, k), im)); return x + tw + 4 + k
            t2 = name; say(x + tw + 5, cy - px, 130, 2 * px, t2, px * .8, DIM); return x + tw + 8 + wide(t2, px * .8)

        def button(x, y, t, act, on=False):
            bw = wide(t, 11.5) + 18; r = QRectF(x, y, bw, 22); hit.append((r, act))
            o.append(lambda p: (p.fillRect(r, LIT if self.under == act else SOFT), p.setPen(QPen(GOLD if on else LINE, 1)), p.setBrush(Qt.NoBrush), p.drawRect(r))); say(x + 9, y, bw, 22, t, 11.5, GOLD if on else INK); return x + bw + 6
        say(14, y, w - 84, 20, it['name'] or it['base'], 15, NAME.get(it['rarity'], INK), True, elide=True); x = w - 30
        for t, act in (('×', ('shut',)), (T('pin'), ('pin',))):
            bw = max(20, wide(t, 11 if len(t) > 1 else 16) + 10); x = min(x, w - 8 - bw) if act[0] == 'shut' else x - bw - 2; r = QRectF(x, y, bw, 20); hit.append((r, act)); lit = act[0] == 'pin' and self.pin
            o.append(lambda p, r=r, act=act: self.under == act and p.fillRect(r, LIT)); say(x + 5, y, bw, 20, t, 11 if len(t) > 1 else 16, GOLD if lit else DIM)
        y += 21
        sub = [it['base']] if it['base'] and it['base'] != it['name'] else []
        if self.count > 1: sub.append(T('pieces', self.count))
        if it.get('corrupted'): sub.append(T('corrupted'))
        if not it.get('identified', True): sub.append(T('unidentified'))
        if sub: say(14, y, w - 28, 16, ' · '.join(sub), 11.5, DIM, elide=True); y += 17
        y += 7; i = self.info; best = trade.worth(a['rows'], self.value) if a and a['rows'] else None
        if best:                                                              # the market first, poe.ninja beside it
            say(14, y, 200, 15, T('worth'), 11.5, DIM); t, n = self.money(best[0]); e = coin(14, y + 32, t, n, 27, GOLD)
            if i: say(w - 180, y, 166, 15, 'poe.ninja', 11.5, DIM, right=True); t, n = self.money(i['value'] * self.count); self._ninja(o, L, w - 14, y + 30, t, n, i)
            y += 52
        elif i:
            say(14, y, 300, 15, 'poe.ninja' + (' · ' + T('few') if i.get('est') else ''), 11.5, DIM); t, n = self.money(i['value'] * self.count); t = '~' * bool(i.get('est')) + t; e = coin(14, y + 32, t, n, 27, GOLD)
            if i.get('chg') is not None and abs(i['chg']) >= 1: o.append(lambda p, e=e, y=y: (L.trend(p, e + 62, y + 33, i['chg'])))
            if self.count > 1: t, n = self.money(i['value']); say(w - 190, y, 176, 15, T('each'), 11.5, DIM, right=True); self._ninja(o, L, w - 14, y + 30, t, n, None)
            y += 52
        elif not s: say(14, y, w - 28, 18, T('no_price'), 12.5, DIM); y += 24
        if s:
            line = self.busy if self.busy and self.busy != '...' else T('trade_busy') if self.busy else ''
            if not line and a: line = (T('found', f'{a["total"]:,}' + ('+' if a['total'] >= 10000 else '')) if a['total'] else T('found_none_close' if self._few() else 'found_none')) + (' · ' + T('cheapest', '{} {}'.format(*(lambda q: (q[0], {'Divine Orb': 'div', 'Exalted Orb': 'ex', 'Chaos Orb': 'chaos'}.get(q[1], q[1])))(self.money(best[1])))) if best else '')
            if not line: line = T('resting' if self.rest else 'not_yet')
            say(14, y, w - 28, 17, line, 12, DOWN if a and not a['total'] and not self.busy else DIM, elide=True); y += 22
            if s.get('maybe'): y = self._maybe(o, hit, say, y)
            y = self._rows(o, hit, say, wide, button, y)
        if a and a['rows'] and s: y = self._offers(o, say, coin, a, y)
        self.high = y + 8

    def _few(self): return bool(self.ans and self.ans.get('total', 9) < 3 and not self.busy and self.s.get('close') and self.s.get('loose'))          # hardly any as good as this item: offer to ask for less

    def _ninja(self, o, L, right, cy, t, n, i):
        im = self.icon(n)

        def draw(p):
            f = L.font(15, True); tw = QFontMetricsF(f).horizontalAdvance(t)
            if im: p.drawImage(QRectF(right - 19, cy - 9.5, 19, 19), im)
            L.text(p, right - 22 - tw - 3, cy - 15, tw + 3, 30, t, 15, INK, True)
            if i and i.get('chg') is not None and abs(i['chg']) >= 1: L.trend(p, right - 22 - tw - 9, cy, i['chg'])
        o.append(draw)

    def _maybe(self, o, hit, say, y):
        """What an unidentified unique can be, each with its price on poe.ninja."""
        s, w = self.s, WIDE; say(14, y, w - 28, 17, T('maybe', len(s['maybe'])), 12, INK); y += 19
        for n, (name, i) in enumerate(s['maybe']):
            r = QRectF(8, y, w - 16, 21); act = ('pick', n); hit.append((r, act)); on = s['choice'] == n; o.append(lambda p, r=r, act=act, on=on: (on or self.under == act) and p.fillRect(r, LIT if self.under == act else SOFT))
            say(14, y, w - 130, 21, name, 12.5, GOLD if on else NAME['unique'], elide=True)
            if i: t, c = self.money(i['value'], True); self._ninja(o, self.look, w - 14, y + 10.5, t, c, None)
            else: say(w - 120, y, 106, 21, T('unknown_price'), 11.5, DIM, right=True)
            y += 22
        return y + 4

    def _rows(self, o, hit, say, wide, button, y):
        s, w = self.s, WIDE; o.append(lambda p, y=y: p.fillRect(QRectF(14, y, w - 28, 1), LINE)); y += 7
        spare = sum(r['more'] and not r['on'] for r in s['rows'])                       # hardly ever matter: only on demand
        for n, r in enumerate(s['rows']):
            if r['more'] and not r['on'] and not s.get('all'): continue
            on = r['on'] and not r.get('dead'); lab = T(r['label']) if r.get('own') else r['label']; vals = r['value'] is not None and r['better'] and not r.get('dead') and not r.get('const'); room = w - 28 - 24 - (102 if vals else 0)
            if r.get('own') and r['value'] is not None: lab += f' {r["value"]:g}'
            two = wide(lab, 12) > room; h = 34 if two else 22; full = QRectF(8, y, w - 16 - (102 if vals else 0), h)
            if not r.get('dead'): hit.append((full, ('row', n)))
            o.append(lambda p, y=y, h=h, n=n, full=full: self.under and self.under[1:2] == (n,) and p.fillRect(QRectF(8, y, w - 16, h), SOFT)); self._box(o, 14, y + 4, on, r.get('dead')); col = INK if on else DIM
            if two:
                cut = self._break(lab, room, wide); say(38, y + 1, room, 16, cut[0], 12, col); say(38, y + 16, room, 16, cut[1], 12, col, elide=True)
            else: say(38, y, room, h, lab, 12, col)
            if vals:
                down = r['better'] < 0; v = r['max'] if down else r['min']; X = w - 14 - 98; Y = y + h / 2 - 10
                for k, (t, x) in enumerate((('−', X), ('+', X + 78))):
                    q = QRectF(x, Y, 20, 20); act = ('step', n, 1 if k else -1); hit.append((q, act)); o.append(lambda p, q=q, act=act: p.fillRect(q, LIT if self.under == act else SOFT)); say(x + 5.5, Y, 16, 19, t, 13, col)
                txt = T('any') if v is None else ('≤' if down else '≥') + f'{v:g}'; say(X + 20 + (58 - wide(txt, 12, True)) / 2, Y, 60, 20, txt, 12, GOLD if on and v is not None else DIM, True); hit.append((QRectF(X + 20, Y, 58, 20), ('own', n)))
            if r['rng'] and r['rng'][1] > r['rng'][0] and vals: self._roll(o, r, y + h, on); y += 5
            y += h + 1
        y += 4; x = 14; can = trade.able(s)
        for n, r in enumerate(s['flags']):
            t = r['label'] if r['key'] == 'base' else T(r['label']); bw = wide(t, 11.5) + 18
            if x + bw > w - 14: x = 14; y += 26
            x = button(x, y, t, ('flag', n), r['on'])
        if spare:
            t = T('fewer') if s.get('all') else T('more', spare)
            if x + wide(t, 11.5) + 18 > w - 14: x = 14; y += 26
            button(x, y, t, ('all',)); x += 1
        y += 28 if s['flags'] or spare else 0
        if can > 1:
            k = min(s['need'], can); say(14, y, 200, 20, T('at_least', k, can), 12, INK if k < can else DIM); X = 20 + wide(T('at_least', k, can), 12)
            for t, d in (('−', -1), ('+', 1)): q = QRectF(X, y, 20, 20); act = ('need', d); hit.append((q, act)); o.append(lambda p, q=q, act=act: p.fillRect(q, LIT if self.under == act else SOFT)); say(X + 5.5, y, 16, 19, t, 13, INK); X += 23
            y += 25
        x = 14; B = [(T('again') if self.ans else T('search'), ('again',))]
        if self.ans and self.ans.get('id'): B.append((T('open_site'), ('site',)))
        if self._few(): B.append((T('loose'), ('loose',)))
        if any(r.get('changed') for r in s['rows']) or s.get('touched') or s.get('lower'): B.append((T('reset'), ('reset',)))
        for t, act in B:
            if x + wide(t, 11.5) + 18 > w - 14: x = 14; y += 26
            x = button(x, y, t, act)
        return y + 29

    @staticmethod
    def _break(t, room, wide):
        """Two lines of a long text, at a space when there is one."""
        n = len(t)
        while n > 1 and wide(t[:n], 12) > room: n -= 1
        k = t.rfind(' ', int(n * .45), n + 1); k = k if k > 0 else n
        while 0 < k < len(t) and t[k] in 'ะาำิีึืฺุูเแโใไๅๆ็่้๊๋์ํ๎' or 0 < k < len(t) and t[k - 1] in 'เแโใไ': k -= 1
        return t[:k].rstrip(), t[k:].lstrip()

    @staticmethod
    def _box(o, x, y, on, dead):
        def draw(p):
            p.setBrush(GOLD if on else Qt.NoBrush); p.setPen(QPen(GOLD if on else QColor(255, 255, 255, 40 if dead else 110), 1.2)); p.drawRoundedRect(QRectF(x, y, 14, 14), 2, 2)
            if on: p.setPen(QPen(QColor(14, 16, 19), 2)); p.drawPolyline([QPointF(x + 3, y + 7.3), QPointF(x + 5.9, y + 10.2), QPointF(x + 11, y + 4.2)])
        o.append(draw)

    @staticmethod
    def _roll(o, r, y, on):
        """The possible values as a bar: how good this roll is, and what the search accepts."""
        lo, hi = r['rng']; x, w = 38, WIDE - 28 - 24 - 104; f = lambda v: x + w * min(1., max(0., (v - lo) / (hi - lo))); a = f(r['min']) if r['min'] is not None else x; b = f(r['max']) if r['max'] is not None else x + w

        def draw(p):
            p.fillRect(QRectF(x, y, w, 2), LINE); p.fillRect(QRectF(a, y, max(0, b - a), 2), MARK if on else LINE); p.fillRect(QRectF(f(r['value']) - 1.5, y - 2, 3, 6), GOLD if on else DIM)
        o.append(draw)

    def _offers(self, o, say, coin, a, y):
        w = WIDE; o.append(lambda p, y=y: p.fillRect(QRectF(14, y, w - 28, 1), LINE)); y += 6; now = time.time(); rows, last = [], None
        for r in a['rows']:
            k = (r['amount'], r['cur'])
            if last and last[0] == k: last[2].append(r)
            else: last = (k, r, [r]); rows.append(last)
        for (amount, cur), r, same in rows[:6]:
            e = coin(14, y + 10, f'{amount:g}', trade.money_name(cur), 13, INK)
            if len(same) > 1: say(max(e + 8, 96), y, 60, 20, f'× {len(same)}', 12, DIM)
            say(150, y, 120, 20, T('listed', span(max(60, now - max(q['time'] for q in same)))), 11.5, DIM)
            if any(q['hot'] for q in same): say(w - 134, y, 120, 20, T('hot'), 11.5, GOLD, right=True)
            y += 20
        return y

    # ---- mouse ------------------------------------------------------------------------------------------------------
    def _at(self, e):
        q = e.position() / self.scale
        for r, act in reversed(self.hits):
            if r.contains(q): return act
        return None

    def mouseMoveEvent(self, e):
        u = self._at(e)
        if u != self.under: self.under = u; self.setCursor(Qt.PointingHandCursor if u else Qt.ArrowCursor); self.update()

    def leaveEvent(self, _): self.under = None; self.update()

    def wheelEvent(self, e):
        u = self._at(e); d = 1 if e.angleDelta().y() > 0 else -1
        if u and u[0] in ('row', 'own', 'step'): self.step(u[1], d)
        elif u and u[0] == 'need': self.do(('need', d))
        e.accept()

    def step(self, n, d):
        r = self.s['rows'][n]
        if r['value'] is None or not r['better'] or r.get('dead'): return
        k = 'max' if r['better'] < 0 else 'min'; big = max(r['step'], round(abs(r['value']) / 40)); v = r[k] if r[k] is not None else r['value']; r[k] = round(v + d * big, 2); r['changed'] = True
        if not r['on']: self.s['need'] += r['key'] not in ('dps',) and not r.get('prop'); r['on'] = True
        self.change()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self.do(self._at(e))
        elif e.button() == Qt.RightButton: self.shut()
        e.accept()

    mouseDoubleClickEvent = mousePressEvent

    def do(self, act):
        if not act: return
        k, s = act[0], self.s
        if k == 'shut': self.shut()
        elif k == 'pin': self.pin = not self.pin; self.redo()
        elif k == 'row':
            r = s['rows'][act[1]]; full = s['need'] >= trade.able(s); r['on'] = not r['on']; can = trade.able(s); s['need'] = can if full else max(1, min(s['need'], can)) if can else 0; self.change()
        elif k == 'step': self.step(act[1], act[2])
        elif k == 'own':                                                     # the number itself: exactly this roll, any value, back to the start
            r = s['rows'][act[1]]; m = 'max' if r['better'] < 0 else 'min'; r[m] = None if r[m] == r['value'] else r['value']; r['changed'] = True; r['on'] = True; self.change()
        elif k == 'pick':
            q = s['make'](None if s['choice'] == act[1] else act[1]); self.s, self.it, self.info = q, q['item'], q['info']; self.busy = ''; trade.free(q); self.redo() if self.take() else self.ask()
        elif k == 'all': s['all'] = not s.get('all'); self.redo()
        elif k == 'flag': s['flags'][act[1]]['on'] ^= True; self.change()
        elif k == 'need': s['need'] = max(0, min(trade.able(s), min(s['need'], trade.able(s)) + act[1])); self.change()
        elif k == 'again': s['relax'] = False; self.ask(True)
        elif k in ('reset', 'loose'): self.s = s['fresh' if k == 'reset' else k](); self.s['lower'] = k == 'loose'; self.ans = None; trade.free(self.s); self.redo() if self.take() else self.ask()
        elif k == 'site': webbrowser.open(trade.page(self.ans))

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing); p.scale(self.scale, self.scale); p.fillRect(QRectF(0, 0, WIDE, self.high), BACK); self.look.card(p, 0, 0, WIDE, self.high)
        for f in self.ops: f(p)
        p.end()
