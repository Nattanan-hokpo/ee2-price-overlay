"""Windows plumbing: find the game window, copy its picture, global hotkey. Reads pixels only - never the game's memory,
and sends no input to the game."""
import ctypes as C
from ctypes import wintypes as W
import numpy as np

u, g, k = C.WinDLL('user32', use_last_error=True), C.WinDLL('gdi32'), C.WinDLL('kernel32', use_last_error=True)
u.SetProcessDpiAwarenessContext.argtypes = [C.c_void_p]; u.SetProcessDpiAwarenessContext(C.c_void_p(-4))
u.FindWindowW.restype = W.HWND; u.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]; u.GetForegroundWindow.restype = W.HWND
u.GetDC.restype = W.HDC; u.GetDC.argtypes = [W.HWND]; u.ReleaseDC.argtypes = [W.HWND, W.HDC]
u.PrintWindow.argtypes = [W.HWND, W.HDC, W.UINT]; u.GetClientRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
u.ClientToScreen.argtypes = [W.HWND, C.POINTER(W.POINT)]; u.IsIconic.argtypes = [W.HWND]; u.IsWindow.argtypes = [W.HWND]
u.IsWindowVisible.argtypes = [W.HWND]; u.ShowWindow.argtypes = [W.HWND, C.c_int]
u.RegisterHotKey.argtypes = [W.HWND, C.c_int, W.UINT, W.UINT]; u.UnregisterHotKey.argtypes = [W.HWND, C.c_int]
u.WindowFromPoint.restype = u.GetAncestor.restype = W.HWND; u.WindowFromPoint.argtypes = [W.POINT]; u.GetAncestor.argtypes = [W.HWND, W.UINT]
u.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
g.CreateCompatibleDC.restype = W.HDC; g.CreateCompatibleDC.argtypes = [W.HDC]; g.DeleteDC.argtypes = [W.HDC]
g.CreateDIBSection.restype = W.HBITMAP; g.CreateDIBSection.argtypes = [W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD]
g.SelectObject.restype = W.HGDIOBJ; g.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]; g.DeleteObject.argtypes = [W.HGDIOBJ]
k.CreateMutexW.restype = W.HANDLE; k.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
k.CreateEventW.restype = W.HANDLE; k.CreateEventW.argtypes = [C.c_void_p, W.BOOL, W.BOOL, W.LPCWSTR]; k.SetEvent.argtypes = k.ResetEvent.argtypes = [W.HANDLE]
k.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]; k.OpenMutexW.restype = W.HANDLE; k.OpenMutexW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
k.GetCurrentThread.restype = W.HANDLE; k.SetThreadPriority.argtypes = [W.HANDLE, C.c_int]; k.OpenProcess.restype = W.HANDLE; k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]; k.CloseHandle.argtypes = [W.HANDLE]
k.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)]


def exe_of(hwnd):
    pid = W.DWORD(); u.GetWindowThreadProcessId(hwnd, C.byref(pid)); h = k.OpenProcess(0x1000, False, pid.value)     # query name only
    if not h: return ''
    b = C.create_unicode_buffer(520); n = W.DWORD(520); k.QueryFullProcessImageNameW(h, 0, b, C.byref(n)); k.CloseHandle(h)
    return b.value.lower()


def clicked():
    """Was a mouse button pressed since the last call? Only the state of the buttons is read."""
    return any([u.GetAsyncKeyState(b) & 0x8001 for b in (1, 2, 4)])


def own(hwnd):
    """A window of this program?"""
    pid = W.DWORD(); u.GetWindowThreadProcessId(hwnd, C.byref(pid)); return pid.value == k.GetCurrentProcessId()


def find_game(title='Path of Exile 2'):
    h = u.FindWindowW(None, title)
    return h if h and 'pathofexile' in exe_of(h) else None


def rect(hwnd):
    r = W.RECT(); p = W.POINT(0, 0)
    if not u.GetClientRect(hwnd, C.byref(r)) or u.IsIconic(hwnd): return None
    u.ClientToScreen(hwnd, C.byref(p)); return (p.x, p.y, r.right, r.bottom) if r.right > 200 and r.bottom > 200 else None


def in_view(hwnd, r):
    """Can the game be seen? Looks at three points of it. Our own windows do not count, nor does what lets the mouse through."""
    at = [u.GetAncestor(u.WindowFromPoint(W.POINT(int(r[0] + r[2] * x), int(r[1] + r[3] * y))), 2) for x, y in ((.2, .2), (.5, .2), (.5, .5))]
    return sum(not h or h == hwnd or own(h) for h in at) >= 2                  # nothing there: the game reaches over the edge of the screen


def on_screen(hwnd, r, preview=False):
    """May prices be drawn: is the game in front (or our own menu, preview) and not behind the window of another program?
    A program can lie over the game without being in front, after it was put there by a tool that controls the screen for example."""
    return bool(r) and (preview or u.GetForegroundWindow() == hwnd) and in_view(hwnd, r)


def frame_offset(hwnd, r):
    """Where the client area starts in a picture of the whole window (title bar and border of a windowed game)."""
    q = W.RECT(); return (r[0] - q.left, r[1] - q.top) if C.windll.dwmapi.DwmGetWindowAttribute(W.HWND(hwnd), 9, C.byref(q), 16) == 0 else (0, 0)


def cursor():
    p = W.POINT(); u.GetCursorPos(C.byref(p)); return p.x, p.y


class Capture:
    def __init__(self): self.size = None

    def grab(self, hwnd, w, h):
        """-> (h, w, 3) uint8 BGR copy of the game's own window (other windows are never in it)."""
        if self.size != (w, h):
            self.close(); d = u.GetDC(None); self.dc = g.CreateCompatibleDC(d); u.ReleaseDC(None, d)
            hd = (C.c_byte * 40)(); C.memmove(hd, (C.c_int32 * 5)(40, w, -h, 1 | (32 << 16), 0), 20); p = C.c_void_p()
            self.bmp = g.CreateDIBSection(self.dc, hd, 0, C.byref(p), None, 0); self.old = g.SelectObject(self.dc, self.bmp)
            self.buf = np.frombuffer((C.c_ubyte * (w * h * 4)).from_address(p.value), np.uint8).reshape(h, w, 4); self.size = (w, h)
        if not u.PrintWindow(hwnd, self.dc, 3): return None
        g.GdiFlush(); return self.buf[:, :, :3].copy()

    def close(self):
        if self.size: g.SelectObject(self.dc, self.old); g.DeleteObject(self.bmp); g.DeleteDC(self.dc); self.size = None


MUTEX = 'EE2-PriceOverlay'


def free():
    """True when no copy is running."""
    h = k.OpenMutexW(0x100000, False, MUTEX)
    if h: k.CloseHandle(h)
    return not h


def quit_event():
    """Set by a second start with --quit (used by the installer) to end the running copy."""
    return k.CreateEventW(None, True, False, MUTEX + '-quit')


def is_set(h): return k.WaitForSingleObject(h, 0) == 0


def ask_to_quit(wait=10):
    """End the running copy and wait for it. -> True when none is running any more"""
    if free(): return True
    h = quit_event(); k.SetEvent(h)
    for _ in range(int(wait / .1)):
        if free(): break
        k.Sleep(100)
    k.ResetEvent(h); k.CloseHandle(h); return free()


def single_instance(name=MUTEX):
    single_instance.h = k.CreateMutexW(None, False, name); return C.get_last_error() != 183
