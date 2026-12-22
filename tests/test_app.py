"""Run with: python -m unittest discover -s tests   (no game, no network and no EE2 needed)"""
import http.server, json, os, pathlib, sys, tempfile, threading, time, unittest
from unittest import mock
HOME = os.environ['EE2PO_HOME'] = tempfile.mkdtemp(prefix='ee2po-test-'); os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))
import cv2, numpy as np
import main, names, overlay, paths, prices, store, text, worker

VALUE = {'Divine Orb': 1., 'Chaos Orb': .04, 'Exalted Orb': .0034}
val = lambda d: sum(VALUE[k] * n for k, n in d.items())


def label(s):
    im = np.zeros((19, 90), np.uint8); cv2.putText(im, s, (4, 15), cv2.FONT_HERSHEY_SIMPLEX, .55, 230, 1, cv2.LINE_AA); return im


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.clock = [1_800_000_000.]; self.p = mock.patch.object(time, 'time', lambda: self.clock[0]); self.p.start(); self.addCleanup(self.p.stop)
        self.day = ['2027-01-15']; q = mock.patch.object(store, '_today', lambda: self.day[0]); q.start(); self.addCleanup(q.stop); self.n = f'T {self.id()}'

    def test_gain_and_restart(self):
        s = store.Store(self.n); a = s.tab(label('Cash'), lambda: 'Cash'); s.put(a, {'Divine Orb': 2}, 1); self.assertEqual(s.gain(val), 0)
        s.put(a, {'Divine Orb': 3}, 1); s.put_inv({'Chaos Orb': 5}); s.put_inv({'Chaos Orb': 10}); self.assertAlmostEqual(s.gain(val), 1.2); s.save()
        r = store.Store(self.n); self.assertEqual(r.gain(val), 0); self.assertAlmostEqual(r.gain_today(val), 1.2)                 # today survives a restart, the session does not
        self.assertEqual(r.tab(label('Cash'), lambda: 'x')['name'], 'Cash'); self.assertEqual(r.tab(label('Maps'), lambda: 'Maps')['id'], 2)
        self.day[0] = '2027-01-16'; r.roll(); self.assertAlmostEqual(r.gain_today(val), 0)
        r.put(r.tabs[0], {'Divine Orb': 1}, 0); self.assertAlmostEqual(r.gain_today(val), -2)

    def test_graph(self):
        s = store.Store(self.n); a = s.tab(label('Cash'), lambda: 'Cash'); s.put(a, {'Divine Orb': 2}, 0); s.note(val); self.clock[0] += 700; s.put(a, {'Divine Orb': 4}, 0); s.note(val)
        self.assertEqual([p[1] for p in s.hist], [2, 4]); self.clock[0] += 700
        b = s.tab(label('Maps'), lambda: 'Maps'); s.put(b, {'Divine Orb': 10}, 0); s.note(val); self.assertEqual([p[1] for p in s.hist], [12, 14, 14])     # a tab seen for the first time is no profit
        self.clock[0] += 5; s.put(b, {'Divine Orb': 11}, 0); s.note(val); self.assertEqual([p[1] for p in s.hist], [13, 15, 15])                            # still being read
        self.clock[0] += 200; s.note(val); s.put(b, {'Divine Orb': 12}, 0); s.note(val); self.assertEqual([p[1] for p in s.hist], [13, 15, 16])
        s.save(); self.assertEqual([p[1] for p in store.Store(self.n).hist], [13, 15, 16])

    def test_graph_is_thinned(self):
        s = store.Store(self.n); a = s.tab(label('Cash'), lambda: 'Cash')
        for k in range(9000): self.clock[0] += 900; s.put(a, {'Divine Orb': 1}, 0); s.note(val)
        self.assertLess(len(s.hist), 1501); self.assertGreater(s.hist[-1][0] - s.hist[0][0], 55 * 86400); self.assertEqual(s.hist, sorted(s.hist))

    def test_damaged_file(self):
        s = store.Store(self.n); s.put(s.tab(label('Cash'), lambda: 'Cash'), {'Divine Orb': 2}, 0); s.save(); pathlib.Path(s.file).write_text('{"tabs": [')
        r = store.Store(self.n); self.assertEqual(r.tabs, []); self.assertTrue(os.path.exists(r.file + '.bad'))

    def test_export(self):
        s = store.Store(self.n); self.assertIsNone(s.export({}, 300, 'a,b', 'bag')); s.put(s.tab(label('Cash'), lambda: '=Cash'), {'Divine Orb': 2, 'Unknown': 1}, 0); s.put_inv({'Chaos Orb': 100})
        L = pathlib.Path(s.export({k: dict(value=v) for k, v in VALUE.items()}, 300, 'Tab,Item', 'Bag')).read_text(encoding='utf-8-sig').split('\n')[:-1]
        self.assertEqual(L, ['Tab,Item', 'Bag,Chaos Orb,100,0.04,4.0,1200.0', "'=Cash,Divine Orb,2,1.0,2.0,600.0"])

    def test_clear(self):
        s = store.Store(self.n); s.put(s.tab(label('Cash'), lambda: 'Cash'), {'Divine Orb': 2}, 0); s.note(val); s.clear(); self.assertEqual((s.tabs, s.hist, s.gain_today(val)), ([], [], 0)); self.assertEqual(store.Store(self.n).tabs, [])


class Ninja(http.server.BaseHTTPRequestHandler):
    """A small stand-in for poe.ninja."""
    broken, hits, price, protocol_version = set(), [], [.04], 'HTTP/1.1'

    def log_message(self, *a): pass

    def do_GET(self):
        t = self.path.split('type=')[-1] if 'type=' in self.path else ''; self.hits.append((t, self.headers.get('If-None-Match')))
        if t in self.broken or 'all' in self.broken: return self.out(503, b'')
        if self.path.startswith('/img'): return self.out(200, b'x')
        if 'index-state' in self.path: d = dict(economyLeagues=[dict(name='New League'), dict(name='Standard')])
        elif '/exchange/' in self.path:
            n = ['Divine Orb', 'Chaos Orb'] + [f'Thing {i}' for i in range(120)] if t == 'Currency' else [f'{t} item']; img = lambda i: f'http://127.0.0.1:{PORT}/img/items/{t}{i}.webp'
            d = dict(core=dict(primary='divine', rates=dict(exalted=300, chaos=25)), items=[dict(id=i, name=x, image=img(i)) for i, x in enumerate(n)],
                     lines=[dict(id=i, primaryValue=1 if x == 'Divine Orb' else self.price[0], sparkline=dict(totalChange=-12.5)) for i, x in enumerate(n)])
        else:
            img = f'http://127.0.0.1:{PORT}/img/{t}.png'; mk = lambda n, v, c=False, k=9: dict(name=n, icon=img, primaryValue=v, corrupted=c, listingCount=k, sparkLine=dict(totalChange=5))
            d = dict(core=dict(primary='divine', rates=dict(exalted=300)), lines=[mk(t + ' A', 5), mk(t + ' A', 3), mk(t + ' A', 1, True), mk(t + ' A', 2, k=1), mk(t + ' only corrupted', 7, True)])
        b = json.dumps(d).encode(); tag = f'"{hash(b)}"'
        if self.headers.get('If-None-Match') == tag: return self.out(304, b'', tag)
        self.out(200, b, tag)

    def out(self, code, b, tag=None):
        self.send_response(code)
        if tag: self.send_header('ETag', tag)
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)


SERVER = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Ninja); PORT = SERVER.server_address[1]; threading.Thread(target=SERVER.serve_forever, daemon=True).start()


class PriceTest(unittest.TestCase):
    def setUp(self):
        Ninja.broken, Ninja.hits, Ninja.price = set(), [], [.04]; prices._seen.clear()
        for a in (mock.patch.object(prices, 'API', f'http://127.0.0.1:{PORT}/poe2/api/'), mock.patch.object(prices.time, 'sleep', lambda s: None)): a.start(); self.addCleanup(a.stop)
        self.p = prices.Prices('T ' + self.id(), lambda m: None)

    def test_refresh(self):
        self.assertTrue(self.p.update()); b = self.p.by_name; self.assertEqual(b['Chaos Orb']['value'], .04); self.assertEqual(b['Chaos Orb']['chg'], -12.5); self.assertEqual(self.p.rates['exalted'], 300)
        self.assertEqual(b['UniqueJewels A']['value'], 3)                       # cheapest one that is not corrupted and has several listings
        self.assertEqual(b['UniqueJewels only corrupted']['value'], 7)
        Ninja.hits.clear(); Ninja.price = [.05]; self.assertTrue(self.p.update()); self.assertTrue(all(h[1] for h in Ninja.hits)); self.assertEqual(self.p.by_name['Chaos Orb']['value'], .05)
        r = prices.Prices(self.p.league); self.assertEqual(r.by_name['Chaos Orb']['value'], .05); self.assertGreater(r.due(15), time.time() + 14 * 60)

    def test_one_list_fails(self):
        self.p.update(); Ninja.broken = {'Runes'}; Ninja.price = [.06]; self.assertTrue(self.p.update()); self.assertEqual(self.p.by_name['Runes item']['value'], .04); self.assertEqual(self.p.by_name['Idols item']['value'], .06)

    def test_all_fail(self):
        self.p.update(); Ninja.broken = {'all'}; waits = []
        for _ in range(6): self.assertFalse(self.p.update()); waits.append(round((self.p.due(15) - time.time()) / 60))
        self.assertEqual(waits, [1, 2, 4, 8, 15, 15]); self.assertEqual(self.p.by_name['Chaos Orb']['value'], .04); Ninja.broken = set(); self.assertTrue(self.p.update()); self.assertEqual(self.p.fails, 0)

    def test_runs_by_itself(self):
        """The loop of the program asks again on its own, and at once when told to."""
        self.p.update(); w = worker.Worker(dict(refresh_minutes=15), None, lambda m: None); w.prices = self.p; n = []; done = threading.Event()
        def upd(): n.append(time.time()); self.p.time = time.time(); done.set(); return True
        self.p.update = upd; self.p.time = time.time() - 15 * 60 + .5; t = threading.Thread(target=w._price_loop, daemon=True); t.start()
        self.assertTrue(done.wait(5)); self.assertEqual(len(n), 1); done.clear(); w.refresh_now(); self.assertTrue(done.wait(5)); time.sleep(.1); w.wake(); self.assertFalse(done.clear() or done.wait(.3)); w.stop.set(); w.wake(); t.join(5); self.assertFalse(t.is_alive())

    def test_new_league(self):
        self.p.update(); w = worker.Worker(dict(refresh_minutes=15, league=self.p.league), None, lambda m: None); w.prices, w.store = self.p, store.Store(self.p.league); w.want = 'T other'; w._switch()
        self.assertEqual((w.prices.league, w.store.tabs, w.cfg['league'], w.want), ('T other', [], 'T other', None)); self.assertLess(w.prices.due(15), time.time())


class NameTest(unittest.TestCase):
    def test_without_ee2(self):
        n, i = names.load('', 'th'); self.assertGreater(len(n), 4000); self.assertGreater(len(i), 100); self.assertEqual(set(n.values()) & {'Divine Orb'}, {'Divine Orb'})
        x = names.NameIndex(n, ['Divine Orb', 'Uncut Skill Gem (Level 9)', 'Uncut Skill Gem (Level 19)']); self.assertEqual(x.find('Divine Orb'), 'Divine Orb'); self.assertEqual(x.find('Divlne Orb'), 'Divine Orb')
        self.assertEqual(x.find('Uncut Skill Gem (Level 19)'), 'Uncut Skill Gem (Level 19)'); self.assertIsNone(x.find('Uncut Skill Gem 1 (Level 9)')); self.assertIsNone(x.find('Hello there'))
        th = [(k, v) for k, v in n.items() if any('\u0e00' < c < '\u0e7f' for c in k)]; self.assertGreater(len(th), 1000); self.assertEqual(sum(x.find(k) == v for k, v in th[:200]), 200)


class MainTest(unittest.TestCase):
    def test_config(self):
        self.assertEqual(main.load_cfg(), main.DEFAULTS)
        for bad in ('{', '[]', ''): pathlib.Path(main.CFG).write_text(bad); self.assertEqual(main.load_cfg(), main.DEFAULTS)
        pathlib.Path(main.CFG).write_text(json.dumps(dict(unit='ex', refresh_minutes=0, show_stash='no', slow=2, junk=1))); c = main.load_cfg()
        self.assertEqual((c['unit'], c['refresh_minutes'], c['show_stash'], c['slow'], 'junk' in c), ('ex', 5, True, 2, False)); os.remove(main.CFG)

    def test_versions(self):
        for a, b, r in (('v1.0.1', '1.0.0', True), ('v1.0.0', '1.0.0', False), ('v1.10', '1.9.3', True), ('', '1.0', False), ('v0.9', '1.0', False)): self.assertEqual(main.newer(a, b), r, (a, b))

    def test_offline_start(self):
        with mock.patch.object(prices, 'leagues', side_effect=OSError), mock.patch.object(main, 'ee2_settings', lambda: {}), mock.patch.object(main, 'last_league', lambda: ''), mock.patch.object(main, 'game_language', lambda: 'en'):
            r = main.resolve(main.DEFAULTS); self.assertEqual((r['league'], r['language']), ('Standard', 'en'))
        with mock.patch.object(prices, 'leagues', lambda: ['New', 'Old']), mock.patch.object(main, 'ee2_settings', lambda: dict(leagueId='Gone', language='th')): self.assertEqual(main.resolve(main.DEFAULTS)['league'], 'New')
        with mock.patch.object(prices, 'leagues', lambda: ['New', 'Old']), mock.patch.object(main, 'ee2_settings', lambda: dict(leagueId='Old')): self.assertEqual(main.pick_league(), 'Old')

    def test_texts(self):
        for k, v in text.T.items(): self.assertEqual(len(v), 2, k); self.assertEqual(v[0].count('{}'), v[1].count('{}'), k)
        text.use('en'); self.assertEqual([text.span(s) for s in (600, 7200, 3 * 86400)], ['10 min', '2 h', '3 days'])

    def test_titles(self):
        import difflib; sim = lambda t, l: max(difflib.SequenceMatcher(None, names.norm(t), names.norm(x)).ratio() for x in l)
        for t, r in (('คลังเก็บของ', True), ('คลังเก็บของกิลด์', False), ('Stash', True), ('Guild Stash', False), ('ค้าขาย', False)): self.assertEqual(sim(t, worker.STASH_TITLES) > .7 and sim(t, worker.STASH_TITLES) > sim(t, worker.OTHER_TITLES), r, t)


class DrawTest(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual([overlay.num(v) for v in (0, .001, .028, .19, 1.04, 9.94, 12.6, 2679)], ['0', '<0.01', '0.028', '0.19', '1', '9.9', '13', '2,679'])

    def test_every_card(self):
        """Every combination is drawn without an error and stays above the skill bar."""
        from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QImage
        app = QApplication.instance() or QApplication([]); now = time.time(); it = dict(x=20, y=130, w=52, h=52, value=2., approx=True, low=16); seen = 0
        for lang in ('th', 'en'):
            text.use(lang)
            for unit in ('div', 'ex', 'chaos', 'auto'):
                for tabs, top, hist, age in ((0, 0, 0, 0), (1, 1, 1, 9), (3, 8, 5, 99999), (40, 8, 300, 99999), (14, 3, 300, 9)):
                    T = [('Tab %d' % i, i * .3, i == tabs - 1) for i in range(tabs)]; t = [('Item', 3, .5, 'none.png', c) for c in (None, 50, -50, 3, 9999, 0, 11, -11)[:top]]
                    s = dict(items=[it, dict(it, low=24), dict(it, low=0)], total=5., unpriced=2, top=t, more=(4, 1.) if top else (0, 0))
                    o = overlay.Overlay(dict(unit=unit, hide_below_ex=0, show_session=True, show_graph=True)); o.rates = dict(exalted=300, chaos=25)
                    o.st = dict(rect=(0, 0, 1920, 1080), scale=1., ground=[dict(x=900, y=500, w=90, h=22, value=.3, approx=False)], stash=dict(s, tabs=T, today=-1., hist=[[now - i * 900, 5 + i % 7] for i in range(hist)][::-1], age=age), inv=s, session=(-.2, 9000))
                    o.resize(1920, 1080); q = QImage(1920, 1080, QImage.Format_ARGB32); q.fill(0); o.render(q); a = np.frombuffer(q.constBits(), np.uint8).reshape(1080, 1920, 4)[:, 676:976, 3]
                    ys = np.where(a.any(1))[0]; seen += len(ys) > 0; self.assertTrue(not len(ys) or ys.max() < 885, (unit, tabs, int(ys.max()) if len(ys) else 0))
        self.assertGreater(seen, 30)


if __name__ == '__main__': unittest.main()
