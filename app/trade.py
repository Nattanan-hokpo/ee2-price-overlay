"""Prices of single items from the official trade site: which conditions to search with, and the search itself.

The site allows a number of searches per minute for each internet address, shared with the website and Exiled Exchange 2. Its answers say how many are
left; this program stays below that and waits when there are too few."""
import calendar, collections, copy, json, re, statistics, threading, time, urllib.error, urllib.parse, urllib.request
from stats import plain
from version import VERSION

SITE = 'https://www.pathofexile.com/'
UA = {'User-Agent': f'price-overlay/{VERSION} (desktop tool)', 'Accept': 'application/json', 'Content-Type': 'application/json'}
CATEGORY = {'Amulet': 'accessory.amulet', 'Belt': 'accessory.belt', 'Ring': 'accessory.ring', 'Body Armour': 'armour.chest', 'Boots': 'armour.boots', 'Gloves': 'armour.gloves', 'Helmet': 'armour.helmet',
            'Quiver': 'armour.quiver', 'Shield': 'armour.shield', 'Targe': 'armour.targe', 'CrestShield': 'armour.crestshield', 'Focus': 'armour.focus', 'Buckler': 'armour.buckler', 'Bow': 'weapon.bow',
            'Claw': 'weapon.claw', 'Dagger': 'weapon.dagger', 'One Hand Axe': 'weapon.oneaxe', 'One Hand Mace': 'weapon.onemace', 'One Hand Sword': 'weapon.onesword', 'Sceptre': 'weapon.sceptre',
            'Staff': 'weapon.staff', 'Two Hand Axe': 'weapon.twoaxe', 'Two Hand Mace': 'weapon.twomace', 'Two Hand Sword': 'weapon.twosword', 'Wand': 'weapon.wand', 'Warstaff': 'weapon.warstaff',
            'Crossbow': 'weapon.crossbow', 'Spear': 'weapon.spear', 'Flail': 'weapon.flail', 'Talisman': 'weapon.talisman', 'Flask': 'flask', 'Charm': 'flask.charm', 'Jewel': 'jewel', 'TowerAugment': 'map.tablet',
            'Map': 'map.waystone', 'Relic': 'sanctum.relic'}
SOLD = {'MiscMapItem', 'MapFragment', 'PinnacleKey', 'VaultKey', 'BrequelFruit', 'ExpeditionLogbook', 'Incubator', 'AssassinCoin', 'Breachstone'}          # no gear, sold one by one: searched by name when poe.ninja has no price
ELEMENTS = ('#% to Fire Resistance', '#% to Cold Resistance', '#% to Lightning Resistance')
LOCAL = dict(weapon=('Attack Speed', 'Physical Damage', 'Fire Damage', 'Cold Damage', 'Lightning Damage', 'Chaos Damage', 'Critical Hit Chance'), armour=('Armour', 'Evasion', 'Energy Shield'))
MONEY = {'transmute': 'Orb of Transmutation', 'aug': 'Orb of Augmentation', 'chance': 'Orb of Chance', 'alch': 'Orb of Alchemy', 'chaos': 'Chaos Orb', 'vaal': 'Vaal Orb', 'regal': 'Regal Orb', 'exalted': 'Exalted Orb',
         'divine': 'Divine Orb', 'annul': 'Orb of Annulment', 'artificers': "Artificer's Orb", 'fracturing-orb': 'Fracturing Orb', 'mirror': 'Mirror of Kalandra', 'hinekoras-lock': "Hinekora's Lock",
         'scrap': "Armourer's Scrap", 'whetstone': "Blacksmith's Whetstone", 'etcher': "Arcanist's Etcher", 'bauble': "Glassblower's Bauble", 'gcp': "Gemcutter's Prism", 'wisdom': 'Scroll of Wisdom'}


def money_name(cur):
    """'greater-chaos-orb' -> 'Greater Chaos Orb'"""
    return MONEY.get(cur) or ' '.join(w if w in ('of', 'the') else w.capitalize() for w in cur.split('-'))


def gear(it): return it['rarity'] in ('unique', 'rare', 'magic', 'normal') and it['cls'] in CATEGORY


# ---- which conditions ------------------------------------------------------------------------------------------
def _row(key, label, value=None, on=True, ids=(), rng=None, better=1, step=1, **more):
    """One condition that can be switched. rng: (lowest, highest roll) when it is known."""
    r = dict(key=key, label=label, value=value, on=on, ids=list(ids), rng=rng, better=better, step=step, min=None, max=None, **more)
    if value is not None and better:
        span = rng[1] - rng[0] if rng else abs(value); cut = .1 * span; f = 10 if step < 1 else 1
        if better > 0: r['min'] = int((value - cut) * f + (.999 if value - cut > 0 else 0) if not rng else (value - cut) * f + .999) / f; r['min'] = min(r['min'], value)
        else: r['max'] = max(value, int((value + cut) * f) / f)
    return r


def plan(it, stats, info=None):
    """it: from tooltip.Reader. stats: stats.StatIndex. info: the entry of a unique on poe.ninja (its 'mods' are the possible rolls).
    -> dict(rows, need, auto) of the search, None when the item is not searched for (currency, gems)"""
    k, cls = it['rarity'], it['cls']; cat = CATEGORY.get(cls); uniq = k == 'unique'; known = it['identified']
    if cls in SOLD:
        a = it['props'].get('area'); r = [dict(_row('area', 'area', a, prop='area_level', group='misc_filters', own=True), min=a)] if a else []
        return dict(name=None, base=it['base'], cat=None, unique=False, plain=False, rows=r, flags=[], need=0, auto=True)
    if not gear(it): return None
    rows, rolls, res = [], (info or {}).get('mods') or {}, []; weapon, armour = cat.startswith('weapon'), cat.startswith('armour') and cls != 'Quiver'; tablet = cls in ('TowerAugment', 'Map')
    for n, m in enumerate(it['mods']):
        if m['stat'] is None: rows.append(_row(f'm{n}', m['text'], on=False, better=0, dead=True)); continue
        ref, better, _, option, inv = stats.stats[m['stat']]; v = m['values']; v = sum(v) / len(v) if v else None; val = m['kind'] != 'rune'
        fix = stats.rows[m['row']][2] is not None and '#' not in stats.rows[m['row']][0]
        if v is not None and (m['negate'] != 0) != (inv != 0): v = -v
        rng = next(((-rolls[p][1], -rolls[p][0]) if (neg != 0) != (inv != 0) else tuple(rolls[p]) for p, neg in stats.english.get(m['stat'], ()) if p in rolls), None)
        if rng and v is not None and not rng[0] - .01 <= v <= rng[1] + .01: rng = None                             # quality, corruption, another variant
        const = uniq and (v is None or fix or rng is not None and rng[0] == rng[1])
        on = val and bool(m['ids']) and not const and (m['kind'] != 'implicit' or bool(rng) and uniq) and (m['kind'] != 'skill' or uniq)
        step = .1 if v is not None and (v != int(v) or rng and rng[1] - rng[0] < 3 and any(x != int(x) for x in rng)) else 1
        r = _row(f'm{n}', m['text'], v, on, m['ids'], rng, 0 if option or fix else better, step, kind=m['kind'], const=const, ref=ref, option=int(v) if option and v is not None else None, dead=not m['ids'])
        rows.append(r)
        if not uniq and ref in ELEMENTS and m['kind'] == 'explicit' and v: res.append(r)
    out = []
    if not uniq and known:
        p = it['props']; part = LOCAL['weapon' if weapon else 'armour'] if weapon or armour else ()
        if len(res) > 1:
            for r in res: r['on'] = False
            out.append(_row('res', 'res_total', sum(r['value'] for r in res), ids=['pseudo.pseudo_total_elemental_resistance'], own=True))
        if weapon and p.get('aps') and p.get('pd') and cls not in ('Staff', 'Wand', 'Sceptre'):
            ele = sum(p.get(x, 0) for x in ('ed', 'fd', 'cd', 'ld', 'xd')); out.append(_row('dps', 'dps', round((p['pd'] + ele) * p['aps']), prop='dps', own=True))
        elif armour:
            best = max(('ar', 'ev', 'es', 'ward'), key=lambda x: p.get(x, 0))
            if p.get(best): out.append(_row(best, best, p[best], prop=best, own=True))
        if k == 'normal' and p.get('ilvl'): out.append(dict(_row('ilvl', 'ilvl', p['ilvl'], on=p['ilvl'] >= 75, prop='ilvl', group='type_filters', own=True), min=p['ilvl']))          # what can be made of it
        if any(r.get('prop') for r in out):
            for r in rows:
                if r.get('kind') == 'explicit' and r.get('ref') and re.fullmatch(r'(#% increased|#|# to #|Adds # to #) (to )?(maximum )?(' + '|'.join(part) + r'|Armour and Evasion|Armour and Energy Shield|Evasion and Energy Shield|Armour, Evasion and Energy Shield)( Rating)?', r['ref']): r['on'] = False
    rows = out + rows; on = able(dict(rows=rows)); need = on if on <= 3 else on - on // 3
    flags = [_row('base', it['base'], on=not uniq and (tablet or k in ('magic', 'normal')), better=0, own=True)] if it['base'] and not (uniq and it['base'] not in it.get('bases', ())) else []
    if uniq and it['name'] and len(it.get('bases', ())) > 1: flags = [_row('base', it['base'], on=True, better=0, own=True)]
    flags.append(_row('corrupted', 'only_corrupted' if it['corrupted'] else 'not_corrupted', on=True, better=0, own=True, want=it['corrupted']))
    if not known: flags.append(_row('unid', 'unidentified', on=True, better=0, own=True))
    return dict(name=it['name'] if uniq and known else None, base=it['base'], cat=cat, unique=uniq, plain=k == 'normal', rows=rows, flags=flags, need=need, auto=True)


def query(s, status='securable'):
    """The search as the trade site wants it."""
    f = {}; put = lambda g, k, v: f.setdefault(g, {}).setdefault('filters', {}).__setitem__(k, v); on = {r['key'] for r in s['flags'] if r['on']}; q = dict(status=dict(option=status), stats=[dict(type='and', filters=[])])
    if s['name']: q['name'] = s['name']
    if s['base'] and ('base' in on or not s['cat'] or s['unique'] and not s['name']): q['type'] = s['base']
    if not s['name'] and 'type' not in q: put('type_filters', 'category', dict(option=s['cat']))
    if not s['name'] and s['cat']: put('type_filters', 'rarity', dict(option='unique' if s['unique'] else 'normal' if s['plain'] else 'nonunique'))
    for r in s['flags']:
        if r['key'] == 'corrupted' and r['on']: put('misc_filters', 'corrupted', dict(option='true' if r['want'] else 'false'))
        if r['key'] == 'unid' and r['on']: put('misc_filters', 'identified', dict(option='false'))
    put('trade_filters', 'collapse', dict(option='true')); st = []
    for r in s['rows']:
        if not r['on'] or r.get('dead'): continue
        v = dict(option=r['option']) if r.get('option') is not None else {k: r[k] for k in ('min', 'max') if r[k] is not None}
        if r.get('prop'): put(r.get('group', 'equipment_filters'), r['prop'], v)
        else: st.append((r, v))
    if st and s['need'] >= len(st) and all(len(r['ids']) == 1 for r, _ in st): q['stats'][0]['filters'] = [dict(id=r['ids'][0], **(dict(value=v) if v else {})) for r, v in st]
    elif st and s['need'] > 0: q['stats'].append(dict(type='count', value=dict(min=min(s['need'], len(st))), filters=[dict(id=i, **(dict(value=v) if v else {})) for r, v in st for i in r['ids']]))
    q['filters'] = f; return dict(query=q, sort=dict(price='asc'))


def able(s): return sum(r['on'] and not r.get('dead') and not r.get('prop') for r in s['rows'])


# ---- asking the site ---------------------------------------------------------------------------------------------
class Limit:
    """Keeps the number of requests below what the site allows. Everything it reports beyond our own requests counts as well."""
    def __init__(self, rules, spare, pace=()):
        """pace: (most, seconds) of our own, for the site also stops an address that asks many times in a row, without saying how many are too many."""
        self.pace = pace; self.rules, self.spare, self.own, self.other, self.until, self.refused, self.lock = rules, spare, collections.deque(maxlen=2000), collections.defaultdict(lambda: collections.deque(maxlen=1000)), 0., 0, threading.Lock()

    def wait(self):
        """Seconds until the next request may be sent."""
        now = time.time(); w = self.until - now
        with self.lock:
            for most, per, _ in self.rules:
                room = max(1, most - max(1, int(most * self.spare))); q = [t for t in sorted([*self.own, *self.other[per]]) if now - t < per]
                if len(q) >= room: w = max(w, q[len(q) - room] + per - now + .3)
            for most, per in self.pace:
                if len(self.own) >= most: w = max(w, self.own[-most] + per - now)
        return max(0., w)

    def sent(self):
        with self.lock: self.own.append(time.time())

    def heard(self, h, refused=False):
        """h: headers of an answer. refused: the site said "too many" (429)."""
        now = time.time(); get = lambda k: h.get(k) or ''
        for who in [x.strip() for x in get('X-Rate-Limit-Rules').split(',') if x.strip()] or ['Ip']:
            try: rules, state = ([tuple(int(x) for x in p.split(':')) for p in get(k).split(',')] for k in (f'X-Rate-Limit-{who}', f'X-Rate-Limit-{who}-State'))
            except ValueError: continue                                              # not in this answer
            with self.lock:
                if who.lower() == 'ip': self.rules = rules
                for (_, per, _), (n, _, ban) in zip(rules, state):
                    more = n - sum(now - t < per for t in [*self.own, *self.other[per]]); self.other[per].extend([now] * max(0, more))
                    if ban: self.until = max(self.until, now + ban + 1)
        if get('Retry-After').strip().isdigit(): self.until = max(self.until, now + int(get('Retry-After')) + 1)
        if not refused: self.refused = 0; return
        if self.until < now + 5: self.until = now + min(1800, 120 * 2 ** self.refused)          # it does not say for how long: two minutes, then twice as long each time
        self.refused += 1


class Market(threading.Thread):
    """Answers one question at a time; a newer one replaces one that is still waiting."""
    def __init__(self, league, tell, log=print, memo=None):
        """league: () -> name. tell(key, answer): called for every step. answer: dict(state='wait' | 'busy' | 'done' | 'error', ...)
        memo: file that keeps a ban over a restart."""
        super().__init__(daemon=True); self.league, self.tell, self.log = league, tell, log; self.job, self.go, self.stop = None, threading.Event(), threading.Event(); self.known = {}
        self.search, self.fetch = Limit([(5, 10, 60), (15, 60, 300), (30, 300, 1800), (600, 21600, 3600)], .34, ((1, 1.5), (2, 6), (8, 60))), Limit([(12, 4, 10), (16, 12, 300), (50, 300, 300), (1000, 21600, 1800)], .2); self.memo = memo
        try: self.search.until, self.fetch.until = (float(x) for x in json.load(open(memo)))
        except (OSError, TypeError, ValueError): pass

    def room(self, few=False):
        """May a search start by itself? Only some in five minutes: the site stops an address for ten minutes that asks too often, and Exiled Exchange 2 with it.
        few: a shop or the market of the game is open, where one looks at many items that show a price anyway."""
        now = time.time(); return sum(now - t < 300 for t in list(self.search.own)) < (4 if few else 8)

    def ask(self, key, s, status='securable', force=False): self.job = (key, copy.deepcopy(s), status, force); self.go.set()

    def cancel(self): self.job = None

    def look(self, s, status='securable'):
        """An answer that is still fresh, or None."""
        a = self.known.get(self._id(s, status)); return a if a and time.time() - a['time'] < 900 else None

    def _id(self, s, status): return self.league() + json.dumps(query(s, status), sort_keys=True)

    def _call(self, lim, path, body=None):
        lim.sent(); q = urllib.request.Request(SITE + 'api/trade2/' + path, json.dumps(body).encode() if body else None, UA)
        try:
            with urllib.request.urlopen(q, timeout=20) as r: lim.heard(r.headers); return json.loads(r.read())
        except urllib.error.HTTPError as e:
            lim.heard(e.headers, e.code in (403, 429))
            if e.code in (403, 429):
                both = max(self.search.until, self.fetch.until); self.search.until = self.fetch.until = both          # the pause is for all of the site
                n = [sum(time.time() - t < 300 for t in q.own) for q in (self.search, self.fetch)]; self.log(f'trade site: {n[0]} searches and {n[1]} fetches in the last 5 minutes'); self.log('trade site: stop until ' + time.strftime('%X', time.localtime(lim.until)) + ' ' + ' '.join(f'{k}={v}' for k, v in e.headers.items() if k.lower().startswith(('x-rate', 'retry', 'server'))))
                try: json.dump([self.search.until, self.fetch.until], open(self.memo, 'w'))
                except (OSError, TypeError): pass
            try: msg = json.loads(e.read())['error']['message']
            except Exception: msg = ''
            e.why = msg; raise

    def _patient(self, lim, job):
        """Wait for a free place. -> False when the question is no longer wanted"""
        while True:
            w = lim.wait()
            if w <= 0: return True
            if w > 1: self.tell(job[0], dict(state='wait', left=w))
            if self.stop.wait(min(w, 1.)) or self.job is not job: return False

    def run(self):
        while not self.stop.is_set():
            self.go.wait(1); self.go.clear(); job = self.job
            if not job: continue
            try: self._do(job)
            except urllib.error.HTTPError as e:
                self.log(f'trade site: {e.code} {getattr(e, "why", "")}'); self.tell(job[0], dict(state='limit' if e.code in (403, 429) else 'error', text=f'{e.code} {getattr(e, "why", "")}'.strip(), left=max(self.search.wait(), self.fetch.wait())))
            except Exception as e: self.log('trade site: ' + repr(e)); self.tell(job[0], dict(state='error', text=''))
            if self.job is job: self.job = None
            else: self.go.set()

    def _do(self, job):
        key, s, status, force = job; first = s['need']
        for turn in range(2):
            i = self._id(s, status); a = self.known.get(i)
            if not a or force or time.time() - a['time'] > 900:
                if not self._patient(self.search, job): return
                self.tell(key, dict(state='busy')); lg = self.league(); r = self._call(self.search, 'search/poe2/' + urllib.parse.quote(lg), query(s, status)); a = dict(state='done', id=r['id'], total=r.get('total') or 0, rows=[], time=time.time(), league=lg)
                if r['result']:
                    if not self._patient(self.fetch, job): return
                    a['rows'] = [x for x in map(listing, self._call(self.fetch, 'fetch/' + ','.join(r['result'][:10]) + '?query=' + r['id'])['result']) if x]
                if len(self.known) > 300: self.known.clear()
                self.known[i] = a
            if a['total'] > 2 or not s.get('relax') or s['need'] <= 0: break
            n = min(s['need'], able(s)); s['need'] = max(0, n - max(1, n // 2))                    # hardly anything like it: ask once more, for less
        self.tell(key, dict(a, need=s['need'], first=first))


def listing(x):
    try:
        l = x['listing']; p = l['price']; return dict(amount=float(p['amount']), cur=p['currency'], who=(l.get('account') or {}).get('name', ''), hot=bool(l.get('in_demand')), ilvl=x['item'].get('ilvl'),
                                                      time=calendar.timegm(time.strptime(l['indexed'][:19], '%Y-%m-%dT%H:%M:%S')), mods={m['hash'].split('stat.')[-1]: m.get('description', '') for m in x['item'].get('explicitMods', []) if isinstance(m, dict) and 'hash' in m})
    except (KeyError, TypeError, ValueError): return None


def worth(rows, value):
    """rows: listings. value: name of a currency -> divine, or None. -> (sensible price, cheapest) in divine, or None. The cheapest offers are often bait, so the middle of the first ten counts."""
    v, seen = [], set()
    for r in rows:
        w = value(money_name(r['cur']))
        if w is None or r['who'] in seen: continue
        seen.add(r['who']); v.append(w * r['amount'])
    return (statistics.median(sorted(v)[:10]), min(v)) if v else None


def page(a): return f'{SITE}trade2/search/poe2/{urllib.parse.quote(a["league"])}/{a["id"]}'
