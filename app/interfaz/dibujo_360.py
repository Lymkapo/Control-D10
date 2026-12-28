"""Dibujo del Xbox 360 (maqueta 74): redondo, cruceta en disco, letras de colores y el botón Guía grande."""
from dibujo_trazos import BORDE, DY, FILO, GOLPE as _GOLPE, HUECO, K, Dibujo, etiquetas, zonas  # noqa: F401

LT = "M58 46 C64 26 92 18 112 25 L109 38 C88 35 70 40 60 50 Z"
LB = "M50 58 C58 42 82 36 110 39 L114 47 C88 46 68 51 54 62 Z"
CUERPO = ("M86 45 C112 38 128 49 160 49 C192 49 208 38 234 45 C274 52 294 82 304 122 C313 160 312 188 288 195 "
          "C264 201 250 176 234 160 C226 153 218 150 206 150 L114 150 C102 150 94 153 86 160 C70 176 56 201 32 195 "
          "C8 188 7 160 16 122 C26 82 46 52 86 45 Z")
CARA = {"Y": (242, 66, "#e3c04f"), "B": (262, 86, "#e07a6c"), "A": (242, 106, "#7cc583"), "X": (222, 86, "#7fa6e8")}
ETQ = etiquetas((66, 36), (64, 50), (76, 86), (116, 127), {k: v[:2] for k, v in CARA.items()}, (204, 127), r=9.5)
GOLPE = _GOLPE + [("Back", 24, 17), ("Start", 24, 17), ("Guide", 46, 46)]


def frente(ancho_px=480, resaltar=()):
    D = Dibujo(resaltar)
    L = D.L
    D.gatillos(LT, LB, (84, 33), (78, 47))
    D.cuerpo(CUERPO)
    D.raya("M86 49 C112 42 128 53 160 53 C192 53 208 42 234 49", "#7a7d87", 1, alfa=120)
    D.palanca("L3", 76, 86)
    L.circ(116 * K, 127 * K + DY, 25 * K, fill="#3a3c45", outline=BORDE, ancho=3)
    D.cruceta(116, 127)
    for k, (x, y, col) in CARA.items():
        D.letra(k, x, y, k, 9.5, col)
    on = D.pieza_circ("Guide", 160, 84, 15, HUECO, "#7a7d87", 1)
    L.circ(160 * K, 84 * K + DY, 10.5 * K, fill="#a58bff" if on else "#6b6e79")
    D.raya("M155 79 L165 89", "#ffffff" if on else HUECO, 2.4)
    D.raya("M165 79 L155 89", "#ffffff" if on else HUECO, 2.4)
    U, r = L.U, 12.6 * K
    L.d.arc([(160 * K - r) * U, (84 * K + DY - r) * U, (160 * K + r) * U, (84 * K + DY + r) * U], 180, 270,
            fill="#ffffff" if on else "#7cc583", width=int(6 * U))
    for k, x, s in (("Back", 129, 1), ("Start", 191, -1)):
        D.pieza_caja(k, x - 7, 84 - 4.6, 14, 9.2, 4.6)
        X, Y = x * K, 84 * K + DY
        L.poli([(X + s * 7.5, Y - 7.5), (X - s * 6.2, Y), (X + s * 7.5, Y + 7.5)], fill=D.color(k))
    D.palanca("R3", 204, 127)
    return D.acabar(ancho_px)
