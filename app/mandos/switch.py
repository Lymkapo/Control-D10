"""Switch Pro (y los mandos que se hacen pasar por él, como el D10 en modo Switch): leer, vibrar y arrancar.

Al conectar (y cada vez que el mando se
apaga y se enciende) manda informes simples (0x3F): hay que pedirle los completos (0x30). Todo se pide sin esperar
parado: leer() va mandando cada orden y mirando si llegó la respuesta.

SEGURIDAD: orden() solo deja las seis órdenes de PERMITIDAS. Las que escriben o borran memoria, olvidan o reinician el
mando (0x01, 0x06, 0x07, 0x11, 0x12) dan error antes de enviarse.
"""
import math
import struct
import threading
import time

import xinput_d10
from mandos import hid_win
from mandos.extras import Extras, Lector

INFO, MODO, LEER_MEMORIA, LUCES, GIRO, VIBRA = 0x02, 0x03, 0x10, 0x30, 0x40, 0x48
PERMITIDAS = frozenset({INFO, MODO, LEER_MEMORIA, LUCES, GIRO, VIBRA})
NADA = bytes([0x00, 0x01, 0x40, 0x40]) * 2
NEUTRO = xinput_d10.reporte14(0, 0, 0, 0, 0, 0, 0)
# dónde guarda el mando su calibración: (dirección, bytes); la del usuario vale si empieza por B2 A1
PAL_USUARIO, PAL_FABRICA, GIRO_FABRICA, GIRO_USUARIO = (0x8010, 22), (0x603D, 18), (0x6020, 24), (0x8026, 26)
CALLADO = 0.5
REINTENTO, VECES = 0.5, 3

# claves por el SITIO del botón (como en el Xbox): el de abajo, que lleva la B, es «A»
B3 = ((0x01, 0x4000), (0x02, 0x8000), (0x04, 0x1000), (0x08, 0x2000), (0x40, 0x0200))                 # Y X B A R
B4 = ((0x01, 0x0020), (0x02, 0x0010), (0x04, 0x0080), (0x08, 0x0040), (0x10, 0x0400))                 # − + StickD StickI Home
B5 = ((0x01, 0x0002), (0x02, 0x0001), (0x04, 0x0008), (0x08, 0x0004), (0x40, 0x0100))                 # ↓ ↑ → ← L
S1 = ((0x01, 0x1000), (0x02, 0x2000), (0x04, 0x4000), (0x08, 0x8000), (0x10, 0x0100), (0x20, 0x0200))   # informe simple
S2 = ((0x01, 0x0020), (0x02, 0x0010), (0x04, 0x0040), (0x08, 0x0080), (0x10, 0x0400))
CRUCETA = (1, 1 | 8, 8, 2 | 8, 2, 2 | 4, 4, 1 | 4)


# ---------------------------------------------------------------- calibración
class Cal:
    """palancas: por eje (centro, hacia menos, hacia más) · giro y acel: (lo que sobra, por unidad) en cada eje."""

    def __init__(self):
        self.palancas = [(2048, 1700, 1700)] * 4
        self.giro = [(0.0, 0.061)] * 3
        self.acel = [(0.0, 1 / 4096)] * 3

    def poner_palanca(self, lado, b):
        """b: 9 bytes, seis números de 12 bits. Izquierda: más, centro, menos; derecha: centro, menos, más."""
        if len(b) < 9 or b[:9] == b"\xff" * 9:
            return
        v = [n for i in (0, 3, 6) for n in (b[i] | (b[i + 1] & 15) << 8, b[i + 1] >> 4 | b[i + 2] << 4)]
        mas, centro, menos = (v[0:2], v[2:4], v[4:6]) if lado == 0 else (v[4:6], v[0:2], v[2:4])
        for e in (0, 1):
            if 1000 < centro[e] < 3100 and mas[e] > 300 and menos[e] > 300:
                self.palancas[lado * 2 + e] = (centro[e], menos[e], mas[e])

    def poner_movimiento(self, b):
        """b: 24 bytes: acelerómetro (origen y valor a 4 g) y giroscopio (origen y valor a 816 °/s)."""
        if len(b) < 24 or b[:24] == b"\xff" * 24:
            return
        v = struct.unpack_from("<12h", b)
        for i in range(3):
            if v[3 + i] - v[i] > 1000:
                self.acel[i] = (0.0, 4 / (v[3 + i] - v[i]))
            if v[9 + i] - v[6 + i] > 1000:
                self.giro[i] = (float(v[6 + i]), 816 / (v[9 + i] - v[6 + i]))


# ---------------------------------------------------------------- informes
def _eje(v, cal):
    c, menos, mas = cal
    v -= c
    return max(-32767, min(32767, round(v * 32767 / (mas if v > 0 else menos))))


def _bits(b, tabla):
    return sum(x for bit, x in tabla if b & bit)


def traducir(d, cal):
    """(14 bytes, Extras) de un informe 0x30, 0x21 o 0x3F; None si es otro o viene corto. Sin movimiento, giro None."""
    if not d:
        return None
    if d[0] == 0x3F and len(d) >= 12:
        w = _bits(d[1], S1) | _bits(d[2], S2) | (CRUCETA[d[3]] if d[3] < 8 else 0)
        p = [max(-32767, min(32767, v - 0x8000)) for v in struct.unpack_from("<4H", d, 4)]
        return (xinput_d10.reporte14(w, 255 * bool(d[1] & 0x40), 255 * bool(d[1] & 0x80), p[0], -p[1], p[2], -p[3]),
                Extras(botones=frozenset({"Captura"} if d[2] & 0x20 else ())))
    if d[0] not in (0x30, 0x21) or len(d) < (49 if d[0] == 0x30 else 13):
        return None
    w = _bits(d[3], B3) | _bits(d[4], B4) | _bits(d[5], B5)
    crudo = [v for t in (d[6:9], d[9:12]) for v in (t[0] | (t[1] & 15) << 8, t[1] >> 4 | t[2] << 4)]
    p = [_eje(v, c) for v, c in zip(crudo, cal.palancas)]
    giro = acel = None
    if d[0] == 0x30:
        m = [struct.unpack_from("<6h", d, 13 + 12 * i) for i in range(3)]             # 3 muestras: la media conserva el giro
        a = [(sum(x[i] for x in m) / 3 - s) * k for i, (s, k) in enumerate(cal.acel)]
        g = [(sum(x[3 + i] for x in m) / 3 - s) * k for i, (s, k) in enumerate(cal.giro)]
        giro, acel = (-g[1], g[2], g[0]), (-a[1], a[2], -a[0])                        # a los ejes de Extras
    return (xinput_d10.reporte14(w, 255 * bool(d[5] & 0x80), 255 * bool(d[3] & 0x80), *p),
            Extras(frozenset({"Captura"} if d[4] & 0x20 else ()), giro, acel, (), (min(4, d[2] >> 5) * 25, bool(d[2] & 0x10))))


def orden(sub, datos=b"", n=0):
    """Informe 0x01 con una orden de las permitidas; cualquier otra: ValueError (no llega a salir)."""
    if sub not in PERMITIDAS or sub == MODO and bytes(datos) != b"\x30":
        raise ValueError(f"orden {sub:#04x} no permitida")
    return bytes([0x01, n & 15]) + NADA + bytes([sub]) + bytes(datos)


def _fuerza(v):
    """0..255 → la fuerza como la codifica el mando (curva de su documentación pública)."""
    a = max(0, min(255, v)) / 255
    if a <= 0:
        return 0
    if a < 0.12:
        return max(1, round((math.log2(a * 1000) * 32 - 0x60) / (5 - a * a)) - 1) if a > 0.01 else 1
    return round(math.log2(a * 17) * 16) if a < 0.23 else min(100, round(math.log2(a * 8.7) * 32))


def vibracion(grande, pequeno):
    """Los 8 bytes de vibración (iguales a los dos lados): grave a 160 Hz = motor grande, aguda a 320 Hz = pequeño."""
    alta, baja = _fuerza(pequeno) * 2, _fuerza(grande)
    return bytes([0x00, 0x01 + alta, 0x40 | (0x80 if baja & 1 else 0), 0x40 + baja // 2]) * 2


# ---------------------------------------------------------------- lector
class LectorSwitch(Lector):
    BLOQUEA = True
    MANDA_SIEMPRE = True

    def __init__(self, aparato, abrir=hid_win.HidWin, reloj=time.perf_counter):
        self.aparato = aparato if callable(aparato) else lambda: aparato
        self._abrir, self._reloj = abrir, reloj
        self.extras, self._h, self._motores = Extras(), None, (0, 0)
        self.sin_respuesta = False                  # no contesta a lo que se le pide (se lee lo que mande)
        self._cerrojo = threading.Lock()

    def ranura_de(self, _):
        self.cerrar()
        a = self.aparato()
        if a is None or a.tipo != "hid":
            return None
        try:
            h = self._abrir(a.ruta)
        except OSError:
            return None
        self.usb = a.conexion == "cable"
        self.cal, self.extras, self._motores = Cal(), Extras(), (0, 0)
        self._n = self._cuenta = 0
        self._r, self._dato, self._suelto, self._t_vib = NEUTRO, self._reloj(), True, 0.0
        self._entre = 0.020 if self.usb else 0.060
        self.apuntados = 0
        self._empezar()
        self._h = h
        return h

    def _empezar(self):
        """Lo que hay que pedirle, en orden: [(tipo, datos)…]."""
        self.sin_respuesta = False
        self._pasos = [("usb", b) for b in (2, 3, 2, 4)] if self.usb else []
        memoria = [(LEER_MEMORIA, struct.pack("<IB", *z)) for z in (PAL_FABRICA, PAL_USUARIO, GIRO_FABRICA, GIRO_USUARIO)]
        self._pasos += [(MODO, b"\x30"), *memoria, (GIRO, b"\x01"), (VIBRA, b"\x01"), (LUCES, b"\x01")]
        self._intento, self._t_paso, self._t_hecho = 0, None, -9.0

    # ---- pedir sin esperar parado
    def _avanzar(self, h, ahora):
        if not self._pasos or ahora - self._t_hecho < self._entre:
            return
        tipo, datos = self._pasos[0]
        if self._t_paso is not None:
            if ahora - self._t_paso < (0.1 if tipo == "usb" else REINTENTO):
                return
            if self._intento >= VECES or tipo == "usb":           # no contesta: se sigue con lo siguiente
                if tipo == MODO:
                    self.sin_respuesta = True
                    self._pasos.clear()
                    return
                self._hecho(ahora)
                return
        self._intento, self._t_paso = self._intento + 1, ahora
        with self._cerrojo:
            if tipo == "usb":
                h.escribir(bytes([0x80, datos]))
            else:
                h.escribir(orden(tipo, datos, self._cuenta))
                self._cuenta += 1

    def _hecho(self, ahora):
        self._pasos.pop(0)
        self._intento, self._t_paso, self._t_hecho = 0, None, ahora

    def _respuesta(self, d, ahora):
        if d[0] == 0x81:
            if self._pasos and self._pasos[0][0] == "usb" and d[1] == self._pasos[0][1]:
                self._hecho(ahora)
            return
        if not self._pasos or len(d) < 20 or d[14] != self._pasos[0][0]:
            return
        if d[14] == LEER_MEMORIA:
            if d[15:20] != self._pasos[0][1]:
                return
            self._memoria((struct.unpack_from("<I", d, 15)[0], d[19]), d[20:20 + d[19]])
        self._hecho(ahora)

    def _memoria(self, zona, b):
        if zona == PAL_FABRICA:
            self.cal.poner_palanca(0, b[:9])
            self.cal.poner_palanca(1, b[9:])
        elif zona == PAL_USUARIO:
            for lado, i in ((0, 0), (1, 11)):
                if b[i:i + 2] == b"\xb2\xa1":
                    self.cal.poner_palanca(lado, b[i + 2:i + 11])
        elif zona == GIRO_FABRICA:
            self.cal.poner_movimiento(b)
        elif b[:2] == b"\xb2\xa1":
            self.cal.poner_movimiento(b[2:])

    # ---- leer
    def leer(self, h):
        if h is None or h is not self._h:
            return None
        self._avanzar(h, self._reloj())
        d = h.leer(8)
        ahora = self._reloj()
        if d is None:
            if not h.vivo:
                return None
            if ahora - self._dato > CALLADO and not self._suelto:       # (en 0x3F solo manda al cambiar algo: ahí no)
                self._suelto, self._r, self.extras = True, NEUTRO, Extras(bateria=self.extras.bateria)
                self._n += 1
        elif d:
            self.apunta(d)
            if d[0] in (0x21, 0x81):
                self._respuesta(d, ahora)
            if d[0] == 0x3F and not self._pasos and not self.sin_respuesta:
                self._empezar()                                         # se apagó y se encendió: otra vez en simple
            t = traducir(d, self.cal)
            if t:
                self._r, ex = t
                a = self.extras
                self.extras = Extras(ex.botones, ex.giro or a.giro, ex.acel or a.acel, (), ex.bateria or a.bateria, ahora)
                self._dato, self._suelto = ahora, d[0] == 0x3F
                self._n += 1
        if any(self._motores) and ahora - self._t_vib >= 0.040:         # el mando para solo si no se le insiste
            self._mandar_vib(h)
        return self._n, self._r

    # ---- vibrar
    def _mandar_vib(self, h):
        with self._cerrojo:
            self._t_vib = self._reloj()
            b = bytes([0x10, self._cuenta & 15]) + (vibracion(*self._motores) if any(self._motores) else NADA)
            self._cuenta += 1
            return bool(h.escribir(b))

    def vibrar(self, h, grande, pequeno):
        if h is None or h is not self._h:
            return False
        antes, self._motores = self._motores, tuple(max(0, min(255, int(v))) for v in (grande, pequeno))
        if any(self._motores):
            return self._mandar_vib(h)
        return self._mandar_vib(h) and self._mandar_vib(h) if any(antes) else True

    def cerrar(self):
        h, self._h = self._h, None
        if h is not None:
            if any(self._motores):
                self._motores = (0, 0)
                self._mandar_vib(h)
                self._mandar_vib(h)
            h.cerrar()
