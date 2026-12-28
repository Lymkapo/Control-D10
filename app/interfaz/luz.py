"""La barra de luz de los mandos de PlayStation: qué color toca ahora. Lógica pura.

    rgb, parpadeo = luz.color(cfg, bateria, t)      parpadeo = (encendida, apagada) en segundos, o None
"""
import math

COLORES = [("#7c4dff", "morado"), ("#3b82f6", "azul"), ("#22d3ee", "celeste"), ("#3ecf8e", "verde"), ("#facc15", "amarillo"),
           ("#f97316", "naranja"), ("#ef4444", "rojo"), ("#ec4899", "rosa"), ("#ffffff", "blanco")]
VERDE, AMBAR, ROJO = (0x3E, 0xCF, 0x4E), (0xFF, 0xA0, 0x00), (0xFF, 0x20, 0x10)
BAJA, MEDIA, CASI = 15, 40, 5      # % de batería: roja por debajo de 15, ámbar por debajo de 40, parpadea por debajo de 5
PARPADEO = (0.4, 0.4)
RESPIRA = 3.0                      # s de cada respiración mientras carga


def rgb(texto):
    s = texto.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def nombre(texto):
    return dict(COLORES).get(texto.lower(), "a tu gusto")


def _brillo(c, k):
    return tuple(max(0, min(255, round(v * k))) for v in c)


def color(cfg, bateria, t):
    modo = cfg.get("modo", "perfil")
    if modo == "apagada":
        return (0, 0, 0), None
    k = cfg.get("brillo", 70) / 100
    carga = bateria is not None and bateria[1]
    if modo == "bateria" and bateria is not None:
        pct = bateria[0]
        c = ROJO if pct < BAJA else AMBAR if pct < MEDIA else VERDE
        if carga:
            k *= 0.35 + 0.65 * (0.5 - 0.5 * math.cos(2 * math.pi * (t % RESPIRA) / RESPIRA))
        return _brillo(c, k), PARPADEO if pct < CASI and not carga else None
    baja = bateria is not None and bateria[0] < BAJA and not carga
    return _brillo(rgb(cfg.get("color", COLORES[0][0])), k), PARPADEO if baja and cfg.get("parpadeo", True) else None


class Duracion:
    """«Quedan ~N h»: solo cuando ya se ha visto bajar la batería 10 puntos (antes, solo el %)."""

    def __init__(self):
        self._ini = self._ult = None

    def horas(self, bateria, t):
        if bateria is None or bateria[1] or self._ult is not None and bateria[0] > self._ult:
            self._ini = self._ult = None
            if bateria is None or bateria[1]:
                return None
        pct = bateria[0]
        if self._ini is None:
            self._ini = (pct, t)
        self._ult = pct
        bajo, s = self._ini[0] - pct, t - self._ini[1]
        return pct * s / bajo / 3600 if bajo >= 10 and s > 0 else None
