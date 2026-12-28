"""Pantalla «Calibración» (apartado propio bajo Ajustes, chip NUEVO).

F1 Elegir pieza (mando del dibujo todo gris; palanca elegida con aro morado, gatillo elegido iluminado en morado; la
   lupa blanca sigue a la pieza) → F2 palanca: Centro → Vueltas (aro de 32 trozos) → Soltar en 8 direcciones →
   F4 Revisar (antes / ahora, «Corregir drift», prueba en vivo, Guardar / Repetir / No guardar).
   En F1, «Borrar calibraciones» abre una lista para borrar una, varias o todas.
   F3 gatillo: Reposo → 5 rondas → Revisar.
Lee el mando EN BRUTO (enchufe.entrada_fisica: sin la calibración ni nada del perfil). La lógica de los pasos y la
corrección están en calibracion.py; aquí solo se dibuja. Nada se guarda hasta pulsar Guardar. Vale para el mando de
la pestaña (D10 o Xbox): cada uno guarda la suya.
"""
import ctypes
import math
import os
import subprocess
import sys
import time

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageTk

import avisos
import calibracion as K
import idioma
import mando_cache
import modelos
from pagina_base import PH, PY, X0, Y0, Pagina
import zoom
from tema import C, H, PANEL_W, W, mezcla, rgba

PIEZAS = (("izq", "Palanca izquierda"), ("der", "Palanca derecha"), ("lt", "Gatillo izquierdo"),
          ("rt", "Gatillo derecho"))
NOMBRE = dict(PIEZAS)
ANCLA = {"izq": "L3", "der": "R3", "lt": "LT", "rt": "RT"}
LADO = {"izq": "izquierda", "der": "derecha", "lt": "izquierdo", "rt": "derecho"}
EJES = {"izq": ("lx", "ly"), "der": ("rx", "ry")}
PASOS_P = ("Centro", "Vueltas", "Soltar", "Revisar")
PASOS_G = ("Reposo", "5 rondas", "Revisar")
FASE_P = {"centro": 0, "vueltas": 1, "soltar": 2, "revisar": 3}
FASE_G = {"reposo": 0, "rondas": 1, "revisar": 2}
DIR_TXT = {"arriba": "arriba", "arriba-derecha": "arriba a la derecha", "derecha": "la derecha",
           "abajo-derecha": "abajo a la derecha", "abajo": "abajo", "abajo-izquierda": "abajo a la izquierda",
           "izquierda": "la izquierda", "arriba-izquierda": "arriba a la izquierda"}
SS = 3                                     # sobremuestreo de los dibujos hechos con PIL (bordes suaves)
# Durante los pasos la pantalla se pinta a ~60 fotogramas por segundo (con el reloj fino de Windows: sin él, Windows
# redondea las esperas a 15,6 ms y salían ~32 fotogramas desiguales, a saltos). Las medidas siguen a 40 por segundo
# (las cuentas de calibracion.py van por lecturas): se toman por tiempo, una cada 25 ms.
PASO_PINTAR = 16
PASO_MEDIR = 0.025
MEDIR_CADA_TICK = False                    # las pruebas en seco lo ponen a True (cada tick = una lectura)
ANCHO_MANDO = 470                          # dibujo del mando en «Elegir»
ANCHO_ZOOM = 1000                          # dibujo grande (en otro proceso) para la palanca ampliada
MX, MY = 1000, 214                         # centro arriba del dibujo del mando en «Elegir»
RCX, RCY, RR = 1010, 412, 168              # círculo grande de la palanca (F2)
_PREPARANDO = set()


def pct(v, dec=1):
    """0.031 → «3,1»."""
    return f"{v * 100:.{dec}f}".replace(".", ",")


# ------------------------------------------------------------------ dibujos con PIL
_GRIS = {}


def _gris(modelo, ancho):
    """El dibujo del mando TODO GRIS (sin colores ni brillos) y sus anclas, a ese ancho (igual para las 4 piezas:
    se guarda)."""
    clave = (modelo, ancho, C["nombre"])
    if clave not in _GRIS:
        _GRIS[clave] = _hacer_gris(modelo, ancho)
    im, an = _GRIS[clave]
    return im, dict(an)


def _hacer_gris(modelo, ancho):
    im, an = mando_cache.base("frente", 430, modelo)
    k, im = ancho / im.width, zoom.de(im)
    rgb = Image.new("RGB", im.size, (0, 0, 0))
    rgb.paste(im, mask=im.getchannel("A"))
    g = ImageOps.grayscale(rgb)
    claro = C["nombre"] == "claro"
    col = ImageOps.colorize(g, black="#2a2d36" if claro else "#14161c", white="#e4e6ec" if claro else "#cfd2db")
    col = col.convert("RGBA")
    col.putalpha(im.getchannel("A"))
    col = col.resize((zoom.px(ancho), round(im.height * zoom.px(ancho) / im.width)), Image.LANCZOS)
    return col, {b: (x * k, y * k) for b, (x, y) in an.items()}


def imagen_elegir(modelo, pieza):
    """F1: mando gris + aro morado en la palanca elegida (o el gatillo iluminado) + lupa blanca. → (imagen, pad, anclas)."""
    im, an = _gris(modelo, ANCHO_MANDO)
    e, A = zoom.K, ANCHO_MANDO * zoom.K
    pad = zoom.px(100)
    w, h = im.width + 2 * pad, im.height + 2 * pad
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(im, (pad, pad))
    ax, ay = an[ANCLA[pieza]]
    ax, ay = (ax * e + pad) * SS, (ay * e + pad) * SS
    acc = rgba(C["acc"])
    # el brillo se hace a tamaño normal (es borroso: no necesita bordes finos); difuminarlo 3 veces más grande
    # tardaba ~0,35 s
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # lo nítido (aro, lupa) solo en un trozo alrededor de la pieza, no en todo el dibujo 3 veces más grande
    L = 0.19 * A * SS + 8 * SS * e
    cx0, cy0 = int((ax - L) // SS) * SS, int((ay - L) // SS) * SS
    lado = int(2 * L // SS + 2) * SS
    nitido = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    dg, dn = ImageDraw.Draw(glow), ImageDraw.Draw(nitido)
    gx, gy = ax / SS, ay / SS
    ax, ay = ax - cx0, ay - cy0
    if pieza in ("izq", "der"):
        r = 0.083 * A * SS
        rg = r / SS
        dg.ellipse([gx - rg, gy - rg, gx + rg, gy + rg], outline=acc[:3] + (230,), width=round(10 * e))
        dn.ellipse([ax - r, ay - r, ax + r, ay + r], outline=rgba(mezcla(C["acc"], "#ffffff", 0.35)),
                   width=int(4 * SS * e))
        lupa = 0.19 * A * SS
    else:
        gw, gh = 0.1 * A * SS, 0.034 * A * SS
        caja = [ax - gw, ay - gh, ax + gw, ay + gh]
        dg.rounded_rectangle([gx - gw / SS, gy - gh / SS, gx + gw / SS, gy + gh / SS], gh / SS, fill=acc[:3] + (220,))
        dn.rounded_rectangle(caja, gh, fill=acc[:3] + (150,), outline=rgba(mezcla(C["acc"], "#ffffff", 0.35)),
                             width=int(2 * SS * e))
        lupa = 0.16 * A * SS
    dn.ellipse([ax - lupa, ay - lupa, ax + lupa, ay + lupa], outline=(255, 255, 255, 255), width=int(3 * SS * e))
    glow = glow.filter(ImageFilter.GaussianBlur(9 * e))
    out.alpha_composite(glow)
    out.alpha_composite(nitido.resize((lado // SS, lado // SS), Image.LANCZOS), (cx0 // SS, cy0 // SS))
    out.medida = (w / e, h / e)
    return out, 100, an


def _preparar_zoom(modelo):
    """El dibujo grande del mando se hace en otro proceso de baja prioridad (tarda ~2 s): no frena la ventana."""
    if modelo in _PREPARANDO or mando_cache.hay_base("frente", ANCHO_ZOOM, modelo):
        return
    _PREPARANDO.add(modelo)
    try:
        orden = f"import mando_cache; mando_cache.base('frente', {ANCHO_ZOOM}, '{modelo}')"
        subprocess.Popen([sys.executable, "-c", orden], cwd=os.path.dirname(os.path.abspath(__file__)),
                         creationflags=0x00004000 | 0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def imagen_zoom(modelo, pieza, r=RR):
    """F2: la palanca ampliada (gris y algo oscura) dentro de un círculo con borde blanco."""
    if mando_cache.hay_base("frente", ANCHO_ZOOM, modelo):
        im, an = mando_cache.base("frente", ANCHO_ZOOM, modelo)
        k = 1.0
    else:
        im, an = mando_cache.base("frente", 430, modelo)
        k = 430 / ANCHO_ZOOM
    ax, ay = an[ANCLA[pieza]]
    s = 0.2 * ANCHO_ZOOM * k
    caja = (round(ax - s), round(ay - s), round(ax + s), round(ay + s))
    im = im.crop(caja)                                    # primero se recorta (colorear el mando entero tardaba)
    rgb = Image.new("RGB", im.size, rgba(C["card2"])[:3])
    rgb.paste(im, mask=im.getchannel("A"))
    g = ImageOps.colorize(ImageOps.grayscale(rgb), black="#101216", white="#8d919c")
    trozo = g.resize((2 * r * SS, 2 * r * SS), Image.BICUBIC)
    if k < 1:
        trozo = trozo.filter(ImageFilter.GaussianBlur(4 * SS))
    w = 2 * r * SS
    out = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    mask = Image.new("L", (w, w), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, w - 1, w - 1], fill=255)
    out.paste(trozo.convert("RGBA"), (0, 0), mask)
    d = ImageDraw.Draw(out)
    d.ellipse([SS, SS, w - SS - 1, w - SS - 1], outline=(255, 255, 255, 255), width=int(3 * SS))
    return zoom.final(out, (2 * r, 2 * r))


def imagen_aro(verdes, r=RR + 18):
    """El aro de 32 trozos (verde = ya hecho)."""
    w = 2 * (r + 8)
    im = Image.new("RGBA", (w * SS, w * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = w * SS / 2
    R = r * SS
    paso = 360 / K.TROZOS
    for i, ok in enumerate(verdes):
        a = -i * paso                                   # PIL mide en el sentido del reloj; el trozo 0 = derecha
        d.arc([c - R, c - R, c + R, c + R], a - paso / 2 + 1.6, a + paso / 2 - 1.6,
              fill=rgba("#3ecf8e" if ok else C["line2"]), width=int(7 * SS))
    return zoom.final(im, (w, w))


# ------------------------------------------------------------------ caché de dibujos
# Los dibujos con PIL se guardan aquí (no en cv.memoria, que la ventana vacía al cambiar de pantalla). Se hacen en
# «Elegir», uno por fotograma (ver PaginaCalibracion._preparar_poco), antes de que hagan falta.
_IMG = {}


def _tema():
    return C["nombre"], C["tema"]


def img(clave, crear):
    """La imagen PIL de `clave` (con el tema actual); si no está, se fabrica ahora."""
    clave = clave + _tema()
    im = _IMG.get(clave)
    if im is None:
        im = _IMG[clave] = crear()
    return im


def _imagen_trozo(i, verde=True, r=RR + 18):
    """Un solo trozo del aro (verde = hecho, gris = falta), recortado a su tamaño; devuelve (imagen, dx, dy)
    respecto al centro. Los dos colores tienen el mismo tamaño y sitio: el trozo solo cambia de dibujo.
    Se dibuja ya en un lienzo pequeño (su caja), no en el aro entero: unas 20 veces más rápido."""
    paso = 360 / K.TROZOS
    a0, a1 = -i * paso - paso / 2 + 1.6, -i * paso + paso / 2 - 1.6
    ancho = 7 * SS
    R = r * SS
    xs, ys = [], []
    for k in range(13):                                   # caja del trozo: puntos del borde de dentro y de fuera
        ang = math.radians(a0 + (a1 - a0) * k / 12)
        for rr_ in (R - ancho, R + 1):
            xs.append(rr_ * math.cos(ang))
            ys.append(rr_ * math.sin(ang))
    w = 2 * (r + 8)
    c = w * SS / 2
    x0 = (int((c + min(xs)) // SS) - 1) * SS             # alineado a SS: el trozo cae en su sitio exacto
    y0 = (int((c + min(ys)) // SS) - 1) * SS
    x1 = (int((c + max(xs)) // SS) + 2) * SS
    y1 = (int((c + max(ys)) // SS) + 2) * SS
    im = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.arc([c - R - x0, c - R - y0, c + R - x0, c + R - y0], a0, a1, fill=rgba("#3ecf8e" if verde else C["line2"]),
          width=int(ancho))
    trozo = zoom.final(im, (im.width // SS, im.height // SS))
    return trozo, x0 // SS - w // 2, y0 // SS - w // 2


_POS_TROZO = {}                            # dónde cae cada trozo respecto al centro (no depende del tema)


def foto_trozo(cv, i, verde=True):
    clave = ("calib_trozo", i, verde) + (() if verde else _tema())
    if clave not in cv._fotos or i not in _POS_TROZO:
        im, dx, dy = img(("trozo", i, verde), lambda: _imagen_trozo(i, verde))
        cv._fotos.pop(clave, None)
        cv.foto(clave, lambda: im)
        _POS_TROZO[i] = (dx, dy)
    dx, dy = _POS_TROZO[i]
    return cv._fotos[clave], dx, dy


def foto_gatillo(cv, k):
    """Uno de los 21 dibujos del gatillo (k = 0…20), hecho una vez por tema."""
    return cv.foto(("calib_gat", k, C["nombre"], C["tema"]), lambda: img(("gatillo", k), lambda: imagen_gatillo(k / 20)))


def preparar_fotos(cv, palanca):
    """Hace de antemano todos los dibujos de la calibración, para que no se fabrique ninguno mientras se anima."""
    if palanca:
        for i in range(K.TROZOS):
            foto_trozo(cv, i, True)
            foto_trozo(cv, i, False)
    else:
        for k in range(21):
            foto_gatillo(cv, k)


def imagen_forma(cal, ahora, r=105):
    """F4: ANTES = hasta dónde llegaba (forma real) sobre el círculo; AHORA = círculo completo al 100 %."""
    w = 2 * (r + 14)
    im = Image.new("RGBA", (w * SS, w * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = w * SS / 2
    R = r * SS
    verde, ambar = "#3ecf8e", C["aviso"]
    if ahora:
        d.ellipse([c - R, c - R, c + R, c + R], fill=rgba(verde, 40), outline=rgba(verde), width=int(3 * SS))
        cx, cy = (0, 0) if cal.get("drift", True) else (cal["cx"], cal["cy"])
        p = (c + cx * R, c - cy * R)
        d.ellipse([p[0] - 6 * SS, p[1] - 6 * SS, p[0] + 6 * SS, p[1] + 6 * SS], fill=rgba(verde))
    else:
        d.ellipse([c - R, c - R, c + R, c + R], fill=rgba(C["pozo"]), outline=rgba(C["line2"]), width=int(2 * SS))
        pts = []
        for i in range(K.TROZOS * 2):
            a = i * math.pi / K.TROZOS
            rr = K._radio_max(cal["aro"], a) if not K.falta(cal["aro"]) else 1.0
            x, y = cal["cx"] + rr * math.cos(a), cal["cy"] + rr * math.sin(a)
            n = math.hypot(x, y)
            if n > 1:                                    # el mando no manda más de 1
                x, y = x / n, y / n
            pts.append((c + x * R, c - y * R))
        d.polygon(pts, fill=rgba(ambar, 60))
        d.line(pts + [pts[0]], fill=rgba(ambar), width=int(3 * SS), joint="curve")
        d.ellipse([c - 4 * SS, c - 4 * SS, c + 4 * SS, c + 4 * SS], fill=rgba(C["txt3"]))
        p = (c + cal["cx"] * R, c - cal["cy"] * R)
        d.ellipse([p[0] - 6 * SS, p[1] - 6 * SS, p[0] + 6 * SS, p[1] + 6 * SS], fill=rgba(ambar))
    return zoom.final(im, (w, w))


GAT_PIVOTE = (40, 30)                      # dónde gira el gatillo dentro de su imagen
_GAT_LINEA = [(0, 0), (34, 8), (56, 40), (66, 86), (64, 132), (56, 158)]


def imagen_gatillo(v):
    """F3: el gatillo de lado; gira hasta 26° cuando se aprieta a fondo. Detrás, el sitio de suelto en gris."""
    w, h = 220, 230
    SS = 2                                    # aquí basta con 2 (son trazos gruesos): se hace en la mitad de tiempo
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    px, py = GAT_PIVOTE

    def linea(grados):
        a = math.radians(grados)
        return [((px + x * math.cos(a) + y * math.sin(a)) * SS, (py - x * math.sin(a) + y * math.cos(a)) * SS)
                for x, y in _GAT_LINEA]

    def trazo(pts, color, ancho):
        d.line(pts, fill=color, width=int(ancho * SS), joint="curve")
        for x, y in (pts[0], pts[-1]):
            r = ancho * SS / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=color)

    suelto = linea(0)
    trazo(suelto, rgba(C["line2"], 140), 30)
    trazo(suelto, rgba(C["card2"], 255), 26)
    if v > 0.004:
        ahora = linea(26 * v)
        trazo(ahora, rgba(mezcla(C["acc"], "#ffffff", 0.45)), 30)
        trazo(ahora, rgba(C["acc"]), 26)
    d.ellipse([(px - 6) * SS, (py - 6) * SS, (px + 6) * SS, (py + 6) * SS], fill=rgba("#14161b"),
              outline=rgba(C["line2"]), width=SS)
    return zoom.final(im, (w, h))


def direccion_txt(cx, cy):
    """Hacia dónde se desvía el centro: «arriba-derecha», «abajo»…"""
    if math.hypot(cx, cy) < 1e-6:
        return ""
    a = math.degrees(math.atan2(cy, cx)) % 360
    nombres = ("a la derecha", "arriba-derecha", "arriba", "arriba-izquierda", "a la izquierda", "abajo-izquierda",
               "abajo", "abajo-derecha")
    return nombres[int((a + 22.5) // 45) % 8]


class PaginaCalibracion(Pagina):
    APARTADO = None                         # no es parte del perfil: se guarda por mando, al pulsar Guardar

    def __init__(self, v):
        super().__init__(v)
        self.sel = getattr(v, "_calib_sel", "izq")
        self.vista = "elegir"               # «elegir» | «pasos» (F2/F3 y Revisar F4)
        self.pasos = None
        self.drift = True
        self._fotos = []
        self._clave = None
        self._chips = None
        self._t0 = time.perf_counter()
        self._vivo = {}
        self._ids = {}                      # piezas que se mueven sin redibujar (bolita, barra, trozos del aro…)
        self._t = ("pag",)                  # etiquetas de lo que se dibuja ahora (la capa de textos usa otra)
        self._prox = None                   # cuándo toca la siguiente lectura (una cada PASO_MEDIR)
        self._pendiente = None              # lo que queda por preparar a escondidas (ver _preparar_poco)
        self._t_toque = time.perf_counter()  # último clic, o la entrada: hasta 0,4 s después no se prepara nada (fundido suave)
        self._fino = False                  # reloj fino de Windows pedido

    # ================================================================ comunes
    @property
    def intervalo(self):
        """Cada cuántos ms quiere la ventana llamar a tick: toda la Calibración (Elegir incluida) a ~60 fijos, así
        al pulsar Empezar el ritmo no cambia."""
        return PASO_PINTAR

    @property
    def ocupada(self):
        """En toda la Calibración la ventana no hace trabajo de fondo (calentar otras pantallas congelaba
        0,2–0,5 s): se hace al salir."""
        return True

    def _reloj(self, fino):
        if fino == self._fino:
            return
        try:
            if fino:
                ctypes.windll.winmm.timeBeginPeriod(1)
            else:
                ctypes.windll.winmm.timeEndPeriod(1)
            self._fino = fino
        except Exception:
            pass

    def salir(self):
        self._reloj(False)

    @property
    def es_palanca(self):
        return self.sel in ("izq", "der")

    def _foto(self, im):
        f = ImageTk.PhotoImage(im)
        self._fotos.append(f)
        return f

    def redibujar(self):
        self.cv.borrar("pag")
        self._fotos.clear()
        self._vivo = {}
        self._ids = {}
        self.dibujar()
        self.cv.tag_raise("toast")

    def _enlace(self, x, y, txt, accion, anchor="lm", tags=("pag",)):
        cv = self.cv
        cv.tx(x, y, txt, 13, C["txt2"], "sb", anchor, tags=tags)
        w = cv.ancho_texto(txt, 13, "sb")
        x0 = x - w / 2 if anchor[0] == "m" else (x - w if anchor[0] == "r" else x)
        cv.zona(tags, x0 - 6, y - 14, x0 + w + 6, y + 14, accion)

    def _lectura(self, est=None):
        est = est if est is not None else self.e.entrada_fisica()
        if self.es_palanca:
            a, b = EJES[self.sel]
            return est[a], est[b]
        return est[self.sel]

    def _conectado(self, est=None):
        est = est if est is not None else self.e.entrada_fisica()
        return bool(est.get("origen"))

    def _cal(self, pieza=None):
        return self.e.calibracion().get(pieza or self.sel)

    # ================================================================ dibujar
    def dibujar(self):
        if self.vista == "elegir":
            self.dibujar_elegir()
        elif self.pasos.fase == "revisar":
            self.dibujar_revisar()
        elif self.es_palanca:
            self.dibujar_palanca()
        else:
            self.dibujar_gatillo()

    # ---------------------------------------------------------------- F1 · Elegir
    def dibujar_elegir(self):
        cv, t = self.cv, ("pag",)
        _preparar_zoom(self.modelo)
        cv.tx(250, Y0 - 4, "¿Qué quieres calibrar?", 26, C["txt"], "b", tags=t)
        cv.tx(250, Y0 + 32, "Elige una pieza. Tardas menos de un minuto y puedes\nborrar la calibración cuando quieras.",
              13, C["txt2"], tags=t)
        y = self.filas_elegir()
        self._chips = None
        self.dibujar_chips()
        cv.boton(250, y + 30, 100, 40, "Empezar", "acc", tags=t, al_clic=self.empezar)
        if any(pz in self.e.calibracion() for pz, _ in PIEZAS):
            self._enlace(370, y + 50, "Borrar calibraciones", self.borrar)
        # el mando, todo gris, con la pieza elegida marcada
        if not mando_cache.hay_base("frente", 430, self.modelo):
            cv.tx(MX, 330, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm", tags=t)
            return
        im, pad, an = self.imagen_sel()
        x0, y0 = MX - im.width / 2, MY - pad
        self._ids["elegir_img"] = cv.poner(self.foto_sel(), x0, y0, tags=t)
        for pieza, b in ANCLA.items():                    # clic en la pieza del dibujo = elegirla
            ax, ay = an[b]
            ax, ay = x0 + pad + ax, y0 + pad + ay
            rz = 40 if pieza in ("izq", "der") else 30
            cv.zona(t, ax - rz, ay - rz * (1 if pieza in ("izq", "der") else 0.6), ax + rz,
                    ay + rz * (1 if pieza in ("izq", "der") else 0.6), lambda p=pieza: self.elegir(p))

    def imagen_sel(self):
        return img(("elegir", self.modelo, self.sel), lambda: imagen_elegir(self.modelo, self.sel))

    def foto_sel(self):
        im = self.imagen_sel()[0]
        return self.cv.foto(("calib_elegir", self.modelo, self.sel) + _tema(), lambda: im)

    def filas_elegir(self):
        """Las 4 filas (la elegida, marcada). Se rehacen solas al elegir otra pieza, sin tocar lo demás."""
        cv = self.cv
        cv.borrar("calib_filas")
        t = ("pag", "calib_filas")
        y = Y0 + 92
        self._filas = {}
        for pieza, nombre in PIEZAS:
            on = pieza == self.sel
            hund = cv._tag_hundir()
            tg = t + (hund,)
            if on:
                cv.rr(250, y, 400, 42, 12, fill=C["acc_suave"], outline=C["acc"], ancho=1.5, tags=tg)
                entrar = salir = None
            else:
                cv.rr(250, y, 400, 42, 12, fill=C["card"], outline=C["line"], tags=tg)
                entrar, salir = cv.capa_hover(250, y, 400, 42, 12, C["acc"], 28, tg)
            cv.tx(266, y + 21, nombre, 15, C["txt"], "sb" if on else "r", "lm", tags=tg)
            self._filas[pieza] = y
            cv.zona(tg, 250, y, 650, y + 42, lambda p=pieza: self.elegir(p), entrar, salir, hundir=hund)
            y += 50
        cv.tag_raise("calib_chip")
        return y

    def estado_pieza(self, pieza):
        """(texto, color) de la etiqueta de cada pieza en «Elegir»."""
        cal = self._cal(pieza)
        if pieza in ("lt", "rt"):
            if cal:
                return "Calibrado", C["ok"]
            return "Sin calibrar", C["txt2"]
        if cal:                                   # aquí solo «Calibrada» / «Sin calibrar» (lo demás, en Revisar)
            return "Calibrada", C["ok"]
        return "Sin calibrar", C["txt2"]

    def dibujar_chips(self):
        estados = tuple(self.estado_pieza(p) for p, _ in PIEZAS)
        if estados == self._chips:
            return
        self._chips = estados
        cv = self.cv
        cv.borrar("calib_chip")
        for (pieza, _), (txt, col) in zip(PIEZAS, estados):
            y = self._filas[pieza]
            w = cv.ancho_texto(txt, 11, "sb") + 20
            t = ("pag", "calib_chip")
            cv.rr(650 - 12 - w, y + 9, w, 24, 7, fill=C["card2"], outline=C["line"], tags=t)
            cv.tx(650 - 12 - w / 2, y + 21, txt, 11, col, "sb", "mm", tags=t)

    def elegir(self, pieza):
        if pieza == self.sel:
            return
        self.sel = self.v._calib_sel = pieza
        self._t_toque = time.perf_counter()
        i = self._ids.get("elegir_img")
        if self.vista != "elegir" or not i or not self.cv.find_withtag(i):
            return self.redibujar()
        # solo cambia lo que depende de la pieza: las filas y el dibujo (que ya está hecho)
        self.filas_elegir()
        im, pad, _ = self.imagen_sel()
        self.cv.itemconfigure(i, image=self.foto_sel())
        self.cv.coords(i, round(MX - im.width / 2), round(MY - pad))

    def empezar(self):
        if not self._conectado():
            return self.v.toast("Conecta el mando para calibrarlo.")
        self.pasos = K.PasosPalanca() if self.es_palanca else K.PasosGatillo()
        self.drift = True
        self.vista = "pasos"
        self._clave = None
        # lo que no se preparase mientras mirabas se termina durante el primer paso (ver tick), no aquí
        self._prox = None
        self._t0 = time.perf_counter()
        self.redibujar()

    def _en_oculto(self, dibujar, apuntar=False):
        """Dibuja en el lienzo escondido de la ventana (comparte la caché de piezas): todo queda hecho y nada se ve
        ni parpadea. Lo que el dibujo cambie en esta página se deshace."""
        v = self.v
        oc = getattr(v, "_cv_oculto", None)
        if oc is None:
            oc = v._cv_oculto = type(self.cv)(v.root, W, H, bg=C["bg"])
        oc._fotos, oc._fuentes = self.cv._fotos, self.cv._fuentes
        oc._diferir = [] if apuntar else None
        antes = dict(self.__dict__)
        fotos = list(self._fotos)
        try:
            self.cv = oc
            dibujar()
        except Exception:
            pass                                          # preparar es solo una ayuda
        finally:
            self.__dict__.clear()
            self.__dict__.update(antes)
            self._fotos[:] = fotos
            for ida in list(oc._anims.values()):
                try:
                    oc.after_cancel(ida)
                except Exception:
                    pass
            oc._anims.clear()
            oc.delete("all")
            oc.zonas.clear()
            apuntadas, oc._diferir = oc._diferir, None
        return apuntadas or []

    def _lista_preparar(self):
        """Pasos pequeños (cada uno ≲ 0,03 s) que dejan hecho todo lo de la calibración: (paso, para qué:
        «elegir», «palanca», «gatillo», «zoom-izq»…, «ensayo»). Primero lo de la pieza elegida.
        Se hacen aquí, uno por fotograma (con hilos aparte, PIL frenaba la ventana igual o más)."""
        cv, m = self.cv, self.modelo
        elegir = {pz: (lambda pz=pz: cv.foto(("calib_elegir", m, pz) + _tema(),
                                             lambda: img(("elegir", m, pz), lambda: imagen_elegir(m, pz))[0]), "elegir")
                  for pz in ("izq", "der", "lt", "rt")}
        aro = [(lambda g=g, v=v: [foto_trozo(cv, i, v) for i in range(g, g + 8)], "palanca")
               for v in (False, True) for g in range(0, K.TROZOS, 8)]
        gat = [(lambda k=k: foto_gatillo(cv, k), "gatillo") for k in range(21)]
        zoom = {pz: (lambda pz=pz: self._con_sel(pz, self.foto_zoom), "zoom-" + pz) for pz in ("izq", "der")}
        ensayo = {pz: [(lambda pz=pz, parte=parte: self._apuntar(pz, parte), "ensayo") for parte in ("piezas", "resultado")]
                  for pz in ("izq", "lt")}
        otras = [elegir[pz] for pz in ("izq", "der", "lt", "rt") if pz != self.sel]
        if self.es_palanca:
            return [zoom[self.sel]] + aro + otras + ensayo["izq"] + [zoom["der" if self.sel == "izq" else "izq"]] \
                + gat + ensayo["lt"]
        return gat + otras + ensayo["lt"] + [zoom["izq"], zoom["der"]] + aro + ensayo["izq"]

    def _apuntar(self, pz, parte):
        """Dibuja el ensayo en el lienzo escondido SIN fabricar las piezas que falten: las apunta, y cada una pasa a
        ser un paso más (así ninguna espera a las demás)."""
        apuntadas = self._en_oculto(lambda: self._con_sel(pz, lambda: self._ensayo(parte)), apuntar=True)
        vistas, nuevos = set(), []
        for clave, crear in apuntadas:
            if clave not in vistas and clave not in self.cv._fotos:
                vistas.add(clave)
                nuevos.append((lambda clave=clave, crear=crear: self.cv.foto(clave, crear), "ensayo"))
        self._pendiente[0:0] = nuevos

    def _con_sel(self, pieza, hacer):
        antes = self.sel
        self.sel = pieza
        try:
            return hacer()
        finally:
            self.sel = antes

    def _preparar_en_pasos(self):
        """Durante el primer paso (centro / reposo: casi nada se mueve), lo que falte de esta pieza, un paso por
        fotograma."""
        if self._pendiente is None:
            self._pendiente = self._lista_preparar()
        usos = {"palanca" if self.es_palanca else "gatillo", "zoom-" + self.sel}
        for i, (paso, uso) in enumerate(self._pendiente):
            if uso in usos:
                del self._pendiente[i]
                paso()
                return

    def _preparar_poco(self):
        """En «Elegir», un paso de preparación por fotograma (si no acabas de pulsar nada): al pulsar Empezar ya está
        todo hecho y nada se fabrica mientras se anima."""
        if self._pendiente is None:
            self._pendiente = self._lista_preparar()
        if not self._pendiente or time.perf_counter() - self._t_toque < 0.4:
            return
        paso, _uso = self._pendiente.pop(0)
        paso()

    def _acabar_preparar(self):
        """Lo que falte para la pieza elegida, ya (si estuviste mirando «Elegir», nada). Lo demás (las otras
        piezas) sigue pendiente para cuando vuelvas a «Elegir»."""
        if self._pendiente is None:
            self._pendiente = self._lista_preparar()
        usos = {"palanca" if self.es_palanca else "gatillo", "zoom-" + self.sel}
        hacer = [x for x in self._pendiente if x[1] in usos]
        self._pendiente = [x for x in self._pendiente if x[1] not in usos]
        for paso, _uso in hacer:
            paso()

    def _ensayo(self, parte="todo"):
        """Dibuja una vez, escondido, las piezas de todas las fases (chips, bolas, puntos) para que ya estén hechas
        cuando toque enseñarlas: así el cambio de fase no fabrica nada a mitad de la animación."""
        cv, t = self.cv, ("calib_tmp",)
        if parte in ("todo", "piezas"):
            self._ensayo_piezas(cv, t)
        if parte in ("todo", "resultado"):
            # la pantalla de resultado entera, con unos datos de mentira
            real, self.pasos = self.pasos, self._pasos_de_ensayo()
            try:
                if self.pasos.fase == "revisar":
                    self.dibujar_revisar()
            finally:
                self.pasos = real
                self._clave = None

    def _ensayo_piezas(self, cv, t):
        self._t = t
        x, y = 250, Y0 + 104                              # la tarjeta grande del resultado (con sombra)
        cv.rr(x, y, 712, H - y - 16, 16, fill=C["card"], outline=C["line"], tags=t)
        if self.es_palanca:
            for i in range(len(PASOS_P)):
                self.chips_pasos(PASOS_P, i)
            for col in ("#3ecf8e", C["acc"], C["line2"]):
                cv.circ(0, 0, 8, fill=col, tags=t)
        else:
            for i in range(len(PASOS_G)):
                self.chips_pasos(PASOS_G, i)
            cv.circ(0, 0, 22, fill="#3ecf8e", tags=t)
            cv.circ(0, 0, 22, fill=C["card2"], outline=C["acc"], ancho=3, tags=t)
            cv.circ(0, 0, 22, fill=C["card"], outline=C["line2"], ancho=2, tags=t)
        self._t = ("pag",)

    def _pasos_de_ensayo(self):
        """Unos pasos completos hechos al momento con un mando de mentira (solo para el ensayo)."""
        if self.es_palanca:
            p = K.PasosPalanca()
            ang = 0.0
            for _ in range(6000):
                if p.fase == "revisar":
                    break
                if p.fase == "centro" or p.espera:
                    p.meter(0.0, 0.0)
                elif p.fase == "vueltas":
                    ang += (1 if p.extra else -p.sentido) * 2 * math.pi / 40
                    p.meter(0.9 * math.cos(ang), 0.9 * math.sin(ang))
                elif p.sub == "ir":
                    _, ux, uy = K.DIRECCIONES[p.dir]
                    p.meter(0.95 * ux, 0.95 * uy)
                else:
                    p.meter(0.0, 0.0)
            return p
        p = K.PasosGatillo()
        for k in range(6000):
            if p.fase == "revisar":
                break
            p.meter(0.0 if p.fase == "reposo" or k % 16 >= 8 else 0.95)
        return p

    def borrar(self):
        """«Borrar calibraciones»: lista de las que tiene este mando; se marcan 1, varias o todas."""
        cal = self.e.calibracion()
        opciones = [(pz, nombre, self.estado_pieza(pz)[0]) for pz, nombre in PIEZAS if pz in cal]
        if not opciones:
            return
        elegidas = avisos.elegir_varias(
            self.v, "Borrar calibraciones",
            f"¿Qué calibraciones del {self.nombre} quieres borrar?\n\nLas que borres vuelven a "
            "funcionar como de fábrica. Puedes calibrarlas otra vez cuando quieras.", opciones, "Borrar")
        if not elegidas:
            return
        n = self.e.borrar_calibraciones(elegidas)
        nombres = dict(PIEZAS)
        self.v.toast(f"Calibración borrada: {nombres[elegidas[0]]}." if n == 1 else f"{n} calibraciones borradas.")
        self.redibujar()

    def cancelar(self):
        self.vista, self.pasos = "elegir", None
        self.redibujar()

    # ---------------------------------------------------------------- chips de los pasos (arriba)
    def chips_pasos(self, nombres, actual):
        cv, t = self.cv, self._t
        x, y, h = 250, Y0 - 4, 30
        for i, n in enumerate(nombres):
            hecho, on = i < actual, i == actual
            w = cv.ancho_texto(n, 13, "sb") + 54
            if on:
                cv.rr(x, y, w, h, h / 2, fill=C["acc_suave"], outline=C["acc"], ancho=1.5, tags=t)
            else:
                cv.rr(x, y, w, h, h / 2, fill=C["card"], outline=C["line"], tags=t)
            cx = x + 17
            if hecho:
                cv.circ(cx, y + h / 2, 9, fill="#1f3b30" if C["nombre"] == "oscuro" else "#d6f5e6", tags=t)
                cv.ln([(cx - 4, y + h / 2), (cx - 1, y + h / 2 + 3), (cx + 4, y + h / 2 - 3)], "#3ecf8e", 2, tags=t)
            else:
                cv.circ(cx, y + h / 2, 9, fill=C["acc"] if on else C["card2"], tags=t)
                cv.tx(cx, y + h / 2, str(i + 1), 10, C["sobre_acc"] if on else C["txt3"], "sb", "mm", tags=t)
            cv.tx(cx + 16, y + h / 2, n, 13, C["txt"] if (on or hecho) else C["txt3"], "sb", "lm", tags=t)
            x += w
            if i < len(nombres) - 1:
                cv.ln([(x + 6, y + h / 2), (x + 18, y + h / 2)], C["line2"], 1, tags=t)
                x += 24

    def textos(self, titulo, cuerpo, nota=None, col_nota=None):
        cv, t = self.cv, self._t
        cv.tx(250, Y0 + 70, titulo, 26, C["txt"], "b", tags=t)
        cv.tx(250, Y0 + 118, cuerpo, 13, C["txt2"], tags=t)
        if nota:
            cv.tx(250, Y0 + 172, nota, 13, col_nota or C["aviso"], "sb", tags=t)

    def barra_progreso(self, y, frac):
        """La barra se dibuja una vez; en cada lectura solo se estira el relleno (sin crear nada nuevo)."""
        cv = self.cv
        cv.rr(250, y, 320, 10, 5, fill=C["card2"], tags=self._t)
        self._ids["barra"] = cv.create_rectangle(252, y + 2, 252, y + 8, fill=C["acc"], outline="",
                                                 tags=self._t + ("calib_vivo",))
        self._ids["barra_y"] = y
        self._barra(frac)

    def _barra(self, frac):
        i = self._ids.get("barra")
        if i:
            y = self._ids["barra_y"]
            self.cv.coords(i, 252, y + 2, 252 + 316 * max(0.0, min(1.0, frac)), y + 8)

    # ---------------------------------------------------------------- F2 · palanca
    def clave_palanca(self):
        """Lo que obliga a redibujar la pantalla entera (cambia pocas veces). Lo demás se cambia en su sitio."""
        p = self.pasos
        return (p.fase, p.sentido, p.extra, p.dir, p.sub, p.movida, len(K.falta(p.radios)) if p.extra else 0,
                p.espera)

    def dibujar_palanca(self):
        """Lo fijo (palanca ampliada, Cancelar, la bolita y el punto) se dibuja una vez. Los textos y flechas de cada
        fase van en una capa aparte (capa_palanca) que se rehace sola, sin tocar lo demás."""
        cv, t = self.cv, ("pag",)
        self._ids["zoom"] = cv.poner(self.foto_zoom(), RCX - RR, RCY - RR, tags=t)
        self._enlace(258, H - 66, "Cancelar", self.cancelar)
        tv = ("pag", "calib_vivo")
        self._ids["guia"] = cv.circ(RCX + RR, RCY, 11, outline=C["acc2"], ancho=2, tags=tv)
        self._ids["linea"] = cv.ln([(RCX, RCY), (RCX, RCY)], "#3ecf8e", 2, tags=tv)
        self._ids["punto"] = cv.circ(RCX, RCY, 9, fill="#3ecf8e", outline="#ffffff", ancho=2, tags=tv)
        self.capa_palanca()

    def capa_palanca(self):
        cv, p, ids = self.cv, self.pasos, self._ids
        cv.delete("calib_capa")
        ids.pop("barra", None)
        ids.pop("vuelta", None)
        self._t = t = ("pag", "calib_capa")
        self._clave = self.clave_palanca()
        self.chips_pasos(PASOS_P, FASE_P[p.fase])
        lado = LADO[self.sel]
        if p.fase == "centro":
            self.textos("Suelta la palanca", f"No toques la palanca {lado}. Se está midiendo dónde se queda\n"
                                             "ella sola.",
                        "Se ha movido: empieza otra vez sin tocarla." if p.movida else None)
            self.barra_progreso(Y0 + 216, p.progreso_centro)
        elif p.fase == "vueltas" and p.espera:
            self.textos("Suelta la palanca", "Muy bien. Suéltala del todo para seguir:\ndespués toca girar al revés del reloj.")
            ids["vuelta"] = cv.tx(RCX, RCY - RR - 46, "Suéltala para seguir", 17, C["txt"], "b", "mm", tags=t)
        elif p.fase == "vueltas":
            self._t0 = time.perf_counter()                # la bolita guía sale ahora, desde la derecha
            if p.extra:
                n = len(K.falta(p.radios))
                self.textos("Una vuelta más", f"Falta{'n' if n > 1 else ''} {n} trozo{'s' if n > 1 else ''} del aro. "
                                              "Da otra vuelta por el borde,\nen el sentido que quieras.")
            elif p.sentido == 1:
                self.textos("Gira hacia la derecha", "Mueve la palanca en el sentido del reloj, siempre pegada al borde."
                                                     "\nCopia la bolita.")
            else:
                self.textos("Ahora hacia la izquierda", "Al revés del reloj, siempre pegada al borde.\nCopia la bolita.")
            ids["vuelta"] = cv.tx(RCX, RCY - RR - 46, self._txt_vuelta(), 17, C["txt"], "b", "mm", tags=t)
        elif p.fase == "soltar":
            nombre = K.DIRECCIONES[p.dir][0]
            if p.espera:
                self.textos("Suelta la palanca", "Muy bien. Suéltala del todo para el último paso:\nllevarla a fondo "
                                                 "hacia 8 lados y soltarla.")
            elif p.sub == "ir":
                self.textos("Lleva y suelta", f"Lleva la palanca a fondo hacia {DIR_TXT[nombre]} y suéltala de golpe."
                                              "\nSe mide dónde vuelve ella sola.")
            else:
                self.textos("Ahora suéltala", "Suéltala del todo y no la toques un momento.")
            cv.tx(RCX, RCY - RR - 46, f"Dirección {p.dir + 1} de {len(K.DIRECCIONES)}", 17, C["txt"], "b", "mm",
                  tags=t)
            for i in range(len(K.DIRECCIONES)):
                col = "#3ecf8e" if i < p.dir else (C["acc"] if i == p.dir else C["line2"])
                cv.circ(250 + 9 + i * 26, Y0 + 196, 8, fill=col, tags=t)
        # el aro: 32 trozos (gris / verde, ver PasosPalanca.verdes_vista) que cambian de dibujo uno a uno
        if "aro" not in ids:                              # se crea ya al empezar (escondido) para no hacerlo a mitad
            ta = ("pag", "calib_aro")
            verdes = p.verdes_vista()
            ids["aro"] = []
            for i in range(K.TROZOS):
                f, dx, dy = foto_trozo(cv, i, verdes[i])
                ids["aro"].append(cv.create_image(RCX + dx, RCY + dy, image=f, anchor="nw", tags=ta))
            ids["verdes"] = list(verdes)
            cv.tag_raise("calib_aro", ids["zoom"])
            ids["aro_visible"] = True
        visible = p.fase in ("vueltas", "soltar")
        if ids["aro_visible"] != visible:
            ids["aro_visible"] = visible
            cv.itemconfigure("calib_aro", state="normal" if visible else "hidden")
        if p.fase == "soltar":                            # flecha hacia donde hay que llevarla
            _, ux, uy = K.DIRECCIONES[p.dir]
            bx, by = RCX + ux * (RR - 40), RCY - uy * (RR - 40)
            px_, py_ = -uy, -ux                            # perpendicular (en pantalla)
            cv.create_polygon(bx + ux * 18, by - uy * 18, bx + px_ * 14 - ux * 6, by + py_ * 14 + uy * 6,
                              bx - px_ * 14 - ux * 6, by - py_ * 14 + uy * 6,
                              fill=C["acc"] if p.sub == "ir" else C["line2"], outline="#ffffff", width=2, tags=t)
        cv.itemconfigure(ids["guia"], state="normal" if p.fase == "vueltas" else "hidden")
        self._t = ("pag",)
        cv.tag_raise("calib_vivo")
        cv.tag_raise("toast")
        self.vivo_palanca(*self._lectura())

    def _txt_vuelta(self):
        p = self.pasos
        if p.espera:
            return "Suéltala para seguir"
        return "Vuelta extra" if p.extra else f"Vuelta {p.vuelta + 1} de {K.VUELTAS}"

    def foto_zoom(self):
        grande = mando_cache.hay_base("frente", ANCHO_ZOOM, self.modelo)
        return self.cv.foto(("calib_zoom", self.modelo, self.sel, C["nombre"], C["tema"], grande),
                            lambda: img(("zoom", self.modelo, self.sel, grande),
                                        lambda: imagen_zoom(self.modelo, self.sel)))

    def vivo_palanca(self, x, y):
        cv, p, ids = self.cv, self.pasos, self._ids
        px, py = RCX + max(-1.0, min(1.0, x)) * RR, RCY - max(-1.0, min(1.0, y)) * RR
        if p.fase == "vueltas":                           # la bolita guía (da una vuelta cada 2 s; quieta si hay que soltar)
            ang = 0.0 if p.espera else (time.perf_counter() - self._t0) * math.pi * (1 if p.extra else -p.sentido)
            cv.coords(ids["guia"], round(RCX + math.cos(ang) * RR - 11), round(RCY - math.sin(ang) * RR - 11))
        cv.coords(ids["linea"], RCX, RCY, round(px), round(py))
        cv.coords(ids["punto"], round(px - 9), round(py - 9))
        if "vuelta" in ids:
            txt = self._txt_vuelta()
            if cv.itemcget(ids["vuelta"], "text") != idioma.t(txt):
                cv.itemconfigure(ids["vuelta"], text=txt)
        if ids.get("aro_visible"):                        # los trozos que se ponen verdes, uno a uno (por vuelta)
            verdes = p.verdes_vista()
            hechos = 0                                    # como mucho 6 por fotograma: al acabar una vuelta se
            for i, (antes, ahora) in enumerate(zip(ids["verdes"], verdes)):   # apagan los 32 y de golpe daba un tirón
                if antes != ahora:
                    cv.itemconfigure(ids["aro"][i], image=foto_trozo(cv, i, ahora)[0])
                    ids["verdes"][i] = ahora
                    hechos += 1
                    if hechos >= 6:
                        break
        if p.fase == "centro":
            self._barra(p.progreso_centro)

    # ---------------------------------------------------------------- F3 · gatillo
    def clave_gatillo(self):
        p = self.pasos
        return (p.fase, len(p.fondos), p.movido, p.floja)

    def dibujar_gatillo(self):
        cv, t = self.cv, ("pag",)
        # dibujo del gatillo (de lado) y la barra: fijos
        gx, gy = 790, 210
        cv.rr(gx, gy, 204, 92, 14, fill=C["card"], outline=C["line2"], ancho=2, tags=t)
        cv.tx(gx + 102, gy + 46, "LT" if self.sel == "lt" else "RT", 16, C["txt2"], "b", "mm", tags=t)
        cv.rr(1060, 190, 70, 400, 12, fill=C["card2"], outline=C["line"], tags=t)
        self._enlace(258, H - 66, "Cancelar", self.cancelar)
        tv = ("pag", "calib_vivo")
        ids = self._ids
        ids["gat"] = cv.create_image(gx + 70 - GAT_PIVOTE[0], gy + 78 - GAT_PIVOTE[1], image=foto_gatillo(cv, 0),
                                     anchor="nw", tags=tv)
        ids["gbarra"] = cv.create_rectangle(1062, 588, 1128, 588, fill=C["acc"], outline="", tags=tv, state="hidden")
        ids["fondo_l"] = cv.ln([(1046, 0), (1144, 0)], "#3ecf8e", 2, tags=tv)
        ids["fondo_t"] = cv.tx(1150, 0, "tu fondo", 11, "#3ecf8e", anchor="lm", tags=tv)
        ids["fondo_p"] = cv.tx(1150, 0, "", 11, "#3ecf8e", anchor="lm", tags=tv)
        ids["gpct"] = cv.tx(1095, 620, "", 20, C["txt"], "b", "mm", tags=tv)
        ids["ultimo"] = {}
        self.capa_gatillo()

    def capa_gatillo(self):
        cv, p = self.cv, self.pasos
        cv.delete("calib_capa")
        self._ids.pop("barra", None)
        self._t = t = ("pag", "calib_capa")
        self._clave = self.clave_gatillo()
        self.chips_pasos(PASOS_G, FASE_G[p.fase])
        lado = LADO[self.sel]
        if p.fase == "reposo":
            self.textos("Suelta el gatillo", f"No toques el gatillo {lado}. Se está midiendo cuánto marca suelto.",
                        "Se ha movido: empieza otra vez sin tocarlo." if p.movido else None)
            self.barra_progreso(Y0 + 216, p.progreso_reposo)
        else:
            self.textos("Aprieta a fondo y suelta", f"Aprieta el gatillo {lado} todo lo que puedas y suéltalo del "
                                                    f"todo.\nSolo {K.RONDAS} veces.",
                        "Esas rondas no llegaron al fondo: apriétalo más fuerte." if p.floja else None)
            n = len(p.fondos)
            for i in range(K.RONDAS):
                cx, cy = 272 + i * 56, Y0 + 230
                if i < n:
                    cv.circ(cx, cy, 22, fill="#3ecf8e", tags=t)
                    cv.ln([(cx - 8, cy), (cx - 2, cy + 6), (cx + 9, cy - 6)], "#14161b", 3, tags=t)
                elif i == n:
                    cv.circ(cx, cy, 22, fill=C["card2"], outline=C["acc"], ancho=3, tags=t)
                    cv.tx(cx, cy, str(i + 1), 14, C["txt"], "b", "mm", tags=t)
                else:
                    cv.circ(cx, cy, 22, fill=C["card"], outline=C["line2"], ancho=2, tags=t)
                    cv.tx(cx, cy, str(i + 1), 14, C["txt3"], "b", "mm", tags=t)
            cv.tx(250, Y0 + 276, f"Ronda {min(n + 1, K.RONDAS)} de {K.RONDAS} · la bola se pone verde cuando llegas a "
                                 "tu fondo y sueltas.", 11, C["txt3"], tags=t)
        self._t = ("pag",)
        cv.tag_raise("calib_vivo")
        cv.tag_raise("toast")
        self.vivo_gatillo(self._lectura())

    def vivo_gatillo(self, v):
        cv, p, ids = self.cv, self.pasos, self._ids
        v = max(0.0, min(1.0, v))
        u = ids["ultimo"]
        k = round(v * 20)
        if u.get("k") != k:                               # el gatillo gira (21 dibujos, hechos una vez)
            u["k"] = k
            cv.itemconfigure(ids["gat"], image=foto_gatillo(cv, k))
        alto = round(396 * v)
        if u.get("alto") != alto:
            u["alto"] = alto
            cv.coords(ids["gbarra"], 1062, 588 - alto, 1128, 588)
            cv.itemconfigure(ids["gbarra"], state="normal" if alto >= 1 else "hidden")
        fondo = round(396 * p.tu_fondo) if p.fase == "rondas" and p.tu_fondo > 0 else None
        if u.get("fondo") != fondo:
            u["fondo"] = fondo
            estado = "hidden" if fondo is None else "normal"
            yf = 588 - (fondo or 0)
            cv.coords(ids["fondo_l"], 1046, yf, 1144, yf)
            cv.coords(ids["fondo_t"], 1150, yf - 8)
            cv.coords(ids["fondo_p"], 1150, yf + 9)
            cv.itemconfigure(ids["fondo_p"], text=f"{pct(p.tu_fondo, 0)} %")
            for i in ("fondo_l", "fondo_t", "fondo_p"):
                cv.itemconfigure(ids[i], state=estado)
        txt = f"{pct(v, 0)} %"
        if u.get("txt") != txt:
            u["txt"] = txt
            cv.itemconfigure(ids["gpct"], text=txt)
        if p.fase == "reposo":
            self._barra(p.progreso_reposo)

    # ---------------------------------------------------------------- F4 · revisar
    def dibujar_revisar(self):
        cv, t, p = self.cv, ("pag",), self.pasos
        self._clave = ("revisar", self.drift)
        self.chips_pasos(PASOS_P if self.es_palanca else PASOS_G, 3 if self.es_palanca else 2)
        cv.tx(250, Y0 + 44, f"{NOMBRE[self.sel]} · resultado", 22, C["txt"], "b", tags=t)
        cv.tx(250, Y0 + 76, "Compara y prueba. No se guarda nada hasta que pulses Guardar.", 13, C["txt2"], tags=t)
        x, y, w, h = 250, Y0 + 104, 712, H - (Y0 + 104) - 16
        cv.rr(x, y, w, h, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(x + 40, y + 26, "ANTES", 11, C["txt3"], "sb", "lm", tags=t)
        cv.tx(x + 386, y + 26, "AHORA", 11, "#3ecf8e", "sb", "lm", tags=t)
        if self.es_palanca:
            cal = dict(p.cal, drift=self.drift)
            for i, ahora in enumerate((False, True)):
                im = imagen_forma(cal, ahora)
                cv.poner(self._foto(im), x + 40 + i * 346 + 135 - zoom.ancho(im) / 2, y + 48, tags=t)
            alc = K.alcance(cal, False)
            d = math.hypot(cal["cx"], cal["cy"])
            antes = ("Centro movido" if d >= 0.015 else "Centro en su sitio") + \
                    (f" y llega al {min(alc)}–{max(alc)} %." if min(alc) < max(alc) else f" y llega al {min(alc)} %.")
            ahora_t = "Centro en su sitio y círculo completo al 100 %." if self.drift else \
                "Centro sin corregir y círculo completo al 100 %."
            cv.tx(x + 40, y + 300, antes, 12, C["txt2"], tags=t)
            cv.tx(x + 386, y + 300, ahora_t, 12, C["txt2"], tags=t)
            cv.ln([(x + 30, y + 336), (x + w - 30, y + 336)], C["line"], 1, tags=t)
            avisos = K.avisos(cal)
            if d < 0.005:
                sub = "Casi no se desvía: da igual que esté encendido o apagado."
            elif "salta" in avisos or "holgura" in avisos:
                sub = f"Se desviaba {pct(d)} % {direccion_txt(cal['cx'], cal['cy'])}, pero no siempre igual: se tapa " \
                      f"con una zona muerta justa de {pct(cal.get('zm', 0), 0)} %."
            else:
                sub = f"Se desviaba {pct(d)} % {direccion_txt(cal['cx'], cal['cy'])}. Es un desvío fijo: se corrige exacto."
            self.fila_interruptor(x + 40, y + 350, w - 80, "Corregir drift", sub, self.drift, self.cambiar_drift,
                                  tags=t)
            honesto = [K.TEXTO_AVISO[a] for a in avisos if a in ("salta", "tiembla")]
            if honesto:
                cv.tx(x + 40, y + h - 26, honesto[0], 12, C["aviso"], "sb", "lm", tags=t)
            elif "holgura" in avisos:                      # normal: solo se cuenta, sin color de aviso
                cv.tx(x + 40, y + h - 26, K.TEXTO_AVISO["holgura"], 12, C["txt2"], "sb", "lm", tags=t)
        else:
            cal = p.cal
            for i, (titulo, frac, txt, col) in enumerate((
                    ("Llegaba al", cal["fondo"], f"{pct(cal['fondo'], 0)} %", C["aviso"]),
                    ("Ahora llega al", 1.0, "100 %", "#3ecf8e"))):
                bx = x + 40 + i * 346
                cv.tx(bx, y + 70, titulo, 13, C["txt2"], tags=t)
                cv.tx(bx, y + 100, txt, 34, col, "b", tags=t)
                cv.rr(bx, y + 170, 280, 18, 9, fill=C["pozo"], outline=C["line"], tags=t)
                cv.create_rectangle(bx + 2, y + 172, bx + 2 + 276 * min(1.0, frac), y + 186, fill=col, outline="",
                                    tags=t)
            cv.tx(x + 40, y + 230, f"Suelto marcaba {pct(cal['reposo'], 0)} % → ahora 0 %.", 12, C["txt2"], tags=t)
            cv.tx(x + 386, y + 230, "Llega al 100 % y suelto da 0 %.", 12, C["txt2"], tags=t)
        # panel derecho: prueba en vivo
        self.panel_fondo()
        cv.tx(X0 + 20, PY + 26, "Prueba en vivo", 18, C["txt"], "b", "lm", tags=t)
        cv.tx(X0 + 20, PY + 52, "Lo que recibirá el juego.", 11, C["txt3"], anchor="lm", tags=t)
        cx, cy, r = X0 + PANEL_W / 2, PY + 210, 112
        if self.es_palanca:
            cv.circ(cx, cy, r, fill=C["pozo"], tags=t)
            cv.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#3ecf8e", width=2, dash=(4, 4), tags=t)
            cv.circ(cx, cy, r / 2, outline=C["line2"], tags=t)
            cv.ln([(cx - r, cy), (cx + r, cy)], C["line2"], 1, tags=t)
            cv.ln([(cx, cy - r), (cx, cy + r)], C["line2"], 1, tags=t)
            cal = dict(p.cal, drift=self.drift)
            filas = (("Centro", f"{pct(K.centro_pct(cal) / 100)} %", K.centro_pct(cal) < 1),
                     ("Alcance", f"{min(K.alcance(cal))} %", min(K.alcance(cal)) >= 99))
        else:
            cv.rr(cx - 30, cy - r, 60, 2 * r, 12, fill=C["pozo"], outline=C["line"], tags=t)
            filas = (("Suelto", "0 %", True), ("A fondo", "100 %", True))
        self._vivo["prueba"] = (cx, cy, r)
        yy = PY + PH - 214
        for nombre, val, ok in filas:
            cv.tx(X0 + 20, yy, nombre, 12, C["txt2"], anchor="lm", tags=t)
            cv.tx(X0 + PANEL_W - 20, yy, val + (" ✓" if ok else ""), 12, "#3ecf8e" if ok else C["aviso"], "sb", "rm",
                  tags=t)
            yy += 26
        cv.boton(X0 + 20, PY + PH - 156, PANEL_W - 40, 44, "Guardar", "acc", tags=t, al_clic=self.guardar_cal)
        cv.boton(X0 + 20, PY + PH - 104, PANEL_W - 40, 40, "Repetir", "sec", tags=t, al_clic=self.empezar)
        self._enlace(X0 + PANEL_W / 2, PY + PH - 34, "No guardar", self.descartar_cal, "mm")
        self.vivo_revisar(self._lectura())

    def vivo_revisar(self, val):
        cv, p = self.cv, self.pasos
        cv.delete("calib_vivo")
        t = ("pag", "calib_vivo")
        cx, cy, r = self._vivo["prueba"]
        if self.es_palanca:
            x, y = K.corregir_palanca(dict(p.cal, drift=self.drift), *val)
            cv.circ(cx + x * r, cy - y * r, 9, fill=C["acc2"], outline="#ffffff", ancho=2, tags=t)
        else:
            v = K.corregir_gatillo(p.cal, val)
            alto = (2 * r - 4) * v
            if alto >= 1:
                cv.create_rectangle(cx - 28, cy + r - 2 - alto, cx + 28, cy + r - 2, fill=C["acc"], outline="",
                                    tags=t)
            cv.tx(cx + 46, cy, f"{pct(v, 0)} %", 16, C["txt"], "b", "lm", tags=t)

    def cambiar_drift(self):
        self.drift = not self.drift
        self.redibujar()

    def guardar_cal(self):
        cal = dict(self.pasos.cal, drift=self.drift) if self.es_palanca else self.pasos.cal
        self.e.guardar_calibracion(self.sel, cal)
        self.vista, self.pasos = "elegir", None
        self.redibujar()
        self.v.toast(f"{NOMBRE[self.sel]} calibrad{'a' if self.es_palanca else 'o'} y guardad"
                     f"{'a' if self.es_palanca else 'o'}.")

    def descartar_cal(self):
        self.vista, self.pasos = "elegir", None
        self.redibujar()
        self.v.toast("No se ha cambiado nada.")

    # ================================================================ en vivo
    def _lecturas_que_tocan(self):
        """Cuántas lecturas tocan ahora (una cada 25 ms, aunque se pinte cada 16 ms)."""
        if MEDIR_CADA_TICK:
            return 1
        ahora = time.perf_counter()
        if self._prox is None or ahora - self._prox > 0.2:     # al empezar o tras un parón: sin ponerse al día
            self._prox = ahora
        n = 0
        while ahora >= self._prox and n < 2:
            self._prox += PASO_MEDIR
            n += 1
        return n

    def tick(self, ent):
        self._reloj(True)                     # reloj fino mientras esta pantalla está abierta (salir lo devuelve)
        est = self.e.entrada_fisica()
        if self.vista == "elegir":
            if hasattr(self, "_filas"):
                self.dibujar_chips()
            self._preparar_poco()
            return
        p = self.pasos
        if p.fase == "revisar":
            self.vivo_revisar(self._lectura(est))
            return
        if not self._conectado(est):
            return
        val = self._lectura(est)
        n = self._lecturas_que_tocan()
        if p.fase in ("centro", "reposo"):
            self._preparar_en_pasos()
        elif self._pendiente and any(x[1] == ("palanca" if self.es_palanca else "gatillo") for x in self._pendiente):
            self._acabar_preparar()                       # (si aún faltaba algo al pasar de paso: ya, de golpe)
        if self.es_palanca:
            for _ in range(n):
                p.meter(*val)
            if p.fase == "revisar":
                return self.redibujar()
            if self.clave_palanca() != self._clave:
                return self.capa_palanca()        # solo textos y flechas; lo demás sigue donde estaba
            self.vivo_palanca(*val)
        else:
            for _ in range(n):
                p.meter(val)
            if p.fase == "revisar":
                return self.redibujar()
            if self.clave_gatillo() != self._clave:
                return self.capa_gatillo()
            self.vivo_gatillo(val)
