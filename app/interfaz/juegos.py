"""Perfil automático por juego: qué programas están abiertos (solo funciones de Windows, nada que instalar).

procesos_abiertos()    → {nombre.exe en minúsculas} de todo lo que se está ejecutando (foto de procesos de Windows)
programas_con_ventana() → [(exe, título)] de los programas con una ventana visible (para elegir el juego)
"""
import ctypes
import os
from ctypes import wintypes

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_u32 = ctypes.WinDLL("user32", use_last_error=True)

TH32CS_SNAPPROCESS = 0x00000002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
INVALID = ctypes.c_void_p(-1).value

# programas de Windows que tienen ventana pero nunca son un juego
NO_JUEGOS = {"explorer.exe", "textinputhost.exe", "applicationframehost.exe", "systemsettings.exe",
             "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe", "lockapp.exe",
             "pythonw.exe", "python.exe", "taskmgr.exe", "cmd.exe", "conhost.exe", "windowsterminal.exe"}


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


_k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                            ctypes.POINTER(wintypes.DWORD)]
_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_u32.EnumWindows.argtypes = [_ENUM, wintypes.LPARAM]
_u32.IsWindowVisible.argtypes = [wintypes.HWND]
_u32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
_u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_u32.GetWindow.restype = wintypes.HWND
_u32.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
GW_OWNER = 4


def procesos_abiertos():
    """Nombres (en minúsculas) de los .exe que se están ejecutando."""
    h = _k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not h or h == INVALID:
        return set()
    vistos = set()
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = _k32.Process32FirstW(h, ctypes.byref(e))
        while ok:
            vistos.add(e.szExeFile.lower())
            ok = _k32.Process32NextW(h, ctypes.byref(e))
    finally:
        _k32.CloseHandle(h)
    return vistos


def _exe_de_pid(pid):
    h = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value)
    finally:
        _k32.CloseHandle(h)
    return None


def programas_con_ventana():
    """[(exe, título)] de los programas con una ventana principal visible y con título (sin la propia app ni las
    ventanas de Windows que nunca son un juego). Uno por programa."""
    yo = os.getpid()
    vistos = {}

    def cada(hwnd, _):
        if not _u32.IsWindowVisible(hwnd) or _u32.GetWindow(hwnd, GW_OWNER):
            return True
        n = _u32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        pid = wintypes.DWORD()
        _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == yo:
            return True
        exe = _exe_de_pid(pid.value)
        if not exe or exe.lower() in NO_JUEGOS or exe.lower() in vistos:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        _u32.GetWindowTextW(hwnd, buf, n + 1)
        vistos[exe.lower()] = (exe, buf.value.strip())
        return True
    _u32.EnumWindows(_ENUM(cada), 0)
    return sorted(vistos.values(), key=lambda p: p[1].lower())


def nombre_bonito(exe, titulo=""):
    """Nombre corto para enseñar: el título de la ventana si es corto; si no, el .exe sin «.exe»."""
    if titulo and len(titulo) <= 28:
        return titulo
    return exe[:-4] if exe.lower().endswith(".exe") else exe
