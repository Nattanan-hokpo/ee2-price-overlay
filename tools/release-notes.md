**ติดตั้ง:** โหลด `EE2-Price-Overlay-Setup-1.3.1.exe` แล้วเปิด (ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ และไม่ต้องมี Exiled Exchange 2) ถ้ามีรุ่นเก่าอยู่ ติดตั้งทับได้เลย การตั้งค่าและข้อมูลคลังยังอยู่

ใหม่ใน 1.3.1
- การ์ดเช็กราคาขึ้นเมื่อชี้ไอเทมค้างไว้ 3 วินาที เปลี่ยนได้ในเมนู ตั้งแต่ขึ้นทันทีถึง 5 วินาที
- คลิกในเกมแล้วการ์ดหลบทันที และไม่ขึ้นมาบังตอนขายของให้ NPC หรือตอนตั้งราคาขาย
- แก้: เมื่อเว็บเทรดบอกให้หยุดเพราะค้นถี่เกินไป โปรแกรมจะหยุดจนครบเวลา และเว้นจังหวะการค้นให้ห่างขึ้น ใครใช้ 1.3.0 ควรอัปเดต

ใหม่ใน 1.3.0: เช็กราคาแค่ชี้ไอเทม ไม่ต้องกดปุ่ม เปิดปิดเงื่อนไขและปรับค่าบนการ์ดได้ ค้นจากเว็บเทรดทางการโดยไม่ใช้บัญชีของคุณ

ข้อจำกัด: ยังอ่านแท็บ Quad ไม่ได้ และทดสอบในเกมจริงแล้วเฉพาะภาษาไทยที่ 1920x1080

ไฟล์ไม่มีลายเซ็นผู้เผยแพร่ Windows อาจเตือน และเครื่องที่เปิดกฎป้องกัน ransomware ขั้นสูงของ Defender จะบล็อก (Access is denied)

---
**New in 1.3.1:** the price check appears after the mouse has rested on an item for 3 seconds (0 to 5 in the menu), goes away as soon as you click in the game, and stays away while you sell to an NPC or set the price of a sale. Fixed: when the trade site says stop, the program now stops for as long as it says, and it spaces its searches further apart. Please update from 1.3.0.

**New in 1.3.0:** a price check without a key press, with conditions you can switch and change on the card, from the official trade site and without your account.

Quad tabs cannot be read yet; tried in the real game only in Thai at 1920x1080. The files are not code-signed: Windows may warn, and PCs with Defender's advanced ransomware rule block the program ("Access is denied").
