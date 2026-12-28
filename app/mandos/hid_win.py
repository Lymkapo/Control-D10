"""Leer y escribir un mando HID por su ruta, sin que nunca bloquee.

La lectura se deja pedida a Windows entre una llamada y otra (E/S solapada): un mando mudo solo hace volver leer() con
None, y ningún informe se pierde. Al D10 no se le escribe jamás: sus rutas se abren solo para leer.
"""
import ctypes
import ctypes.wintypes as w
import re
import threading
import time

k = ctypes.WinDLL("kernel32", use_last_error=True)
hid = ctypes.WinDLL("hid", use_last_error=True)


class _Solapado(ctypes.Structure):
    _fields_ = [("Internal", ctypes.c_size_t), ("InternalHigh", ctypes.c_size_t), ("Offset", w.DWORD), ("OffsetHigh", w.DWORD),
                ("hEvent", w.HANDLE)]


class _Caps(ctypes.Structure):
    _fields_ = [("Usage", w.USHORT), ("UsagePage", w.USHORT), ("Input", w.USHORT), ("Output", w.USHORT), ("Feature", w.USHORT),
                ("resto", w.USHORT * 27)]


_N, _O = ctypes.POINTER(w.DWORD), ctypes.POINTER(_Solapado)
k.CreateFileW.restype = k.CreateEventW.restype = w.HANDLE
k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
k.CreateEventW.argtypes = [w.LPVOID, w.BOOL, w.BOOL, w.LPCWSTR]
k.ReadFile.argtypes = k.WriteFile.argtypes = [w.HANDLE, w.LPVOID, w.DWORD, _N, _O]
k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, _N, _O]
k.GetOverlappedResult.argtypes = [w.HANDLE, _O, _N, w.BOOL]
k.CancelIoEx.argtypes = [w.HANDLE, _O]
k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
k.ResetEvent.argtypes = k.CloseHandle.argtypes = [w.HANDLE]
hid.HidD_GetPreparsedData.argtypes = [w.HANDLE, ctypes.POINTER(w.LPVOID)]
hid.HidD_FreePreparsedData.argtypes = [w.LPVOID]
hid.HidP_GetCaps.argtypes = [w.LPVOID, ctypes.POINTER(_Caps)]

MALO = w.HANDLE(-1).value
LEER, ESCRIBIR, SOLAPADO = 0x80000000, 0x40000000, 0x40000000
PENDIENTE, CANCELADA = 997, 995
SE_FUE = {6, 22, 31, 55, 109, 232, 233, 433, 1167}      # errores de Windows que da un aparato que ya no está
PEDIR_FUNCION = 0xB0192                                  # IOCTL_HID_GET_FEATURE: como HidD_GetFeature, pero con límite de tiempo
LIMITE_MS = 500


def solo_lectura(ruta):
    """El D10 (cable y receptor) tiene un canal del fabricante: a ninguna ruta suya se le escribe."""
    return re.search(r"VID_(11C0|2345)&", ruta.upper()) is not None


class HidWin:
    """leer(ms) → bytes o None · escribir(b) → bool · funcion(id, n) → bytes o None · vivo · cerrar().
    Lee un hilo cada vez; escribir y cerrar pueden llamarse desde otro. Si la ruta no está: OSError."""

    def __init__(self, ruta):
        self.ruta, self.vivo = ruta, True
        self._solo_leer = solo_lectura(ruta)
        self._h = self._abrir()
        entrada, self._salida, self._funcion = self._medidas()
        self._buf = ctypes.create_string_buffer(entrada or 1024)
        self._ov = self._nuevo()
        self._pedida = False
        self._cerrando = False
        self._leyendo, self._enviando = threading.Lock(), threading.Lock()

    def _abrir(self):
        error = 0
        for permiso in ((LEER,) if self._solo_leer else (LEER | ESCRIBIR, LEER)):
            h = k.CreateFileW(self.ruta, permiso, 3, None, 3, SOLAPADO, None)
            if h not in (None, MALO):
                self._solo_leer = not permiso & ESCRIBIR
                return h
            error = ctypes.get_last_error()
        raise ctypes.WinError(error)

    def _medidas(self):
        """Tamaños de los informes de entrada, salida y función (0 si no es un aparato HID)."""
        p, c = w.LPVOID(), _Caps()
        if not hid.HidD_GetPreparsedData(self._h, ctypes.byref(p)):
            return 0, 0, 0
        hid.HidP_GetCaps(p, ctypes.byref(c))
        hid.HidD_FreePreparsedData(p)
        return c.Input, c.Output, c.Feature

    @staticmethod
    def _nuevo():
        o = _Solapado()
        o.hEvent = k.CreateEventW(None, True, False, None)
        return o

    def _fallo(self, error):
        if error in SE_FUE:
            self.vivo = False

    # ---------------------------------------------------------------- leer
    def leer(self, ms):
        fin = time.perf_counter() + ms / 1000
        with self._leyendo:
            while self.vivo and not self._cerrando:
                if not self._pedida and not self._pedir():
                    return None
                queda = max(0, int((fin - time.perf_counter()) * 1000 + 0.5))
                if k.WaitForSingleObject(self._ov.hEvent, queda) != 0:
                    return None                              # sigue pedida: el informe saldrá en la próxima llamada
                n = w.DWORD()
                bien = k.GetOverlappedResult(self._h, ctypes.byref(self._ov), ctypes.byref(n), False)
                error = 0 if bien else ctypes.get_last_error()
                self._pedida = False
                if bien:
                    return self._buf.raw[:n.value]
                if error != CANCELADA:                       # cancelada = acabó el hilo que la pidió: se pide otra vez
                    self.vivo = False
            return None

    def _pedir(self):
        k.ResetEvent(self._ov.hEvent)
        if not k.ReadFile(self._h, self._buf, len(self._buf), None, ctypes.byref(self._ov)):
            error = ctypes.get_last_error()
            if error != PENDIENTE:
                self.vivo = False
                return False
        self._pedida = True
        return True

    # ---------------------------------------------------------------- escribir y preguntar
    def _con_limite(self, orden):
        """orden(solapado) lanza la petición. → bytes hechos, o None si falla o tarda demasiado."""
        with self._enviando:
            if not self.vivo or self._cerrando:
                return None
            o, n = self._nuevo(), w.DWORD()
            try:
                if not orden(ctypes.byref(o)):
                    error = ctypes.get_last_error()
                    if error != PENDIENTE:
                        self._fallo(error)
                        return None
                    if k.WaitForSingleObject(o.hEvent, LIMITE_MS) != 0:
                        k.CancelIoEx(self._h, ctypes.byref(o))
                if not k.GetOverlappedResult(self._h, ctypes.byref(o), ctypes.byref(n), True):
                    self._fallo(ctypes.get_last_error())
                    return None
                return n.value
            finally:
                k.CloseHandle(o.hEvent)

    def escribir(self, b):
        if self._solo_leer:
            return False
        b = bytes(b).ljust(self._salida, b"\0")              # Windows exige el tamaño entero del informe
        return self._con_limite(lambda o: k.WriteFile(self._h, b, len(b), None, o)) is not None

    def funcion(self, numero, largo):
        if self._solo_leer:
            return None
        b = ctypes.create_string_buffer(max(largo, self._funcion))
        b[0] = bytes([numero])
        n = self._con_limite(lambda o: k.DeviceIoControl(self._h, PEDIR_FUNCION, b, len(b), b, len(b), None, o))
        return b.raw[:min(n, largo)] if n else None

    def cerrar(self):
        if self._cerrando:
            return
        self._cerrando = True
        k.CancelIoEx(self._h, None)                          # despierta a quien esté leyendo o escribiendo
        with self._leyendo, self._enviando:
            self.vivo = False
            if self._pedida:                                 # Windows no debe tocar la memoria después de cerrar
                k.CancelIoEx(self._h, ctypes.byref(self._ov))
                k.GetOverlappedResult(self._h, ctypes.byref(self._ov), ctypes.byref(w.DWORD()), True)
            k.CloseHandle(self._h)
            k.CloseHandle(self._ov.hEvent)
