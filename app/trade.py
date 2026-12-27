"""Prices of single items from the official trade site: which conditions to search with, and the search itself.

The site allows a number of searches per minute for each internet address, shared with the website and Exiled Exchange 2. Its answers say how many are
left; this program stays below that and waits when there are too few."""
import calendar, collections, copy, json, re, statistics, threading, time, urllib.error, urllib.parse, urllib.request
import rules
from version import VERSION

SITE = 'https://www.pathofexile.com/'
UA = {'User-Agent': f'price-overlay/{VERSION} (desktop tool)', 'Accept': 'application/json', 'Content-Type': 'application/json'}
CATEGORY = {'Amulet': 'accessory.amulet', 'Belt': 'accessory.belt', 'Ring': 'accessory.ring', 'Body Armour': 'armour.chest', 'Boots': 'armour.boots', 'Gloves': 'armour.gloves', 'Helmet': 'armour.helmet',
            'Quiver': 'armour.quiver', 'Shield': 'armour.towershield', 'Targe': 'armour.targe', 'CrestShield': 'armour.crestshield', 'Focus': 'armour.focus', 'Buckler': 'armour.buckler', 'Bow': 'weapon.bow',
            'Claw': 'weapon.claw', 'Dagger': 'weapon.dagger', 'One Hand Axe': 'weapon.oneaxe', 'One Hand Mace': 'weapon.onemace', 'One Hand Sword': 'weapon.onesword', 'Sceptre': 'weapon.sceptre',
            'Staff': 'weapon.staff', 'Two Hand Axe': 'weapon.twoaxe', 'Two Hand Mace': 'weapon.twomace', 'Two Hand Sword': 'weapon.twosword', 'Wand': 'weapon.wand', 'Warstaff': 'weapon.warstaff',
            'Crossbow': 'weapon.crossbow', 'Spear': 'weapon.spear', 'Flail': 'weapon.flail', 'TrapTool': 'weapon.trap', 'Talisman': 'weapon.talisman', 'Flask': 'flask', 'Charm': 'flask.charm', 'Jewel': 'jewel', 'TowerAugment': 'map.tablet',
            'Map': 'map', 'Relic': 'sanctum.relic'}
SOLD = {'MiscMapItem', 'MapFragment', 'PinnacleKey', 'VaultKey', 'BrequelFruit', 'ExpeditionLogbook', 'Incubator', 'AssassinCoin', 'Breachstone'}          # no gear, sold one by one: searched by name when poe.ninja has no price
MONEY = {'transmute': 'Orb of Transmutation', 'aug': 'Orb of Augmentation', 'chance': 'Orb of Chance', 'alch': 'Orb of Alchemy', 'chaos': 'Chaos Orb', 'vaal': 'Vaal Orb', 'regal': 'Regal Orb', 'exalted': 'Exalted Orb',
         'divine': 'Divine Orb', 'annul': 'Orb of Annulment', 'artificers': "Artificer's Orb", 'fracturing-orb': 'Fracturing Orb', 'mirror': 'Mirror of Kalandra', 'hinekoras-lock': "Hinekora's Lock",
         'scrap': "Armourer's Scrap", 'whetstone': "Blacksmith's Whetstone", 'etcher': "Arcanist's Etcher", 'bauble': "Glassblower's Bauble", 'gcp': "Gemcutter's Prism", 'wisdom': 'Scroll of Wisdom'}


def money_name(cur):
    """'greater-chaos-orb' -> 'Greater Chaos Orb'"""
    return MONEY.get(cur) or ' '.join(w if w in ('of', 'the') else w.capitalize() for w in cur.split('-'))


def gear(it): return it['rarity'] in ('unique', 'rare', 'magic', 'normal') and it['cls'] in CATEGORY


# ---- which conditions ------------------------------------------------------------------------------------------
def row(key, label, value=None, on=True, ids=(), rng=None, better=1, step=1, min=None, max=None, more=False, **k):
    """One condition that can be switched. rng: (lowest, highest roll) of a unique. better: 1 = higher values, -1 = lower ones. more: only shown on demand"""
    return dict(key=key, label=label, value=value, on=on, ids=list(ids), rng=rng, better=better, step=step, min=min, max=max, more=more, **k)


POINTS = {'Inscribed Ultimatum': (75, 60, 1), 'Djinn Barya': (75, 60, 45, 1)}          # from which level a trial gives more
_tiers = None


def _exact(key, label, value, group, on=True, top=None, more=False): return row(key, label, value, on, min=value, max=top, more=more, prop=key, group=group, own=True)


def plan(it, stats, info=None, close=False, every=None):
    """it: from tooltip.Reader. stats: stats.StatIndex. info: the entry of a unique on poe.ninja (its 'mods' are the possible rolls).
    close: at least the values of the item itself, and all of them; else 10% less, as Exiled Exchange 2 does it, and of a jewel's lines a third may be missing.
    every: all stats that are shown are switched on (as with close), not only those EE2 picks; what the player socketed is not counted.
    -> dict(rows, need, auto) of the search with the conditions Exiled Exchange 2 starts with, None when the item is not searched for (currency, gems)"""
    global _tiers
    k, cls, p = it['rarity'], it['cls'], it['props']; cat = CATEGORY.get(cls); uniq = k == 'unique'; known = it['identified']; named = known and it['name'] != it['base'] or it.get('guess')          # a unique called like its base: only half of the title was read, so the base and its stats have to do. guess: unidentified, but there is only one unique with this base, or the player has chosen one
    if cls in SOLD:
        a = p.get('area'); t = POINTS.get(it['base']); r = [_exact('area_level', 'area', a if not t else next(x for x in t if a >= x or x == 1), 'misc_filters', top=a if t else None)] if a else []
        if r: r[0]['value'] = a
        return dict(name=None, base=it['base'], cat=None, unique=False, rarity=None, rows=r, flags=[], need=0, auto=True, own=False, misc={}, never=[])
    if not gear(it): return None
    if _tiers is None: _tiers = rules.Tiers()
    exact = not known or k == 'normal' or not uniq and cls in rules.EXACT; fixed = rules.fixed(it); c = rules.Check(it, stats, _tiers, (info or {}).get('mods') or {}, row, stats.fixed.get(it['name'], ()) if uniq else (), close)
    c.exact() if exact else c.usual(); rows = c.rows; c.unknown(); useful = rules.USEFUL.get(cls, 82); q = p.get('quality', 0)
    if cls == 'Map' and not uniq:
        t = p.get('tier') or next((int(x) for x in re.findall(r'Tier (\d+)', it['base'] or '')), None)
        if t: rows.insert(0, _exact('map_tier', 'tier', t, 'map_filters', top=t))
    if p.get('ilvl') and useful > 1 and not uniq: rows.insert(0, _exact('ilvl', 'ilvl', min(p['ilvl'], useful), 'type_filters', exact and cls not in ('Flask', 'Charm'), more=not exact))          # what can be made of it
    if q > 20 and cls in rules.WEAPON | rules.ARMOUR | {'Flask', 'Charm'}: rows.append(_exact('quality', 'quality', q, 'type_filters', k != 'rare'))
    elif q >= (10 if cls == 'Charm' else 20) and cls in ('Flask', 'Charm'): rows.append(_exact('quality', 'quality', q, 'type_filters', cls == 'Charm', more=cls == 'Flask'))
    if it.get('unid_tier'): rows.append(_exact('unidentified_tier', 'unid_tier', it['unid_tier'], 'misc_filters', it['unid_tier'] >= 5))
    # Jewels, wands, amulets: EE2 leaves the choice to the player. Without any condition the search would find the cheapest rubbish, so all lines of the item count
    own = not uniq and not exact and cls != 'Charm' and not any(r['on'] and r.get('kind') not in ('enchant', 'skill') for r in rows)
    if own:
        for r in rows: r['on'] |= r.get('kind') in ('pseudo', *rules.EXPLICIT) and not r['more'] and not r.get('dead')
    if close if every is None else every:
        for r in rows: r['on'] |= not (r['more'] or r.get('dead') or r.get('group') or r.get('kind') == 'rune')
    on = able(dict(rows=rows)); need = on - on // 3 if own and on > 3 and not close else on; bases = it.get('bases', ()); type_ = exact and (cls != 'Map' or uniq) or cls in ('Charm', 'Relic') or it['base'] == 'Trarthan Cannon'
    flags = [row('base', it['base'], on=type_, own=True)] if it['base'] and not uniq else [row('base', it['base'], on=True, own=True)] if uniq and len(bases) > 1 else []
    jewel = k == 'magic' and cls == 'Jewel'; misc = {}
    flags.append(row('corrupted', 'only_corrupted' if it['corrupted'] else 'not_corrupted', on=not it.get('sanctified') and (cls != 'Map' or uniq) and (not it['corrupted'] or jewel), own=True, want=it['corrupted']))
    if it['corrupted'] and not it.get('twice') and not it.get('sanctified') and (cls != 'Map' or uniq): misc['twice_corrupted'] = False
    if not known and not it.get('unid_tier'): flags.append(row('unid', 'unidentified', on=uniq, own=True))
    if exact and not any(m['kind'] == 'fractured' for m in it['mods']): misc['fractured_item'] = False
    if not uniq and not it.get('mirrored'): misc['mirrored'] = False
    if not uniq and not it.get('sanctified') and (not it['corrupted'] or jewel or cls == 'Map'): misc['sanctified'] = False
    rarity = 'magic' if jewel or exact and k == 'magic' and cls not in ('Map', 'TowerAugment', 'Flask', 'Charm') else 'normal' if k == 'normal' else 'nonunique'
    if uniq: rarity = None if named and it['name'] else 'unique'                    # EE2 also finds rare ones here
    never = stats.ids(rules.CANNON, 'implicit') if cls == 'Crossbow' and it['base'] != 'Trarthan Cannon' else []
    return dict(name=it['name'] if uniq and named else None, base=it['base'], sure=not uniq or not named or it['base'] in bases, cat=cat, unique=uniq, rarity=rarity, rows=rows, flags=flags, need=need, auto=True, own=own, misc=misc, never=never, close=close)


def query(s, status='securable'):
    """The search as the trade site wants it."""
    f = {}; put = lambda g, k, v: f.setdefault(g, {}).setdefault('filters', {}).__setitem__(k, v); on = {r['key'] for r in s['flags'] if r['on']}; has = {r['key'] for r in s['flags']}; q = dict(status=dict(option=status), stats=[dict(type='and', filters=[])])
    if s['name']: q['name'] = s['name']
    if s['base'] and ('base' in on or 'base' not in has and s.get('sure', True) or not s['cat']): q['type'] = s['base']
    if not s['name'] and 'type' not in q: put('type_filters', 'category', dict(option=s['cat']))
    if s['rarity']: put('type_filters', 'rarity', dict(option=s['rarity']))
    for k, v in s['misc'].items(): put('misc_filters', k, dict(option='true' if v else 'false'))
    for r in s['flags']:
        if r['key'] == 'corrupted' and r['on']: put('misc_filters', 'corrupted', dict(option='true' if r['want'] else 'false'))
        if r['key'] == 'unid' and r['on']: put('misc_filters', 'identified', dict(option='false'))
    put('trade_filters', 'collapse', dict(option='true')); st = []
    for r in s['rows']:
        if not r['on'] or r.get('dead'): continue
        v = {k: r[k] for k in ('min', 'max') if r[k] is not None}
        if r.get('prop'): put(r.get('group', 'equipment_filters'), r['prop'], v)
        else: st.append([dict(id=i + (f'|{r["option"]}' if r.get('option') is not None else ''), **(dict(value=v) if v else {})) for i in r['ids']])
    if st and s['need'] >= len(st):
        q['stats'][0]['filters'] = [x[0] for x in st if len(x) == 1]; q['stats'] += [dict(type='count', value=dict(min=1), filters=x) for x in st if len(x) > 1]
    elif st and s['need'] > 0: q['stats'].append(dict(type='count', value=dict(min=s['need']), filters=[y for x in st for y in x]))
    if s['never']: q['stats'].append(dict(type='not', filters=[dict(id=i) for i in s['never']]))
    q['filters'] = f; return dict(query=q, sort=dict(price='asc'))


def free(s): s['relax'] = not s.get('touched') and not s.get('close')          # relax: the search may be repeated for less when hardly anything is found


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
        super().__init__(daemon=True); self.league, self.tell, self.log = league, tell, log; self.job, self.go, self.stop = None, threading.Event(), threading.Event(); self.known, self.part, self.less = {}, {}, {}          # part: found, but the offers were not fetched yet. less: question -> (need, question) that was answered in its place
        self.search, self.fetch = Limit([(5, 10, 60), (15, 60, 300), (30, 300, 1800), (600, 21600, 3600)], .34, ((1, 1.5), (2, 6), (8, 60))), Limit([(12, 4, 10), (16, 12, 300), (50, 300, 300), (1000, 21600, 1800)], .2); self.memo = memo
        try: self.search.until, self.fetch.until = (float(x) for x in json.load(open(memo)))
        except (OSError, TypeError, ValueError): pass

    def room(self, few=False, ahead=False):
        """May a search start by itself? Only some in five and in ten minutes: the site stops an address for ten minutes that asks too often, and Exiled Exchange 2 with it.
        (Seen once: 9 searches in five minutes, 11 in ten, each with its offers, were too many.)
        few: a shop or the market of the game is open, where one looks at many items that show a price anyway. ahead: for an item whose card may never be shown."""
        now = time.time(); own = list(self.search.own); a, b = ((2, 4) if few else (3, 6)) if ahead else (4, 7) if few else (6, 9)
        return sum(now - t < 300 for t in own) < a and sum(now - t < 600 for t in own) < b

    def ask(self, key, s, status='securable', force=False):
        i = self._id(s, status); j = self.job
        if j and not force and j[0] == key and j[4:] == (i,): return             # on its way already
        self.job = (key, copy.deepcopy(s), status, force, i); self.go.set()

    def doing(self, key): j = self.job; return bool(j) and j[0] == key

    def cancel(self, key):
        if self.doing(key): self.job = None

    def look(self, s, status='securable'):
        """An answer that is still fresh, or None. It has a need when it is one for fewer conditions."""
        i = self._id(s, status); a = self.known.get(i); n, j = self.less.get(i, (0, None)) if s.get('relax') else (0, None); a = dict(self.known[j], need=n) if j in self.known else a
        return a if a and time.time() - a['time'] < 900 else None

    def _id(self, s, status): return self.league() + json.dumps(query(s, status), sort_keys=True)

    def _call(self, lim, path, body=None):
        lim.sent(); q = urllib.request.Request(SITE + 'api/trade2/' + path, json.dumps(body).encode() if body else None, UA)
        try:
            with urllib.request.urlopen(q, timeout=20) as r: lim.heard(r.headers); return json.loads(r.read())
        except urllib.error.HTTPError as e:
            lim.heard(e.headers, e.code in (403, 429))
            if e.code in (403, 429):
                both = max(self.search.until, self.fetch.until); self.search.until = self.fetch.until = both          # the pause is for all of the site
                n = [sum(time.time() - t < s for t in q.own) for s in (300, 600) for q in (self.search, self.fetch)]; self.log('trade site: {} searches and {} fetches in the last 5 minutes, {} and {} in 10'.format(*n)); self.log('trade site: stop until ' + time.strftime('%X', time.localtime(lim.until)) + ' ' + ' '.join(f'{k}={v}' for k, v in e.headers.items() if k.lower().startswith(('x-rate', 'retry', 'server'))))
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
            bad = None
            try: self._do(job)
            except urllib.error.HTTPError as e:
                self.log(f'trade site: {e.code} {getattr(e, "why", "")}'); bad = dict(state='limit' if e.code in (403, 429) else 'error', text=f'{e.code} {getattr(e, "why", "")}'.strip(), left=max(self.search.wait(), self.fetch.wait()))
            except Exception as e: self.log('trade site: ' + repr(e)); bad = dict(state='error', text='')
            if self.job is job: self.job = None
            else: self.go.set()
            if bad: self.tell(job[0], bad)                                     # after the job is off: a card that opens now asks again

    def _do(self, job):
        key, s, status, force = job[:4]; first = s['need']; whole = None
        for turn in range(2):
            i = self._id(s, status); a = self.known.get(i); whole = whole or i
            if not a or force or time.time() - a['time'] > 900:
                a, ids = self.part.get(i, (None, ())) if not force else (None, ())
                if not a or time.time() - a['time'] > 120:
                    if not self._patient(self.search, job): return
                    self.tell(key, dict(state='busy')); lg = self.league(); r = self._call(self.search, 'search/poe2/' + urllib.parse.quote(lg), query(s, status)); a = dict(state='done', id=r['id'], total=r.get('total') or 0, rows=[], time=time.time(), league=lg); ids = r['result'][:10]
                    if len(self.part) > 50: self.part.clear()
                    self.part[i] = a, ids                                      # not lost when the mouse goes on now and comes back later
                if ids:
                    if not self._patient(self.fetch, job): return
                    a['rows'] = [x for x in map(listing, self._call(self.fetch, 'fetch/' + ','.join(ids) + '?query=' + a['id'])['result']) if x]
                if len(self.known) > 300: self.known.clear(); self.less.clear()
                self.known[i] = a; self.part.pop(i, None)
            if turn: self.less[whole] = s['need'], i
            if turn or a['total'] > (2 if s.get('own') else 0) or not s.get('relax') or s['need'] <= 0: break
            n = min(s['need'], able(s)); s['need'] = max(0, n - max(1, n // 2)); self.tell(key, dict(state='less'))          # hardly anything like it: ask once more, for less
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
