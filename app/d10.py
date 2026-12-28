"""Lectura del mando EasySMX D10 (modo XInput) por el canal del fabricante MI_02.

Solo lee: nunca envía nada a MI_02. La vibración va por XInput (lo normal de Windows).
"""
import ctypes
import ctypes.wintypes as w
import threading
import time
import uuid

import aparatos   # cable (MI_02) o receptor inalámbrico (MI_01 COL04): mismo mapa de botones

VID = "vid_11c0"
PID_XINPUT = "pid_5506"
PID_DINPUT = "pid_5505"

# (byte, bit) de cada botón en el reporte de 64 bytes de MI_02
BOTONES = {
    "A": (7, 0x01), "B": (7, 0x02), "X": (7, 0x04), "Y": (7, 0x08),
    "Izq": (7, 0x40), "Der": (7, 0x80),
    "Arriba": (8, 0x01), "Abajo": (8, 0x02), "Start": (8, 0x08), "LB": (8, 0x10),
    "LT": (8, 0x20), "L3": (8, 0x40), "RB": (8, 0x80),
    "RT": (9, 0x01), "R3": (9, 0x02), "Back": (9, 0x10), "Guide": (9, 0x80),
    "M1": (10, 0x01), "M2": (10, 0x02),  # traseros: izquierdo y derecho
}

_cm = ctypes.windll.cfgmgr32
_k = ctypes.windll.kernel32
_k.CreateFileW.restype = w.HANDLE
_k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
_k.CancelIoEx.argtypes = [w.HANDLE, w.LPVOID]
_k.ReadFile.argtypes = [w.HANDLE, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD), w.LPVOID]
_k.CloseHandle.argtypes = [w.HANDLE]
_INVALID = w.HANDLE(-1).value


class _GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]


def _rutas_hid():
    g = _GUID()
    ctypes.memmove(g.b, uuid.UUID("4d1e55b2-f16f-11cf-88cb-001111000030").bytes_le, 16)
    n = ctypes.c_ulong()
    _cm.CM_Get_Device_Interface_List_SizeW(ctypes.byref(n), ctypes.byref(g), None, 0)
    buf = ctypes.create_unicode_buffer(n.value)
    _cm.CM_Get_Device_Interface_ListW(ctypes.byref(g), None, buf, n.value, 0)
    return [p for p in ctypes.wstring_at(ctypes.addressof(buf), n.value).split("\0") if p]


class Estado:
    """Último estado leído del mando."""

    def __init__(self):
        self.conexion = "buscando"  # "xinput", "dinput", "desconectado"
        self.botones = {k: False for k in BOTONES}
        self.sticks = [128, 128, 128, 128]  # LX, LY, RX, RY en bruto (0-255, LY/RY: 0 = arriba)
        self.gatillos = [0, 0]  # LT, RT (0-255)
        self.ultimo = 0.0   # time.monotonic() del último dato del canal del fabricante
        self.abierto = 0.0  # time.monotonic() de cuando se abrió el canal


def elegir_canal(canales, ruta=None):
    """De los canales de D10 conectados, el que hay que leer: `ruta` si se pidió uno (None si no está: nunca los
    traseros de otro D10) o, si no, el primero."""
    if ruta is None:
        return canales[0] if canales else None
    return next((c for c in canales if c.lower() == ruta.lower()), None)


class LectorD10(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.estado = Estado()
        self._canal = None          # None = el primero que haya
        self._h = None

    def poner_canal(self, ruta):
        """Con varios D10: leer solo este canal (None = el primero que haya)."""
        if ruta != self._canal:
            self._canal = ruta
            h = self._h
            if h:                   # despierta la lectura para volver a elegir
                _k.CancelIoEx(h, None)

    def _parsear(self, d):
        e = self.estado
        for k, (byte, bit) in BOTONES.items():
            e.botones[k] = bool(d[byte] & bit)
        e.ultimo = time.monotonic()
        e.sticks = [d[3], d[4], d[5], d[6]]
        e.gatillos = [d[11], d[12]]

    def run(self):
        while True:
            rutas = _rutas_hid()
            pedido = self._canal
            mi02 = elegir_canal([r for r in rutas if aparatos.es_canal(r)], pedido)   # MI_02 del cable o COL04 del receptor
            if not mi02:
                dinput = any(VID in r.lower() and PID_DINPUT in r.lower() for r in rutas)
                self.estado.conexion = "dinput" if dinput else "desconectado"
                time.sleep(1)
                continue
            h = _k.CreateFileW(mi02, 0x80000000, 3, None, 3, 0, None)
            if h is None or h == _INVALID:
                self.estado.conexion = "desconectado"
                time.sleep(1)
                continue
            self.estado.abierto = time.monotonic()
            self.estado.conexion = "xinput"
            self._h = h
            buf = (ctypes.c_ubyte * 65)()
            leidos = w.DWORD()
            while pedido == self._canal and _k.ReadFile(h, buf, 65, ctypes.byref(leidos), None):
                d = bytes(buf[:leidos.value])
                if len(d) >= 13 and d[0] in aparatos.CABECERAS:
                    self._parsear(d)
            self._h = None
            _k.CloseHandle(h)
            self.estado.conexion = "desconectado"
            time.sleep(0.5 if pedido == self._canal else 0)


# ---------- Vibración por XInput ----------
class _Vib(ctypes.Structure):
    _fields_ = [("izq", ctypes.c_ushort), ("der", ctypes.c_ushort)]


class _XState(ctypes.Structure):
    _fields_ = [("pkt", ctypes.c_uint), ("pad", ctypes.c_ubyte * 12)]


_xi = ctypes.windll.xinput1_4


def vibrar(segundos=0.6, fuerza=0.8):
    """Hace vibrar el primer mando XInput conectado. Devuelve False si no hay ninguno."""
    for i in range(4):
        if _xi.XInputGetState(i, ctypes.byref(_XState())) == 0:
            v = int(65535 * fuerza)

            def _hilo():
                _xi.XInputSetState(i, ctypes.byref(_Vib(v, v)))
                time.sleep(segundos)
                _xi.XInputSetState(i, ctypes.byref(_Vib(0, 0)))

            threading.Thread(target=_hilo, daemon=True).start()
            return True
    return False
