"""Remembers what was seen in every stash tab, so the total covers tabs that are not open right now, and how the total developed."""
import base64, csv, json, os, re, time
import numpy as np, cv2
from paths import DATA, EXPORTS

STEP, SETTLE = 600, 90          # seconds between two points of the graph / time a new tab gets to be read completely


def _today(): return time.strftime('%Y-%m-%d')


class Store:
    def __init__(self, league):
        self.file = os.path.join(DATA, 'stash_' + re.sub(r'\W+', '_', league) + '.json'); self.dirty = False
        self.tabs, self.inv, self.base, self.base_inv, self.start = [], None, {}, None, time.time(); self.next = 1
        self.hist, self.day = [], None                       # [[time, divine], ...] / what the day started with
        try:
            with open(self.file, encoding='utf-8') as f: d = json.load(f)
        except FileNotFoundError: d = {}
        except (OSError, ValueError):                         # damaged file: put it aside, start again
            d = {}
            try: os.replace(self.file, self.file + '.bad')
            except OSError: pass
        try:
            for t in d.get('tabs', []):
                t['img'] = cv2.imdecode(np.frombuffer(base64.b64decode(t['sig']), np.uint8), cv2.IMREAD_GRAYSCALE); self.tabs.append(t)
            self.hist = [[float(a), float(b)] for a, b in d.get('hist', [])]; self.inv = d.get('inv')
            y = d.get('day'); self.day = dict(date=y['date'], base={int(k): v for k, v in y['base'].items()}, inv=y.get('inv')) if y else None
        except (KeyError, TypeError, ValueError, cv2.error): pass
        self.next = max((t['id'] for t in self.tabs), default=0) + 1; self.known_inv = self.inv is not None; self.roll()

    def roll(self):
        """A new day starts with everything as it was last seen."""
        if self.day is None or self.day['date'] != _today():
            self.day = dict(date=_today(), base={t['id']: dict(t['items']) for t in self.tabs if t['time']}, inv=dict(self.inv) if self.inv is not None else None); self.dirty = True

    def tab(self, img, namer):
        """img: grey picture of the open tab's label. The picture is the identity, so renamed tabs count as new ones."""
        t = self.known(img)
        if t: return t
        t = dict(id=self.next, name=namer(), sig=base64.b64encode(cv2.imencode('.png', img)[1]).decode(), img=img, items={}, unpriced=0, time=0, born=time.time(), filled=0.)
        self.next += 1; self.tabs.append(t); return t

    def known(self, img):
        for t in self.tabs:
            a = t['img']
            if a.shape[0] != img.shape[0] or abs(a.shape[1] - img.shape[1]) > 3: continue
            w = min(a.shape[1], img.shape[1]) - 4
            if cv2.matchTemplate(img, a[:, 2:2 + w], cv2.TM_CCOEFF_NORMED).max() > .93: return t
        return None

    def put(self, t, items, unpriced):
        if t.get('items') == items and t['time'] and t['unpriced'] == unpriced: t['time'] = time.time()
        else: t.update(items=items, unpriced=unpriced, time=time.time()); self.dirty = True
        self.base.setdefault(t['id'], dict(items)); self.day['base'].setdefault(t['id'], dict(items))

    def put_inv(self, items):
        if items != self.inv: self.dirty = True
        self.inv = items; self.known_inv = True
        if self.base_inv is None: self.base_inv = dict(items)
        if self.day['inv'] is None: self.day['inv'] = dict(items)

    def _gain(self, value, base, inv):
        now = {t['id']: t for t in self.tabs}; s = sum(value(now[i]['items']) - value(b) for i, b in base.items() if i in now)
        return s + (value(self.inv) - value(inv) if inv is not None and self.inv is not None else 0.)

    def gain(self, value):
        """Change since the program started, at today's prices (only for tabs that were seen in this session)."""
        return self._gain(value, self.base, self.base_inv)

    def gain_today(self, value): return self._gain(value, self.day['base'], self.day['inv'])

    def note(self, value):
        """Add the present total to the graph. A tab seen for the first time was there before: it lifts the older points too,
        so opening one more tab does not look like a profit."""
        now = time.time(); tabs = [t for t in self.tabs if t['time']]
        if not tabs: return
        for t in tabs:
            if 'born' not in t: continue
            if now - t['born'] > SETTLE: del t['born'], t['filled']; continue
            v = value(t['items']); d = v - t['filled']; t['filled'] = v
            for p in self.hist: p[1] = max(0., p[1] + d)
        total = sum(value(t['items']) for t in tabs)
        if self.hist and now - self.hist[-1][0] < STEP:
            if self.hist[-1][1] == total: return
            self.hist[-1][1] = total
        else: self.hist.append([now, total])
        self.dirty = True
        if len(self.hist) > 1500:                              # older than 3 days: one point in 2 hours; older than 60 days: gone
            keep, last = [], 0
            for p in self.hist:
                if now - p[0] > 60 * 86400 or now - p[0] > 3 * 86400 and p[0] - last < 7200: continue
                keep.append(p); last = p[0]
            self.hist = keep

    def reset_session(self):
        self.base = {t['id']: dict(t['items']) for t in self.tabs if t['id'] in self.base}; self.start = time.time()
        self.base_inv = dict(self.inv) if self.inv is not None and self.base_inv is not None else None

    def clear(self): self.tabs, self.base, self.hist, self.day = [], {}, [], None; self.roll(); self.save()

    def export(self, prices, ex, head, bags):
        """Everything that is remembered as a table for Excel. -> path, or None when there is nothing yet"""
        rows = [(t['name'], k, n) for t in self.tabs for k, n in t['items'].items()] + [(bags, k, n) for k, n in (self.inv or {}).items()]
        rows = sorted(((a, k, n, prices[k]['value']) for a, k, n in rows if k in prices), key=lambda r: -r[2] * r[3])
        if not rows: return None
        os.makedirs(EXPORTS, exist_ok=True); p = os.path.join(EXPORTS, time.strftime('stash_%Y-%m-%d_%H%M%S.csv'))
        with open(p, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f); w.writerow(head.split(','))
            for a, k, n, v in rows: w.writerow([("'" + a) if a[:1] in '=+-@' else a, k, n, round(v, 5), round(v * n, 4), round(v * n * ex, 2)])
        return p

    def save(self):
        if not self.dirty: return
        d = dict(tabs=[{k: v for k, v in t.items() if k != 'img'} for t in self.tabs if t['time']], inv=self.inv, day=self.day,
                 hist=[[round(a), round(b, 5)] for a, b in self.hist]); tmp = self.file + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, self.file); self.dirty = False
