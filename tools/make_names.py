"""Write app/names_base.json (Thai + English item names) from an installed Exiled Exchange 2.
Usage: python tools/make_names.py "C:\\path\\to\\Exiled Exchange 2"
"""
import json, os, sys, tempfile
os.environ['EE2PO_HOME'] = tempfile.mkdtemp()                    # do not read or touch the cached copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
import names
n, i = names.load(sys.argv[1], 'th')
if len(n) < 500: sys.exit('no names found in ' + sys.argv[1])
json.dump(dict(stamp='', names=n, icons=i), open(names.BASE, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=0)
print(len(n), 'names,', len(i), 'pictures of items without a price')
