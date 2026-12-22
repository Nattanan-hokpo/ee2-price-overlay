"""Where things live. Program files are read only; data, logs and settings go next to the program when that folder can be
written (the normal per-user install and the portable zip), otherwise to %LOCALAPPDATA%."""
import os, sys

FROZEN = getattr(sys, 'frozen', False)
APP = getattr(sys, '_MEIPASS', None) or os.path.dirname(os.path.abspath(__file__))            # bundled files (landmarks, names, ...)
_home = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(APP)


def _writable(d):
    try:
        p = os.path.join(d, '.write-test'); open(p, 'w').close(); os.remove(p); return True
    except OSError: return False


ROOT = os.environ.get('EE2PO_HOME') or (_home if _writable(_home) else os.path.join(os.environ.get('LOCALAPPDATA', _home), 'EE2PriceOverlay'))
MODELS = os.path.join(APP if FROZEN else os.path.dirname(APP), 'models')
DATA = os.path.join(ROOT, 'data'); LOGS = os.path.join(ROOT, 'logs'); EXPORTS = os.path.join(ROOT, 'exports')
ICONS = os.path.join(DATA, 'icons'); UICONS = os.path.join(DATA, 'icons_unique')
for _d in (DATA, LOGS, ICONS, UICONS, os.path.join(DATA, 'icons_decoy')): os.makedirs(_d, exist_ok=True)
