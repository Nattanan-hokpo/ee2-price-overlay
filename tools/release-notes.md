**ติดตั้ง:** โหลด `EE2-Price-Overlay-Setup-1.8.1.exe` แล้วเปิด (ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ และไม่ต้องมี Exiled Exchange 2) ถ้ามีรุ่นเก่าอยู่ ติดตั้งทับได้เลย การตั้งค่าและข้อมูลคลังยังอยู่

ใหม่ใน 1.8: ราคาขึ้นไวขึ้นตอนชี้ไอเทม
- เดิมต้องชี้ค้าง 3 วินาทีก่อน โปรแกรมถึงเริ่มอ่านและค้นตลาด ตอนนี้ชี้ค้าง 1 วินาที และอ่านกับค้นให้ระหว่างที่รอ จากที่ลองกับของชิ้นเดียวกัน ราคาตลาดขึ้นใน 1.7 วินาทีจากเดิม 4.8 และชิ้นที่ต้องค้นสองรอบ 2.9 วินาทีจากเดิม 5.9
- อ่านคำอธิบายไอเทมเร็วขึ้นกว่าเท่าตัว และใช้ CPU น้อยลง
- เลือกเวลาชี้ค้างได้ในเมนู มีครึ่งวินาทีเพิ่มแล้ว ใครตั้งไว้ 3 วินาที (ค่าเดิมของโปรแกรม) จะเปลี่ยนเป็น 1 วินาทีให้ครั้งเดียว ถ้าชอบแบบเดิมเลือกกลับได้
- ถ้าไม่มีของที่ตรงทุกข้อ การ์ดจะบอกว่ากำลังหาแบบใกล้เคียง
- 1.8.1: มือขยับเมาส์นิดหน่อยระหว่างรอไม่ต้องอ่านใหม่แล้ว และลดจำนวนครั้งที่ค้นตลาดเอง (ไม่เกิน 6 ครั้งใน 5 นาที และ 9 ครั้งใน 10 นาที) เพื่อไม่ให้เว็บเทรดสั่งพัก 10 นาที ครบแล้วกดปุ่ม "ค้นตลาด" บนการ์ดเองได้

ใหม่ใน 1.7: ของที่ยังไม่ตรวจสอบบนพื้น
- แก้การชี้ของบนพื้นแล้วราคาไม่ขึ้น การ์ดจะขึ้นเหนือกล่องคำอธิบายทางขวาของจอ ไม่บังกลางจอ
- ยูนีคที่ยังไม่ตรวจสอบ: ถ้าเป็นได้ชิ้นเดียวการ์ดจะบอกชื่อและราคาเลย ถ้าเป็นได้หลายชิ้นจะมีรายชื่อพร้อมราคาให้กดเลือก
- ยูนีคที่ยังไม่ตรวจสอบบนพื้นมีป้ายราคาข้างชื่อแล้ว ถ้าเป็นได้หลายชิ้นจะขึ้นราคาต่ำสุดถึงสูงสุด

ต่างจาก Exiled Exchange 2: จำนวนรูใส่รูนอ่านจากภาพไม่ได้ จึงไม่ใส่ในเงื่อนไข ถ้าม็อดสองอันรวมเป็นบรรทัดเดียว tier อาจเดาผิดเล็กน้อย และจิวเวลหรือไม้กายสิทธิ์ที่ Exiled Exchange 2 ไม่ติ๊กอะไรให้ โปรแกรมนี้จะติ๊กม็อดของชิ้นนั้นให้

ข้อจำกัด: ยังอ่านแท็บ Quad ไม่ได้ และทดสอบในเกมจริงแล้วเฉพาะภาษาไทยที่ 1920x1080

ไฟล์ไม่มีลายเซ็นผู้เผยแพร่ Windows อาจเตือน และเครื่องที่เปิดกฎป้องกัน ransomware ขั้นสูงของ Defender จะบล็อก (Access is denied)

---
**New in 1.8:** the price check is quicker. The card used to wait three seconds and only then began to read the item and to ask the market; now it waits one second and does both meanwhile. Tried on the same items, the market price came after 1.7 seconds instead of 4.8, and after 2.9 instead of 5.9 where two searches were needed. Reading an item takes less than half the time and less of the processor. The waiting time is in the menu, half a second is new; a setting of three seconds (the old default) is changed to one, once. 1.8.1: a small movement of the mouse while it waits no longer starts the reading again, and the program searches by itself less often (at most 6 times in five minutes and 9 in ten), so that the trade site does not stop it for ten minutes; the button on the card still searches.

**New in 1.7:** unidentified items on the ground. Pointing at an item on the ground did not bring up the price check; now the card stands above the description at the right edge, out of the way. An unidentified unique is named when it can only be one, else the card lists what it can be with prices, and a click chooses. Unidentified uniques on the ground have a price tag as well, from the lowest to the highest price when there are several.

Different from Exiled Exchange 2: the number of rune sockets cannot be read from the picture, the tier can be off a little when two modifiers share one line, and where Exiled Exchange 2 switches nothing on (jewels, wands) the modifiers of the item are switched on here.

Quad tabs cannot be read yet; tried in the real game only in Thai at 1920x1080. The files are not code-signed: Windows may warn, and PCs with Defender's advanced ransomware rule block the program ("Access is denied").
