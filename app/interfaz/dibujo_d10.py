"""Dibujo vectorial propio del EasySMX D10 (vista de frente y de atrás), estilo plano.

Todo se dibuja en «unidades» (mando de 1000 de ancho) y se renderiza con sobremuestreo para que los bordes salgan
suaves. Devuelve la imagen RGBA y los puntos de anclaje de cada pieza (para líneas de etiquetas y clics).

    img, anclas = frente(ancho_px=480, resaltar={"A"})
"""
import math
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FUENTES = "C:/Windows/Fonts/"
COL = dict(
    cuerpo="#3a3e49", borde="#5a6070", sombra="#000000",
    pieza="#2a2d35", pieza_borde="#50566a", hueco="#23252c",
    stick="#30333c", stick_borde="#4a4f5d", stick_centro="#2a2c34",
    metal="#9097a5", metal_osc="#656b79", metal_cruz="#b3b8c3",
    letra="#e7e9ef", tenue="#6b7182", led="#7c5cff", led_claro="#c4b5ff",
    acc="#7c5cff", acc_claro="#a58bff", blanco="#ffffff", oro="#c9a45c",
    panel="#30343e", panel_borde="#4a5062",
)
SOBRE = 3          # sobremuestreo interno


def _bez(p0, p1, p2, p3, n=28):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def _ruta(inicio, segmentos):
    pts, p = [inicio], inicio
    for s in segmentos:
        pts += _bez(p, *s)[1:]
        p = s[-1]
    return pts


def _espejo(pts):
    return [(1000 - x, y) for x, y in reversed(pts)]


# Mitad derecha del cuerpo (de arriba al centro de abajo)
_MITAD = _ruta((500, 100), [
    ((600, 100), (690, 96), (735, 90)),
    ((792, 82), (852, 86), (888, 120)),
    ((926, 156), (956, 236), (962, 320)),
    ((968, 420), (958, 540), (936, 620)),
    ((918, 684), (850, 706), (816, 668)),
    ((790, 640), (775, 590), (752, 545)),
    ((726, 500), (690, 480), (620, 480)),
    ((570, 480), (530, 482), (500, 482)),
])
CUERPO = _MITAD + _espejo(_MITAD)


class _Lienzo:
    def __init__(self, alto_u=720):
        self.U = SOBRE * 1.0
        self.img = Image.new("RGBA", (int(1000 * self.U), int(alto_u * self.U)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.formas = []            # (clave, forma) de cada pieza, en orden de dibujo

    def P(self, pts):
        return [(x * self.U, y * self.U) for x, y in pts]

    def poli(self, pts, fill=None, outline=None, ancho=2):
        self.d.polygon(self.P(pts), fill=fill)
        if outline:
            q = self.P(pts)
            self.d.line(q + [q[0]], fill=outline, width=int(ancho * self.U), joint="curve")

    def circ(self, x, y, r, fill=None, outline=None, ancho=2):
        U = self.U
        self.d.ellipse([(x - r) * U, (y - r) * U, (x + r) * U, (y + r) * U], fill=fill, outline=outline,
                       width=int(ancho * U) if outline else 0)

    def rrect(self, x0, y0, x1, y1, r, fill=None, outline=None, ancho=2):
        U = self.U
        self.d.rounded_rectangle([x0 * U, y0 * U, x1 * U, y1 * U], r * U, fill=fill, outline=outline,
                                 width=int(ancho * U) if outline else 0)

    def linea(self, pts, color, ancho):
        self.d.line(self.P(pts), fill=color, width=int(ancho * self.U), joint="curve")

    def texto(self, x, y, s, tam, color, negrita=True):
        f = ImageFont.truetype(FUENTES + ("segoeuib.ttf" if negrita else "segoeui.ttf"), int(tam * self.U))
        self.d.text((x * self.U, y * self.U), s, font=f, fill=color, anchor="mm")

    def capa(self):
        """Capa aparte (para brillos)."""
        c = _Lienzo.__new__(_Lienzo)
        c.U = self.U
        c.img = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        c.d = ImageDraw.Draw(c.img)
        return c

    def fundir(self, capa, desenfoque=0):
        im = capa.img.filter(ImageFilter.GaussianBlur(desenfoque * self.U)) if desenfoque else capa.img
        self.img.alpha_composite(im)
        self.d = ImageDraw.Draw(self.img)

    def sombra_de(self, pts, dx=0, dy=14, blur=18, alfa=150):
        c = self.capa()
        c.poli([(x + dx, y + dy) for x, y in pts], fill=(0, 0, 0, alfa))
        self.fundir(c, blur)

    def degradado_en(self, pts, arriba, abajo, y0, y1):
        """Rellena el polígono con un degradado vertical (colores RGBA)."""
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(self.P(pts), fill=255)
        g = Image.new("RGBA", self.img.size)
        gd = ImageDraw.Draw(g)
        h = self.img.size[1]
        for yy in range(h):
            t = min(max((yy / self.U - y0) / max(y1 - y0, 1), 0), 1)
            gd.line([(0, yy), (self.img.size[0], yy)],
                    fill=tuple(int(arriba[i] + (abajo[i] - arriba[i]) * t) for i in range(4)))
        capa = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        capa.paste(g, (0, 0), mask)
        self.img.alpha_composite(capa)
        self.d = ImageDraw.Draw(self.img)

    def final(self, ancho_px):
        w = ancho_px
        h = round(self.img.size[1] * ancho_px / self.img.size[0])
        return self.img.resize((w, h), Image.LANCZOS)


def _hex(c, a=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def _resalte(L, forma, glow=True):
    """forma: función(capa, color) que dibuja la pieza; añade brillo morado detrás."""
    if glow:
        g = L.capa()
        # fondo de la capa del color del brillo (transparente): al difuminar, el borde no se mezcla con negro
        # (antes salía un cerco algo oscuro y el brillo no se podía separar bien de la pieza en mando_cache)
        g.img = Image.new("RGBA", g.img.size, _hex(COL["acc"], 0))
        g.d = ImageDraw.Draw(g.img)
        forma(g, _hex(COL["acc"], 210))
        L.fundir(g, 9)


def _pieza(L, clave, forma, on):
    """Apunta la forma de la pieza (en orden de dibujo: las de después quedan delante) y, si está resaltada,
    pinta su brillo. Las formas sirven a mando_cache para separar la pieza de su brillo en los recortes."""
    L.formas.append((clave, forma))
    if on:
        _resalte(L, forma)


ULTIMO = None                   # lienzo del último dibujo (para zonas())


def zonas(ancho_px):
    """Del último dibujo: [(clave, máscara L)] de cada pieza, en orden de dibujo, al tamaño final."""
    L = ULTIMO
    out = []
    for clave, forma in L.formas:
        c = L.capa()
        forma(c, (255, 255, 255, 255))
        a = c.img.getchannel("A")
        h = round(a.size[1] * ancho_px / a.size[0])
        out.append((clave, a.resize((ancho_px, h), Image.LANCZOS)))
    return out


# ----------------------------------------------------------------------------------------------------------
def frente(ancho_px=480, resaltar=(), tenue=False):
    """Vista frontal. resaltar: claves de piezas (A, B, X, Y, LB, RB, LT, RT, L3, R3, Arriba, Abajo, Izq, Der,
    Back, Start, Guide, M). Devuelve (imagen, anclas) con anclas en píxeles de la imagen final."""
    R = set(resaltar)
    L = _Lienzo(720)
    anclas = {}

    # --- gatillos y bumpers (detrás del cuerpo)
    for lado in (0, 1):
        def X(x):
            return x if lado == 0 else 1000 - x
        lt = _ruta((X(196), 74), [((X(200), 40), (X(250), 30), (X(300), 34)), ((X(330), 37), (X(338), 56), (X(334), 80))])
        clave = "LT" if lado == 0 else "RT"
        _pieza(L, clave, lambda c, col, p=lt: c.poli(p, fill=col), clave in R)
        L.poli(lt, fill=COL["acc"] if clave in R else "#2b2e36", outline=COL["acc_claro"] if clave in R else COL["pieza_borde"], ancho=3)
        anclas[clave] = (X(265), 48)
        lb = _ruta((X(128), 128), [((X(136), 82), (X(200), 62), (X(290), 62)), ((X(340), 62), (X(372), 66), (X(378), 80)),
                                    ((X(382), 92), (X(380), 104), (X(372), 108))])
        clave = "LB" if lado == 0 else "RB"
        _pieza(L, clave, lambda c, col, p=lb: c.poli(p, fill=col), clave in R)
        L.poli(lb, fill=COL["acc"] if clave in R else "#454a56", outline=COL["acc_claro"] if clave in R else "#606676", ancho=3)
        anclas[clave] = (X(250), 72)

    # --- cuerpo
    L.sombra_de(CUERPO, dy=18, blur=22, alfa=170)
    L.poli(CUERPO, fill=COL["cuerpo"])
    L.degradado_en(CUERPO, (255, 255, 255, 26), (255, 255, 255, 0), 90, 420)
    L.poli(CUERPO, outline=COL["borde"], ancho=3)

    # --- paneles translúcidos de las empuñaduras
    for lado in (0, 1):
        def X(x):
            return x if lado == 0 else 1000 - x
        p = _ruta((X(108), 388), [((X(140), 368), (X(190), 356), (X(222), 358)), ((X(240), 380), (X(250), 410), (X(244), 432)),
                                   ((X(232), 462), (X(206), 484), (X(180), 490)), ((X(150), 494), (X(126), 488), (X(114), 470)),
                                   ((X(104), 446), (X(100), 410), (X(108), 388))])
        L.poli(p, fill=COL["panel"], outline=COL["panel_borde"], ancho=2)
        tex = L.capa()
        for yy in range(350, 500, 13):
            for xx in range(90, 260, 13):
                tex.circ(X(xx + (6 if (yy // 13) % 2 else 0)), yy, 2.2, fill=(255, 255, 255, 22))
        mask = Image.new("L", L.img.size, 0)
        ImageDraw.Draw(mask).polygon(L.P(p), fill=255)
        tex.img.putalpha(Image.composite(tex.img.getchannel("A"), Image.new("L", L.img.size, 0), mask))
        L.fundir(tex)

    # --- tiras de luz (en morado)
    for lado in (0, 1):
        def X(x):
            return x if lado == 0 else 1000 - x
        tira = _bez((X(192), 150), (X(168), 230), (X(190), 350), (X(270), 448), 40)
        g = L.capa()
        g.linea(tira, _hex(COL["led"], 255), 22)
        L.fundir(g, 12)
        L.linea(tira, COL["led"], 9)
        L.linea(tira[:22], COL["led_claro"], 5)

    # --- sticks
    def stick(cx, cy, clave):
        on = clave in R
        _pieza(L, clave, lambda c, col: c.circ(cx, cy, 84, fill=col), on)
        L.circ(cx, cy, 82, fill=COL["hueco"], outline=COL["acc"] if on else COL["pieza_borde"], ancho=4 if on else 2)
        L.circ(cx, cy + 4, 62, fill=(0, 0, 0, 90))
        L.circ(cx, cy, 60, fill=COL["stick"], outline=COL["stick_borde"], ancho=3)
        for i in range(36):
            a = i * math.pi / 18
            L.circ(cx + math.cos(a) * 52, cy + math.sin(a) * 52, 2.2, fill="#3c404b")
        L.circ(cx, cy, 42, fill=COL["stick_centro"], outline="#3a3e49", ancho=2)
        L.circ(cx - 10, cy - 12, 16, fill=(255, 255, 255, 10))
        anclas[clave] = (cx, cy)

    stick(272, 232, "L3")
    stick(612, 372, "R3")

    # --- cruceta (disco metálico)
    cx, cy = 392, 372
    L.circ(cx, cy, 82, fill=COL["hueco"], outline=COL["pieza_borde"], ancho=2)
    L.circ(cx, cy + 3, 74, fill=(0, 0, 0, 90))
    for r, c in ((74, "#5d6270"), (70, "#727886"), (64, "#7e8492"), (56, "#868c99")):
        L.circ(cx, cy, r, fill=c)
    brazos = {"Arriba": (cx - 19, cy - 64, cx + 19, cy - 10), "Abajo": (cx - 19, cy + 10, cx + 19, cy + 64),
              "Izq": (cx - 64, cy - 19, cx - 10, cy + 19), "Der": (cx + 10, cy - 19, cx + 64, cy + 19)}
    L.rrect(cx - 21, cy - 66, cx + 21, cy + 66, 9, fill="#5c6170")
    L.rrect(cx - 66, cy - 21, cx + 66, cy + 21, 9, fill="#5c6170")
    for k, (a, b, c_, d_) in brazos.items():
        on = k in R
        _pieza(L, k, lambda cc, col, q=(a, b, c_, d_): cc.rrect(*q, 7, fill=col), on)
        L.rrect(a, b, c_, d_, 7, fill=COL["acc"] if on else COL["metal_cruz"])
        anclas[k] = ((a + c_) / 2, (b + d_) / 2)
    L.rrect(cx - 19, cy - 19, cx + 19, cy + 19, 4, fill=COL["metal_cruz"])
    L.circ(cx, cy, 9, fill="#9ba1ad")
    for k, (ax, ay, dx, dy) in {"Arriba": (0, -46, 0, -1), "Abajo": (0, 46, 0, 1), "Izq": (-46, 0, -1, 0), "Der": (46, 0, 1, 0)}.items():
        px, py = cx + ax, cy + ay
        tri = [(px + dx * 7, py + dy * 7), (px - dy * 7 - dx * 3, py - dx * 7 - dy * 3), (px + dy * 7 - dx * 3, py + dx * 7 - dy * 3)]
        L.poli(tri, fill="#ffffff" if k in R else "#6c7280")
    anclas["Cruceta"] = (cx, cy)

    # --- ABXY
    for k, (x, y) in {"Y": (748, 172), "X": (688, 232), "B": (808, 232), "A": (748, 292)}.items():
        on = k in R
        _pieza(L, k, lambda c, col, x=x, y=y: c.circ(x, y, 32, fill=col), on)
        L.circ(x, y + 3, 31, fill=(0, 0, 0, 110))
        L.circ(x, y, 30, fill=COL["acc"] if on else COL["pieza"], outline=COL["acc_claro"] if on else COL["pieza_borde"], ancho=3)
        L.texto(x, y - 1, k, 30, COL["blanco"] if on else COL["letra"])
        anclas[k] = (x, y)

    # --- botones del centro: Back (−), Guide (casa), Start (+)
    L.texto(500, 128, "D10", 22, COL["tenue"])
    for k, x in (("Back", 434), ("Guide", 500), ("Start", 566)):
        on = k in R
        w = 30 if k != "Guide" else 34
        _pieza(L, k, lambda c, col, x=x, w=w: c.rrect(x - w, 158, x + w, 186, 14, fill=col), on)
        L.rrect(x - w, 158, x + w, 186, 14, fill=COL["acc"] if on else COL["pieza"], outline=COL["acc_claro"] if on else COL["pieza_borde"], ancho=2)
        ic = COL["blanco"] if on else COL["letra"]
        if k == "Back":
            L.rrect(x - 9, 170, x + 9, 174, 2, fill=ic)
        elif k == "Start":
            L.rrect(x - 9, 170, x + 9, 174, 2, fill=ic)
            L.rrect(x - 2, 163, x + 2, 181, 2, fill=ic)
        else:
            L.poli([(x - 11, 173), (x, 163), (x + 11, 173), (x + 8, 173), (x + 8, 181), (x - 8, 181), (x - 8, 173)], fill=ic)
        anclas[k] = (x, 172)

    # --- LED y botón M
    L.circ(500, 250, 5, fill="#d9ff7a")
    g = L.capa()
    g.circ(500, 250, 10, fill=(217, 255, 122, 160))
    L.fundir(g, 5)
    on = "M" in R
    _pieza(L, "M", lambda c, col: c.circ(500, 296, 24, fill=col), on)
    L.circ(500, 296, 22, fill=COL["acc"] if on else COL["pieza"], outline=COL["acc_claro"] if on else COL["pieza_borde"], ancho=2)
    L.texto(500, 295, "M", 20, COL["blanco"] if on else COL["letra"])
    anclas["M"] = (500, 296)

    # --- contactos de carga
    for i in range(4):
        L.circ(482 + i * 12, 468, 3.2, fill=COL["oro"])

    global ULTIMO
    ULTIMO = L
    f = ancho_px / 1000
    return L.final(ancho_px), {k: (x * f, y * f) for k, (x, y) in anclas.items()}


# ----------------------------------------------------------------------------------------------------------
def atras(ancho_px=300, resaltar=()):
    """Vista trasera (M1/M2, gatillos, bloqueos de gatillo, interruptor de modo)."""
    R = set(resaltar)
    L = _Lienzo(720)
    anclas = {}
    L.sombra_de(CUERPO, dy=16, blur=20, alfa=160)
    L.poli(CUERPO, fill="#30333c")
    L.degradado_en(CUERPO, (255, 255, 255, 18), (255, 255, 255, 0), 90, 400)
    L.poli(CUERPO, outline=COL["borde"], ancho=3)
    # textura de las empuñaduras
    tex = L.capa()
    for yy in range(300, 680, 14):
        for xx in range(60, 940, 14):
            tex.circ(xx + (7 if (yy // 14) % 2 else 0), yy, 2.4, fill=(255, 255, 255, 16))
    mask = Image.new("L", L.img.size, 0)
    md = ImageDraw.Draw(mask)
    for lado in (0, 1):
        q = [(x if lado == 0 else 1000 - x, y) for x, y in
             _ruta((90, 330), [((130, 300), (250, 300), (300, 360)), ((330, 420), (300, 600), (220, 660)),
                               ((150, 690), (90, 660), (80, 600))])]
        md.polygon(L.P(q), fill=255)
    tex.img.putalpha(Image.composite(tex.img.getchannel("A"), Image.new("L", L.img.size, 0), mask))
    L.fundir(tex)
    # gatillos (en la vista trasera el izquierdo queda a la derecha)
    for clave, lado in (("RT", 0), ("LT", 1)):
        def X(x):
            return x if lado == 0 else 1000 - x
        on = clave in R
        p = _ruta((X(170), 120), [((X(176), 60), (X(240), 40), (X(300), 46)), ((X(350), 52), (X(362), 90), (X(356), 130)),
                                   ((X(300), 150), (X(220), 150), (X(170), 120))])
        _pieza(L, clave, lambda c, col, p=p: c.poli(p, fill=col), on)
        L.poli(p, fill=COL["acc"] if on else "#454a56", outline=COL["acc_claro"] if on else "#646a7a", ancho=3)
        anclas[clave] = (X(265), 96)
        # bloqueo de gatillo
        L.rrect(X(318) - 9, 218, X(318) + 9, 262, 8, fill=COL["hueco"], outline=COL["pieza_borde"], ancho=2)
        L.circ(X(318), 230, 6, fill="#7a8090")
    # puerto USB-C
    L.rrect(470, 104, 530, 120, 8, fill="#1c1e24", outline="#555b6a", ancho=2)
    # etiqueta
    L.rrect(410, 200, 590, 290, 6, fill="#e7e9ef")
    for i, w in enumerate((120, 150, 100, 140)):
        L.rrect(425, 214 + i * 17, 425 + w, 220 + i * 17, 2, fill="#9aa0ad")
    # palancas traseras: M2 a la izquierda y M1 a la derecha (vistas desde atrás)
    for clave, lado in (("M2", 0), ("M1", 1)):
        def X(x):
            return x if lado == 0 else 1000 - x
        on = clave in R
        p = [(X(190), 470), (X(262), 440), (X(292), 520), (X(232), 556), (X(200), 548)]
        _pieza(L, clave, lambda c, col, p=p: c.poli(p, fill=col), on)
        L.sombra_de(p, dy=6, blur=6, alfa=140)
        L.poli(p, fill=COL["acc"] if on else "#2a2d35", outline=COL["acc_claro"] if on else "#5d6374", ancho=3)
        L.texto(X(238), 500, clave, 22, COL["blanco"] if on else COL["letra"])
        anclas[clave] = (X(238), 500)
    # interruptor de modo
    L.rrect(470, 420, 530, 446, 13, fill=COL["hueco"], outline=COL["pieza_borde"], ancho=2)
    L.circ(486, 433, 9, fill="#7a8090")
    global ULTIMO
    ULTIMO = L
    f = ancho_px / 1000
    return L.final(ancho_px), {k: (x * f, y * f) for k, (x, y) in anclas.items()}


if __name__ == "__main__":
    import sys
    destino = sys.argv[1] if len(sys.argv) > 1 else "d10_prueba.png"
    a, _ = frente(900, resaltar={"A", "LB", "Arriba"})
    b, _ = atras(500, resaltar={"M1"})
    lienzo = Image.new("RGBA", (1450, 700), "#0e1014")
    lienzo.alpha_composite(a, (20, 40))
    lienzo.alpha_composite(b, (930, 200))
    lienzo.convert("RGB").save(destino)
    print("ok", destino)
