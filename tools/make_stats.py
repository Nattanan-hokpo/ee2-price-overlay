"""Write app/stats_base.json.gz (stat texts and numbers of the trade site, item bases) from an installed Exiled Exchange 2.
Usage: python tools/make_stats.py "C:\\path\\to\\Exiled Exchange 2"
"""
import gzip, json, os, sys, tempfile
os.environ['EE2PO_HOME'] = tempfile.mkdtemp()                    # do not read or touch the cached copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
import stats
from names import _asar_read
d = stats.build(_asar_read(os.path.join(sys.argv[1], 'resources', 'app.asar'), [f'data/{l}/{n}.ndjson' for l in ('en', 'th') for n in ('stats', 'items')]))
if len(d['stats']) < 1000: sys.exit('no stats found in ' + sys.argv[1])
with open(stats.BASE, 'wb') as raw, gzip.GzipFile('', 'wb', 9, raw, mtime=0) as f: f.write(json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode())
print(len(d['stats']), 'stats,', {k: len(v) for k, v in d['lang'].items()}, 'texts,', len(d['bases']), 'bases,', len(d['uniques']), 'uniques,', os.path.getsize(stats.BASE) // 1024, 'KB')
