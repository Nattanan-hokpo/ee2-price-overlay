"""Which conditions a price check starts with: the same as in Exiled Exchange 2 (its price-check/filters, MIT licence), so that both ask the market the same question.

What it does: resistances, life and the like are added up over all lines, damage and defences count as if the item had 20% quality, each minimum is 10% below the
value but never below the worst roll of its tier, and only what usually makes the price is switched on.
All of that but the 10% also holds when the search is to be for the item as it is (close, what the program starts with): then nothing is lowered.
Exiled Exchange 2 reads the tiers from the text the game copies. A picture does not show them, so they are looked up in the tables of Path of Building (tiers.json.gz)."""
import collections, gzip, json, math, os, re
from paths import APP
from stats import plain

RANGE = 10                                                                 # percent below the value, the setting "search range" of EE2
EXPLICIT = ('explicit', 'fractured', 'desecrated', 'crafted', 'sanctum')    # one stat of these is one condition
ARMOUR = {'Body Armour', 'Boots', 'Gloves', 'Helmet', 'Focus', 'Buckler', 'Shield', 'Targe', 'CrestShield'}
WEAPON = {'Staff', 'Sceptre', 'Wand', 'One Hand Axe', 'One Hand Mace', 'One Hand Sword', 'Claw', 'Dagger', 'Spear', 'Flail', 'Two Hand Axe', 'Two Hand Mace', 'Two Hand Sword', 'Warstaff', 'Talisman', 'Bow', 'Crossbow', 'TrapTool'}
PHYSICAL = {'One Hand Axe', 'Two Hand Axe', 'One Hand Sword', 'Two Hand Sword', 'One Hand Mace', 'Two Hand Mace', 'Bow', 'Warstaff', 'Crossbow', 'Spear', 'Flail', 'TrapTool'}          # what is bought for its physical damage
EXACT = {'Flask', 'Relic', 'Map', 'TowerAugment', 'AssassinCoin'}           # searched line by line, not by totals
USEFUL = {'Wand': 81, 'Staff': 81, 'Relic': 80, 'TowerAugment': 1, 'Jewel': 1, 'Map': 1, 'AssassinCoin': 1}          # a higher item level changes nothing; 1: it never matters
SOCKETS = {"Atziri's Splendour": 6, "Runeseeker's Call": 5, 'Greymake': 4, 'Morior Invictus': 4, 'The Bringer of Rain': 4, "Serle's Grit": 3, 'Darkness Enthroned': 2, "Mahuxotl's Machination": 2, 'Grasping Ring': 1, 'Corona Amulet': 1, 'Stalking Belt': 1}
CHARM_SLOT, USES, CANNON = 'Has # Charm Slot', '# uses remaining', 'Cannot load or fire Ammunition'

DEFENCE = dict(ar=(['# to Armour'], ['#% increased Armour', '#% increased Armour and Energy Shield', '#% increased Armour and Evasion', '#% increased Armour, Evasion and Energy Shield']),
               ev=(['# to Evasion Rating'], ['#% increased Evasion Rating', '#% increased Armour and Evasion', '#% increased Evasion and Energy Shield', '#% increased Armour, Evasion and Energy Shield']),
               es=(['# to maximum Energy Shield'], ['#% increased Energy Shield', '#% increased Armour and Energy Shield', '#% increased Evasion and Energy Shield', '#% increased Armour, Evasion and Energy Shield']),
               ward=(['# to maximum Runic Ward'], ['#% increased Runic Ward']), block=([], ['#% increased Block chance']))
PHYS, FLAT = (['Adds # to # Physical Damage'], ['#% increased Physical Damage']), ['Adds # to # Lightning Damage', 'Adds # to # Cold Damage', 'Adds # to # Fire Damage']
SPEED, CRIT, SPIRIT = ([], ['#% increased Attack Speed']), (['#% to Critical Hit Chance'], ['#% increased Critical Hit Chance']), ([], ['#% increased Spirit'])
ARMOUR_STATS = {r for f, i in DEFENCE.values() for r in f + i}
WEAPON_STATS = {*PHYS[0], *PHYS[1], *FLAT, *SPEED[1], CRIT[0][0], *SPIRIT[1]}

_RES = {'#% to all Elemental Resistances': 'fcl', '#% to Fire Resistance': 'f', '#% to Cold Resistance': 'c', '#% to Lightning Resistance': 'l', '#% to Fire and Lightning Resistances': 'fl', '#% to Fire and Cold Resistances': 'fc',
        '#% to Cold and Lightning Resistances': 'cl', '#% to All Resistances': 'fclx', '#% to Chaos Resistance': 'x', '#% to Fire and Chaos Resistances': 'fx', '#% to Cold and Chaos Resistances': 'cx', '#% to Lightning and Chaos Resistances': 'lx'}
_ATTR = {'# to all Attributes': 'sdi', '# to Strength': 's', '# to Dexterity': 'd', '# to Intelligence': 'i', '# to Strength and Intelligence': 'si', '# to Strength and Dexterity': 'sd', '# to Dexterity and Intelligence': 'di'}
_ELE = {r: len(e.replace('x', '')) for r, e in _RES.items() if e != 'x'}; _with = lambda d, c, n=1: {r: n for r, e in d.items() if c in e}
TABLET = ['Adds Irradiated to a Map \n# use remaining', 'Adds Ritual Altars to a Map \n# use remaining', 'Adds a Kalguuran Expedition to a Map \n# use remaining', 'Adds a Mirror of Delirium to a Map \n# use remaining',
          'Adds an Otherworldy Breach to a Map \n# use remaining', 'Empowers the Map Boss of a Map \n# use remaining', 'Adds Abysses to a Map \n# use remaining']
# totals: (id, on, what counts and how often, what has to be there)
TOTALS = [('total_all_elemental_resistances', False, dict.fromkeys(_ELE, 1), None), ('total_elemental_resistance', True, _ELE, None), ('total_fire_resistance', False, _with(_RES, 'f'), None), ('total_cold_resistance', False, _with(_RES, 'c'), None),
          ('total_lightning_resistance', False, _with(_RES, 'l'), None), ('total_chaos_resistance', True, _with(_RES, 'x'), None), ('total_all_attributes', False, {'# to all Attributes': 1}, None), ('total_strength', False, _with(_ATTR, 's'), None),
          ('total_dexterity', False, _with(_ATTR, 'd'), None), ('total_intelligence', False, _with(_ATTR, 'i'), None), ('total_life', True, {'# to maximum Life': 1, **_with(_ATTR, 's', 2)}, '# to maximum Life'),
          ('total_mana', False, {'# to maximum Mana': 1, **_with(_ATTR, 'i', 2)}, '# to maximum Mana'), ('increased_energy_shield', False, {'#% increased maximum Energy Shield': 1}, None), ('total_energy_shield', False, {'# to maximum Energy Shield': 1}, None),
          ('increased_movement_speed', True, {'#% increased Movement Speed': 1}, None), ('number_of_uses_remaining', True, dict.fromkeys(TABLET, 1), None)]
COUNTED = {r for _, _, parts, _ in TOTALS for r in parts}


# ---- rounding -----------------------------------------------------------------------------------------------------
def _digits(v, dp): return dp if dp not in (True, False, 1, 0) else 0 if not dp or abs(v) >= 10 else 2 if abs(v) < 2.3 else 1


def near(v, add, dp, up=False):
    """v + add, rounded down (or up) to the digits that a value of this size shows. dp: False = whole numbers, True = by size, 2 = always two"""
    f = 10 ** _digits(v, dp); x = (math.ceil if up else math.floor)((v + add + 2.220446049250313e-16) * f) / f; return int(x) if x == int(x) else x


def short(v, dp): f = 10 ** _digits(v, dp); x = math.trunc(v * f) / f; return int(x) if x == int(x) else x


def limits(v, lo, hi, better, dp=False, pct=RANGE, unique=False):
    """The lowest and the highest value to search for. lo, hi: worst and best roll, None when not known."""
    if not better: return v, v
    by = pct / 100 * ((hi - lo if lo is not None else abs(v)) if unique or dp == 2 else abs(v)); a, b = near(v, -by, dp), near(v, by, dp, True)
    if lo is not None: a, b = max(a, near(lo, 0, dp)), min(b, near(hi, 0, dp, True))
    return (a, None) if better > 0 else (None, b)


# ---- worst and best roll -------------------------------------------------------------------------------------------
class Tiers:
    def __init__(self, path=os.path.join(APP, 'tiers.json.gz')):
        try:
            with gzip.open(path, 'rt', encoding='utf-8') as f: d = json.load(f)
        except (OSError, ValueError, EOFError): d = dict(bases={}, mods=[])
        self.bases, self.mods, self.at = d['bases'], d['mods'], {}

    def _of(self, base):
        """The modifiers this base can have, by stat number."""
        b = self.bases.get(base)
        if not b: return {}
        if b[0] not in self.at:
            o = self.at[b[0]] = collections.defaultdict(list)
            for m in self.mods:
                if b[0] in m[4]:
                    for h, _ in m[3]: o[h].append(m)
        return self.at[b[0]]

    def implicit(self, base, texts, vals):
        """Worst and best roll of a line that comes with the base. texts: the stat in English. False: it always has this value"""
        b = self.bases.get(base)
        if not b: return None
        for t, r in b[1]:
            if plain(re.sub(r'\(-?[\d.]+--?[\d.]+\)', '1', t)) in texts: s = _shown(r, len(vals)); return ([x[0] for x in s], [x[1] for x in s]) if len(s) == len(vals) and all(a <= v <= z for (a, z), v in zip(s, vals)) else None
        return False

    def corrupted(self, base, h, vals):
        for m in self._of(base).get(h, ()):
            if m[0] == 'C' and (r := _fit(m, h, vals)): return r
        return None

    def split(self, base, want, most=3):
        """The game adds up equal stats of several modifiers. Finds the fewest modifiers that give all lines, of several ways the likeliest. want: {stat number: values as shown}
        -> {stat number: (lowest values, highest values, best tier among them) or None}, the modifiers when they explain everything"""
        all_ = self._of(base); hs = sorted(want, key=lambda h: len(all_.get(h, ()))); fits = lambda m: all(k in want and len(r) == len(want[k]) and all(a <= v for (a, _), v in zip(r, want[k])) for k, r in m[3])
        cand = {h: [m for m in ([*m[:3], [[k, _shown(r, len(want.get(k, ())))] for k, r in m[3]]] for m in all_.get(h, ()) if m[0] != 'C') if fits(m)] for h in hs}
        best, found, left = [1e9], [], [20000]

        def total(h, use):
            r = [x[1] for m in use for x in m[3] if x[0] == h]; return ([sum(q[i][0] for q in r) for i in range(len(want[h]))], [sum(q[i][1] for q in r) for i in range(len(want[h]))]) if r else None

        def go(i, use, cost, skip):
            left[0] -= 1
            if cost > best[0] or left[0] < 0: return
            if i == len(hs):
                if cost < best[0]: best[0] = cost; found.clear()
                found.append((use, skip)); return
            h, t = hs[i], total(hs[i], use); v = want[h]
            if t and any(a > x for a, x in zip(t[0], v)): return
            if t and all(a <= x <= b for a, x, b in zip(t[0], v, t[1])): go(i + 1, use, cost, skip)
            else:
                have = {m[1] for m in use}; n = collections.Counter(m[0] for m in use)
                for m in cand[h]:
                    if m[1] in have or n[m[0]] >= most: continue
                    more = use + [m]; t2 = total(h, more)
                    if all(a <= x for a, x in zip(t2[0], v)) and all((s := total(k, more)) is None or all(a <= x for a, x in zip(s[0], want[k])) for k, _ in m[3]): go(i, more, cost + 1, skip)
                if not t: go(i + 1, use, cost + 1.5, skip + [h])                          # nothing known gives this line
        go(0, [], 0, []); out = {}; best = max(((math.prod(_chance([q[i] for m in use for k, q in m[3] if k == h], want[h][i]) for h in hs if h not in skip for i in range(len(want[h]))), use, skip) for use, skip in found), key=lambda x: x[0], default=(0, None, None)) if left[0] > 0 else (0, None, None)
        for h in hs:
            r = total(h, best[1]) if best[1] is not None and h not in best[2] else None
            out[h] = r and (*r, min(self._tier(all_[h], m, h) for m in best[1] if any(k == h for k, _ in m[3])))
        out = out, best[1] if best[1] and not best[2] else []
        return out

    @staticmethod
    def _tier(all_, m, h): return 1 + sum(q[1] == m[1] and q[0] == m[0] and q[2] > m[2] for q in all_)


def _shown(r, n):
    """Without the numbers that are part of the text, as in "per 100 maximum Life"."""
    q = r if len(r) == n else [x for x in r if x[0] != x[1]]; return q if len(q) == n else r


def _chance(ranges, v):
    """How likely rolls in these ranges add up to v."""
    f = 1 if all(x == int(x) for q in ranges for x in q) and v == int(v) else 100; (a, b), *rest = sorted(([round(x * f) for x in q] for q in ranges), key=lambda q: q[1] - q[0], reverse=True); v = round(v * f); ways = {0: 1}
    for lo, hi in rest:
        new = collections.Counter()
        for s, n in ways.items():
            for x in range(lo, hi + 1): new[s + x] += n
        ways = new
    return sum(n for s, n in ways.items() if a <= v - s <= b) / math.prod(hi - lo + 1 for lo, hi in ((a, b), *rest))


def _fit(m, h, vals): return next((([a for a, _ in r], [b for _, b in r]) for k, r in ((k, _shown(r, len(vals))) for k, r in m[3]) if k == h and len(r) == len(vals) and all(a <= v <= b for (a, b), v in zip(r, vals))), None)


# ---- the lines of an item --------------------------------------------------------------------------------------------
def _number(ids):
    for k in ('explicit', 'implicit', 'fractured', 'enchant', 'desecrated', 'crafted', 'rune'):
        for i in ids.get(k, ()):
            n = i.split('stat_')[-1].split('|')[0]
            if n.isdigit(): return int(n)
    return None


def fixed(it): return bool(it['corrupted'] or it.get('mirrored') or it.get('sanctified'))          # nobody can change it any more


def lines(it, stats, tiers, rolls, used=None):
    """The stats of the item, equal ones added up: [dict(ref, kind, better, dp, value, lo, hi, of=[parts], ...)]. rolls: what is possible on a unique, by text"""
    parts = []
    for n, m in enumerate(it['mods']):
        if m['stat'] is None: continue
        s = stats.stats[m['stat']]; row = stats.rows[m['row']]; sign = -1 if m['negate'] else 1; const = row[2] is not None and '#' not in row[0]; shown = [abs(x) if m['negate'] else x for x in m['values']]; v = None if const and s[3] or not m['values'] else sum(m['values']) / len(m['values']) * (1 if const else sign)
        parts.append(dict(n=n, ref=s[0], better=s[1], ids=s[2], option=int(row[2]) if s[3] and row[2] is not None else None, inv=s[4], dp=s[5] if len(s) > 5 else 0, dec=any(x != int(x) for x in m['values']), kind=m['kind'], stat=m['stat'], text=m['text'], neg=m['negate'], shown=shown, value=v, lo=None, hi=None, tier=None,
                          const=const, rich=len(row) > 5 and bool(row[5])))
    if not it['corrupted'] and it['cls'] in ARMOUR | WEAPON:                                  # light blue without a corruption: a rune, also one the trade site has no condition for
        for p in parts:
            if p['kind'] == 'enchant': p['kind'] = 'rune'
    if it['corrupted'] and not any(p['kind'] == 'enchant' for p in parts):                 # the corruption looks like a rune
        p = next((p for p in parts if p['kind'] == 'rune' and p['ids'].get('enchant') and p['value'] is not None and tiers.corrupted(it['base'], _number(p['ids']), p['shown'])), None)
        if p: p['kind'] = 'enchant'
    uniq, base = it['rarity'] == 'unique', it['base']; boost = it['cls'] in ('Ring', 'Amulet', 'Jewel') and it['props'].get('quality')          # a catalyst raises some of the lines: which ones cannot be seen
    texts = lambda p: [t for t, neg in stats.english.get(p['stat'], ()) if bool(neg) == bool(p['neg'])]; want = {}
    for p in parts:
        if p['value'] is None: continue
        r = None
        if uniq and p['kind'] in ('explicit', 'implicit', 'enchant', *EXPLICIT):
            r = next((rolls[t] for t in texts(p) if t in rolls), None) if p['kind'] != 'implicit' or not (own := tiers.implicit(base, texts(p), p['shown'])) else [sum(x) / len(x) for x in own]
            if r:
                q = _shown(r[2], len(p['shown'])) if len(r) > 2 else ()
                if q and len(q) == len(p['shown']): r = [sum(x[i] for x in q) / len(q) for i in (0, 1)]
                lo, hi = sorted(x * (-1 if p['neg'] else 1) for x in r[:2]); p['lo'], p['hi'] = (lo, hi) if lo - .01 <= p['value'] <= hi + .01 else (None, None); p['dec'] |= any(x != int(x) for x in (lo, hi)); continue          # else: raised by quality or corruption, another variant
        if p['const'] or p['kind'] in ('rune', 'skill'): p['lo'] = p['hi'] = p['value']; continue
        if uniq: continue
        if p['kind'] == 'implicit' and not boost: r = tiers.implicit(base, texts(p), p['shown'])
        elif p['kind'] == 'enchant' and p['option'] is None: r = tiers.corrupted(base, _number(p['ids']), p['shown'])
        elif p['kind'] in EXPLICIT and not boost and (h := _number(p['ids'])): want.setdefault(p['kind'], {}).setdefault(h, []).append(p)
        if r is False: p['lo'] = p['hi'] = p['value']
        elif r: _range(p, r)
    for kind, w in want.items():                                                   # a fractured, desecrated or crafted modifier is one by itself
        got, use = tiers.split(base, {h: [sum(x) for x in zip(*(p['shown'] for p in q))] for h, q in w.items()}, 1 if it['rarity'] == 'magic' or kind != 'explicit' else 3)
        if used is not None: used += use
        for h, q in w.items():
            if len(q) == 1 and got.get(h): _range(q[0], got[h]); q[0]['tier'] = got[h][2]
    for p in parts:
        if p['lo'] is None and not uniq and p['value'] and abs(p['value']) < 5 and p['value'] == int(p['value']): p['lo'] = p['hi'] = p['value']          # +2 levels: one less is another item
    out = []
    for p in parts:
        g = 'explicit' if p['kind'] in EXPLICIT else p['kind']; o = next((o for o in out if o['ref'] == p['ref'] and o['group'] == g and p['option'] == o['option']), None)
        if o: o['of'].append(p)
        else: out.append(dict(p, group=g, of=[p]))
    for o in out:
        if len(o['of']) > 1 and o['value'] is not None: o.update(added(o['of']))
        if any(p['kind'] == 'fractured' for p in o['of']): o['kind'] = 'fractured'
        o['dec'] = any(p['dec'] for p in o['of'])
    return out


def _range(p, r):
    f = -1 if p['neg'] else 1; lo, hi = sorted(f * sum(x) / len(x) for x in r[:2]); p['lo'], p['hi'] = min(lo, p['value']), max(hi, p['value']); p['dec'] |= any(x != int(x) for q in r[:2] for x in q)


def added(parts, times=None):
    """Sum of several lines. times: how often each stat counts"""
    k = [(times or {}).get(p['ref'], 1) for p in parts]; full = all(p['lo'] is not None for p in parts)
    return dict(value=sum(p['value'] * n for p, n in zip(parts, k)), lo=sum(p['lo'] * n for p, n in zip(parts, k)) if full else None, hi=sum(p['hi'] * n for p, n in zip(parts, k)) if full else None)


def grown(total, refs, L, now=0, then=0):
    """What a value of the item is without its modifiers and quality `now`, put together again with quality `then`. -> dict(value, lo, hi): lo, hi with the worst and best rolls"""
    zero = dict(value=0, lo=0, hi=0); flat, incr = (added([o for o in L if o['ref'] in r]) if any(o['ref'] in r for o in L) else zero for r in refs)
    base = total / (1 + now / 100) / (1 + incr['value'] / 100) - flat['value']; f = lambda k: None if flat[k] is None or incr[k] is None else (base + flat[k]) * (1 + incr[k] / 100) * (1 + then / 100); return dict(value=f('value'), lo=f('lo'), hi=f('hi'))


def times(a, b): return {k: None if a[k] is None or b[k] is None else a[k] * b[k] for k in a}


# ---- the conditions ----------------------------------------------------------------------------------------------------
class Check:
    """Collects the rows for one item. A row: trade.row()"""
    def __init__(self, it, stats, tiers, rolls, row, fixed_stats=(), close=False):
        self.close = close; self.it, self.stats, self.row, self.rows, self.used = it, stats, row, [], []; self.L = lines(it, stats, tiers, rolls, self.used); self.uniq = it['rarity'] == 'unique'; self.magic = it['rarity'] == 'magic'; self.cls, self.fixed_stats = it['cls'], fixed_stats

    def put(self, key, label, o, on, ids=(), better=1, dp=False, pct=RANGE, more=False, kind='pseudo', ref=None, inv=0, top=False, **k):
        """o: dict(value, lo, hi). more: only shown on demand"""
        v, lo, hi = o['value'], o['lo'], o['hi']
        if v is None: r = self.row(key, label, on=on, ids=ids, better=0, kind=kind, ref=ref, more=more, **k)
        else:
            if self.close: pct, dp = 0, 2 if dp else dp                              # the value as the item shows it
            if self.magic and fixed(self.it) or ref == CHARM_SLOT: pct = 0
            elif (self.uniq or self.magic and self.cls in ('Jewel', 'TowerAugment') or top) and lo is not None and (better > 0 and v >= hi or better < 0 and v <= lo): pct = 0          # it cannot be better: nothing less
            a, b = limits(v, lo, hi, better, dp, pct, self.uniq); f = -1 if inv else 1; spread = lo is not None and hi != lo
            if inv: a, b = None if b is None else -b, None if a is None else -a
            r = self.row(key, label, short(v, dp) * f, on, ids, (tuple(sorted((lo * f, hi * f))) if self.uniq and spread and better else None), better * f, .1 if dp and abs(v) < 10 else 1, kind=kind, ref=ref, more=more, min=a, max=b, **k)
        if self.uniq and kind in ('explicit', 'implicit', 'pseudo') and ref != USES and not (kind == 'implicit' and self.cls == 'Jewel') and not (self.fixed_stats and kind == 'explicit' and ref not in self.fixed_stats) and (v is None or not better or lo is not None and lo == hi):
            r.update(more=True, const=True, min=None, max=None)                       # always the same on this unique
        self.rows.append(r); return r

    def own(self, o, pct, on=False, more=False, kind=None):
        """The condition of one line."""
        kind = kind or o['group']; kind = kind if o['ids'].get(kind) else o['kind']; ids = o['ids'].get(kind) or []; part = o
        if kind in EXPLICIT and kind != 'explicit': part = dict(o, **added([p for p in o['of'] if p['kind'] == kind])) if o['value'] is not None else o
        top = any(p['kind'] == 'fractured' and p['tier'] == 1 for p in o['of'])
        return self.put(f'm{o["n"]}' + ('' if kind == o['group'] else kind[0]), o['text'] if len(o['of']) == 1 else self.stats.fill(self.stats.rows[self.it['mods'][o['n']]['row']][0], [abs(o['value']) if o['neg'] else o['value']] if '#' in o['text'] or len(o['shown']) == 1 else o['shown']),
                        part, on, ids, o['better'], o['dp'] or o['dec'], pct, more, kind, o['ref'], o['inv'], option=o['option'], dead=not ids, top=top, rich=o['rich'])

    def unknown(self):
        """Lines that no table knows stay on the card, switched off."""
        for n, m in enumerate(self.it['mods']):
            if m['stat'] is None: self.rows.append(self.row(f'm{n}', m['text'], on=False, better=0, dead=True))

    def total(self, name): return self.stats.label('pseudo.pseudo_' + name)

    def totals(self, pct):
        done = {}
        for name, on, parts, need in TOTALS:
            q = [(p, o) for o in self.L if o['ref'] in parts and o['value'] is not None for p in o['of']]
            if not q or need and not any(p['ref'] == need for p, _ in q): continue
            s = added([p for p, _ in q], parts); more = False
            if name == 'total_all_elemental_resistances':                              # what all three have at least
                full, one = added([p for p, _ in q if len(_RES[p['ref']].replace('x', '')) == 3]), {e: added([p for p, _ in q if e in _RES[p['ref']] and len(_RES[p['ref']].replace('x', '')) < 3]) for e in 'fcl'}; low = one[min('fcl', key=lambda e: one[e]['value'])]
                s = {k: None if full[k] is None or low[k] is None else full[k] + low[k] for k in full}; more = True
                if not s['value']: continue
            if name == 'total_chaos_resistance' and len(q) == 1 and q[0][0]['kind'] == 'rune': on, more = False, True
            if name == 'increased_movement_speed' and len(q) == 1 and q[0][0]['kind'] == 'implicit': on = False
            r = self.put(name, self.total(name), s, on, ['pseudo.pseudo_' + name], dp=name == 'increased_movement_speed' and any(p['dec'] for p, _ in q), pct=pct, more=more, ref=USES if name == 'number_of_uses_remaining' else None); r['label'] = self.stats.fill(r['label'], [r['value']]); done[name] = r
        self.L = [o for o in self.L if o['ref'] not in COUNTED]; drop = lambda x: self.rows.remove(x)
        res = sorted((done[k] for k in ('total_fire_resistance', 'total_cold_resistance', 'total_lightning_resistance') if k in done), key=lambda r: -r['value'])
        for i, r in enumerate(res):
            if i or len(res) > 1 and res[1]['value'] == r['value']: drop(r)
            else: r['more'] = True                                                 # only the highest
        attr = sorted((done[k] for k in ('total_strength', 'total_dexterity', 'total_intelligence') if k in done), key=lambda r: -r['value']); every = done.get('total_all_attributes')
        if len(attr) == 3:
            if every and attr[0]['value'] == attr[2]['value']: [drop(r) for r in attr]
            else:
                if every: drop(every)
                if attr[2]['value'] / attr[0]['value'] < .3:
                    attr[2]['more'] = True
                    if attr[1]['value'] == attr[2]['value']: attr[1]['more'] = True

    def values(self):
        """Damage and defences."""
        p, L = self.it['props'], self.L; q = p.get('quality', 0); best = q if fixed(self.it) else max(20, q); prop = lambda key, o, on, dp=False, more=False: self.put(key, key, o, on, dp=dp, more=more, kind='property', own=True, prop=key)
        if self.uniq: return
        if self.cls in ARMOUR:
            for k in ('ar', 'ev', 'es'):
                if p.get(k): prop(k, grown(p[k], DEFENCE[k], L, q, best), True)
            for k in ('block', 'ward'):
                if p.get(k): prop(k, grown(p[k], DEFENCE[k], L), False)
            if any(p.get(k) for k in DEFENCE): self.L = [o for o in L if o['ref'] not in ARMOUR_STATS]
        elif self.cls in WEAPON:
            ele = sum(p.get(k, 0) for k in ('ed', 'fd', 'cd', 'ld')); aps = grown(p.get('aps', 0), SPEED, L); phys = times(grown(p.get('pd', 0), PHYS, L, q, best), aps); el = times(grown(ele, (FLAT, []), L), aps); both = {k: None if phys[k] is None or el[k] is None else phys[k] + el[k] for k in phys}
            if ele and both['value']: prop('dps', both, True); few = el['value'] / both['value'] < .15; prop('edps', el, not few, more=few)
            if p.get('pd') and both['value']: few = phys['value'] / both['value'] < .67; prop('pdps', phys, not few and self.cls in PHYSICAL, more=few)
            if p.get('aps'): prop('aps', aps, False, True)
            if p.get('crit'): prop('crit', grown(p['crit'], CRIT, L), False, 2)
            if p.get('spirit') and self.cls == 'Sceptre': prop('spirit', grown(p['spirit'], SPIRIT, L), True)
            if any(p.get(k) for k in ('aps', 'crit', 'pd', 'spirit')) or ele: self.L = [o for o in L if o['ref'] not in WEAPON_STATS]

    def usual(self):
        """Magic, rare and unique items."""
        it, uniq, every = self.it, self.uniq, list(self.L); self.values()
        if not uniq or not SOCKETS.get(it['name'], 1 if self.cls in ARMOUR | WEAPON else 0): self.totals(RANGE)
        for o in self.L: self.own(o, RANGE, on=o['option'] is not None)
        if not fixed(it):                                                      # fractured and the like once more by themselves, for who crafts
            for o in every:
                for k in dict.fromkeys(p['kind'] for p in o['of']):
                    if k in ('fractured', 'desecrated', 'crafted') and o['ids'].get(k) and o['ids'].get('explicit'): self.own(o, RANGE, more=True, kind=k)
        for r in self.rows:
            if r.get('kind') == 'rune' and uniq and it['name'] not in ('Morior Invictus', 'Darkness Enthroned'): r.update(on=False, more=True)
            if r.get('kind') == 'skill' and r['value'] is not None: r['on'] = r['value'] >= 19; r['more'] = not r['on']
            if r.get('kind') == 'enchant' and self.cls == 'Flask': r.update(on=False, more=True)
            if r.get('ref') == 'Allocates #' and self.cls in ('Amulet', 'Ring') and not r.get('rich') and not fixed(it): r.update(on=False, more=True)          # cheap to add
        if uniq and sum(not r.get('more') for r in self.rows) <= 3:
            for r in self.rows: r['on'] |= not r.get('more')

    def empty(self):
        """Room for one more modifier."""
        n = len([m for m in self.it['mods'] if m['kind'] in EXPLICIT]); most = dict(magic=2, rare=4 if self.cls in ('TowerAugment', 'Relic') else 6).get(self.it['rarity'], 0); use = self.used
        if self.cls == 'Map' or fixed(self.it) or not 0 < (len(use) or n) < most: return
        k = 'affix' if len(use) != 1 or most > 2 else 'suffix' if use[0][0] == 'P' else 'prefix'; name = f'number_of_empty_{k}_mods'; r = self.put('empty', self.total(name), dict(value=1, lo=1, hi=1), True, ['pseudo.pseudo_' + name]); r['label'] = self.stats.fill(r['label'], [1])

    def exact(self):
        """White and unidentified items, flasks, tablets, waystones, relics: line by line."""
        cls, k = self.cls, self.it['rarity']; pct = 0 if cls in ('TowerAugment', 'Relic') else RANGE if cls == 'Map' else 2
        if not self.it['identified'] and self.uniq: self.L = [o for o in self.L if o['group'] == 'implicit']
        if cls == 'TowerAugment': self.totals(pct)
        part = any(o['kind'] == 'fractured' for o in self.L)
        for o in self.L:
            if o['group'] == 'rune' or o['kind'] == 'explicit' and k == 'normal' or part and o['group'] == 'implicit': continue
            on = (o['tier'] or 9) <= 2 and not part if o['kind'] == 'explicit' else o['kind'] not in ('desecrated', 'crafted'); r = self.own(o, pct, on, kind=o['kind'])
            if cls == 'Map': r.update(on=False, more=True)
            elif cls == 'TowerAugment': r['on'] = o['group'] != 'implicit'
            elif cls == 'Relic': r['on'] = True
            elif cls == 'Flask' and o['group'] == 'enchant': r.update(on=False, more=True)
        self.empty()
