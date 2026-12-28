"""Dibujo del DualShock 4 (y de los mandos compatibles con PS4), aprobado el 2026-12-20."""
from dibujo_trazos import BORDE, DY, GOLPE as _GOLPE, HUECO, K, Dibujo, etiquetas, zonas  # noqa: F401

LT = "M50 46 C58 28 84 22 104 27 L101 37 C80 35 62 40 52 50 Z"
LB = "M44 56 C52 42 74 36 100 38 L104 45 C80 45 62 50 48 60 Z"
CUERPO = ("M70 44 C110 36 210 36 250 44 C285 50 300 70 308 110 C316 150 318 190 292 198 C270 204 256 186 244 168 "
          "C236 156 226 150 210 150 L110 150 C94 150 84 156 76 168 C64 186 50 204 28 198 C2 190 4 150 12 110 "
          "C20 70 35 50 70 44 Z")
CARA = {"Y": (248, 78, "triangulo"), "B": (266, 96, "circulo"), "A": (248, 114, "equis"), "X": (230, 96, "cuadrado")}
ETQ = etiquetas((58, 36), (56, 48), (118, 132), (72, 96), {k: v[:2] for k, v in CARA.items()}, (202, 132))
GOLPE = [("Touch", 150, 75)] + _GOLPE + [("Back", 14, 26), ("Start", 14, 26), ("Guide", 24, 24)]


def frente(ancho_px=480, resaltar=()):
    D = Dibujo(resaltar)
    D.gatillos(LT, LB)
    D.cuerpo(CUERPO)
    D.raya("M70 48 C110 41 210 41 250 48", "#7a7d87", 1, alfa=120)
    on = D.pieza_caja("Touch", 112, 44, 96, 50, 8, [(0, "#3d4049"), (.45, "#353841"), (1, "#353841")], BORDE, 1)
    if on:
        D.L.texto(160 * K, 69 * K + DY, "Panel", 30, "#ffffff")
    D.pieza_caja("Back", 96, 49, 7, 15, 3.5)
    D.pieza_caja("Start", 217, 49, 7, 15, 3.5)
    for i in range(5):
        D.L.circ((150 + i * 5) * K, 104 * K + DY, 2.8, fill=BORDE)
    D.cruceta(72, 96)
    for k, (x, y, cual) in CARA.items():
        D.simbolo(k, x, y, cual)
    D.palanca("L3", 118, 132)
    D.palanca("R3", 202, 132)
    D.pieza_circ("Guide", 160, 132, 6.5, HUECO)
    return D.acabar(ancho_px)
