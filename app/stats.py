"""What the lines of an item description mean for the trade site: text (Thai or English) -> stat numbers and values.

The tables come from the installed Exiled Exchange 2 (only read), else from the copy shipped with the program."""
import collections, difflib, gzip, json, os, re, unicodedata, zlib
import numpy as np
from names import _asar_read
from paths import APP, DATA

BASE, CACHE = os.path.join(APP, 'stats_base.json.gz'), os.path.join(DATA, 'stats.json.gz')         # BASE: made by tools/make_stats.py from EE2 (MIT licence)
NUM = re.compile(r'[+-]?\d[\d,]*(?:\.\d+)?|#')
RICH = {'9', '11', '12'}                                           # the dear Liquid Emotions, as numbered by EE2
KINDS = ('explicit', 'implicit', 'fractured', 'enchant', 'rune', 'desecrated', 'crafted', 'skill', 'pseudo', 'sanctum')


def build(files):
    """files: {'data/th/stats.ndjson': text, ...} -> the compact table"""
    stats, at, lang, bases, uniq, fixed, shown = [], {}, {}, {}, {}, {}, {}
    rows = lambda s: (json.loads(l) for l in s.splitlines() if l.strip())
    for path in sorted(files):
        l, name = path.split('/')[1:]
        if name == 'items.ndjson':
            for o in rows(files[path]):
                r = o.get('refName')
                if not r: continue
                if o.get('namespace') == 'UNIQUE' and o.get('unique'):
                    if l == 'en': shown[r] = o.get('name') or r
                    r = shown.get(r, r); uniq.setdefault(r, []); uniq[r] += [b for b in [o['unique'].get('base')] if b and b not in uniq[r]]; fixed.update({r: o['unique']['fixedStats']} if o['unique'].get('fixedStats') else {})
                elif o.get('namespace') == 'ITEM' and o.get('craftable') and not r.startswith('[DNT'): bases[r] = o['craftable']['category']
            continue
        out = lang.setdefault(l, [])
        for o in rows(files[path]):
            how = o.get('resolve') or {}; test = how.get('test') or []; every = {}           # one text, several stats: `test` says which kind of item has which
            if how.get('strat') == 'trivial-merge':
                for s in o['stats']:
                    for k, v in ((s.get('trade') or {}).get('ids') or {}).items(): every[k] = list(dict.fromkeys(every.get(k, []) + v))
            for n, s in enumerate(o.get('stats') or [o]):
                tr = s.get('trade') or {}; ids = every or tr.get('ids') or {}; only = test[n] if n < len(test) and isinstance(test[n], (str, type(None))) else '-' if n < len(test) else None
                if not ids or not s.get('matchers'): continue
                key = s['ref'] + '|' + '|'.join(sorted(i[0] for i in ids.values() if i))
                if key not in at: at[key] = len(stats); stats.append([s['ref'], s.get('better', 1), {k: v for k, v in ids.items() if k in KINDS}, int(bool(tr.get('option'))), int(bool(tr.get('inverted'))), int(s.get('dp') or 0)])
                seen = set()
                for m in s['matchers']:
                    t = re.sub(r'<[^>]*>\{([^{}]*)\}', r'\1', m['string'])
                    if t in seen: continue
                    seen.add(t); out.append([t, at[key], m.get('value'), int(bool(m.get('negate'))), only] + ([1] if RICH & set(m.get('oils', '').split(',')) else []))          # the last: an anointment that costs something
    return dict(stats=stats, lang=lang, bases=bases, uniques=uniq, fixed=fixed)


def load(ee2_dir, lang):
    asar = os.path.join(ee2_dir or '', 'resources', 'app.asar'); old = {}

    def read(p):
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f: return json.load(f)
        except (OSError, ValueError, EOFError): return {}
    try:
        stamp = f'{os.path.getmtime(asar):.0f}:5'; old = read(CACHE)
        if old.get('stamp') == stamp: return old
        d = build(_asar_read(asar, [f'data/{l}/{n}.ndjson' for l in ('en', 'th') for n in ('stats', 'items')])); d['stamp'] = stamp
        if len(d['stats']) > 1000 and len(d['lang'].get(lang, ())) > 1000 and len(d['bases']) > 300:
            with gzip.open(CACHE + '.tmp', 'wt', encoding='utf-8', compresslevel=5) as f: json.dump(d, f, ensure_ascii=False)
            os.replace(CACHE + '.tmp', CACHE); return d
    except Exception: pass
    return old if old.get('stats') else read(BASE)


def on_base(table):
    """-> {base: [names of the uniques with it]}"""
    out = {}
    for n, b in table.get('uniques', {}).items():
        for k in b: out.setdefault(k, []).append(n)
    return out


def plain(s):
    """Text without spaces and signs, numbers as #."""
    s = unicodedata.normalize('NFKC', NUM.sub('#', s)).lower(); return ''.join(c for c in s if c.isalnum() or c in '#%' or unicodedata.category(c) == 'Mn')


def bare(s): return ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('ํ', '')          # tone marks and small vowels are what the reader misses most


def numbers(s): return [None if q == '#' else float(q.replace(',', '')) for q in NUM.findall(s)]


def _grams(s): s = '^' + s + '$'; return [zlib.crc32(s[i:i + 2].encode()) % 1021 for i in range(len(s) - 1)]


class StatIndex:
    def __init__(self, table, lang):
        self.stats = table['stats']; self.fixed = table.get('fixed', {}); self.rows = table['lang'].get(lang) or table['lang']['en']; self.plain = [plain(r[0]) for r in self.rows]; self.nums = [numbers(r[0]) for r in self.rows]
        self.english = {}                                            # stat -> its texts on poe.ninja, and whether they mean the opposite
        for r in table['lang']['en']: self.english.setdefault(r[1], []).append((plain(r[0]), r[3]))
        m = np.zeros((len(self.rows), 1021), np.float32)
        for i, p in enumerate(self.plain):
            for q in _grams(bare(p)): m[i, q] += 1
        self.m = m / np.linalg.norm(m, axis=1, keepdims=True); self.memo = {}

    def find(self, text):
        """-> (likeness, [(row, values of its #)]) of the best stats: some share one text; likeness 0 = nothing alike"""
        if text in self.memo: return self.memo[text]
        p = plain(text); best = (0., []); b = bare(p)
        if len(b) >= 4:
            v = np.zeros(1021, np.float32)
            for q in _grams(b): v[q] += 1
            c = self.m @ (v / np.linalg.norm(v)); got = numbers(text); sm = difflib.SequenceMatcher(autojunk=False); sm.set_seq2(p)
            for i in np.argpartition(-c, 14)[:14]:
                if c[i] < .5: continue
                sm.set_seq1(self.plain[i]); r = sm.ratio(); want = self.nums[i]
                if len(want) == len(got): r -= .12 * sum(w is not None and w != g for w, g in zip(want, got)); val = [g for w, g in zip(want, got) if w is None]
                else: r -= .1 * abs(len(want) - len(got)); val = [g for g in got if g not in want][:sum(w is None for w in want)]
                if r > best[0] + 1e-6: best = (r, [])
                if r > best[0] - 1e-6: best[1].append((int(i), val))
        if len(self.memo) > 3000: self.memo.clear()
        self.memo[text] = best; return best

    def lines(self, texts, tags=(), kinds=(), least=.8):
        """texts: lines of one section. A stat can take up to four of them. tags: what the item is, kinds: where the line stands, for stats that share a text. -> [dict(text, stat, values, negate, like, n)], stat None = not known"""
        n = len(texts); best = [(0., None)] * (n + 1)
        for i in range(n - 1, -1, -1):
            best[i] = (best[i + 1][0], (1, None))
            for k in range(1, min(4, n - i) + 1):
                q = self.find('\n'.join(texts[i:i + k])); s = q[0] * sum(len(plain(t)) for t in texts[i:i + k]) + best[i + k][0]
                if q[0] >= least and s > best[i][0] + .5: best[i] = (s, (k, q))
        out, i = [], 0
        while i < n:
            k, q = best[i][1]; d = dict(text=' '.join(texts[i:i + k]), n=k, stat=None, values=[], negate=0, like=0.)
            if q:
                r, val = max(q[1], key=lambda x: (bool(kinds) and kinds[0] in self.stats[self.rows[x[0]][1]][2], 2 if self.rows[x[0]][4] in tags and self.rows[x[0]][4] else self.rows[x[0]][4] is None)); t, s, fix, neg = self.rows[r][:4]; d.update(stat=s, like=q[0], values=val or ([fix] if fix is not None else []), negate=neg, row=r, text=self.fill(t, val))
            out.append(d); i += k
        return out

    def label(self, i):
        """The text of a stat of the trade site."""
        if not hasattr(self, 'by_id'): self.by_id = {k: n for n, s in enumerate(self.stats) for k in s[2].get('pseudo', ())}
        n = self.by_id.get(i); return next((r[0].strip() for r in self.rows if r[1] == n), i)

    def ids(self, ref, kind): return next((s[2][kind] for s in self.stats if s[0] == ref and s[2].get(kind)), [])

    @staticmethod
    def fill(t, values):
        """The clean text of a stat with the values that were read."""
        v = iter(values); return re.sub('#', lambda m: (lambda x: '#' if x is None else f'{x:g}')(next(v, None)), t).replace('\n', ' ')
