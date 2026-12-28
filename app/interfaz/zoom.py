"""La aplicación al tamaño de cualquier pantalla y de cualquier ventana.

Está dibujada para una ventana de 1340×688. En vez de cambiar cada pantalla de la aplicación, se traduce en la frontera con Tk:
el programa sigue usando sus medidas y aquí se convierten en píxeles (al dibujar) y al revés (al preguntar dónde está algo o
dónde se ha pulsado). Los textos salen nítidos, con su letra al tamaño nuevo; los dibujos se fabrican ya a ese tamaño (final()).

K cambia con la ventana: lo que quepa. Al maximizar en Full HD, 1.43; en una ventana pequeña, menos de 1. La ventana
avisa con cambiar() y se redibuja. Con K = 1 todo pasa tal cual.
BASE: el zoom puesto en Windows, limitado a lo que cabe: para lo que sale antes que la ventana (tarjeta de carga) y para el
tamaño de la ventana al restaurarla.
Lo que trabaja con píxeles de verdad (fotos de la pantalla) usa real_winfo_…, px(), colocar() y foto_real().

activar()       calcula BASE y engancha Tk (una vez, después de SetProcessDpiAwareness y antes de crear ventanas)
CONTROL_D10_ZOOM=1.25  fuerza un zoom y ya no cambia (para probar)
"""
import ctypes
import math
import os
import re
import tkinter as tk
import tkinter.font as tkfont

ANCHO, ALTO = 1340, 688                  # = tema.W, tema.H
K = BASE = 1.0
MINIMO, MAXIMO = 0.5, 2.0                 # hecha y probada hasta Full HD (1.43); más allá crece hasta el doble y queda centrada
_hecho = _fijo = False

_NOMBRES = ("width", "height", "reqwidth", "reqheight", "rootx", "rooty", "x", "y", "screenwidth", "screenheight", "pointerx",
            "pointery", "pointerxy")
for _n in _NOMBRES:                                      # los de Tk, en píxeles, siempre a mano
    if not hasattr(tk.Misc, "real_winfo_" + _n):
        setattr(tk.Misc, "real_winfo_" + _n, getattr(tk.Misc, "winfo_" + _n))
if not hasattr(tk.Wm, "real_geometry"):
    tk.Wm.real_geometry, tk.Wm.real_minsize = tk.Wm.wm_geometry, tk.Wm.wm_minsize


# ------------------------------------------------------------------ cuánto
def de_windows():
    """El zoom puesto en Windows (1.0 = 100 %)."""
    try:
        return (ctypes.windll.user32.GetDpiForSystem() or 96) / 96
    except Exception:
        return 1.0


def calcular(zoom, zona, barra, ancho=ANCHO, alto=ALTO):
    """zona: (ancho, alto) libres de la pantalla, sin la barra de tareas; barra: alto de la barra de título."""
    k = min(zoom, zona[0] / ancho, (zona[1] - barra) / alto)
    return max(MINIMO, math.floor(k * 100 + 1e-6) / 100)


def para(ancho, alto):
    """El zoom con el que la aplicación llena una ventana de ese tamaño (en píxeles)."""
    k = min((ancho + 1) / ANCHO, (alto + 1) / ALTO)             # (+1: el píxel que se pierde al redondear)
    if 1 <= k < 1.06:                                           # casi justa: mejor sin estirar nada
        return 1.0
    return min(MAXIMO, max(MINIMO, math.floor(k * 100 + 1e-6) / 100))


def cambiar(k):
    """Pone otro zoom. → ¿cambió? (entonces hay que tirar lo ya dibujado y redibujar: Ventana._otro_zoom)"""
    global K
    if _fijo or not _hecho or k == K:
        return False
    K = k
    return True


def _este():
    r = (ctypes.c_long * 4)()
    u = ctypes.windll.user32
    if not u.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):          # SPI_GETWORKAREA
        return 1.0
    return calcular(de_windows(), (r[2] - r[0], r[3] - r[1]), u.GetSystemMetrics(4))      # SM_CYCAPTION


def px(v):
    """Medida de la aplicación → píxeles."""
    return round(v * K)


def logico(v):
    """Píxeles → medida de la aplicación."""
    v = round(v / K, 3)
    return int(v) if v == int(v) else v


def px_base(v):
    return round(v * BASE)


# ------------------------------------------------------------------ dibujos
# Una imagen puede llevar: .medida = lo que mide para la aplicación (la imagen ya está en píxeles); .grande = la misma con más
# detalle, para sacar de ella la definitiva.
def final(im, medida, como=None):
    """Reduce un dibujo hecho en grande a su tamaño definitivo. Solo para lo que va directo a una foto de Tk."""
    from PIL import Image
    if K == 1:
        return im.resize(medida, Image.LANCZOS if como is None else como)
    im = im.resize((max(1, px(medida[0])), max(1, px(medida[1]))), Image.LANCZOS if como is None else como)
    im.medida = tuple(medida)
    return im


def de(im):
    """La versión con más detalle de un dibujo, o él mismo."""
    return im if K == 1 else getattr(im, "grande", im)


def ancho(im):
    """Cuánto mide de ancho para la aplicación."""
    return getattr(im, "medida", im.size)[0]


# ------------------------------------------------------------------ para lo que trabaja en píxeles
def colocar(pieza, w, h):
    """Pone la pieza en la esquina de su ventanita, con ese tamaño en píxeles."""
    pieza.tk.call("place", "configure", pieza._w, "-x", 0, "-y", 0, "-width", w, "-height", h)


def foto_real(im):
    """La imagen tal cual, en píxeles."""
    from PIL import ImageTk
    return getattr(ImageTk, "_FotoDeSiempre", ImageTk.PhotoImage)(im)


# ------------------------------------------------------------------ enganchar Tk
def _letra(f):
    """("Segoe UI", -13, …) → con su tamaño en píxeles. Hacia abajo si va justo: un texto nunca crece más que su hueco."""
    if K != 1 and isinstance(f, (tuple, list)) and len(f) > 1 and isinstance(f[1], int) and f[1] < 0:
        return (f[0], -max(7, int(-f[1] * K + 0.3)), *f[2:])
    return f


def _numeros(args):
    return args if K == 1 else tuple(a * K if isinstance(a, (int, float)) else a for a in args)


def _enganchar():
    m, c = tk.Misc, tk.Canvas

    opciones = m._options

    def _options(self, cnf, kw=None):
        if K == 1:
            return opciones(self, cnf, kw)
        cnf = tk._cnfmerge((cnf, kw)) if kw else tk._cnfmerge(cnf)
        lienzo = isinstance(self, tk.Canvas)
        if cnf and (lienzo or "font" in cnf):
            cnf = dict(cnf)
            for k, v in cnf.items():
                if k == "font":
                    cnf[k] = _letra(v)
                elif lienzo and k in ("width", "height") and isinstance(v, (int, float)):
                    cnf[k] = v * K if k == "width" and v < 8 else px(v)          # (líneas finas: sin redondear)
                elif lienzo and k == "scrollregion" and v:
                    cnf[k] = tuple(px(x) for x in v)
        return opciones(self, cnf)
    m._options = _options

    # --- lienzo: coordenadas
    crear = c._create

    def _create(self, tipo, args, kw):
        if K == 1:
            return crear(self, tipo, args, kw)
        args = tk._flatten(args)
        return crear(self, tipo, _numeros(args[:-1]) + (args[-1] if isinstance(args[-1], dict) else _numeros(args[-1:])[0],), kw)
    c._create = _create

    coords, mover, caja, encima = c.coords, c.move, c.bbox, c.find_overlapping

    def _coords(self, *args):
        if K == 1:
            return coords(self, *args)
        args = tk._flatten(args)
        if len(args) > 1:
            return coords(self, args[0], *_numeros(args[1:]))
        return [round(v / K, 4) for v in coords(self, *args)]

    def _bbox(self, *args):
        b = caja(self, *args)
        if K == 1:
            return b
        return b and (math.floor(b[0] / K), math.floor(b[1] / K), math.ceil(b[2] / K), math.ceil(b[3] / K))
    c.coords, c.bbox = _coords, _bbox
    c.move = lambda self, *a: mover(self, a[0], *_numeros(a[1:]))
    c.find_overlapping = lambda self, *a: encima(self, *_numeros(a))

    # --- dónde está y cuánto mide todo
    def tamano(nombre):
        de_tk = getattr(m, "real_winfo_" + nombre)
        return lambda self: math.ceil(de_tk(self) / K - 1e-6)

    def sitio(nombre):
        de_tk = getattr(m, "real_winfo_" + nombre)
        return lambda self: logico(de_tk(self))
    for n in _NOMBRES[:4] + ("screenwidth", "screenheight"):
        setattr(m, "winfo_" + n, tamano(n))
    for n in ("rootx", "rooty", "x", "y", "pointerx", "pointery"):
        setattr(m, "winfo_" + n, sitio(n))
    m.winfo_pointerxy = lambda self: tuple(logico(v) for v in m.real_winfo_pointerxy(self))

    num = r"-?\d+(?:\.\d+)?"
    patron = re.compile(rf"(?:({num})x({num}))?(?:\+({num})\+({num}))?")

    def geometria(self, nueva=None):
        if K == 1:
            return tk.Wm.real_geometry(self, nueva)
        if nueva is None:
            s = tk.Wm.real_geometry(self)
            g = re.fullmatch(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", s)
            return s if not g else "{}x{}+{}+{}".format(*(round(int(v) / K) for v in g.groups()))
        g = patron.fullmatch(nueva)
        if not g or not nueva:
            return tk.Wm.real_geometry(self, nueva)
        w, h, x, y = (None if v is None else px(float(v)) for v in g.groups())
        return tk.Wm.real_geometry(self, (f"{w}x{h}" if w is not None else "") + (f"+{x}+{y}" if x is not None else ""))
    tk.Wm.geometry = tk.Wm.wm_geometry = geometria
    minimo = tk.Wm.wm_minsize
    tk.Wm.minsize = tk.Wm.wm_minsize = lambda self, w=None, h=None: minimo(self, *(None if v is None else px(v) for v in (w, h)))
    menu = tk.Menu.tk_popup
    tk.Menu.tk_popup = lambda self, x, y, entry="": menu(self, px(x), px(y), entry)

    # --- ratón
    traducir = m._substitute

    def _substitute(self, *args):
        r = traducir(self, *args)
        if K != 1 and len(r) == 1 and isinstance(r[0], tk.Event):
            e = r[0]
            for n in ("x", "y", "x_root", "y_root", "width", "height"):
                v = getattr(e, n, None)
                if isinstance(v, int):
                    setattr(e, n, round(v / K))
        return r
    m._substitute = _substitute
    simular = m.event_generate
    m.event_generate = lambda self, sec, **kw: simular(
        self, sec, **{n: px(v) if n in ("x", "y", "rootx", "rooty") and isinstance(v, (int, float)) else v for n, v in kw.items()})

    # --- letras
    letra, medir, metrica = tkfont.Font.__init__, tkfont.Font.measure, tkfont.Font.metrics

    def _init(self, root=None, font=None, name=None, exists=False, **op):
        letra(self, root, _letra(font), name, exists, **op)

    def _metrics(self, *op, **kw):
        r = metrica(self, *op, **kw)
        return {n: v if n == "fixed" else round(v / K) for n, v in r.items()} if isinstance(r, dict) else r if op[0] == "fixed" else round(r / K)
    tkfont.Font.__init__ = _init
    tkfont.Font.measure = lambda self, texto, displayof=None: math.ceil(medir(self, texto, displayof) / K - 1e-6)
    tkfont.Font.metrics = _metrics


def enganchar_imagenes():
    """Las fotos de la aplicación, al tamaño de verdad. Lo llama pinta.py (la tarjeta de carga aún no tiene PIL)."""
    if not _hecho:
        return
    from PIL import Image, ImageTk
    if hasattr(ImageTk, "_FotoDeSiempre"):
        return
    base = ImageTk._FotoDeSiempre = ImageTk.PhotoImage

    class Foto(base):
        def __init__(self, image=None, size=None, **kw):
            if isinstance(image, Image.Image) and (K != 1 or hasattr(image, "medida")):
                w, h = self._logico = getattr(image, "medida", image.size)
                if not hasattr(image, "medida"):
                    image = de(image)
                if image.size != (w, h) or K != 1:
                    destino = (max(1, px(w)), max(1, px(h)))
                    image = image if image.size == destino else image.resize(destino, Image.LANCZOS)
            super().__init__(image, size, **kw)

        def width(self):
            return self._logico[0] if hasattr(self, "_logico") else super().width()

        def height(self):
            return self._logico[1] if hasattr(self, "_logico") else super().height()
    ImageTk.PhotoImage = Foto


def activar():
    global K, BASE, _hecho, _fijo
    if _hecho:
        return K
    _hecho = True
    try:
        puesto = float(os.environ.get("CONTROL_D10_ZOOM") or 0)
        _fijo = bool(puesto)
        K = BASE = puesto or _este()
    except Exception:
        K = BASE = 1.0
    _enganchar()
    return K


if os.environ.get("CONTROL_D10_ZOOM"):
    activar()
