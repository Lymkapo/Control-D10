"""El logo de la aplicación (medio mando en línea y medio mando relleno) en un solo color, dibujado con PIL."""
from PIL import Image, ImageChops, ImageDraw

# contorno en un cuadro de 100×100: rectas (2 puntos) y curvas de Bézier (4 puntos)
_TRAMOS = (((31, 29), (69, 29)), ((69, 29), (81, 29), (87, 38), (90.5, 54)), ((90.5, 54), (94, 71), (90.5, 80), (83, 80)),
           ((83, 80), (76, 80), (73, 72), (66.5, 66)), ((66.5, 66), (33.5, 66)),
           ((33.5, 66), (27, 72), (24, 80), (17, 80)), ((17, 80), (9.5, 80), (6, 71), (9.5, 54)),
           ((9.5, 54), (13, 38), (19, 29), (31, 29)))
_X0, _Y0, _ANCHO, _ALTO = 7.8, 29, 84.4, 51          # caja del dibujo dentro del cuadro
_FINO = 8                                            # se dibuja 8 veces más grande y se reduce (bordes suaves)


def _contorno():
    pts = []
    for tr in _TRAMOS:
        if len(tr) == 2:
            pts += tr
            continue
        for i in range(25):
            t, u = i / 24, 1 - i / 24
            pts.append(tuple(u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d for a, b, c, d in zip(*tr)))
    return pts


def marca(ancho, alto, color, trazo=9):
    """El dibujo centrado en una imagen transparente de ancho×alto. trazo: grosor de la mitad en línea."""
    w, h = ancho * _FINO, alto * _FINO
    e = min(w / _ANCHO, h / _ALTO)
    dx, dy = (w - _ANCHO * e) / 2, (h - _ALTO * e) / 2

    def p(x, y):
        return (x - _X0) * e + dx, (y - _Y0) * e + dy

    def mascara(pintar):
        m = Image.new("L", (w, h), 0)
        pintar(ImageDraw.Draw(m))
        return m

    def punto(d, x, y, r, tono):
        cx, cy = p(x, y)
        d.ellipse((cx - r * e, cy - r * e, cx + r * e, cy + r * e), fill=tono)

    borde = [p(*q) for q in _contorno()]
    cuerpo = mascara(lambda d: d.polygon(borde, fill=255))
    linea = mascara(lambda d: d.line(borde + borde[:2], fill=255, width=round(2 * trazo * e), joint="curve"))
    izq = mascara(lambda d: d.polygon([p(-20, -20), p(56 + 3.2, -20), p(40, 100), p(-20, 100)], fill=255))
    der = mascara(lambda d: d.polygon([p(63 + 3.2, -20), p(120, -20), p(120, 100), p(47, 100)], fill=255))
    a = ImageChops.multiply(ImageChops.multiply(cuerpo, linea), izq)
    b = ImageChops.multiply(cuerpo, der)
    punto(ImageDraw.Draw(a), 31.5, 47, 5.5, 255)
    punto(ImageDraw.Draw(b), 73, 46, 7, 0)
    im = Image.new("RGBA", (w, h), color)
    im.putalpha(ImageChops.lighter(a, b))
    return im.resize((ancho, alto), Image.LANCZOS)
