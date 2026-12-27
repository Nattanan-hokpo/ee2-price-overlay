# EE2 Price Overlay

แสดงมูลค่าของใน Path of Exile 2 บนหน้าจอเกม ทั้งของบนพื้น คลัง และกระเป๋า ด้วยราคาจาก poe.ninja ที่อัปเดตเอง และเช็กราคาจากเว็บเทรดทางการทันทีที่ชี้ไอเทม ไม่ต้องกดปุ่ม
<br>Item values on top of Path of Exile 2 (ground, stash, inventory), with prices from poe.ninja that keep themselves up to date. Rest the mouse on an item for a price check on the official trade site, no key needed.

![ตัวอย่าง](docs/example.png)

*ภาพตัวอย่างวาดขึ้นจากชุดทดสอบ ไม่ใช่คลังจริง / drawn by the test tools, not a real stash*

## ติดตั้ง / Install

1. โหลด `EE2-Price-Overlay-Setup-x.y.z.exe` จากหน้า [Releases](../../releases/latest) แล้วเปิด ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ
2. ตัวติดตั้งไม่ได้เซ็นชื่อผู้เผยแพร่ Windows อาจขึ้น "Windows protected your PC" เทียบค่า SHA-256 กับ `SHA256.txt` ในหน้าเดียวกันได้ก่อนเปิด
3. ไม่อยากติดตั้ง ใช้ไฟล์ `Portable` (.zip) แตกไฟล์แล้วเปิด `EE2 Price Overlay.exe`

ตั้งแต่รุ่น 1.11 โปรแกรมที่ติดตั้งไว้**อัปเดตเอง** ไม่ต้องโหลดใหม่: โหลดรุ่นใหม่ไว้ให้ เทียบ SHA-256 แล้วติดตั้งหลังปิดเกมหรือตอนเปิดโปรแกรมครั้งถัดไป ปิดได้ในเมนู ใครใช้รุ่นเก่ากว่านั้นต้องโหลดเองอีกครั้งเดียว
<br>Since 1.11 an installed copy **updates by itself**: it downloads the new version, compares its SHA-256 and puts it in after you close the game or at the next start. It can be switched off in the menu. From an older version, download the installer one last time.

> **ถ้าขึ้น Access is denied:** เครื่องที่เปิดกฎ "Use advanced protection against ransomware" ของ Microsoft Defender จะบล็อกโปรแกรม เพราะเป็นไฟล์ใหม่ที่ไม่มีลายเซ็น Windows ทั่วไปไม่ได้เปิดกฎนี้ไว้ อย่าปิดระบบป้องกันเพื่อใช้โปรแกรมนี้
> <br>**If it says "Access is denied":** PCs with the Microsoft Defender rule "Use advanced protection against ransomware" (off by default) block this new, unsigned program. Please do not switch protection off for it.

The installer is not code-signed, so Windows may warn about an unknown publisher; compare it with `SHA256.txt` first. Windows 10 (1809) or later, 64-bit.

วิธีใช้และข้อจำกัดทั้งหมดอยู่ใน [README.txt](README.txt) / Usage and limits: [README.txt](README.txt)

## สำหรับคนแก้โค้ด / Development

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-build.txt
.venv\Scripts\python app\main.py                                      # run
.venv\Scripts\python -m unittest discover -s tests                    # tests, no game or network needed
.venv\Scripts\python tests\check_vision.py 8                          # recognition on drawn stash tabs (after one start)
.venv\Scripts\pyinstaller --noconfirm --distpath dist --workpath build tools\overlay.spec
```

| | |
|---|---|
| `app/worker.py` | background loop: prices on a schedule, looks at the game, decides what to show |
| `app/prices.py` | poe.ninja prices and pictures (only changed lists are sent again) |
| `app/scan.py`, `icons.py`, `glyphs.py`, `panels.py` | stash and inventory: slots, icons, counts, tiers |
| `app/ground.py`, `ocr.py`, `names.py` | labels on the ground: finding and reading them |
| `app/recipes.py`, `exchange.py`, `bounty.py` | rune combinations, currency exchange, Foretold Bounties on the world map: names are read once, then known by their picture |
| `app/follow.py`, `wgc.py` | keeps the prices beside moving labels: fast screen pictures and label tracking |
| `app/hover.py`, `tooltip.py`, `stats.py` | the item under the mouse: finds its description, reads it, matches the stats of the trade site |
| `app/rules.py` | which conditions a price check starts with: the same as in Exiled Exchange 2 |
| `app/trade.py`, `panel.py` | price check: the search, request limits, the card |
| `app/store.py` | remembered tabs, history, export |
| `app/update.py` | new versions: looks for them, loads and checks the installer, runs it when no game is open |
| `app/overlay.py`, `main.py`, `text.py` | drawing, tray menu, Thai and English texts |

ออกรุ่นใหม่ / New release: change `VERSION` in `app/version.py` and `tools/release-notes.md`, then push a tag `vX.Y.Z`. GitHub builds the installer, checks with `tools/check_update.py` that an older copy updates itself to it, and publishes it. Every installed copy then gets it by itself.
รายชื่อไอเทมสำรอง / Fallback item names: `python tools/make_names.py <EE2 folder>`, stat texts: `python tools/make_stats.py <EE2 folder>`, tiers: `python tools/make_tiers.py <files of Path of Building>`.

Third-party work: [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt). Fan project, not affiliated with Grinding Gear Games, poe.ninja or Exiled Exchange 2.

โค้ดของโปรเจกต์นี้ใช้ใบอนุญาต [MIT](LICENSE) ส่วนงานของผู้อื่นใช้ใบอนุญาตของแต่ละงาน และภาพจากเกมเป็นของ Grinding Gear Games
<br>The code of this project is under the [MIT license](LICENSE). Third-party parts keep their own licences; pictures from the game belong to Grinding Gear Games.
