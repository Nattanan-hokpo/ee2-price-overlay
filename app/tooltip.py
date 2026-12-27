"""Finds the description the game shows for the item under the mouse, and cuts it into lines of text. Works on the picture only (height 1080)."""
import difflib, re
import numpy as np, cv2
from collections import Counter
from names import norm
from trade import CATEGORY

# colour of the title -> rarity (RGB, only the direction counts)
TITLE = dict(unique=(225, 98, 34), rare=(255, 225, 90), magic=(136, 136, 255), normal=(200, 200, 200), currency=(158, 150, 122), gem=(27, 162, 155))


def _boxes(img):
    """Pieces of bright text -> [(x0, y0, x1, y1)]"""
    c = cv2.split(img); m = cv2.threshold(cv2.max(cv2.max(c[0], c[1]), c[2]), 92, 1, cv2.THRESH_BINARY)[1]; m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, 25), np.uint8))
    _, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8); out = []
    for k, (x, y, w, h, a) in enumerate(st.tolist()):
        if k and w >= 22 and 9 <= h <= 34 and a > .2 * w * h: out.append((x, y, x + w, y + h))
        elif k and w >= 60 and 34 < h <= 130 and a > .12 * w * h:                  # two or more lines that touch: a letter reaches down to the next one
            z = lab[y:y + h, x:x + w] == k; full = np.r_[0, z.sum(1) > .07 * w, 0].astype(np.int8); e = np.flatnonzero(np.diff(full))
            for p, q in zip(e[::2].tolist(), e[1::2].tolist()):
                c = np.flatnonzero(z[p:q].any(0))
                if 9 <= q - p <= 34 and len(c) > .5 * (c[-1] - c[0]) and c[-1] - c[0] >= 22: out.append((x + int(c[0]), y + p, x + int(c[-1]) + 1, y + q))
    return out


def _bar(img, cx, y0, y1, least=38, most=1000):
    """The frame line of the title bar: one colour from end to end, as far to the left of cx as to the right. -> (x0, x1, y) or None"""
    best = None; W = img.shape[1]
    for y in range(max(0, y0), min(max(0, y1), len(img))):
        row = img[y].astype(np.int16); c = np.median(row[max(0, cx - 50):cx + 50], 0)
        if c.max() < least: continue
        ok = cv2.morphologyEx((np.abs(row - c).max(1) < 34).astype(np.uint8)[None], cv2.MORPH_CLOSE, np.ones((1, 9), np.uint8))[0]
        if not ok[cx]: continue
        l = cx - int(np.argmin(np.append(ok[:cx + 1][::-1], 0))) + 1; r = cx + int(np.argmin(np.append(ok[cx:], 0))) - 1; w = r - l
        if 200 <= w <= most and abs((l + r) / 2 - cx) < 12 and (best is None or w > best[1] - best[0]): best = (l, r, y)
    return best


def colour(img, b):
    """Colour of the letters in a box."""
    c = img[b[1]:b[3], b[0]:b[2]].reshape(-1, 3)
    if not len(c): return np.zeros(3)                                              # at the edge of the screen
    v = c.max(1); return np.median(c[v >= np.percentile(v, 93)], 0)[::-1]


def rarity(rgb):
    v = rgb / (np.linalg.norm(rgb) + 1e-6); return max(TITLE, key=lambda k: float(v @ np.array(TITLE[k]) / np.linalg.norm(TITLE[k])) - (.02 if k == 'normal' and rgb.max() < 185 else 0))


def _no_icon(b):
    """A granted skill has its picture in front of the text."""
    if b[3] - b[1] < 24: return b
    m = (b[1] + b[3]) // 2; return b[0] + 31, m - 9, b[2], m + 9


def find(img, cur=None):
    """-> dict(rect=(x, y, w, h), rarity, title=[box], lines=[(box, colour)], cx, column) of the description, or None.
    The market of the game shows several of them, one above the other: then it is the one beside the mouse (cur), and column is the place of them all."""
    B = _boxes(img); c = Counter((b[0] + b[2]) // 2 for b in B); top = sorted(((c[k - 1] + c[k] + c[k + 1], c[k], k) for k in c), reverse=True)
    for n, _, cx in top[:3]:
        if n < 3: break
        rows = sorted((b for b in B if abs((b[0] + b[2]) / 2 - cx) <= 3), key=lambda b: b[1]); rows = [b for b in rows if not any(b[2] - b[0] > q[2] - q[0] + 200 and b[1] < q[3] and q[1] < b[3] for q in rows)]          # not the frame around a title
        out, i = [], 0
        while i < len(rows) - 1:
            t, i = _one(img, rows, i, cx)
            if t: out.append(t)
        if not out: continue
        if len(out) == 1: return out[0]
        x0, y0 = min(t['rect'][0] for t in out), out[0]['rect'][1]; column = (x0, y0, max(t['rect'][0] + t['rect'][2] for t in out) - x0, out[-1]['rect'][1] + out[-1]['rect'][3] - y0)
        for t in out: t['column'] = column
        if len(img) - 70 < y0 + column[3]: out[-1]['part'] = True                       # the list goes on below: not all of this item can be seen
        if cur is None: return out[0]
        return next((t for t in reversed(out) if cur[1] >= t['rect'][1] - 12), None) if x0 - 330 < cur[0] < x0 + column[2] + 340 and cur[1] < y0 + column[3] + 40 else None
    return None


def _one(img, rows, i, cx):
    """The description whose title is line i. -> (dict or None, the line after it)"""
    b = rows[i]; bar = _bar(img, cx, b[1] - 26, b[1] - 3)
    if not bar and b[1] > 24: return None, i + 1                                 # at the top edge of the screen the first frame line is cut off
    low = next((l for y in range(b[3] - 2, b[3] + 52) for l in [_bar(img, cx, y, y + 1, 54)] if l and (not bar or abs(l[1] - l[0] - bar[1] + bar[0]) < 90)), None); bar = bar or low
    if not low or b[2] - b[0] > low[1] - low[0] - 60: return None, i + 1           # a title is never as wide as its frame: that is something behind it
    col = colour(img, b)
    if tone(col) == 'story': return None, i + 1                                    # brown: a line of the story, not the name of a unique
    two = low[2] - b[3] > 20; r = rarity(col); q = rows[i + 1]
    if not two and r in ('unique', 'rare') and q[1] - b[3] < 16 and rarity(colour(img, q)) == r:          # what looked like the frame was above the second line of the title
        low = next((l for y in range(q[3] - 2, q[3] + 30) for l in [_bar(img, cx, y, y + 1, 54)] if l and abs(l[1] - l[0] - bar[1] + bar[0]) < 90), (*low[:2], q[3] + 6)); two = True
    n = i + 1 + (two and i + 1 < len(rows) and rows[i + 1][1] < low[2] - 6)
    title = [b, (cx - (bar[1] - bar[0]) // 2 + 50, b[3] + 3, cx + (bar[1] - bar[0]) // 2 - 50, low[2] - 3)] if two else [b]
    body, y, x0, x1 = [], low[2], min(bar[0], low[0]), max(bar[1], low[1])
    for q in rows[n:]:
        if q[1] - y > 62 or q[2] - q[0] > x1 - x0 - 24: break
        if body and q[1] - y > 33:                                                # a wide gap with a frame in it: the next item of a list
            f = _bar(img, cx, y + 3, q[1] - 2)
            if f and f[1] - f[0] > .8 * (x1 - x0): break
        body.append(q); y = q[3]
    if not body: return None, i + 1
    top = min(bar[2] - 2, max(0, b[1] - 12))
    return dict(rect=(x0 - 1, top, x1 - x0 + 3, y + 12 - top), rarity=r, title=title, lines=[(q, colour(img, q)) for q in map(_no_icon, body)], cx=cx, rgb=col, column=None), n + len(body)


def _ruled(img, cx, y0, y1):
    """Is there one of the glowing lines that separate the parts of a description?"""
    if y1 - y0 < 4: return False
    z = img[y0:y1, cx - 60:cx + 60].astype(np.float32); m = z.mean(1); sd = z.max(2).std(1)
    return bool(((m[:, 2] > 88) & (m[:, 2] > 1.25 * m[:, 1]) & (m[:, 2] > 1.7 * m[:, 0]) & (sd < 38)).any())


def _tight(img, b, rgb):
    """A title line cut to its letters."""
    z = np.abs(img[b[1]:b[3], b[0]:b[2]].astype(np.int16) - rgb[::-1].astype(np.int16)).max(2) < 70; c = np.flatnonzero(z.sum(0) > 1); r = np.flatnonzero(z.sum(1) > 2)
    return (b[0] + int(c[0]), b[1] + int(r[0]), b[0] + int(c[-1]) + 1, b[1] + int(r[-1]) + 1) if len(c) > 8 and len(r) > 4 else b


def tone(c):
    """What the colour of a line says about it."""
    r, g, b = (float(x) for x in c)
    if b > 1.35 * max(r, g): return 'mod'                              # blue violet
    if r > 1.3 * g and g > 1.8 * b and r < 215: return 'story'          # brown: nothing of interest from here on
    if r > 1.7 * max(g, b): return 'state'                              # red: corrupted, unidentified, ...
    if b > 1.15 * r and b > 170: return 'enchant'                        # light blue: runes and enchantments
    return 'plain' if max(r, g, b) - min(r, g, b) < 28 else 'gold' if r > g > b else 'other'       # grey and white: properties, help / fractured / desecrated, ...


def cut(img, b, dx=6, dy=6): return img[max(0, b[1] - dy):b[3] + dy, max(0, b[0] - dx):b[2] + dx]


def look_of(img, t):
    """The lines as one small grey picture, to tell apart two items whose lines are equally long."""
    P = [cv2.cvtColor(cut(img, b, 0, 1), cv2.COLOR_BGR2GRAY) for b, c in t['lines'] if tone(c) != 'story']; o = np.zeros((sum(p.shape[0] for p in P), max((p.shape[1] for p in P), default=0)), np.uint8); y = 0
    for p in P: o[y:y + p.shape[0], :p.shape[1]] = p; y += p.shape[0]
    return o


def same(a, b):
    """Not one letter differs."""
    if a.shape != b.shape or not a.size: return a.shape == b.shape
    d = cv2.absdiff(cv2.threshold(a, 100, 255, cv2.THRESH_TOZERO)[1], cv2.threshold(b, 100, 255, cv2.THRESH_TOZERO)[1]); return float(cv2.blur(d, (4, 5)).max()) < 34


def print_of(t):
    """Two looks at the same item give the same value: the lengths of its lines."""
    return t['rarity'], tuple(b[2] - b[0] for b, _ in t['lines']), t['title'][0][2] - t['title'][0][0]


RANGE = r'\(-?\d[\d.]*[–-]-?\d[\d.]*\)'                      # with Alt the game shows the possible values behind a number: +29(20-30)
NUMBER = re.compile(r'[+-]?\d+(?:[.,–-]\d+)*(?:' + RANGE + ')?')


class Reader:
    """The picture of a description -> what it says."""
    def __init__(self, ocr, stats, table, index, lang):
        self.ocr, self.stats, self.bases, self.uniques, self.index = ocr, stats, table['bases'], table['uniques'], index          # index: names.NameIndex
        self.nb = {**{k: r for k, r in getattr(index, 'exact', {}).items() if r in self.bases}, **{norm(k): k for k in self.bases}}          # also as the game calls them in Thai: tablets, waystones
        self.nu = {norm(k): k for k in self.uniques}; self.lang = lang; self.odd = []; self.wanted = set(CATEGORY)

    def _near(self, s, d, least=.8):
        k = norm(s)
        if k in d: return d[k]
        m = difflib.get_close_matches(k, d, 1, least); return d[m[0]] if m else None

    def _base_in(self, s):
        """The base of a magic item stands between its other names; quality and the like stand before or after it."""
        k = norm(s); hit = max((b for b in self.nb if b in k), key=len, default=None)
        if hit: return self.nb[hit]
        w = s.split(); best = (0, None)
        for i in range(len(w)):
            for j in range(i + 1, min(len(w), i + 4) + 1):
                p = ' '.join(w[i:j]); m = difflib.get_close_matches(norm(p), self.nb, 1, .86) if len(p) > 5 else []
                if m and len(m[0]) > best[0]: best = (len(m[0]), self.nb[m[0]])
        return best[1]

    def title(self, img, t):
        """-> dict(rarity, name, base, cls): quick, enough for the price on poe.ninja. None when it is no item we know."""
        b = [_tight(img, q, t['rgb']) for q in t['title']]; r = [x[0].strip() for x in self.ocr.read([cut(img, q, 5, 4) for q in b])]; k = t['rarity']; it = dict(rarity=k, name=None, base=None, title=r); self.last = r
        if k in ('unique', 'rare') and len(r) == 2:
            it['base'] = self._near(r[1], self.nb) or self._base_in(r[1]); it['name'] = (self._near(r[0], self.nu, .75) if k == 'unique' else r[0]) or r[0]
            if k == 'unique' and not it['base'] and it['name'] in self.uniques: it['base'] = (self.uniques[it['name']] or [None])[0]
        elif k in ('unique', 'rare', 'magic', 'normal'):
            it['base'] = self._base_in(r[0])
            if k == 'normal' and it['base'] and len(norm(it['base'])) < .5 * len(norm(r[0])): it['base'] = None          # some other text with the name of an item in it
            it['name'] = r[0] if k == 'magic' else it['base']
            if not it['base'] and k in ('unique', 'rare') and t['lines']:                                          # the base was taken for the first line of the description
                r.append(self.ocr.read([cut(img, t['lines'][0][0], 5, 4)])[0][0].strip()); it['base'] = self._near(r[1], self.nb); it['name'] = (self._near(r[0], self.nu, .75) if k == 'unique' else None) or r[0]
        if not it['base']:
            it['name'] = self.index.find(' '.join(r)) or self.index.find(r[0])
            if not it['name']: return None
            it['base'] = it['name']
        it['cls'] = self.bases.get(it['base'], ''); return it

    def body(self, img, t, it):
        """Adds the properties and the stats. it: the answer of title()"""
        L = []
        for b, c in t['lines']:
            k = tone(c)
            if k == 'story': break
            L.append((b, k))
        if it['cls'] not in self.wanted: L = L[:3]                                 # a stack: only how many
        txt = self.lines([cut(img, b) for b, _ in L]); parts, y = [[]], None
        for (b, k), s in zip(L, txt):
            if y is not None and _ruled(img, t['cx'], y, b[1]): parts.append([])
            parts[-1].append((s, k)); y = b[3]
        NOTE = re.compile(r'\s*\W?\s*(b/o|price)\s*\d'); it.update(props={}, mods=[], corrupted=False, twice=False, unid_tier=None, identified=True, mirrored=False, sanctified=False); mods, need = [], False
        for i, part in enumerate(parts):
            rest = []
            for s, k in part:
                if NOTE.match(s): continue                                           # what the seller asks for
                p = self._prop(s)
                if p and p[0] == 'need': need = True; it['props']['level'] = p[1]
                elif p and p[0] in STATES: it.update({'identified': False, 'unid_tier': p[1] if p[1] is not True else None} if p[0] == 'unidentified' else dict(corrupted=True, twice=True) if p[0] == 'twice' else {p[0]: True})
                elif p and (i == 0 or not need and k == 'plain'): it['props'].setdefault(*p)
                elif p and p[0] == 'ilvl': it['props'].setdefault(*p)
                elif k in ('mod', 'enchant', 'gold', 'other') and (i or k == 'mod' and self.stats.find(s)[0] > .85): rest.append((s, k))
            if rest: mods.append(rest)
        blue = [m for m in mods if any(k != 'enchant' for _, k in m) and not all(self._skill(s) for s, _ in m)]
        c = it['cls']; tags = {c, it['name'], 'Shield' if c in ('CrestShield', 'Targe') else '', 'Unique' if it['rarity'] == 'unique' else '', 'ARMOUR' if c in ARMOUR else 'WEAPON' if c in WEAPON else ''}
        turn = lambda s: re.sub(r'^(.*?:)\s*(?:เลเวล|Level)\s*(\d+)\s+(.*?)(?:\s*\([^()]*\))?$', lambda m: f'{m[1]} {m[3]} เลเวล {m[2]}' if self.lang == 'th' else m[0], s)
        for m in mods:
            for kind in ('skill', 'enchant', 'gold', 'other', 'mod'):
                part = [turn(s) if kind == 'skill' else s for s, k in m if (kind == 'skill') == self._skill(s) and (kind == 'skill' or k == kind)]
                if not part: continue
                if kind == 'mod': want = ('implicit', 'explicit') if len(blue) > 1 and m is blue[0] or it['rarity'] == 'normal' else ('explicit', 'implicit')
                elif kind in ('gold', 'other'): want = ('fractured', 'desecrated', 'crafted', 'explicit') if kind == 'gold' else ('desecrated', 'fractured', 'crafted', 'explicit')
                else: want = ('skill',) if kind == 'skill' else ('crafted', 'enchant', 'rune', 'implicit') if any(k == 'mod' for _, k in m) else ('rune', 'enchant', 'implicit', 'crafted')          # light blue among the others: made by the player
                for q in self.stats.lines(part, tags, want):
                    ids = self.stats.stats[q['stat']][2] if q['stat'] is not None else {}
                    q['kind'] = next((w for w in want if ids.get(w)), None) or want[0]; q['ids'] = ids.get(q['kind']) or []; it['mods'].append(q)
        return it

    def lines(self, pics):
        """The text of each line. Numbers decide the price, so each is read again on its own, stretched: two narrow digits side by side (11) are easily taken for one.
        Two lines at a time: of more, all would be as wide as the longest one, which takes more than twice as long."""
        return [re.sub(RANGE, '', s) for s in self.recheck(pics, [x[0] for x in self.ocr.read(pics, 2)], self.ocr.where)]

    def recheck(self, pics, txt, at):
        todo = []
        for i, (s, w, p) in enumerate(zip(txt, at, pics)):
            if len(w) != len(s): continue
            z = (p.max(2) > 105).astype(np.uint8); z[cv2.dilate(cv2.morphologyEx(z, cv2.MORPH_OPEN, np.ones((1, 22), np.uint8)), np.ones((3, 1), np.uint8)) > 0] = 0; ink = np.r_[0, 0, 0, z.max(0), 0, 0, 0]          # without underlines
            e = np.flatnonzero(np.diff(ink)); st, en = e[::2] - 2, e[1::2] - 3                       # where pieces of ink start and end
            if not len(st): continue
            wide = np.r_[True, st[1:] - en[:-1] > 3]; st2, en2 = st[wide], en[np.r_[wide[1:], True]]          # the same for whole words
            for m in NUMBER.finditer(s):
                per = s[m.end():m.end() + 1] == '%'; a, b = w[m.start()], w[m.end() - 1 + per]; A = st2[np.abs(st2 - a + 4).argmin()]; B = en2[np.abs(en2 - b - 3).argmin()]
                if abs(A - a + 4) > 11: A = st[np.abs(st - a + 3).argmin()]                       # no space before or after it
                if abs(B - b - 3) > 11: B = en[np.abs(en - b - 3).argmin()]
                if B > A: todo.append((i, m.span(), m.group(), p[:, max(0, A - 1):B + 2]))
        def read(k, q):
            out = [''] * len(q)
            for more in ('', '()'):                                              # brackets only where the first look saw some
                n = [i for i, x in enumerate(q) if ('(' in x[2]) == bool(more)]; P = [cv2.copyMakeBorder(cv2.resize(q[i][3], None, fx=k, fy=1, interpolation=cv2.INTER_CUBIC), 0, 0, 8, 8, cv2.BORDER_REPLICATE) for i in n]
                for i, x in zip(n, self.ocr.read(P, 16, '0123456789.,+-%' + more) if n else ()): out[i] = x[0].strip('+.,%')
            return out
        fix = [(q, x) for q, x in zip(todo, read(1.35, todo)) if x != q[2].strip('+.,').replace('–', '-')]
        for ((i, (a, b), first, _), x), y in reversed(list(zip(fix, read(1.8, [q for q, _ in fix])))):
            self.odd.append((txt[i], first, x, y))
            if x == y and any(c.isdigit() for c in x) and ('(' not in first or NUMBER.fullmatch(x)): txt[i] = txt[i][:a] + ('+' if first[0] == '+' and x[0] != '-' else '') + x + txt[i][b:]
        return txt

    @staticmethod
    def _skill(s): return bool(re.match(r'\s*(ให้สกิล|Grants Skill|ให้สกล)', s))

    def _prop(self, s):
        """'Energy Shield: 27' -> ('es', 27.0)"""
        a, c, b = s.partition(':')
        if not c: a = re.sub(r'[+-]?[\d.,]+%?.*$', '', s)
        k = norm(re.sub(r'[+-]?\d[\d.,]*%?', '', a) if not c else a); m = difflib.get_close_matches(k, LABELS, 1, .78) if len(k) > 3 else []
        if not m: return None
        key = LABELS[m[0]]; v = [float(x.replace(',', '')) for x in re.findall(r'\d[\d,]*(?:\.\d+)?', b if c else s)]
        if key in STATES: return (key, int(v[0]) if v else True) if len(k) < 1.4 * len(m[0]) and (not v or key == 'unidentified') else None          # 'Unidentified (Tier 3)'
        if key == 'need': return key, float(re.search(r'\d+', b)[0]) if v and re.search('เลเวล|level', b, re.I) else 0.
        if not v: return None
        return key, sum(v[:2]) / 2 if key in ('pd', 'ed', 'fd', 'cd', 'ld', 'xd') and len(v) > 1 else v[0]


ARMOUR = {'Body Armour', 'Helmet', 'Gloves', 'Boots', 'Shield', 'Focus', 'Buckler', 'CrestShield', 'Targe'}
WEAPON = {'Two Hand Mace', 'Warstaff', 'Spear', 'Bow', 'One Hand Mace', 'Crossbow', 'Talisman', 'Two Hand Sword', 'Dagger', 'One Hand Sword', 'Staff', 'Flail', 'Wand', 'Two Hand Axe', 'One Hand Axe', 'Sceptre', 'Claw'}
STATES = ('corrupted', 'twice', 'mirrored', 'sanctified', 'unidentified')
LABELS = {norm(k): v for v, ks in dict(
    quality=('ค่าคุณภาพ', 'Quality'), ar=('ค่าเกราะ', 'Armour'), ev=('อัตราการหลบหลีก', 'Evasion Rating'), es=('โล่พลังงาน', 'Energy Shield'), ward=('วอร์ดอักขระ', 'Runic Ward'), block=('โอกาสบล็อค', 'Block chance'),
    spirit=('พลังวิญญาณ', 'Spirit'), pd=('ความเสียหายกายภาพ', 'Physical Damage'), ed=('ความเสียหายธาตุ', 'Elemental Damage'), fd=('ความเสียหายไฟ', 'Fire Damage'), cd=('ความเสียหายน้ำแข็ง', 'Cold Damage'),
    ld=('ความเสียหายสายฟ้า', 'Lightning Damage'), xd=('ความเสียหายเคออส', 'Chaos Damage'), crit=('โอกาสปะทะคริติคอล', 'Critical Hit Chance'), aps=('จำนวนครั้งการโจมตีต่อวินาที', 'Attacks per Second'),
    ilvl=('เลเวลไอเทม', 'Item Level'), area=('ด่านเลเวล', 'Area Level'), stack=('ขนาดกอง', 'Stack Size'), gem=('เลเวล', 'Level'), tier=('ระดับศิลานำทาง', 'Waystone Tier'), need=('ต้องการ', 'Requires'),
    corrupted=('มีมลทิน', 'Corrupted'), twice=('มีมลทินคู่', 'Twice Corrupted'), mirrored=('ถูกสะท้อน', 'Mirrored'), sanctified=('พิสุทธิ์', 'Sanctified'), unidentified=('ยังไม่ได้ตรวจสอบ', 'Unidentified')).items() for k in ks}
