"""Leer un mando que habla XInput por SU ruta (no por una ranura): el 360 de verdad junto al 360 virtual, dos Xbox
iguales y los que van por Bluetooth. Son las mismas órdenes que usa XInput por dentro, medidas con mandos de verdad. No se escribe nada en el mando: solo se lee y se pide vibrar.
"""
import ctypes
import ctypes.wintypes as w
import struct
import threading
import time

import xinput_d10
from mandos.extras import Extras, Lector

ESTADO, VIBRAR, BATERIA = 0x8000E00C, 0x8000A010, 0x8000E018
NIVELES = (0, 33, 66, 100)                       # Baja, Media, Alta, Llena
CADA_BATERIA = 10.0                              # s entre una mirada a la batería y la siguiente


class Windows:
    def __init__(self):
        self.k = k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = w.HANDLE
        k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
        k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD), w.LPVOID]
        k.CloseHandle.argtypes = [w.HANDLE]

    def abrir(self, ruta):
        h = self.k.CreateFileW(ruta, 0xC0000000, 3, None, 3, 0, None)
        return None if h in (None, w.HANDLE(-1).value) else h

    def orden(self, h, codigo, ent, sal):
        b, n = (ctypes.c_ubyte * max(sal, 1))(), w.DWORD()
        bien = self.k.DeviceIoControl(h, codigo, ent, len(ent), b if sal else None, sal, ctypes.byref(n), None)
        return bytes(b[:n.value]) if bien else None

    def cerrar(self, h):
        self.k.CloseHandle(h)


class LectorXUSB(Lector):
    """ruta: texto, o función que da la ruta de ahora (puede cambiar al reconectar) o None."""

    def __init__(self, ruta, io=None, con_bateria=False):
        self.ruta = ruta if callable(ruta) else lambda: ruta
        self.io = io or Windows()
        self.con_bateria = con_bateria if callable(con_bateria) else lambda: con_bateria    # solo por Bluetooth
        self.extras = Extras()
        self._h = None
        self._t_bat = -1e9
        self._cerrojo = threading.Lock()         # la vibración llega desde otro hilo

    def ranura_de(self, _):
        self.cerrar()
        ruta = self.ruta()
        h = self.io.abrir(ruta) if ruta else None
        if h is None:
            return None
        self._h = h
        if self.leer(h) is None:                 # hay canal pero no mando (receptor con el mando apagado)
            self.cerrar()
            return None
        return h

    def leer(self, h):
        with self._cerrojo:
            r = self.io.orden(h, ESTADO, b"\x01\x01\x00", 29) if h is not None and h == self._h else None
        if not r or len(r) < 23:
            return None
        self._mirar_bateria(h)
        return struct.unpack_from("<I", r, 5)[0], xinput_d10.reporte14(*struct.unpack_from("<HBBhhhh", r, 11))

    def _mirar_bateria(self, h):
        ahora = time.perf_counter()
        if ahora - self._t_bat < CADA_BATERIA:
            return
        self._t_bat = ahora
        if not self.con_bateria():
            self.extras = Extras()
            return
        with self._cerrojo:
            r = self.io.orden(h, BATERIA, b"\x02\x01\x00\x00", 4)
        hay = r and len(r) == 4 and r[2] in (2, 3) and r[3] < 4       # [versión, versión, tipo de pila, nivel]
        self.extras = Extras(bateria=(NIVELES[r[3]], False) if hay else None)

    def vibrar(self, h, grande, pequeno):
        g, p = (max(0, min(255, int(v))) for v in (grande, pequeno))
        with self._cerrojo:
            if h is None or h != self._h:
                return False
            return self.io.orden(h, VIBRAR, bytes([0, 0, g, p, 2]), 0) is not None

    def cerrar(self):
        with self._cerrojo:
            h, self._h = self._h, None
            if h is not None:
                self.io.cerrar(h)


def vibrar_ruta(ruta, grande, pequeno, segundos):
    """Vibración suelta de UN mando, por su ruta: nunca puede irse a otro. True si el mando la aceptó."""
    x = LectorXUSB(ruta)
    h = x.ranura_de(None)
    if h is None or not x.vibrar(h, grande, pequeno):
        x.cerrar()
        return False

    def fin():
        time.sleep(segundos)
        x.vibrar(h, 0, 0)
        x.cerrar()
    threading.Thread(target=fin, daemon=True).start()
    return True


class LectorX(Lector):
    """D10 y Xbox por cable: por XInput como siempre mientras sea el único de su tipo; si hay otro igual, cada uno por
    su ruta. `unico()` se mira al abrir y durante la lectura: si cambia, se corta para volver a elegir."""

    def __init__(self, ruta, unico, xi=xinput_d10, io=None, con_bateria=False, por_ruta_vibra=False, solo=None):
        """por_ruta_vibra: aunque se lea por XInput, vibrar por la ruta. Con el D10 y un Xbox a la vez, se vio que
        al vibrar el D10 vibraba el Xbox; por la ruta no puede confundirse.
        solo(): ¿es el único mando conectado? Si su ruta falla y hay más, no vibra ninguno (por ranura podría ser otro)."""
        self.unico, self.xi, self.por_ruta_vibra = unico, xi, por_ruta_vibra
        self.solo = solo or (lambda: True)
        self._hv = None
        self.por_ruta = LectorXUSB(ruta, io=io, con_bateria=con_bateria)
        self._xi = True

    @property
    def extras(self):
        return self.por_ruta.extras

    def ranura_de(self, vidpids):
        self._xi = bool(self.unico())
        self.por_ruta.cerrar()
        self._hv = None
        if not self._xi:
            return self.por_ruta.ranura_de(None)
        i = self.xi.ranura_de(vidpids)
        if i is not None and self.por_ruta_vibra:
            self._hv = self.por_ruta.ranura_de(None)
        return i

    def leer(self, h):
        if bool(self.unico()) != self._xi:
            return None
        return (self.xi if self._xi else self.por_ruta).leer(h)

    def vibrar(self, h, grande, pequeno):
        if self._hv is not None and self.por_ruta.vibrar(self._hv, grande, pequeno):
            return True
        if self._xi and self.por_ruta_vibra and not self.solo():
            return False
        return (self.xi if self._xi else self.por_ruta).vibrar(h, grande, pequeno)

    def cerrar(self):
        self._hv = None
        self.por_ruta.cerrar()
