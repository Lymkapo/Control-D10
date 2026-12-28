"""Lienzo con formas suaves (PIL → imagen) y zonas de clic, para dibujar la interfaz en Tkinter.

El Canvas de Tk no suaviza bordes: las tarjetas redondeadas, círculos, brillos e iconos se dibujan con PIL a 3×,
se reducen y se guardan en caché (la misma forma se reutiliza). Los textos sí son de Tk (ya salen suaves).
"""
import ctypes
import math
import time
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageFilter, ImageTk

import zoom
from plano import Plano, anotar_borde, coincide, imagen_ventana, sale_negra
from tema import C, F, mezcla, rgba

SS = 3                       # sobremuestreo de las formas
zoom.enganchar_imagenes()


def _animaciones_de_windows():
    """Respeta «Efectos de animación» de Windows (Accesibilidad): si están apagados, todo cambia al instante."""
    try:
        v = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(v), 0)   # SPI_GETCLIENTAREAANIMATION
        return bool(v.value)
    except Exception:
        return True


import os
# Las animaciones van siempre encendidas, aunque Windows tenga las suyas apagadas. D10_SIN_ANIMACIONES=1 las apaga (y entonces todo cambia al instante).
WINDOWS_ANIMA = _animaciones_de_windows()
ANIMAR = os.environ.get("D10_SIN_ANIMACIONES") != "1"
PASO_MS = 16                 # ~60 fotogramas por segundo (el siguiente paso descuenta lo que tardó el dibujo)

# Windows redondea las esperas cortas a ~15,6 ms: un after(15) acababa siendo ~31 ms y las animaciones iban a
# ~30 fotogramas por segundo (se notaban a saltos). Mientras hay alguna animación se pide el reloj fino de 1 ms
# (timeBeginPeriod, de Windows) y se devuelve al terminar, para no gastar de más.
_RELOJ = {"fino": False, "lienzos": []}


def _reloj_fino(cv):
    if cv not in _RELOJ["lienzos"]:
        _RELOJ["lienzos"].append(cv)
    if _RELOJ["fino"]:
        return
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)
        _RELOJ["fino"] = True
        cv.after(500, lambda: _mirar_reloj(cv))
    except Exception:
        pass


def _mirar_reloj(cv):
    vivos = []
    for lz in _RELOJ["lienzos"]:
        try:
            if lz.winfo_exists():
                vivos.append(lz)
        except tk.TclError:
            pass
    _RELOJ["lienzos"] = vivos
    if any(lz._anims or lz.vivo for lz in vivos):
        quien = next(lz for lz in vivos if lz._anims or lz.vivo)
        quien.after(500, lambda: _mirar_reloj(quien))
        return
    try:
        ctypes.windll.winmm.timeEndPeriod(1)
    except Exception:
        pass
    _RELOJ["fino"] = False


_VACIA = []


def _vacia():
    """Una foto de 1×1 transparente (lo que se pone mientras una pieza solo está apuntada)."""
    if not _VACIA:
        _VACIA.append(ImageTk.PhotoImage(Image.new("RGBA", (1, 1), (0, 0, 0, 0))))
    return _VACIA[0]


class Tapa:
    """Foto de cómo se ve ahora el lienzo, puesta encima en una ventanita sin bordes. Debajo se redibuja todo
    (p. ej. otro tema) y luego la foto se desvanece: el cambio se ve como un fundido suave. La transparencia la
    pinta Windows, así que el fundido no obliga a redibujar la app (antes ~80 ms por fotograma → a tirones)."""

    def __init__(self, cv, zona=None):
        """zona: solo ese trozo (x0, y0, x1, y1 del dibujo): cuanto menos se tapa, antes empieza el cambio."""
        self.cv, self.t = cv, None
        if not ANIMAR or not cv.winfo_viewable():
            return
        try:
            x, y, w, h = 0, 0, cv.real_winfo_width(), cv.real_winfo_height()          # (todo en píxeles)
            if zona:
                a, b, c, d = (zoom.px(v + cv.margen[i % 2]) for i, v in enumerate(zona))
                x, y = max(0, a), max(0, b)
                w, h = min(w, c) - x, min(h, d) - y
            im = imagen_ventana(cv, (x, y, w, h))
            if im is None or sale_negra(im):              # sin una foto buena no hay fundido: la pantalla nueva, y ya
                return
            t, etiqueta = self.ventanita(cv)
            if not etiqueta.winfo_ismapped():             # recién creada: esta vez, sin fundido
                return
            self.foto = zoom.foto_real(im)
            etiqueta.configure(image=self.foto)
            t.real_geometry(f"{w}x{h}+{cv.real_winfo_rootx() + x}+{cv.real_winfo_rooty() + y}")
            zoom.colocar(etiqueta, w, h)
            t.update_idletasks()                          # se pinta estando transparente…
            if coincide(im, etiqueta, n=4) < 0.98:
                return
            t.attributes("-alpha", 1.0)                   # …y ya con la imagen buena, comprobada, se ve
            self.t, self.sitio = t, (cv.winfo_rootx(), cv.winfo_rooty())
        except Exception:
            self.quitar()

    @staticmethod
    def ventanita(cv):
        """La ventanita del fundido (siempre puesta y transparente; ver Plano.copia_invisible)."""
        return cv.copia_invisible("tapa", tk.Label)

    def desvanecer(self, dur=280):
        if not self.t:
            return

        def paso(f):
            if not self.t:
                return
            if (self.cv.winfo_rootx(), self.cv.winfo_rooty()) != self.sitio:     # han movido la ventana
                return self.quitar()
            try:
                self.t.attributes("-alpha", max(0.0, 1 - suave(f)))
            except tk.TclError:
                pass
        self.cv.animar(("tapa",), dur, paso, self.quitar)

    def quitar(self):
        if self.t:
            try:
                self.t.attributes("-alpha", 0.0)
            except tk.TclError:
                pass
            self.t = self.foto = None


def suave(t):
    """Frena al llegar (para lo que aparece o se mueve)."""
    return 1 - (1 - t) ** 3


def muelle(t, s=1.7):
    """Se pasa un poco y vuelve, como un muelle (interruptores, avisos)."""
    t -= 1
    return t * t * ((s + 1) * t + s) + 1
_ANCLA = {"la": "nw", "lm": "w", "ls": "sw", "ma": "n", "mm": "center", "ms": "s", "ra": "ne", "rm": "e", "rs": "se"}


def _col(c):
    if c is None:
        return None
    return c if isinstance(c, tuple) else rgba(c)


_ANCHOS = {}                     # (letra, texto) → ancho en píxeles


class Lienzo(Plano):
    vivo = False              # la pantalla abierta se mueve sola: reloj fino mientras se ve (lo pone la ventana)

    def __init__(self, master, w, h, **kw):
        super().__init__(master, width=w, height=h, highlightthickness=0, bd=0, **kw)
        self._fotos = {}          # clave de forma → PhotoImage
        self._diferir = None      # lista: en vez de fabricar las piezas que faltan, se apuntan (ver foto)
        self._fuentes = {}
        self.zonas = []           # [tag, x0, y0, x1, y1, al_clic, al_entrar, al_salir, arrastrar, onda]
        self._sobre = None
        self._arrastre = None
        self._anims = {}          # clave → id de after (una animación por clave: la nueva corta a la vieja)
        self.modal = None         # tag de un aviso abierto: mientras tanto, solo responden sus zonas
        self.memoria = {}         # estado anterior de interruptores y selectores (para animar el cambio)
        self.margen = (0, 0)      # pantalla completa: dónde queda el (0, 0) del dibujo dentro del lienzo
        self.tam = (w, h)         # tamaño de lo que se ve (en pantalla completa, la pantalla entera)
        self.bind("<Motion>", self._mover)
        self.bind("<Leave>", lambda e: self._cambiar_sobre(None))
        self.bind("<Button-1>", self._clic)
        self.bind("<B1-Motion>", self._mueve_arrastre)
        self.bind("<ButtonRelease-1>", self._suelta)
        self.bind("<Button-3>", self._clic_der)

    # ---------------------------------------------------------------- pantalla completa
    def ver_desde(self, ox, oy, ancho, alto):
        """El lienzo pasa a medir ancho×alto y el dibujo (que sigue usando las mismas coordenadas) queda movido
        (ox, oy): así en pantalla completa la app sale centrada sin tocar nada de lo que dibujan las pantallas."""
        self.deshelar("tamaño")                  # (la foto del fondo se hizo con el tamaño de antes)
        self.margen, self.tam = (ox, oy), (ancho, alto)
        self.configure(width=ancho, height=alto, scrollregion=(-ox, -oy, ancho - ox, alto - oy))
        self.xview_moveto(0)
        self.yview_moveto(0)

    def extension(self):
        """(x0, y0, x1, y1) de todo lo que se ve, en coordenadas del dibujo (para el fondo y los velos)."""
        ox, oy = self.margen
        return -ox, -oy, self.tam[0] - ox, self.tam[1] - oy

    def _xy(self, e):
        return e.x - self.margen[0], e.y - self.margen[1]

    # ---------------------------------------------------------------- caché de imágenes
    def foto(self, clave, crear):
        f = self._fotos.get(clave)
        if f is None:
            if self._diferir is not None:   # modo «apuntar»: la pieza se fabricará en otro hilo (solo PIL)
                self._diferir.append((clave, crear))
                return _vacia()
            im = crear()
            f = self._fotos[clave] = ImageTk.PhotoImage(im)
            anotar_borde(f, im)
        return f

    def vaciar_cache(self):
        self._fotos.clear()

    def poner(self, foto, x, y, tags=(), anchor="nw"):
        return self.create_image(round(x), round(y), image=foto, anchor=anchor, tags=tags)

    # ---------------------------------------------------------------- animación
    def animar(self, clave, dur, paso, fin=None):
        """Llama paso(t) con t de 0 a 1 durante `dur` ms. Nunca bloquea: si llega otra con la misma clave, la corta.
        Si Windows tiene las animaciones apagadas, va directa al final."""
        viejo = self._anims.pop(clave, None)
        if viejo:
            self.after_cancel(viejo)
        if not ANIMAR or dur <= 0:
            paso(1.0)
            if fin:
                fin()
            return
        t0 = []          # el reloj empieza en el primer fotograma: si justo después se dibuja una pantalla entera
        #                 (cientos de ms), la animación no se «come» ese tiempo y se ve completa

        def tick():
            ahora = time.perf_counter()
            if not t0:
                t0.append(ahora)
            t = min(1.0, (ahora - t0[0]) * 1000 / dur)
            try:
                paso(t)
            except tk.TclError:                 # la ventana ya se cerró
                self._anims.pop(clave, None)
                return
            if t < 1:
                gasto = (time.perf_counter() - ahora) * 1000
                self._anims[clave] = self.after(max(1, round(PASO_MS - gasto)), tick)
            else:
                self._anims.pop(clave, None)
                if fin:
                    fin()

        _reloj_fino(self)
        paso(0.0)
        self._anims[clave] = self.after(PASO_MS, tick)

    def existe(self, item):
        return bool(self.type(item))

    def capa_hover(self, x, y, w, h, r, color, alfa=255, tags=(), niveles=5, visible=False):
        """Capa que aparece y se va con un fundido corto al pasar el ratón. Devuelve (entrar, salir).
        visible=True: empieza a tope (para desvanecer algo que ya estaba)."""
        w, h = round(w), round(h)
        r = self.radio(w, h, r)
        base = (color if isinstance(color, tuple) else rgba(color))[:3]

        def foto(i):
            f = base + (round(alfa * i / niveles),)
            return self.foto(("rr", w, h, r, f, None, 1), lambda: self._forma_rr(w, h, r, f, None, 1))

        fotos = [None] + [foto(i) for i in range(1, niveles + 1)]
        tags = (tags, "suelto") if isinstance(tags, str) else (*tags, "suelto")
        item = self.create_image(round(x), round(y), image=fotos[-1], anchor="nw", tags=tags,
                                 state="normal" if visible else "hidden")
        st = {"n": float(niveles) if visible else 0.0}

        def ir(destino, dur):
            desde = st["n"]

            def paso(t):
                n = desde + (destino - desde) * suave(t)
                st["n"] = n
                k = round(n)
                if k <= 0:
                    self.itemconfigure(item, state="hidden")
                else:
                    self.itemconfigure(item, image=fotos[k], state="normal")
            self.animar(("hover", item), dur * abs(destino - desde) / niveles, paso)

        return (lambda: ir(niveles, 140)), (lambda: ir(0, 110))

    def onda(self, x, y, w, h, r, cx, cy, color=(255, 255, 255), alfa=60):
        """Onda que nace donde haces clic y se apaga (como al tocar agua). Va encima de todo y no bloquea nada."""
        if not ANIMAR:
            return
        w, h = max(1, round(w)), max(1, round(h))
        r = self.radio(w, h, r)
        qx, qy = round((cx - x) / 4) * 4, round((cy - y) / 4) * 4          # posición redondeada → caché útil
        rmax = math.hypot(max(qx, w - qx), max(qy, h - qy))
        N, k = 9, 2

        def crear(i):
            def hacer():
                f = i / N
                rr_ = rmax * (0.25 + 0.75 * suave(f))
                a = round(alfa * (1 - f) ** 1.3)
                im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
                ImageDraw.Draw(im).ellipse([(qx - rr_) * k, (qy - rr_) * k, (qx + rr_) * k, (qy + rr_) * k],
                                           fill=tuple(color) + (a,))
                masc = Image.new("L", im.size, 0)
                ImageDraw.Draw(masc).rounded_rectangle([0, 0, im.width - 1, im.height - 1], min(r, w / 2, h / 2) * k,
                                                       fill=255)
                im.putalpha(Image.composite(im.getchannel("A"), masc, masc))
                return zoom.final(im, (w, h))
            return self.foto(("onda", w, h, r, qx, qy, tuple(color), alfa, i), hacer)

        item = self.create_image(round(x), round(y), image=crear(0), anchor="nw", tags=("fx",))

        def paso(t):
            self.itemconfigure(item, image=crear(min(N - 1, int(t * N))))
            self.tag_raise("fx")

        self.animar(("onda", item), 380, paso, lambda: self.delete(item))

    def fundido_entrada(self, x, y, w, h, color, dur=200):
        """Tapa una zona con su color de fondo y la destapa poco a poco (la pantalla nueva aparece suave)."""
        if not ANIMAR:
            return
        w, h = round(w), round(h)
        base = rgba(color)[:3]
        niveles = (215, 150, 95, 50, 18)
        fotos = [self.foto(("tapa", w, h, base, a), lambda a=a: Image.new("RGBA", (w, h), base + (a,)))
                 for a in niveles]
        item = self.create_image(round(x), round(y), image=fotos[0], anchor="nw", tags=("fx",))
        self.tag_raise("fx")

        def paso(t):
            self.itemconfigure(item, image=fotos[min(len(fotos) - 1, int(suave(t) * len(fotos)))])
            self.tag_raise("fx")

        self.animar(("fundido", x, y), dur, paso, lambda: self.delete(item))

    def mover_animado(self, tag, dx, dy, dur=220, curva=None, clave=None, fin=None):
        """Mueve lo que tenga `tag` (dx, dy) con una curva. Útil para deslizar una pieza a su sitio nuevo."""
        curva = curva or suave
        hecho = [0.0, 0.0]

        def paso(t):
            f = curva(t)
            mx, my = dx * f - hecho[0], dy * f - hecho[1]
            self.move(tag, mx, my)
            hecho[0] += mx
            hecho[1] += my

        self.animar(clave or ("mover", tag), dur, paso, fin)

    # ---------------------------------------------------------------- formas
    def _forma_rr(self, w, h, r, fill, outline, ancho):
        w, h = max(1, round(w)), max(1, round(h))
        if w == h and w > 60 and r >= w / 2 - 0.5 and not fill and outline:
            return _aro(w, outline, ancho)
        m = 2 * (math.ceil(max(0, r) + ancho) + 6)       # las esquinas; el centro es siempre igual: se estira
        if w > m + 8 or h > m + 8:
            mw, mh = min(w, m), min(h, m)
            if mw < w or mh < h:
                return _estirar(self._forma_rr(mw, mh, min(r, w / 2, h / 2), fill, outline, ancho), w, h)
        im = Image.new("RGBA", (max(1, round(w * SS)), max(1, round(h * SS))), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        a = int(round(ancho * SS)) if outline else 0
        d.rounded_rectangle([0, 0, im.width - 1, im.height - 1], min(r, w / 2, h / 2) * SS,
                            fill=_col(fill), outline=_col(outline), width=a)
        return zoom.final(im, (max(1, round(w)), max(1, round(h))))

    @staticmethod
    def radio(w, h, r):
        """Radio de las esquinas según el tema (Táctil redondo, Instrumento poco, Plano técnico casi recto).
        Los círculos siguen siendo círculos."""
        if abs(w - h) < 0.5 and r >= w / 2 - 0.5:
            return r
        return max(0, min(r * C["k_radio"], C["r_max"], w / 2, h / 2)) if r else 0

    def rr(self, x, y, w, h, r, fill=None, outline=None, ancho=1, tags=()):
        """Rectángulo redondeado. Si el relleno es un color «con papel» del tema (panel, tarjeta, hundido, elegido),
        se pinta como pide el tema: en relieve (Táctil), con líneas finas (Instrumento) o con esquinas marcadas
        (Plano técnico)."""
        w, h = round(w), round(h)
        r = self.radio(w, h, r)
        rol = C["_roles"].get(fill) if isinstance(fill, str) else None
        if rol:
            return self._rol(x, y, w, h, r, rol, outline, ancho, tags)
        clave = ("rr", w, h, r, fill, outline, ancho)
        return self.poner(self.foto(clave, lambda: self._forma_rr(w, h, r, fill, outline, ancho)), x, y, tags)

    def _es_acento(self, c):
        return c in (C["acc"], C["acc2"], C["acc_borde"])

    def _rol(self, x, y, w, h, r, rol, outline, ancho, tags):
        t = C["tema"]
        if t == "tactil":
            if rol in ("panel", "card"):
                return self.pieza(x, y, w, h, r, (C["alto1"], C["alto2"]), sombra=True, brillo_sup=True,
                                  outline=outline if self._es_acento(outline) else None, ancho=ancho, tags=tags)
            if rol == "hundido":
                return self.pieza(x, y, w, h, r, C["hundido"], interior=True,
                                  outline=outline if self._es_acento(outline) else None, ancho=ancho, tags=tags)
            return self.pieza(x, y, w, h, r, C["hundido"], interior=True, outline=C["acc"], ancho=1.5, tags=tags)
        # Instrumento y Plano técnico: planos, con línea fina
        if rol == "elegido":
            outline, ancho = C["acc"], max(1, ancho)
        elif rol in ("panel", "card") and outline is None:
            outline = C["line"]
        fill = {"panel": C["panel"], "card": C["card"], "hundido": C["card2"], "elegido": C["acc_suave"]}[rol]
        marcas = t == "plano" and rol in ("panel", "card") and w >= 140 and h >= 90
        return self.pieza(x, y, w, h, r, fill, outline=outline, ancho=ancho, marcas=marcas, tags=tags)

    # ---------------------------------------------------------------- piezas con relieve / sombra (cacheadas)
    def pieza(self, x, y, w, h, r, cuerpo, outline=None, ancho=1, canto=None, sombra=False, interior=False,
              brillo_sup=False, marcas=False, tags=()):
        """Pieza dibujada con PIL y guardada en caché.
        cuerpo: color o (arriba, abajo) en degradado; canto: (color, px) = borde inferior grueso (pieza que se
        puede pulsar); sombra: sombra suave debajo; interior: sombra por dentro (pieza hundida); brillo_sup: línea de
        luz arriba; marcas: esquinas ámbar del Plano técnico."""
        w, h = max(1, round(w)), max(1, round(h))
        p = 14 if sombra else (4 if canto or interior else 0)
        clave = ("pieza", C["tema"], C["nombre"], w, h, r, cuerpo, outline, ancho, canto, sombra, interior,
                 brillo_sup, marcas)
        foto = self.foto(clave, lambda: _hacer_pieza(w, h, r, cuerpo, outline, ancho, canto, sombra, interior,
                                                     brillo_sup, marcas, p))
        return self.poner(foto, x - p, y - p, tags)

    def circ(self, cx, cy, r, fill=None, outline=None, ancho=1, tags=()):
        return self.rr(cx - r, cy - r, 2 * r, 2 * r, r, fill, outline, ancho, tags)

    def brillo(self, x, y, w, h, r, color, alfa=150, radio=10, tags=()):
        """Halo difuminado detrás de una forma (el color con transparencia)."""
        p = radio * 3

        def crear():
            im = Image.new("RGBA", (round((w + 2 * p) * SS / 2), round((h + 2 * p) * SS / 2)), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            k = SS / 2
            d.rounded_rectangle([p * k, p * k, (p + w) * k, (p + h) * k], r * k, fill=rgba(color, alfa))
            im = im.filter(ImageFilter.GaussianBlur(radio * k))
            return zoom.final(im, (round(w + 2 * p), round(h + 2 * p)))

        return self.poner(self.foto(("brillo", w, h, r, color, alfa, radio), crear), x - p, y - p, tags)

    def tx(self, x, y, s, tam=13, color=None, peso="r", anchor="la", tags=()):
        return self.create_text(round(x), round(y), text=s, font=F(tam, peso), fill=color or C["txt"],
                                anchor=_ANCLA[anchor], tags=tags)

    def ancho_texto(self, s, tam=13, peso="r"):
        f = F(tam, peso)
        fk = f if isinstance(f, (str, tuple)) else str(f)
        clave = (fk, s)
        w = _ANCHOS.get(clave)              # medir con Tk cuesta ~0,5 ms: cada texto se mide una sola vez
        if w is None:
            if fk not in self._fuentes:
                self._fuentes[fk] = tkfont.Font(font=f)
            if len(_ANCHOS) > 20000:
                _ANCHOS.clear()
            w = _ANCHOS[clave] = self._fuentes[fk].measure(s)
        return w

    def ln(self, pts, color, ancho=1, tags=()):
        plano = [round(v) for p in pts for v in p]
        return self.create_line(*plano, fill=color, width=ancho, tags=tags, capstyle="round")

    def ln_suave(self, pts, color, ancho=1.2, tags=()):
        """Línea suavizada (PIL), para diagonales; devuelve el id de la imagen."""
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, y0 = int(min(xs)) - 3, int(min(ys)) - 3
        w, h = int(max(xs)) - x0 + 4, int(max(ys)) - y0 + 4
        rel = tuple((round((px - x0) * SS), round((py - y0) * SS)) for px, py in pts)

        def crear():
            im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
            ImageDraw.Draw(im).line(rel, fill=_col(color), width=max(1, round(ancho * SS)), joint="curve")
            return zoom.final(im, (w, h))

        return self.poner(self.foto(("ln", rel, color, ancho), crear), x0, y0, tags)

    def icono(self, nombre, cx, cy, color, tags=()):
        def crear():
            im = Image.new("RGBA", (28 * SS, 28 * SS), (0, 0, 0, 0))
            _dibuja_icono(ImageDraw.Draw(im), nombre, 14, 14, _col(color))
            return zoom.final(im, (28, 28))

        return self.poner(self.foto(("ico", nombre, color), crear), cx - 14, cy - 14, tags)

    def fondo(self, x, y, w, h, cx, cy, tags=()):
        """Fondo de la ventana según el tema: Táctil con degradado morado arriba, Instrumento liso, Plano técnico
        con rejilla de 24 px."""
        def crear():
            t = C["tema"]
            if t == "tactil":
                k = 4                                   # se calcula a 1/4 y se amplía: es un degradado
                g = Image.new("RGBA", (max(1, w // k), max(1, h // k)), rgba(C["bg"]))
                capa = Image.new("RGBA", g.size, (0, 0, 0, 0))
                d = ImageDraw.Draw(capa)
                ox, oy = (w * 0.55) / k, (-0.10 * h) / k
                c = rgba(C["brillo_arriba"])[:3]
                for i in range(30, 0, -1):
                    f = i / 30
                    a = int(255 * (1 - f) ** 1.6)
                    rx, ry = 900 / k * f, 520 / k * f
                    d.ellipse([ox - rx, oy - ry, ox + rx, oy + ry], fill=c + (a,))
                g.alpha_composite(capa.filter(ImageFilter.GaussianBlur(30 / k)))
                return g.resize((w, h), Image.BICUBIC)
            g = Image.new("RGBA", (w, h), rgba(C["bg"]))
            if t == "plano" and C.get("reja"):
                d = ImageDraw.Draw(g)
                col = rgba(C["reja"])
                for gx in range(24 - x % 24, w, 24):
                    d.line([(gx, 0), (gx, h)], fill=col)
                for gy in range(24 - y % 24, h, 24):
                    d.line([(0, gy), (w, gy)], fill=col)
            return g

        # opaco (RGB): Tk lo pinta mucho más rápido que una imagen con transparencia
        return self.poner(self.foto(("fondo", C["tema"], C["nombre"], x, y, w, h), lambda: crear().convert("RGB")),
                          x, y, tags)

    # ---------------------------------------------------------------- componentes
    _n_hundir = 0

    def _tag_hundir(self):
        """Tag único de una pieza que se hunde 2 px al pulsarla."""
        Lienzo._n_hundir += 1
        return f"hund{Lienzo._n_hundir}"

    def pastilla(self, x, y, w, h, tags=(), apagado=False):
        """La parte ELEGIDA de un selector (segmentado, «El juego ve»): Táctil = pastilla morada con brillo,
        Instrumento = subrayado morado, Plano técnico = bloque ámbar. Devuelve el id (para deslizarla)."""
        t = C["tema"]
        if t == "instrumento":
            col = C["line2"] if apagado else C["acc"]
            return self.pieza(x + 2, y + h - 2, w - 4, 2, 1, col, tags=tags)
        if apagado:
            return self.rr(x, y, w, h, 9 if t == "tactil" else 2, fill=C["line2"], tags=tags)
        if t == "plano":
            return self.pieza(x, y, w, h, 2, C["acc"], tags=tags)
        return self.pieza(x, y, w, h, min(9, h / 2), (mezcla(C["acc"], "#ffffff", 0.22), C["acc"]),
                          brillo_sup=True, sombra=False, tags=tags)

    def texto_elegido(self):
        """Color del texto encima de la parte elegida de un selector."""
        return C["txt"] if C["tema"] == "instrumento" else C["sobre_acc"]

    def boton(self, x, y, w, h, txt, tipo="sec", tam=13, al_clic=None, tags=(), apagado=False):
        """tipo: «pri» (acción principal: blanco / negro / ámbar según tema), «acc» (acento) o «sec» (secundario).
        Al pulsarlo se hunde 2 px (todas las piezas del botón llevan un tag propio)."""
        hund = self._tag_hundir()
        tags = (tuple(tags) if not isinstance(tags, str) else (tags,)) + (hund,)
        t = C["tema"]
        r = 12 if t == "tactil" else h / 2
        if tipo == "ok" and not apagado:          # «Ya aplicado»: verde, igual en todos los temas
            osc = C["nombre"] == "oscuro"
            verde = ("#4ade80", "#22c55e") if osc else ("#22c55e", "#15803d")
            r = 12 if t == "tactil" else (min(8, h / 2) if t == "instrumento" else 4)
            if t == "tactil":
                self.pieza(x, y, w, h, r, verde, canto=("#166534", 3), sombra=True, brillo_sup=True, tags=tags)
            else:
                self.pieza(x, y, w, h, r, verde[1], tags=tags)
            col = "#052e16" if osc else "#ffffff"
        elif t == "tactil":
            if tipo == "pri" and not apagado:
                arriba = "#ffffff" if C["nombre"] == "oscuro" else mezcla(C["pri"], "#ffffff", 0.12)
                abajo = "#e3e4ea" if C["nombre"] == "oscuro" else C["pri"]
                self.pieza(x, y, w, h, r, (arriba, abajo), canto=(C["canto_pri"], 3), sombra=True, brillo_sup=True,
                           tags=tags)
                col = C["sobre_pri"]
            elif tipo == "acc" and not apagado:
                self.brillo(x, y + 4, w, h, r, C["acc"], 120, 10, tags=tags)
                self.pieza(x, y, w, h, r, (mezcla(C["acc"], "#ffffff", 0.22), C["acc"]), canto=(C["canto_acc"], 4),
                           brillo_sup=True, tags=tags)
                col = C["sobre_acc"]
            else:
                self.pieza(x, y, w, h, r, (C["alto1"], C["alto2"]), canto=(C["canto"], 3), sombra=True,
                           brillo_sup=True, tags=tags)
                col = C["txt"]
        elif t == "instrumento":
            r = min(8, h / 2)
            if tipo == "pri" and not apagado:
                self.pieza(x, y, w, h, r, C["pri"], tags=tags)
                col = C["sobre_pri"]
            elif tipo == "acc" and not apagado:
                self.brillo(x, y + 2, w, h, r, C["acc"], 110, 9, tags=tags)
                self.pieza(x, y, w, h, r, C["acc"], tags=tags)
                col = C["sobre_acc"]
            else:
                self.pieza(x, y, w, h, r, None, outline=C["line2"], ancho=1, tags=tags)
                col = C["txt"]
        else:
            r = 4
            if tipo == "pri" and not apagado:
                self.pieza(x, y, w, h, r, C["pri"], tags=tags)
                col = C["sobre_pri"]
            elif tipo == "acc" and not apagado:
                self.pieza(x, y, w, h, r, C["acc_suave"], outline=C["acc"], ancho=1, tags=tags)
                col = C["acc2"]
            else:
                self.pieza(x, y, w, h, r, C["panel"], outline=C["line2"], ancho=1, tags=tags)
                col = C["txt"]
        if apagado:
            col = C["txt3"]
        oscuro = C["nombre"] == "oscuro"
        # el brillo al pasar el ratón entra y sale con un fundido corto
        entrar, salir = self.capa_hover(x, y, w, h, r, (255, 255, 255) if oscuro else (0, 0, 0),
                                        22 if oscuro else 14, tags)
        self.tx(x + w / 2, y + h / 2, txt, tam, col, "sb", "mm", tags)
        if al_clic:
            claro_encima = tipo == "pri" and (oscuro or t == "plano")
            onda = ((0, 0, 0) if claro_encima else (255, 255, 255), 70 if tipo != "sec" else 45)
            self.zona(tags, x, y, x + w, y + h, al_clic, entrar, salir, onda=(r,) + onda, hundir=hund)

    def interruptor(self, x, y, on, tags=(), al_clic=None, apagado=False):
        """Si cambia respecto a la última vez que se dibujó aquí, la bolita se desliza (con un pequeño rebote) y el
        color de fondo cambia con un fundido."""
        clave = ("int", round(x), round(y))
        antes = self.memoria.get(clave)
        self.memoria[clave] = on
        t = C["tema"]
        cambia = antes is not None and antes != on and not apagado
        if t == "tactil":
            if on and not apagado:
                self.brillo(x, y + 2, 42, 24, 12, C["acc"], 90, 6, tags=tags)
                self.pieza(x, y, 42, 24, 12, (mezcla(C["acc"], "#ffffff", 0.18), C["acc"]), interior=True, tags=tags)
            else:
                self.pieza(x, y, 42, 24, 12, C["acc_suave"] if (on and apagado) else C["hundido"], interior=True,
                           tags=tags)
            if cambia:
                viejo = C["hundido"] if on else C["acc"]
                self.capa_hover(x, y, 42, 24, 12, viejo, 255, tags, visible=True)[1]()
            if apagado:
                bc = (C["txt3"], C["txt3"])
            elif on:
                bc = ("#ffffff", "#e6e7ee")
            else:
                bc = ("#9a9eae", "#727687") if C["nombre"] == "oscuro" else ("#ffffff", "#e3e5eb")
            bola = self.pieza(x + (30 if on else 12) - 9, y + 3, 18, 18, 9, bc, sombra=False, canto=None, tags=tags)
        elif t == "instrumento":
            fondo = (C["acc_suave"] if on else C["line"]) if apagado else (C["acc"] if on else C["line2"])
            self.rr(x, y, 42, 24, 12, fill=fondo, tags=tags)
            if cambia:
                self.capa_hover(x, y, 42, 24, 12, C["line2"] if on else C["acc"], 255, tags, visible=True)[1]()
            bola = self.circ(x + (30 if on else 12), y + 12, 8,
                             fill=C["txt3"] if apagado else ("#ffffff" if on else C["txt3"]), tags=tags)
        else:
            self.pieza(x, y, 42, 24, 4, C["acc_suave"] if on else C["panel"],
                       outline=(C["acc"] if on and not apagado else C["line2"]), ancho=1, tags=tags)
            bola = self.pieza(x + (24 if on else 4), y + 5, 14, 14, 2,
                              C["txt3"] if apagado or not on else C["acc"], tags=tags)
        if cambia:
            dx = 18 if t != "plano" else 20
            dx = dx if on else -dx
            self.move(bola, -dx, 0)
            self.mover_animado(bola, dx, 0, 240, muelle, clave=("bola", clave))
        if al_clic:
            self.zona(tags, x, y, x + 42, y + 24, al_clic)

    def segmentado(self, x, y, opciones, elegido, ancho_op, h=34, tags=(), al_elegir=None, apagado=False, tam=13):
        """La parte elegida (pastilla / subrayado / bloque) se desliza desde la opción anterior hasta la nueva."""
        t = C["tema"]
        W_ = ancho_op * len(opciones) + 8
        if t == "tactil":
            self.pieza(x, y, W_, h + 8, 12, C["hundido"], interior=True, tags=tags)
        elif t == "instrumento":
            self.pieza(x + 4, y + 4 + h - 2, W_ - 8, 2, 1, C["line2"], tags=tags)
        else:
            self.pieza(x, y, W_, h + 8, 4, C["panel"], outline=C["line2"], ancho=1, tags=tags)
        clave = ("seg", round(x), round(y), len(opciones))
        antes = self.memoria.get(clave)
        self.memoria[clave] = elegido
        if elegido is not None and 0 <= elegido < len(opciones):
            pild = self.pastilla(x + 4 + elegido * ancho_op, y + 4, ancho_op, h, tags=tags, apagado=apagado)
            if antes is not None and antes != elegido and 0 <= antes < len(opciones) and not apagado:
                dx = (elegido - antes) * ancho_op
                self.move(pild, -dx, 0)
                self.mover_animado(pild, dx, 0, 230, suave, clave=("pildora", clave))
        for i, o in enumerate(opciones):
            ox = x + 4 + i * ancho_op
            on = i == elegido
            col = (self.texto_elegido() if not apagado else C["txt"]) if on else C["txt2"]
            self.tx(ox + ancho_op / 2, y + 4 + h / 2, o, tam, col, "sb" if on else "r", "mm", tags)
            if al_elegir and not on:
                self.zona(tags, ox, y + 4, ox + ancho_op, y + 4 + h, lambda i=i: al_elegir(i),
                          onda=(min(9, h / 2), (255, 255, 255) if C["nombre"] == "oscuro" else (0, 0, 0), 40))

    def ficha(self, x, y, txt, punto=None, tam=12, tags=()):
        """Texto de estado con un punto de color delante (como en las maquetas, sin caja). Devuelve su ancho."""
        w = self.ancho_texto(txt, tam, "sb") + (24 if punto else 8)
        if punto:
            if C["tema"] == "plano":
                self.rr(x + 2, y + 10, 8, 8, 1, fill=punto, tags=tags)
            else:
                self.brillo(x + 1, y + 9, 10, 10, 5, punto, 170, 4, tags=tags)
                self.circ(x + 6, y + 14, 4, fill=punto, tags=tags)
        col = C["valor"] if (not punto and C["tema"] == "plano") else C["txt2"]
        self.tx(x + (18 if punto else 0), y + 14, txt, tam, col, "r", "lm", tags)
        return w

    # ---------------------------------------------------------------- globo de ayuda
    def globo(self, x, y, texto, tags=()):
        """Cajita de ayuda (tag «globo») con su punta en (x, y): encima si cabe, si no debajo; nunca se sale de la
        ventana. Se muestra con zona(..., al_entrar=…, al_salir=quitar_globo)."""
        self.quitar_globo()
        tags = ("globo",) + (tuple(tags) if not isinstance(tags, str) else (tags,))
        w, h = self.ancho_texto(texto, 12, "r") + 28, 34
        ancho = self.winfo_width() if self.winfo_width() > 1 else int(self.cget("width"))
        x0 = min(max(8, x - w / 2), ancho - w - 8)
        y0 = y - h - 8 if y - h - 8 >= 8 else y + 8
        self.rr(x0, y0, w, h, 8, fill=C["card2"], outline=C["line2"], tags=tags)
        self.tx(x0 + 14, y0 + h / 2, texto, 12, C["txt"], "r", "lm", tags)
        self.tag_raise("globo")

    def quitar_globo(self):
        self.delete("globo")

    # ---------------------------------------------------------------- zonas de clic
    def zona(self, tags, x0, y0, x1, y1, al_clic, al_entrar=None, al_salir=None, arrastrar=None, onda=None,
             hundir=None, al_clic_der=None):
        """arrastrar(x, y, fase) con fase «inicio» / «mueve» / «fin» (sustituye a al_clic).
        onda=(radio_esquinas, color, alfa): al hacer clic nace una onda desde el punto pulsado.
        hundir=tag: lo que lleve ese tag baja 2 px mientras se pulsa.
        al_clic_der(x, y): clic derecho (x, y = dónde, en coordenadas del dibujo)."""
        tag = {tags} if isinstance(tags, str) else set(tags)
        self.zonas.append([tag, x0, y0, x1, y1, al_clic, al_entrar, al_salir, arrastrar, onda, hundir, al_clic_der])

    def borrar(self, tag):
        """Borra lo dibujado con ese tag y sus zonas de clic."""
        self.delete(tag)
        if self._sobre and tag in self._sobre[0]:
            self._sobre = None
            self.configure(cursor="")
        self.zonas = [z for z in self.zonas if tag not in z[0]]

    def _buscar(self, x, y):
        for z in reversed(self.zonas):          # la última dibujada queda encima
            if self.modal and self.modal not in z[0]:
                continue
            if z[1] <= x < z[3] and z[2] <= y < z[4]:
                return z
        return None

    def _cambiar_sobre(self, z):
        if z is self._sobre:
            return
        if self._sobre and self._sobre[7]:
            self._sobre[7]()
        self._sobre = z
        if z and z[6]:
            z[6]()
        self.configure(cursor="hand2" if z else "")

    def _mover(self, e):
        self._cambiar_sobre(self._buscar(*self._xy(e)))

    def _clic(self, e):
        ex, ey = self._xy(e)
        z = self._buscar(ex, ey)
        if z and len(z) > 10 and z[10] and (z[5] or z[8]) and ANIMAR:     # la pieza se hunde 2 px
            self.move(z[10], 0, 2)
            self._hundida = z[10]
        if z and z[9] and (z[5] or z[8]):          # primero la onda (respuesta inmediata), luego la acción
            r, col, alfa = z[9]
            self.onda(z[1], z[2], z[3] - z[1], z[4] - z[2], r, ex, ey, col, alfa)
            self.update_idletasks()
        if z and z[8]:
            self._arrastre = z[8]
            z[8](ex, ey, "inicio")
        elif z and z[5]:
            z[5]()

    def _clic_der(self, e):
        ex, ey = self._xy(e)
        z = self._buscar(ex, ey)
        if z and len(z) > 11 and z[11]:
            z[11](ex, ey)

    def _mueve_arrastre(self, e):
        if self._arrastre:
            self._arrastre(*self._xy(e), "mueve")

    def _suelta(self, e):
        h = getattr(self, "_hundida", None)
        if h:
            self._hundida = None
            try:
                self.move(h, 0, -2)              # vuelve a subir (si la pantalla se rehízo, ya no existe: no pasa nada)
            except tk.TclError:
                pass
        if self._arrastre:
            f, self._arrastre = self._arrastre, None
            f(*self._xy(e), "fin")

    # ---------------------------------------------------------------- deslizador
    def deslizador(self, x, y, w, frac, etiqueta, valor, tags, apagado=False, al_mover=None, al_bloqueado=None):
        """Etiqueta y valor arriba, barra debajo. al_mover(frac 0..1, fin) mientras se arrastra."""
        tags = (tags, "suelto") if isinstance(tags, str) else (*tags, "suelto")     # se mueve: fuera del fondo quieto
        t = C["tema"]
        self.tx(x, y, etiqueta, 13, C["txt3"] if apagado else C["txt2"], tags=tags)
        self.tx(x + w, y, valor, 13, C["txt3"] if apagado else C["valor"], "sb", "ra", tags=tags)
        ty = y + 30
        frac = max(0.0, min(1.0, frac))
        bx = x + w * frac
        if t == "tactil":
            self.pieza(x, ty - 4, w, 8, 4, C["hundido"], interior=True, tags=tags)
            if frac > 0.01:
                col = (C["line2"], C["line2"]) if apagado else (C["acc"], mezcla(C["acc"], "#ffffff", 0.25))
                self.pieza(x, ty - 4, max(8, w * frac), 8, 4, col, tags=tags)
        else:
            self.rr(x, ty - 1, w, 2, 1, fill=C["line2"] if t == "instrumento" else C["line"], tags=tags)
            n = 10 if t == "instrumento" else 4
            for i in range(n + 1):
                mx = x + w * i / n
                self.ln([(mx, ty + 5), (mx, ty + (9 if t == "instrumento" else 10))] if t == "instrumento"
                        else [(mx, ty - 5), (mx, ty + 5)], C["line2"], 1, tags=tags)
            if frac > 0.01:
                self.rr(x, ty - 1, max(2, w * frac), 2, 1, fill=C["line2"] if apagado else C["acc"], tags=tags)
        clave = ("desl", round(x), round(y))
        cogido = self.memoria.get("desl_cogido") == clave
        if not apagado:          # halo alrededor de la bolita mientras la arrastras o pasas por encima
            halo = self.circ(bx, ty, 15, fill=rgba(C["acc"], 60), tags=tags)
            if not cogido:
                self.itemconfigure(halo, state="hidden")
        if t == "tactil":
            col = (C["txt3"], C["txt3"]) if apagado else ("#ffffff", "#d9dbe4" if C["nombre"] == "oscuro" else "#eceef3")
            self.pieza(bx - 11, ty - 11, 22, 22, 11, col, canto=(C["canto_pri"] if C["nombre"] == "oscuro"
                                                                  else "#b3b7c4", 2), tags=tags)
        elif t == "instrumento":
            self.pieza(bx - 4, ty - 10, 8, 20, 3, C["txt3"] if apagado else "#ffffff",
                       outline=None if apagado else C["acc"], ancho=1.5, tags=tags)
        else:
            self.poner(self.foto(("rombo", C["acc"] if not apagado else C["txt3"]),
                                 lambda: _rombo(C["txt3"] if apagado else C["acc"])), bx - 9, ty - 9, tags)
        if apagado:
            if al_bloqueado:
                self.zona(tags, x - 10, ty - 14, x + w + 10, ty + 14, al_bloqueado)
            return
        if al_mover:
            def arr(px, py, fase):
                self.memoria["desl_cogido"] = None if fase == "fin" else clave
                al_mover(max(0.0, min(1.0, (px - x) / w)), fase == "fin")
            self.zona(tags, x - 10, ty - 14, x + w + 10, ty + 14, None,
                      lambda: self.itemconfigure(halo, state="normal"),
                      lambda: self.itemconfigure(halo, state="hidden") if not cogido else None, arrastrar=arr)


def _estirar(im, w, h):
    """La misma pieza más grande: las esquinas tal cual y la fila / columna del centro repetida. Sale idéntica a
    fabricarla entera y cuesta mucho menos (un panel entero a 3× eran hasta 170 ms)."""
    medida, w, h = (w, h), zoom.px(w), zoom.px(h)
    for horizontal, falta in ((True, w - im.width), (False, h - im.height)):
        if falta <= 0:
            continue
        a, b = im.size
        c = (a if horizontal else b) // 2
        if horizontal:
            fuera = Image.new(im.mode, (a + falta, b))
            fuera.paste(im.crop((0, 0, c, b)), (0, 0))
            fuera.paste(im.crop((c, 0, c + 1, b)).resize((falta, b), Image.NEAREST), (c, 0))
            fuera.paste(im.crop((c, 0, a, b)), (c + falta, 0))
        else:
            fuera = Image.new(im.mode, (a, b + falta))
            fuera.paste(im.crop((0, 0, a, c)), (0, 0))
            fuera.paste(im.crop((0, c, a, c + 1)).resize((a, falta), Image.NEAREST), (0, c))
            fuera.paste(im.crop((0, c, a, b)), (0, c + falta))
        im = fuera
    im.medida = medida
    return im


def _aro(d, color, ancho):
    """Aro grande sin relleno: solo la transparencia, en gris (los de Palancas cambian al arrastrar)."""
    m = Image.new("L", (d * SS, d * SS), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d * SS - 1, d * SS - 1], outline=255, width=int(round(ancho * SS)))
    r, g, b, a = _col(color)
    m = m.reduce(SS) if zoom.K == 1 else zoom.final(m, (d, d))
    im = Image.new("RGBA", m.size, (r, g, b, 0))
    im.putalpha(m if a == 255 else m.point(lambda v: v * a // 255))
    im.medida = (d, d)
    return im


def _rombo(color):
    """Bolita del deslizador del Plano técnico: un rombo de 12 px (18 con margen)."""
    k = SS
    im = Image.new("RGBA", (18 * k, 18 * k), (0, 0, 0, 0))
    ImageDraw.Draw(im).polygon([(9 * k, 2 * k), (16 * k, 9 * k), (9 * k, 16 * k), (2 * k, 9 * k)], fill=rgba(color))
    return zoom.final(im, (18, 18))


def _degradado(w, h, arriba, abajo):
    g = Image.linear_gradient("L").resize((max(1, w), max(1, h)))
    return Image.composite(Image.new("RGBA", (w, h), rgba(abajo)), Image.new("RGBA", (w, h), rgba(arriba)), g)


def _hacer_pieza(w, h, r, cuerpo, outline, ancho, canto, sombra, interior, brillo_sup, marcas, p):
    """Imagen de una pieza (con margen p alrededor para la sombra)."""
    corta = 2 * (math.ceil(r) + 32)                       # bordes con su sombra; el centro se estira (sale igual)
    if w > corta + 8:
        im = _hacer_pieza(corta, h, r, cuerpo, outline, ancho, canto, sombra, interior, brillo_sup, marcas, p)
        return _estirar(im, w + 2 * p, h + 2 * p)
    k = SS
    W_, H_ = w + 2 * p, h + 2 * p
    im = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    if sombra:                                            # sombra suave debajo (a tamaño normal: el desenfoque cuesta)
        s = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        ImageDraw.Draw(s).rounded_rectangle([p + 2, p + 5, p + w - 2, p + h + 3], r,
                                            fill=tuple(C["sombra"]) + (C["sombra_a"],))
        im.alpha_composite(s.filter(ImageFilter.GaussianBlur(6)))
    big = Image.new("RGBA", (W_ * k, H_ * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    caja = [p * k, p * k, (p + w) * k - 1, (p + h) * k - 1]
    if canto:                                             # canto: la misma forma, un poco más abajo
        d.rounded_rectangle([caja[0], caja[1] + canto[1] * k, caja[2], caja[3] + canto[1] * k], r * k,
                            fill=rgba(canto[0]))
    mascara = Image.new("L", big.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle(caja, r * k, fill=255)
    if cuerpo is not None:
        if isinstance(cuerpo, tuple):
            capa = Image.new("RGBA", big.size, (0, 0, 0, 0))
            capa.paste(_degradado(w * k, h * k, cuerpo[0], cuerpo[1]), (p * k, p * k))
        else:
            capa = Image.new("RGBA", big.size, rgba(cuerpo))
        big.paste(capa, (0, 0), mascara)
    if interior:                                          # sombra por dentro: oscura arriba, se aclara hacia abajo
        som = Image.new("RGBA", big.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(som)
        a_max = 150 if C["nombre"] == "oscuro" else 70
        col = tuple(C.get("sombra", (0, 0, 0)))
        prof = min(7, h / 2) * k
        for i in range(int(prof)):
            a = int(a_max * (1 - i / prof) ** 2)
            sd.line([(caja[0], caja[1] + i), (caja[2], caja[1] + i)], fill=col + (a,))
        som.putalpha(Image.composite(som.getchannel("A"), Image.new("L", big.size, 0), mascara))
        big.alpha_composite(som)
        # línea de luz por debajo del borde (la pieza parece metida en la superficie)
        luz = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(luz).rounded_rectangle([caja[0], caja[1] + k, caja[2], caja[3] + k], r * k,
                                              outline=(255, 255, 255, 14 if C["nombre"] == "oscuro" else 200),
                                              width=k)
        luz.putalpha(Image.composite(Image.new("L", big.size, 0), luz.getchannel("A"), mascara))
        big = Image.alpha_composite(luz, big)
    if brillo_sup:                                        # línea de luz arriba (borde de plástico)
        luz = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(luz).rounded_rectangle(caja, r * k, outline=(255, 255, 255, 20 if C["nombre"] == "oscuro"
                                                                     else 255), width=k)
        corte = Image.new("L", big.size, 0)
        ImageDraw.Draw(corte).rectangle([0, 0, big.width, caja[1] + max(2, r) * k * 0.9], fill=255)
        luz.putalpha(Image.composite(luz.getchannel("A"), Image.new("L", big.size, 0), corte))
        big.alpha_composite(luz)
    if outline:
        ImageDraw.Draw(big).rounded_rectangle(caja, r * k, outline=_col(outline), width=max(1, round(ancho * k)))
    if marcas:                                            # esquina marcada del Plano técnico
        col = rgba(C["acc_borde"] if C["nombre"] == "claro" else C["acc"])
        d2 = ImageDraw.Draw(big)
        d2.rectangle([caja[0], caja[1], caja[0] + 10 * k, caja[1] + 2 * k - 1], fill=col)
        d2.rectangle([caja[0], caja[1], caja[0] + 2 * k - 1, caja[1] + 10 * k], fill=col)
    if zoom.K != 1:
        im = im.resize((zoom.px(W_), zoom.px(H_)), Image.BICUBIC)
    im.alpha_composite(big.resize(im.size, Image.LANCZOS))
    im.medida = (W_, H_)
    return im


def _dibuja_icono(d, nombre, x, y, color):
    """Iconos lineales sencillos de 20 px (los de la maqueta), dibujados a escala SS."""
    S = SS
    a = int(1.8 * S)

    def circ(cx, cy, r, fill=None, outline=None):
        d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=fill, outline=outline,
                  width=a if outline else 0)

    def rr(x0, y0, w, h, r):
        d.rounded_rectangle([x0 * S, y0 * S, (x0 + w) * S, (y0 + h) * S], r * S, outline=color, width=a)

    def ln(pts):
        d.line([(px * S, py * S) for px, py in pts], fill=color, width=a, joint="curve")

    if nombre == "drivers":                             # flecha que baja a una bandeja (instalar)
        ln([(x, y - 9), (x, y + 2)])
        ln([(x - 4.5, y - 2.5), (x, y + 2), (x + 4.5, y - 2.5)])
        ln([(x - 8.5, y + 1), (x - 8.5, y + 8), (x + 8.5, y + 8), (x + 8.5, y + 1)])
    elif nombre == "botones":
        for dx, dy in ((0, -6), (-6, 0), (6, 0), (0, 6)):
            circ(x + dx, y + dy, 3.2, outline=color)
    elif nombre == "palancas":
        circ(x, y, 9, outline=color)
        circ(x, y, 4, fill=color)
    elif nombre == "gatillos":
        rr(x - 8, y - 9, 16, 18, 6)
        ln([(x - 8, y - 1), (x + 8, y - 1)])
    elif nombre == "vibracion":
        rr(x - 5, y - 9, 10, 18, 3)
        for s in (-1, 1):
            ln([(x + s * 9, y - 5), (x + s * 11, y - 2), (x + s * 9, y + 1), (x + s * 11, y + 4)])
    elif nombre == "macros":
        d.polygon([((x - 6) * S, (y - 8) * S), ((x + 8) * S, y * S), ((x - 6) * S, (y + 8) * S)], outline=color,
                  width=a)
    elif nombre == "shift":
        rr(x - 9, y - 4, 12, 12, 3)
        rr(x - 3, y - 9, 12, 12, 3)
    elif nombre == "raton":
        rr(x - 6, y - 9, 12, 18, 6)
        ln([(x, y - 9), (x, y - 3)])
    elif nombre == "como_teclado":
        rr(x - 10, y - 3, 20, 11, 3)
        ln([(x - 4, y + 3), (x + 4, y + 3)])
        ln([(x, y - 10), (x, y - 5)])
        ln([(x - 3, y - 7), (x, y - 4), (x + 3, y - 7)])
    elif nombre == "teclado":
        rr(x - 10, y - 7, 20, 14, 3)
        for i in range(3):
            circ(x - 5 + i * 5, y - 2, 1.2, fill=color)
        ln([(x - 5, y + 3), (x + 5, y + 3)])
    elif nombre == "prueba":
        circ(x, y, 9, outline=color)
        ln([(x - 4, y), (x - 1, y + 3), (x + 5, y - 4)])
    elif nombre == "luna":
        circ(x, y, 7, fill=color)
        d.ellipse([(x - 3) * S, (y - 11) * S, (x + 9) * S, (y + 1) * S], fill=(0, 0, 0, 0))
    elif nombre == "sol":
        circ(x, y, 4.5, fill=color)
        for i in range(8):
            t = i * math.pi / 4
            ln([(x + math.cos(t) * 7.5, y + math.sin(t) * 7.5), (x + math.cos(t) * 10, y + math.sin(t) * 10)])
    elif nombre == "calibracion":                       # diana: círculo, 4 marcas y punto en el centro
        circ(x, y, 7.5, outline=color)
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            ln([(x + dx * 7.5, y + dy * 7.5), (x + dx * 10.5, y + dy * 10.5)])
        circ(x, y, 2.2, fill=color)
    elif nombre == "ajustes":                           # rueda dentada
        for i in range(8):
            t = i * math.pi / 4
            ln([(x + math.cos(t) * 6.5, y + math.sin(t) * 6.5), (x + math.cos(t) * 9.5, y + math.sin(t) * 9.5)])
        circ(x, y, 6.5, outline=color)
        circ(x, y, 2.6, outline=color)
    elif nombre in ("completa", "ventana"):           # 4 esquinas hacia fuera (ampliar) o hacia dentro (reducir)
        for sx in (-1, 1):
            for sy in (-1, 1):
                if nombre == "completa":
                    cx_, cy_ = x + sx * 8, y + sy * 7
                else:
                    cx_, cy_ = x + sx * 3, y + sy * 2.5
                ln([(cx_ - sx * 4.5 if nombre == "completa" else cx_ + sx * 4.5, cy_), (cx_, cy_),
                    (cx_, cy_ - sy * 4 if nombre == "completa" else cy_ + sy * 4)])
    elif nombre == "papelera":
        ln([(x - 7, y - 5), (x + 7, y - 5)])
        ln([(x - 2.5, y - 5), (x - 2.5, y - 8), (x + 2.5, y - 8), (x + 2.5, y - 5)])
        ln([(x - 5, y - 5), (x - 4.2, y + 8), (x + 4.2, y + 8), (x + 5, y - 5)])
        ln([(x - 1.7, y - 1.5), (x - 1.7, y + 4.5)])
        ln([(x + 1.7, y - 1.5), (x + 1.7, y + 4.5)])
    elif nombre == "movimiento":                        # dos órbitas cruzadas y un punto
        for rx, ry in ((9.5, 4.2), (4.2, 9.5)):
            d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], outline=color, width=a)
        circ(x, y, 2, fill=color)
    elif nombre == "tactil":                            # panel con un dedo
        rr(x - 9, y - 7.5, 18, 12, 3)
        circ(x + 2, y - 1.5, 2.1, fill=color)
        ln([(x - 3.5, y + 8), (x + 3.5, y + 8)])
    elif nombre == "flecha_abajo":
        d.polygon([((x - 5) * S, (y - 3) * S), ((x + 5) * S, (y - 3) * S), (x * S, (y + 3) * S)], fill=color)
    elif nombre == "mas":
        ln([(x - 6, y), (x + 6, y)])
        ln([(x, y - 6), (x, y + 6)])
