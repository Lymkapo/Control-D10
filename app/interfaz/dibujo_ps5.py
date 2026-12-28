"""Dibujo del DualSense (maqueta 71) y las piezas del DualSense Edge (72a y 72b; ver dibujo_edge.py)."""
from dibujo_trazos import (BORDE, CLARO, DY, FILO, GOLPE as _GOLPE, HUECO, K, Dibujo, camino, etiquetas,  # noqa: F401
                           zonas)

LT = "M50 48 C56 28 84 20 104 27 L101 40 C80 37 62 42 52 52 Z"
LB = "M42 60 C50 44 74 38 102 41 L106 49 C80 48 60 53 46 64 Z"
CUERPO = ("M66 47 C92 38 116 40 128 42 L192 42 C204 40 228 38 254 47 C286 57 301 84 309 122 C316 158 314 194 288 200 "
          "C268 204 257 190 246 174 C237 161 228 156 212 156 L108 156 C92 156 83 161 74 174 C63 190 52 204 32 200 "
          "C6 194 4 158 11 122 C19 84 34 57 66 47 Z")
CENTRO = ("M106 43 C116 40 204 40 214 43 L207 92 C206 100 214 108 228 112 C240 118 240 138 231 150 C225 155 219 156 212 156 "
          "L108 156 C101 156 95 155 89 150 C80 138 80 118 92 112 C106 108 114 100 113 92 Z")
PANEL = "M110 44 C130 41 190 41 210 44 L203 88 C202 93 198 95 193 95 L127 95 C122 95 118 93 117 88 Z"
CARA = {"Y": (250, 76, "triangulo"), "B": (269, 95, "circulo"), "A": (250, 114, "equis"), "X": (231, 95, "cuadrado")}
ETQ = etiquetas((58, 38), (56, 52), (117, 134), (70, 95), {k: v[:2] for k, v in CARA.items()}, (203, 134))
GOLPE = [("Touch", 130, 75)] + _GOLPE + [("Back", 14, 26), ("Start", 14, 26), ("Guide", 28, 18), ("Mic", 24, 12)]


def dibujar(resaltar=(), edge=False):
    D = Dibujo(resaltar)
    D.gatillos(LT, LB, (76, 35), (70, 49))
    if edge:
        for k, x in (("FnI", 106), ("FnD", 192)):              # asoman por debajo de las palancas
            D.pieza_caja(k, x, 152, 22, 14.5, 4)
            D.L.texto((x + 11) * K, 161.6 * K + DY, "Fn", 18, D.color(k))
            D.anclas[k] = ((x + 11) * K, 161 * K + DY)
    D.cuerpo(CUERPO, CLARO)
    D.forma(CENTRO, "#33353d", "#25272d", 1)
    on = D.pieza_poli("Touch", PANEL, "#4a4d57", BORDE, 1, (160, 68))
    if on:
        D.L.texto(160 * K, 68 * K + DY, "Panel", 30, "#ffffff")
    D.raya("M109 48 L116 88", "#bca9ff", 1.8, dos=True, alfa=217)
    for k, lado in (("Back", 0), ("Start", 1)):
        D.pieza_poli(k, "M99.2 53.5 C100.6 51.4 103 51.8 103.4 54 L104.9 64 C104.6 66.6 101.4 67 100.6 64.8 Z", HUECO, FILO,
                     .5, (102, 59.4), lado)
    D.cruceta(70, 95)
    for k, (x, y, cual) in CARA.items():
        D.simbolo(k, x, y, cual)
    D.palanca("L3", 117, 134)
    D.palanca("R3", 203, 134)
    D.pieza_poli("Guide", "M153 121 h14 L170 126 L167 131 h-14 L150 126 Z", "#1f2127", "#7a7d87", .8, (160, 126))
    D.pieza_caja("Mic", 154, 140, 12, 4.6, 2.3, "#1f2127", "#7a7d87", .7)
    return D


def frente(ancho_px=480, resaltar=()):
    return dibujar(resaltar).acabar(ancho_px)
