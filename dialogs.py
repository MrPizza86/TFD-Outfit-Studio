"""Windows' own dialogs: pick a file, pick a folder, a plain message. Only ctypes."""
import ctypes, uuid
from ctypes import wintypes as w
ole = ctypes.WinDLL('ole32'); user = ctypes.WinDLL('user32'); user.CreateWindowExW.restype = w.HWND; user.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD]+[ctypes.c_int]*4+[w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]; user.DestroyWindow.argtypes = [w.HWND]; guid = lambda s: (ctypes.c_byte*16)(*uuid.UUID(s).bytes_le)
class Spec(ctypes.Structure): _fields_ = [('name', w.LPCWSTR), ('spec', w.LPCWSTR)]
def call(p, i, *a, types=()):
    f = ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0][i], ctypes.c_void_p).value; return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(f)(p, *a)
def pick(title, folder=False, spec=None):
    """path, None when it was cancelled"""
    ole.CoInitializeEx(None, 2); d = ctypes.c_void_p(); own = user.CreateWindowExW(0x88, 'Static', None, 0x80000000, 0, 0, 0, 0, None, None, None, None)   # an invisible window of our own that lies on top: a dialog locks the window it belongs to, that must never be another program's
    if ole.CoCreateInstance(guid('DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7'), None, 1, guid('D57C7288-D4AD-4768-BE02-9D969532D960'), ctypes.byref(d)): return None
    try:
        o = w.DWORD(); call(d, 10, ctypes.byref(o), types=[ctypes.c_void_p]); call(d, 9, o.value | 0x40 | (0x20 if folder else 0x1000), types=[w.DWORD]); call(d, 17, title, types=[w.LPCWSTR])
        if spec: s = (Spec*1)(Spec(*spec)); call(d, 4, 1, ctypes.cast(s, ctypes.c_void_p), types=[w.UINT, ctypes.c_void_p])
        if call(d, 3, own, types=[w.HWND]): return None
        i = ctypes.c_void_p()
        if call(d, 20, ctypes.byref(i), types=[ctypes.c_void_p]): return None
        t = ctypes.c_wchar_p(); r = None if call(i, 5, 0x80058000-(1 << 32), ctypes.byref(t), types=[ctypes.c_long, ctypes.c_void_p]) else t.value; call(i, 2); return r
    finally: call(d, 2); user.DestroyWindow(own)
def file(title, kind, pattern): return pick(title, spec=(kind, pattern))
def folder(title): return pick(title, folder=True)
def message(text, title='TFD Outfit Studio'): user.MessageBoxW(None, text, title, 0x30)
