EE2 Price Overlay
แสดงมูลค่าของใน Path of Exile 2 บนหน้าจอเกม จากราคา poe.ninja
(English below)

เปิดใช้
  1. เปิด "EE2 Price Overlay" จากเดสก์ท็อปหรือ Start จะมีไอคอน Divine Orb ข้างนาฬิกา
     ครั้งแรกใช้เวลาสักครู่เพื่อโหลดราคาและรูปไอเทม (ราว 13 MB)
  2. ตั้งเกมเป็น Windowed Fullscreen หรือ Windowed (แบบ Fullscreen จะมองไม่เห็นป้ายราคา)
  3. เปิดคลังในเกม แล้วคลิกดูทีละแท็บ ราคาจะขึ้นเองบนของแต่ละชิ้น
     แท็บที่เคยเปิดดูแล้วจะรวมอยู่ในมูลค่าคลัง ส่วนกระเป๋าเปิดแล้วเห็นราคาได้เลย

  ถ้าราคาไม่ขึ้น ให้คลิกขวาที่ไอคอน Divine Orb แล้วเลือก "วิธีใช้" จะบอกว่าตอนนี้ติดอะไรอยู่

  Ctrl+Shift+E         ซ่อนหรือแสดงระหว่างเล่น
  คลิกขวาที่ไอคอน       ตั้งค่าทุกอย่าง เมนูเปิดค้างไว้ให้เลือกหลายอย่างได้ คลิกที่อื่นเพื่อปิด

แสดงอะไรบ้าง
  - ชี้เมาส์ค้างบนไอเทม 1 วินาที การ์ดเช็กราคาขึ้นเอง ไม่ต้องกดปุ่ม (ดูหัวข้อถัดไป)
  - ราคาข้างป้ายของที่ตกบนพื้น
  - ราคาในแต่ละช่องของคลังและกระเป๋า
  - ราคาบนของรางวัลให้เลือกในหน้าบรรณาการ (Ritual) และของในร้าน NPC
  - ราคาทุกแถวในหน้าชุดรูปอักขระ ขึ้นพร้อมกันทันทีที่เปิด คิดตามจำนวนแล้ว (3x = ราคารวม 3 ชิ้น)
    แถวที่เคยอ่านแล้วจะถูกจำไว้ในเครื่อง (data\rows.npz) เปิดครั้งต่อไปราคาจึงขึ้นทันที
    แถวที่เป็นสกิล หินเสริม ของยูนิคแบบสุ่ม และกองเวรีเซียม ไม่มีป้าย เพราะ poe.ninja ไม่มีราคาของพวกนี้
  - ราคาข้างป้าย "รางวัลที่ทำนายไว้" บนแผนที่โลก ตอนเลือกแผนที่ให้พิธีกรรมต่อกัน (Rite of the Nameless) คิดตามจำนวนแล้ว (Chaos Orb 4 ชิ้น = ราคารวม 4 ชิ้น)
    ถ้าอ่านจำนวนไม่แน่ใจ จะไม่ขึ้นราคา ชื่อที่เคยอ่านแล้วจะถูกจำไว้ในเครื่อง (data\bounty.npz)
  - ราคาต่อ 1 ชิ้น บนไอคอนทุกช่องในหน้าเลือกเงินตราตอนแลกค่าเงิน ชื่อที่เคยอ่านแล้วจะถูกจำไว้ในเครื่อง (data\words.npz) ครั้งต่อไปราคาจึงขึ้นทันที
  - มูลค่าคลังทั้งหมด แยกตามแท็บ กองที่แพงที่สุด และราคาที่ขึ้นลงใน 7 วัน
  - กราฟมูลค่าคลังย้อนหลัง กำไรวันนี้ และกำไรรอบนี้
  - มูลค่ากระเป๋า
  - เวลาส่องไอเทม การ์ดมูลค่าจะหลบให้เอง
  - เวลาเปิดร้านค้า หน้าแลกเปลี่ยนเงิน หรือหน้าต่างกลางจอ การ์ดจะหลบไปเหลือเป็นปุ่มเล็กในช่องว่างของคลังและกระเป๋า
    ถ้ากางรายการแท็บข้างคลังอยู่ การ์ดคลังจะเลื่อนไปทางขวาแทน
  - วางเมาส์บนการ์ด การ์ดจะจางให้เห็นของข้างหลัง
  - กด × ที่มุมการ์ดเพื่อปิดการ์ดนั้น ราคาบนของแต่ละชิ้นยังอยู่ กดปุ่มเล็กเพื่อเปิดกลับ หรือเปิดปิดในเมนูก็ได้
  - ส่งออกรายการของทั้งหมดเป็นไฟล์ CSV เปิดใน Excel ได้

เช็กราคาตอนชี้ไอเทม
  ชี้อุปกรณ์ชิ้นไหนก็ได้ (unique, rare, magic หรือของขาว) ค้างไว้ 1 วินาที (เปลี่ยนได้ในเมนู ตั้งแต่ขึ้นทันทีถึง 5 วินาที) โปรแกรมจะอ่านและถามตลาดให้ตั้งแต่ระหว่างที่รอ โดยอ่านค่าบนไอเทม และค้นของที่ใกล้เคียงในเว็บเทรดทางการให้
  ของที่มีราคากลางอย่าง currency จะขึ้นราคาจาก poe.ninja ทั้งต่อชิ้นและทั้งกอง
  - คลิกที่บรรทัด = เปิดหรือปิดเงื่อนไขนั้น
  - ปุ่ม - + หรือล้อเมาส์ = ปรับค่าที่ต้องการ คลิกที่ตัวเลข = เท่าของชิ้นนี้พอดี หรือค่าใดก็ได้
  - ค้นด้วยค่าจริงบนไอเทม (เท่านี้ขึ้นไป) ติ๊ก stat ทุกข้อที่แสดงไว้ให้ และทุกข้อที่ติ๊กต้องตรง ไม่ลดเกณฑ์ให้เอง
    ที่ไม่ติ๊กคือรูนที่ใส่เพิ่ม และข้อที่ซ่อนไว้ใน "อีก ... ข้อ" (เช่น ค่าที่เท่ากันทุกชิ้นของยูนีคนั้น)
    ถ้าเจอน้อยกว่า 3 ชิ้น จะมีปุ่ม "ลดเกณฑ์" ให้กด: ลดค่าลง 10% และถ้ายังไม่เจอจะลดจำนวนข้อ
    อยากให้เลือกข้อและลดค่าแบบ Exiled Exchange 2 ทุกครั้ง เอาเครื่องหมายหน้า "ค้นด้วยค่าจริงของไอเทม ไม่ลดเกณฑ์" ในเมนูตั้งค่าการเช็กราคาออก
  - "ต้องตรงอย่างน้อย" = ไม่ต้องตรงทุกข้อก็ได้ กด - เพื่อลดจำนวนข้อ
  - ขีดใต้ตัวเลขของ unique บอกว่าค่านี้ดีแค่ไหนเมื่อเทียบกับที่เป็นไปได้
  - คลิกในเกมเมื่อไร การ์ดจะหลบให้ทันที และไม่ขึ้นตอนเปิดหน้าต่างขายให้ NPC หรือหน้าต่างตั้งราคาขาย
  - ในหน้าบรรณาการ ชี้รางวัลค้างไว้ การ์ดเช็กราคาจะขึ้นข้างหน้าต่าง ไม่ทับช่องของ ส่วนในร้าน NPC มีแค่ป้ายราคาบนของ
  - ในตลาดของเกม ชี้ที่ชิ้นไหนในรายการ การ์ดจะเช็กเฉพาะชิ้นนั้น ชิ้นล่างสุดที่เห็นไม่ครบต้องเลื่อนให้เห็นก่อน
  - "ปักหมุด" ให้การ์ดค้างไว้แม้คลิกในเกม เช่นอยากดูราคาระหว่างตั้งขาย คลิกขวาบนการ์ดเพื่อปิด
  ราคาที่ขึ้นเป็นค่ากลางของรายการที่ถูกที่สุด 10 ผู้ขาย เป็นราคาตั้งขาย ไม่ใช่ราคาที่ขายได้จริง
  เว็บเทรดจำกัดจำนวนครั้งที่ค้นได้ (ราว 30 ครั้งต่อ 5 นาที นับรวมกับ Exiled Exchange 2 ถ้าเกินจะถูกพักหลายนาที)
  โปรแกรมจึงเว้นจังหวะให้เอง และการ์ดจะบอกว่าต้องรออีกนานเท่าไร
  ถ้าชี้หลายชิ้นติดกัน (ค้นเกิน 6 ครั้งใน 5 นาที หรือ 4 ครั้งตอนเปิดตลาดหรือร้านในเกม) การ์ดจะพักค้นเอง กดปุ่ม "ค้นตลาด" บนการ์ดได้เสมอ
  ของที่ไม่มีใน poe.ninja แต่ขายกันในตลาด เช่น Inscribed Ultimatum จะค้นจากเว็บเทรดให้ ส่วน skill gem ที่ตัดแล้วกับ quest item ไม่มีราคา
  อยากประหยัดโควตา ปิด "ค้นตลาดให้เองตอนชี้" ในเมนู แล้วกดปุ่มค้นบนการ์ดเฉพาะชิ้นที่อยากรู้

ราคาอัปเดตเอง
  ตราบใดที่โปรแกรมเปิดอยู่ จะดึงราคาใหม่จาก poe.ninja เองทุก 15 นาที แม้ไม่ได้เปิดเกม
  เปลี่ยนเป็น 10, 30 หรือ 60 นาทีได้ในเมนู ถ้าเน็ตหลุดจะลองใหม่เองจนกว่าจะได้
  ระหว่างรอราคาใหม่ ราคาเก่ายังแสดงอยู่ตลอด แล้วเปลี่ยนเป็นราคาใหม่เองเมื่อโหลดเสร็จ
  (poe.ninja เองเปลี่ยนราคาอย่างมากทุก 10 นาที ดึงถี่กว่านั้นไม่ช่วย)
  เมื่อขึ้นลีกใหม่ โปรแกรมจะเปลี่ยนลีกให้เอง หรือเลือกเองในเมนู

โปรแกรมอัปเดตเอง (ตั้งแต่รุ่น 1.11)
  ไม่ต้องโหลดตัวติดตั้งใหม่ทุกครั้ง โปรแกรมดูว่ามีรุ่นใหม่ไหมตอนเปิดและทุก 6 ชั่วโมง ถ้ามีจะโหลดไว้ก่อน (ราว 65 MB ระหว่างเล่นจะโหลดช้า ๆ)
  แล้วติดตั้งให้เองหลังปิดเกม 1 นาที หรือตอนเปิดโปรแกรมครั้งถัดไป จะเห็นหน้าต่างติดตั้งเล็ก ๆ แป๊บเดียว แล้วโปรแกรมเปิดกลับมาเอง
  อยากอัปเดตทันที คลิกขวาที่ไอคอนแล้วเลือก "อัปเดตเป็นรุ่น ..." การตั้งค่าและข้อมูลคลังยังอยู่ครบ แต่กำไร "รอบนี้" เริ่มนับใหม่
  โหลดจากหน้า Releases ของโปรเจกต์บน GitHub เท่านั้น และเทียบ SHA-256 ก่อนติดตั้งทุกครั้ง ถ้าติดตั้งไม่สำเร็จจะกลับไปใช้รุ่นเดิม
  ไม่อยากให้อัปเดตเอง เอาเครื่องหมายหน้า "อัปเดตโปรแกรมให้เอง" ในเมนูออก แบบ zip (Portable) จะบอกว่ามีรุ่นใหม่ แต่ต้องโหลดเอง

สิ่งที่ควรรู้
  - เครื่องหมาย ~ คือราคาประมาณ ใช้กับ unique และ tablet โดยคิดจากแบบที่ถูกที่สุด และใช้กับของที่แทบไม่มีคนแลก โดยคิดจากค่ากลาง 4 วันล่าสุด
  - ป้ายราคาบนช่องคลังและบนพื้นใช้ poe.ninja ของ rare และ waystone จึงไม่มีป้าย ให้ชี้เพื่อค้นตลาดแทน
  - ยูนีคที่ยังไม่ตรวจสอบบนพื้นมีป้ายราคาด้วย ถ้าเป็นได้ชิ้นเดียวจะขึ้นราคาเดียว ถ้าเป็นได้หลายชิ้นจะขึ้นราคาต่ำสุดถึงสูงสุด
    ชี้ค้างไว้ การ์ดจะบอกชื่อหรือรายชื่อที่เป็นได้ โดยขึ้นเหนือกล่องคำอธิบายทางขวาของจอ
  - ยอดรวมนับเฉพาะแท็บที่เคยเปิดดู แท็บ Gem ต้องเลื่อนดูให้ครบ
  - ยังอ่านแท็บ Quad ไม่ได้ และไม่แสดงราคาในคลังกิลด์
  - ใช้กับเกมภาษาไทยและอังกฤษ ทดสอบจริงแล้วกับเกมภาษาไทยที่จอ 1920x1080
  - ไม่ต้องมี Exiled Exchange 2 ก็ใช้ได้ ถ้ามี จะอ่านชื่อไอเทมกับชื่อลีกจากที่นั่น
    โดยไม่แก้ไฟล์ของ EE2 เลย EE2 อัปเดตแล้วโปรแกรมนี้จึงไม่หาย

โปรแกรมทำอะไรกับเกม
  ดูเฉพาะภาพบนหน้าจอเกม ตำแหน่งเมาส์ และเมาส์ถูกคลิกหรือไม่ ไม่อ่านหน่วยความจำ ไม่แก้ไฟล์เกม และไม่กดปุ่มหรือคลิกแทนผู้เล่น
  ข้อมูลคลังเก็บไว้ในเครื่องนี้เท่านั้น โปรแกรมติดต่อเพียง poe.ninja (ราคา) เว็บเทรดทางการ
  (www.pathofexile.com ส่งเฉพาะเงื่อนไขที่ค้น ไม่ใช้บัญชีของคุณ) เว็บรูปของเกม (web.poecdn.com) และ GitHub (ดูและโหลดรุ่นใหม่ ปิดได้ที่ check_updates ใน config.json)
  เป็นงานของแฟนเกม ไม่เกี่ยวข้องกับ Grinding Gear Games

ถอนออก
  Settings > Apps > EE2 Price Overlay > Uninstall (แบบ zip ให้ปิดโปรแกรมแล้วลบโฟลเดอร์)

----------------------------------------------------------------------------------------------

Shows what your items are worth on top of Path of Exile 2, with prices from poe.ninja.

Start
  1. Start "EE2 Price Overlay". A Divine Orb icon appears next to the clock. The first start takes a moment:
     prices and item pictures are downloaded (about 13 MB).
  2. Set the game to Windowed Fullscreen or Windowed (nothing can be drawn over exclusive Fullscreen).
  3. Open your stash in the game and click through its tabs once. Prices appear on the items by themselves, and every
     tab you have opened counts towards the total. The inventory is read whenever it is open.

  No prices? Right-click the Divine Orb icon and choose "How to use": it says what is missing right now.

  Ctrl+Shift+E               hide or show while playing
  Right-click the icon       all settings (the menu stays open while you change them), and Quit

Price check
  Rest the mouse on an item for a second (0 to 5 in the menu): a card with its price appears, no key needed. The item is read and the market asked while the mouse still waits. For gear of any rarity the program
  reads the stats from the picture and searches the official trade site for similar ones. Currency and the like show the
  poe.ninja price, each and for the whole stack.
  - Click a line to switch that condition on or off.
  - "-", "+" or the mouse wheel change the value; a click on the number means exactly this roll, or any.
  - The search asks for the values of the item itself or better. All stats that are shown are switched on and have to match;
    not runes you put in, and not what is hidden behind "... more" (such as values that are the same on every copy of a unique).
    With fewer than 3 results there is a button "Ask for less": 10% lower, and for
    fewer conditions when there is still nothing. To have the conditions picked as Exiled Exchange 2 does it, switch off "Search with the values of the item itself" in the menu.
  - "At least" lets some conditions fail.
  - The bar under a unique's stat shows how good the roll is.
  - In the rewards of a ritual the card stands beside the window. In the shop of an NPC there are only the tags on the items.
  - The card goes away as soon as you click in the game, and stays away while you sell to an NPC or
    the window for the price of a sale is open.
  - In the market of the game the card is about the item of the list the mouse is on. Scroll until all of it can be seen.
  - "Pin" keeps the card open even then, a right-click on the card closes it.
  The price is the middle of the ten cheapest sellers: asking prices, not sales. The trade site allows only so many
  searches (about 30 in 5 minutes, together with Exiled Exchange 2; more than that and it stops you for minutes), so the
  program paces itself and the card says how long to wait. After 6 searches in 5 minutes (4 while the market or a shop of
  the game is open) it no longer searches by itself; the "Search" button on the card always works. White gear and things
  poe.ninja does not list, such as Inscribed Ultimatum, are searched as well; cut skill gems and quest items have no price. To save them, switch off
  "Search the market by itself" in the menu and press the search button on the card.

Prices update by themselves
  While the program is open it gets new prices from poe.ninja every 15 minutes, with or without the game (10, 30 or
  60 in the menu). After a failure it tries again by itself. A new league is picked up automatically.
  The old prices stay on the screen until the new ones are ready.

The program updates by itself (since 1.11)
  It looks for a new version when it starts and every 6 hours, downloads it (about 65 MB, slowly while you play) and puts it in
  one minute after you close the game, or the next time the program starts. A small window shows the progress, then the program
  opens again. To have it at once, right-click the icon and choose "Update to ...". Settings and stash data stay; the gain of
  this session starts again. Only files from the releases of this project on GitHub are used, and their SHA-256 is compared
  first. When an update fails, the old version stays. Switch it off with "Update by itself" in the menu. The portable copy
  only tells you that there is a new version.

Good to know
  - "~" marks an estimate: uniques and tablets are counted as their cheapest version,
    and things that hardly anybody trades with the middle price of the last four days.
  - The value cards step aside while you look at an item, and while a shop, the currency exchange or another window is open in
    the middle. What is left is a small button with the total, in an empty strip of the stash and the inventory. With the list
    of all tabs open, the stash card moves to the right of it. Rest the mouse on a card to see through it.
  - Items to choose from in a ritual and in the shops of NPCs get tags as well, as far as poe.ninja has a price for them.
  - The list of rune combinations shows the price of every row at once, for the whole stack (3x = the price of three). Rows with
    skills, supports, a random unique or a pile of Verisium have none: poe.ninja does not list them.
    Rows are remembered in data\rows.npz, so the next time their prices are there at once.
  - The window in which a currency is chosen for the currency exchange shows the price of one piece on every icon. Names are read once and kept in data\words.npz, so the next time the prices are there at once.
  - The × of a card closes it; the prices on the items stay. The small button or the menu brings it back.
  - The tags in the stash and on the ground use poe.ninja, so rares and waystones have none: point at them instead.
  - An unidentified unique on the ground gets a tag too: one price when only one unique has that base, else the lowest and
    the highest. Point at it, and the card names it or lists what it can be. The card stands above the description at the right.
  - The total covers the tabs you have opened. Scroll through a gem tab once. Quad tabs and the guild stash are not read.
  - Works with the Thai and the English game. Tried in the real game only in Thai at 1920x1080.
  - Exiled Exchange 2 is optional. When it is installed, item names and the league are read from it; its files are never changed.

What it does with the game
  It only looks at the picture of the game window, where the mouse is, and whether it is clicked. It does not read the game's memory, change its files, or press keys
  or click for you. What it learns about your stash stays on this PC. It contacts poe.ninja (prices), the official
  trade site (www.pathofexile.com, only the conditions searched for, without your account), web.poecdn.com (item pictures) and GitHub (new versions; turn off with check_updates in config.json).
  Fan project, not affiliated with Grinding Gear Games.
