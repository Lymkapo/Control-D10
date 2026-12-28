"""Aviso «conexión perdida» · lo que se ve:
C1  aviso rojo abajo a la derecha que se queda hasta que el mando vuelva (y Ranura roja + «Sin respuesta»: ventana.py)
C2  aviso verde «Se recuperó …» que se va solo a los 4 s
W1  notificación de Windows sin sonido (solo si la app no está delante: estás jugando), una al perder y otra al volver

El motor (cuándo sale) está en aviso_conexion.py.
"""
import os

from PIL import Image, ImageDraw

import rutas
import zoom
from tema import C, H, W, mezcla, rgba

SS = 4
DURA_RECUPERADO = 4.0         # s que se queda el aviso verde
ANCHO, ALTO = 366, 92
CACHE = os.path.join(rutas.CACHE, "cache_aviso")


def textos(tipo, nombre):
    """(título, texto, letra pequeña) del aviso de la app."""
    if tipo == "perdida":
        return f"Se perdió la conexión de {nombre}.", "Desconéctalo y vuelve a conectarlo.", "Por cable · esperando…"
    return f"Se recuperó {nombre}", "Ya puedes seguir jugando.", f"Se quita solo en {DURA_RECUPERADO:.0f} s"


def textos_windows(tipo, nombre):
    """(título, texto) de la notificación de Windows."""
    if tipo == "perdida":
        return f"Se perdió la conexión de {nombre}.", "Desconéctalo y vuelve a conectarlo."
    return f"Se recuperó {nombre}", "Vuelve a estar en la Ranura 1."


def color(tipo):
    return C["mal"] if tipo == "perdida" else C["ok"]


# ------------------------------------------------------------------ dibujitos (enchufe / visto)
def _trazo(d, tipo, cx, cy, s, col):
    """El enchufe (perdida) o el visto (recuperada), en blanco, centrado en (cx, cy); s = escala (≈ px por unidad)."""
    lw = max(1, round(1.9 * s))
    if tipo == "perdida":                          # enchufe: cuerpo, dos patas y el cable hacia abajo
        d.rounded_rectangle([cx - 5 * s, cy - 3 * s, cx + 5 * s, cy + 3.5 * s], radius=2 * s, outline=col, width=lw)
        for dx in (-2.4, 2.4):
            d.line([(cx + dx * s, cy - 3 * s), (cx + dx * s, cy - 7 * s)], fill=col, width=lw)
        d.line([(cx, cy + 3.5 * s), (cx, cy + 8 * s)], fill=col, width=lw)
    else:                                          # visto
        d.line([(cx - 5.5 * s, cy + 0.2 * s), (cx - 1.6 * s, cy + 4 * s), (cx + 5.8 * s, cy - 4.2 * s)], fill=col,
               width=lw, joint="curve")


def imagen_icono(tipo, tam=32):
    """Círculo de color con el dibujo blanco (aviso de la app)."""
    n = tam * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, n - 1, n - 1], fill=rgba(color(tipo)))
    _trazo(d, tipo, n / 2, n / 2, n / 26, (255, 255, 255, 255))
    return zoom.final(im, (tam, tam))


def ico_windows(tipo):
    """Ruta de un .ico (cuadrado redondeado de color + dibujo) para la notificación de Windows; se hace una vez."""
    os.makedirs(CACHE, exist_ok=True)
    col = color(tipo)
    ruta = os.path.join(CACHE, f"{tipo}_{col.lstrip('#')}.ico")
    if not os.path.exists(ruta):
        n = 64 * SS
        im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, n - 1, n - 1], radius=n * 0.22, fill=rgba(col))
        _trazo(d, tipo, n / 2, n / 2, n / 26, (255, 255, 255, 255))
        im = im.resize((64, 64), Image.LANCZOS)
        im.save(ruta, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)])
    return ruta


# ------------------------------------------------------------------ el aviso en la ventana
def pintar(cv, tipo, nombre, tags="aviso_con"):
    """Dibuja el aviso C1 / C2 abajo a la derecha (lo borra antes). Devuelve su caja."""
    cv.borrar(tags)
    titulo, texto, peque = textos(tipo, nombre)
    col = color(tipo)
    w = max(ANCHO, round(cv.ancho_texto(titulo, 13, "b")) + 92)
    h = ALTO
    x, y = W - 18 - w, H - 36 - h
    r = 14 if C["tema"] != "plano" else 4
    cv.brillo(x, y + 4, w, h, r, "#000000", 120, 12, tags=tags)
    cv.brillo(x, y, w, h, r, col, 60, 10, tags=tags)
    cv.rr(x, y, w, h, r, fill=mezcla(C["panel"], col, 0.10), outline=col, ancho=1.3, tags=tags)
    cv.poner(cv.foto(("aviso_con_ico", tipo, col), lambda: imagen_icono(tipo)), x + 18, y + 18, anchor="nw", tags=tags)
    tx = x + 66
    cv.tx(tx, y + 25, titulo, 13, C["txt"], "b", "lm", tags=tags)
    cv.tx(tx, y + 46, texto, 12, C["txt2"], anchor="lm", tags=tags)
    cv.tx(tx, y + 71, peque, 11, C["txt3"], anchor="lm", tags=tags)
    cv.tag_raise(tags)
    return x, y, x + w, y + h
