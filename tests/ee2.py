"""Do the price checks ask the same as Exiled Exchange 2? ee2_checks.json.gz holds made-up items and what the real code of EE2 (1.0.104) made of them:
[dict(item=what the picture shows, rows={stat: [[min, max, hidden]...]}, query=its request)]. Used by test_app.py."""
import gzip, json, os
from tooltip import ARMOUR, WEAPON

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ee2_checks.json.gz')


def load(): return json.loads(gzip.open(FILE, 'rt', encoding='utf-8').read())


def item(d, index):
    """What tooltip.Reader would give for it."""
    d = dict(d); c = d['cls']; tags = {c, d['name'], 'Shield' if c in ('CrestShield', 'Targe') else '', 'Unique' if d['rarity'] == 'unique' else '', 'ARMOUR' if c in ARMOUR else 'WEAPON' if c in WEAPON else ''}; d['mods'] = []
    for kind, lines in d.pop('parts'):
        for x in (['\n'.join(lines)] if kind == 'implicit' and lines else lines):
            for q in index.lines(x.split('\n'), tags, (kind, 'explicit')): q['kind'] = kind; q['ids'] = (index.stats[q['stat']][2] if q['stat'] is not None else {}).get(kind) or []; d['mods'].append(q)
    return d


def plain(q):
    """A request without its order and without what is switched off."""
    q = q['query']; out = {k: q[k] for k in ('name', 'type') if q.get(k)}; f, st = {}, []
    for g in q['filters'].values():
        for k, x in g['filters'].items():
            x = {a: b for a, b in x.items() if b is not None}
            if x: f[k] = x
    for g in q['stats']:
        if g.get('disabled'): continue
        kind = 'and' if g['type'] == 'count' and len(g['filters']) == 1 and 'number_of_empty' in g['filters'][0]['id'] else g['type']; r = sorted([x['id'], sorted([a, b] for a, b in (x.get('value') or {}).items())] for x in g['filters'] if not x.get('disabled'))
        st += [['and', *x] for x in r] if kind == 'and' else [[kind, r]] if r else []
    return dict(out, filters=f, stats=sorted(st, key=str))


def rows(s):
    """The conditions of a search, also those that are off."""
    out = {}
    for r in s['rows']:
        if not r.get('group') and not r.get('dead') and r['key'] != 'empty': out.setdefault((r.get('prop') or r['ids'][0]) + (f'|{r["option"]}' if r.get('option') is not None else ''), []).append([r['min'], r['max'], bool(r['more'])])
    return {k: sorted(v, key=str) for k, v in out.items()}
