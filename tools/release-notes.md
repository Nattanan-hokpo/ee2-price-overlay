**ติดตั้ง:** โหลด `EE2-Price-Overlay-Setup-1.13.0.exe` แล้วเปิด (ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ และไม่ต้องมี Exiled Exchange 2) ถ้ามีรุ่นเก่าอยู่ ติดตั้งทับได้เลย การตั้งค่าและข้อมูลคลังยังอยู่

ใหม่ใน 1.13: เช็กราคาด้วยค่าจริงของไอเทม
- เดิมลดค่าทุก stat ลง 10% และบางชิ้นยอมให้ตรงไม่ครบทุกข้อ ราคาจึงมาจากของที่ด้อยกว่า ตอนนี้ค้นด้วยค่าบนไอเทมขึ้นไป ติ๊ก stat ให้ครบทุกข้อ และทุกข้อที่ติ๊กต้องตรง
- ถ้าเจอน้อยกว่า 3 ชิ้น มีปุ่ม "ลดเกณฑ์" ให้กดเอง ใครชอบแบบเดิมปิดได้ในเมนูตั้งค่าการเช็กราคา
- Byrnabas, Splinter of Lorrata และ The Road Warrior ค้นตลาดได้แล้ว เดิมสะกดชื่อไม่ตรงกับเว็บเทรด

ใหม่ใน 1.12: ราคาบนแผนที่โลก
- ตอนเลือกแผนที่ให้พิธีกรรมต่อกัน (Rite of the Nameless) ป้าย "รางวัลที่ทำนายไว้" มีราคาอยู่ข้างๆ คูณจำนวนให้แล้ว เช่น Chaos Orb 4 ชิ้น คือราคารวม 4 ชิ้น
- เลื่อนแผนที่แล้วราคาเลื่อนตาม ถ้าอ่านจำนวนไม่แน่ใจจะไม่ขึ้นราคา ดีกว่าแสดงผิด
- ทดสอบกับภาพจากเกมภาษาไทย ภาษาอังกฤษยังไม่เคยลองกับเกมจริง

แก้ใน 1.11.2: ราคาเพี้ยนของชิ้นที่แทบไม่มีคนแลก
- Regal Shard เคยขึ้นชิ้นละ 168 Ex เพราะ poe.ninja ใช้ราคาจากการแลกแปลกๆ ครั้งเดียว ตอนนี้เศษที่ราคาเชื่อไม่ได้คิดจากก้อนเต็มหาร 10
- ชิ้นที่มีคนแลกน้อยใช้ค่ากลางของ 4 วันล่าสุด และมี ~ นำหน้าราคา
- ชิ้นที่เพิ่งมีคนแลกแค่วันสองวันและน้อยชิ้น ไม่แสดงราคา ดีกว่าแสดงผิด

แก้ใน 1.11.1: หน้าชุดรูปอักขระ
- ถ้าแถวบนสุดเป็นแถวสองชั้น (รูน 6 ตัวขึ้นไป) ราคาของแถวนั้นมักไม่ขึ้น ตอนนี้ขึ้นแล้ว
- ป้ายราคาเป็นราคารวมทั้งกองเสมอ เช่น 2x ก็คูณสองให้แล้ว

ใหม่ใน 1.11: โปรแกรมอัปเดตเอง
- **ถ้ายังใช้รุ่น 1.10 หรือเก่ากว่า ต้องโหลดเองอีกครั้งเดียว** หลังจากนี้รุ่นใหม่จะมาเอง โปรแกรมโหลดไว้ให้ เทียบ SHA-256 แล้วติดตั้งหลังปิดเกม 1 นาที หรือตอนเปิดโปรแกรมครั้งถัดไป
- อยากได้ทันที คลิกขวาที่ไอคอนแล้วเลือก "อัปเดตเป็นรุ่น ..." ถ้าไม่อยากให้อัปเดตเอง ปิดได้ในเมนูเดียวกัน
- ถ้าติดตั้งไม่สำเร็จ โปรแกรมกลับไปใช้รุ่นเดิมและเปิดให้เอง
- แบบ Portable จะบอกว่ามีรุ่นใหม่ แต่ต้องโหลดเอง

แก้ใน 1.11: หน้าชุดรูปอักขระ
- แถวที่ใช้รูน 6 ตัวขึ้นไป ชื่อของรางวัลอยู่คนละบรรทัดกับรูน เดิมไม่มีราคา ตอนนี้ขึ้นแล้ว
- บางแถวราคาหาย เพราะอ่านเลข 1 เป็นตัว I ตอนนี้อ่านซ้ำหลายขนาดจนแน่ใจ
- ชื่อที่ลงท้ายด้วย "ชั้นสูง" บางครั้งถูกตัดเหลือชื่อสั้น ราคาจึงผิดชิ้น แก้แล้ว
- แถวที่เคยอ่านแล้วถูกจำไว้ในเครื่อง ปิดเปิดโปรแกรมใหม่ราคาก็ขึ้นทันที
- จอที่ปรับมืดหรือสว่างกว่าปกติก็อ่านได้

แก้ใน 1.11: ตอนดึงราคาใหม่
- เดิมทุกครั้งที่ราคาใหม่มา โปรแกรมหยุดอ่านจอ 1-2 วินาที และต้องอ่านป้ายบนพื้นใหม่หมด ตอนนี้ราคาเก่าค้างแสดงไว้ แล้วเปลี่ยนเป็นราคาใหม่เมื่อพร้อม

ต่างจาก Exiled Exchange 2: จำนวนรูใส่รูนอ่านจากภาพไม่ได้ จึงไม่ใส่ในเงื่อนไข ถ้าม็อดสองอันรวมเป็นบรรทัดเดียว tier อาจเดาผิดเล็กน้อย และจิวเวลหรือไม้กายสิทธิ์ที่ Exiled Exchange 2 ไม่ติ๊กอะไรให้ โปรแกรมนี้จะติ๊กม็อดของชิ้นนั้นให้

ข้อจำกัด: ยังอ่านแท็บ Quad ไม่ได้ และทดสอบในเกมจริงแล้วเฉพาะภาษาไทยที่ 1920x1080

ไฟล์ไม่มีลายเซ็นผู้เผยแพร่ Windows อาจเตือน และเครื่องที่เปิดกฎป้องกัน ransomware ขั้นสูงของ Defender จะบล็อก (Access is denied)

---
**New in 1.13:** a price check asks for the values of the item itself, with all its stats switched on. Before, every value was lowered by 10% and some items did not have to match in all lines, so the price came from worse items. With fewer than 3 results, the button "Ask for less" does it the old way; the menu can make that the rule again. Byrnabas, Splinter of Lorrata and The Road Warrior are found on the trade site now: their names were spelled differently.

**New in 1.12:** prices on the world map. While you choose the maps of a Rite of the Nameless, every Foretold Bounty has its price beside it, for the whole stack (4 Chaos Orbs = the price of four), and it moves with the map. A count that cannot be read for certain gets no price. Tried with pictures of the Thai game; the English one has not been tried in the real game.

**Fixed in 1.11.2:** wrong prices of things that hardly anybody trades. One odd trade on poe.ninja made a Regal Shard worth 168 Exalted Orbs. A shard whose own price says nothing now counts as a tenth of its orb, other thinly traded things get the middle of their last four days, with a ~ in front, and what was traded only on a day or two and in small numbers has no price.

**Fixed in 1.11.1:** in the list of rune combinations, the first row often had no price when it was two lines high (six runes or more). A price is always that of the whole stack: "2x" is counted twice.

**New in 1.11:** the program updates by itself. From 1.10 or older, download it one last time; after that a new one is loaded in the background, compared with its SHA-256, and put in one minute after you close the game or at the next start of the program. "Update to ..." in the menu does it at once, and the same menu switches it off. When an update fails, the old version is put back and opened again. The portable copy only tells you that there is a new version.

**Fixed in 1.11:** in the list of rune combinations, rows with six runes or more have the reward on a line of its own below the runes. These rows had no price. A "1x" read as "IXx" no longer costs a row its price, a name with marks above its letters is no longer cut short (which gave the price of another item), rows are remembered after a restart, and dark or bright screens work too.

**Fixed in 1.11:** when new prices arrive the old ones stay on the screen until the new ones are ready. Before, the program stopped reading for one or two seconds every 15 minutes and had to read all labels on the ground again.

Different from Exiled Exchange 2: the number of rune sockets cannot be read from the picture, the tier can be off a little when two modifiers share one line, and where Exiled Exchange 2 switches nothing on (jewels, wands) the modifiers of the item are switched on here.

Quad tabs cannot be read yet; tried in the real game only in Thai at 1920x1080. The files are not code-signed: Windows may warn, and PCs with Defender's advanced ransomware rule block the program ("Access is denied").
