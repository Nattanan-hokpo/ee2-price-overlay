"""Item names (Thai / English) read from the installed Exiled Exchange 2, else the last copy, else the list shipped with the program.

EE2 is only read, never changed. When its author updates it, the new names are picked up on the next start."""
import json, os, re, struct, difflib, unicodedata
from paths import APP, DATA

CACHE = os.path.join(DATA, 'names.json')
BASE = os.path.join(APP, 'names_base.json')         # made by tools/make_names.py from EE2 (MIT licence)


# Other words for the same omens in the Thai texts of the Foretold Bounties (poe2db, Rite of the Nameless); which of the two the world map shows is not known for all of them
BOUNTY = {'ลางบอกเหตุ ' + k: 'Omen of ' + v for k, v in {
    'Divine สุ่มแฝง': 'the Blessed', 'Chance เสี่ยงเคราะห์': 'Chance', 'Vaal พลังมลทิน': 'Corruption', 'Annulment ขจัดขวา': 'Dextral Annulment', 'เอสเซนส์เสริมขวา': 'Dextral Crystallisation', 'Chaos สุ่มขวา': 'Dextral Erasure',
    'Exalted เสริมขวา': 'Dextral Exaltation', 'Annulment ขจัดสอง': 'Greater Annulment', 'Divine ใส่พิสุทธิ์': 'Sanctification', 'Annulment ขจัดซ้าย': 'Sinistral Annulment', 'เอสเซนส์เสริมซ้าย': 'Sinistral Crystallisation', 'Chaos สุ่มซ้าย': 'Sinistral Erasure',
    'Exalted เสริมซ้าย': 'Sinistral Exaltation', 'Chaos คัดกรอง': 'Whittling'}.items()}


def norm(s):
    s = unicodedata.normalize('NFKC', s).lower().replace('’', "'")
    return ''.join(c for c in s if c.isalnum() or unicodedata.category(c) == 'Mn')


def _asar_read(path, wanted):
    with open(path, 'rb') as f:
        head = f.read(16); hs, jl = struct.unpack('<I', head[4:8])[0], struct.unpack('<I', head[12:16])[0]
        tree = json.loads(f.read(jl)); base = 8 + hs; out = {}
        for w in wanted:
            n = tree
            for part in w.split('/'):
                n = n.get('files', {}).get(part)
                if n is None: break
            if n and 'offset' in n:
                f.seek(base + int(n['offset'])); out[w] = f.read(n['size']).decode('utf-8')
        return out


def load(ee2_dir, lang):
    """-> ({display name: English reference name}, {icon url of 1x1 items: name})"""
    asar = os.path.join(ee2_dir or '', 'resources', 'app.asar')
    old = {}
    try: old = json.load(open(CACHE, encoding='utf-8'))
    except Exception: pass
    try:
        stamp = f'{os.path.getmtime(asar):.0f}:{lang}'
        if old.get('stamp') == stamp and 'icons' in old: return old['names'], old['icons']
        names, icons = {}, {}
        for txt in _asar_read(asar, [f'data/{l}/items.ndjson' for l in dict.fromkeys(['en', lang])]).values():
            for line in txt.splitlines():
                try: o = json.loads(line)
                except ValueError: continue
                if o.get('refName') and o.get('name') and o.get('namespace') in ('ITEM', 'GEM', 'UNIQUE'):
                    names.setdefault(o['name'], o['refName'])
                    if o['namespace'] == 'ITEM' and o.get('w') == o.get('h') == 1 and str(o.get('icon', '')).startswith('https://web.poecdn.com/') \
                            and not o['refName'].startswith('[DNT'): icons.setdefault(o['icon'], o['refName'])
        if len(names) > 500:
            json.dump(dict(stamp=stamp, names=names, icons=icons), open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False)
            return names, icons
    except Exception:
        pass
    if not old.get('names'):
        try: old = json.load(open(BASE, encoding='utf-8'))
        except Exception: pass
    return old.get('names', {}), old.get('icons', {})


class NameIndex:
    """Fuzzy lookup of OCR text against the names that have a price (plus the rest, as decoys)."""

    def __init__(self, names, priced):
        self.exact = {}
        for disp, ref in names.items(): self.exact.setdefault(norm(disp), ref)
        for ref in priced: self.exact[norm(ref)] = ref
        self.keys = list(self.exact); self.by_len = {}
        for k in self.keys: self.by_len.setdefault(len(k), []).append(k)
        self.memo = {}

    def is_exact(self, text): return norm(text) in self.exact

    def find(self, text):
        k = norm(text)
        if len(k) < 4 or len(re.findall(r'\d+', text)) > 1: return None      # no item has two numbers: misread level
        if k in self.exact: return self.exact[k]
        if k in self.memo: return self.memo[k]
        best, second = (0, None), 0; digits = re.sub(r'\D', '', k); sm = difflib.SequenceMatcher(autojunk=False); sm.set_seq2(k)
        for L in range(int(len(k) * .85), int(len(k) * 1.18) + 1):
            for c in self.by_len.get(L, ()):
                cd = re.sub(r'\D', '', c)
                if cd and cd != digits: continue             # levels must agree; a stray 0 for O is fine
                sm.set_seq1(c)
                if sm.real_quick_ratio() < .84 or sm.quick_ratio() < .84: continue
                r = sm.ratio()
                if r > best[0]:
                    if best[1] and self.exact[c] != self.exact[best[1]]: second = best[0]
                    best = (r, c)
                elif r > second and self.exact[c] != self.exact[best[1]]: second = r
        ref = self.exact[best[1]] if best[1] and best[0] >= .86 and best[0] - second >= .025 else None
        if len(self.memo) > 4000: self.memo.clear()
        self.memo[k] = ref
        return ref
