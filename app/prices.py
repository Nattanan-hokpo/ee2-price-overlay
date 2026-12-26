"""Prices and icons from poe.ninja (PoE2). Everything is kept in data/, refreshed in the background."""
import base64, difflib, hashlib, json, os, re, statistics, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from paths import DATA, ICONS, UICONS
from stats import plain

API = 'https://poe.ninja/poe2/api/'
UA = {'User-Agent': 'Mozilla/5.0 (price-overlay)', 'Accept': 'application/json'}
EXCHANGE = ['Currency', 'Fragments', 'Abyss', 'UncutGems', 'LineageSupportGems', 'Essences', 'SoulCores', 'Idols', 'Runes',
            'Ritual', 'Expedition', 'Delirium', 'Breach', 'Verisium']
UNIQUES = ['UniqueWeapons', 'UniqueArmours', 'UniqueAccessories', 'UniqueFlasks', 'UniqueCharms', 'UniqueJewels',
           'UniqueSanctumRelics', 'UniqueTablets', 'PrecursorTablets']


def _get(url, timeout=20):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


_seen = {}                 # url -> (etag, parsed answer): an unchanged list is not sent again


def _json(url):
    old = _seen.get(url); h = dict(UA)
    if old: h['If-None-Match'] = old[0]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=20) as r: d = json.loads(r.read()); tag = r.headers.get('ETag')
    except urllib.error.HTTPError as e:
        if e.code == 304 and old: return old[1]
        raise
    if tag: _seen[url] = (tag, d)
    return d


def leagues():
    return [l['name'] for l in _json(API + 'data/index-state')['economyLeagues']]


def _icon_meta(url):
    """Official icon urls carry their size in cells: {"w":2,"h":3,...}"""
    try:
        part = url.split('/image/')[1].split('/')[0]; d = json.loads(base64.b64decode(part + '=' * (-len(part) % 4)))[2]
        return int(d.get('w', 1)), int(d.get('h', 1))
    except Exception:
        return 1, 1


def rolls(l):
    """The possible values of each stat of a unique: {text without numbers: [lowest, highest]}"""
    out = {}; one = lambda s: float(s.replace(',', ''))
    for m in [*l.get('implicitModifiers', []), *l.get('explicitModifiers', []), *l.get('grantedSkillModifiers', [])]:
        t = re.sub(r'\[(?:[^\[\]|]*\|)?([^\[\]]*)\]', r'\1', m.get('text', '')); r = [tuple(sorted((one(a) * k, one(b or a) * k))) for sg, a, b in re.findall(r'([-+]?)\(?(-?\d[\d,]*(?:\.\d+)?)(?:-(-?\d[\d,]*(?:\.\d+)?)\))?', t) for k in [-1 if sg == '-' else 1]]
        if m in l.get('grantedSkillModifiers', []): t = 'Grants Skill: ' + t
        if r: out[plain(re.sub(r'\((-?\d[\d,.]*)--?\d[^()]*\)', r'\1', t))] = [sum(x[0] for x in r) / len(r), sum(x[1] for x in r) / len(r), r]          # r: number by number
    return out


PARTS = {'Regal Shard': 'Regal Orb', 'Chance Shard': 'Orb of Chance', 'Transmutation Shard': 'Orb of Transmutation', "Artificer's Shard": "Artificer's Orb"}          # ten of them become one


def fair(value, volume, days):
    """The last price of something that hardly anybody trades can be anything: one odd trade made a Regal Shard worth 168 Exalted Orbs.
    value: in divine. volume: value of all that was traded, or None. days: changes in % of the last seven days, None without a trade. -> (value or None, is it an estimate)"""
    now = days[-1] if days else None
    if volume is None or now is None or now <= -100 or not value: return value, False
    past = [value * (100 + c) / (100 + now) for c in days if c is not None]; pieces = volume / value
    if len(past) < 3: return (value, False) if pieces >= 100 else (None, True)          # new on the market
    return (statistics.median(past[-4:]), True) if pieces < 60 and volume < 50 else (value, False)


def rough(i):
    """Is the price of this entry an estimate? It gets a ~ in front."""
    return i['kind'] != 'x' or bool(i.get('est'))


def shards(items):
    """One shard is a tenth of its orb, when its own price says nothing or more than the whole orb."""
    by = {i['name']: i for i in items if i['kind'] == 'x'}
    for a, b in PARTS.items():
        if a in by and by.get(b, {}).get('value') and (by[a].get('est') or by[a]['value'] is None or by[a]['value'] > by[b]['value']): by[a].update(value=by[b]['value'] / 10, est=True)


class Prices:
    def __init__(self, league, log=print):
        self.league, self.log = league, log
        self.file = os.path.join(DATA, 'prices_' + re.sub(r'\W+', '_', league) + '.json')
        self.items, self.rates, self.by_name, self.time, self.version, self.exact, self.on_base, self.old = [], {}, {}, 0, 0, {}, {}, False
        self.lock = threading.Lock(); self.error = None; self.fails, self.next, self.todo = 0, 0, 0
        try:
            with open(self.file, encoding='utf-8') as f: self._use(json.load(f))
        except Exception: pass

    def _use(self, d):
        by = {i['name']: i for i in d['items'] if i['kind'] == 'x'}; base = {}
        for i in sorted(d['items'], key=lambda i: (i.get('n', 9) < 3, i['value'])):      # cheapest variant that is really listed
            if i['kind'] != 'x': by.setdefault(i['name'], i)
            if i['kind'] == 'u': base.setdefault(i.get('base'), {}).setdefault(i['name'], i)
        self.old = any(('est' if i['kind'] == 'x' else 'mods' if i['kind'] == 'u' else 'name') not in i for i in d['items'])          # saved by an older version: get it again now
        self.exact = {(i['name'], i.get('base')): i for i in d['items'] if i['kind'] == 'u'}; self.on_base = base
        self.items, self.rates, self.by_name, self.time = d['items'], d['rates'], by, d['time']          # read by another thread: complete or not at all
        self.version += 1

    def maybe(self, base, names=()):
        """What an unidentified unique with this base can be. names: all that exist, for some have no price. -> [(name, entry or None)], the dearest first"""
        have = self.on_base.get(base, {}); rest = [n for n in names if n not in have and n != 'INCOMPLETE' and not difflib.get_close_matches(n, have, 1, .85)]          # poe.ninja spells one of them differently
        return sorted(have.items(), key=lambda q: -q[1]['value']) + [(n, None) for n in rest]

    def due(self, minutes):
        """Time of the next automatic refresh. After a failure: again in 1, 2, 4, ... at most 15 minutes."""
        return self.next if self.fails else 0 if self.old else self.time + minutes * 60

    def update(self):
        """One automatic refresh; never raises."""
        try: ok = self.refresh()
        except Exception as e: ok = False; self.error = repr(e); self.log('price refresh: ' + self.error)
        self.fails = 0 if ok else self.fails + 1; self.next = time.time() + min(60 * 2 ** (self.fails - 1), 900) if self.fails else 0
        return ok

    def refresh(self):
        lg = urllib.parse.quote(self.league); items, rates = [], {}; failed = []

        def one(job):
            kind, t = job
            path = 'exchange/current/overview' if kind == 'x' else 'stash/current/item/overview'
            for k in range(3):
                try: return _json(f'{API}economy/{path}?league={lg}&type={t}')
                except Exception as e: err = e; time.sleep(1 + k)
            failed.append(f'{t}: {err}'); return None
        jobs = [('x', t) for t in EXCHANGE] + [('u', t) for t in UNIQUES]
        with ThreadPoolExecutor(3) as ex: res = list(ex.map(one, jobs))
        for (kind, t), d in zip(jobs, res):
            if not d or not d.get('lines'): continue
            core = d.get('core', {}); r = core.get('rates', {}); prim = core.get('primary', 'divine')
            f = 1.0 if prim == 'divine' else 1.0 / r['divine'] if r.get('divine') else None      # -> value in divine
            if f is None: continue
            if t == 'Currency' and prim == 'divine': rates = {'exalted': r.get('exalted'), 'chaos': r.get('chaos')}
            if kind == 'x':
                val = {l['id']: l for l in d['lines']}
                for i in d['items']:
                    l = val.get(i['id'])
                    if not l or l.get('primaryValue') is None: continue
                    s = l.get('sparkline') or {}; vol = l.get('volumePrimaryValue'); v, est = fair(l['primaryValue'] * f, None if vol is None else vol * f, s.get('data'))
                    items.append(dict(kind='x', cat=t, name=i['name'], value=v, est=est, chg=None if est else s.get('totalChange'), w=1, h=1, url=i['image'],
                                      icon='icons/' + re.sub(r'[^a-z0-9.]+', '_', i['image'].split('/items/')[-1].lower())))
            else:
                clean = {l['name'] for l in d['lines'] if not l.get('corrupted')}
                for l in d['lines']:
                    if l.get('primaryValue') is None or l.get('corrupted') and l['name'] in clean: continue      # some exist only corrupted
                    w, h = _icon_meta(l['icon'])
                    items.append(dict(kind='t' if t == 'PrecursorTablets' else 'u', cat=t, name=l['name'], base=l.get('baseType'), mods=rolls(l),
                                      variant=l.get('variant'), n=l.get('listingCount', 0), value=l['primaryValue'] * f, chg=(l.get('sparkLine') or {}).get('totalChange'), w=w, h=h, url=l['icon'],
                                      icon='icons_unique/' + hashlib.sha1(l['icon'].encode()).hexdigest()[:16] + '.png'))
        if sum(i['kind'] == 'x' for i in items) < 100 or not rates.get('exalted'):
            self.error = '; '.join(failed) or 'poe.ninja returned no data'; self.log('price refresh failed: ' + self.error); return False
        if failed and self.items:                              # keep the old numbers of a category that failed
            got = {i['cat'] for i in items}; items += [i for i in self.items if i['cat'] not in got]
        shards(items); none = sorted(i['name'] for i in items if i['value'] is None); items = [i for i in items if i['value'] is not None]          # no price is better than a wrong one
        self._icons(items)
        d = dict(items=items, rates=rates, time=time.time()); tmp = self.file + '.tmp'
        
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, self.file)
        with self.lock: self._use(d)
        self.error = '; '.join(failed) or None
        self.log(f'prices: {len(items)} items, 1 div = {rates["exalted"]} ex, {sum(bool(i.get("est")) for i in items)} estimated' + (f', no price for {none}' if none else '') + (f', failed {failed}' if failed else '')); return True

    def _icons(self, items):
        todo = {i['icon']: i['url'] for i in items if not os.path.exists(os.path.join(DATA, i['icon']))}

        def dl(kv):
            try:
                b = _get(kv[1]); p = os.path.join(DATA, kv[0])
                with open(p + '.tmp', 'wb') as f: f.write(b)
                os.replace(p + '.tmp', p)
            except Exception as e: self.log(f'icon failed {kv[1][-60:]}: {e}')
            self.todo -= 1
        if todo:
            self.todo = len(todo)
            with ThreadPoolExecutor(6) as ex: list(ex.map(dl, todo.items()))

    def decoys(self, icons):
        """Icons of items without a price, so that they are not mistaken for a priced look-alike. -> file paths"""
        art = lambda u: os.path.splitext(u.split('/')[-1])[0].lower()
        priced = {art(i['url']) for i in self.items}; names = {i['name'] for i in self.items}; out, todo = [], {}
        for url, name in icons.items():
            if name in names or art(url) in priced: continue
            rel = 'icons_decoy/' + hashlib.sha1(url.encode()).hexdigest()[:16] + '.png'; out.append(rel); todo[rel] = url
        self._icons([dict(icon=k, url=v) for k, v in todo.items()])
        return [p for p in (os.path.join(DATA, r) for r in out) if os.path.exists(p)]
