**ติดตั้ง:** โหลด `EE2-Price-Overlay-Setup-1.7.0.exe` แล้วเปิด (ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ และไม่ต้องมี Exiled Exchange 2) ถ้ามีรุ่นเก่าอยู่ ติดตั้งทับได้เลย การตั้งค่าและข้อมูลคลังยังอยู่

ใหม่ใน 1.7: ของที่ยังไม่ตรวจสอบบนพื้น
- แก้การชี้ของบนพื้นแล้วราคาไม่ขึ้น การ์ดจะขึ้นเหนือกล่องคำอธิบายทางขวาของจอ ไม่บังกลางจอ
- ยูนีคที่ยังไม่ตรวจสอบ: ถ้าเป็นได้ชิ้นเดียวการ์ดจะบอกชื่อและราคาเลย ถ้าเป็นได้หลายชิ้นจะมีรายชื่อพร้อมราคาให้กดเลือก
- ยูนีคที่ยังไม่ตรวจสอบบนพื้นมีป้ายราคาข้างชื่อแล้ว ถ้าเป็นได้หลายชิ้นจะขึ้นราคาต่ำสุดถึงสูงสุด

ใหม่ใน 1.6: เช็กราคาตอนชี้ไอเทม ใช้เงื่อนไขแบบเดียวกับ Exiled Exchange 2
- รวมต้านทาน พลังชีวิต ค่าสถานะ และความเร็วเดินจากทุกบรรทัดก่อนค้น
- ค่าเกราะ หลบหลีก โล่พลังงาน และ DPS คิดที่คุณภาพ 20%
- ค่าต่ำสุดในแต่ละข้อต่ำกว่าของจริง 10% แต่ไม่ต่ำกว่าค่าต่ำสุดของ tier นั้น
- แก้โล่ทาวเวอร์ที่เคยค้นรวมกับโล่ทุกชนิด
- แผ่นหินและศิลานำทางในเกมภาษาไทยเช็กราคาได้ครบทุกชนิดแล้ว
- ข้อที่ไม่ค่อยมีผลกับราคาซ่อนไว้หลังปุ่ม "อีก N ข้อ"
- 1.6.1: ยูนีคที่ใส่รูนไว้ ไม่นับบรรทัดจากรูนเป็นเงื่อนไขแล้ว

ต่างจาก Exiled Exchange 2: จำนวนรูใส่รูนอ่านจากภาพไม่ได้ จึงไม่ใส่ในเงื่อนไข ถ้าม็อดสองอันรวมเป็นบรรทัดเดียว tier อาจเดาผิดเล็กน้อย และจิวเวลหรือไม้กายสิทธิ์ที่ Exiled Exchange 2 ไม่ติ๊กอะไรให้ โปรแกรมนี้จะติ๊กม็อดของชิ้นนั้นให้

ข้อจำกัด: ยังอ่านแท็บ Quad ไม่ได้ และทดสอบในเกมจริงแล้วเฉพาะภาษาไทยที่ 1920x1080

ไฟล์ไม่มีลายเซ็นผู้เผยแพร่ Windows อาจเตือน และเครื่องที่เปิดกฎป้องกัน ransomware ขั้นสูงของ Defender จะบล็อก (Access is denied)

---
**New in 1.7:** unidentified items on the ground. Pointing at an item on the ground did not bring up the price check; now the card stands above the description at the right edge, out of the way. An unidentified unique is named when it can only be one, else the card lists what it can be with prices, and a click chooses. Unidentified uniques on the ground have a price tag as well, from the lowest to the highest price when there are several.

**New in 1.6:** the price check on the item under the mouse starts with the same conditions as Exiled Exchange 2. Resistances, life, attributes and movement speed are added up over all lines; defences and DPS count as with 20% quality; each minimum is 10% below the value but never below the worst roll of its tier. Tower shields are no longer searched among all shields, and all tablets and waystones are recognised in the Thai game. Conditions that hardly ever matter are behind a "N more" button. 1.6.1: runes in a unique no longer count as a condition.

Different from Exiled Exchange 2: the number of rune sockets cannot be read from the picture, the tier can be off a little when two modifiers share one line, and where Exiled Exchange 2 switches nothing on (jewels, wands) the modifiers of the item are switched on here.

Quad tabs cannot be read yet; tried in the real game only in Thai at 1920x1080. The files are not code-signed: Windows may warn, and PCs with Defender's advanced ransomware rule block the program ("Access is denied").
