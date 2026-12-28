"""Dibujo del DualSense Edge: el del DualSense con sus dos botones Fn, y por detrás con las dos palas (maqueta 72)."""
import dibujo_ps5
from dibujo_ps5 import CUERPO, ETQ, zonas  # noqa: F401
from dibujo_trazos import BORDE, CLARO, DY, K, Dibujo, camino, espejo

GOLPE = dibujo_ps5.GOLPE + [("FnI", 34, 14), ("FnD", 34, 14)]
GATILLO = "M52 60 C48 34 58 24 76 22 C96 20 107 26 109 50 C108 66 94 70 78 70 C62 70 54 68 52 60 Z"
ARCO = "M44 208 C70 184 74 142 90 112 C98 97 112 92 130 92 L190 92 C208 92 222 97 230 112 C246 142 250 184 276 208 Z"
PUNO = "M97 122 C86 146 80 182 50 210 L96 210 L114 158 C112 146 108 134 103 124 C101 119 99 118 97 122 Z"
PALA = "M136 121 L120 121 C100 121 86 135 85 151 C84 162 97 163 102 154 C107 144 113 134 126 133 L136 133 Z"


def frente(ancho_px=480, resaltar=()):
    return dibujo_ps5.dibujar(resaltar, edge=True).acabar(ancho_px)


def _dentro(D, d, relleno, borde=None):
    """Forma recortada por el cuerpo del mando."""
    from PIL import Image, ImageChops
    L, c = D.L, D.L.capa()
    for pts in d:
        c.poli(pts, fill=relleno if isinstance(relleno, str) else (255, 255, 255, 255), outline=borde, ancho=5)
    m = L.capa()
    m.poli(camino(CUERPO), fill=(255, 255, 255, 255))
    a = ImageChops.multiply(c.img.getchannel("A"), m.img.getchannel("A"))
    if isinstance(relleno, str):
        c.img.putalpha(a)
        L.fundir(c)
    else:
        D.degradado(lambda capa, col: capa.img.paste(Image.new("RGBA", a.size, col), (0, 0), a), relleno)


def atras(ancho_px=300, resaltar=()):
    """Por detrás: la pala de la mano derecha (M2) y R2 quedan a la izquierda, como en el dibujo del D10."""
    D = Dibujo(resaltar)
    L = D.L
    D.cuerpo(CUERPO, CLARO)
    puno = camino(PUNO)
    _dentro(D, [camino(ARCO)], "#2b2d34", "#1b1c21")
    _dentro(D, [puno, espejo(puno)], CLARO)
    L.poli(camino(CUERPO), outline=BORDE, ancho=4)
    for lado, k in enumerate(("RT", "LT")):
        D.pieza_poli(k, GATILLO, "#33353d", "#25272d", 1, (80, 46), lado)
    D.raya("M56 32 C66 22 94 20 105 32", "#6b6e79", 2.4, dos=True)
    for x in (116, 195):
        L.rrect(x * K, 56 * K + DY, (x + 9) * K, 84 * K + DY, 4.5 * K, fill="#2b2d34")
        L.rrect((x + 1.4) * K, 58 * K + DY, (x + 7.6) * K, 68 * K + DY, 3.1 * K, fill="#5e616b")
    for d in ("M129 62 h6", "M129 70 h4", "M129 78 h2"):
        D.raya(d, "#33353d", 1.5, dos=True)
    for d in ("M143 103 h34", "M147 109 h26", "M151 115 h18"):
        D.raya(d, "#6b6e79", 1.6)
    L.rrect(151 * K, 143 * K + DY, 169 * K, 148 * K + DY, 2.5 * K, fill="#16171c", outline="#5e616b", ancho=2)
    L.circ(163.5 * K, 145.5 * K + DY, 5, fill="#8b8e99")
    for lado, k in enumerate(("M2", "M1")):
        on = D.pieza_poli(k, PALA, [(0, "#a9adb9"), (1, "#5a5d68")], "#25272d", 1, (94, 149), lado)
        L.texto((320 - 94 if lado else 94) * K, 149 * K + DY, k, 24, "#ffffff" if on else "#1f2127")
    return D.acabar(ancho_px)
