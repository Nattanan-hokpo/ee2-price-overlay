"""Fast copy of one window through Windows.Graphics.Capture (the interface OBS uses), spoken to directly with ctypes.

PrintWindow asks the busy window system for a fresh picture every time and takes 40 ms and more next to a running game. Here Windows hands over the
pictures it shows anyway. Only the pixels of the chosen window are in it, never the overlay or other windows. Needs Windows 11 or a Windows 10 that
can leave out the yellow frame; otherwise WindowCapture() raises and the caller stays with PrintWindow."""
import ctypes as C, uuid
from ctypes import wintypes as W
import numpy as np, cv2

P, HR = C.c_void_p, C.c_long
combase, d3d11 = C.WinDLL('combase'), C.WinDLL('d3d11')
combase.RoInitialize.argtypes = [C.c_uint]
combase.WindowsCreateString.argtypes = [W.LPCWSTR, C.c_uint32, C.POINTER(P)]; combase.WindowsDeleteString.argtypes = [P]
combase.RoGetActivationFactory.argtypes = [P, P, C.POINTER(P)]
d3d11.D3D11CreateDevice.argtypes = [P, C.c_int, P, C.c_uint, P, C.c_uint, C.c_uint, C.POINTER(P), P, C.POINTER(P)]
d3d11.CreateDirect3D11DeviceFromDXGIDevice.argtypes = [P, C.POINTER(P)]


class Size(C.Structure): _fields_ = [('w', C.c_int32), ('h', C.c_int32)]
class Mapped(C.Structure): _fields_ = [('data', P), ('row', C.c_uint), ('depth', C.c_uint)]
class Box(C.Structure): _fields_ = [(k, C.c_uint) for k in ('left', 'top', 'front', 'right', 'bottom', 'back')]
class Desc(C.Structure):
    _fields_ = [(k, C.c_uint) for k in ('w', 'h', 'mips', 'array', 'format', 'samples', 'quality', 'usage', 'bind', 'cpu', 'misc')]


def iid(s): return (C.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)


class Com:
    """A COM pointer: call(slot, argument types, arguments...) goes through its table of functions; released with close()."""
    def __init__(self, p): self.p = p if isinstance(p, P) else P(p)

    def raw(self, slot, res, types, *a):
        f = C.cast(C.cast(self.p, C.POINTER(P))[0], C.POINTER(P))[slot]; return C.WINFUNCTYPE(res, P, *types)(f)(self.p, *a)

    def call(self, slot, types=(), *a):
        r = self.raw(slot, HR, types, *a)
        if r < 0: raise OSError(f'COM call {slot}: {r & 0xFFFFFFFF:#010x}')
        return r

    def get(self, slot, types=(), *a):
        """A call whose last argument receives a new pointer."""
        o = P(); self.call(slot, (*types, C.POINTER(P)), *a, C.byref(o)); return Com(o) if o.value else None

    def ask(self, interface): return self.get(0, (P,), C.byref(iid(interface)))

    def close(self):
        if self.p: self.raw(2, C.c_ulong, ()); self.p = None


def factory(name, interface):
    s, o, i = P(), P(), iid(interface); combase.WindowsCreateString(name, len(name), C.byref(s)); r = combase.RoGetActivationFactory(s, C.byref(i), C.byref(o)); combase.WindowsDeleteString(s)
    if r < 0: raise OSError(f'{name}: {r & 0xFFFFFFFF:#010x}')
    return Com(o)


class WindowCapture:
    """poll() moves to the newest picture, copy() reads it. One thread at a time."""
    FORMAT = 87                                                            # B8G8R8A8

    def __init__(self, hwnd):
        self.hwnd, self.own, self.stage, self.last, self.tex, self.time = hwnd, [], None, None, None, 0.
        try: self._start()
        except BaseException: self.close(); raise

    def _keep(self, c): self.own.append(c); return c

    def _start(self):
        combase.RoInitialize(1); dev, ctx = P(), P()
        r = d3d11.D3D11CreateDevice(None, 1, None, 0x20, None, 0, 7, C.byref(dev), None, C.byref(ctx))
        if r < 0: raise OSError(f'D3D11CreateDevice: {r & 0xFFFFFFFF:#010x}')
        self.dev, self.ctx = self._keep(Com(dev)), self._keep(Com(ctx)); dx = self._keep(self.dev.ask('54EC77FA-1377-44E6-8C32-88FD5F44C84C')); o = P()
        if d3d11.CreateDirect3D11DeviceFromDXGIDevice(dx.p, C.byref(o)) < 0: raise OSError('no Direct3D device for the capture')
        self.rt = self._keep(Com(o)); f = self._keep(factory('Windows.Graphics.Capture.GraphicsCaptureItem', '3628E81B-3CAC-4C60-B7F4-23CE0E0C3356'))
        self.item = self._keep(f.get(3, (W.HWND, P), self.hwnd, C.byref(iid('79C3F95B-31F7-4EC2-A464-632EF5D30760')))); self.size = Size(); self.item.call(7, (C.POINTER(Size),), C.byref(self.size))
        f = self._keep(factory('Windows.Graphics.Capture.Direct3D11CaptureFramePool', '589B103F-6BBC-5DF5-A991-02E28B3B66D5'))
        self.pool = self._keep(f.get(6, (P, C.c_int, C.c_int, Size), self.rt.p, self.FORMAT, 2, self.size)); self.session = self._keep(self.pool.get(10, (P,), self.item.p))
        self._keep(self.session.ask('F2CDD966-22AE-5EA1-9596-3A289344C3BE')).call(7, (C.c_byte,), 0)        # no yellow frame; not available -> error -> PrintWindow
        self._keep(self.session.ask('2C39AE40-7D2E-5044-804E-8B6799D4CF9E')).call(7, (C.c_byte,), 0)        # no mouse pointer in the picture
        self.session.call(6)

    def poll(self):
        """Move to the newest picture that is waiting. -> is there a new one?"""
        new = None
        while True:
            f = self.pool.get(7)
            if f is None: break
            if new: self._drop(new)
            new = f
        if new is None: return False
        if self.last: self._drop(self.last)
        if self.tex: self.tex.close(); self.tex = None
        self.last = new; t = C.c_int64(); new.call(7, (C.POINTER(C.c_int64),), C.byref(t)); self.time = t.value / 1e7; s = Size(); new.call(8, (C.POINTER(Size),), C.byref(s))
        if (s.w, s.h) != (self.size.w, self.size.h) and s.w > 0 and s.h > 0:              # the window was resized: this picture is cut, the next one is right
            self.size = s; self._drop(new); self.last = None; self.pool.call(6, (P, C.c_int, C.c_int, Size), self.rt.p, self.FORMAT, 2, s); return False
        q = new.get(6); a = q.ask('A9B3D012-3DF2-4EE3-B8D1-8695F457D3C1'); self.tex = a.get(3, (P,), C.byref(iid('6F15AAF2-D208-4E89-9AB4-489535D34F9C'))); a.close(); q.close(); return True

    @staticmethod
    def _drop(f):
        try: c = f.ask('30D5A829-7FA4-4026-83BB-D75BAE4EA99E'); c.call(6); c.close()
        finally: f.close()

    def copy(self, box=None):
        """-> the current picture as BGR (poll() first; self.time is the moment it was shown, on the clock of time.perf_counter()).
        box: (x0, y0, x1, y1) in the window picture, to copy less."""
        x0, y0, x1, y1 = box or (0, 0, self.size.w, self.size.h); x0, y0, x1, y1 = max(0, x0), max(0, y0), min(self.size.w, x1), min(self.size.h, y1); w, h = x1 - x0, y1 - y0
        if w <= 0 or h <= 0: return None
        if self.stage is None or self.stage[1] < w or self.stage[2] < h:
            if self.stage: self.stage[0].close()
            self.stage = None; W_, H_ = self.size.w, self.size.h; o = P()
            self.dev.call(5, (P, P, C.POINTER(P)), C.byref(Desc(W_, H_, 1, 1, self.FORMAT, 1, 0, 3, 0, 0x20000, 0)), None, C.byref(o)); self.stage = Com(o), W_, H_
        s = self.stage[0]; self.ctx.raw(46, None, (P, C.c_uint, C.c_uint, C.c_uint, C.c_uint, P, C.c_uint, P), s.p, 0, 0, 0, 0, self.tex.p, 0, C.byref(Box(x0, y0, 0, x1, y1, 1)))
        m = Mapped(); self.ctx.call(14, (P, C.c_uint, C.c_int, C.c_uint, C.POINTER(Mapped)), s.p, 0, 1, 0, C.byref(m))
        try: return cv2.cvtColor(np.lib.stride_tricks.as_strided(np.frombuffer((C.c_ubyte * (m.row * h)).from_address(m.data), np.uint8), (h, w, 4), (m.row, 4, 1)), cv2.COLOR_BGRA2BGR)
        finally: self.ctx.raw(15, None, (P, C.c_uint), s.p, 0)

    def close(self):
        if self.last: self._drop(self.last)
        for c in ([self.tex] if self.tex else []) + ([self.stage[0]] if self.stage else []): c.close()
        for c in (getattr(self, 'session', None), getattr(self, 'pool', None)):
            if c:
                try: q = c.ask('30D5A829-7FA4-4026-83BB-D75BAE4EA99E'); q.call(6); q.close()
                except OSError: pass
        for c in reversed(self.own): c.close()
        self.own, self.last, self.tex, self.stage = [], None, None, None
