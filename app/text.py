"""Every text the program shows, in Thai and English."""
import ctypes

T = {
    'stash_total': ('มูลค่าคลังทั้งหมด', 'Whole stash'), 'no_price_items': ('ไม่มีราคา {} ชิ้น', '{} without a price'),
    'per_tab': ('แยกตามแท็บ (เปิดดูแล้ว {} แท็บ)', 'By tab ({} seen)'), 'top': ('กองที่แพงที่สุด', 'Most valuable'),
    'more_tabs': ('อีก {} แท็บ', '{} more tabs'), 'more': ('อื่น ๆ อีก {} อย่าง', '{} other kinds'),
    'quad': ('แท็บ Quad ยังอ่านไม่ได้ เลยไม่นับรวมค่ะ', 'Quad tabs cannot be read yet and are not counted'),
    'inv_total': ('มูลค่ากระเป๋า', 'Inventory'), 'no_price_slots': ('ไม่มีราคา {} ช่อง', '{} slots without a price'), 'inv_items': ('ของในกระเป๋า', 'In your bags'),
    'session': ('รอบนี้', 'Session'), 'today': ('วันนี้', 'Today'), 'min': ('{} นาที', '{} min'), 'hour': ('{} ชม. {} นาที', '{} h {} min'),
    'days': ('{} วัน', '{} days'), 'hours': ('{} ชม.', '{} h'), 'old': ('ราคาเก่า {}', 'prices are {} old'), 'now': ('ตอนนี้', 'now'),
    'starting': ('กำลังเริ่ม', 'starting'), 'ready': ('พร้อม', 'ready'), 'wait_game': ('รอเปิดเกม', 'waiting for the game'),
    'loading': ('กำลังดึงราคาจาก poe.ninja', 'getting prices from poe.ninja'), 'no_prices': ('ดึงราคาไม่ได้ จะลองใหม่เองค่ะ', 'no prices yet, trying again by itself'),
    'icons': ('กำลังโหลดรูปไอเทม เหลือ {} รูป', 'downloading item pictures, {} left'), 'failed': ('เริ่มไม่สำเร็จ ดู logs', 'could not start, see logs'),
    'price_at': ('ราคาเมื่อ {} · รอบหน้า {}', 'prices from {} · next {}'),
    'show': ('แสดงบนเกม ({})', 'Show on the game ({})'), 'show_ground': ('ราคาของบนพื้น', 'Prices on the ground'), 'show_stash': ('ราคาในคลัง', 'Prices in the stash'), 'card_stash': ('การ์ดมูลค่าคลังทั้งหมด', 'Card: whole stash'), 'card_inv': ('การ์ดมูลค่ากระเป๋า', 'Card: inventory'), 'chip_stash': ('คลัง', 'Stash'), 'chip_inv': ('กระเป๋า', 'Bags'),
    'show_inventory': ('ราคาในกระเป๋า', 'Prices in the inventory'), 'show_offer': ('ราคาในหน้าบรรณาการและร้าน NPC', 'Prices in ritual and NPC windows'), 'show_session': ('กำไรรอบนี้และวันนี้', 'Gain this session and today'), 'show_graph': ('กราฟมูลค่าคลัง', 'Stash value graph'),
    'unit': ('หน่วยราคา', 'Currency'), 'unit_div': ('Divine Orb (ต่ำกว่า 0.01 แสดงเป็น Exalted)', 'Divine Orb (below 0.01 as Exalted)'), 'unit_auto': ('เลือกให้ตามมูลค่า', 'Pick by value'),
    'hide_below': ('ซ่อนป้ายที่ถูกกว่า', 'Hide tags below'), 'hide_none': ('ไม่ซ่อน', 'Show all'),
    'speed': ('ความถี่ในการอ่านจอ', 'Screen reading'), 'normal': ('ปกติ', 'Normal'), 'slow': ('ประหยัดเครื่อง', 'Light on the PC'),
    'refresh_every': ('ดึงราคาเองทุก', 'Get prices every'), 'refresh_now': ('ดึงราคาใหม่ตอนนี้', 'Get prices now'),
    'league': ('ลีก', 'League'), 'auto': ('อัตโนมัติ', 'Automatic'), 'auto_league': ('อัตโนมัติ ({})', 'Automatic ({})'), 'language': ('ภาษา / Language', 'Language / ภาษา'),
    'reset_session': ('เริ่มนับกำไรรอบใหม่', 'Restart the session gain'), 'clear': ('ล้างข้อมูลคลังที่จำไว้', 'Forget the remembered stash'),
    'clear_ask': ('ล้างข้อมูลคลังและกราฟที่จำไว้ แล้วเริ่มนับใหม่จากแท็บที่เปิดดูใช่ไหมคะ?', 'Forget the remembered tabs and the graph, and start again from the tabs you open?'),
    'export': ('ส่งออกรายการของเป็น CSV', 'Export the item list (CSV)'), 'export_empty': ('ยังไม่มีข้อมูลคลังค่ะ เปิดคลังในเกมดูก่อนนะคะ', 'Nothing to export yet: open your stash in the game first.'),
    'autostart': ('เปิดพร้อม Windows', 'Start with Windows'), 'folder': ('เปิดโฟลเดอร์โปรแกรม', 'Open the program folder'), 'quit': ('ออกจากโปรแกรม', 'Quit'),
    'already': ('เปิดอยู่แล้วค่ะ ดูไอคอน Divine Orb ที่มุมขวาล่างข้างนาฬิกา', 'Already running: look for the Divine Orb icon next to the clock.'),
    'hello': ('พร้อมใช้แล้วค่ะ เปิดคลังหรือกระเป๋าในเกมได้เลย ตั้งค่าได้โดยคลิกขวาที่ไอคอนนี้', 'Ready. Open your stash or inventory in the game. Right-click this icon for settings.'),
    'first': ('เปิดครั้งแรก กำลังโหลดราคากับรูปไอเทม รอสักครู่นะคะ', 'First start: downloading prices and item pictures, one moment.'),
    'new_version': ('มีรุ่นใหม่ {} คลิกเพื่อเปิดหน้าดาวน์โหลด', 'Version {} is out. Click to open the download page.'), 'get_version': ('ดาวน์โหลดรุ่นใหม่ {}', 'Download version {}'),
    'auto_update': ('อัปเดตโปรแกรมให้เอง', 'Update by itself'), 'put_in': ('อัปเดตเป็นรุ่น {} ตอนนี้ (ปิดแล้วเปิดใหม่ให้เอง)', 'Update to {} now (closes and opens again)'), 'updated': ('อัปเดตเป็นรุ่น {} แล้วค่ะ', 'Updated to version {}.'),
    'update_ready': ('รุ่น {} พร้อมแล้วค่ะ จะอัปเดตให้เองหลังปิดเกม หรือคลิกที่นี่เพื่ออัปเดตเลย', 'Version {} is ready. It is put in after you close the game, or click here to do it now.'),
    'how': ('วิธีใช้', 'How to use'), 'guide_ok': ('เข้าใจแล้ว', 'Got it'), 'state': ('ตอนนี้:', 'Right now:'),
    'guide': ('<p style="font-size:15px"><b>ทำให้ราคาขึ้นในเกม</b></p><ol><li>รอครั้งแรกสักครู่ โปรแกรมจะโหลดราคาและรูปไอเทมเอง (ราว 13 MB)</li>'
              '<li>ในเกม ไปที่ Options &gt; Graphics แล้วเลือกโหมดหน้าจอเป็น <b>Windowed Fullscreen</b> หรือ Windowed</li>'
              '<li>เปิดคลังแล้ว<b>คลิกดูทีละแท็บ</b> ราคาจะขึ้นเองบนของแต่ละชิ้น แท็บที่เคยเปิดดูแล้วจะรวมอยู่ในมูลค่าคลัง</li></ol>'
              '<p>เวลาส่องไอเทม การ์ดมูลค่าจะหลบให้เอง กด <b>×</b> ที่มุมการ์ดเพื่อปิดการ์ดนั้น ราคาบนของแต่ละชิ้นยังอยู่ ของ rare และของที่ไม่มีราคาใน poe.ninja จะไม่มีป้าย<br>ซ่อนหรือแสดง: <b>{}</b> ในเกม · ตั้งค่า: คลิกขวาที่ไอคอน Divine Orb ข้างนาฬิกา (อาจซ่อนอยู่ใต้ลูกศร ^)</p>',
              '<p style="font-size:15px"><b>How to see prices in the game</b></p><ol><li>Give the first start a moment: prices and item pictures are downloaded (about 13 MB).</li>'
              '<li>In the game, open Options &gt; Graphics and set the display mode to <b>Windowed Fullscreen</b> or Windowed.</li>'
              '<li>Open your stash and <b>click through its tabs once</b>. Prices appear on the items by themselves; every tab you have opened counts towards the total.</li></ol>'
              '<p>The cards step aside while you look at an item. <b>×</b> closes a card, the prices on the items stay. Rares and anything poe.ninja has no price for get no tag.<br>Hide or show: <b>{}</b> in the game · Settings: right-click the Divine Orb icon next to the clock (it may be under the ^ arrow).</p>'),
    'guide_ready': ('พร้อมแล้วค่ะ เปิดคลังในเกมได้เลย', 'Ready. Open your stash in the game.'),
    'bad_fullscreen': ('เกมตั้งเป็น Fullscreen อยู่ ป้ายราคาจะมองไม่เห็นค่ะ เปลี่ยนเป็น Windowed Fullscreen ใน Options > Graphics', 'The game is set to Fullscreen, so prices cannot be seen. Choose Windowed Fullscreen in Options > Graphics.'),
    'bad_language': ('อ่านได้เฉพาะเกมภาษาไทยกับอังกฤษค่ะ ถ้าเกมเป็นภาษาอื่น ราคาจะไม่ขึ้น', 'Only the Thai and the English game can be read. Prices do not show in other languages.'),
    'show_check': ('เช็กราคาตอนชี้ไอเทม', 'Price check on the item under the mouse'), 'check': ('ตั้งค่าการเช็กราคา', 'Price check settings'), 'check_auto': ('ค้นตลาดให้เองตอนชี้', 'Search the market by itself'),
    'check_delay': ('ชี้ค้างนานเท่าไรค่อยขึ้น', 'Wait before it appears'), 'sec': ('{} วินาที', '{} s'), 'at_once': ('ขึ้นทันที', 'At once'),
    'trade_status': ('ค้นจาก', 'Offers to search'), 'securable': ('ของที่ซื้อได้ทันที', 'Instant buyout'), 'available': ('ทันที + ต้องทักคนขาย', 'Instant buyout and in person'), 'offline': ('ทั้งหมด รวมคนที่ออฟไลน์', 'All, also offline'),
    'pin': ('ปักหมุด', 'Pin'), 'pieces': ('{} ชิ้น', '{} pieces'), 'corrupted': ('มีมลทิน', 'Corrupted'), 'worth': ('ราคาตลาดของแบบนี้', 'Market price for one like this'), 'each': ('ชิ้นละ', 'each'),
    'few': ('ราคาประมาณ มีคนแลกน้อย', 'estimate, hardly traded'), 'no_price': ('ไม่มีราคาของชิ้นนี้ค่ะ', 'There is no price for this item.'), 'trade_busy': ('กำลังค้นตลาด…', 'Searching the market…'), 'trade_less': ('ไม่มีที่ตรงทุกข้อ กำลังหาแบบใกล้เคียง…', 'None like it: looking for similar ones…'), 'trade_wait': ('ตลาดจำกัดจำนวนครั้ง ค้นต่อได้ในอีก {}', 'The market limits searches: continues in {}'),
    'trade_error': ('ค้นตลาดไม่สำเร็จ {}', 'The market search failed {}'), 'found': ('เจอ {} ชิ้น', '{} found'), 'found_none': ('ไม่มีใครขายแบบนี้ ลองปิดบางข้อ', 'Nobody sells one like this. Switch some off'),
    'found_none_close': ('ไม่มีใครขายที่ค่าเท่านี้ขึ้นไป', 'Nobody sells one as good as this'), 'loose': ('ลดเกณฑ์', 'Ask for less'), 'as_is': ('ค้นด้วยค่าจริงของไอเทม ไม่ลดเกณฑ์', 'Search with the values of the item itself'),
    'cheapest': ('ถูกสุด {}', 'cheapest {}'), 'resting': ('พักค้นเองชั่วคราว กด "ค้นตลาด" ได้เลย', 'Automatic search is resting: click "Search"'), 'area': ('เลเวลด่าน', 'Area Level'), 'ilvl': ('เลเวลไอเทม', 'Item Level'), 'not_yet': ('ยังไม่ได้ค้นตลาด', 'Not searched yet'), 'any': ('ทั้งหมด', 'any'), 'at_least': ('ต้องตรงอย่างน้อย {} จาก {} ข้อ', 'At least {} of {} must match'),
    'again': ('ค้นใหม่', 'Search again'), 'search': ('ค้นตลาด', 'Search'), 'open_site': ('เปิดเว็บเทรด', 'Open trade site'), 'reset': ('คืนค่าเดิม', 'Reset'), 'listed': ('ลงไว้ {}', '{} ago'), 'hot': ('มีคนต้องการสูง', 'In demand'),
    'not_corrupted': ('ไม่มีมลทิน', 'Not corrupted'), 'only_corrupted': ('มีมลทิน', 'Corrupted'), 'unidentified': ('ยังไม่ตรวจสอบ', 'Unidentified'), 'more': ('อีก {} ข้อ', '{} more'), 'fewer': ('ย่อ', 'Fewer'),
    'maybe': ('เป็นได้ {} แบบ กดชื่อเพื่อดูราคาของแบบนั้น', 'Can be {} things: click one for its price'), 'unknown_price': ('ไม่มีราคา', 'no price'),
    'dps': ('DPS รวม', 'Total DPS'), 'pdps': ('DPS กายภาพ', 'Physical DPS'), 'edps': ('DPS ธาตุ', 'Elemental DPS'), 'aps': ('โจมตีต่อวินาที', 'Attacks per Second'), 'crit': ('โอกาสคริติคอล %', 'Critical Hit Chance %'), 'block': ('โอกาสบล็อค %', 'Block chance %'),
    'spirit': ('พลังวิญญาณ', 'Spirit'), 'quality': ('คุณภาพ %', 'Quality %'), 'tier': ('ระดับศิลานำทาง', 'Waystone Tier'), 'unid_tier': ('ระดับ (ยังไม่ตรวจสอบ)', 'Tier (unidentified)'), 'ar': ('ค่าเกราะ', 'Armour'), 'ev': ('อัตราการหลบหลีก', 'Evasion'), 'es': ('โล่พลังงาน', 'Energy Shield'), 'ward': ('วอร์ดอักขระ', 'Runic Ward'),
    'csv_head': ('แท็บ,ไอเทม,จำนวน,ราคาต่อชิ้น (div),รวม (div),รวม (ex)', 'Tab,Item,Count,Each (div),Total (div),Total (ex)'), 'bags': ('กระเป๋า', 'Inventory'),
}
_lang = 0


def use(lang):
    """'th', 'en' or 'auto' (Thai on a Thai Windows)."""
    global _lang
    if lang == 'auto': lang = 'th' if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x1E or ctypes.windll.kernel32.GetUserDefaultLCID() & 0x3FF == 0x1E else 'en'
    _lang = 0 if lang == 'th' else 1


def t(key, *a): return T[key][_lang].format(*a) if a else T[key][_lang]


def span(sec):
    """A rough length of time: 25 min, 3 h, 2 days."""
    return t('min', int(sec // 60)) if sec < 5400 else t('hours', round(sec / 3600)) if sec < 129600 else t('days', round(sec / 86400))
