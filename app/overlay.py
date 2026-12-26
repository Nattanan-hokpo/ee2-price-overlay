"""The click-through picture drawn on top of the game."""
import os, time
import win
from follow import place
import numpy as np, cv2
from PySide6.QtCore import QRect, QRectF, Qt, QPointF, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPixmap, QRegion
from PySide6.QtWidgets import QWidget
from paths import DATA
from text import span, t as T

INK, DIM, GOLD, LINE = QColor('#f4f4f2'), QColor('#a9abad'), QColor('#f2e35c'), QColor(255, 255, 255, 38)
UP, DOWN = QColor('#8fd694'), QColor('#ff9a8a')
CARD, PILL = QColor(14, 16, 19, 236), QColor(6, 7, 8, 225)


def load_image(rel):
    try: im = cv2.imdecode(np.fromfile(os.path.join(DATA, rel), np.uint8), cv2.IMREAD_UNCHANGED)
    except OSError: return None
    if im is None: return None
    if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    if im.shape[2] == 3: im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    im = np.ascontiguousarray(im); return QImage(im.data, im.shape[1], im.shape[0], im.shape[1] * 4, QImage.Format_ARGB32).copy()


def num(v):
    if v <= 0: return '0'
    if v < .01: return '<0.01'
    if v >= 9.95: return f'{v:,.0f}'
    return f'{v:.1f}'.rstrip('0').rstrip('.') if v >= .995 else f'{v:.2f}'.rstrip('0') if v >= .095 else f'{v:.3f}'.rstrip('0')


class Glass(QWidget):
    """A window over the game that can only be looked at: clicks go through."""
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setWindowTitle('EE2 Price Overlay'); self.raised = None                          # raised: called after the window came to the front

    def cover(self, r):
        if (self.x(), self.y(), self.width(), self.height()) != tuple(r): self.setGeometry(*r)
        if not self.isVisible():
            self.show()
            if self.raised: self.raised()


    def off(self):
        """Away, with an empty picture: should another program bring the window back, there is nothing on it."""
        if self.isVisible(): self.repaint(); self.hide()


def sweep(windows):
    """Hide what Windows shows although it was hidden here. A tool that controls the screen hides the windows of other programs for its pictures and
    brings them back later, also those that were closed in the meantime; hide() does nothing for them. -> how many there were"""
    left = [w for w in windows if not w.isVisible() and w.testAttribute(Qt.WA_WState_Created) and win.u.IsWindowVisible(int(w.winId()))]
    for w in left: win.u.ShowWindow(int(w.winId()), 0)
    return len(left)


class Guard(QTimer):
    """Takes everything off the screen as soon as the game is no longer seen. Does not wait for the worker, which may be reading labels."""
    def __init__(self, visible, off, windows, log=print):
        """visible() -> may prices be drawn? off(): put the pictures away. windows: all that is drawn over the game"""
        super().__init__(); self.visible, self.off, self.windows, self.log, self.told = visible, off, windows, log, 0; self.setInterval(50); self.timeout.connect(self.tick)

    def passes(self, st):
        """What the worker has seen, or None when it comes too late."""
        return st if st is not None and self.visible() else None

    def tick(self):
        if not self.visible(): self.off()
        n = sweep(self.windows)
        if n and self.told < 20: self.told += 1; self.log(f'{n} windows were shown by another program: hidden again')


class Tags(Glass):
    """The prices next to the labels on the ground. Moves them for every picture on the screen, with ready-made pictures of the tags."""
    def __init__(self, look, follower, price):
        """look: the Overlay (fonts, icons, units). price: name -> (value in divine, is it an estimate, lowest value when it can be several things) or None."""
        super().__init__(); self.look, self.follower, self.price = look, follower, price; self.drawn, self.made, self.key, self.view, self.idle = [], {}, None, None, 0.
        self.eye = QTimer(self); self.eye.setTimerType(Qt.PreciseTimer); self.eye.setInterval(8); self.eye.timeout.connect(self.tick)

    def wake(self, st):
        """st: what the worker has seen, None when the game is not in front."""
        self.view = st and (tuple(st['rect']), st['scale'])
        if st is None: self.eye.stop(); self.drawn = []; self.off()
        elif not self.eye.isActive() and self.follower.tracks: self.idle = time.perf_counter(); self.eye.start()

    def tag(self, name, n, h):
        """-> picture of one price, or None (no price, or cheaper than the limit in the menu)"""
        key = (self.look.cfg['unit'], self.look.cfg['hide_below_ex'], tuple(self.look.rates.items()), self.view[1])
        if key != self.key: self.key = key; self.made.clear()
        v = self.price(name); k = name, n, h, v
        if k not in self.made:
            pic = None
            if v and v[0] * n >= self.look.low():
                s = self.view[1]; pic = QPixmap(round(260 * s), round(h * s)); pic.fill(Qt.transparent); p = QPainter(pic); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing); p.scale(s, s)
                w = self.look.pill(p, 0, 0, h, v[0] * n, 14, v[1], low=v[2] if len(v) > 2 else None); p.end(); pic = pic.copy(0, 0, round((w + 1) * s), pic.height())
            if len(self.made) > 300: self.made.clear()
            self.made[k] = pic
        return self.made[k]

    def tick(self):
        now = time.perf_counter(); shot = self.follower.shot; out = []
        if not self.view: return
        r, s = self.view
        for q in shot:
            pic = self.tag(q[0], q[1], min(24, round(q[5] / s)))
            if pic is None: continue
            x, y = place(q, now); X = round(x + q[4] + 4 * s)
            if X + pic.width() > r[2]: X = round(x - 4 * s) - pic.width()                  # no room on the right
            out.append((pic, X, round(y + (q[5] - pic.height()) / 2)))
        if out: self.idle = now; self.cover(r)
        elif now - self.idle > 1: self.eye.stop(); self.drawn = []; self.off(); return
        if [(id(p), x, y) for p, x, y in out] != [(id(p), x, y) for p, x, y in self.drawn]:
            old, self.drawn = self.drawn, out; g = QRegion()
            for p, x, y in old + out: g += QRect(x, y, p.width(), p.height())
            self.update(g)

    def paintEvent(self, e):
        p = QPainter(self)
        for pic, x, y in self.drawn: p.drawPixmap(x, y, pic)
        p.end()


class Key(QWidget):
    """A small button on the game: the cross of a card, or the short form of a closed card. A click on it does not reach the game, and the game keeps the keyboard."""
    def __init__(self, look, side, cross):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.setCursor(Qt.PointingHandCursor); self.setWindowTitle('EE2 Price Overlay - button')
        self.look, self.side, self.cross, self.lit, self.value, self.shown = look, side, cross, False, 0., None

    def put(self, r, value=0.):
        """r: (x, y, w, h) at a height of 1080, or None to take it away. -> did it appear?"""
        if r is None: self.lit = False; self.hide(); return False
        o, s = self.look.st['rect'], self.look.st['scale']; g = QRect(round(o[0] + r[0] * s), round(o[1] + r[1] * s), round(r[2] * s), round(r[3] * s)); new = not self.isVisible(); k = value, self.look.cfg['unit']
        if g != self.geometry(): self.setGeometry(g)
        if new: self.show()
        if k != self.shown: self.shown = k; self.value = value; self.update()
        return new

    def enterEvent(self, _): self.lit = True; self.update()
    def leaveEvent(self, _): self.lit = False; self.update()

    def mousePressEvent(self, e): e.accept()

    mouseDoubleClickEvent = mousePressEvent

    def mouseReleaseEvent(self, e):
        """Not before the button is up: otherwise this window is gone and the game gets the rest of the click."""
        e.accept()
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()): self.look.switch(self.side, not self.cross)

    def paintEvent(self, _):
        if not self.look.st: return
        p = QPainter(self); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing); s = self.look.st['scale']; p.scale(s, s); w, h = self.width() / s, self.height() / s
        p.setPen(Qt.NoPen); p.setBrush(QColor(60, 63, 68, 240) if self.lit else CARD); p.drawRoundedRect(QRectF(0, 0, w, h), 2, 2); c = GOLD if self.lit else DIM; p.setPen(QPen(c, 1.6))
        if self.cross: a = 6.5; p.drawLine(QPointF(a, a), QPointF(w - a, h - a)); p.drawLine(QPointF(w - a, a), QPointF(a, h - a))
        else:
            self.look.text(p, 8, 0, w, h, T('chip_' + self.side), 12.5, INK if self.lit else DIM); self.look.price(p, w - 20, h / 2, self.value, 12.5)
            q = QPainterPath(); q.moveTo(w - 14, h / 2 - 2.5); q.lineTo(w - 6, h / 2 - 2.5); q.lineTo(w - 10, h / 2 + 3); q.closeSubpath(); p.fillPath(q, c)
        p.end()


class Overlay(Glass):
    WIDE = dict(stash=300, inv=236)
    LIST = 868                                                                 # the list of all tabs ends left of this

    def __init__(self, cfg):
        super().__init__(); self.cfg, self.st, self.rates, self.img = cfg, None, {}, {}
        self.probe, self.nudge, self.hold = None, None, lambda: False          # is the mouse on an item? / look at the game now / is the price check open?
        self.keys = {(side, cross): Key(self, side, cross) for side in ('stash', 'inv') for cross in (True, False)}; self.force, self.why, self.tall, self.faint, self.near = set(), None, dict(stash=770, inv=98), set(), {}; self.save = lambda k, v: self.cfg.update({k: v})
        self.tucked, self.hot = False, 0; self.eye = QTimer(self); self.eye.setInterval(25); self.eye.timeout.connect(self.peek)

    def peek(self):
        """Put the cards away while the game shows an item's tooltip, faster than the game is read, and bring them back shortly after."""
        st = self.st
        if not st or not self.probe: return
        (cx, cy), (x, y, _, _), s = win.cursor(), st['rect'], st['scale']; now = time.monotonic()
        if self.hold() or self.probe(((cx - x) / s, (cy - y) / s)): self.hot = now; tuck = True
        else: tuck = self.tucked and now - self.hot < .15           # between two items the cards would only flicker
        if tuck != self.tucked:
            self.tucked = tuck; self.update(); self.arrange()
            if self.nudge: self.nudge()
        self.fade((cx - x) / s, (cy - y) / s, now)

    # ---- where the cards are -------------------------------------------------------------------------------------
    def closed(self, side):
        """Has the player closed this card? / Does the game show something that it would cover?"""
        st = self.st; return not self.cfg.get('card_' + side, True), bool(st.get('window') or side == 'inv' and st.get('left') in ('other', '?'))

    def seats(self):
        """-> {side: (x, y)} of the cards that are shown now"""
        st = self.st; W = self.width() / st['scale']; out = {}
        for side, x in (('stash', self.LIST if st.get('list') else 676), ('inv', W - 902)):
            s = st[side]
            if s and (side == 'inv' or s['tabs'] or s.get('quad')) and (side in self.force or not any(self.closed(side))): out[side] = (x, 108)
        if len(out) == 2 and out['stash'][0] + self.WIDE['stash'] + 6 > out['inv'][0]: del out['stash' if 'inv' in self.force else 'inv']          # the list of the tabs leaves room for one
        return out

    def switch(self, side, on):
        """The cross of a card, or the short form of a closed one, was clicked."""
        off, covers = self.closed(side)
        if on:
            self.force = {side}
            if off: self.save('card_' + side, True)
        else:
            self.force.discard(side)
            if not covers: self.save('card_' + side, False)
        self.update(); self.arrange()

    def arrange(self):
        """Put the buttons where they belong. A closed card leaves its total in an empty strip of its panel."""
        st = self.st; at = self.seats() if st and not self.tucked else {}; new = False
        for side in ('stash', 'inv'):
            s = st and st[side]; q = at.get(side); new |= self.keys[side, True].put(q and (q[0] + self.WIDE[side] - 27, q[1] + 6, 21, 21))
            if not s or q or self.tucked or st.get('left') == '?' or side == 'stash' and not s['tabs']: self.keys[side, False].put(None); continue
            w = QFontMetricsF(self.font(12.5)).horizontalAdvance(T('chip_' + side)) + QFontMetricsF(self.font(12.5, True)).horizontalAdvance(self.money(s['total'])[0]) + 58
            new |= self.keys[side, False].put((648 - w, 806, w, 24) if side == 'stash' else (self.width() / st['scale'] - 535 + (self.session_width() + 6 if st.get('session') else 0), 868, w, 24), s['total'])
        if new and self.raised: self.raised()

    def fade(self, x, y, now):
        """The mouse rests on a card: the player wants what is behind it, so the card becomes a shadow. Not near its cross."""
        old = set(self.faint)
        for side, (a, b) in (self.seats() if not self.tucked else {}).items():
            w, h = self.WIDE[side], self.tall[side]
            if a <= x < a + w and b <= y < b + h and not (x > a + w - 48 and y < b + 44):
                t = self.near.get(side, (now, now))[0]; self.near[side] = (t, now)
                if now - t > .15: self.faint.add(side)
            elif side in self.near and now - self.near[side][1] > .2: del self.near[side]; self.faint.discard(side)
        if self.faint != old: self.update()

    def update_state(self, st, rates):
        self.rates = rates; empty = st is None or not (st['stash'] or st['inv'] or st.get('pick'))
        if empty:
            self.st = None; self.tucked = False; self.eye.stop(); self.force.clear(); self.faint.clear(); self.arrange()
            self.off(); return
        self.st = st; why = tuple(st.get(k) for k in ('window', 'left', 'list'))
        if why != self.why: self.why = why; self.force.clear()                 # something else is open now
        if self.probe:
            if not self.eye.isActive(): self.eye.start()
            self.peek()
        self.cover(st['rect']); self.update(); self.arrange()

    # ---- helpers -----------------------------------------------------------------------------------------------
    def icon(self, rel):
        if rel not in self.img:
            i = load_image(rel); self.img[rel] = i.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation) if i else None
        return self.img[rel]

    def money(self, v):
        """value in divine -> (text, icon) in the unit chosen in the menu"""
        unit = self.cfg['unit']; ex, ch = self.rates.get('exalted') or 0, self.rates.get('chaos') or 0
        if unit == 'div' and 0 < v < .01: unit = 'ex'          # "<0.01 divine" says nothing
        if unit == 'auto': unit = 'div' if v >= .1 or not ch else 'chaos' if v * ch >= 1 else 'ex'
        if unit == 'ex' and ex: return num(v * ex), 'icons/stackablecurrency_currencyaddmodtorare.webp'
        if unit == 'chaos' and ch: return num(v * ch), 'icons/stackablecurrency_currencyrerollrare.webp'
        return num(v), 'icons/stackablecurrency_currencymodvalues.webp'

    @staticmethod
    def font(px, bold=False):
        f = QFont('Leelawadee UI'); f.setPixelSize(max(8, round(px))); f.setWeight(QFont.Bold if bold else QFont.Normal); f.setHintingPreference(QFont.PreferFullHinting); return f

    def price(self, p, right, cy, v, px, approx=False, colour=None, bold=True):
        """Right-aligned amount with its currency icon. Returns the left edge."""
        t, ic = self.money(v); t = ('~' if approx else '') + t; f = self.font(px, bold); w = QFontMetricsF(f).horizontalAdvance(t); s = px * 1.25
        im = self.icon(ic)
        if im: p.drawImage(QRectF(right - s, cy - s / 2, s, s), im)
        p.setFont(f); p.setPen(colour or self.tone(v)); p.drawText(QRectF(right - s - 2 - w - 2, cy - px, w + 2, 2 * px), Qt.AlignVCenter | Qt.AlignRight, t)
        return right - s - 4 - w

    def low(self):
        """Tags below this value stay hidden."""
        return self.cfg['hide_below_ex'] / (self.rates.get('exalted') or 300)

    @staticmethod
    def tone(v): return GOLD if v >= 1 else INK if v >= .1 else DIM

    def pill(self, p, x, y, h, v, px, approx=False, centre=None, low=None, right=None):
        """low: the other end, when it can be anything from low to v"""
        long = QFontMetricsF(self.font(px, True)).horizontalAdvance; t, _ = self.money(v); w = long(('~' if approx and low is None else '') + t) + px * 1.25 + 11
        if low is not None: gap = long(' – '); w += gap + long(self.money(low)[0]) + px * 1.25 + 4
        if centre is not None: x = centre - w / 2
        if right is not None: x = right - w
        r = QRectF(round(x), round(y), round(w), round(h)); p.setPen(Qt.NoPen); p.setBrush(PILL); p.drawRoundedRect(r, 2, 2)
        e = self.price(p, r.right() - 3, r.center().y(), v, px, approx and low is None)
        if low is not None: self.text(p, e - gap, r.top(), gap + 2, r.height(), ' – ', px, DIM); self.price(p, e - gap, r.center().y(), low, px)
        if v >= .1: p.fillRect(QRectF(r.left(), r.bottom() - 1.5, r.width(), 1.5), GOLD if v >= 1 else INK)
        return w

    # ---- painting ----------------------------------------------------------------------------------------------
    def paintEvent(self, _):
        st = self.st
        if not st: return
        p = QPainter(self); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        p.scale(st['scale'], st['scale']); W = self.width() / st['scale']; low = self.low()
        for side in ('stash', 'inv', 'pick'):
            s = st.get(side)
            if not s: continue
            for i in s['items']:
                if i['value'] < low: continue
                mark = i.get('low') or 0; mid = i['x'] + i['w'] / 2
                if i.get('named'): self.pill(p, 0, i['y'] + i['h'] - 16, 15.5, i['value'], 11, i['approx'], right=i['x'] + i['w'])          # a name stands right of the icon
                elif side == 'pick' and i['w'] > 60: self.pill(p, 0, i['y'] + i['h'] - 21, 19, i['value'], 13.5, i['approx'], mid)          # room for a larger tag
                elif mark == 16: self.pill(p, 0, i['y'] + i['h'] * .81, i['h'] * .225, i['value'], 9.6, i['approx'], mid)          # a tier ends just above: thin tag on the edge below it
                else: self.pill(p, 0, i['y'] + i['h'] - 15.5 - mark, 14.5, i['value'], 10.5, i['approx'], mid)          # tablets: above the uses left
        if self.tucked: p.end(); return                                         # the game explains an item: nothing on top of that
        for side, (x, y) in self.seats().items():
            p.setOpacity(.1 if side in self.faint else 1.); (self.stash_card if side == 'stash' else self.inv_card)(p, x, y, st[side])
        p.setOpacity(1.)
        if st.get('session') and st.get('bags', True): self.session(p, W, *st['session'])
        p.end()

    def card(self, p, x, y, w, h):
        p.setPen(Qt.NoPen); p.setBrush(CARD); p.drawRect(QRectF(x, y, w, h)); p.setPen(QPen(GOLD, 1.6)); a = 11
        for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y + h, -1, -1)):
            p.drawLine(QPointF(cx, cy), QPointF(cx + a * dx, cy)); p.drawLine(QPointF(cx, cy), QPointF(cx, cy + a * dy))

    def text(self, p, x, y, w, h, t, px, colour, bold=False, right=False, elide=False):
        f = self.font(px, bold); p.setFont(f); p.setPen(colour)
        if elide: t = QFontMetricsF(f).elidedText(t, Qt.ElideRight, w)
        p.drawText(QRectF(x, y, w, h), Qt.AlignVCenter | (Qt.AlignRight if right else Qt.AlignLeft), t)

    def headline(self, p, x, y, w, title, total, sub):
        self.text(p, x + 14, y + 10, w - 28, 18, title, 12.5, DIM, True); t, ic = self.money(total); f = self.font(32, True)
        p.setFont(f); p.setPen(GOLD); tw = QFontMetricsF(f).horizontalAdvance(t); p.drawText(QRectF(x + 14, y + 27, tw + 4, 42), Qt.AlignVCenter | Qt.AlignLeft, t)
        im = self.icon(ic)
        if im: p.drawImage(QRectF(x + 22 + tw, y + 32, 32, 32), im)
        self.text(p, x + 14, y + 70, w - 28, 17, sub, 12, DIM)

    def rows(self, p, x, y, w, s, title):
        self.text(p, x + 14, y, w - 28, 18, title, 12.5, DIM, True); y += 22; mx = s['top'][0][2] if s['top'] else 1
        for name, n, v, ic, chg in s['top']:
            im = self.icon(ic)
            if im:
                k = min(22 / im.width(), 22 / im.height()); p.drawImage(QRectF(x + 25 - im.width() * k / 2, y + 12 - im.height() * k / 2, im.width() * k, im.height() * k), im)
            left = self.price(p, x + w - 12, y + 12, v, 13)
            if chg is not None and abs(chg) >= 10: left = self.trend(p, left - 6, y + 12, chg)
            self.text(p, x + 42, y, left - x - 46, 24, f'{n:,} × {name}', 12.5, INK, elide=True)
            p.fillRect(QRectF(x + 14, y + 25, (w - 28) * max(.02, v / mx), 1.5), self.tone(v)); y += 29
        if s['more'][0]:
            self.text(p, x + 14, y, w - 28, 20, T('more', s['more'][0]), 12, DIM); self.price(p, x + w - 12, y + 10, s['more'][1], 12, colour=DIM, bold=False); y += 22
        return y

    def trend(self, p, right, cy, chg):
        """Price change of the last 7 days on poe.ninja, as a small arrow with a percentage. Returns the left edge."""
        s = f'{min(999, abs(chg)):.0f}%'; f = self.font(9.5); w = QFontMetricsF(f).horizontalAdvance(s); c = UP if chg > 0 else DOWN
        p.setFont(f); p.setPen(c); p.drawText(QRectF(right - w - 1, cy - 8, w + 2, 16), Qt.AlignVCenter | Qt.AlignLeft, s)
        x, k = right - w - 6, 3 if chg > 0 else -3; q = QPainterPath(); q.moveTo(x - 3.5, cy + k * .7); q.lineTo(x + 3.5, cy + k * .7); q.lineTo(x, cy - k); q.closeSubpath(); p.fillPath(q, c)
        return x - 5

    def _other(self, v):
        """The same amount in a second currency."""
        if self.cfg['unit'] in ('div', 'auto'): return f'≈ {v * (self.rates.get("exalted") or 0):,.0f} ex'
        return f'≈ {num(v)} div'

    def signed(self, v):
        t, _ = self.money(abs(v)); u = {'icons/stackablecurrency_currencymodvalues.webp': 'div', 'icons/stackablecurrency_currencyrerollrare.webp': 'chaos'}.get(_, 'ex')
        return ('-' if v < -1e-6 else '+') + t + ' ' + u

    def graph(self, p, x, y, w, h, hist):
        """Total value over the last days (at most 7)."""
        t0, t1 = hist[0][0], hist[-1][0]; v = [q[1] for q in hist]; lo, hi = min(v), max(v); pad = max((hi - lo) * .12, hi * .01, 1e-6); lo, hi = lo - pad, hi + pad
        at = lambda q: QPointF(x + w * (q[0] - t0) / (t1 - t0), y + h - h * (q[1] - lo) / (hi - lo)); pts = [at(q) for q in hist]
        line = QPainterPath(pts[0])
        for q in pts[1:]: line.lineTo(q)
        area = QPainterPath(line); area.lineTo(x + w, y + h); area.lineTo(x, y + h); area.closeSubpath(); p.fillPath(area, QColor(242, 227, 92, 26))
        p.setBrush(Qt.NoBrush); p.setPen(QPen(LINE, 1)); p.drawLine(QPointF(x, y + h), QPointF(x + w, y + h)); p.setPen(QPen(GOLD, 1.5)); p.drawPath(line)
        p.setPen(Qt.NoPen); p.setBrush(GOLD); p.drawEllipse(pts[-1], 2.6, 2.6); d = v[-1] - v[0]
        self.text(p, x, y + h + 1, w, 15, span(t1 - t0), 10.5, DIM); self.text(p, x, y + h + 1, w, 15, self.signed(d), 10.5, UP if d > 1e-6 else DOWN if d < -1e-6 else DIM, right=True)

    def stash_card(self, p, x, y, s):
        tabs = s['tabs']; g = s['hist'] if self.cfg.get('show_graph', True) and len(s['hist']) > 2 and s['hist'][-1][0] - s['hist'][0][0] >= 1800 else None
        old = s['age'] > 3 * 3600; w = 300; fixed = 96 + 24 + 16 + (62 if g else 0) + (18 if old else 0) + (20 if s.get('quad') else 0)
        room = 770 - fixed; show = tabs[:max(6, min(len(tabs), int((room - 22 - 29 * min(5, len(s['top'])) - 22) // 21)))] if len(tabs) > 6 else tabs          # always leave room for the most valuable
        cur = next((t for t in tabs if t[2]), None)
        if cur and cur not in show: show = show[:-1] + [cur]
        left = room - 21 * (len(show) + (len(show) < len(tabs))); n = max(0, min(len(s['top']), int((left - 44) // 29)))
        if n < len(s['top']): s = dict(s, top=s['top'][:n], more=(s['more'][0] + len(s['top']) - n, s['more'][1] + sum(q[2] for q in s['top'][n:])))
        h = fixed + 21 * (len(show) + (len(show) < len(tabs))) + (22 + 29 * len(s['top']) + (22 if s['more'][0] else 0) if s['top'] else 0)
        self.card(p, x, y, w, h); self.tall['stash'] = h; sub = self._other(s['total']) + (f' · {T("today")} {self.signed(s["today"])}' if self.cfg['show_session'] else '')
        self.headline(p, x, y, w, T('stash_total'), s['total'], sub); y += 94
        if old: self.text(p, x + 14, y - 4, w - 28, 18, T('old', span(s['age'])), 12, DOWN); y += 18
        if g: self.graph(p, x + 14, y, w - 28, 40, g); y += 62
        self.text(p, x + 14, y, w - 28, 18, T('per_tab', len(tabs)), 12.5, DIM, True)
        if s['unpriced']: self.text(p, x + 14, y, w - 26, 18, T('no_price_items', s['unpriced']), 11, DIM, right=True)
        y += 22
        if s.get('quad'): self.text(p, x + 14, y, w - 28, 18, T('quad'), 12, DOWN); y += 20
        for name, v, on in show:
            if on: p.fillRect(QRectF(x + 8, y, w - 16, 20), QColor(242, 227, 92, 34))
            left = self.price(p, x + w - 12, y + 10, v, 12.5); self.text(p, x + 14, y, left - x - 20, 20, name, 12.5, GOLD if on else INK, on, elide=True); y += 21
        if len(show) < len(tabs):
            rest = [q for q in tabs if q not in show]; self.text(p, x + 14, y, w - 28, 20, T('more_tabs', len(rest)), 12, DIM)
            self.price(p, x + w - 12, y + 10, sum(q[1] for q in rest), 12, colour=DIM, bold=False); y += 21
        if s['top']: self.rows(p, x, y + 8, w, s, T('top'))

    def inv_card(self, p, x, y, s):
        w = 236; h = 98 + (22 + 29 * len(s['top']) + (22 if s['more'][0] else 0) + 6 if s['top'] else 0); self.card(p, x, y, w, h); self.tall['inv'] = h
        self.headline(p, x, y, w, T('inv_total'), s['total'], self._other(s['total']) + (' · ' + T('no_price_slots', s['unpriced']) if s['unpriced'] else ''))
        if s['top']: self.rows(p, x, y + 98, w, s, T('inv_items'))

    def _session(self, gain, sec):
        t, ic = self.money(abs(gain)); m = int(sec // 60); return ('-' if gain < -1e-6 else '+') + t, ic, T('hour', m // 60, m % 60) if m >= 60 else T('min', m)

    def session_width(self):
        t, _, tm = self._session(*self.st['session']); a = lambda px, s, b=False: QFontMetricsF(self.font(px, b)).horizontalAdvance(s); return round(a(12.5, T('session')) + a(13, t, True) + a(12.5, tm) + 62)

    def session(self, p, W, gain, sec):
        t, ic, tm = self._session(gain, sec); x, y, w, h = W - 535, 868, self.session_width(), 24; p.setPen(Qt.NoPen); p.setBrush(PILL); p.drawRoundedRect(QRectF(x, y, w, h), 2, 2)
        f = self.font(12.5); a = QFontMetricsF(f).horizontalAdvance(T('session')) + 16
        self.text(p, x + 8, y, 90, h, T('session'), 12.5, DIM); f = self.font(13, True); tw = QFontMetricsF(f).horizontalAdvance(t)
        self.text(p, x + a, y, tw + 4, h, t, 13, DOWN if gain < -1e-6 else GOLD if gain >= 1 else INK, True); im = self.icon(ic)
        if im: p.drawImage(QRectF(x + a + 4 + tw, y + 4, 16, 16), im)
        self.text(p, x, y, w - 8, h, tm, 12.5, DIM, right=True)
