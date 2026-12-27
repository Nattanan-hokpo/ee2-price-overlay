"""Run with: python -m unittest discover -s tests   (no game, no network and no EE2 needed)"""
import gzip, hashlib, http.server, io, json, os, pathlib, shutil, sys, tempfile, threading, time, unittest
from unittest import mock
HOME = os.environ['EE2PO_HOME'] = tempfile.mkdtemp(prefix='ee2po-test-'); os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np
import bounty, ee2, hover, main, names, overlay, panel, panels, paths, prices, recipes, exchange, rules, stats, store, text, tooltip, trade, update, worker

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

    def test_fair(self):
        """What hardly anybody trades: the middle of the last days, not the last odd trade. New and hardly traded: no price. An answer without these fields: as it is."""
        for want, *q in (((.4459, False), .4459, None, [None] * 6 + [0]), ((.4459, False), .4459, 11, None), ((None, True), .4459, 11, [None] * 6 + [0]), ((None, True), 1., .3, [None] * 5 + [0, 10]), ((5., False), 5., 600, [None] * 6 + [0]),
                         ((.01, False), .01, .7, [0, 0, 0, 0, 0, 0, 900]), ((.01, True), .1, .5, [0, 0, 0, 0, 0, 0, 900]), ((.1, True), .1, .5, [None, None, None, None, -10, 0, 0]), ((3.5, False), 3.5, 188, [200, 200, 200, 200, 200, 200, 0]), ((0, False), 0, 0, [0] * 7), ((2., False), 2., 1, [0] * 6 + [-100])):
            v, est = prices.fair(*q); self.assertEqual((v and round(v, 6), est), want, q)

    def test_shards(self):
        """The screenshot: two Regal Shards were shown with 336 Exalted Orbs, while ten of them are one Regal Orb."""
        mk = lambda n, v, e=False: dict(kind='x', name=n, value=v, est=e); I = [mk('Regal Orb', .00267), mk('Regal Shard', None, True), mk('Orb of Chance', .036), mk('Chance Shard', .0035), mk("Artificer's Orb", .003), mk("Artificer's Shard", .0301), mk('Transmutation Shard', None, True)]
        prices.shards(I); v = {i['name']: (i['value'] and round(i['value'], 6), i['est']) for i in I}; self.assertEqual((v['Regal Shard'], v['Chance Shard'], v["Artificer's Shard"], v['Transmutation Shard']), ((.000267, True), (.0035, False), (.0003, True), (None, True)))

    def test_thin(self):
        """Through the whole loader: left out, or marked as an estimate; and what an older version saved is loaded again at once."""
        real = prices._json
        def thin(url):
            d = json.loads(json.dumps(real(url)))
            if 'type=Runes' in url: d['lines'][0].update(volumePrimaryValue=.02, sparkline=dict(totalChange=0, data=[None] * 6 + [0]))
            if 'type=Idols' in url: d['lines'][0].update(volumePrimaryValue=.2, sparkline=dict(totalChange=900, data=[0] * 6 + [900]))
            return d
        with mock.patch.object(prices, '_json', thin): self.assertTrue(self.p.update())
        b = self.p.by_name; self.assertNotIn('Runes item', b); self.assertAlmostEqual(b['Idols item']['value'], .004); self.assertEqual([prices.rough(b[k]) for k in ('Idols item', 'Chaos Orb', 'UniqueJewels A')], [True, False, True]); self.assertIsNone(b['Idols item']['chg']); self.assertFalse(self.p.old)
        w = worker.Worker(dict(refresh_minutes=15), None, lambda m: None); w.prices = self.p; self.assertEqual(w.tag('Idols item')[1:], (True, None)); self.assertFalse(w.tag('Chaos Orb')[1]); self.assertIsNone(w.tag('Runes item')); self.assertEqual(round(w.value({'Idols item': 5, 'Runes item': 9}), 4), .02)
        d = json.loads(pathlib.Path(self.p.file).read_text(encoding='utf-8')); [i.pop('est', None) for i in d['items']]; pathlib.Path(self.p.file).write_text(json.dumps(d), encoding='utf-8'); q = prices.Prices(self.p.league, lambda m: None); self.assertTrue(q.old); self.assertEqual(q.due(15), 0)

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

    def test_old_waiting_time(self):
        """The three seconds of older versions become one, once; what the player chose stays."""
        put = lambda **k: pathlib.Path(main.CFG).write_text(json.dumps(k)); put(check_delay=3); self.assertEqual(main.load_cfg()['check_delay'], 1); c = json.loads(pathlib.Path(main.CFG).read_text()); self.assertEqual((c['check_delay'], c['settings']), (1, 2))
        put(check_delay=5); self.assertEqual(main.load_cfg()['check_delay'], 5); put(check_delay=3, settings=2); self.assertEqual(main.load_cfg()['check_delay'], 3); put(check_delay=.5, settings=2); self.assertEqual(main.load_cfg()['check_delay'], .5); os.remove(main.CFG)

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


class MenuTest(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication; self.app = QApplication.instance() or QApplication([]); self.m = main.Menu(); self.addCleanup(self.m.close); self.log = []; self.app.processEvents()          # what the windows of earlier tests left behind

    def click(self, m, a):
        from PySide6.QtCore import Qt; from PySide6.QtTest import QTest
        QTest.mouseMove(m, m.actionGeometry(a).center()); QTest.mouseClick(m, Qt.LeftButton, Qt.NoModifier, m.actionGeometry(a).center()); self.app.processEvents()

    def test_options_keep_the_menu_open(self):
        from PySide6.QtCore import Qt; from PySide6.QtGui import QAction, QActionGroup; from PySide6.QtTest import QTest
        m = self.m; box = [QAction(n, m, checkable=True) for n in 'ab']; m.addActions(box)
        for a in box: a.triggered.connect(lambda c, a=a: self.log.append((a.text(), c)))
        s = m.sub('unit'); g = QActionGroup(s); radio = [QAction(n, g, checkable=True) for n in 'xy']; s.addActions(radio); radio[0].setChecked(True)
        again = m.addAction('again'); again.setProperty('stay', True); again.triggered.connect(lambda: self.log.append('again')); end = m.addAction('quit'); end.triggered.connect(lambda: self.log.append('quit'))
        from PySide6.QtCore import QPoint
        m.popup(QPoint(0, 0)); self.app.processEvents(); self.assertTrue(m.isVisible())
        for a in (box[0], box[1], box[0], again): self.click(m, a); self.assertTrue(m.isVisible())
        self.assertEqual(self.log, [('a', True), ('b', True), ('a', False), 'again']); m.setActiveAction(box[1]); QTest.keyClick(m, Qt.Key_Return); self.assertTrue(m.isVisible()); self.assertEqual(self.log[-1], ('b', False))
        m.setActiveAction(s.menuAction()); self.app.processEvents(); s.popup(QPoint(200, 0)); self.click(s, radio[1]); self.assertTrue(s.isVisible() and m.isVisible()); self.assertEqual([a.isChecked() for a in radio], [False, True]); s.hide()
        self.click(m, end); self.assertFalse(m.isVisible()); self.assertEqual(self.log[-1], 'quit')

    def test_buttons_on_the_game_leave_the_menu_open(self):
        from PySide6.QtCore import QPoint
        o, st = HoverTest().cards(); o.update_state(None, {}); m = main.Menu(); m.addAction('a').setCheckable(True); o.raised = lambda: m.raise_(); m.popup(QPoint(0, 0)); self.app.processEvents(); o.update_state(st, o.rates); self.app.processEvents()
        self.assertTrue(m.isVisible() and o.keys['inv', True].isVisible()); o.cfg['card_inv'] = False; o.arrange(); self.app.processEvents(); self.assertTrue(m.isVisible() and o.keys['inv', False].isVisible()); m.close(); o.update_state(None, {})

    def test_guide_and_obstacles(self):
        for lang in ('th', 'en'): text.use(lang); g = main.Guide('Ctrl+X'); self.assertIn('Ctrl+X', g.head.text()); g.show(); g.say('hello'); self.assertEqual(g.state.text(), 'hello'); g.close()
        self.assertEqual([main.obstacle(i) for i in ({}, dict(fullscreen='false', language='th'), dict(fullscreen='true', language='th'), dict(language='ru'))], ['', '', 'bad_fullscreen', 'bad_language'])


class HoverTest(unittest.TestCase):
    """The cards give way to the tooltip of an item."""
    def worker(self):
        from scan import Scanner
        w = worker.Worker(dict(refresh_minutes=15), None, lambda m: None); w.scan = Scanner.__new__(Scanner); w.title_ok = True; w.cur = dict(id=1); im = np.full((1080, 1920, 3), 12, np.uint8)
        im[128:176, 20:68] = (70, 25, 20); im[592:640, 1274:1322] = (70, 25, 20); w.frame = (im, 2, 2); return w

    def test_where(self):
        w = self.worker()
        for x, y, r in ((40, 150, True), (90, 150, False), (300, 600, False), (960, 500, False), (1300, 610, True), (1360, 610, False), (1590, 170, True), (1300, 480, False), (1919, 1079, False)): self.assertEqual(w.over_item((x, y)), r, (x, y))
        w.frame = w.frame[0], 0, 2; self.assertFalse(w.over_item((40, 150))); w.frame = None; self.assertFalse(w.over_item((40, 150)))

    def test_empty_slot_of_a_special_tab(self):
        w = self.worker(); im = w.frame[0]; im[126:765, 17:649] = 34; im[300:350, 300:350] = 12; im[320:330, 308:342] = 45; w.caches[1] = dict(sres={(75, 25): None}, items=[])
        self.assertTrue(w.over_item((325, 325))); self.assertFalse(w.over_item((450, 325))); self.assertTrue(w.over_item((610, 215))); w.caches[1] = dict(occ=np.zeros((12, 12), bool)); self.assertFalse(w.over_item((450, 325)))

    def test_known_items_stay(self):
        w = self.worker(); im = w.frame[0]; it = [dict(x=20, y=128, w=48, h=48), dict(x=400, y=300, w=48, h=48), dict(x=100, y=300, w=48, h=48)]
        for i in it: i['ref'] = w._thumb(im, i)
        im = im.copy(); im[128:176, 20:68] = 200; im[300:348, 400:448] = 90; self.assertEqual(w._still(im, dict(items=it), (40, 150)), [it[0], it[2]])

    def test_cards(self):
        from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QImage; import win
        app = QApplication.instance() or QApplication([]); text.use('en'); o = overlay.Overlay(dict(unit='div', hide_below_ex=0, show_session=False, show_graph=False)); over = [False]; n = []; o.probe = lambda c: over[0]; o.nudge = lambda: n.append(1); o.raised = lambda: n.append('front')
        s = dict(items=[dict(x=20, y=130, w=52, h=52, value=2., approx=False, low=0)], total=5., unpriced=0, top=[], more=(0, 0)); st = dict(rect=(0, 0, 1920, 1080), scale=1., ground=[], stash=dict(s, tabs=[('A', 5., True)], today=0, hist=[], age=0), inv=s)
        def seen():
            q = QImage(1920, 1080, QImage.Format_ARGB32); q.fill(0); o.render(q); a = np.frombuffer(q.constBits(), np.uint8).reshape(1080, 1920, 4)[..., 3]; return bool(a[:, 676:976].any()), bool(a[:, 1018:1254].any()), bool(a[:, :650].any())
        o.update_state(st, dict(exalted=300, chaos=25)); self.assertEqual((seen(), n, o.eye.isActive()), ((True, True, True), ['front', 'front'], True)); n.pop()          # the picture, then its buttons
        over[0] = True; o.peek(); self.assertEqual((seen(), n), ((False, False, True), ['front', 1])); over[0] = False; o.peek(); self.assertFalse(seen()[0])       # not yet: the mouse may be on its way to the next item
        time.sleep(.2); o.peek(); self.assertTrue(seen()[0]); o.update_state(None, {}); self.assertFalse(o.eye.isActive() or o.isVisible())

    def cards(self, **k):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([]); text.use('en'); o = overlay.Overlay(dict(unit='div', hide_below_ex=0, show_session=True, show_graph=False)); s = dict(items=[], total=5., unpriced=0, top=[], more=(0, 0))
        st = dict(rect=(0, 0, 1920, 1080), scale=1., ground=[], stash=dict(s, tabs=[('A', 5., True)], today=0, hist=[], age=0), inv=s, session=(1., 9000), bags=True, left='stash', window=False, list=False); st.update(k); o.update_state(st, dict(exalted=300, chaos=25)); return o, st

    def test_cards_make_room(self):
        """A shop, a window in the middle, the list of all tabs: the cards are not on top of them, and their short forms stay inside the panels."""
        see = lambda o: (o.seats(), {k for k, x in o.keys.items() if x.isVisible()}); both = {'stash': (676, 108), 'inv': (1018, 108)}
        o, st = self.cards(); self.assertEqual(see(o), (both, {('stash', True), ('inv', True)}))
        o.update_state(dict(st, window=True), o.rates); self.assertEqual(see(o), ({}, {('stash', False), ('inv', False)}))
        a, b = (o.keys[k, False].geometry() for k in ('stash', 'inv')); self.assertTrue(a.right() < 650 and 765 < a.top() < a.bottom() < 850 and 1385 + o.session_width() < b.left() < b.right() < 1905 and 860 < b.top() < b.bottom() < 896, (a, b))
        o.update_state(dict(st, list=True), o.rates); self.assertEqual(see(o), ({'stash': (868, 108)}, {('stash', True), ('inv', False)})); o.switch('inv', True); self.assertEqual(see(o), ({'inv': (1018, 108)}, {('stash', False), ('inv', True)}))
        o.update_state(dict(st, stash=None, left='other'), o.rates); self.assertEqual(see(o), ({}, {('inv', False)})); o.switch('inv', True); self.assertEqual(see(o), ({'inv': (1018, 108)}, {('inv', True)}))
        o.switch('inv', False); self.assertEqual(see(o)[0], {}); self.assertNotIn('card_inv', o.cfg); o.update_state(dict(st, stash=None, left='?'), o.rates); self.assertEqual(see(o), ({}, set())); o.update_state(st, o.rates); self.assertEqual(see(o)[0], both)
        o.update_state(dict(st, rect=(0, 0, 2560, 1080), list=True), o.rates); self.assertEqual(len(o.seats()), 2); o.update_state(None, {}); self.assertFalse(any(x.isVisible() for x in o.keys.values()))

    def test_one_card_is_closed(self):
        from PySide6.QtTest import QTest; from PySide6.QtCore import Qt
        o, st = self.cards(); saved = []; o.save = lambda k, v: (saved.append((k, v)), o.cfg.update({k: v})); QTest.mouseClick(o.keys['stash', True], Qt.LeftButton); self.assertEqual((saved, list(o.seats())), ([('card_stash', False)], ['inv']))
        self.assertTrue(o.keys['stash', False].isVisible()); o.update_state(st, o.rates); self.assertEqual(list(o.seats()), ['inv']); self.assertIsNotNone(o.st['stash'])          # the prices on the items are still drawn
        QTest.mouseClick(o.keys['stash', False], Qt.LeftButton); self.assertEqual((saved[-1], len(o.seats())), (('card_stash', True), 2)); o.update_state(None, {})

    def test_card_under_the_mouse(self):
        o, st = self.cards(); o.fade(800, 150, 10.); self.assertFalse(o.faint); o.fade(800, 150, 10.1); self.assertFalse(o.faint); o.fade(800, 150, 10.2); self.assertEqual(o.faint, {'stash'}); o.fade(700, 900, 10.3); self.assertTrue(o.faint)
        o.fade(700, 900, 10.6); self.assertFalse(o.faint); o.fade(960, 120, 11.); o.fade(960, 120, 12.); self.assertFalse(o.faint); o.update_state(None, {})          # the cross can be reached

    def test_window_and_list(self):
        import panels
        w = self.worker(); P = w.scan.panels = panels.Panels(); im = w.frame[0].copy(); c = next(p for x, _, p in P.lm['stash'] if x == 612); self.assertFalse(w._window(im) or P.tab_list(im)); im[104:134, 976:1010] = c[..., None]
        self.assertFalse(w._window(im)); w.mid = (0., False); self.assertTrue(w._window(im) and w._window(im)); self.assertFalse(w._window(w.frame[0]))          # looks again after a moment, sees at once that it is closed
        x, y, p = P.lock; im[y:y + p.shape[0], x:x + p.shape[1]] = p[..., None]; self.assertTrue(P.tab_list(im)); im[y:y + 14, x:x + p.shape[1]] = 0; self.assertTrue(P.tab_list(im))


class OfferTest(unittest.TestCase):
    """The rewards of a ritual and the goods of an NPC: a window in the middle with slots."""
    def scene(self, P, x0=306.5, y0=267.25, rows=10, up=121):
        """A window with its red cross and slots; two items in them."""
        im = np.random.default_rng(3).integers(10, 40, (1080, 1920, 3)).astype(np.uint8); C = panels.CELL; im[int(y0) - up - 20:int(y0 + rows * C) + 20, int(x0) - 25:int(x0) + 660] = 12; e = int(x0 + 12 * C), int(y0 + rows * C)
        for i in range(13): x = int(x0 - .25 + i * C); im[int(y0):e[1], x - 1:x + 1] = (40, 52, 60)
        for i in range(rows + 1): y = int(y0 - .25 + i * C); im[y - 1:y + 1, int(x0):e[0]] = (40, 52, 60)
        c = next(p for x, _, p in P.lm['stash'] if x == 612); im[int(y0) - up - 5:int(y0) - up - 5 + c.shape[0], int(x0) + 625:int(x0) + 625 + c.shape[1]] = c[..., None]
        for a, b in ((0, 0), (4, 5)): im[int(y0 + b * C) + 2:int(y0 + (b + 1) * C) - 2, int(x0 + a * C) + 2:int(x0 + (a + 1) * C) - 2] = (70, 25, 20)
        return im

    def test_slots_are_found(self):
        P = panels.Panels()
        for x0, y0, rows, up in ((306.5, 267.25, 10, 121), (311., 275.5, 11, 83), (640., 300., 10, 121)):          # a ritual, a shop, the same in another place
            im = self.scene(P, x0, y0, rows, up); P.at = None; self.assertTrue(P.dialog(im)); o = P.offer(im); self.assertEqual(o[2:], (rows, up > 100)); self.assertTrue(abs(o[0] - x0) < 1.3 and abs(o[1] - y0) < 1.3, o); self.assertTrue(P.offer_stays(im, o))
            im[int(y0) - 160:int(y0) + 380, int(x0) + 60:int(x0) + 700] = 8; self.assertTrue(P.offer_stays(im, o)); im[:] = np.random.default_rng(4).integers(10, 60, im.shape); self.assertFalse(P.offer_stays(im, o))
        im = np.full((1080, 1920, 3), 12, np.uint8); P.at = (976, 124); self.assertIsNone(P.offer(im)); P.at = None; self.assertIsNone(P.offer(im))          # the currency exchange

    def test_prices_come_and_go(self):
        """Prices while the window is open, also behind a tooltip; nothing is taken for a label on the ground."""
        w = HoverTest().worker(); P = w.scan.panels = panels.Panels(); im = self.scene(P); C = panels.CELL; asked = []; clock = [100.]; w.cfg.update(show_ground=True, show_session=False, show_inventory=True, show_stash=True); w.prices = type('P', (), dict(by_name={'A': dict(value=2.)}))
        w.ground = type('G', (), dict(read=lambda *a, **k: asked.append(1) or [], fresh=[], index=None)); w.recipes = recipes.Recipes(None); w.bounty = bounty.Bounties(None); w.pick = None
        def grid(img, x0, y0, cols, rows, c):
            c['occ'] = True; return [dict(name='A', n=1, approx=False, x=x0 + a * C, y=y0 + b * C, w=C, h=C) for a, b in ((0, 0), (4, 5), (8, 8), (9, 9)) if img[int(y0 + (b + .5) * C), int(x0 + (a + .5) * C), 0] == 70]
        w.scan.grid = grid; w.scan.occupied = lambda a: a[..., 0].mean() > 40; n = lambda s: s['pick'] and len(s['pick']['items'])
        with mock.patch.object(worker.time, 'monotonic', lambda: clock[0]):
            s = w.look(im, (1500, 900)); self.assertEqual((n(s), s['window'], asked, w.tip), (2, True, [], False)); clock[0] += .3
            t = im.copy(); t[100:500, 400:1000] = 8; s = w.look(t, (330, 290)); self.assertEqual((n(s), s['window'], w.tip), (2, True, True)); self.assertIsNone(P.at)          # the tooltip hides the red cross
            z = t.copy(); z[int(w.pick[1] + 5 * C):int(w.pick[1] + 6 * C)] = 8; self.assertEqual(n(w.look(z, (330, 290))), 1); w.cfg['show_offer'] = False; self.assertIsNone(w.look(im, (330, 290))['pick']); w.cfg['show_offer'] = True
            clock[0] += 2; s = w.look(np.full_like(im, 20), (330, 290)); self.assertEqual((s['pick'], s['window'], w.pick, asked), (None, False, None, [1]))          # closed
            clock[0] += 2; self.assertEqual(n(w.look(im, (1500, 900))), 2); clock[0] += 2; self.assertEqual(n(w.look(self.scene(P, 640., 300.), (1500, 100))), 2); self.assertAlmostEqual(w.pick[0], 640, delta=1.3)          # it was moved

    def test_new_rewards(self):
        """All items change at once with the mouse on the slots: first it looks like a tooltip, after a moment it is not."""
        w = HoverTest().worker(); lists = [[dict(name='A', x=i * 60, y=0, w=50, h=50) for i in range(4)], [dict(name='B', x=i * 60, y=300, w=50, h=50) for i in range(4)]]; k = [0]; w.scan.grid = lambda *a: [dict(i) for i in lists[k[0]]]; im = w.frame[0]; c = {}; clock = [5.]
        with mock.patch.object(worker.time, 'monotonic', lambda: clock[0]):
            f = lambda im: {i['name'] for i in w._slots(im, 0, 0, 10, c, (300, 200), False, True, .6)}; self.assertEqual(f(im), {'A'}); k[0] = 1; b = im.copy(); b[:60] = 99; self.assertEqual(f(b), set()); clock[0] += .3; self.assertEqual(f(b), set()); clock[0] += .4; self.assertEqual(f(b), {'B'})

    def test_drawn_without_a_card(self):
        from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QImage
        app = QApplication.instance() or QApplication([]); o = overlay.Overlay(dict(unit='div', hide_below_ex=0, show_session=False)); it = dict(x=400, y=300, w=105, h=105, value=2., approx=True, low=0)
        o.update_state(dict(rect=(0, 0, 1920, 1080), scale=1., stash=None, inv=None, pick=dict(items=[it, dict(it, x=700, w=52, h=52)]), window=True, ground=[]), dict(exalted=300, chaos=25)); self.assertTrue(o.isVisible())
        q = QImage(1920, 1080, QImage.Format_ARGB32); q.fill(0); o.render(q); a = np.frombuffer(q.constBits(), np.uint8).reshape(1080, 1920, 4)[..., 3] > 0; self.assertTrue(a[384:404, 420:490].any() and a[336:352, 705:750].any()); a[300:405, 395:510] = a[300:355, 695:760] = False; self.assertFalse(a.any()); o.update_state(None, {}); self.assertFalse(o.isVisible())

    def test_beside_a_name(self):
        """In the window of the currency exchange a name begins right of the icon: the tag never reaches it, however long the price is."""
        from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QImage
        app = QApplication.instance() or QApplication([]); o = overlay.Overlay(dict(unit='ex', hide_below_ex=0, show_session=False)); it = dict(x=405, w=39, h=39, approx=False, named=True)
        o.update_state(dict(rect=(0, 0, 1920, 1080), scale=1., stash=None, inv=None, pick=dict(items=[dict(it, y=240, value=.01), dict(it, y=287, value=850., approx=True)]), window=True, ground=[]), dict(exalted=300, chaos=25))
        q = QImage(1920, 1080, QImage.Format_ARGB32); q.fill(0); o.render(q); a = np.frombuffer(q.constBits(), np.uint8).reshape(1080, 1920, 4)[..., 3] > 0; self.assertTrue(a[263:279, 420:440].any() and a[310:326, 420:440].any()); self.assertFalse(a[:, 445:].any() or a[:262].any()); o.update_state(None, {})

    def test_price_card_beside_a_ritual(self):
        """The price check works on rewards and leaves the slots, the buttons and the bags free; it stays away from the goods of an NPC."""
        keep = hover.RITUAL((306.5, 267.25, 10, True, (937, 146)), 1920)
        for tip, cur in (((200, 380, 560, 420), (465, 320)), ((110, 430, 500, 400), (360, 398)), ((420, 400, 560, 300), (360, 710))):
            x, y = panel.spot(tip, cur, (panel.WIDE, 420), 1920, 1080, keep); self.assertTrue(all(x + panel.WIDE <= a or x >= a + c or y + 420 <= b or y >= b + d for a, b, c, d in keep), (x, y))
        ev = []; it = TradeTest().item(); im = TooltipTest().scene(); W = type('W', (), dict(names={}, enabled=True, pick=(306.5, 267.25, 10, True, (0, 0)), cam=type('C', (), dict(grab=lambda self, w, r, box=None, *a: (im, 0.)))(), prices=type('P', (), dict(exact={}, by_name={'Candlemaker': dict(value=.1, name='Candlemaker')}))))
        h = hover.Hover(W, ev.append, dict(language='en', ee2_dir=''), lambda *_: None); h.reader = type('R', (), dict(title=lambda s, i, t: dict(it, mods=[]), body=lambda s, i, t, q: (q.update(it), q)[1]))(); h.stats, h.table = stats.StatIndex(json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read()), 'en'), dict(uniques={}); h.panels.dialog = lambda *a: True
        with mock.patch.object(hover.win, 'rect', lambda w: (0, 0, 1920, 1080)): h.look(1, (900, 560)); self.assertEqual(ev[-1]['keep'], keep); h._gone(); n = len(ev); W.pick = (*W.pick[:3], False, (0, 0)); self.assertFalse(h.look(1, (900, 560))); W.pick = None; h.look(1, (900, 560)); self.assertEqual(len(ev), n)


class FollowTest(unittest.TestCase):
    """Prices stay glued to labels that move."""
    @staticmethod
    def word(t, w=160, h=34):
        im = np.full((h, w, 3), 8, np.uint8); cv2.rectangle(im, (0, 0), (w - 1, h - 1), (130, 175, 220), 1); cv2.putText(im, t, (8, 23), cv2.FONT_HERSHEY_SIMPLEX, .55, (130, 175, 220), 1, cv2.LINE_AA); return im

    def play(self, labels, way, hide=lambda i, k: False, steps=60, dt=1 / 45):
        """labels: [(text, x, y)]; way(i) -> how far everything has moved in picture i. -> (follower, [(picture, shot, true positions)])"""
        import follow
        bg = cv2.GaussianBlur(np.random.default_rng(3).integers(0, 90, (700, 1200, 3), np.uint8), (9, 9), 0); clock = [100.]; pics = []
        for i in range(steps):
            im = np.roll(bg, tuple(int(v) for v in way(i)[::-1]), (0, 1)); at = [(round(x + way(i)[0]), round(y + way(i)[1])) for _, x, y in labels]
            for k, (t, _, _) in enumerate(labels):
                if not hide(i, k): x, y = at[k]; w = self.word(t); im[y:y + w.shape[0], x:x + w.shape[1]] = w
            pics.append((im, at))
        class Cam:
            i = 0
            def grab(c, hwnd, r, box, since, wait): x0, y0, x1, y1 = box; return pics[c.i][0][y0:y1, x0:x1], 100 + c.i * dt
        cam = Cam(); f = follow.Follower(cam, self.fail); view = (1, (0, 0, 1200, 700)); out = []; f.offer(view, pics[0][0], 100., [dict(name=t, n=1, x=pics[0][1][k][0], y=pics[0][1][k][1], w=160, h=34) for k, (t, _, _) in enumerate(labels)])
        with mock.patch.object(follow.time, 'perf_counter', lambda: clock[0]):
            for i in range(1, steps): cam.i = i; clock[0] = 100 + i * dt + .01; f.step(); out.append((i, f.shot, pics[i][1]))
        return f, out

    def test_walking(self):
        import follow
        way = lambda i: (min(i, 40) * 9., -min(i, 40) * 5.); f, out = self.play([('Orb of Chance', 200, 400), ('Orb of Chance', 200, 436), ('Regal Orb', 420, 380)], way)          # two equal labels, one below the other
        for i, shot, at in out: self.assertEqual([(round(q[2]), round(q[3])) for q in shot], at, i)
        i, shot, _ = out[20]; now = 100 + i / 45 + .03; x, y = follow.place(shot[0], now); d = (.03 + follow.LEAD) * 45; self.assertAlmostEqual(x, shot[0][2] + 9 * d, delta=1); self.assertAlmostEqual(y, shot[0][3] - 5 * d, delta=1)
        self.assertEqual(follow.place(out[-1][1][0], 200)[0], out[-1][1][0][2])                                # standing still: nothing drifts away
        self.assertEqual(follow.place(shot[0], now + 9), follow.place(shot[0], now + 5))                       # and no price flies off when the pictures stop

    def test_picked_up_and_hidden(self):
        way = lambda i: (i * 6., 0.); f, out = self.play([('Orb of Chance', 200, 400), ('Regal Orb', 420, 380)], way, lambda i, k: k == 0 and i >= 20 or k == 1 and i == 30)
        self.assertEqual([len(s) for _, s, _ in out][16:26], [2, 2, 2, 1, 1, 1, 1, 1, 1, 1]); self.assertEqual([q.what[0] for q in f.tracks], ['Regal Orb']); self.assertEqual([round(q[2]) for q in out[-1][1]], [out[-1][2][1][0]])

    def test_late_reading(self):
        """A label that was read from an older picture is found where it is now, and is not added twice."""
        import follow
        way = lambda i: (i * 8., 0.); f, out = self.play([('Orb of Chance', 200, 400), ('Regal Orb', 420, 380)], way, steps=30); im = np.full((700, 1200, 3), 40, np.uint8); w = self.word('Exalted Orb'); im[500:534, 300:460] = w; t = 100 + 24 / 45
        f.offer(f.view, im, t, [dict(name='Exalted Orb', n=2, x=300, y=500, w=160, h=34), dict(name='Orb of Chance', n=1, x=200 + 24 * 8, y=400, w=160, h=34)]); self.assertEqual(len(f.tracks), 3); self.assertAlmostEqual(f.tracks[2].guess[0], 300 + 5 * 8, delta=1)

    def test_only_a_part_was_seen(self):
        """A label that comes out from under something else gets the price of what it says now. The same width with another reading changes nothing."""
        import follow
        im = np.full((700, 1200, 3), 40, np.uint8); im[500:534, 300:460] = self.word('Chaos Orb 4x'); f = follow.Follower(None, self.fail); at = dict(x=300, y=500, h=34)
        f.offer(1, im, 1., [dict(at, name='Chaos Orb', n=1, w=100)]); self.assertEqual([q[4:] for q in f.known(1.)], [('Chaos Orb', 1)]); f.offer(1, im, 1.1, [dict(at, name='Regal Orb', n=1, w=100)]); self.assertEqual([q[4:] for q in f.known(1.)], [('Chaos Orb', 1)])
        for _ in range(3): f.offer(1, im, 1.2, [dict(at, name='Chaos Orb', n=4, w=160)])
        self.assertEqual([q[2:] for q in f.known(1.2)], [(160, 34, 'Chaos Orb', 4)])

    def test_numbers_are_read_three_times(self):
        import follow
        q = follow.Track('Uncut Skill Gem (Level 8)', 1, 0, 0, 0, np.zeros((34, 160), np.uint8), None); self.assertFalse(q.settled()); q.votes['Uncut Skill Gem (Level 9)', 1] += 2; self.assertTrue(q.settled()); self.assertEqual(q.what[0], 'Uncut Skill Gem (Level 9)')
        self.assertTrue(follow.Track('Regal Orb', 1, 0, 0, 0, np.zeros((34, 160), np.uint8), None).settled()); self.assertFalse(follow.Track('Regal Orb', 2, 0, 0, 0, np.zeros((34, 160), np.uint8), None).settled())


class GroundTest(unittest.TestCase):
    def ground(self, words):
        """words: what the reader says, one answer after the other."""
        import ground
        class Reader:
            asked = 0
            def read(s, imgs, batch=8): s.asked += len(imgs); return [(words.pop(0), .9) for _ in imgs]
        names_ = {k: k for k in ('Orb of Chance', 'Uncut Skill Gem (Level 8)', 'Uncut Skill Gem (Level 9)')}; r = Reader(); return ground.Ground(r, names.NameIndex(names_, names_)), r

    def scene(self, text):
        im = np.full((200, 500, 3), 60, np.uint8); im[80:114, 100:320] = FollowTest.word(text, 220); return im

    def test_every_label_style_is_found(self):
        """Dark or bright, with and without a border, text up to 4 pixels from the edge, at every pixel position, and behind a health bar."""
        import ground
        bg = cv2.GaussianBlur(np.random.default_rng(5).integers(0, 160, (160, 400, 3), np.uint8), (7, 7), 0); (tw, _), _ = cv2.getTextSize('Omen of the Hunt', cv2.FONT_HERSHEY_SIMPLEX, .6, 1)
        for fill, edge, ink in (((90, 105, 245), (0, 0, 0), (0, 0, 0)), ((100, 180, 240), (0, 0, 0), (0, 0, 0)), ((8, 8, 8), (130, 175, 220), (130, 175, 220)), ((205, 197, 0), (255, 255, 0), (28, 28, 28)), ((79, 165, 255), (79, 165, 255), (0, 0, 255)), ((70, 0, 30), None, (230, 120, 120))):
            for dx in range(4):
                for bar in (False, True):
                    im = bg.copy(); x, y, w, h = 80 + dx, 60, tw + 8, 34; im[y:y + h, x:x + w] = fill; cv2.putText(im, 'Omen of the Hunt', (x + 4, y + 23), cv2.FONT_HERSHEY_SIMPLEX, .6, ink, 1, cv2.LINE_AA)
                    if edge: cv2.rectangle(im, (x, y), (x + w - 1, y + h - 1), edge, 1)
                    if bar: im[y + 14:y + 24, x + 60:x + 120] = (40, 140, 30)
                    b = ground.find_boxes(im); self.assertEqual(len(b), 1, (fill, dx, bar, b)); self.assertTrue(np.abs(np.array(b[0]) - (x, y, w, h)).max() <= 3, (fill, dx, bar, b))

    def test_unreadable_is_tried_again(self):
        g, r = self.ground(['Orb xx', 'Orb of Chance']); im = self.scene('Orb of Chance'); self.assertEqual(g.read(im, now=0), []); n = r.asked; self.assertEqual(g.read(im, now=.1), []); self.assertEqual(r.asked, n)          # not at once
        self.assertEqual([i['name'] for i in g.read(im, now=1)], ['Orb of Chance']); n = r.asked; self.assertEqual([i['name'] for i in g.read(im, now=1.1)], ['Orb of Chance']); self.assertEqual(r.asked, n)                            # known now

    def test_levels_are_not_mixed_up(self):
        g, r = self.ground(['Uncut Skill Gem (Level 8)', 'Uncut Skill Gem (Level 9)', 'x']); self.assertEqual(g.read(self.scene('Uncut Gem (Lv 8)'), now=0)[0]['name'], 'Uncut Skill Gem (Level 8)')
        b = g.read(self.scene('Uncut Gem (Lv 9)'), now=.1); self.assertEqual(b[0]['name'], 'Uncut Skill Gem (Level 9)')                      # looks the same to the memory of labels
        n = r.asked; b = b[0]; self.assertEqual(g.read(self.scene('Uncut Gem (Lv 9)'), now=.2, sure=[(b['x'], b['y'], b['w'], b['h'], b['name'], 1)])[0]['name'], b['name']); self.assertEqual(r.asked, n)          # followed: no reading


    def test_two_labels_alike(self):
        """Both looked like the same old label, which can only be replaced once."""
        g, r = self.ground(['Uncut Skill Gem (Level 8)'] + ['Uncut Skill Gem (Level 9)'] * 2); g.read(self.scene('Uncut Gem (Lv 8)'), now=0); g._digits = lambda k: True; r.read = lambda imgs, batch=8: [('Orb of nothing', .3) for _ in imgs]
        im = self.scene('Uncut Gem (Lv 8)'); im = np.vstack([im, im]); g.read(im, now=9); self.assertEqual(len(g.known), 2)


    def test_uniques_by_their_colour(self):
        """Orange text, border or background, and red on white: an unidentified unique. Its label carries only the name of the base."""
        import ground
        from types import SimpleNamespace as NS
        def label(fill, ink): im = np.full((36, 130, 3), fill, np.uint8); cv2.putText(im, 'Heavy Belt', (6, 24), cv2.FONT_HERSHEY_SIMPLEX, .6, ink, 1, cv2.LINE_AA); return im
        O = (37, 96, 188)
        for fill, ink, want in (((13, 13, 53), O, True), ((0, 0, 0), (37, 96, 175), True), (O, (0, 0, 0), True), (O, (255, 255, 255), True), ((255, 255, 255), (0, 0, 255), True), ((0, 0, 0), (119, 255, 255), False), ((0, 0, 0), (255, 136, 136), False), ((0, 0, 0), (200, 200, 200), False), ((255, 255, 255), (0, 0, 0), False), ((0, 0, 0), (130, 175, 220), False)): self.assertEqual(ground.unique(label(fill, ink)), want, (fill, ink))
        p = prices.Prices('T ' + self.id(), lambda m: None); u = lambda n, b, v: dict(kind='u', name=n, base=b, value=v, n=50, mods={}); p._use(dict(items=[u('Headhunter', 'Heavy Belt', 300.), u('Waistgate', 'Heavy Belt', .003), u('Candlemaker', 'Sombre Gloves', .1), dict(kind='x', name='Chaos Orb', value=.04)], rates={}, time=1))
        w = worker.Worker(dict(refresh_minutes=15), None, lambda m: None); w.prices = p; w.uniques = {'Heavy Belt': ['Headhunter', 'Headhunterr', 'New One', 'INCOMPLETE'], 'Sombre Gloves': ['Candlemaker'], 'Silk Robe': ['Temporalis']}
        im = np.zeros((300, 800, 3), np.uint8); im[100:136, 200:330] = label((13, 13, 53), O); b = dict(name='Heavy Belt', n=1, x=200, y=100, w=130, h=36); self.assertEqual(w._label(im, b)['name'], '?Heavy Belt'); self.assertEqual(w._label(im, dict(b, name='?Heavy Belt'))['name'], '?Heavy Belt')
        im[100:136, 200:630] = (13, 13, 53); im[100:136, 350:480] = label((13, 13, 53), O); self.assertIsNone(w._label(im, dict(b, w=430)))                     # the title of a description
        self.assertIsNone(w._label(np.zeros_like(im), b)); self.assertEqual(w._label(im, dict(b, name='Chaos Orb'))['name'], 'Chaos Orb'); self.assertIsNone(w._label(im, dict(b, name='Sapphire')))
        self.assertEqual([w.tag(n) for n in ('?Heavy Belt', '?Sombre Gloves', '?Silk Robe', 'Chaos Orb', 'x')], [(300., True, .003), (.1, True, None), None, (.04, False, None), None]); self.assertEqual([n for n, _ in p.maybe('Heavy Belt', w.uniques['Heavy Belt'])], ['Headhunter', 'Waistgate', 'New One'])

    def test_name_with_quality(self):
        g, r = self.ground(['Superior Orb of Chance']); self.assertEqual(g.read(self.scene('Superior Orb'), now=0)[0]['name'], 'Orb of Chance')


class UpdateTest(unittest.TestCase):
    """A new version is only ever put in when it comes from the releases of this project and is the file GitHub names."""
    FILE = b'installer' * 20000

    def setUp(self):
        self.dir = tempfile.mkdtemp(); self.lines = []; self.started = []; self.asked = []; self.body = self.FILE; self.stop = threading.Event(); D = os.path.join(self.dir, 'update')
        for k, v in dict(DIR=D, STATE=os.path.join(D, 'state.json'), VERSION='1.10.0', _open=self.open).items(): q = mock.patch.object(update, k, v); q.start(); self.addCleanup(q.stop)
        q = mock.patch.object(update.subprocess, 'Popen', lambda a, **k: self.started.append((a, k))); q.start(); self.addCleanup(q.stop); self.addCleanup(shutil.rmtree, self.dir, True)

    def open(self, url): self.asked.append(url); return io.BytesIO(json.dumps(self.api).encode() if url == update.API else self.body)

    def release(self, v='1.11.0', **k):
        a = dict(name=f'EE2-Price-Overlay-Setup-{v}.exe', size=len(self.FILE), digest='sha256:' + hashlib.sha256(self.FILE).hexdigest(), browser_download_url=f'{update.FILES}v{v}/EE2-Price-Overlay-Setup-{v}.exe'); a.update(k)
        self.api = dict(tag_name='v' + v, assets=[dict(name='SHA256.txt'), a]); return update.latest()

    def new(self): u = update.Updater(self.lines.append); return u, u.start()

    def test_whole_way(self):
        r = self.release(); u, w = self.new(); self.assertEqual((r['version'], w), ('v1.11.0', '')); self.assertTrue(u.fetch(r, self.stop)); self.assertEqual(u.ready, 'v1.11.0'); self.assertEqual(self.new()[1], 'ready')          # also after a restart
        self.assertTrue(u.fetch(r, self.stop)); self.assertEqual(len(self.asked), 2); u.tidy(); self.assertTrue(os.path.exists(update.STATE)); self.assertTrue(u.install('th')); a, k = self.started[0]
        self.assertEqual(open(a[0], 'rb').read(), self.FILE); self.assertTrue({'/SILENT', '/RELAUNCH=1', '/LANG=th', '/MERGETASKS=!desktopicon,!autostart', f'/DIR={update.HOME}'} <= set(a)); self.assertFalse(any(x.startswith('_PYI') for x in k['env']))
        with mock.patch.object(update, 'VERSION', '1.11.0'): u, w = self.new(); self.assertEqual(w, 'done'); u.tidy(); self.assertFalse(os.path.exists(update.DIR)); self.assertEqual(self.new()[1], '')

    def test_not_ours(self):
        """Another address, another checksum, another size: nothing is started."""
        for k in (dict(browser_download_url='https://example.com/EE2-Price-Overlay-Setup-1.11.0.exe'), dict(digest=None), dict(digest='md5:' + 'a' * 32), dict(size=0), dict(name='other.exe'), dict(browser_download_url=update.FILES.replace('https', 'http') + 'v1.11.0/x.exe')):
            r = self.release(**k); self.assertEqual((r['version'], r['url']), ('v1.11.0', ''), k); self.assertFalse(self.new()[0].fetch(r, self.stop))
        for body in (self.FILE[:-1], self.FILE + b'x', b'X' + self.FILE[1:], b''): self.body = body; u = self.new()[0]; self.assertFalse(u.fetch(self.release(), self.stop)); self.assertIsNone(u.ready); self.assertFalse(u.install()); self.assertFalse(os.path.exists(update.DIR))
        self.body = self.FILE; u = self.new()[0]; u.fetch(self.release(), self.stop); open(u._file(), 'ab').write(b'x'); self.assertFalse(u.install()); self.assertEqual((self.started, self.new()[1]), ([], ''))          # changed after it was loaded

    def test_gives_up(self):
        """An installer that does not help is tried twice, then never again; the next version gets a new chance."""
        u = self.new()[0]; r = self.release(); u.fetch(r, self.stop); self.assertTrue(u.install()); u, w = self.new(); self.assertEqual(w, 'ready'); self.assertTrue(u.install()); u, w = self.new(); self.assertEqual(w, ''); self.assertFalse(u.fetch(r, self.stop)); self.assertEqual(len(self.started), 2); self.assertTrue(u.fetch(self.release('1.11.1'), self.stop))
        def no(*a, **k): raise PermissionError('Access is denied')
        with mock.patch.object(update.subprocess, 'Popen', no): self.assertFalse(u.install()); n = len(self.asked); self.assertTrue(u.fetch(self.release('1.11.1'), self.stop)); self.assertEqual(len(self.asked), n + 1); self.assertFalse(u.install()); self.assertFalse(u.fetch(self.release('1.11.1'), self.stop))          # blocked: not loaded again

    def test_interrupted(self):
        """Ended while loading, a damaged note, no network."""
        self.stop.set(); u = self.new()[0]; self.assertFalse(u.fetch(self.release(), self.stop)); self.assertEqual(self.new()[1], ''); u = self.new()[0]; u.tidy(); self.assertFalse(os.path.exists(update.DIR))
        for bad in ('{', '[]', '{"version": 3}', '{"version": "9", "name": "x", "sha": "y", "tries": "z"}', '{"version": "9", "name": "../../x", "sha": "y"}'): os.makedirs(update.DIR, exist_ok=True); pathlib.Path(update.STATE).write_text(bad); self.assertEqual(self.new()[1], '', bad)
        for api in ({}, [], dict(tag_name='v2'), None): self.api = api; r = update.latest(); self.assertTrue(r is None or r['url'] == '')
        self.assertFalse(update.installed())          # a copy that runs from the source


class RecipeTest(unittest.TestCase):
    TEXT = ['3x Orb of Alchemy', '1x Swift Alloy', '2x Exalted Orb', '12x Regal Orb']

    def scene(self, rows, x=214, y=300, step=47):
        """Strips of paper on a dark page, with something like runes on the left and the text at the right end."""
        im = np.full((1080, 1920, 3), (60, 80, 88), np.uint8); im[y - 60:y + 420, x - 30:x + 540] = (84, 108, 118)
        for k, t in enumerate(rows):
            a = y + k * step; im[a - 4:a + 42, x - 4:x + 497] = (52, 72, 80); im[a:a + 38, x:x + 493] = (166, 183, 190)
            for c in range(3): cv2.rectangle(im, (x + 7 + 41 * c, a + 3), (x + 39 + 41 * c, a + 34), (40, 60, 120), 1); cv2.circle(im, (x + 23 + 41 * c, a + 18), 9, (30, 30, 30), 2)
            w = cv2.getTextSize(t, cv2.FONT_HERSHEY_DUPLEX, .72, 1)[0][0]; cv2.putText(im, t, (x + 484 - w, a + 26), cv2.FONT_HERSHEY_DUPLEX, .72, (15, 18, 20), 1, cv2.LINE_AA)
        return im

    def test_read(self):
        """All rows at once, wherever the window is; the second look knows them without reading."""
        from ocr import Ocr
        ix = names.NameIndex({}, ['Orb of Alchemy', 'Swift Alloy', 'Exalted Orb', 'Regal Orb']); o = Ocr(); want = [(3, 'Orb of Alchemy'), (1, 'Swift Alloy'), (2, 'Exalted Orb'), (12, 'Regal Orb')]
        for x, y in ((74, 200), (713, 301)):
            r = recipes.Recipes(o); got, at = r.read(self.scene(self.TEXT, x, y), ix); self.assertEqual([(i['n'], i['name']) for i in got], want, r.fresh); self.assertTrue(all(abs(i['x'] + i['w'] - x - 493) < 5 and abs(i['y'] - y - 47 * k) < 3 for k, i in enumerate(got))); self.assertTrue(at[0] < x and at[1] < y and at[0] + at[2] > x + 480 and at[1] + at[3] > y + 170)
            r.ocr = None; self.assertEqual([(i['n'], i['name']) for i in r.read(self.scene(self.TEXT[::-1], x, y), ix)[0]], want[::-1])          # moved to other places: known all the same

    def tall(self, text, x, y, line, runes=6):
        """The scene with a row of two strips above the others: runes in the upper one, the text in the lower one."""
        im = self.scene(self.TEXT, x, y); a = y - 82; im[a - 4:a + 78, x - 4:x + 497] = (52, 72, 80); im[a:a + 73, x:x + 493] = (166, 183, 190); im[a + 39, x:x + 493] = line
        for c in range(runes): cv2.rectangle(im, (x + 7 + 41 * c, a + 3), (x + 39 + 41 * c, a + 34), (40, 60, 120), 1); cv2.circle(im, (x + 23 + 41 * c, a + 18), 9, (30, 30, 30), 2)
        w = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, .72, 1)[0][0]; cv2.putText(im, text, (x + 484 - w, a + 62), cv2.FONT_HERSHEY_DUPLEX, .72, (15, 18, 20), 1, cv2.LINE_AA); return im

    def test_two_lines(self):
        """Six runes and more: the text is on a line of its own below them, and the price stands beside it. The runes are not read."""
        from ocr import Ocr
        ix = names.NameIndex({}, ['Orb of Annulment', 'Orb of Alchemy', 'Swift Alloy', 'Exalted Orb', 'Regal Orb']); o = Ocr()
        for line, runes in (((108, 129, 141), 6), ((150, 170, 178), 6), ((108, 129, 141), 11)):                                       # the line between them can be seen, or hardly
            r = recipes.Recipes(o); got, at = r.read(self.tall('1x Orb of Annulment', 74, 300, line, runes), ix); self.assertEqual([(i['n'], i['name']) for i in got], [(1, 'Orb of Annulment'), (3, 'Orb of Alchemy'), (1, 'Swift Alloy'), (2, 'Exalted Orb'), (12, 'Regal Orb')], r.fresh)
            self.assertTrue(255 < got[0]['y'] < 262 and 30 <= got[0]['h'] <= 36 and at[1] < 218, (got[0], at)); self.assertEqual(len(r.fresh), 5)

    def test_first_row(self):
        """The frame above the first row is nearly as bright as the lower ends of the strips, which get darker downwards, on a dark screen and on a bright one."""
        im = self.scene(self.TEXT, 74, 300).astype(np.float32); x, a = 74, 218; im[a - 4:a + 78, x - 4:x + 497] = (52, 72, 80); im[a - 4:a, x - 4:x + 497] = (117, 126, 130); im[a:a + 39, x:x + 493] = (166, 183, 190); im[a + 39, x:x + 493] = (112, 127, 135); im[a + 40:a + 73, x:x + 493] = (172, 192, 199)
        for y in (a, *range(300, 480, 47)): im[y:y + 38, x:x + 493] *= np.linspace(1, .81, 38)[:, None, None]
        for f in (.9, .95, 1, 1.05, 1.1, 1.15, 1.2): self.assertEqual([t[2:] for t in recipes.strips(np.clip(im * f, 0, 255).astype(np.uint8))], [(218, 257), (258, 291), (300, 338), (347, 385), (394, 432), (441, 479)], f)

    def test_nothing(self):
        r = recipes.Recipes(None); self.assertEqual(r.read(np.full((1080, 1920, 3), 200, np.uint8), None), ([], None)); self.assertEqual(r.read(np.zeros((1080, 1920, 3), np.uint8), None), ([], None))

    def test_unsure(self):
        """A count that is read in two ways is worth nothing, unless the number alone settles it. What cannot be read is left alone after three looks."""
        said = []; index = type('I', (), dict(find=lambda self, t: 'Regal Orb' if 'Regal' in t else None))(); im = self.scene(['3x Regal Orb'])
        def reader(a, b, n): return type('O', (), dict(read=lambda self, p, batch=8, digits=False: said.append(digits) or [(n if digits else a if len([q for q in said if not q]) % 2 else b, .9)]))()
        for a, b, n, want in (('3x Regal Orb', 'Xx Regal Orb', '3x', [3]), ('3x Regal Orb', '2x Regal Orb', '3x', [3]), ('3x Regal Orb', '2x Regal Orb', '8x', []), ('3x Regal Orb', '3x Regal Orb', '', [3])): del said[:]; self.assertEqual([i['n'] for i in recipes.Recipes(reader(a, b, n)).read(im, index)[0]], want, (a, b, n))
        del said[:]; r = recipes.Recipes(reader('abc', 'abc', '')); [r.read(im, index) for _ in range(6)]; self.assertEqual(len(said), 6)

    def test_count(self):
        for t, want in (('3x Regal Orb', ({3}, True)), ('12x Regal Orb', ({12}, True)), ('IXx Regal Orb', ({1}, False)), ('I1x RegalOrb', ({1, 11}, False)), ('1% Regal Orb', ({1}, True)), ('] 1x Regal Orb', ({1}, True)), ('|K1x Regal Orb', ({1}, False)), ('Regal Orb', None), ('5 Regal Orb', None)):
            c = recipes.count(t); self.assertEqual(c and c[:2], want, t)
        index = type('I', (), dict(find=lambda self, t: 'Regal Orb' if 'Regal' in t else None))(); im = self.scene(['1x Regal Orb']); none = lambda self, ink: set()
        for says, want in ((['IXx Regal Orb', 'I1x RegalOrb'], [1]), (['1x Regal Orb', 'I1x Regal Orb'], [1]), (['11x Regal Orb', 'I1x Regal Orb'], [11]), (['I1x Regal Orb', 'I1x Regal Orb'], []), (['Regal Orb', 'Regal Orb', 'x Regal Orb', '1x Regal Orb', '1x Regal Orb'], [1])):
            q = iter(says + ['?'] * 9); o = type('O', (), dict(read=lambda self, p, batch=8, digits=False: [(next(q), .9)]))()
            with mock.patch.object(recipes.Recipes, '_count', none): a = recipes.Recipes(o); [a.read(im, index) for _ in range(3)]; self.assertEqual([i['n'] for i in a.read(im, index)[0]], want, says)          # looked at again in other sizes

    def test_kept(self):
        """What has been read is there at once after a restart; another language or a broken file starts from nothing."""
        from ocr import Ocr
        ix = names.NameIndex({}, ['Orb of Alchemy', 'Swift Alloy', 'Exalted Orb', 'Regal Orb']); f = os.path.join(HOME, 'rows.npz'); a = recipes.Recipes(Ocr(), f, 'th'); im = self.scene(self.TEXT); got = a.read(im, ix); a.save(); self.assertEqual(len(got[0]), 4)
        self.assertEqual(recipes.Recipes(None, f, 'th').read(im, ix), got); self.assertEqual(recipes.Recipes(None, f, 'en').known, {}); pathlib.Path(f).write_bytes(b'broken'); b = recipes.Recipes(None, f, 'th'); self.assertEqual(b.known, {}); self.assertIn('not used', b.fresh[0]); os.remove(f)

    def test_marks(self):
        """Dark marks above the letters are not the end of the paper, else 'Chaos Orb' would be left of 'Chaos Orb + something'."""
        im = self.scene(self.TEXT)
        for k in range(4): a = 300 + 47 * k; im[a + 4:a + 9, 214 + 440:214 + 452] = (15, 18, 20)
        self.assertEqual([t[1] for t in recipes.strips(im)], [t[1] for t in recipes.strips(self.scene(self.TEXT))])

    def test_worker(self):
        """The prices stand at the strips, and these are not read as labels on the ground."""
        w = HoverTest().worker(); w.scan.panels = panels.Panels(); w.cfg.update(show_ground=True, show_session=False, show_inventory=True, show_stash=True); masks = []; w.follow = type('F', (), dict(known=lambda s, t: [], offer=lambda s, v, r, t, l: masks.append(l), clear=lambda s: None))(); w.uniques = {}
        w.prices = type('P', (), dict(by_name={'Regal Orb': dict(value=1., kind='x')}, on_base={}))(); w.ground = type('G', (), dict(read=lambda s, im, mask=None, sure=(): masks.append(mask) or [], fresh=[], index=None))(); w.bounty = type('B', (), dict(fresh=[], read=lambda s, im, ix: []))(); w.recipes = type('R', (), dict(fresh=[], read=lambda s, im, ix: ([dict(name=n, n=2, x=500, y=300, w=90, h=38) for n in ('Regal Orb', 'Mirror')], (190, 294, 512, 50))))()
        st = w.look(np.zeros((1080, 1920, 3), np.uint8), (5, 5)); self.assertEqual([i['name'] for i in st['ground']], ['Regal Orb']); self.assertEqual((masks[0][270, 400], masks[0][100, 400], len(masks[1])), (0, 1, 1))


class BountyTest(unittest.TestCase):
    NAMES = ['Chaos Orb', 'Greater Chaos Orb', 'Divine Orb', 'Omen of Amelioration']

    def label(self, im, x, y, name, after='', before='', words='Foretold Bounty', ink=(255, 170, 170)):
        """-> the right edge. A black label with the words, a picture and the name; the words and the name are underlined."""
        def text(t, x, line=True):
            w = cv2.getTextSize(t, cv2.FONT_HERSHEY_SIMPLEX, .42, 1)[0][0]; cv2.putText(im, t, (x, y + 16), cv2.FONT_HERSHEY_SIMPLEX, .42, ink, 1, cv2.LINE_AA)
            if line: im[y + 20, x:x + w] = (180, 143, 143); im[y + 21, x:x + w] = (30, 5, 5)
            return x + w
        size = lambda t: cv2.getTextSize(t, cv2.FONT_HERSHEY_SIMPLEX, .42, 1)[0][0] if t else 0; e = x + 3 + size(words) + 28 + size(name) + (size(before) + 6 if before else 0) + (size(after) + 5 if after else 0) + 4
        im[y:y + 26, x:e] = (10, 4, 3); a = text(words, x + 3); cv2.putText(im, ':', (a, y + 16), cv2.FONT_HERSHEY_SIMPLEX, .42, ink, 1, cv2.LINE_AA); a += 6
        if before: a = text(before, a, False) + 6
        cv2.circle(im, (a + 10, y + 12), 9, (90, 150, 170), -1); a = text(name, a + 22)
        if after: text(after, a + 5, False)
        return e

    def scene(self, *labels, back=60):
        im = np.full((1080, 1920, 3), back, np.uint8); im[...] = np.random.default_rng(3).integers(back // 2, back + 1, (1080, 1920, 1)); self.right = [self.label(im, *q[:3], **q[3]) for q in labels]; return im

    def setUp(self): self.ix = names.NameIndex({}, self.NAMES)

    def test_read(self):
        """The count behind the name, in front of the picture, or none; on dark and bright scenery. Known at the second look and after a restart, without reading."""
        from ocr import Ocr
        o = Ocr(); f = os.path.join(HOME, 'bounty.npz'); want = [('Chaos Orb', 4), ('Chaos Orb', 8), ('Divine Orb', 2), ('Omen of Amelioration', 1)]; at = (620, 490, 'Chaos Orb', dict(after='4 x')), (840, 260, 'Chaos Orb', dict(after='8 x')), (300, 700, 'Divine Orb', dict(before='2')), (760, 560, 'Omen of Amelioration', {})
        for back in (12, 60, 220):
            b = bounty.Bounties(o); im = self.scene(*at, back=back); [b.read(im, self.ix) for _ in range(2)]; got = b.read(im, self.ix); self.assertEqual(sorted((i['name'], i['n']) for i in got), want, (back, b.fresh))
            for i in got: q = min(range(4), key=lambda k: abs(at[k][1] - i['y'])); self.assertTrue(abs(i['x'] - at[q][0]) < 4 and abs(i['y'] - at[q][1]) < 3 and abs(i['x'] + i['w'] - self.right[q]) < 6 and i['h'] == 26, (i, at[q], self.right[q]))
        b = bounty.Bounties(o, f, 'th'); im = self.scene(*at); [b.read(im, self.ix) for _ in range(3)]; b.save(); moved = self.scene(*((x + 31, y + 17, n, k) for x, y, n, k in at)); self.assertEqual(sorted((i['name'], i['n']) for i in bounty.Bounties(None, f, 'th').read(moved, self.ix)), want); os.remove(f)

    def test_others(self):
        """No other pair of underlined words, no plain picture, and nothing whose end cannot be seen: it could be the beginning of a longer name."""
        said = []; o = type('O', (), dict(read=lambda s, p, n=8, d=False: said.append(len(p)) or [('Ritual Altars', .9)] * len(p)))(); r = lambda *l: bounty.Bounties(o).read(self.scene(*l), self.ix)
        for im in (np.zeros((1080, 1920, 3), np.uint8), np.full((1080, 1920, 3), 200, np.uint8), np.random.default_rng(1).integers(0, 255, (1080, 1920, 3), np.uint8)): self.assertEqual(bounty.Bounties(None).read(im, self.ix), [])
        self.assertEqual(r((500, 300, 'Chaos Orb', dict(after='4 x', words='Foretold Change'))), []); self.assertEqual(said, [1, 1]);          # its name and count are not even read
        self.assertEqual(len(bounty.labels(self.scene((500, 300, 'Chaos Orb', {}))))  , 1)
        e = self.right[0]; self.assertEqual(bounty.labels(self.scene((1920 - (e - 500) + 2, 300, 'Chaos Orb', {}))), [])          # goes on beyond the picture
        L = bounty.labels(self.scene((500, 300, 'Greater Chaos Orb', dict(after='4 x')), (660, 310, 'Divine Orb', {}))); self.assertEqual([q[0] for q in L], [330])          # the second lies over the first

    def test_unsure(self):
        """A count needs two readings that agree, else there is no price: that of one piece would be wrong."""
        im = self.scene((500, 300, 'Chaos Orb', dict(after='4 x')))
        def got(a, b, n):
            def read(s, p, batch=8, digits=False):
                if digits: return [(n, .9)] * len(p)
                s.k = getattr(s, 'k', 0) + 1; return [('Foretold Bounty' if q.shape[1] > 100 else 'Chaos Orb' if q.shape[1] > 60 else a if s.k % 2 else b, .9) for q in p]
            return [i['n'] for i in bounty.Bounties(type('O', (), dict(read=read))()).read(im, self.ix)]
        for a, b, n, want in (('4 x', '4 x', '4', [4]), ('4 x', 'A x', '4', [4]), ('4 x', '4 x', '1', [4]), ('4 x', '1 x', '7', []), ('4 x', 'x', '', []), ('x', 'x', '', [])): self.assertEqual(got(a, b, n), want, (a, b, n))

    def test_names(self):
        """Every omen has the other name of the Thai bounty texts too, and both words for left and right are kept apart."""
        ix = names.NameIndex(names.BOUNTY, set(names.BOUNTY.values())); self.assertEqual(len(set(names.BOUNTY.values())), 14)
        for k, v in names.BOUNTY.items(): self.assertEqual(ix.find(k), v)

    def test_worker(self):
        """The price of the whole stack beside the label, which is not read as a label on the ground as well."""
        w = HoverTest().worker(); w.scan.panels = panels.Panels(); w.cfg.update(show_ground=True, show_session=False, show_inventory=True, show_stash=True); seen = []; w.follow = type('F', (), dict(known=lambda s, t: [], offer=lambda s, v, r, t, l: seen.append(l), clear=lambda s: None))(); w.uniques = {}
        w.prices = type('P', (), dict(by_name={'Chaos Orb': dict(value=1., kind='x')}, on_base={}))(); w.ground = type('G', (), dict(read=lambda s, im, mask=None, sure=(): seen.append(mask) or [], fresh=[], index=None))(); w.recipes = type('R', (), dict(fresh=[], read=lambda s, im, ix: ([], None)))()
        w.bounty = type('B', (), dict(fresh=[], read=lambda s, im, ix: [dict(name=n, n=4, x=500, y=y, w=190, h=26) for n, y in (('Chaos Orb', 300), ('Mirror', 400))]))(); st = w.look(np.zeros((1080, 1920, 3), np.uint8), (5, 5))
        self.assertEqual([(i['name'], i['n']) for i in st['ground']], [('Chaos Orb', 4)]); self.assertEqual((seen[0][270, 600], seen[0][370, 600], seen[0][330, 600], [i['n'] for i in seen[1]]), (0, 0, 1, [4]))


class BookTest(unittest.TestCase):
    """New prices are prepared on the side. Until they are ready the old ones are used, and labels that are known stay known."""
    def test_swap(self):
        go, made, w = threading.Event(), [], HoverTest().worker(); w.names, w.icon_names, w.uniques, w.tip = {}, {}, {}, False; w.ocr = None; w.scan = type('S', (), dict(book=None))(); w.store = type('S', (), dict(note=lambda s, f: None))(); w.cfg['language'] = 'th'
        class P:
            version, by_name = 1, {'Regal Orb': dict(value=1., kind='x')}
            def decoys(self, i): return []
        def book(p, d):
            if made: go.wait(5)
            made.append(1); return type('B', (), dict(one=type('K', (), dict(K=len(made)))))()
        p = w.prices = P(); w.book_version, w.making, w.made = -1, None, None
        with mock.patch.object(worker, 'Book', book), mock.patch.object(worker, 'Recipes', lambda *a: 'r'), mock.patch.object(worker, 'Exchange', lambda *a: 'x'):
            w._book(); a = w.scan.book; self.assertEqual((w.book_version, a.one.K), (1, 1)); w.ground.known = [[0, 9, 'Regal Orb', 1, 0, 0.], [0, 9, None, 1, 0, 0.]]; g = w.ground
            p.version = 2; t = time.monotonic(); [w._book() for _ in range(5)]; self.assertLess(time.monotonic() - t, .5); self.assertIs(w.scan.book, a); self.assertIs(w.ground, g)          # nothing waits
            go.set(); end = time.monotonic() + 5
            while not w.made and time.monotonic() < end: time.sleep(.01)
            w.tip = True; w._book(); self.assertIs(w.scan.book, a); w.tip = False; w._book(); self.assertEqual((w.book_version, w.scan.book.one.K, len(made)), (2, 2, 2)); self.assertEqual([k[2] for k in w.ground.known], ['Regal Orb'])
            def bad(p, d): raise OSError('no pictures')
            with mock.patch.object(worker, 'Book', bad): p.version = 3; w._book(); time.sleep(.2); w._book(); self.assertEqual((w.book_version, w.scan.book.one.K), (2, 2))          # failed: the old ones stay


class ExchangeTest(unittest.TestCase):
    AT = (1054, 104); ROWS = [('Orb of Alchemy', 'Greater Regal Orb', 'Perfect Regal Orb'), ('Exalted Orb', None, 'Omen of|the Liege'), ('Desert Rune',)]
    NAMES = ['Orb of Alchemy', 'Greater Regal Orb', 'Perfect Regal Orb', 'Exalted Orb', 'Omen of the Liege', 'Desert Rune', 'Divine Orb']; WANT = [n.replace('|', ' ') for r in ROWS for n in r if n]

    def scene(self, y=240, at=AT, field=True, pair=False):
        im = np.full((1080, 1920, 3), 25, np.uint8); X, Y = at; im[Y - 10:Y + 870, X - 880:X + 40] = 85
        if field: im[Y + 818:Y + 850, X - 484:X - 202] = 100; im[Y + 820:Y + 848, X - 482:X - 204] = 5
        def cell(x, y, t, w=214):
            im[y:y + 39, x - 1:x + w + 1] = 110; im[y + 1:y + 38, x:x + w] = 50; im[y + 1:y + 38, x:x + 39] = 18; cv2.circle(im, (x + 20, y + 22), 12, (90, 60, 200), -1)
            for k, q in enumerate(t.split('|')): cv2.putText(im, q, (x + 42, y + (26 if '|' not in t else 13 + 27 * k)), cv2.FONT_HERSHEY_DUPLEX, .52, (180, 245, 250), 1, cv2.LINE_AA)
        for k, r in enumerate(self.ROWS):
            for c, t in zip(exchange.COLS, r):
                if t: cell(X + c, y + 47 * k, t)
        if pair: im[Y + 75:Y + 114, X - 539:X - 98] = 110; [cell(X + c, Y + 75, t) for c, t in zip(exchange.PAIR, ('Divine Orb', 'Exalted Orb'))]; im[Y + 76:Y + 113, X - 324:X - 313] = 50
        return im

    def setUp(self): self.ix = names.NameIndex({}, self.NAMES)

    def test_read(self):
        """Every cell that can be seen as a whole, wherever the list is scrolled to; the next look and the next start of the program know the names without reading."""
        import tempfile
        from ocr import Ocr
        d = tempfile.mkdtemp(); f = os.path.join(d, 'words.npz'); e = exchange.Exchange(Ocr(), f, 'th'); got = e.read(self.scene(pair=True), self.AT, self.ix)
        self.assertEqual(sorted(i['name'] for i in got), sorted(self.WANT + ['Divine Orb', 'Exalted Orb']), e.fresh); self.assertEqual({(i['x'], i['w']) for i in got}, {(self.AT[0] + c, 39) for c in exchange.COLS + exchange.PAIR}); self.assertTrue(e.dirty); e.save(); self.assertFalse(e.dirty)
        for y in (240, 251, 262):
            e = exchange.Exchange(None, f, 'th'); got = e.read(self.scene(y), None, self.ix); self.assertEqual(sorted(i['name'] for i in got), sorted(self.WANT)); self.assertTrue(all(min(abs(i['y'] - y - 47 * k) for k in range(3)) < 3 for i in got)); self.assertTrue(e.moved); e.read(self.scene(y), None, self.ix); self.assertFalse(e.moved)
        self.assertEqual(exchange.Exchange(None, f, 'en').known, {})                # another language: other words
        open(f, 'wb').write(b'broken'); e = exchange.Exchange(None, f, 'th'); self.assertEqual(e.known, {}); self.assertIn('not used', e.fresh[0]); os.remove(f); os.rmdir(d)

    def test_closed(self):
        """Nothing is said without the window; a description that lies over it takes only the tags that it covers."""
        said = []; o = type('O', (), dict(read=lambda s, p, n=8, d=False: said.append(len(p)) or [('Exalted Orb', .9)] * len(p)))(); e = exchange.Exchange(o)
        for im in (np.zeros((1080, 1920, 3), np.uint8), np.full((1080, 1920, 3), 120, np.uint8), self.scene(field=False)): self.assertIsNone(e.read(im, self.AT, self.ix))
        self.assertIsNone(e.read(self.scene(), None, self.ix)); self.assertEqual(said, []); self.assertEqual(len(e.read(self.scene(), self.AT, self.ix)), 5)          # the name in two lines is nonsense for this reader
        im = self.scene(field=False); self.assertEqual(len(e.read(im, None, self.ix)), 5); im[230:285, 700:1100] = 12; self.assertEqual(len(e.read(im, None, self.ix)), 3)          # over the end of one cell and all of the next
        self.assertIsNone(e.read(np.full((1080, 1920, 3), 60, np.uint8), None, self.ix)); self.assertIsNone(e.at); self.assertEqual(len(e.read(self.scene(), None, self.ix)), 5)          # opened again: no need to find the red cross first

    def test_unsure(self):
        """A name that is not read letter by letter needs two readings that agree; after three looks without one it is left alone."""
        def o(*t): t = list(t); return type('O', (), dict(read=lambda s, p, n=8, d=False: [(t.pop(0) if len(t) > 1 else t[0], .9)] * len(p)))()
        im = self.scene(); im[230:400, 400:845] = 85; im[280:400] = np.where(im[280:400] > 0, 85, 85); one = lambda r: [i['name'] for i in exchange.Exchange(r).read(im, self.AT, self.ix)]
        self.assertEqual(one(o('Exalted Orb')), ['Exalted Orb']); self.assertEqual(one(o('Exaltd Orb', 'Exaltd Orb')), ['Exalted Orb']); self.assertEqual(one(o('Exaltd Orb', '??')), []); self.assertEqual(one(o('Exaltd Orb', 'Divine Orb')), ['Divine Orb'])
        n = []; e = exchange.Exchange(type('O', (), dict(read=lambda s, p, b=8, d=False: n.append(1) or [('??', .1)] * len(p)))()); [e.read(im, self.AT, self.ix) for _ in range(6)]; self.assertEqual(len(n), 6)

    def test_worker(self):
        """The price of one piece on each icon, and no reading of ground labels while the window is open."""
        w = HoverTest().worker(); w.scan.panels = panels.Panels(); w.cfg.update(show_ground=True, show_session=False, show_inventory=True, show_stash=True); w.follow = type('F', (), dict(known=lambda s, t: [], offer=lambda s, *a: None, clear=lambda s: None))(); w.uniques = {}; asked = []
        w.prices = type('P', (), dict(by_name={'Regal Orb': dict(value=1., kind='x')}, on_base={}))(); w.ground = type('G', (), dict(read=lambda *a, **k: asked.append(1) or [], fresh=[], index=None))(); w.recipes = recipes.Recipes(None); w.bounty = bounty.Bounties(None)
        w.exchange = type('E', (), dict(fresh=['a'], moved=False, left=3, read=lambda s, im, at, ix: [dict(name=n, x=405, y=300, w=39, h=38) for n in ('Regal Orb', 'Cryptic Key')]))(); im = np.zeros((1080, 1920, 3), np.uint8)
        st = w.look(im, (5, 5)); self.assertEqual([(i['name'], i['value'], i['named']) for i in st['pick']['items']], [('Regal Orb', 1., True)]); self.assertEqual((asked, w.rush, w.exchange.fresh), ([], True, []))
        w.cfg['show_offer'] = False; self.assertIsNone(w.look(im, (5, 5))['pick']); w.exchange.read = lambda *a: None; w.look(im, (5, 5)); self.assertEqual((asked, w.rush), ([1], False))


class TagTest(unittest.TestCase):
    def test_range(self):
        """It can be several things: both ends, wider than one price."""
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([]); o = overlay.Overlay(dict(unit='auto', hide_below_ex=5)); o.rates = dict(exalted=300, chaos=25); t = overlay.Tags(o, None, {'A': (2., True, None), 'B': (2., True, .001), 'C': (.002, True, .001)}.get); t.view = ((0, 0, 1200, 700), 1.)
        self.assertGreater(t.tag('B', 1, 24).width(), 1.5 * t.tag('A', 1, 24).width()); self.assertIsNone(t.tag('C', 1, 24))

    def test_times(self):
        """The price is that of the whole stack: "2x" costs twice as much, and a stack can be worth a tag when one piece is not."""
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([]); o = overlay.Overlay(dict(unit='ex', hide_below_ex=5)); o.rates = dict(exalted=300, chaos=25); t = overlay.Tags(o, None, {'A': (.45, False), 'C': (.01, False)}.get); t.view = ((0, 0, 1200, 700), 1.); said = []
        with mock.patch.object(o, 'pill', lambda p, x, y, h, v, *a, **k: said.append(round(v * 300)) or 40): t.tag('A', 1, 24), t.tag('A', 2, 24), t.tag('C', 3, 24); self.assertIsNone(t.tag('C', 1, 24))
        self.assertEqual(said, [135, 270, 9])

    def test_tags(self):
        """Drawn beside the label, on the other side at the edge of the screen, gone with the game."""
        from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QImage
        app = QApplication.instance() or QApplication([]); now = time.perf_counter(); o = overlay.Overlay(dict(unit='ex', hide_below_ex=1)); o.rates = dict(exalted=300, chaos=25)
        class F: tracks = [1]; shot = (('A', 1, 300., 200., 160, 34, 0., 0., now), ('B', 1, 1000., 300., 160, 34, 0., 0., now), ('Cheap', 1, 300., 400., 160, 34, 0., 0., now), ('None', 1, 300., 500., 160, 34, 0., 0., now))
        t = overlay.Tags(o, F, {'A': (.5, False), 'B': (2., True), 'Cheap': (.001, False)}.get); t.wake(dict(rect=(0, 0, 1200, 700), scale=1.)); t.tick(); self.assertTrue(t.isVisible() and t.eye.isActive()); self.assertEqual([(x, y) for _, x, y in t.drawn][0], (464, 205)); self.assertEqual(len(t.drawn), 2)
        p, x, y = t.drawn[1]; self.assertEqual(x + p.width(), 996); q = QImage(1200, 700, QImage.Format_ARGB32); q.fill(0); t.render(q); a = np.frombuffer(q.constBits(), np.uint8).reshape(700, 1200, 4)[..., 3]; ys, xs = np.where(a > 0); self.assertTrue(ys.min() >= 205 and ys.max() < 332 and xs.max() < 997)
        F.shot = (); t.tick(); self.assertEqual(t.drawn, []); t.wake(None); self.assertFalse(t.isVisible() or t.eye.isActive())


class GuardTest(unittest.TestCase):
    """Nothing stays on the screen when the game is not seen. With real windows: check_ghost.py"""
    def test_seen(self):
        import win
        U = mock.Mock(wraps=win.u); U.WindowFromPoint = lambda p: None; U.GetAncestor = lambda h, k: n.pop(0); r = (0, 0, 1920, 1080)
        with mock.patch.object(win, 'u', U), mock.patch.object(win, 'own', lambda h: h == 5):
            for at, front, menu, ok in (([7, 7, 7], 7, False, True), ([7, 9, 7], 7, False, True), ([9, 9, 7], 7, False, False), ([9, 9, 9], 7, False, False), ([5, 5, 7], 7, False, True), ([None, None, 7], 7, False, True), ([7, 7, 7], 9, False, False), ([5, 7, 7], 5, True, True), ([9, 9, 9], 9, True, False)):
                n = list(at); U.GetForegroundWindow = lambda: front; self.assertEqual(win.on_screen(7, r, menu), ok, (at, front, menu))
            self.assertFalse(win.on_screen(7, None))

    def test_taken_away_at_once(self):
        """Before the worker notices, and what it still sends afterwards is not drawn. Windows brought back by others are hidden again."""
        o, st = HoverTest().cards(); see = [True]; g = overlay.Guard(lambda: see[0], lambda: o.update_state(None, {}) if o.st else None, [o, *o.keys.values()], lambda m: told.append(m)); told = []
        native = set(); hidden = []
        with mock.patch.object(overlay.win, 'u', mock.Mock(IsWindowVisible=lambda h: h in native, ShowWindow=lambda h, c: (hidden.append((h, c)), native.discard(h)))):
            g.tick(); self.assertTrue(o.isVisible()); self.assertIs(g.passes(st), st); see[0] = False; g.tick(); self.assertFalse(o.isVisible() or any(k.isVisible() for k in o.keys.values())); self.assertIsNone(g.passes(st)); self.assertEqual((hidden, told), ([], []))
            native.add(int(o.winId())); g.tick(); g.tick(); self.assertEqual((hidden, len(told)), ([(int(o.winId()), 0)], 1)); see[0] = True; o.update_state(g.passes(st), o.rates); native.add(int(o.winId())); g.tick(); self.assertTrue(o.isVisible()); self.assertEqual(len(hidden), 1); o.update_state(None, {})

    def test_worker(self):
        w = HoverTest().worker(); self.assertFalse(w.visible()); w.game = 7
        with mock.patch.object(worker.win, 'rect', lambda h: (0, 0, 1920, 1080)), mock.patch.object(worker.win, 'on_screen', lambda h, r, p: (h, p) == (7, True)): self.assertFalse(w.visible()); w.preview = True; self.assertTrue(w.visible()); w.enabled = False; self.assertFalse(w.visible())


class StatTest(unittest.TestCase):
    """Lines of an item description -> stats of the trade site, with the table that is shipped with the program."""
    @classmethod
    def setUpClass(cls): cls.table = json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read()); cls.th, cls.en = (stats.StatIndex(cls.table, l) for l in ('th', 'en'))

    def ids(self, index, lines, *tags): return [(index.stats[q['stat']][0] if q['stat'] is not None else None, q['values'], q['negate'], q['n']) for q in index.lines(lines, set(tags), ('explicit',))]

    def test_values(self):
        self.assertEqual(self.ids(self.en, ['+38% to Fire Resistance', '11% reduced Cold Damage', 'Adds 8 to 12 Physical Damage', 'complete nonsense here']),
                         [('#% to Fire Resistance', [38.], 0, 1), ('#% increased Cold Damage', [11.], 1, 1), ('Adds # to # Physical Damage', [8., 12.], 0, 1), (None, [], 0, 1)])

    def test_misread_thai(self):
        """As the reader really returned them: letters and spaces are missing."""
        q = self.ids(self.th, ['คาต้านทาน ไพ+26%', 'ค่าต้านทานน้ำแข็ง-17%', 'การเพิมและลดรัศมีแสง ส่งผลต่อ', 'จำนวนค่าของสถานะ ลุกไหม้ เช่นกัน'])
        self.assertEqual([(a, b, n) for a, b, _, n in q], [('#% to Fire Resistance', [26.], 1), ('#% to Cold Resistance', [-17.], 1), ('Increases and Reductions to Light Radius also\napply to Ignite Magnitude', [], 2)])

    def test_same_text_on_other_items(self):
        a, b = (self.en.lines(['80% increased Evasion Rating'], {t}, ('explicit',))[0] for t in ('ARMOUR', '')); self.assertNotEqual(self.en.stats[a['stat']][2]['explicit'], self.en.stats[b['stat']][2]['explicit'])

    def test_rolls(self):
        l = dict(explicitModifiers=[dict(text='(80-100)% increased [Evasion|Evasion] Rating'), dict(text='-(20-10)% to [Resistances|Cold Resistance]'), dict(text='30% increased [LightRadius|Light Radius]'), dict(text='Adds (1-3) to (5-9) Damage')], grantedSkillModifiers=[dict(text='Level (7-20) Radiance')])
        r = prices.rolls(l); self.assertEqual(r[stats.plain('#% increased Evasion Rating')][:2], [80, 100]); self.assertEqual(r[stats.plain('#% to Cold Resistance')][:2], [-20, -10]); self.assertEqual(r[stats.plain('#% increased Light Radius')][:2], [30, 30])
        self.assertEqual(r[stats.plain('Adds # to # Damage')], [3, 6, [(1, 3), (5, 9)]]); self.assertEqual(r[stats.plain('Grants Skill: Level # Radiance')][:2], [7, 20])


class TooltipTest(unittest.TestCase):
    """The description of an item, drawn like the game does it."""
    GOLD, BLUE, GREY, ORANGE = (59, 92, 176), (249, 133, 133), (125, 125, 125), (21, 103, 236)

    def scene(self, y=200, cx=900, half=330, lines=(('Gloves', GREY), None, ('+38% to Fire Resistance', BLUE), ('12% more', BLUE), None, ('story', (28, 93, 172)))):
        im = np.random.default_rng(1).integers(20, 75, (1080, 1920, 3), np.uint8); im = cv2.blur(im, (3, 3)); h = 70 + 34 * len(lines); im[y:y + h, cx - half:cx + half] //= 6
        for q in (y, y + 56): im[max(0, q):q + 2, cx - half:cx + half] = (60, 90, 150)

        def put(s, yy, c): w = cv2.getTextSize(s, 0, .55, 1)[0][0]; cv2.putText(im, s, (cx - w // 2, yy), 0, .55, c, 1, cv2.LINE_AA)
        put('Candlemaker', y + 24, self.ORANGE); put('Sombre Gloves', y + 47, self.ORANGE); yy = y + 88
        for l in lines:
            if l is None: im[yy - 22:yy - 19, cx - 110:cx + 110] = self.GOLD; yy += 4
            else: put(*l[:1], yy, l[1]); yy += 30
        return im

    def test_found(self):
        for y, cx, half in ((200, 900, 330), (0, 500, 260), (300, 1610, 309)):
            r = tooltip.find(self.scene(y, cx, half)); self.assertIsNotNone(r, (y, cx)); self.assertEqual((r['rarity'], len(r['title']), len(r['lines'])), ('unique', 2, 4)); self.assertLess(abs(r['rect'][0] - cx + half), 8); self.assertLess(abs(r['rect'][1] - y), 8)
        self.assertIsNone(tooltip.find(np.zeros((1080, 1920, 3), np.uint8))); self.assertIsNone(tooltip.find(np.random.default_rng(2).integers(0, 255, (1080, 1920, 3), np.uint8)))

    def test_read(self):
        """Title, then stats in the right section; the numbers are taken from the second look when both of those agree."""
        class R:
            where = []
            def read(self, pics, batch=8, digits=False):
                self.where = [[] for _ in pics]; return [(s, 1.) for s in self.say.pop(0)[:len(pics)]]
        t = json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read()); o = R(); im = self.scene(); f = tooltip.find(im); r = tooltip.Reader(o, stats.StatIndex(t, 'en'), t, names.NameIndex({}, []), 'en')
        o.say = [['Candlemakr', 'Sombre Gloves'], ['Gloves', '+38% to Fire Resistance', '12% increased Fire Damage']]; it = r.title(im, f); self.assertEqual((it['name'], it['base'], it['cls'], it['rarity']), ('Candlemaker', 'Sombre Gloves', 'Gloves', 'unique'))
        r.body(im, f, it); self.assertEqual([(m['kind'], m['values']) for m in it['mods']], [('explicit', [38.]), ('explicit', [12.])]); self.assertFalse(it['corrupted']); o.say = [['zzzz', 'qqqq']]; self.assertIsNone(r.title(im, f))

    def test_base_taken_for_a_line(self):
        """The base of a rare item counts as its base, also when it was not seen as part of the title."""
        t = json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read())
        class R:
            def read(self, pics, *a): return [(s, 1.) for s in self.say.pop(0)[:len(pics)]]
        o = R(); im = self.scene(); f = tooltip.find(im); f.update(rarity='rare', lines=[(f['title'][1], f['rgb'])] + f['lines'], title=f['title'][:1]); o.say = [['Storm Heart'], ['Sombre Gloves']]; r = tooltip.Reader(o, None, t, names.NameIndex({}, []), 'en'); it = r.title(im, f)
        self.assertEqual((it['name'], it['base'], it['cls']), ('Storm Heart', 'Sombre Gloves', 'Gloves')); f['rarity'] = 'normal'; o.say = [['Fierce Greathelm']]; self.assertEqual(r.title(im, f)['cls'], 'Helmet'); o.say = [['Damage with a Fierce Greathelm in the hand of somebody']]; self.assertIsNone(r.title(im, f))

    def test_list_of_the_market(self):
        """Descriptions one above the other: the one beside the mouse counts, and none takes the lines of the next."""
        L = [(('Gloves', self.GREY), None, (f'+{n}% to Fire Resistance', self.BLUE), ('12% more', self.BLUE), ('~b/o 70 divine', self.GREY)) for n in (31, 32, 33)]; im = self.scene(100, 1280, 298, L[0])
        for k in (1, 2): z = self.scene(100, 1280, 298, L[k]); im[100 + 270 * k:100 + 270 * k + 262] = z[100:362]
        for k, y in ((0, 180), (1, 460), (2, 700)):
            t = tooltip.find(im, (830, y)); self.assertEqual((len(t['title']), len(t['lines'])), (2, 4)); self.assertLess(abs(t['rect'][1] - 100 - 270 * k), 8); self.assertLess(t['rect'][3], 262)
        self.assertIsNone(tooltip.find(im, (300, 460))); self.assertIsNone(tooltip.find(im, (830, 50))); self.assertNotIn('part', t); im = np.roll(im, 190, 0); self.assertTrue(tooltip.find(im, (830, 930))['part'])          # cut off at the lower end of the list

    def test_note_of_the_seller(self):
        t = json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read())
        class R:
            where = []
            def read(self, pics, *a): self.where = [[] for _ in pics]; return [(s, 1.) for s in ('Gloves', '+38% to Fire Resistance', '~b/o 70 divine', '12% increased Fire Damage')[:len(pics)]]
        im = self.scene(); f = tooltip.find(im); f['lines'] = f['lines'][:3] + f['lines'][2:3]; it = dict(rarity='rare', name='x', base='Sombre Gloves', cls='Gloves'); tooltip.Reader(R(), stats.StatIndex(t, 'en'), t, names.NameIndex({}, []), 'en').body(im, f, it); self.assertEqual([m['values'] for m in it['mods']], [[38.], [12.]])

    def test_at_the_lower_edge(self):
        im = self.scene(); self.assertIsNone(tooltip._bar(im, 900, 1070, 1100)); tooltip.find(np.roll(im, 1040 - 200, 0))

    def test_price_window(self):
        """The window that asks for the price of a sale has a red cross in the middle of the screen; those of the panels are no such window."""
        import panels; P = panels.Panels(); im = self.scene(); self.assertFalse(P.dialog(im)); c = next(p for x, _, p in P.lm['stash'] if x == 612); im[52:82, 612:646] = c[..., None]; im[52:82, 1869:1903] = c[..., None]; self.assertFalse(P.dialog(im))
        im[390:420, 1175:1209] = c[..., None]; self.assertTrue(P.dialog(im))
        im = np.zeros((1080, 1920, 3), np.uint8)
        for k, L in P.lm.items():
            for x, y, p in L: x += 0 if k.startswith('stash') else 1920; im[y:y + p.shape[0], x:x + p.shape[1]] = p[..., None]
        self.assertFalse(P.dialog(im)); self.assertTrue(P.dialog(im // 2)); im[:600, 1250:] //= 3; self.assertFalse(P.dialog(im, (1250, 0, 670, 600)))                  # all is darker; only what the description covers is darker

    def test_same_item(self):
        """Two of the same unique with lines of equal length are two items; one item is one, whatever is behind it."""
        L = lambda n: (('Gloves', self.GREY), None, (f'+{n}% to Fire Resistance', self.BLUE), ('12% more', self.BLUE), None, ('story', (28, 93, 172))); a, b, c = self.scene(lines=L(36)), self.scene(lines=L(38)), self.scene(lines=L(36))
        c = np.where(c.max(2, keepdims=True) < 60, c + 9, c).astype(np.uint8); (p, x), (q, y), (r, z) = ((tooltip.print_of(t), tooltip.look_of(i, t)) for i in (a, b, c) for t in [tooltip.find(i)]); self.assertEqual(p, r); self.assertTrue(tooltip.same(x, z)); self.assertFalse(p == q and tooltip.same(x, y))

    def test_second_line_is_short(self):
        """A jewel: its base is a short word, and the bar between the two lines is smooth enough to be taken for the frame."""
        im = self.scene(); im[226:236, 750:1050] = (38, 42, 46); t = tooltip.find(im); self.assertEqual(len(t['title']), 2)

    def test_ranges(self):
        """With Alt the game writes the possible values behind the number."""
        class O:
            where = [[1] * 11]
            def read(self, pics, *a, **k): return [('Mana +29(20-30)', 1.)] * len(pics)
        r = tooltip.Reader.__new__(tooltip.Reader); r.ocr = O(); r.odd = []; self.assertEqual(r.lines([np.zeros((20, 90, 3), np.uint8)]), ['Mana +29'])

    def test_numbers_twice(self):
        im = np.zeros((28, 200, 3), np.uint8); cv2.putText(im, 'Life 112%', (6, 20), 0, .55, (249, 133, 133), 1, cv2.LINE_AA); r = tooltip.Reader.__new__(tooltip.Reader); r.odd = []; asked = []
        class O:
            def read(self, pics, *a): asked.append([p.shape for p in pics]); return [('112%', 1.)] * len(pics)
        r.ocr = O(); at = [[10, 14, 18, 26, 36, 50, 60, 74]]; self.assertEqual(r.recheck([im], ['Life 12%'], at), ['Life 112%']); self.assertEqual(len(asked), 2)


class TradeTest(unittest.TestCase):
    RULES = {'X-Rate-Limit-Ip': '5:10:60,15:60:300', 'X-Rate-Limit-Ip-State': '1:10:0,1:60:0'}

    def item(self, rarity='unique', **more):
        t = StatTest.table if hasattr(StatTest, 'table') else json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read()); self.i = stats.StatIndex(t, 'en'); m = self.i.lines(['+38% to Fire Resistance', '+20% to Cold Resistance', '31% increased Fire Damage', '+50 to maximum Life'], {'ARMOUR'}, ('explicit',))
        for q in m: q['kind'] = 'explicit'; q['ids'] = self.i.stats[q['stat']][2]['explicit']
        return dict(dict(rarity=rarity, name='Candlemaker', base='Sombre Gloves', cls='Gloves', mods=m, props=dict(es=27.), corrupted=False, identified=True, bases=['Sombre Gloves']), **more)

    def test_unique(self):
        s = trade.plan(self.item(), self.i, dict(mods={stats.plain('#% to Fire Resistance'): [20, 40], stats.plain('#% to Cold Resistance'): [20, 20]})); r = {x['ref']: x for x in s['rows']}
        self.assertEqual((r['#% to Fire Resistance']['min'], r['#% to Fire Resistance']['rng']), (36, (20, 40))); self.assertFalse(r['#% to Cold Resistance']['on']); q = trade.query(s)['query']          # a value that never changes is no condition
        self.assertEqual(q['name'], 'Candlemaker'); self.assertEqual(len(q['stats'][0]['filters']), 3); self.assertEqual(q['filters']['misc_filters']['filters']['corrupted'], dict(option='false'))
        s['need'] = 2; g = trade.query(s)['query']['stats'][1]; self.assertEqual((g['type'], g['value'], len(g['filters'])), ('count', dict(min=2), 3))

    def test_rare(self):
        s = trade.plan(self.item('rare', name='Doom Grip'), self.i); r = {x['key']: x for x in s['rows']}; e = r['total_elemental_resistance']; self.assertEqual((e['value'], e['on'], r['total_life']['on'], r['m2']['on'], r['es']['value']), (58, True, True, False, 32)); q = trade.query(s)['query']          # as with 20% quality
        self.assertNotIn('name', q); self.assertEqual(q['filters']['type_filters']['filters'], dict(category=dict(option='armour.gloves'), rarity=dict(option='nonunique'))); self.assertIn('es', q['filters']['equipment_filters']['filters']); self.assertFalse('m0' in r or 'm1' in r)          # counted in the total
        self.assertIsNone(trade.plan(self.item('currency', cls='Currency'), self.i))

    def test_as_it_is(self):
        """With the values of the item itself: nothing 10% lower, every condition counts, and nobody asks for less unless the player wants it."""
        info = dict(mods={stats.plain('#% to Fire Resistance'): [20, 40], stats.plain('#% to Cold Resistance'): [20, 20]}); r = {x['ref']: x for x in trade.plan(self.item(), self.i, info, True)['rows']}; self.assertEqual((r['#% to Fire Resistance']['min'], r['#% increased Fire Damage']['min'], r['# to maximum Life']['min']), (38, 31, 50))
        s = trade.plan(self.item('rare', name='Doom Grip'), self.i, None, True); r = {x['key']: x for x in s['rows']}; self.assertEqual([r[k]['min'] for k in ('total_elemental_resistance', 'total_life', 'es')], [58, 50, 32]); self.assertTrue(r['m2']['on'])
        d = dict(info['mods'], **{stats.plain('#% increased Fire Damage'): [20, 40], stats.plain('# to maximum Life'): [40, 60]}); on = lambda it, *a: {x['ref']: x['on'] for x in trade.plan(it, self.i, dict(mods=d), *a)['rows']}; u = self.item(); self.assertEqual(on(u, True), {**dict.fromkeys(on(u), True), '#% to Cold Resistance': False}); self.assertEqual(on(u, False, True), on(u, True))          # every stat that differs is ticked, not the one that is always the same
        b = self.i.lines(['20% increased chance to Shock'], (), ('enchant',))[0]; b['kind'] = 'rune'; b['ids'] = []; self.assertFalse(trade.plan(dict(self.item('rare', name='Doom Grip'), mods=[*u['mods'], b]), self.i, None, True)['rows'][-1]['on'])          # a rune anybody can put in
        m = self.jewel()['rows']; it = self.item('rare', name='Doom Shine', base='Sapphire', cls='Jewel', props=dict(ilvl=80.)); it['mods'] = self.lines; s = trade.plan(it, self.i, None, True); self.assertEqual((s['need'], trade.able(s), [x['min'] for x in s['rows'] if x['on']]), (4, 4, [12, 12, 4, 20])); self.assertLess(sum(x['min'] for x in m if x['on']), 48)
        q = trade.query(s)['query']['stats']; self.assertEqual([(g['type'], len(g['filters'])) for g in q], [('and', 4)]); trade.free(s); self.assertFalse(s['relax']); w = self.jewel(); trade.free(w); self.assertTrue(w['relax']); w['touched'] = True; trade.free(w); self.assertFalse(w['relax'])
        n = self.i.lines(['Leeches 5.43% of Physical Damage as Life'], (), ('explicit',))[0]; n['kind'] = 'explicit'; n['ids'] = self.i.stats[n['stat']][2]['explicit']; at = lambda c: next(x for x in trade.plan(self.item('rare', name='Doom Grip', mods=[n]), self.i, None, c)['rows'] if x['key'] == 'm0')['min']; self.assertEqual(at(True), 5.43); self.assertLess(at(False), 5)
        for e in ee2.load():                                                          # never below the item, never above it
            it = ee2.item(e['item'], self.i); a, b = (trade.plan(it, self.i, e['item'].get('info'), c) for c in (True, False)); self.assertEqual([x['key'] for x in a['rows']], [x['key'] for x in b['rows']])
            for x, y in zip(a['rows'], b['rows']):
                if x['value'] is None or x.get('group') or not x['better']: continue
                k, f = ('max', -1) if x['better'] < 0 else ('min', 1)
                if x[k] is not None: self.assertAlmostEqual(x[k], x['value'], delta=.011, msg=x['label']); self.assertGreaterEqual(f * x[k], f * y[k] - .011, x['label'])

    def test_half_a_title(self):
        """A unique of which only the base was read is searched by its base: with that as its name the site refuses."""
        q = trade.query(trade.plan(self.item(name='Sombre Gloves', bases=[]), self.i))['query']; self.assertNotIn('name', q); self.assertEqual((q['type'], q['filters']['type_filters']['filters']['rarity']), ('Sombre Gloves', dict(option='unique')))
        U = StatTest.table['uniques'] if hasattr(StatTest, 'table') else json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read())['uniques']; self.assertIn('Byrnabas', U); self.assertNotIn('Brynabas', U)          # as the game, the trade site and poe.ninja spell it
        f = lambda l, n: json.dumps(dict(namespace='UNIQUE', refName='Brynabas', name=n, unique=dict(base='Wide Belt', fixedStats=['x']))); d = stats.build({f'data/{l}/items.ndjson': f(l, n) for l, n in (('en', 'Byrnabas'), ('th', 'ไทย'))}); self.assertEqual((d['uniques'], d['fixed']), ({'Byrnabas': ['Wide Belt']}, {'Byrnabas': ['x']}))

    def test_like_ee2(self):
        """The same conditions as Exiled Exchange 2, for the answers its own code gave. A picture does not show the tiers: where two modifiers became one line, a minimum may be a little off."""
        self.item(); n = off = 0
        for e in ee2.load():
            d = e['item']; it = ee2.item(d, self.i); s = trade.plan(it, self.i, d.get('info')); q, w, have = ee2.plain(trade.query(s)), e['query'], ee2.rows(s); n += 1
            if s['own']: q.pop('stats'); w.pop('stats')
            if json.loads(json.dumps(q)) == w and have == e['rows']: continue
            off += 1; self.assertEqual((have.keys(), q['filters'].keys(), [x[1] for x in q.get('stats', [])]), (e['rows'].keys(), w['filters'].keys(), [x[1] for x in w.get('stats', [])]), d['base'])
            for k, v in have.items():
                for a, b in zip(v, e['rows'][k]): self.assertEqual(a[2], b[2]); self.assertAlmostEqual(a[0] or 0, b[0] or 0, delta=1.01 + .13 * abs(b[0] or 0), msg=(d['base'], k))
        self.assertGreater(n, 250); self.assertLess(off, .06 * n)

    def test_rounding(self):
        """Down to whole numbers, small ones with decimals, never below the worst roll of the tier."""
        for a, b in (((112, 100, 119, 1), (100, None)), ((38, 36, 40, 1), (36, None)), ((100, None, None, 1), (90, None)), ((1.55, 1.11, 2.1, 1, 2), (1.45, None)), ((-15, -20, -12, -1), (None, -13)), ((18, 15, 15, 0), (18, 18)), ((1.38, None, None, 1, True), (1.24, None))): self.assertEqual(rules.limits(*a), b, a)

    def test_rune_of_a_unique(self):
        """What the player socketed says nothing about the price."""
        it = self.item(); q = self.i.lines(['20% increased chance to Shock'], (), ('enchant',))[0]; q['kind'] = 'enchant'; q['ids'] = self.i.stats[q['stat']][2].get('enchant') or []; it['mods'] = it['mods'][:2] + [q]
        on = lambda **k: [r['ref'] for r in trade.plan(dict(it, **k), self.i)['rows'] if r['on']]; self.assertEqual(len(on()), 2); self.assertEqual(len(on(corrupted=True)), 3)

    def test_tiers(self):
        t = rules.Tiers(); life, both = 3299347043, t.split('Ruby Ring', {3299347043: [112.]}); self.assertEqual(both[0][life][:2], ([100], [119])); self.assertEqual(len(both[1]), 1); self.assertIsNone(t.split('Ruby Ring', {life: [9999.]})[0][life]); self.assertIsNone(t.split('No Such Base', {life: [112.]})[0][life])
        self.assertAlmostEqual(rules._chance([(1, 6), (1, 6)], 7), 1 / 6); self.assertEqual(t.implicit('Ruby Ring', [stats.plain('#% to Fire Resistance')], [25.]), ([20], [30]))
        with mock.patch.object(rules.gzip, 'open', side_effect=OSError): self.assertEqual(rules.Tiers('x').split('Ruby Ring', {life: [112.]})[0], {life: None})          # without the table: only the 10%

    def test_nothing_ticked(self): self.jewel()

    def jewel(self):
        """Jewels: EE2 leaves the choice to the player. Its own lines count then, a third may be missing."""
        m = self.item() and self.i.lines(['Minions deal 12% increased Damage', '12% increased Spell Damage', 'Minions have 4% increased Attack and Cast Speed', 'Minions have 20% increased Critical Damage Bonus'], (), ('explicit',))
        for q in m: q['kind'] = 'explicit'; q['ids'] = self.i.stats[q['stat']][2]['explicit']
        self.lines = m; s = trade.plan(self.item('rare', name='Doom Shine', base='Sapphire', cls='Jewel', mods=m, props=dict(ilvl=80.)), self.i); self.assertEqual((s['own'], s['need'], trade.able(s), [r['key'] for r in s['rows'] if r['on']]), (True, 3, 4, ['m0', 'm1', 'm2', 'm3'])); return s

    def test_plain(self):
        """White gear is searched as white gear, and what poe.ninja does not list by its name alone."""
        it = self.item('normal', name='Sombre Gloves', mods=[], props=dict(es=27., ilvl=80.)); self.assertTrue(trade.gear(it)); s = trade.plan(it, self.i); f = trade.query(s)['query']; self.assertTrue(s['auto']); self.assertEqual((f['type'], f['filters']['type_filters']['filters']), ('Sombre Gloves', dict(rarity=dict(option='normal'), ilvl=dict(min=80.))))
        k = self.item('currency', name='Inscribed Ultimatum', base='Inscribed Ultimatum', cls='MiscMapItem', mods=[], props=dict(area=75.)); self.assertFalse(trade.gear(k)); f = trade.query(trade.plan(k, self.i))['query']; self.assertEqual((f['type'], f['filters']['misc_filters']['filters']), ('Inscribed Ultimatum', dict(area_level=dict(min=75, max=75.)))); self.assertNotIn('type_filters', f['filters'])

    def test_searches_by_itself(self):
        """Not too many in five minutes, fewer in a shop; and a pause holds for all of the site."""
        clock = [1000.]; m = trade.Market(lambda: 'L', None, lambda *_: None); can = lambda: tuple(m.room(*q) for q in ((), (True,), (False, True), (True, True))); self.assertEqual(can(), (True,) * 4)
        with mock.patch.object(time, 'time', lambda: clock[0]):
            for n, want in ((2, (True, True, True, False)), (1, (True, True, False, False)), (1, (True, False, False, False)), (2, (False,) * 4)):
                for _ in range(n): m.search.sent()
                self.assertEqual(can(), want)
            clock[0] += 301; self.assertEqual(can(), (True, True, False, False)); m.search.sent(); self.assertEqual(can(), (True, False, False, False)); m.search.sent(); m.search.sent(); self.assertFalse(m.room()); clock[0] += 301; self.assertEqual(can(), (True,) * 4)          # nine in ten minutes

    def test_limit(self):
        clock = [1000.]
        with mock.patch.object(time, 'time', lambda: clock[0]):
            l = trade.Limit([(5, 10, 60), (15, 60, 300)], .2)
            for _ in range(4): self.assertEqual(l.wait(), 0); l.sent()
            self.assertGreater(l.wait(), 9); clock[0] += 11; self.assertEqual(l.wait(), 0); l.heard({'X-Rate-Limit-Ip': '5:10:60,15:60:300', 'X-Rate-Limit-Ip-State': '1:10:0,14:60:0'})          # another program searched too
            self.assertGreater(l.wait(), 45); clock[0] += 61; self.assertEqual(l.wait(), 0); l.heard({'Retry-After': '30'}); self.assertGreater(l.wait(), 30)

    def test_told_to_stop(self):
        """A refusal is obeyed whatever its headers look like, and over a restart. (urllib gives None for a header that is missing.)"""
        from email.message import Message; import urllib.error
        clock = [1000.]; H = lambda **k: [m := Message(), [m.__setitem__(a.replace('_', '-'), b) for a, b in k.items()]][0]
        with mock.patch.object(time, 'time', lambda: clock[0]):
            l = trade.Limit([(5, 10, 60)], .2); l.heard(H(), True); self.assertAlmostEqual(l.wait(), 120); clock[0] += 121; self.assertEqual(l.wait(), 0); l.heard(H(Server='x'), True); self.assertAlmostEqual(l.wait(), 240)
            l = trade.Limit([(5, 10, 60)], .2); l.heard(H(Retry_After='900'), True); self.assertGreater(l.wait(), 899)
            l = trade.Limit([(5, 10, 60)], .2); l.heard(H(X_Rate_Limit_Rules='Ip,Account', X_Rate_Limit_Account='3:5:60', X_Rate_Limit_Account_State='4:5:60', X_Rate_Limit_Ip='5:10:60', X_Rate_Limit_Ip_State='1:10:0')); self.assertGreater(l.wait(), 60); self.assertEqual(l.rules, [(5, 10, 60)])
            f = os.path.join(HOME, 'wait.json'); told = []; m = trade.Market(lambda: 'L', lambda k, a: told.append(a), lambda *_: None, f)
            with mock.patch.object(trade.urllib.request, 'urlopen', side_effect=urllib.error.HTTPError('u', 429, 'x', H(Retry_After='900'), None)): self.assertRaises(urllib.error.HTTPError, m._call, m.fetch, 'x', {})
            self.assertGreater(m.search.wait(), 899)
            self.assertGreater(trade.Market(lambda: 'L', None, memo=f).search.wait(), 899)

    def test_pace(self):
        clock = [1000.]
        with mock.patch.object(time, 'time', lambda: clock[0]):
            l = trade.Limit([(30, 300, 1800)], .2, ((1, 1.5), (2, 6))); l.sent(); self.assertAlmostEqual(l.wait(), 1.5); clock[0] += 2; self.assertEqual(l.wait(), 0); l.sent(); self.assertAlmostEqual(l.wait(), 4)

    def test_half_an_answer(self):
        """A search whose offers were not fetched any more is not made again; a failed one leaves nothing behind that a card could wait for."""
        told, asked = [], []; m = trade.Market(lambda: 'L', lambda k, a: told.append((k, a['state'], m.job)), lambda *_: None); s = trade.plan(self.item('rare', name='Doom Grip'), self.i); fail = [True]

        def call(lim, path, body=None):
            asked.append(path.split('/')[0])
            if body: return dict(id='q', total=9, result=['a'])
            if fail[0]: raise OSError('x')
            return dict(result=[])
        m._call = call; m.log = lambda *_: None; m.ask(1, s); m.ask(1, s); j = m.job; m.ask(1, s); self.assertIs(m.job, j); th = threading.Thread(target=m.run, daemon=True); th.start(); t = time.time()
        while m.job and time.time() - t < 5: time.sleep(.01)
        time.sleep(.05); self.assertEqual(told[-1], (1, 'error', None)); fail[0] = False; m.ask(2, s); t = time.time()
        while m.job and time.time() - t < 5: time.sleep(.01)
        m.stop.set(); m.go.set(); th.join(3); self.assertEqual(asked, ['search', 'fetch', 'fetch']); self.assertEqual(told[-1][:2], (2, 'done')); self.assertTrue(m.look(s)); self.assertTrue(m.room(ahead=True)); self.assertTrue(m.room(True, True)); m.search.sent(); m.search.sent(); self.assertFalse(m.room(True, True)); self.assertTrue(m.room(True))

    def test_market(self):
        """Asks for less when hardly anything is found, remembers the answer, and a newer question replaces an older one."""
        told, asked = [], []; m = trade.Market(lambda: 'L', lambda k, a: told.append((k, a)), lambda *_: None); s = self.jewel(); s['relax'] = True; first = s['need']

        def call(lim, path, body=None):
            asked.append(path)
            if body: n = next((g['value']['min'] for g in body['query']['stats'] if g['type'] == 'count'), len(body['query']['stats'][0]['filters'])); return dict(id='q', total=0 if n == first else 40, result=[] if n == first else ['a', 'b'])
            return dict(result=[dict(listing=dict(price=dict(amount=a, currency=c), indexed='2026-12-22T18:46:20Z', account=dict(name=w), in_demand=True), item=dict(ilvl=60, explicitMods=[])) for a, c, w in ((1, 'exalted', 'x'), (3, 'exalted', 'y'))])
        m._call = call; m.job = (1, s, 'securable', False); m._do(m.job); self.assertEqual(told[-1][1]['state'], 'done'); self.assertLess(told[-1][1]['need'], first); self.assertEqual(len(asked), 3); self.assertEqual(len(told[-1][1]['rows']), 2)
        self.assertAlmostEqual(trade.worth(told[-1][1]['rows'], {'Exalted Orb': .01}.get)[0], .02); s['need'] = told[-1][1]['need']; self.assertIsNotNone(m.look(s)); m._do((2, s, 'securable', False)); self.assertEqual(len(asked), 3)
        s['need'] = first; m._do((2, s, 'securable', False)); self.assertEqual(len(asked), 3); s['need'] = first; self.assertEqual(m.look(s)['need'], told[-1][1]['need']); s['relax'] = False; self.assertEqual(m.look(s)['total'], 0); s['relax'] = True; self.assertIn('less', [a['state'] for _, a in told])          # and which question was answered in its place
        m.search.until = time.time() + 5; old = (3, dict(s, need=1), 'securable', False); m.job = (4,); m._do(old); self.assertEqual(told[-1][1]['state'], 'wait'); self.assertEqual(len(asked), 3)


class PanelTest(unittest.TestCase):
    def test_place(self):
        """Beside the description, never on it or on the item."""
        for tip, cur in (((1163, 226, 757, 470), (1717, 749)), ((109, 56, 769, 633), (454, 744)), ((449, 0, 857, 630), (414, 413)), ((658, 0, 658, 372), (1359, 253)), ((1052, 39, 857, 550), (1516, 622)), ((932, 188, 989, 400), (1730, 612))):
            x, y = panel.spot(tip, cur, (panel.WIDE, 500), 1920, 1080); a, b, w, h = tip; self.assertTrue(x + panel.WIDE <= a or x >= a + w or y + 500 <= b or y >= b + h, (tip, x, y)); self.assertFalse(x < cur[0] < x + panel.WIDE and y < cur[1] < y + 500)
            self.assertTrue(0 <= x <= 1920 - panel.WIDE and 0 <= y <= 580)
        x, y = panel.spot((1130, 573, 440, 122), (1445, 744), (panel.WIDE, 98), 1920, 1080, ((1292, 588, 622, 268),)); self.assertTrue(x + panel.WIDE <= 1292 or y + 98 <= 588 or y >= 856)

    def test_card(self):
        """Every part is drawn in both languages; conditions are switched and changed, and the market is asked again."""
        from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QImage
        app = QApplication.instance() or QApplication([]); o = overlay.Overlay(dict(unit='div', hide_below_ex=0)); asked = []; T = TradeTest()
        class P: rates = dict(exalted=300., chaos=25.); by_name = {}
        class M:
            def look(self, *a): return None
            def ask(self, k, s, *a): asked.append(json.dumps(trade.query(s)))
            def cancel(self, key): pass
            def doing(self, key): return False
            def room(self, few=False, ahead=False): return not few
        for lang in ('th', 'en'):
            text.use(lang); it = T.item(); s = trade.plan(it, T.i, dict(mods={stats.plain('#% to Fire Resistance'): [20, 40]})); s['fresh'] = lambda: s; c = panel.Panel(o, M(), lambda: P, dict(check_auto=True, trade_status='securable')); n = len(asked)
            c.open(dict(key=1, item=it, search=s, info=dict(value=.5, chg=-20.), count=1, tip=(1163, 226, 757, 470), cur=(1717, 749), view=((0, 0, 1920, 1080), 1.), keep=(), expect=True)); self.assertTrue(c.isVisible()); self.assertEqual(len(asked), n + 1)
            c.answer(1, dict(state='wait', left=9.)); self.assertIn('9', c.busy); c.answer(2, dict(state='busy')); self.assertIn('9', c.busy)                    # the second answer belongs to another item
            c.answer(1, dict(state='done', id='q', league='L', total=12, need=2, rows=[dict(amount=a, cur='exalted', who=str(a), hot=a == 1, time=time.time() - 9999, ilvl=1, mods={}) for a in (1., 4., 5.)])); self.assertEqual((c.busy, c.s['need']), ('', 2))
            row = next(r for r, a in c.hits if a == ('row', 0)); was = c.s['rows'][0]['on']; c.do(('row', 0)); self.assertNotEqual(c.s['rows'][0]['on'], was); low = c.s['rows'][0]['min']; c.do(('step', 0, 1)); self.assertGreater(c.s['rows'][0]['min'], low); self.assertTrue(c.s['rows'][0]['on'] and c.later.isActive())
            c.do(('need', -1)); c.do(('flag', 0)); c.do(('pin',)); q = QImage(c.width(), c.height(), QImage.Format_ARGB32); q.fill(0); c.render(q); self.assertGreater(np.frombuffer(q.constBits(), np.uint8).reshape(c.height(), c.width(), 4)[..., :3].std(), 5); self.assertEqual([(a, r.getRect(), c.high) for r, a in c.hits if r.left() < 0 or r.right() > panel.WIDE or r.bottom() > c.high], []); c.far = lambda: 50; c.clicked(True); g = c.geometry(); self.assertTrue(c.isVisible() and (g.right() < 700 or g.left() >= 1220 or g.top() >= 700 or g.bottom() < 378), g); c.pin = False; c.far = lambda: 0; c.clicked(); self.assertTrue(c.isVisible()); c.far = lambda: 50; c.clicked(); self.assertFalse(c.isVisible())
            R = dict(mods={stats.plain('#% to Fire Resistance'): [20, 40], stats.plain('#% to Cold Resistance'): [20, 20]}); m = trade.plan(it, T.i, R, True); m.update(fresh=lambda: trade.plan(it, T.i, R, True), loose=lambda: dict(trade.plan(it, T.i, R), fresh=m['fresh'])); n = len(asked); c.open(dict(key=9, item=it, search=m, info=None, count=1, tip=(1163, 226, 757, 470), cur=(1717, 749), view=((0, 0, 1920, 1080), 1.), keep=(), expect=True)); self.assertFalse(c.s['relax']); has = lambda k: any(a == (k,) for _, a in c.hits); self.assertFalse(has('loose'))
            none = dict(state='done', id='q', league='L', total=0, need=c.s['need'], rows=[]); c.answer(9, none); self.assertTrue(has('loose')); self.assertFalse(has('reset')); c.do(('loose',)); self.assertEqual(len(asked), n + 2); self.assertNotEqual(asked[-1], asked[-2]); self.assertTrue(c.s['relax'] and not has('loose') and has('reset')); c.do(('reset',)); self.assertEqual(asked[-1], asked[-3]); c.answer(9, dict(none, total=40)); self.assertFalse(has('loose')); c.shut()          # nobody sells one as good: less only on demand
            n = len(asked); c.open(dict(key=2, shop=True, item=it, search=dict(s, need=1), info=None, count=1, tip=(1163, 226, 757, 470), cur=(1717, 749), view=((0, 0, 1920, 1080), 1.), keep=(), expect=True)); self.assertTrue(c.rest); self.assertEqual(len(asked), n); c.do(('again',)); self.assertEqual(len(asked), n + 1); c.shut()
            d = dict(key=3, item=it, search=None, info=dict(value=.5, chg=0.), count=1, tip=(1163, 226, 757, 470), cur=(1717, 749), view=((0, 0, 1920, 1080), 1.), keep=(), expect=False); c.ours = lambda: True
            c.open(d); c.held = lambda: True; c.watch(); self.assertTrue(c.isVisible() and not c.gone); c.held = lambda: False; c.watch(); self.assertTrue(c.gone); c.gone -= 9; c.watch(); self.assertFalse(c.isVisible())          # the item is gone and nobody said so
            c.open(d); c.far = lambda: 0; c.clicked(); self.assertTrue(c.gone and c.isVisible()); c.far = lambda: 50; c.watch(); c.gone -= 9; c.watch(); self.assertFalse(c.isVisible())                                   # came up under the mouse
            c.open(d); c.held = lambda: True; c.ours = lambda: False; c.watch(); self.assertFalse(c.isVisible()); c.ours = lambda: True; c.watch(); self.assertFalse(c.isVisible())                                          # another program
            c.open(d); c.do(('pin',)); c.held = lambda: False; c.watch(); self.assertTrue(c.isVisible()); c.ours = lambda: False; c.watch(); self.assertFalse(c.isVisible()); c.ours = lambda: True; c.watch(); self.assertTrue(c.isVisible()); c.do(('pin',)); c.watch(); c.gone -= 9; c.watch(); self.assertFalse(c.isVisible())

    def test_hover(self):
        """The card comes when the mouse rests on an item and goes with the description."""
        clock, cur, pic, ev = [0.], [(900, 560)], [TooltipTest().scene()], []; it = TradeTest().item()
        class Cam:
            def grab(self, w, r, box=None, *a): x0, y0, x1, y1 = box or (0, 0, 1920, 1080); return pic[0][y0:y1, x0:x1], 0.
        class R:
            def title(self, img, t): return dict(it, mods=[])
            def body(self, img, t, i): i.update(it); return i
        class W: cam = Cam(); names = {}; enabled = True
        W.prices = type('P', (), dict(exact={}, by_name={'Candlemaker': dict(value=.1, name='Candlemaker')})); h = hover.Hover(W, ev.append, dict(language='en', ee2_dir=''), lambda *_: None); h.reader, h.stats, h.table = R(), TradeTest.i if hasattr(TradeTest, 'i') else stats.StatIndex(json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read()), 'en'), dict(uniques={})
        def run(sec):
            for _ in range(int(sec / .05)): clock[0] += .05; h.step(1, clock[0])
        press = [False]; W.prices.maybe = lambda b, n: []
        with mock.patch.object(hover.win, 'clicked', lambda: press[0]), mock.patch.object(hover.win, 'cursor', lambda: cur[0]), mock.patch.object(hover.win, 'rect', lambda w: (0, 0, 1920, 1080)), mock.patch.object(hover.time, 'monotonic', lambda: clock[0]):
            run(1); self.assertEqual([bool(e and e['search']) for e in ev], [False, True]); self.assertEqual(ev[1]['info']['value'], .1); run(1); self.assertEqual(len(ev), 2); pic[0] = np.zeros_like(pic[0]); run(.5); self.assertIsNone(ev[-1])
            pic[0] = TooltipTest().scene(); cur[0] = (1800, 1000); run(1); self.assertEqual(len(ev), 3); h.cfg['check_delay'] = 3; cur[0] = (900, 560); run(2.5); cur[0] = (912, 550); run(.4); self.assertEqual(len(ev), 3); run(.3); self.assertTrue(ev[-1]['search']); self.assertEqual(len(ev), 4)          # waits; a small movement does not start it again
            press[0] = True; h.step(1, clock[0]); press[0] = False; self.assertEqual(ev[-1], 'click'); run(2.8); self.assertEqual(len(ev), 5); run(.5); self.assertEqual(len(ev), 6)          # a click: gone at once, and the time starts again
            pic[0] = np.zeros_like(pic[0]); run(.5); pic[0] = TooltipTest().scene(); cur[0] = (1800, 1000); run(4); self.assertEqual(len(ev), 7)                                       # a header far away from the mouse is no description of an item under it
            pic[0] = TooltipTest().scene(600, 1610, 309); cur[0] = (600, 420); run(4); self.assertEqual(len(ev), 8); e = ev[-1]; self.assertTrue(e['search'] and abs(e['foot'] - 594) < 9 and e['cur'][0] > 1880 and e['keep'] == (), e['tip'])          # at the right edge: of an item on the ground

    def test_ahead(self):
        """While the mouse waits the description is read and the market asked; the card comes after the waiting time, for what is there then."""
        clock, cur, pic, ev, log = [0.], [(900, 560)], [TooltipTest().scene()], [], []; it = TradeTest().item(); T = TradeTest(); T.item()
        class Cam:
            def grab(self, w, r, box=None, *a): x0, y0, x1, y1 = box or (0, 0, 1920, 1080); return pic[0][y0:y1, x0:x1], 0.
        class R:
            def title(self, img, t): log.append(('read', round(clock[0], 2))); return dict(it, mods=[])
            def body(self, img, t, i): i.update(it); return i
        class W: cam = Cam(); names = {}; enabled = True; title_ok = None; prices = type('P', (), dict(exact={}, by_name={}, maybe=lambda *a: []))
        h = hover.Hover(W, ev.append, dict(language='en', ee2_dir='', check_delay=1), lambda *_: None); h.reader, h.stats, h.table = R(), T.i, dict(uniques={}); h.early = lambda e: log.append(('ask', e['key'], round(clock[0], 2))); h.forget = lambda k: log.append(('forget', k))
        def run(sec):
            for _ in range(round(sec / .05)): clock[0] += .05; h.step(1, clock[0])
        with mock.patch.object(hover.win, 'clicked', lambda: False), mock.patch.object(hover.win, 'cursor', lambda: cur[0]), mock.patch.object(hover.win, 'rect', lambda w: (0, 0, 1920, 1080)), mock.patch.object(hover.time, 'monotonic', lambda: clock[0]):
            run(.95); self.assertEqual(ev, []); self.assertEqual([x[0] for x in log], ['read', 'ask']); self.assertLess(log[1][-1], .6); run(.15); self.assertEqual(len(ev), 1); self.assertTrue(ev[0]['search'] and ev[0]['rest'] < .1); self.assertFalse(h.due or h.asked)
            cur[0] = (1500, 300); pic[0] = np.zeros_like(pic[0]); run(.5); self.assertIsNone(ev[-1]); pic[0] = TooltipTest().scene(); cur[0] = (900, 560); run(.6); self.assertEqual(log[2:], [('ask', 1, log[-1][-1])]); cur[0] = (300, 900); pic[0] = np.zeros_like(pic[0]); run(2); self.assertEqual(log[-1], ('forget', 1)); self.assertEqual(len(ev), 2)          # gone before the time was up: no card
            pic[0] = TooltipTest().scene(); cur[0] = (900, 560); run(.6); self.assertTrue(h.due); pic[0] = np.zeros_like(pic[0]); run(.6); self.assertFalse(h.due); self.assertEqual(len(ev), 2); pic[0] = TooltipTest().scene(); run(.8); self.assertEqual(len(ev), 3)          # hidden just then: looked at again
            cur[0] = (100, 100); run(.1); h._gone(); del log[:], ev[:]; cur[0] = (900, 560); run(.6); d = h.due; cur[0] = (911, 552); run(.1); self.assertIs(h.due, d); run(.25); self.assertEqual(ev, []); run(.15); self.assertEqual((len(ev), len(log)), (1, 1), log); ev += [0, 0]          # an unsteady hand: what was read is still good
            h._gone(); h.cfg['check_delay'] = 5; cur[0] = (100, 100); run(.1); del log[:]; cur[0] = (900, 560); t = clock[0]; run(3); self.assertEqual(log, []); run(1.6); self.assertGreater(log[0][-1] - t, 4); self.assertEqual(len(ev), 4); run(.5); self.assertEqual(len(ev), 5)          # a long waiting time: not long before its end

    def test_early(self):
        """The search that was started ahead belongs to the card that comes; a search is not started ahead for a pinned card, nor when many were made."""
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([]); text.use('en'); T = TradeTest(); it = T.item('rare', name='Doom Grip'); s = trade.plan(it, T.i); s['fresh'] = lambda: s; said = []
        class P: rates = dict(exalted=300., chaos=25.); by_name = {}
        m = trade.Market(lambda: 'L', lambda *a: said.append(a), lambda *_: None); c = panel.Panel(overlay.Overlay(dict(unit='div', hide_below_ex=0)), m, lambda: P, dict(check_auto=True, trade_status='securable')); c.note = said.append
        d = dict(key=1, item=it, search=s, info=None, count=1, tip=(1163, 226, 757, 470), cur=(1717, 749), view=((0, 0, 1920, 1080), 1.), keep=(), expect=True, rest=time.monotonic() - 1.); c.early(d); j = m.job; self.assertEqual(j[0], 1); c.early(d); self.assertIs(m.job, j)
        for _ in range(8): m.search.sent()
        c.open(d); self.assertIs(m.job, j); self.assertFalse(c.rest); self.assertTrue(c.busy); c.forget(1); self.assertIs(m.job, j)          # the same question, no second one
        c.answer(1, dict(state='less')); self.assertIn('similar', c.busy); a = dict(state='done', id='q', league='L', total=1, time=time.time(), rows=[dict(amount=1., cur='exalted', who='x', hot=False, time=time.time() - 99, ilvl=1, mods={})]); c.answer(1, dict(a, need=0)); self.assertIn('price of the market after 1', said[-1]); c.shut(); self.assertIsNone(m.job)
        c.early(dict(d, key=2)); self.assertIsNone(m.job); m.search.own.clear(); c.pin = True; c.early(dict(d, key=2)); self.assertIsNone(m.job); c.pin = False; c.early(dict(d, key=2)); c.forget(3); self.assertTrue(m.job); c.forget(2); self.assertIsNone(m.job)
        c.early(dict(d, key=5, info=dict(value=1.))); self.assertIsNone(m.job); s['need'] = 2; m.known['z'] = a; m.less[m._id(s, 'securable')] = 1, 'z'; c.early(dict(d, key=4)); self.assertIsNone(m.job); c.open(dict(d, key=4)); self.assertEqual((c.s['need'], c.ans['total'], c.busy), (1, 1, '')); c.shut()          # answered for fewer conditions before

    def test_unidentified(self):
        """One unique with this base, or one that grants the skill in the description: then it is known. Else all of them are on the card, and a click chooses."""
        from PySide6.QtWidgets import QApplication
        from types import SimpleNamespace as NS
        app = QApplication.instance() or QApplication([]); text.use('en'); t = json.loads(gzip.open(stats.BASE, 'rt', encoding='utf-8').read()); u = lambda n, b, v, **m: dict(kind='u', name=n, base=b, value=v, n=50, mods=m); p = prices.Prices('T ' + self.id(), lambda m: None)
        p._use(dict(items=[u('The Everlasting Gaze', 'Azure Amulet', .003, **{stats.plain('Grants Skill: Level # Blessing of Lunaris'): [3, 19]}), u("Ungil's Harmony", 'Azure Amulet', .001), u('Headhunter', 'Heavy Belt', 300.), u('Waistgate', 'Heavy Belt', .003)], rates=dict(exalted=300., chaos=25.), time=1))
        ix = stats.StatIndex(t, 'en'); skill = ix.lines(['Grants Skill: Level 18 Blessing of Lunaris'], (), ('skill',))[0]; skill.update(kind='skill', ids=[]); self.assertIsNotNone(skill['stat'])

        def look(base, cls, mods=()):
            it = dict(rarity='unique', name=base, base=base, cls=cls, mods=list(mods), props={}, corrupted=False, twice=False, unid_tier=None, identified=False, mirrored=False, sanctified=False); ev = []; pic = TooltipTest().scene(600, 1610, 309)
            h = hover.Hover(NS(prices=p, names={}, enabled=True, cam=NS(grab=lambda w, r, box=None, *a: (pic if box is None else pic[box[1]:box[3], box[0]:box[2]], 0.))), ev.append, dict(language='en', ee2_dir='', check_delay=3), lambda *_: None); h.reader, h.stats, h.table = NS(title=lambda i, q: it, body=lambda i, q, d: d), ix, t; h.panels = NS(dialog=lambda *a: False)
            with mock.patch.object(hover.win, 'rect', lambda w: (0, 0, 1920, 1080)): self.assertTrue(h.look(1, (600, 420)))
            return ev[-1]
        e = look('Azure Amulet', 'Amulet', [skill]); q = trade.query(e['search'])['query']; self.assertEqual((e['item']['name'], e['info']['value'], q['name'], q['type'], q['filters']['misc_filters']['filters']['identified']), ('The Everlasting Gaze', .003, 'The Everlasting Gaze', 'Azure Amulet', dict(option='false')))
        self.assertEqual(look('Azure Amulet', 'Amulet')['item']['name'], "Ungil's Harmony")                       # nothing granted: not the one that does
        e = look('Heavy Belt', 'Belt'); q = trade.query(e['search'])['query']; self.assertNotIn('name', q); self.assertEqual(q['type'], 'Heavy Belt'); self.assertIsNone(e['info']); self.assertIn('Headhunter', [n for n, _ in e['search']['maybe']]); asked = []
        c = panel.Panel(overlay.Overlay(dict(unit='auto', hide_below_ex=0)), NS(look=lambda *a: None, ask=lambda k, s, *a: asked.append(trade.query(s)['query'].get('name')), cancel=lambda k: None, doing=lambda k: False, room=lambda few=False: True), lambda: p, dict(check_auto=True, trade_status='securable'))
        c.open(e); g = c.geometry(); self.assertTrue(g.bottom() < 600 and g.left() > 1400, g); n = [n for n, _ in e['search']['maybe']].index('Headhunter'); c.do(('pick', n)); self.assertEqual((c.it['name'], c.info['value'], c.s['choice']), ('Headhunter', 300., n)); self.assertEqual(c.money(300., True)[1], 'Divine Orb')
        c.answer(e['key'], dict(state='done', id='q', league='L', total=9, need=0, rows=[dict(amount=1., cur='exalted', who=str(k), hot=False, time=time.time() - 99, ilvl=1, mods={}) for k in range(3)])); self.assertTrue(abs(c.geometry().bottom() - g.bottom()) < 3); c.do(('reset',)); self.assertEqual(c.it['name'], 'Headhunter'); c.do(('pick', n)); self.assertEqual((c.it['name'], c.info), ('Heavy Belt', None)); self.assertEqual(asked, [None, 'Headhunter', 'Headhunter', None]); c.shut()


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
                    o.st = dict(rect=(0, 0, 1920, 1080), scale=1., stash=dict(s, tabs=T, today=-1., hist=[[now - i * 900, 5 + i % 7] for i in range(hist)][::-1], age=age), inv=s, session=(-.2, 9000))
                    o.resize(1920, 1080); q = QImage(1920, 1080, QImage.Format_ARGB32); q.fill(0); o.render(q); a = np.frombuffer(q.constBits(), np.uint8).reshape(1080, 1920, 4)[:, 676:976, 3]
                    ys = np.where(a.any(1))[0]; seen += len(ys) > 0; self.assertTrue(not len(ys) or ys.max() < 885, (unit, tabs, int(ys.max()) if len(ys) else 0))
        self.assertGreater(seen, 30)


if __name__ == '__main__': unittest.main()
