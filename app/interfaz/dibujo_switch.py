"""Dibujo del Switch Pro (maqueta 73): palancas cruzadas y las letras de Nintendo.
Las claves van por el SITIO del botón, como en el Xbox: el de abajo es «A» (y lleva impresa una B)."""
from dibujo_trazos import DY, FILO, GOLPE as _GOLPE, HUECO, K, Dibujo, etiquetas, zonas  # noqa: F401

LT = "M50 47 C56 27 84 19 104 26 L101 39 C80 36 62 41 52 51 Z"
LB = "M42 59 C50 43 74 37 102 40 L106 48 C80 47 60 52 46 63 Z"
CUERPO = ("M74 45 C112 39 208 39 246 45 C280 50 297 74 305 112 C313 152 314 186 291 194 C270 200 256 182 243 168 "
          "C234 158 224 154 208 154 L112 154 C96 154 86 158 77 168 C64 182 50 200 29 194 C6 186 7 152 15 112 "
          "C23 74 40 50 74 45 Z")
CENTRO = "M92 47 C130 43 190 43 228 47 C222 70 226 112 214 150 L106 150 C94 112 98 70 92 47 Z"
CARA = {"Y": (246, 68, "X"), "B": (266, 88, "A"), "A": (246, 108, "B"), "X": (226, 88, "Y")}
ETQ = etiquetas((58, 37), (56, 51), (74, 86), (116, 128), {k: v[:2] for k, v in CARA.items()}, (204, 128))
GOLPE = _GOLPE + [("Back", 22, 22), ("Start", 22, 22), ("Guide", 22, 22), ("Captura", 20, 20)]


def frente(ancho_px=480, resaltar=()):
    D = Dibujo(resaltar)
    L = D.L
    D.gatillos(LT, LB, (76, 34), (70, 48))
    D.cuerpo(CUERPO)
    c = L.capa()
    from dibujo_trazos import camino
    c.poli(camino(CENTRO), fill=(0x3a, 0x3c, 0x45, 140))
    L.fundir(c)
    D.raya("M74 49 C112 43 208 43 246 49", "#7a7d87", 1, alfa=120)
    D.palanca("L3", 74, 86)
    D.cruceta(116, 128)
    for k, (x, y, t) in CARA.items():
        D.letra(k, x, y, t)
    D.pieza_circ("Back", 124, 68, 6, HUECO, FILO, .7)
    D.raya("M121 68 h6", D.color("Back"), 1.5)
    D.pieza_circ("Start", 196, 68, 6, HUECO, FILO, .7)
    D.raya("M193 68 h6", D.color("Start"), 1.5)
    D.raya("M196 65 v6", D.color("Start"), 1.5)
    D.pieza_caja("Captura", 135, 84, 11, 11, 2.5)
    L.circ(140.5 * K, 89.5 * K + DY, 2.6 * K, outline=D.color("Captura"), ancho=2.8)
    D.pieza_circ("Guide", 180, 89.5, 6.6, HUECO, FILO, .7)
    D.raya("M176.6 90 L180 86.6 L183.4 90", D.color("Guide"), .9)
    D.raya("M177.8 89.4 v3.4 h4.4 v-3.4", D.color("Guide"), .9)
    D.palanca("R3", 204, 128)
    return D.acabar(ancho_px)
