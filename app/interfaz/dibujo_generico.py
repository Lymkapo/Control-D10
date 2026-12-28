"""Dibujo del mando genérico (maqueta F14): el que se usa cuando no se sabe qué mando es. M1–M4 = botones de más."""
from dibujo_trazos import DY, GOLPE as _GOLPE, HUECO, K, Dibujo, etiquetas, zonas  # noqa: F401

LT = "M50 48 C58 32 82 26 100 30 L98 40 C78 38 62 43 52 52 Z"
LB = "M42 58 C50 44 72 38 98 40 L102 48 C78 47 60 52 46 62 Z"
CUERPO = ("M64 48 C110 40 210 40 256 48 C290 54 304 78 310 116 C316 156 312 186 288 190 C266 194 254 176 242 162 "
          "C234 152 224 148 208 148 L112 148 C96 148 86 152 78 162 C66 176 54 194 32 190 C8 186 4 156 10 116 "
          "C16 78 30 54 64 48 Z")
CARA = {"Y": (246, 74), "B": (264, 92), "A": (246, 110), "X": (228, 92)}
ETQ = etiquetas((58, 38), (55, 50), (104, 128), (74, 92), CARA, (216, 128), rs=20)
GOLPE = _GOLPE + [("Back", 26, 14), ("Start", 26, 14), ("Guide", 28, 28)] + [(f"M{i}", 20, 20) for i in range(1, 5)]


def frente(ancho_px=480, resaltar=(), de_mas=4):
    D = Dibujo(resaltar)
    D.gatillos(LT, LB, (76, 36), (70, 48))
    D.cuerpo(CUERPO)
    D.raya("M64 52 C110 45 210 45 256 52", "#7a7d87", 1, alfa=120)
    D.pieza_caja("Back", 128, 62, 16, 7, 3.5)
    D.pieza_caja("Start", 176, 62, 16, 7, 3.5)
    D.pieza_circ("Guide", 160, 80, 8, HUECO)
    D.cruceta(74, 92)
    for k, (x, y) in CARA.items():
        D.letra(k, x, y, k)
    for i in range(de_mas):
        x, k = 160 + (i - 1.5) * 15, f"M{i + 1}"
        D.pieza_circ(k, x, 104, 6, HUECO, "#5e616b", .7)
        D.L.texto(x * K, 104 * K + DY - 1, k, 17, D.color(k))
    D.palanca("L3", 104, 128, 20)
    D.palanca("R3", 216, 128, 20)
    return D.acabar(ancho_px)
