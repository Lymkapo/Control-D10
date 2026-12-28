"""Dibujo vectorial propio del mando Xbox Series (vista de frente), con el estilo del dibujo del D10.

Mismo sistema que dibujo_d10.py: unidades de 1000 de ancho, sobremuestreo, piezas con clave
(A, B, X, Y, LB, RB, LT, RT, L3, R3, Arriba, Abajo, Izq, Der, Back, Start, Guide) y anclas.
El botón Compartir no se dibuja: la app no lo usa (decisión del usuario, 2026-12-19).
Paleta morada y oscura de la app. El Xbox no tiene vista de atrás (no tiene botones traseros).
"""
import math

import dibujo_d10
from dibujo_d10 import COL, _Lienzo, _ruta, _espejo, _hex, _pieza

# Mitad derecha del cuerpo (de arriba al centro de abajo): más ancho y redondo que el D10, empuñaduras gruesas
_MITAD = _ruta((500, 122), [
    ((600, 122), (690, 108), (762, 100)),
    ((836, 92), (900, 116), (932, 168)),
    ((962, 222), (976, 316), (982, 400)),
    ((988, 500), (972, 590), (920, 628)),
    ((872, 664), (816, 652), (790, 608)),
    ((764, 566), (738, 520), (692, 500)),
    ((650, 484), (562, 486), (500, 486)),
])
CUERPO = _MITAD + _espejo(_MITAD)


def frente(ancho_px=480, resaltar=()):
    R = set(resaltar)
    L = _Lienzo(720)
    anclas = {}

    # --- gatillos y bumpers (detrás del cuerpo)
    for lado in (0, 1):
        def X(x):
            return x if lado == 0 else 1000 - x
        lt = _ruta((X(190), 92), [((X(196), 50), (X(252), 34), (X(306), 38)), ((X(340), 42), (X(350), 64), (X(344), 94))])
        k = "LT" if lado == 0 else "RT"
        _pieza(L, k, lambda c, col, p=lt: c.poli(p, fill=col), k in R)
        L.poli(lt, fill=COL["acc"] if k in R else "#2b2e36", outline=COL["acc_claro"] if k in R else COL["pieza_borde"], ancho=3)
        anclas[k] = (X(268), 58)
        lb = _ruta((X(116), 150), [((X(128), 100), (X(196), 76), (X(290), 74)), ((X(350), 73), (X(392), 80), (X(404), 96)),
                                    ((X(410), 106), (X(404), 116), (X(394), 118))])
        k = "LB" if lado == 0 else "RB"
        _pieza(L, k, lambda c, col, p=lb: c.poli(p, fill=col), k in R)
        L.poli(lb, fill=COL["acc"] if k in R else "#454a56", outline=COL["acc_claro"] if k in R else "#606676", ancho=3)
        anclas[k] = (X(256), 86)

    # --- cuerpo: liso, con un leve degradado y textura punteada en las empuñaduras
    L.sombra_de(CUERPO, dy=18, blur=22, alfa=170)
    L.poli(CUERPO, fill=COL["cuerpo"])
    L.degradado_en(CUERPO, (255, 255, 255, 30), (255, 255, 255, 0), 100, 440)
    L.poli(CUERPO, outline=COL["borde"], ancho=3)
    from PIL import Image, ImageDraw
    for lado in (0, 1):
        def X(x):
            return x if lado == 0 else 1000 - x
        zona = _ruta((X(50), 400), [((X(60), 500), (X(100), 600), (X(160), 640)), ((X(200), 656), (X(226), 620), (X(240), 580)),
                                     ((X(190), 540), (X(110), 470), (X(50), 400))])
        tex = L.capa()
        for yy in range(400, 700, 11):
            for xx in range(40, 260, 11):
                tex.circ(X(xx + (5 if (yy // 11) % 2 else 0)), yy, 1.8, fill=(255, 255, 255, 20))
        mask = Image.new("L", L.img.size, 0)
        ImageDraw.Draw(mask).polygon(L.P(CUERPO), fill=255)
        m2 = Image.new("L", L.img.size, 0)
        ImageDraw.Draw(m2).polygon(L.P(zona), fill=255)
        from PIL import ImageChops
        tex.img.putalpha(ImageChops.multiply(tex.img.getchannel("A"), ImageChops.multiply(mask, m2)))
        L.fundir(tex)

    # --- palancas (izquierda arriba, derecha abajo)
    def stick(cx, cy, k):
        on = k in R
        _pieza(L, k, lambda c, col: c.circ(cx, cy, 80, fill=col), on)
        L.circ(cx, cy, 78, fill=COL["hueco"], outline=COL["acc"] if on else COL["pieza_borde"], ancho=4 if on else 2)
        L.circ(cx, cy + 4, 60, fill=(0, 0, 0, 90))
        L.circ(cx, cy, 58, fill=COL["stick"], outline=COL["stick_borde"], ancho=3)
        for i in range(40):
            a = i * math.pi / 20
            L.circ(cx + math.cos(a) * 50, cy + math.sin(a) * 50, 2.0, fill="#3c404b")
        L.circ(cx, cy, 40, fill=COL["stick_centro"], outline="#3a3e49", ancho=2)
        L.circ(cx - 10, cy - 12, 15, fill=(255, 255, 255, 10))
        anclas[k] = (cx, cy)

    stick(262, 262, "L3")
    stick(628, 406, "R3")

    # --- cruceta facetada en su hueco redondo
    cx, cy = 372, 406
    L.circ(cx, cy, 74, fill=COL["hueco"], outline=COL["pieza_borde"], ancho=2)
    L.circ(cx, cy, 62, fill="#2a2d35")
    brazos = {"Arriba": (cx - 18, cy - 58, cx + 18, cy - 8), "Abajo": (cx - 18, cy + 8, cx + 18, cy + 58),
              "Izq": (cx - 58, cy - 18, cx - 8, cy + 18), "Der": (cx + 8, cy - 18, cx + 58, cy + 18)}
    L.rrect(cx - 20, cy - 60, cx + 20, cy + 60, 6, fill="#4b505d")
    L.rrect(cx - 60, cy - 20, cx + 60, cy + 20, 6, fill="#4b505d")
    for k, q in brazos.items():
        on = k in R
        _pieza(L, k, lambda c, col, q=q: c.rrect(*q, 5, fill=col), on)
        L.rrect(*q, 5, fill=COL["acc"] if on else "#5a5f6c")
        anclas[k] = ((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
    L.rrect(cx - 18, cy - 18, cx + 18, cy + 18, 3, fill="#5a5f6c")
    L.circ(cx, cy, 10, fill="#4b505d")
    for k, (ax, ay, dx, dy) in {"Arriba": (0, -40, 0, -1), "Abajo": (0, 40, 0, 1), "Izq": (-40, 0, -1, 0), "Der": (40, 0, 1, 0)}.items():
        px, py = cx + ax, cy + ay
        tri = [(px + dx * 6, py + dy * 6), (px - dy * 6 - dx * 3, py - dx * 6 - dy * 3), (px + dy * 6 - dx * 3, py + dx * 6 - dy * 3)]
        L.poli(tri, fill="#ffffff" if k in R else "#8a90a0")
    anclas["Cruceta"] = (cx, cy)

    # --- ABXY en rombo
    for k, (x, y) in {"Y": (742, 196), "X": (682, 256), "B": (802, 256), "A": (742, 316)}.items():
        on = k in R
        _pieza(L, k, lambda c, col, x=x, y=y: c.circ(x, y, 31, fill=col), on)
        L.circ(x, y + 3, 30, fill=(0, 0, 0, 110))
        L.circ(x, y, 29, fill=COL["acc"] if on else "#24262d", outline=COL["acc_claro"] if on else COL["pieza_borde"], ancho=3)
        L.texto(x, y - 1, k, 28, COL["blanco"] if on else COL["letra"])
        anclas[k] = (x, y)

    # --- botón Xbox (guía): redondo, con aro de luz morada
    on = "Guide" in R
    g = L.capa()
    g.circ(500, 178, 40, fill=_hex(COL["acc"], 170))
    L.fundir(g, 10)
    _pieza(L, "Guide", lambda c, col: c.circ(500, 178, 34, fill=col), on)
    L.circ(500, 178, 33, fill=COL["acc"] if on else "#1f2127", outline=COL["acc_claro"], ancho=4)
    L.circ(500, 178, 17, outline=COL["blanco"] if on else COL["led_claro"], ancho=4)
    L.linea([(488, 166), (512, 190)], COL["blanco"] if on else COL["led_claro"], 4)
    L.linea([(512, 166), (488, 190)], COL["blanco"] if on else COL["led_claro"], 4)
    anclas["Guide"] = (500, 178)

    # --- Vista (dos ventanas), Menú (tres rayas)
    for k, x in (("Back", 432), ("Start", 568)):
        on = k in R
        _pieza(L, k, lambda c, col, x=x: c.circ(x, 256, 20, fill=col), on)
        L.circ(x, 256, 19, fill=COL["acc"] if on else COL["pieza"], outline=COL["acc_claro"] if on else COL["pieza_borde"], ancho=2)
        ic = COL["blanco"] if on else COL["letra"]
        if k == "Back":
            L.rrect(x - 9, 247, x + 3, 259, 2, outline=ic, ancho=2)
            L.rrect(x - 3, 253, x + 9, 265, 2, fill=COL["acc"] if on else COL["pieza"], outline=ic, ancho=2)
        else:
            for dy in (-6, 0, 6):
                L.rrect(x - 8, 255 + dy, x + 8, 257 + dy, 1, fill=ic)
        anclas[k] = (x, 256)

    dibujo_d10.ULTIMO = L
    f = ancho_px / 1000
    return L.final(ancho_px), {k: (x * f, y * f) for k, (x, y) in anclas.items()}


def icono(px=64, color="#bca9ff"):
    """Silueta pequeña para pestañas: el cuerpo y los dos sticks, en un color."""
    L = _Lienzo(720)
    L.poli(CUERPO, fill=color)
    for cx, cy in ((262, 262), (628, 406)):
        L.circ(cx, cy, 70, fill=(0, 0, 0, 0))
    return L.final(px)



def zonas(ancho_px):
    """Del último dibujo: [(clave, máscara L)] de cada pieza, en orden de dibujo (como dibujo_d10.zonas)."""
    return dibujo_d10.zonas(ancho_px)
