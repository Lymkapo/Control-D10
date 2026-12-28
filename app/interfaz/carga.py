"""Tarjeta de carga al abrir la app.

Una tarjeta pequeña y oscura, centrada sobre el escritorio, con el logo y 3 pasos:
    ✓ Ajustes y perfil «X»   ●  Conectando con el mando…   ○  Dibujando la pantalla
y una barra que avanza. Sale en cuanto existe Tk (antes de cargar PIL y las pantallas), y se quita cuando la ventana
de la app ya está maximizada, dibujada entera y con la barra de Windows del color del tema (sin ningún blanco).

Uso (ventana.py):  carga.empezar(sys.argv)  →  carga.paso(1)  →  carga.paso(2)  →  carga.cerrar()
Si no hay tarjeta (capturas, o la app ya está abierta) todas las funciones no hacen nada.

Las piezas con bordes suaves (logo, marcas y barra) son PNG guardados en cache_carga/ (uno por tema y modo), hechos con
PIL cuando la app ya está abierta (preparar_imagenes). Así la tarjeta no necesita PIL; si faltan, se dibuja con formas
simples de Tk (solo la primera vez).
"""
import ctypes
import json
import os
import sys
import tkinter as tk

import idioma
import rutas
import tema
import zoom
from tema import C, F

AQUI = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(rutas.DATOS, "config_nueva.json")     # = migrar.NUEVO
CACHE = os.path.join(rutas.CACHE, "cache_carga")
MUTEX = "ControlD10_app"            # = enchufe_real.MUTEX (si ya hay una copia abierta, no se enseña la tarjeta)

TW, TH = 440, 258                   # tamaño de la tarjeta
BARRA_W = TW - 56
AVANCE = (0.12, 0.42, 0.78, 1.0)    # cuánto se llena la barra en cada paso
TAM_MARCA = 18
TAM_LOGO = 58

ROOT = None                         # la ventana de Tk (escondida) que luego usa la app
_tarjeta = None


def _ui_guardada():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg.get("ui", {}), cfg.get("perfil", "")
    except Exception:
        return {}, ""


def _leer_tema(ui):
    """(tema, modo) guardados (igual que ventana.leer_tema)."""
    t, m = ui.get("tema", "tactil"), ui.get("modo")
    if t in ("oscuro", "claro"):
        t, m = "tactil", t
    if t not in tema.TEMAS:
        t = "tactil"
    return t, (m if m in ("oscuro", "claro") else "oscuro")


def _otra_copia():
    """True si la app ya está abierta (solo mira el cerrojo, no se queda con él: eso lo hace enchufe_real)."""
    try:
        k = ctypes.windll.kernel32
        k.OpenMutexW.restype = ctypes.c_void_p
        h = k.OpenMutexW(0x00100000, False, MUTEX)       # SYNCHRONIZE
        if h:
            k.CloseHandle(ctypes.c_void_p(h))
            return True
    except Exception:
        pass
    return False


def _zona_trabajo():
    """Escritorio sin la barra de tareas (x0, y0, x1, y1)."""
    try:
        r = (ctypes.c_long * 4)()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):     # SPI_GETWORKAREA
            return tuple(zoom.logico(v) for v in r)
    except Exception:
        pass
    return None


def _cref(color):
    r, g, b = tema.rgba(color)[:3]
    return r | (g << 8) | (b << 16)


def _clave():
    return f"{C['tema']}_{C['nombre']}" + (f"_{zoom.BASE:.2f}" if zoom.BASE != 1 else "")


def _ruta(nombre):
    return os.path.join(CACHE, f"{_clave()}_{nombre}.png")


def _relieve():
    return C.get("alto1", C["card"]), C.get("alto2", C["panel"])


def _radio(r):
    f = tema.FORMAS.get(C["tema"], {})
    return min(r * f.get("k_radio", 1.0), f.get("r_max", 99))


# ================================================================================ imágenes (con PIL, app ya abierta)
def preparar_imagenes(forzar=False):
    """Deja en cache_carga/ las piezas de la tarjeta del tema actual (si faltan). Se llama con la app ya abierta."""
    nombres = ["logo", "hecho", "ahora", "pend", "pista"] + [f"barra{i}" for i in range(len(AVANCE))]
    if not forzar and all(os.path.exists(_ruta(n)) for n in nombres):
        return
    from PIL import Image, ImageDraw
    import logo
    os.makedirs(CACHE, exist_ok=True)
    k = 4                                                   # se dibuja 4 veces más grande y se reduce (bordes suaves)

    def rgba(c, a=255):
        return tema.rgba(c, a)

    def guardar(im, nombre, w, h):
        im.resize((zoom.px_base(w), zoom.px_base(h)), Image.LANCZOS).save(_ruta(nombre))

    # logo: cuadro en relieve con el logo de la app
    s = TAM_LOGO * k
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a1, a2 = _relieve()
    r = int(_radio(15) * k)
    d.rounded_rectangle((0, 0, s - 1, s - 1), r, fill=rgba(C.get("canto", C["line"])))
    grad = Image.new("RGBA", (s, s - 2 * k))
    g1, g2 = rgba(a1), rgba(a2)
    gd = ImageDraw.Draw(grad)
    for y in range(s - 2 * k):
        t = y / max(1, s - 2 * k - 1)
        gd.line([(0, y), (s, y)], fill=tuple(int(g1[i] + (g2[i] - g1[i]) * t) for i in range(4)))
    masc = Image.new("L", (s, s - 2 * k), 0)
    ImageDraw.Draw(masc).rounded_rectangle((0, 0, s - 1, s - 2 * k - 1), r, fill=255)
    im.paste(grad, (0, 0), masc)
    lw, lh = 36 * k, 26 * k
    dib = logo.marca(lw, lh, rgba(C["acc2"]))
    im.alpha_composite(dib, ((s - lw) // 2, (s - lh) // 2))
    guardar(im, "logo", TAM_LOGO, TAM_LOGO)

    # marcas de los pasos
    s = TAM_MARCA * k
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, s - 1, s - 1), fill=rgba(C["ok"], 40))
    d.line([(s * 0.28, s * 0.52), (s * 0.44, s * 0.68), (s * 0.73, s * 0.34)], fill=rgba(C["ok"]), width=int(2 * k),
           joint="curve")
    guardar(im, "hecho", TAM_MARCA, TAM_MARCA)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    g = int(2.5 * k)
    d.ellipse((g / 2, g / 2, s - g / 2, s - g / 2), outline=rgba(C["line2"]), width=g)
    d.arc((g / 2, g / 2, s - g / 2, s - g / 2), -90, 30, fill=rgba(C["acc2"]), width=g)
    guardar(im, "ahora", TAM_MARCA, TAM_MARCA)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((k, k, s - k, s - k), outline=rgba(C["line2"]), width=2 * k)
    guardar(im, "pend", TAM_MARCA, TAM_MARCA)

    # barra: pista y relleno de cada paso
    bw, bh = BARRA_W * k, 5 * k
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, bw - 1, bh - 1), bh // 2, fill=rgba(C.get("pozo", C["card2"])))
    guardar(im, "pista", BARRA_W, 5)
    c1, c2 = rgba(C["acc"]), rgba(C["acc2"])
    for i, a in enumerate(AVANCE):
        im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        ancho = max(bh, int(bw * a))
        grad = Image.new("RGBA", (ancho, bh))
        gd = ImageDraw.Draw(grad)
        for x in range(ancho):
            t = x / max(1, ancho - 1)
            gd.line([(x, 0), (x, bh)], fill=tuple(int(c1[j] + (c2[j] - c1[j]) * t) for j in range(4)))
        masc = Image.new("L", (ancho, bh), 0)
        ImageDraw.Draw(masc).rounded_rectangle((0, 0, ancho - 1, bh - 1), bh // 2, fill=255)
        im.paste(grad, (0, 0), masc)
        guardar(im, f"barra{i}", BARRA_W, 5)


# ================================================================================ la tarjeta
class Tarjeta:
    def __init__(self, root, perfil, real):
        self.root = root
        self.fotos = {}
        self.pasos_txt = [
            (f"Ajustes y perfil «{perfil}»" if perfil else "Ajustes y perfil", "Leyendo los ajustes…"),
            ("Mando conectado", "Conectando con el mando…" if real else "Preparando el mando…"),
            ("Pantalla lista", "Dibujando la pantalla…"),
        ]
        t = self.t = tk.Toplevel(root, bg=C["bg"])
        t.withdraw()
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        z = _zona_trabajo() or (0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
        x, y = (z[0] + z[2] - TW) // 2, (z[1] + z[3] - TH) // 2
        t.geometry(f"{TW}x{TH}+{x}+{y}")
        self.cv = tk.Canvas(t, width=TW, height=TH, bg=C["bg"], highlightthickness=0, bd=0)
        self.cv.pack()
        self._dibujar()
        t.update_idletasks()
        self._esquinas()
        t.attributes("-alpha", 0.0)          # se pinta invisible y luego se enseña: nunca se ve el marco vacío
        t.deiconify()
        t.update()
        t.attributes("-alpha", 1.0)
        t.update()

    def _foto(self, nombre):
        if nombre not in self.fotos:
            ruta = _ruta(nombre)
            try:
                self.fotos[nombre] = tk.PhotoImage(file=ruta) if os.path.exists(ruta) else None
            except tk.TclError:
                self.fotos[nombre] = None
        return self.fotos[nombre]

    def _esquinas(self):
        """Windows 11: esquinas redondeadas, borde del color del tema y su sombra (en Windows antiguo, cuadrada)."""
        try:
            hwnd = ctypes.windll.user32.GetParent(self.t.winfo_id()) or self.t.winfo_id()
            dwm = ctypes.windll.dwmapi
            for attr, val in ((33, 2), (34, _cref(C["line2"]))):     # DWMWCP_ROUND, color del borde
                v = ctypes.c_int(val)
                dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
        except Exception:
            pass

    def _dibujar(self):
        cv = self.cv
        # cabecera: logo + nombre
        logo = self._foto("logo")
        if logo:
            cv.create_image(28, 26, image=logo, anchor="nw")
        else:
            a1, _ = _relieve()
            cv.create_rectangle(28, 26, 28 + TAM_LOGO, 26 + TAM_LOGO, fill=a1, outline=C["line"])
            cv.create_oval(28 + 14, 26 + 18, 28 + 44, 26 + 40, fill=C["acc2"], outline="")
        cv.create_text(28 + TAM_LOGO + 16, 26 + 18, text="Control D10", anchor="w", fill=C["txt"], font=F(20, "sb"))
        cv.create_text(28 + TAM_LOGO + 16, 26 + 42, text="Abriendo…", anchor="w", fill=C["txt3"], font=F(13))
        # pasos
        self.marcas, self.textos = [], []
        for i in range(3):
            y = 117 + i * 30
            self.marcas.append(cv.create_image(28 + TAM_MARCA // 2, y, anchor="center"))
            self.textos.append(cv.create_text(28 + TAM_MARCA + 11, y, anchor="w", font=F(14), text=""))
        self.marca_simple = []                              # (sin imágenes: círculos de Tk)
        # barra
        self.by = TH - 22 - 5
        pista = self._foto("pista")
        if pista:
            cv.create_image(28, self.by, image=pista, anchor="nw")
        else:
            cv.create_rectangle(28, self.by, 28 + BARRA_W, self.by + 5, fill=C.get("pozo", C["card2"]), outline="")
        self.relleno = cv.create_image(28, self.by, anchor="nw")
        self.relleno_simple = cv.create_rectangle(28, self.by, 28, self.by + 5, fill=C["acc"], outline="", state="hidden")
        self.poner(0)

    def poner(self, actual):
        cv = self.cv
        for item in self.marca_simple:
            cv.delete(item)
        self.marca_simple = []
        for i, (hecho, ahora) in enumerate(self.pasos_txt):
            estado = "hecho" if i < actual else "ahora" if i == actual else "pend"
            texto = hecho if estado == "hecho" else ahora if estado == "ahora" else ahora.rstrip("…")
            color = C["txt2"] if estado == "hecho" else C["txt"] if estado == "ahora" else C["txt3"]
            cv.itemconfigure(self.textos[i], text=texto, fill=color)
            foto = self._foto(estado)
            if foto:
                cv.itemconfigure(self.marcas[i], image=foto)
            else:
                x, y, r = 28 + TAM_MARCA // 2, 117 + i * 30, TAM_MARCA // 2 - 1
                col = {"hecho": C["ok"], "ahora": C["acc2"], "pend": C["line2"]}[estado]
                self.marca_simple.append(cv.create_oval(x - r, y - r, x + r, y + r, outline=col, width=2))
        n = min(actual, len(AVANCE) - 1)
        barra = self._foto(f"barra{n}")
        if barra:
            cv.itemconfigure(self.relleno, image=barra)
        else:
            cv.coords(self.relleno_simple, 28, self.by, 28 + int(BARRA_W * AVANCE[n]), self.by + 5)
            cv.itemconfigure(self.relleno_simple, state="normal")
        try:
            self.t.update()
        except tk.TclError:
            pass

    def cerrar(self):
        try:
            self.t.destroy()
        except tk.TclError:
            pass


# ================================================================================ lo que usa ventana.py
def empezar(args):
    """Lo antes posible al abrir: crea Tk (escondida) y enseña la tarjeta. Devuelve la raíz o None."""
    global ROOT, _tarjeta
    if "--captura" in args or "--sin-carga" in args:
        return None
    real = "--real" in args
    if real and _otra_copia():                  # la app ya está abierta: ventana.py se encarga (sin tarjeta)
        return None
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    try:                                     # el mismo nombre que su acceso directo: así se puede anclar a la barra de tareas
        import marca
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(marca.ID_WINDOWS)
    except Exception:
        pass
    zoom.activar()
    ui, perfil = _ui_guardada() if real else ({}, "Normal")
    idioma.poner(ui.get("idioma"))
    tema.poner_tema(*_leer_tema(ui))
    ROOT = tk.Tk()
    ROOT.withdraw()
    ROOT.configure(bg=C["bg"])
    tema.ajustar_letras()
    try:
        _tarjeta = Tarjeta(ROOT, perfil, real)
    except Exception:
        _tarjeta = None
    return ROOT


def activa():
    return _tarjeta is not None


def paso(n):
    if _tarjeta:
        _tarjeta.poner(n)


def cerrar():
    global _tarjeta
    if _tarjeta:
        _tarjeta.cerrar()
        _tarjeta = None


def preparar_luego(root, espera=2500):
    """Con la app ya abierta y quieta, deja hechas las piezas de la tarjeta del tema actual (si faltan)."""
    def hacer():
        try:
            preparar_imagenes()
        except Exception:
            pass                         # sin piezas, la tarjeta se dibuja con formas simples
    try:
        root.after(espera, hacer)
    except tk.TclError:
        pass
