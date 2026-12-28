"""Lo común a los mandos de PlayStation (ds4.py y dualsense.py): CRC, calibración del movimiento, panel y el lector.

Solo se les mandan informes de salida normales (motores y luz) y se LEEN informes de función: nunca se escribe en su
memoria. Un informe con el CRC mal, de otro tamaño o desconocido se descarta: nunca se convierte en botones.
"""
import struct
import threading
import time
import zlib
from dataclasses import dataclass

import xinput_d10
from mandos import catalogo, hid_win
from mandos.extras import Extras, Lector

ENTRADA, SALIDA, FUNCION = 0xA1, 0xA2, 0xA3          # semilla del CRC según qué informe es
NEUTRO = xinput_d10.reporte14(0, 0, 0, 0, 0, 0, 0)
ARRIBA, ABAJO, IZQ, DER = 0x0001, 0x0002, 0x0004, 0x0008
CRUCETA = (ARRIBA, ARRIBA | DER, DER, ABAJO | DER, ABAJO, ABAJO | IZQ, IZQ, ARRIBA | IZQ)
CALLADO = 0.5                                        # s sin informes: se suelta todo (se apagó o se alejó)
MALOS = 10                                           # informes estropeados seguidos: volver a abrir


def crc(semilla, b):
    return struct.pack("<I", zlib.crc32(bytes([semilla]) + b))


def crc_bien(semilla, d):
    return len(d) > 4 and crc(semilla, d[:-4]) == bytes(d[-4:])


# ---------------------------------------------------------------- movimiento
@dataclass(frozen=True)
class Cal:
    """giro: °/s por unidad en cada eje · acel: (unidades que sobran, g por unidad) en cada eje."""
    giro: tuple = (1 / 16, 1 / 16, 1 / 16)
    acel: tuple = ((0.0, 1 / 8192),) * 3


def calibracion(d, juntos=True):
    """Del informe de calibración del mando. juntos: más y menos van seguidos en cada eje (si no, primero los tres
    «más»). Lo que venga a cero (mandos copia) se queda con el valor normal."""
    if not d or len(d) < 35:
        return Cal()
    v = struct.unpack_from("<17h", d, 1)
    bias = v[:3]
    mas, menos = (v[3:9:2], v[4:10:2]) if juntos else (v[3:6], v[6:9])
    vuelta = v[9] + v[10]
    giro = []
    for i in range(3):
        ancho = abs(mas[i] - bias[i]) + abs(menos[i] - bias[i])
        giro.append(vuelta / ancho if ancho and vuelta > 0 else 1 / 16)
    acel = []
    for i in range(3):
        p, m = v[11 + 2 * i], v[12 + 2 * i]
        acel.append((p - (p - m) / 2, 2 / (p - m)) if p - m > 0 else (0.0, 1 / 8192))
    return Cal(tuple(giro), tuple(acel))


def movimiento(d, i, cal):
    """(giro, acel) en las unidades y ejes de Extras, desde los 6 números de 16 bits que empiezan en d[i]."""
    gx, gy, gz, *a = struct.unpack_from("<6h", d, i)
    g = [x * k for x, k in zip((gx, gy, gz), cal.giro)]
    return (g[0], g[1], -g[2]), tuple((x - s) * k for x, (s, k) in zip(a, cal.acel))


def dedos(d, i, alto):
    """Los dos puntos del panel desde d[i] (4 bytes cada uno). alto: último valor de y."""
    out = []
    for j in (i, i + 4):
        if not d[j] & 0x80:                          # bit 7 = levantado
            x, y = d[j + 1] | (d[j + 2] & 15) << 8, d[j + 2] >> 4 | d[j + 3] << 4
            out.append((d[j] & 0x7F, min(1.0, x / 1919), min(1.0, y / alto)))
    return tuple(out)


# ---------------------------------------------------------------- botones
def eje(b):
    """0..255 → −32767..32767, con 128 = centro exacto."""
    v = b - 128
    return round(v * 32767 / (127 if v > 0 else 128))


def informe(palancas, l2, r2, b0, b1, ps):
    """14 bytes. b0: cruceta y □ ✕ ○ △; b1: L1 R1 L2 R2 Share Options L3 R3."""
    c = b0 & 15
    w = CRUCETA[c] if c < 8 else 0
    for bit, x in ((0x10, 0x4000), (0x20, 0x1000), (0x40, 0x2000), (0x80, 0x8000)):
        if b0 & bit:
            w |= x
    for bit, x in ((0x01, 0x0100), (0x02, 0x0200), (0x10, 0x0020), (0x20, 0x0010), (0x40, 0x0040), (0x80, 0x0080)):
        if b1 & bit:
            w |= x
    if ps:
        w |= 0x0400
    lx, ly, rx, ry = palancas
    # mandos sin gatillo analógico: solo dicen «pulsado»
    return xinput_d10.reporte14(w, l2 or (255 if b1 & 4 else 0), r2 or (255 if b1 & 8 else 0), eje(lx), -eje(ly), eje(rx), -eje(ry))


# ---------------------------------------------------------------- lector
def a_quien(aparato):
    return (aparato.clave, aparato.conexion) if aparato else None


class LectorSony(Lector):
    """aparato: función → el Aparato de ahora (o None), o un Aparato. Los hijos dicen cómo se lee y se escribe."""
    BLOQUEA = True
    MANDA_SIEMPRE = True
    REPETIR = 1.0                                    # s: por Bluetooth los motores se paran solos si nadie insiste

    def __init__(self, aparato, abrir=hid_win.HidWin):
        self.aparato = aparato if callable(aparato) else lambda: aparato
        self._abrir = abrir
        self.extras = Extras()
        self._h = None
        self._cerrojo = threading.Lock()
        self._motores, self._rgb, self._parpadeo = (0, 0), None, None

    # lo que cambia en cada familia
    def _al_abrir(self, h):
        raise NotImplementedError

    def _traducir(self, d):
        raise NotImplementedError

    def _salida(self, motores, rgb, parpadeo):
        raise NotImplementedError

    def ranura_de(self, _):
        self.cerrar()
        a = self.aparato()
        if a is None or a.tipo != "hid" or self.desconocido == a_quien(a):       # (no se insiste: sus datos no se entienden)
            return None
        self.desconocido = None
        self.ficha, self.bt = catalogo.ficha(a.modelo), a.conexion == "bluetooth"
        try:
            h = self._abrir(a.ruta)
        except OSError:
            return None
        self._n, self._r, self._malos, self._dato, self._t_envio = 0, NEUTRO, 0, time.perf_counter(), 0.0
        self.extras, self._suelto = Extras(), True
        self._motores, self._rgb, self._parpadeo = (0, 0), None, None
        self._al_abrir(h)
        self.apuntados = 0
        self._h = h
        return h

    def leer(self, h):
        if h is None or h is not self._h:
            return None
        d = h.leer(8)
        ahora = time.perf_counter()
        if d is None:
            if not h.vivo:
                return None
            if ahora - self._dato > CALLADO and not self._suelto:      # calló con algo pulsado: se suelta
                self._suelto, self._r, self.extras = True, NEUTRO, Extras(bateria=self.extras.bateria)
                self._n += 1
        else:
            self.apunta(d)
            t = self._traducir(d)
            if t is None:
                self._malos += 1
                if self._malos >= MALOS:
                    if not self._n:                  # ni uno bueno: manda datos que no se conocen
                        self.desconocido = a_quien(self.aparato())
                    return None
            else:
                (self._r, ex), self._malos, self._suelto, self._dato = t, 0, False, ahora
                self.extras = Extras(ex.botones, ex.giro, ex.acel, ex.dedos, ex.bateria or self.extras.bateria, ahora)
                self._n += 1
        if any(self._motores) and ahora - self._t_envio > self.REPETIR:
            self._mandar(h)
        return self._n, self._r

    def _mandar(self, h):
        if "sin_salida" in self.ficha.banderas:
            return False
        with self._cerrojo:
            self._t_envio = time.perf_counter()
            return bool(h.escribir(self._salida(self._motores, self._rgb, self._parpadeo)))

    def vibrar(self, h, grande, pequeno):
        if h is None or h is not self._h:
            return False
        nuevo = tuple(max(0, min(255, int(v))) for v in (grande, pequeno))
        if nuevo == self._motores == (0, 0):
            return True                              # ya está parado: no se manda nada a quien no vibró
        self._motores = nuevo
        return self._mandar(h)

    def luz(self, h, rgb, parpadeo=None):
        if h is None or h is not self._h or "luz" not in self.ficha.extras:
            return False
        if (tuple(rgb), parpadeo) == (self._rgb, self._parpadeo):
            return True
        self._rgb, self._parpadeo = tuple(rgb), parpadeo
        return self._mandar(h)

    def cerrar(self):
        h, self._h = self._h, None
        if h is not None:
            if any(self._motores):
                self._motores = (0, 0)
                self._mandar(h)
            h.cerrar()
