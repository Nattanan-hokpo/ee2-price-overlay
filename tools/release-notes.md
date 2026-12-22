**ติดตั้ง:** โหลด `EE2-Price-Overlay-Setup-1.3.0.exe` แล้วเปิด (ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ และไม่ต้องมี Exiled Exchange 2) ถ้ามีรุ่นเก่าอยู่ ติดตั้งทับได้เลย การตั้งค่าและข้อมูลคลังยังอยู่

ใหม่ใน 1.3.0: เช็กราคาแค่ชี้ไอเทม ไม่ต้องกดปุ่ม
- ชี้เมาส์ค้างบน unique, rare หรือ magic โปรแกรมจะอ่านค่าบนไอเทม แล้วค้นของที่ใกล้เคียงในเว็บเทรดทางการให้เอง
- เปิดปิดเงื่อนไขได้ทีละบรรทัด ปรับค่าด้วยปุ่ม − + หรือล้อเมาส์ และเลือกได้ว่าต้องตรงกี่ข้อ
- ของ unique มีขีดบอกว่าค่าที่ได้ดีแค่ไหนเมื่อเทียบกับที่เป็นไปได้
- currency และของที่มีราคากลางขึ้นราคาจาก poe.ninja ทั้งต่อชิ้นและทั้งกอง
- เว็บเทรดจำกัดจำนวนครั้งที่ค้นได้ โปรแกรมนับให้และบอกเมื่อต้องรอ ปิดการค้นอัตโนมัติได้ในเมนู

โปรแกรมดูเฉพาะภาพบนจอเหมือนเดิม ไม่กดปุ่มหรือคลิกแทนผู้เล่น และค้นเว็บเทรดโดยไม่ใช้บัญชีของคุณ

ข้อจำกัด: ยังอ่านแท็บ Quad ไม่ได้ และทดสอบในเกมจริงแล้วเฉพาะภาษาไทยที่ 1920x1080

ไฟล์ไม่มีลายเซ็นผู้เผยแพร่ Windows อาจเตือน และเครื่องที่เปิดกฎป้องกัน ransomware ขั้นสูงของ Defender จะบล็อก (Access is denied)

---
**New in 1.3.0:** a price check without a key press. Rest the mouse on a unique, rare or magic item: the program reads its stats from the picture and searches the official trade site for similar ones. Switch each condition on or off, change values with − + or the mouse wheel, choose how many must match. Uniques show how good each roll is; currency shows the poe.ninja price per piece and for the stack. The program keeps within the site's search limits. Install over the old version, settings are kept.

Quad tabs cannot be read yet; tried in the real game only in Thai at 1920x1080. The files are not code-signed: Windows may warn, and PCs with Defender's advanced ransomware rule block the program ("Access is denied").
