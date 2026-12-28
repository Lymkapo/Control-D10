"""DualShock 4 y mandos compatibles con PS4: traducir sus informes y mandarles vibración y luz.
Los datos salen de documentación pública (fuentes en el plan); la etiqueta «Sin probar» lo recuerda en la app.

    por cable: informe 0x01, 64 bytes, datos desde el 1 · por Bluetooth: 0x11, 78 bytes, datos desde el 3, con CRC
    Bluetooth recién conectado: 0x01 corto (solo botones y palancas) hasta que se lee la calibración
"""
from mandos import sony
from mandos.extras import Extras

CAL_USB, CAL_BT = (0x02, 37), (0x05, 41)


def traducir(d, ficha, cal, bluetooth=None):
    """Un informe del mando → (14 bytes, Extras), o None si no vale."""
    if not d:
        return None
    if d[0] == 0x11:
        if len(d) < 78 or not sony.crc_bien(sony.ENTRADA, d[:78]):
            return None
        return _datos(d, 3, ficha, cal)
    if d[0] == 0x01 and len(d) >= 64 and not bluetooth:
        return _datos(d, 1, ficha, cal)
    if d[0] == 0x01 and len(d) >= 10 and (bluetooth or bluetooth is None and len(d) < 64):
        if "bt_simple" in ficha.banderas and len(d) >= 64:
            return _datos(d, 1, ficha, cal)
        return _botones(d, 1), Extras(botones=_mas(d, 1))
    return None


def _botones(d, i):
    return sony.informe(d[i:i + 4], d[i + 7], d[i + 8], d[i + 4], d[i + 5], d[i + 6] & 1)


def _mas(d, i):
    return frozenset({"Touch"} if d[i + 6] & 2 else ())


def _datos(d, i, ficha, cal):
    giro, acel = sony.movimiento(d, i + 12, cal) if "giro" in ficha.extras else (None, None)
    grupos = min(d[i + 32], (len(d) - i - 33) // 9)
    dedos = sony.dedos(d, i + 33 + 9 * (grupos - 1) + 1, 941) if grupos and "tactil" in ficha.extras else ()
    return _botones(d, i), Extras(_mas(d, i), giro, acel, dedos, bateria(d[i + 29]) if "bateria" in ficha.extras else None)


def bateria(b):
    n, cable = b & 15, bool(b & 16)
    if n > 11:                                       # 14 y 15: error de tensión o de temperatura
        return None
    return (min(100, n * 10 + 5) if n < 10 else 100), cable


def calibracion(d, bluetooth):
    if bluetooth and not (d and sony.crc_bien(sony.FUNCION, d[:41])):
        return sony.Cal()
    return sony.calibracion(d, juntos=not bluetooth)


def salida(ficha, bluetooth, grande, pequeno, rgb=None, parpadeo=None):
    """Informe de salida. rgb None: la luz no se toca. parpadeo: (encendido, apagado) en segundos, o None."""
    corto = not bluetooth or "bt_simple" in ficha.banderas
    b, i = (bytearray(32), 1) if corto else (bytearray(78), 3)
    if corto:
        b[0] = 0x05
    else:
        b[0], b[1] = 0x11, 0xC4                      # HID + CRC, y un informe cada 4 ms
    b[i] = 0x01 | (0x02 | 0x04 if rgb is not None else 0)
    b[i + 3], b[i + 4] = pequeno, grande
    if rgb is not None:
        b[i + 5:i + 8] = bytes(rgb)
        if parpadeo:
            b[i + 8], b[i + 9] = (max(1, min(255, round(s * 100))) for s in parpadeo)
    if not corto:
        b[74:78] = sony.crc(sony.SALIDA, bytes(b[:74]))
    return bytes(b)


class LectorDS4(sony.LectorSony):
    def _al_abrir(self, h):
        self.receptor = self.aparato().conexion == "receptor"
        pide = CAL_BT if self.bt else CAL_USB
        # por Bluetooth, pedirla es también lo que hace que el mando mande sus informes completos
        d = h.funcion(*pide) if self.bt or "sin_calibrar_giro" not in self.ficha.banderas else None
        self.cal = sony.Cal() if "sin_calibrar_giro" in self.ficha.banderas else calibracion(d, self.bt)

    def _traducir(self, d):
        if self.receptor and d and d[0] == 0x01 and len(d) >= 64 and d[31] & 4:      # adaptador de Sony sin su mando
            return sony.NEUTRO, Extras()
        return traducir(d, self.ficha, self.cal, self.bt)

    def _salida(self, motores, rgb, parpadeo):
        return salida(self.ficha, self.bt, *motores, rgb, parpadeo)
