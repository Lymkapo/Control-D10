"""Dibujos de los mandos aprobados en maqueta (PS4, PS5, Edge, Switch Pro, Xbox 360 y genérico): las mismas medidas de
la maqueta (320 × 210) sobre el lienzo de dibujo_d10 (1000 de ancho), con piezas que se resaltan y anclas.

Un color «relleno» puede ser un degradado vertical: [(posición 0..1, color), …].
"""
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import dibujo_d10
from dibujo_d10 import COL, _bez, _hex

K, DY = 3.125, 24                       # unidad de la maqueta → unidad del dibujo, y margen de arriba
CUERPO = [(0, "#62656f"), (.55, "#4a4d57"), (1, "#383a43")]
CLARO = [(0, "#8b8e99"), (.55, "#6b6e79"), (1, "#4c4f59")]
BORDE, HUECO, FILO, SIGNO = "#2a2c32", "#2b2d34", "#5e616b", "#c9ccd6"


class _Lienzo(dibujo_d10._Lienzo):
    """El del D10 con menos sobremuestreo (2 en vez de 3: sobra para 430 px) y la mitad de lento."""

    def __init__(self, alto_u=720):
        self.U = 2.0
        self.img = Image.new("RGBA", (2000, 2 * alto_u), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.formas = []

    def fundir(self, capa, desenfoque=0):
        """Solo en el trozo donde hay algo dibujado (difuminar el dibujo entero es lo que más tarda)."""
        caja = capa.img.getchannel("A").getbbox()
        if not caja:
            return
        m = int(desenfoque * self.U * 3) + 2
        x0, y0, x1, y1 = max(0, caja[0] - m), max(0, caja[1] - m), min(2000, caja[2] + m), min(self.img.height, caja[3] + m)
        im = capa.img.crop((x0, y0, x1, y1))
        if desenfoque:
            im = im.filter(ImageFilter.GaussianBlur(desenfoque * self.U))
        self.img.alpha_composite(im, (x0, y0))
        self.d = ImageDraw.Draw(self.img)


def _pieza(L, clave, forma, on):
    """Apunta la forma y, si está resaltada, pinta su brillo (como dibujo_d10._pieza, con este lienzo)."""
    L.formas.append((clave, forma))
    if on:
        dibujo_d10._resalte(L, forma)


# ---------------------------------------------------------------- formas: función(capa, color)
def camino(d):
    """Trazo SVG (M L C H V h v Z) → lista de puntos en unidades del dibujo."""
    pasos = re.findall(r"[MLCHVhvZ]|-?\d*\.?\d+", d)
    pts, i, orden = [], 0, ""
    while i < len(pasos):
        if pasos[i].isalpha():
            orden = pasos[i]
            i += 1
            if orden == "Z":
                break
        n = {"M": 2, "L": 2, "C": 6}.get(orden, 1)
        v = [float(x) for x in pasos[i:i + n]]
        i += n
        if orden in "ML":
            pts.append((v[0], v[1]))
        elif orden == "C":
            pts += _bez(pts[-1], (v[0], v[1]), (v[2], v[3]), (v[4], v[5]))[1:]
        else:
            x, y = pts[-1]
            pts.append({"H": (v[0], y), "V": (x, v[0]), "h": (x + v[0], y), "v": (x, y + v[0])}[orden])
    return [(x * K, y * K + DY) for x, y in pts]


def espejo(pts):
    return [(1000 - x, y) for x, y in reversed(pts)]


def poli(pts):
    return lambda c, col: c.poli(pts, fill=col)


def circulo(x, y, r):
    return lambda c, col: c.circ(x * K, y * K + DY, r * K, fill=col)


def caja(x, y, w, h, r):
    return lambda c, col: c.rrect(x * K, y * K + DY, (x + w) * K, (y + h) * K + DY, r * K, fill=col)


class Dibujo:
    def __init__(self, resaltar=()):
        self.R, self.L, self.anclas = set(resaltar), _Lienzo(720), {}

    def degradado(self, forma, paradas):
        L = self.L
        m = L.capa()
        forma(m, (255, 255, 255, 255))
        a = m.img.getchannel("A")
        x0, y0, x1, y1 = a.getbbox()
        ts = np.linspace(0, 1, y1 - y0)
        filas = np.stack([np.interp(ts, [p for p, _ in paradas], [_hex(c)[i] for _, c in paradas]) for i in range(3)], -1)
        im = Image.fromarray(np.repeat(filas[:, None, :], x1 - x0, 1).round().astype(np.uint8), "RGB").convert("RGBA")
        im.putalpha(a.crop((x0, y0, x1, y1)))
        L.img.alpha_composite(im, (x0, y0))

    def cuerpo(self, d, relleno=CUERPO):
        pts = camino(d)
        self.L.sombra_de(pts, dy=18, blur=22, alfa=150)
        self.degradado(poli(pts), relleno)
        self.L.poli(pts, outline=BORDE, ancho=4)
        return pts

    def raya(self, d, color, ancho, dos=False, alfa=255):
        L, pts = self.L, camino(d)
        c = L.capa() if alfa < 255 else L
        for q in [pts, espejo(pts)] if dos else [pts]:
            c.linea(q, _hex(color, alfa), ancho * K)
            for x, y in (q[0], q[-1]):
                c.circ(x, y, ancho * K / 2, fill=_hex(color, alfa))
        if c is not L:
            L.fundir(c)

    def forma(self, d, relleno, borde=None, ancho=1, dos=False):
        pts = camino(d)
        for q in [pts, espejo(pts)] if dos else [pts]:
            if isinstance(relleno, list):
                self.degradado(poli(q), relleno)
            else:
                self.L.poli(q, fill=relleno)
            if borde:
                self.L.poli(q, outline=borde, ancho=ancho * K)

    # ---------------------------------------------------------------- piezas que se resaltan
    def pieza(self, clave, forma, relleno, borde, ancho, ancla, contorno=None):
        """forma + su borde. contorno: función(color, ancho) que dibuja el borde. → ¿resaltada?"""
        on = clave in self.R
        _pieza(self.L, clave, forma, on)
        if on:
            forma(self.L, COL["acc"])
        elif isinstance(relleno, list):
            self.degradado(forma, relleno)
        else:
            forma(self.L, relleno)
        if contorno:
            contorno(COL["acc_claro"] if on else borde, ancho * K)
        self.anclas[clave] = (ancla[0] * K, ancla[1] * K + DY)
        return on

    def pieza_poli(self, clave, d, relleno, borde, ancho, ancla, lado=0):
        pts = camino(d) if isinstance(d, str) else d
        if lado:
            pts, ancla = espejo(pts), (320 - ancla[0], ancla[1])
        return self.pieza(clave, poli(pts), relleno, borde, ancho, ancla, lambda c, a: self.L.poli(pts, outline=c, ancho=a))

    def pieza_circ(self, clave, x, y, r, relleno=HUECO, borde=FILO, ancho=.8):
        return self.pieza(clave, circulo(x, y, r), relleno, borde, ancho, (x, y),
                          lambda c, a: self.L.circ(x * K, y * K + DY, r * K, outline=c, ancho=a))

    def pieza_caja(self, clave, x, y, w, h, r, relleno=HUECO, borde=FILO, ancho=.7):
        return self.pieza(clave, caja(x, y, w, h, r), relleno, borde, ancho, (x + w / 2, y + h / 2),
                          lambda c, a: self.L.rrect(x * K, y * K + DY, (x + w) * K, (y + h) * K + DY, r * K, outline=c, ancho=a))

    def gatillos(self, lt, lb, ancla_t=(76, 34), ancla_b=(70, 46)):
        for lado, (t, b) in enumerate((("LT", "LB"), ("RT", "RB"))):
            self.pieza_poli(t, lt, "#3f424b", BORDE, 1, ancla_t, lado)
        for lado, (t, b) in enumerate((("LT", "LB"), ("RT", "RB"))):
            self.pieza_poli(b, lb, "#555862", BORDE, 1, ancla_b, lado)

    def palanca(self, clave, x, y, r=21):
        L, on = self.L, clave in self.R
        X, Y = x * K, y * K + DY
        _pieza(L, clave, circulo(x, y, r), on)
        L.circ(X, Y, r * K, fill="#26282e", outline=COL["acc"] if on else BORDE, ancho=5 if on else 2)
        a, b = _hex("#5a5d67"), _hex("#33353d")
        rr = (r - 6) * K
        for i in range(24):                                  # luz arriba a la izquierda que se apaga hacia fuera
            t = i / 23
            L.circ(X - rr * .1 * t, Y - rr * .2 * t, rr * (1 - .98 * t), fill=tuple(int(b[j] + (a[j] - b[j]) * t) for j in range(3)) + (255,))
        L.circ(X, Y, rr, outline="#2b2d33", ancho=3)
        L.circ(X, Y, (r - 11) * K, outline="#4d505a", ancho=2.5)
        self.anclas[clave] = (X, Y)

    def cruceta(self, x, y):
        for k, (dx, dy, w, h) in {"Arriba": (-6, -20, 12, 15), "Abajo": (-6, 5, 12, 15), "Izq": (-20, -6, 15, 12),
                                  "Der": (5, -6, 15, 12)}.items():
            on = self.pieza_caja(k, x + dx, y + dy, w, h, 2.5, "#2f3138", "#25272d", .8)
            ux, uy = {"Arriba": (0, -1), "Abajo": (0, 1), "Izq": (-1, 0), "Der": (1, 0)}[k]
            px, py = (x + ux * 14) * K, (y + uy * 14) * K + DY
            self.L.poli([(px + ux * 8, py + uy * 8), (px - uy * 8 - ux * 4, py - ux * 8 - uy * 4),
                         (px + uy * 8 - ux * 4, py + ux * 8 - uy * 4)], fill="#ffffff" if on else "#5e616b")
        self.L.circ(x * K, y * K + DY, 3 * K, fill=BORDE)
        self.anclas["Cruceta"] = (x * K, y * K + DY)

    def letra(self, clave, x, y, texto, r=9, color=SIGNO):
        on = self.pieza_circ(clave, x, y, r, HUECO, "#3c3f48", .6)
        self.L.texto(x * K, y * K + DY - 1, texto, 32, COL["blanco"] if on else color)

    def simbolo(self, clave, x, y, cual, r=9):
        """Los cuatro de PlayStation."""
        on = self.pieza_circ(clave, x, y, r, HUECO, "#3c3f48", .6)
        L, col, X, Y, a = self.L, COL["blanco"] if on else SIGNO, x * K, y * K + DY, 4.6
        if cual == "triangulo":
            L.poli([(X - 14, Y + 10), (X, Y - 15), (X + 14, Y + 10)], outline=col, ancho=a)
        elif cual == "circulo":
            L.circ(X, Y, 14.5, outline=col, ancho=a)
        elif cual == "equis":
            L.linea([(X - 11, Y - 11), (X + 11, Y + 11)], col, a)
            L.linea([(X + 11, Y - 11), (X - 11, Y + 11)], col, a)
        else:
            L.rrect(X - 13, Y - 13, X + 13, Y + 13, 2, outline=col, ancho=a)

    def color(self, clave, normal=SIGNO):
        """Color del signo de una pieza."""
        return COL["blanco"] if clave in self.R else normal

    def acabar(self, ancho_px):
        dibujo_d10.ULTIMO = self.L
        f = ancho_px / 1000
        return self.L.final(ancho_px), {k: (x * f, y * f) for k, (x, y) in self.anclas.items()}


zonas = dibujo_d10.zonas


# ---------------------------------------------------------------- etiquetas y zonas de clic para la pantalla Botones
def etiquetas(lt, lb, l3, cruz, abxy, r3, r=9, rs=21):
    """Mismo reparto que en el D10 (columnas a los lados); primer punto, sobre el borde de cada pieza.
    abxy = {"A": (x, y)…}; medidas de la maqueta, lado izquierdo para lt y lb."""
    def u(x, y):
        return x * K, y * K + DY
    lt, lb, rt, rb = u(*lt), u(*lb), u(320 - lt[0], lt[1]), u(320 - lb[0], lb[1])
    X, Y, B, A = (u(*abxy[k]) for k in "XYBA")
    c = r * K
    izq = [("L3", "i", "Stick izq.", u(l3[0] - rs, l3[1])), ("Cruceta", "i", "Cruceta", u(cruz[0] - 20, cruz[1]))]
    izq.sort(key=lambda e: e[3][1])                          # la pieza de más arriba, con la etiqueta de más arriba
    return ([("LT", "i", "LT", [lt, (180, -44)], -44), ("LB", "i", "LB", [lb, (96, 48)], 48)] +
            [(k, lado, n, [p], yl) for (k, lado, n, p), yl in zip(izq, (232, 372))] +
            [("RT", "d", "RT", [rt, (820, -66)], -66), ("RB", "d", "RB", [rb, (906, 30)], 30),
             ("X", "d", "X", [(X[0], X[1] - c), (X[0], 124)], 124), ("Y", "d", "Y", [(Y[0] + c, Y[1]), (880, 218)], 218),
             ("B", "d", "B", [(B[0] + c, B[1]), (930, 312)], 312),
             ("A", "d", "A", [(A[0] + c * .7, A[1] + c * .7), (880, 406)], 406),
             ("R3", "d", "Stick der.", [u(r3[0] + rs * .8, r3[1] + rs * .6), (800, 500)], 500)])


GOLPE = [("LT", 70, 30), ("RT", 70, 30), ("LB", 90, 20), ("RB", 90, 20), ("L3", 62, 62), ("R3", 62, 62),
         ("Arriba", 20, 24), ("Abajo", 20, 24), ("Izq", 24, 20), ("Der", 24, 20), ("A", 30, 30), ("B", 30, 30),
         ("X", 30, 30), ("Y", 30, 30)]
