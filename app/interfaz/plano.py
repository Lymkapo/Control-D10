"""El fondo quieto de una pantalla, en una sola imagen (para que lo que se mueve vaya suave).

Tk vuelve a componer TODAS las piezas que hay en la zona que cambia: con ~100 piezas con transparencia, mover el punto
de una palanca costaba 10–15 ms por fotograma. Aquí, cuando la pantalla está en calma, lo que no se mueve se fotografía
y se pone como una única imagen opaca; las piezas de verdad quedan escondidas debajo, intactas.

Qué queda suelto: lo que la página declara en VIVAS (etiquetas) o lleva la etiqueta «suelto», lo escondido (resaltes al
pasar el ratón), lo que esté por encima de algo suelto, los avisos y el menú (su marca se desliza).

Red de seguridad: en cuanto alguien toca una pieza fotografiada (cambiarla, moverla, borrarla, medirla) se vuelve al
instante a las piezas de verdad («deshelar»), así que nunca puede quedar un resto antiguo. A los 0,5 s de calma se
vuelve a fotografiar."""
import ctypes
import os
import tkinter as tk
from ctypes import wintypes as wt

from PIL import Image, ImageChops

import zoom

APLANAR = os.environ.get("D10_SIN_PLANO") != "1"
CALMA_MS = 500
_FOTOGRAFIABLE = {"pag", "top", "pest"}      # la página, la barra de arriba y las pestañas de los mandos
_ANIMAN_FUERA = {"tapa", "toast", "aviso_con", "menu_act"}     # animaciones que no tocan las piezas de la página

_u32, _g32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
_H, _I = ctypes.c_void_p, ctypes.c_int
for _f, _r, _a in ((_u32.GetDC, _H, [_H]), (_u32.ReleaseDC, _I, [_H, _H]), (_g32.CreateCompatibleDC, _H, [_H]),
                   (_g32.CreateCompatibleBitmap, _H, [_H, _I, _I]), (_g32.SelectObject, _H, [_H, _H]),
                   (_g32.DeleteObject, _I, [_H]), (_g32.DeleteDC, _I, [_H]),
                   (_g32.BitBlt, _I, [_H, _I, _I, _I, _I, _H, _I, _I, wt.DWORD]),
                   (_u32.GetAncestor, _H, [_H, wt.UINT]), (_u32.SetWindowPos, _I, [_H, _H, _I, _I, _I, _I, wt.UINT]), (_u32.GetWindow, _H, [_H, wt.UINT]),
                   (_u32.GetWindowLongW, _I, [_H, _I]), (_u32.SetWindowLongW, _I, [_H, _I, _I]),
                   (_g32.GetDIBits, _I, [_H, _H, wt.UINT, wt.UINT, _H, _H, wt.UINT])):
    _f.restype, _f.argtypes = _r, _a
_dueno = getattr(_u32, "SetWindowLongPtrW", _u32.SetWindowLongW)
_dueno.restype, _dueno.argtypes = _H, [_H, _I, _H]
_COPIA = 0x00CC0020
# TRANSPARENT | NOACTIVATE: ni clics ni foco. (LAYERED no: lo pone Tk con «-alpha»; ponerlo aquí la dejaba en negro.)
_PASAN = 0x20 | 0x08000000


class _Foto:
    """Copia de un trozo de una ventana (de la ventana misma, no de la pantalla: da igual lo que haya encima)."""

    def __init__(self, hwnd, x, y, w, h):
        self.hwnd, self.caja = hwnd, (x, y, w, h)
        dc = _u32.GetDC(hwnd)
        self.mem = _g32.CreateCompatibleDC(dc)
        self.bmp = _g32.CreateCompatibleBitmap(dc, w, h)
        self.viejo = _g32.SelectObject(self.mem, self.bmp)
        self.bien = bool(_g32.BitBlt(self.mem, 0, 0, w, h, dc, x, y, _COPIA))
        _u32.ReleaseDC(hwnd, dc)

    def imagen(self):
        _x, _y, w, h = self.caja
        cab = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        _g32.SelectObject(self.mem, self.viejo)              # GetDIBits lo pide sin seleccionar
        n = _g32.GetDIBits(self.mem, self.bmp, 0, h, buf, cab, 0)
        self.viejo = _g32.SelectObject(self.mem, self.bmp)
        return Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1) if n == h and self.bien else None

    def soltar(self):
        _g32.SelectObject(self.mem, self.viejo)
        _g32.DeleteObject(self.bmp)
        _g32.DeleteDC(self.mem)


def imagen_ventana(cv, caja=None):
    """Lo que se ve ahora en el lienzo (o en esa caja x, y, ancho, alto), como imagen (None si no se pudo)."""
    f = _Foto(cv.winfo_id(), *(caja or (0, 0, cv.real_winfo_width(), cv.real_winfo_height())))
    try:
        return f.imagen()
    finally:
        f.soltar()


def _peor_canal(im):
    r, g, b = im.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


def sale_negra(im):
    """¿Windows ha devuelto una imagen (o un trozo) en negro? Ningún tema tiene negro puro (medido: 0 % en todas las
    pantallas), así que con un 2 % ya no se usa."""
    im = _peor_canal(im.resize((max(1, im.width // 6), max(1, im.height // 6)), Image.NEAREST))
    return im.histogram()[0] > 0.02 * im.width * im.height


def coincide(im, pieza, x=0, y=0, n=12):
    """Qué parte de la imagen (0 a 1) es igual a lo que enseña ahora esa pieza desde (x, y). Mira n filas (~1 ms cada una)."""
    iguales = 0
    filas = [im.height * (2 * k + 1) // (2 * n) for k in range(n)]
    for f in filas:
        r = imagen_ventana(pieza, (x, y + f, im.width, 1))
        if r is not None:
            iguales += sum(_peor_canal(ImageChops.difference(r, im.crop((0, f, im.width, f + 1)))).histogram()[:7])
    return iguales / (im.width * len(filas))


_BORDES = {}             # nombre de la foto → márgenes transparentes (izq., arriba, der., abajo)


_CASI_NADA = [0] * 6 + [255] * 250                         # menos del 2,5 % de sombra: no se distingue


def anotar_borde(foto, im):
    """Las piezas con sombra llevan un margen casi vacío: se apunta cuánto, para no creer que pisan a sus vecinas."""
    if im.mode == "RGBA":
        c = im.getchannel("A").point(_CASI_NADA).getbbox()
        if c and c != (0, 0, im.width, im.height):
            c = (c[0], c[1], im.width - c[2], im.height - c[3])
            _BORDES[str(foto)] = c if hasattr(im, "medida") else tuple(zoom.px(v) for v in c)


def _pisa(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class Plano(tk.Canvas):
    """Canvas que sabe fotografiar su fondo quieto. Lo hereda pinta.Lienzo."""
    que_vive = None                  # función → etiquetas que se mueven en la pantalla abierta (None = no fotografiar)
    al_deshelar = None               # para las pruebas: se llama con lo que obligó a deshelar

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._pl = None              # {"ids": quietos, "tags": sus etiquetas, "foto", "item": id (None = sin colocar)}
        self._pl_id = None           # after pendiente
        self.descartadas = 0         # fotos que no salieron bien (para las pruebas)
        self._copias = {}            # ventanitas transparentes: donde se hace la foto y la del fundido
        self._pl_caja = None         # zona (del dibujo) de la que se hizo la foto

    # ---------------------------------------------------------------- fotografiar
    def aplanar_luego(self, ms=CALMA_MS):
        if self._pl_id:
            self.after_cancel(self._pl_id)
            self._pl_id = None
        if APLANAR and self.que_vive:
            self._pl_id = self.after(ms, self._intentar)

    def _intentar(self):
        self._pl_id = None
        if self._pl or self.que_vive() is None:
            return
        if not self.aplanar():
            self.aplanar_luego(200)

    def _en_calma(self):
        if self.modal or self._arrastre or getattr(self, "_hundida", None) or not self.winfo_viewable():
            return False
        return all((k[0] if isinstance(k, tuple) else k) in _ANIMAN_FUERA for k in self._anims)

    def aplanar(self):
        """Fotografía lo quieto. → False si ahora no se puede (algo se está moviendo o hay un aviso abierto)."""
        vivas = self.que_vive() if APLANAR and self.que_vive else None
        if vivas is None or self._pl or not self._en_calma():
            return False
        quietos, tags, zona = self._repartir({"suelto", "pie", *vivas})
        if len(quietos) < 3:
            return True
        ox, oy = map(zoom.px, self.margen)
        x0, y0 = max(0, zona[0] + ox), max(0, zona[1] + oy)
        x1, y1 = min(self.real_winfo_width(), zona[2] + ox), min(self.real_winfo_height(), zona[3] + oy)
        if x1 - x0 < 50 or y1 - y0 < 50:
            return True
        # en tres ratos cortos (seguido eran ~55 ms): copiar las piezas · fotografiar la copia · colocar la foto. Si entre
        # medias se toca algo, _mirar quita self._pl y se deja para la próxima calma
        if not self._copiar(quietos, x0, y0, x1 - x0, y1 - y0):
            return False
        self._pl = {"ids": frozenset(quietos), "tags": frozenset(tags), "item": None, "fuera": self._pl_fuera}
        pl, sitio = self._pl, (self.margen, self.tam)

        def fotografiar():
            self._pl_id = None
            if self._pl is not pl:
                return
            c = self._copias["foto"][1]
            c.update_idletasks()
            im = imagen_ventana(c, (0, 0, x1 - x0, y1 - y0)) if c.winfo_ismapped() else None
            c.delete("all")
            if im is None or sitio != (self.margen, self.tam):
                self._pl = None
                return self.aplanar_luego()
            # seguro: si la foto no sale bien no se usa nunca; se siguen viendo las piezas de verdad (medido: coincide
            # siempre en más del 70 %; el resto es lo que se mueve)
            if sale_negra(im) or coincide(im, self, x0, y0) < 0.5:
                self._pl = None
                self.descartadas += 1
                return self.aplanar_luego(3000)
            self._pl_id = self.after(12, lambda: self._colocar(pl, quietos, im, x0 - ox, y0 - oy, sitio))
        self._pl_id = self.after(12, fotografiar)
        return True

    def preparar_copias(self):
        """Al abrir la app: las dos ventanitas, listas antes de que hagan falta. Se esconden con la app (bandeja)."""
        if not self.winfo_exists():
            return
        for cual, tipo in (("foto", tk.Canvas), ("tapa", tk.Label)):
            self.copia_invisible(cual, tipo)
        app = self.winfo_toplevel()

        def con_la_app(ev):
            if ev.widget is app:
                for t, _ in self._copias.values():
                    if t.winfo_exists():
                        (t.deiconify if ev.type == tk.EventType.Map else t.withdraw)()
        app.bind("<Map>", con_la_app, add="+")
        app.bind("<Unmap>", con_la_app, add="+")

    def copia_invisible(self, cual, tipo):
        """Una ventanita sin bordes, del todo transparente y que deja pasar los clics: → (ventana, pieza de dentro).
        Se crea una vez y se queda SIEMPRE puesta. Recién enseñada, una ventana muestra lo que tuviera antes hasta que
        Windows la repinta: por eso se pinta con ella invisible y nunca se quita."""
        hecha = self._copias.get(cual)
        if not (hecha and hecha[0].winfo_exists()):
            t = tk.Toplevel(self.winfo_toplevel())
            t.withdraw()
            t.overrideredirect(True)
            t.attributes("-alpha", 0.0)
            pieza = tipo(t, bd=0, highlightthickness=0)
            t.real_geometry(f"50x50+{self.real_winfo_rootx()}+{self.real_winfo_rooty()}")
            zoom.colocar(pieza, 50, 50)
            t.deiconify()
            hecha = self._copias[cual] = (t, pieza)
        t = hecha[0]
        hwnd = _u32.GetAncestor(t.winfo_id(), 2)
        app = _u32.GetAncestor(self.winfo_id(), 2)
        if _u32.GetWindow(hwnd, 4) != app:                # su dueña es la app: siempre justo encima y se minimiza con ella
            _dueno(hwnd, -8, app)
            encima = _u32.GetWindow(app, 3)               # justo encima de ella, sin foco y sin adelantar la app a otras
            if encima != hwnd:
                _u32.SetWindowPos(hwnd, encima, 0, 0, 0, 0, 0x213)
            # (el «transient» de Tk no lo hace en ventanas sin bordes)
        estilo = _u32.GetWindowLongW(hwnd, -20)
        if estilo & _PASAN != _PASAN:
            _u32.SetWindowLongW(hwnd, -20, estilo | _PASAN)
        return hecha

    def _copiar(self, quietos, x, y, w, h):
        """La foto se hace en una copia aparte y totalmente transparente: la ventana que se ve NO se toca (esconder en
        ella lo que se mueve, aunque fuera un instante, se veía como un parpadeo tras cada clic). → False si aún no se puede."""
        call, yo = self.tk.call, self._w
        lista = self.tk.splitlist
        t, c = self.copia_invisible("foto", tk.Canvas)
        if not c.winfo_ismapped():                        # recién creada: lista en cuanto Windows la enseñe
            return False
        try:
            c.delete("all")
            c.configure(bg=self["bg"])
            t.real_geometry(f"{w}x{h}+{self.real_winfo_rootx() + x}+{self.real_winfo_rooty() + y}")
            zoom.colocar(c, w, h)
            t.update_idletasks()
            van = set(quietos)
            for i in lista(call(yo, "find", "all")):
                if int(i) not in van:
                    tags = lista(call(yo, "gettags", i))
                    if "fondo" not in tags or "pag" in tags:
                        continue
                op = []
                for o in lista(call(yo, "itemconfigure", i)):
                    o = lista(o)
                    if len(o) == 5 and o[0] not in ("-tags", "-state") and str(o[3]) != str(o[4]):
                        op += [o[0], o[4]]
                call(c._w, "create", call(yo, "type", i), *lista(call(yo, "coords", i)), *op)
            call(c._w, "move", "all", zoom.px(self.margen[0]) - x, zoom.px(self.margen[1]) - y)
            return True
        except tk.TclError:
            return False

    def _colocar(self, pl, quietos, im, x, y, sitio):
        self._pl_id = None
        if self._pl is not pl:                            # mientras tanto se tocó algo
            return
        if sitio != (self.margen, self.tam):
            self._pl = None
            return self.aplanar_luego()
        pl["foto"] = zoom.foto_real(im)
        pl["item"] = item = self.tk.getint(self.tk.call(self._w, "create", "image", x, y, "-image", pl["foto"], "-anchor", "nw",
                                                        "-tags", ("pag", "fondo_plano")))
        self.tk.call(self._w, "lower", item)              # debajo de todo lo suelto, justo encima del fondo de la app
        self.tk.call(self._w, "raise", item, "fondo")
        for i in quietos:
            self.tk.call(self._w, "itemconfigure", i, "-state", "hidden")

    def _repartir(self, vivas):
        """→ (ids quietos en orden, etiquetas de los quietos, zona)."""
        call, w = self.tk.call, self._w
        lista = self.tk.splitlist
        fuera, dentro = [], []                            # cajas de lo suelto; (id, caja) de lo quieto
        tags_q = set()
        self._pl_fuera = []                               # quietos que no son de la página (barra de arriba, pestañas)
        for i in lista(call(w, "find", "all")):
            i = int(i)
            tags = set(lista(call(w, "gettags", i)))
            if "fondo" in tags and "pag" not in tags:
                continue
            oculto = str(call(w, "itemcget", i, "-state")) == "hidden"
            caja = self._caja_escondida(i) if oculto else tuple(int(v) for v in lista(call(w, "bbox", i)))
            if not caja:
                continue
            entera = caja                                 # (la foto, con la sombra completa)
            if call(w, "type", i) == "image":
                m = _BORDES.get(str(call(w, "itemcget", i, "-image")))
                if m:
                    caja = (caja[0] + m[0], caja[1] + m[1], caja[2] - m[2], caja[3] - m[3])
            quieto = (tags & _FOTOGRAFIABLE and not oculto and not tags & vivas and call(w, "type", i) != "window" and
                      not any(_pisa(caja, f) for f in fuera))
            if quieto:
                dentro.append((i, entera))
                if "pag" not in tags:
                    self._pl_fuera.append(i)
                tags_q |= tags
            else:
                fuera.append(caja)
        if not dentro:
            return [], set(), None
        zona = (min(c[0] for _, c in dentro), min(c[1] for _, c in dentro),
                max(c[2] for _, c in dentro), max(c[3] for _, c in dentro))
        self._pl_caja = zona
        return [i for i, _ in dentro], tags_q, zona

    def _caja_escondida(self, i):
        """Dónde está una pieza escondida (Tk no da su caja, y enseñarla un instante obligaba a repintar todo)."""
        call, w = self.tk.call, self._w
        xy = [float(v) for v in self.tk.splitlist(call(w, "coords", i))]
        if call(w, "type", i) == "image":
            foto, ancla = str(call(w, "itemcget", i, "-image")), str(call(w, "itemcget", i, "-anchor"))
            if not foto:
                return ()
            a, h = int(call("image", "width", foto)), int(call("image", "height", foto))
            x = xy[0] - (0 if "w" in ancla else a if ancla in ("ne", "e", "se") else a / 2)
            y = xy[1] - (0 if ancla in ("nw", "n", "ne") else h if ancla in ("sw", "s", "se") else h / 2)
            return x, y, x + a, y + h
        mx = my = 4
        if call(w, "type", i) == "text":                  # sin saber el ancla: su tamaño hacia los dos lados
            letra = call(w, "itemcget", i, "-font")
            lineas = str(call(w, "itemcget", i, "-text")).split("\n")
            mx += max(int(call("font", "measure", letra, x)) for x in lineas)
            my += int(call("font", "metrics", letra, "-linespace")) * len(lineas)
        return (min(xy[::2]) - mx, min(xy[1::2]) - my, max(xy[::2]) + mx, max(xy[1::2]) + my) if xy else ()

    # ---------------------------------------------------------------- volver a las piezas de verdad
    def deshelar(self, por=None):
        pl, self._pl = self._pl, None
        if not pl:
            return
        if self.al_deshelar:
            self.al_deshelar(por)
        if pl["item"]:                                    # (sin colocar todavía: no hay nada que devolver)
            for i in pl["ids"]:
                self.tk.call(self._w, "itemconfigure", i, "-state", "normal")
            self.tk.call(self._w, "delete", pl["item"])
        self.aplanar_luego()

    def _mirar(self, args):
        """Antes de tocar algo: si está en la foto, se vuelve a las piezas."""
        pl = self._pl
        if not pl:
            return
        for a in args:
            if (a in pl["ids"]) if isinstance(a, int) else isinstance(a, str) and (
                    a in pl["tags"] or a == "all" or a.isdigit() and int(a) in pl["ids"]):
                return self.deshelar(a)

    def itemconfigure(self, tagOrId, cnf=None, **kw):
        self._mirar((tagOrId,))
        return super().itemconfigure(tagOrId, cnf, **kw)
    itemconfig = itemconfigure

    def itemcget(self, tagOrId, option):
        self._mirar((tagOrId,))
        return super().itemcget(tagOrId, option)

    def coords(self, *args):
        if len(args) > 1:                                 # solo preguntar dónde está no molesta
            self._mirar(args[:1])
        return super().coords(*args)

    def move(self, *args):
        self._mirar(args[:1])
        return super().move(*args)

    def bbox(self, *args):
        self._mirar(args)
        return super().bbox(*args)

    def tag_raise(self, *args):
        self._mirar(args)
        return super().tag_raise(*args)
    lift = tkraise = tag_raise

    def tag_lower(self, *args):
        self._mirar(args)
        return super().tag_lower(*args)
    lower = tag_lower

    def find_overlapping(self, x1, y1, x2, y2):
        self.deshelar("find_overlapping")
        return super().find_overlapping(x1, y1, x2, y2)

    def delete(self, *args):
        if self._pl:
            if "pag" in args or "all" in args:            # se borra la pantalla entera: la foto se va con ella
                pl, self._pl = self._pl, None
                if pl["item"] and "all" not in args:      # (la barra y las pestañas siguen: se vuelven a enseñar)
                    for i in pl["fuera"]:
                        self.tk.call(self._w, "itemconfigure", i, "-state", "normal")
            else:
                self._mirar(args)
        return super().delete(*args)
