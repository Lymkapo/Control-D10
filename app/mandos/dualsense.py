"""DualSense y DualSense Edge: traducir sus informes y mandarles vibración y luz (documentación pública; ver el plan).

    por cable: informe 0x01, 64 bytes, datos desde el 1 · por Bluetooth: 0x31, 78 bytes, datos desde el 2, con CRC
    Bluetooth recién conectado: 0x01 corto, con la forma del PS4, hasta que se lee la calibración
Los gatillos adaptativos se mandan siempre apagados: la app no los usa.
"""
import struct

from mandos import ds4, sony
from mandos.extras import Extras

CAL, FIRMWARE = (0x05, 41), (0x20, 64)
VIBRA_NUEVA = 0x0215                                 # firmware 2.21: cambia la forma de pedir la vibración
MAS = (("Touch", 0x02), ("Mic", 0x04), ("FnI", 0x10), ("FnD", 0x20), ("M1", 0x40), ("M2", 0x80))


def traducir(d, ficha, cal, bluetooth=None):
    if not d:
        return None
    if d[0] == 0x31:
        if len(d) < 78 or not sony.crc_bien(sony.ENTRADA, d[:78]):
            return None
        i = 2
    elif d[0] == 0x01 and len(d) >= 64 and not bluetooth:
        i = 1
    elif d[0] == 0x01 and len(d) >= 10 and (bluetooth or bluetooth is None and len(d) < 64):
        return ds4._botones(d, 1), Extras(botones=ds4._mas(d, 1))
    else:
        return None
    r = sony.informe(d[i:i + 4], d[i + 4], d[i + 5], d[i + 7], d[i + 8], d[i + 9] & 1)
    mas = frozenset(k for k, bit in MAS if d[i + 9] & bit and k in ficha.botones)
    giro, acel = sony.movimiento(d, i + 15, cal)
    return r, Extras(mas, giro, acel, sony.dedos(d, i + 32, 1079), bateria(d[i + 52]))


def bateria(b):
    n, carga = b & 15, b >> 4
    if carga > 2 or n > 10:                          # 10, 11 y 15: error de tensión o de temperatura
        return None
    return (100 if carga == 2 else min(100, n * 10 + 5)), carga in (1, 2)


def calibracion(d, bluetooth):
    if bluetooth and not (d and sony.crc_bien(sony.FUNCION, d[:41])):
        return sony.Cal()
    return sony.calibracion(d)


def salida(ficha, bluetooth, grande, pequeno, rgb=None, parpadeo=None, nueva=True, contador=0, soltar=False):
    """parpadeo no existe en este mando (lo hace la app cambiando el color). soltar: que el mando deje su animación
    de luz de Bluetooth."""
    b, i = (bytearray(63), 1) if not bluetooth else (bytearray(78), 3)
    if bluetooth:
        b[0], b[1], b[2] = 0x31, (contador & 15) << 4, 0x10
    else:
        b[0] = 0x02
    b[i] = 0x02 if nueva or ficha.modelo == "edge" else 0x03
    if nueva or ficha.modelo == "edge":
        b[i + 38] = 0x04
    b[i + 2], b[i + 3] = pequeno, grande
    if soltar:
        b[i + 1] = 0x08
    elif rgb is not None:
        b[i + 1] = 0x04 | 0x10
        b[i + 44:i + 47] = bytes(rgb)
    if bluetooth:
        b[74:78] = sony.crc(sony.SALIDA, bytes(b[:74]))
    return bytes(b)


class LectorDualSense(sony.LectorSony):
    def _al_abrir(self, h):
        self.cal = calibracion(h.funcion(*CAL), self.bt)
        f = h.funcion(*FIRMWARE)
        self.nueva = self.ficha.modelo == "edge" or bool(f and len(f) >= 46 and struct.unpack_from("<H", f, 44)[0] >= VIBRA_NUEVA)
        self._contador, self._luz_suelta = 0, not self.bt

    def _traducir(self, d):
        return traducir(d, self.ficha, self.cal, self.bt)

    def _salida(self, motores, rgb, parpadeo):
        soltar = rgb is not None and not self._luz_suelta
        if soltar:
            self._luz_suelta = True
        self._contador += 1
        return salida(self.ficha, self.bt, *motores, rgb, None, self.nueva, self._contador, soltar)

    def luz(self, h, rgb, parpadeo=None):
        if h is not None and h is self._h and not self._luz_suelta:      # primero, que deje su animación
            self._rgb = tuple(rgb)
            self._mandar(h)
            self._rgb = None
        return super().luz(h, rgb, parpadeo)
