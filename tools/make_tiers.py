"""Makes app/tiers.json.gz: the lowest and highest roll of every modifier tier, and which items can have it.

    python tools/make_tiers.py <folder with the files of Path of Building>

The files come from Path of Building Community for PoE2 (MIT licence), src/Data: ModItem.lua, ModJewel.lua, ModFlask.lua, ModCharm.lua, ModCorrupted.lua, ModVeiled.lua and Bases/*.lua (here base_*.lua)."""
import glob, gzip, json, os, re, sys

RANGE = re.compile(r'\((-?[\d.]+)-(-?[\d.]+)\)|(?<![\w.(-])(-?\d+(?:\.\d+)?)')


def spans(text):
    """'Adds (6-9) to 12 Damage' -> [[6, 9], [12, 12]]"""
    f = lambda x: int(float(x)) if float(x) == int(float(x)) else float(x)
    return [[f(a), f(b)] if a else [f(c), f(c)] for a, b, c in RANGE.findall(text)]


def main(src):
    read = lambda f: [l for l in open(os.path.join(src, f + '.lua'), encoding='utf-8') if l.startswith('\t["')]
    files = [(f, only, read(f)) for f, only in (('ModItem', 'gear'), ('ModJewel', 'jewel'), ('ModFlask', 'flask'), ('ModCharm', 'utility_flask'), ('ModCorrupted', None), ('ModVeiled', None))]
    keys_of = lambda l: re.findall(r'"([^"]+)"', re.search(r'weightKey = \{([^}]*)\}', l)[1]); used = {k for _, _, L in files for l in L for k in keys_of(l)} - {'default'} | {'flask', 'jewel', 'utility_flask'}
    tags, bases, mods = [], {}, []
    for p in sorted(glob.glob(os.path.join(src, 'base_*.lua'))):
        for b in re.split(r'\nitemBases\[', open(p, encoding='utf-8').read())[1:]:
            n = re.search(r'\tname = "([^"]+)"', b); t = re.search(r'\ttags = \{([^}]*)\}', b); i = re.search(r'\timplicit = "((?:[^"\\]|\\.)*)"', b)
            if not n or not t: continue
            k = sorted(x for x in re.findall(r'(\w+) = true', t[1]) if x in used or x.endswith('_flask'))
            if k not in tags: tags.append(k)
            bases[n[1]] = [tags.index(k), [[x, spans(x)] for x in i[1].split('\\n') if '(' in x] if i else []]
    sort = [('utility_flask' if 'utility_flask' in t else 'flask' if any('flask' in x for x in t) else 'jewel' if 'jewel' in t else 'gear') for t in tags]
    for _, only, L in files:
        for l in L:
            kind = re.search(r'type = "(\w+)"', l); lev = re.search(r'level = (\d+)', l); g = re.search(r'group = "([^"]*)"', l); keys = keys_of(l); w = [int(x) for x in re.findall(r'\d+', re.search(r'weightVal = \{([^}]*)\}', l)[1])]
            st = [[int(h), v] for h, x in re.findall(r'\[(\d+)\] = \{ "((?:[^"\\]|\\.)*)" \}', l[l.index('tradeHashes'):]) for v in [spans(x)] if v]
            if not st or not any(w): continue
            fits = [i for i, t in enumerate(tags) if only in (None, sort[i]) and next((v for k, v in zip(keys, w) if k in t or k == 'default'), 0)]
            if fits: mods.append([dict(Prefix='P', Suffix='S').get(kind[1] if kind else '', 'C'), g[1], int(lev[1]), st, fits])
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app', 'tiers.json.gz')
    with gzip.GzipFile(out, 'wb', 9, mtime=0) as f: f.write(json.dumps(dict(tags=tags, bases=bases, mods=mods), separators=(',', ':')).encode())
    print(len(tags), 'kinds of bases,', len(bases), 'bases,', len(mods), 'modifiers,', os.path.getsize(out), 'bytes')


if __name__ == '__main__': main(sys.argv[1])
