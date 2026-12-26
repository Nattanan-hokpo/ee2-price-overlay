# PyInstaller recipe: pyinstaller --noconfirm tools/overlay.spec   -> dist/EE2 Price Overlay/
import glob, os, re, sys
from PyInstaller.utils.win32.versioninfo import FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo
ROOT = os.path.dirname(SPECPATH); APP = os.path.join(ROOT, 'app')
V = re.search(r"VERSION = '([\d.]+)'", open(os.path.join(APP, 'version.py')).read()).group(1); T = tuple((list(map(int, V.split('.'))) + [0] * 4)[:4])
info = VSVersionInfo(ffi=FixedFileInfo(filevers=T, prodvers=T), kids=[StringFileInfo([StringTable('040904B0', [StringStruct(k, v) for k, v in dict(
    FileDescription='EE2 Price Overlay', ProductName='EE2 Price Overlay', FileVersion=V, ProductVersion=V, OriginalFilename='EE2 Price Overlay.exe').items()])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])
datas = [(os.path.join(APP, f), '.') for f in ('landmarks.npz', 'glyphs.npz', 'names_base.json', 'stats_base.json.gz', 'tiers.json.gz', 'overlay.ico')]
datas += [(p, 'models') for p in glob.glob(os.path.join(ROOT, 'models', '*'))] + [(os.path.join(ROOT, f), '.') for f in ('THIRD_PARTY_NOTICES.txt',)]
for d in glob.glob(os.path.join(sys.prefix, 'Lib', 'site-packages', '*.dist-info')) + glob.glob(os.path.join(os.path.dirname(os.__file__), 'site-packages', '*.dist-info')):      # licence texts of the libraries
    name = os.path.basename(d).split('-')[0].lower()
    if name in ('numpy', 'onnxruntime', 'opencv_python_headless', 'pyside6_essentials', 'shiboken6', 'pyinstaller'):
        datas += [(p, os.path.join('licenses', name)) for p in glob.glob(os.path.join(d, '**', '*'), recursive=True) if os.path.isfile(p) and re.search(r'licen[cs]e|copying|notice', p.replace(d, ''), re.I)]
import onnxruntime; o = os.path.dirname(onnxruntime.__file__); datas += [(os.path.join(o, f), 'licenses/onnxruntime') for f in ('LICENSE', 'ThirdPartyNotices.txt') if os.path.exists(os.path.join(o, f))]
a = Analysis([os.path.join(APP, 'main.py')], pathex=[APP], datas=datas, excludes=['tkinter', 'unittest', 'pydoc', 'PIL', 'pytest', 'setuptools', 'pip', 'sympy', 'onnx', 'torch', 'matplotlib', 'IPython'])
drop = re.compile(r'opengl32sw|opencv_videoio_ffmpeg|Qt6(Pdf|Qml|Quick|VirtualKeyboard|Network|OpenGL|Svg|DBus)|qtvirtualkeyboard|tls[\\/]|networkinformation|[\\/]translations[\\/]|imageformats[\\/](?!qico)|platforminputcontexts|generic[\\/]', re.I)
a.binaries = [b for b in a.binaries if not drop.search(b[0])]; a.datas = [d for d in a.datas if not drop.search(d[0])]
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name='EE2 Price Overlay', icon=os.path.join(APP, 'overlay.ico'), console=False, version=info, upx=False)
COLLECT(exe, a.binaries, a.datas, name='EE2 Price Overlay', upx=False)
