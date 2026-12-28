"""Avisos propios con el diseño de la app (estilo B «Franja»), en vez de las ventanas grises de Windows.

Cabecera con una franja de color (morado = pregunta, rojo = borrar, azul = información), el texto, y los botones en
una barra abajo. La app se oscurece detrás y el aviso entra con una animación corta. Intro = Sí / Aceptar,
Esc = No / Cancelar. Se pintan en el mismo lienzo de la ventana y esperan la respuesta (como las de Windows).

    confirmar(v, titulo, texto)             → True / False               (Sí / No)
    si_no_cancelar(v, titulo, texto)        → True / False / None        (Sí / No / Cancelar)
    pedir_texto(v, titulo, pregunta, ini)   → texto o None               (Aceptar / Cancelar)
    pedir_numero(v, titulo, pregunta, ini, lo, hi) → número o None       (con − y +; avisa si se sale del rango)
    informar(v, titulo, texto)              → None                       (Aceptar)
    advertir(v, titulo, texto)              → True / False               (Continuar / Cancelar; franja ámbar)
    elegir_de_lista(v, titulo, texto, opciones, inicial) → valor o None  (filas para elegir + «Buscar otro .exe…»)
    elegir_varias(v, titulo, texto, opciones, boton)      → [valores] o None (marcar 1, varias o «Todas»; botón rojo)
    ventanita(titulo, texto)                → ventanita suelta, sin la app (antes eran MessageBoxW)

Pruebas: si `responder` es una función, se le pregunta a ella (tipo, titulo, texto, **datos) y no se dibuja nada.
"""
import time
import tkinter as tk

import idioma
import zoom

from PIL import Image, ImageDraw

import pinta
from tema import C, F, H, W, mezcla, rgba

responder = None            # pruebas: función que contesta en vez del usuario
abierto = None              # el aviso que está en pantalla (o None)
ANCHO = 420
OPACO = 1.0                 # «del todo visible»


def confirmar(v, titulo, texto):
    peligro = titulo.lower().startswith("borrar")
    return _preguntar(v, "si_no", titulo, texto, peligro=peligro)


def si_no_cancelar(v, titulo, texto):
    return _preguntar(v, "si_no_cancelar", titulo, texto)


def pedir_texto(v, titulo, pregunta, inicial=""):
    r = _preguntar(v, "texto", titulo, pregunta, inicial=inicial)
    return r.strip() if r else None


def pedir_numero(v, titulo, pregunta, inicial, lo, hi):
    return _preguntar(v, "numero", titulo, pregunta, inicial=inicial, lo=lo, hi=hi)


def informar(v, titulo, texto):
    return _preguntar(v, "info", titulo, texto)


def advertir(v, titulo, texto):
    """Advertencia antes de activar algo delicado: Continuar = True; Cancelar, Esc o la X = False."""
    return bool(_preguntar(v, "advertencia", titulo, texto))


def elegir_de_lista(v, titulo, texto, opciones, inicial=None, buscar_exe=True):
    """opciones = [(valor, texto, detalle)]: se elige una fila y Aceptar la devuelve (None = Cancelar). Con
    buscar_exe, una fila más abre el buscador de archivos de Windows para elegir un .exe (devuelve su nombre)."""
    return _preguntar(v, "lista", titulo, texto, opciones=list(opciones), inicial=inicial, buscar_exe=buscar_exe)


def elegir_varias(v, titulo, texto, opciones, boton="Borrar"):
    """opciones = [(valor, texto, detalle)]: se marcan una o varias (la primera fila, «Todas», las marca todas) y el
    botón rojo `boton` devuelve la lista de valores marcados, en el orden de opciones (None = Cancelar)."""
    return _preguntar(v, "varias", titulo, texto, opciones=list(opciones), peligro=True, boton=boton)


# ================================================================================================ dibujo
def _color_franja(tipo, peligro):
    if peligro:
        return C["mal"]
    if tipo == "info":
        return C["azul"]
    if tipo == "advertencia":
        return C["aviso"]
    return C["acc"]


def _icono_txt(tipo, peligro):
    if peligro:
        return "!"
    return {"texto": "Aa", "numero": "#", "info": "i", "advertencia": "!", "lista": "≡", "varias": "≡"}.get(tipo, "?")


def _franja(w, h, r, color):
    """Degradado de la cabecera: el color de la franja a la izquierda que se apaga hacia la derecha."""
    k = 2
    a0 = 95 if C["nombre"] == "oscuro" else 60
    g = Image.linear_gradient("L").rotate(90, expand=True).resize((w * k, h * k))      # 255 izq → 0 der
    g = g.point(lambda p: int(p * a0 / 255))
    capa = Image.new("RGBA", (w * k, h * k), rgba(color)[:3] + (0,))
    capa.putalpha(g)
    masc = Image.new("L", capa.size, 0)
    d = ImageDraw.Draw(masc)
    d.rounded_rectangle([0, 0, w * k - 1, h * k + r * k * 2], r * k, fill=255)
    capa.putalpha(Image.composite(capa.getchannel("A"), Image.new("L", capa.size, 0), masc))
    return zoom.final(capa, (w, h))


def _partir(texto):
    """«Pregunta\n\nDetalle» → (pregunta, detalle). El texto no se cambia: solo se reparte en dos estilos."""
    texto = idioma.t(texto)
    if "\n\n" in texto:
        a, b = texto.split("\n\n", 1)
        return a.strip(), b.strip()
    return texto.strip(), ""


class _Velo:
    """Oscurece la app detrás del aviso: una ventanita negra sin bordes encima de la app, con transparencia.
    La transparencia la pinta Windows (no Tk), así que oscurecer poco a poco no obliga a redibujar la app
    (antes cada paso redibujaba la pantalla entera: ~130 ms por fotograma → se veía a tirones)."""

    def __init__(self, root, cv):
        self.t = t = tk.Toplevel(root)
        t.withdraw()
        t.overrideredirect(True)
        t.configure(bg="#000000")
        t.attributes("-alpha", 0.0)
        x, y, w, h = cv.winfo_rootx(), cv.winfo_rooty(), cv.winfo_width(), cv.winfo_height()
        t.geometry(f"{max(1, w)}x{max(1, h)}+{x}+{y}")
        try:
            t.transient(root)               # siempre encima de la app (y se esconde con ella)
        except tk.TclError:
            pass
        t.deiconify()

    def alfa(self, a):
        try:
            self.t.attributes("-alpha", max(0.0, min(1.0, a)))
        except tk.TclError:
            pass

    def quitar(self):
        try:
            self.t.destroy()
        except tk.TclError:
            pass


class _Aviso:
    M = 2                    # margen alrededor de la caja dentro de su ventanita

    FILA = 46                # alto de cada fila de la lista

    def __init__(self, v, tipo, titulo, texto, peligro=False, inicial="", lo=None, hi=None, suelta=False,
                 opciones=None, buscar_exe=False, boton=None):
        """suelta=True: sin la app detrás (ventanita()): sin velo y centrado en la pantalla."""
        self.tipo, self.peligro, self.lo, self.hi = tipo, peligro, lo, hi
        self.opciones, self.buscar_exe = opciones or [], buscar_exe
        vals = [o[0] for o in self.opciones]
        self.sel_lista = vals.index(inicial) if tipo == "lista" and inicial in vals else None
        self.sel_varias = set()             # «varias»: los valores marcados
        self.txt_boton = boton
        cv = self._abrir(v, suelta)
        t = ("aviso",)
        # tamaño: depende del texto
        pregunta, detalle = _partir(texto)
        w = ANCHO
        x0 = y0 = self.M
        ids = []
        hcab = 56
        y = hcab + 18
        con_campo = tipo in ("texto", "numero")
        fuerte = not con_campo and bool(pregunta)
        tp = cv.create_text(x0 + 22, 0, text=pregunta, anchor="nw", width=w - 44,
                            font=F(15 if fuerte and detalle or fuerte else 13, "sb" if fuerte else "r"),
                            fill=C["txt"] if fuerte else C["txt2"], tags=t + ("aviso_caja",))
        alto_p = cv.bbox(tp)[3] - cv.bbox(tp)[1]
        ids.append((tp, y))
        y += alto_p
        if detalle:
            y += 8
            td = cv.create_text(x0 + 22, 0, text=detalle, anchor="nw", width=w - 44, font=F(13), fill=C["txt2"],
                                tags=t + ("aviso_caja",))
            ids.append((td, y))
            y += cv.bbox(td)[3] - cv.bbox(td)[1]
        if tipo in ("lista", "varias"):
            y += 14
            self.y_lista = y
            y += (max(1, len(self.opciones)) + (tipo == "varias")) * self.FILA + (self.FILA if buscar_exe else 0)
        if con_campo:
            y += 14
            self.y_campo = y
            y += 42
            self.y_error = y + 6
            y += 22 if tipo == "numero" else 4
        y += 18
        y_pie = y
        h = y_pie + 62
        self.caja = (x0, y0, w, h)
        # caja (con el aspecto del tema) + franja + iconos
        caja = cv.rr(x0, y0, w, h, 16, fill=C["panel"], outline=C["line"], tags=t + ("aviso_caja",))
        color = _color_franja(tipo, peligro)
        r_caja = cv.radio(w, h, 16)
        fr = cv.foto(("franja", w, hcab, r_caja, color, C["nombre"]), lambda: _franja(w, hcab, round(r_caja), color))
        cv.poner(fr, x0, y0, tags=t + ("aviso_caja",))
        cv.ln([(x0 + 1, y0 + hcab), (x0 + w - 1, y0 + hcab)], C["line"], tags=t + ("aviso_caja",))
        cv.ln([(x0 + 1, y0 + y_pie), (x0 + w - 1, y0 + y_pie)], C["line"], tags=t + ("aviso_caja",))
        cv.brillo(x0 + 18, y0 + 14, 28, 28, 14, color, 120, 6, tags=t + ("aviso_caja",))
        cv.circ(x0 + 32, y0 + 28, 14, fill=color, tags=t + ("aviso_caja",))
        ico = _icono_txt(tipo, peligro)
        sobre = "#1b1d24" if tipo == "advertencia" else ("#ffffff" if color != C["acc"] else C["sobre_acc"])
        cv.tx(x0 + 32, y0 + 28, ico, 13 if len(ico) == 1 else 11, sobre, "b", "mm", tags=t + ("aviso_caja",))
        cv.tx(x0 + 58, y0 + 28, titulo, 15, C["txt"], "b", "lm", tags=t + ("aviso_caja",))
        # X de cerrar (= No / Cancelar)
        xx = x0 + w - 30
        entrar, salir = cv.capa_hover(xx - 12, y0 + 16, 24, 24, 12, (128, 128, 128), 50, t + ("aviso_caja",))
        cv.ln([(xx - 5, y0 + 23), (xx + 5, y0 + 33)], C["txt2"], 1.6, tags=t + ("aviso_caja",))
        cv.ln([(xx + 5, y0 + 23), (xx - 5, y0 + 33)], C["txt2"], 1.6, tags=t + ("aviso_caja",))
        cv.zona(t + ("aviso_caja",), xx - 12, y0 + 16, xx + 12, y0 + 40, self.cancelar, entrar, salir)
        for item, yy in ids:
            cv.coords(item, x0 + 22, y0 + yy)
        cv.tag_raise(caja)
        cv.tag_lower(caja, ids[0][0])
        # campo de texto / número, o lista
        if con_campo:
            self._campo(x0, y0 + self.y_campo, w, inicial)
        if tipo == "lista":
            self._lista()
        elif tipo == "varias":
            self._varias()
        # botones abajo
        self._botones(x0, y0 + y_pie, w)
        cv.tag_raise("aviso")
        self._presentar(w, h, suelta)

    def _presentar(self, w, h, suelta=False):
        """La ventanita en su sitio, con la entrada animada y el teclado."""
        cv, top = self.cv, self.top
        # sitio: centrado sobre la app (como antes) o en la pantalla (suelta)
        ww, hh = int(w + 2 * self.M), int(h + 2 * self.M)
        cv.configure(width=ww, height=hh)
        cv.tam = (ww, hh)
        if suelta:
            self.px = (top.winfo_screenwidth() - ww) // 2
            self.py = (top.winfo_screenheight() - hh) // 2 - 40
        else:
            v = self.v
            ox, oy = v.origen() if hasattr(v, "origen") else (self.app_cv.winfo_rootx(), self.app_cv.winfo_rooty())
            self.px = int(ox + (W - w) / 2 - self.M)
            self.py = int(oy + max(70, (H - h) / 2 - 10) - self.M)
        self.tam = (ww, hh)
        self._poner_fondo(ww, hh)
        # entrada animada: el velo se oscurece y la caja aparece subiendo con un pequeño rebote.
        # Todo lo mueve y lo funde Windows (posición y transparencia de las ventanitas): no se redibuja nada.
        top.geometry(f"{ww}x{hh}+{self.px}+{self.py + (16 if pinta.ANIMAR else 0)}")
        top.deiconify()
        if self.velo:
            self.velo.t.lift()              # el velo encima de la app y el aviso encima del velo
        top.lift()
        top.update_idletasks()

        def paso(tt):
            if self.cerrado:
                return
            if self.velo:
                self.velo.alfa(self.a_velo * pinta.suave(min(1.0, tt * 260 / 180)))
            top.attributes("-alpha", OPACO * pinta.suave(min(1.0, tt * 260 / 150)))
            top.geometry(f"+{self.px}+{round(self.py + 16 * (1 - pinta.muelle(tt)))}")
        cv.animar(("aviso_entra",), 260, paso)
        # teclado
        self._foco = self.entrada or cv
        top.focus_force()
        self._foco.focus_set()
        self._foco.bind("<Return>", lambda e: self.aceptar())
        self._foco.bind("<KP_Enter>", lambda e: self.aceptar())
        self._foco.bind("<Escape>", lambda e: self.cancelar())
        if self.velo:                       # un clic en lo oscuro devuelve el teclado al aviso
            self.velo.t.bind("<Button-1>", lambda e: (top.focus_force(), self._foco.focus_set()))
        if self.app_cv is not None:
            self.app_cv.modal = "aviso"     # lo de detrás no responde (ni la rueda)
        global abierto
        abierto = self
        # si se cierra la app con el aviso abierto, la espera termina (si no, el programa se quedaría colgado)
        (self.app_cv or top).bind("<Destroy>", lambda e: self._fin(None), add="+")

    def _abrir(self, v, suelta=False):
        """El velo y la ventanita (aún escondida), con su lienzo."""
        self.v, self.root = v, v.root
        self.app_cv = None if suelta else v.cv
        self.resultado = None
        self.var = tk.IntVar(value=0)
        self.entrada = None
        self.cerrado = False
        oscuro = C["nombre"] == "oscuro"
        self.a_velo = 0.0 if suelta else (0.59 if oscuro else 0.41)
        # la app se oscurece detrás (ventanita negra semitransparente)
        self.velo = None if suelta else _Velo(self.root, self.app_cv)
        # la ventanita del aviso (sin bordes de Windows). No se recortan las esquinas (el recorte de Windows deja un
        # halo dentado): detrás de la caja va una foto de lo que hay debajo, ya oscurecido como quedará con el velo,
        # y las esquinas redondeadas se suavizan sobre esa foto (como cuando el aviso se pintaba en la propia app).
        fondo_liso = mezcla(C["bg"], "#000000", self.a_velo)
        self.top = top = tk.Toplevel(self.root)
        top.withdraw()
        top.overrideredirect(True)
        top.configure(bg=fondo_liso)
        top.attributes("-alpha", 0.0 if pinta.ANIMAR else OPACO)
        if suelta:
            top.attributes("-topmost", True)
        else:
            try:
                top.transient(self.root)
            except tk.TclError:
                pass
        self.cv = pinta.Lienzo(top, ANCHO + 2 * self.M, 200, bg=fondo_liso)
        self.cv.pack()
        return self.cv

    def _poner_fondo(self, ww, hh):
        """Foto de lo que queda detrás del aviso (en su sitio final), oscurecida como el velo, al fondo del lienzo."""
        try:
            from PIL import ImageGrab
            x, y = zoom.px(self.px), zoom.px(self.py)
            im = ImageGrab.grab(bbox=(x, y, x + zoom.px(ww), y + zoom.px(hh)), all_screens=True).convert("RGB")
            if self.a_velo:
                im = Image.blend(im, Image.new("RGB", im.size, (0, 0, 0)), self.a_velo)
            self._foto_fondo = zoom.foto_real(im)
            item = self.cv.create_image(0, 0, image=self._foto_fondo, anchor="nw", tags=("aviso",))
            self.cv.tag_lower(item)
        except Exception:                       # sin foto: queda el color liso de fondo
            pass

    def _campo(self, x0, y, w, inicial):
        cv, t = self.cv, ("aviso", "aviso_caja")
        num = self.tipo == "numero"
        cv.rr(x0 + 22, y, w - 44, 40, 10, fill=C["card2"], outline=C["acc"], ancho=1.5, tags=t)
        self.var_txt = tk.StringVar(value=str(inicial if inicial is not None else ""))
        e = tk.Entry(cv, textvariable=self.var_txt, font=F(14, "sb" if num else "r"), bd=0, relief="flat",
                     bg=C["hundido"] if C["tema"] == "tactil" else C["card2"], fg=C["txt"], insertbackground=C["txt"],
                     selectbackground=C["acc"], selectforeground=C["sobre_acc"], justify="center" if num else "left",
                     highlightthickness=0)
        if num:
            ix, iw = x0 + 22 + 44, w - 44 - 88
            for signo, bx, paso in (("−", x0 + 30, -1), ("+", x0 + w - 30 - 26, 1)):
                cv.boton(bx, y + 7, 26, 26, signo, "sec", 14, tags=t, al_clic=lambda p=paso: self._sumar(p))
            self.txt_error = cv.tx(x0 + w / 2, y + 50, "", 12, C["mal"], "sb", "ma", tags=t)
        else:
            ix, iw = x0 + 22 + 14, w - 44 - 28
        self._win = cv.create_window(ix, y + 20, window=e, anchor="w", width=iw, height=26, tags=("aviso", "aviso_caja"))
        self.entrada = e
        e.select_range(0, "end")
        e.icursor("end")

    def _lista(self):
        """Filas para elegir (la elegida, morada con ✓) y, si se pide, «Buscar otro .exe en el PC…»."""
        cv, t = self.cv, ("aviso", "aviso_caja", "lista")
        cv.borrar("lista")
        x0, y0, w, _ = self.caja
        x, y, ww = x0 + 22, y0 + self.y_lista, w - 44
        if not self.opciones:
            cv.tx(x + 4, y + self.FILA / 2, "No hay programas abiertos con ventana.", 13, C["txt3"], anchor="lm", tags=t)
            y += self.FILA
        for i, (valor, texto, detalle) in enumerate(self.opciones):
            on = i == self.sel_lista
            yy = y + i * self.FILA
            cv.rr(x, yy + 2, ww, self.FILA - 6, 10, fill=C["acc_suave"] if on else C["card2"],
                  outline=C["acc"] if on else C["line"], ancho=1.5 if on else 1, tags=t)
            cv.tx(x + 14, yy + 15, _corto(cv, texto, ww - 50), 13, C["txt"], "sb", "lm", tags=t)
            if detalle:
                cv.tx(x + 14, yy + 31, _corto(cv, detalle, ww - 50, 11), 11, C["txt3"], anchor="lm", tags=t)
            if on:
                cv.tx(x + ww - 18, yy + self.FILA / 2 - 1, "✓", 14, C["acc2"], "b", "mm", tags=t)
            cv.zona(t, x, yy + 2, x + ww, yy + self.FILA - 4, lambda i=i: self._elegir_fila(i))
        if self.buscar_exe:
            yy = y + len(self.opciones) * self.FILA
            cv.boton(x, yy + 6, ww, 32, "Buscar otro .exe en el PC…", "sec", 12, tags=t, al_clic=self._buscar)

    def _varias(self):
        """Filas con casilla: «Todas» y luego cada opción. Las marcadas, moradas con ✓."""
        cv, t = self.cv, ("aviso", "aviso_caja", "lista")
        cv.borrar("lista")
        x0, y0, w, _ = self.caja
        x, y, ww = x0 + 22, y0 + self.y_lista, w - 44
        todos = {o[0] for o in self.opciones}
        filas = [(None, "Todas", f"Las {len(self.opciones)}")] + list(self.opciones)
        for i, (valor, texto, detalle) in enumerate(filas):
            on = (self.sel_varias == todos) if valor is None else valor in self.sel_varias
            yy = y + i * self.FILA
            cv.rr(x, yy + 2, ww, self.FILA - 6, 10, fill=C["acc_suave"] if on else C["card2"],
                  outline=C["acc"] if on else C["line"], ancho=1.5 if on else 1, tags=t)
            bx, by = x + 14, yy + self.FILA / 2 - 1
            cv.rr(bx, by - 9, 18, 18, 5, fill=C["acc"] if on else C["pozo"], outline=C["acc"] if on else C["line2"],
                  tags=t)
            if on:
                cv.tx(bx + 9, by, "✓", 11, C["sobre_acc"], "b", "mm", tags=t)
            cv.tx(x + 44, yy + (15 if detalle else self.FILA / 2 - 1), _corto(cv, texto, ww - 70), 13, C["txt"], "sb",
                  "lm", tags=t)
            if detalle:
                cv.tx(x + 44, yy + 31, _corto(cv, detalle, ww - 70, 11), 11, C["txt3"], anchor="lm", tags=t)
            cv.zona(t, x, yy + 2, x + ww, yy + self.FILA - 4, lambda valor=valor: self._marcar(valor))

    def _marcar(self, valor):
        todos = {o[0] for o in self.opciones}
        if valor is None:
            self.sel_varias = set() if self.sel_varias == todos else set(todos)
        else:
            self.sel_varias ^= {valor}
        self._varias()

    def _elegir_fila(self, i):
        self.sel_lista = i
        self._lista()

    def _buscar(self):
        from tkinter import filedialog
        ruta = filedialog.askopenfilename(parent=self.top, title="Elige el programa del juego",
                                          filetypes=[("Programas", "*.exe")])
        try:
            self.top.focus_force()
        except tk.TclError:
            pass
        if ruta:
            self._fin(ruta.replace("/", "\\").rsplit("\\", 1)[-1])

    def _sumar(self, paso):
        try:
            n = int(self.var_txt.get().strip() or 0)
        except ValueError:
            n = self.lo or 0
        n += paso * (10 if (self.hi or 0) - (self.lo or 0) > 100 else 1)
        if self.lo is not None:
            n = max(self.lo, n)
        if self.hi is not None:
            n = min(self.hi, n)
        self.var_txt.set(str(n))
        self.cv.itemconfigure(self.txt_error, text="")

    def _botones(self, x0, y, w):
        cv, t = self.cv, ("aviso", "aviso_caja")
        bw, bh, by = 96, 36, y + 13
        xd = x0 + w - 22
        if self.tipo in ("texto", "numero"):
            botones = [("Aceptar", "pri", self.aceptar), ("Cancelar", "sec", self.cancelar)]
        elif self.tipo == "info":
            botones = [("Aceptar", "pri", self.aceptar)]
        elif self.tipo == "advertencia":
            bw = 112
            botones = [("Continuar", "pri", self.aceptar), ("Cancelar", "sec", self.no)]
        elif self.tipo == "lista":
            botones = [("Aceptar", "pri", self.aceptar), ("Cancelar", "sec", self.cancelar)]
        elif self.tipo == "varias":
            botones = [(self.txt_boton or "Aceptar", "peligro", self.aceptar), ("Cancelar", "sec", self.cancelar)]
        else:
            botones = [("Sí", "peligro" if self.peligro else "pri", self.aceptar), ("No", "sec", self.no)]
        for txt, tipo, f in botones:
            xd -= bw
            if tipo == "peligro":
                _boton_peligro(cv, xd, by, bw, bh, txt, f, t)
            else:
                cv.boton(xd, by, bw, bh, txt, tipo, 14, al_clic=f, tags=t)
            xd -= 10
        if self.tipo == "si_no_cancelar":                 # «Cancelar» como texto a la izquierda (como la maqueta)
            wc = cv.ancho_texto("Cancelar", 14, "sb") + 24
            entrar, salir = cv.capa_hover(x0 + 14, by, wc, bh, 10, (128, 128, 128), 40, t)
            cv.tx(x0 + 26, by + bh / 2, "Cancelar", 14, C["txt2"], "sb", "lm", tags=t)
            cv.zona(t, x0 + 14, by, x0 + 14 + wc, by + bh, self.cancelar, entrar, salir)

    # ----------------------------------------------------------------- respuestas
    def aceptar(self):
        if self.tipo == "texto":
            return self._fin(self.var_txt.get())
        if self.tipo == "numero":
            txt = self.var_txt.get().strip()
            try:
                n = int(txt)
            except ValueError:
                n = None
            if n is None or (self.lo is not None and n < self.lo) or (self.hi is not None and n > self.hi):
                self.cv.itemconfigure(self.txt_error, text=f"Escribe un número entre {self.lo} y {self.hi}.")
                return
            return self._fin(n)
        if self.tipo == "info":
            return self._fin(None)
        if self.tipo == "lista":
            if self.sel_lista is None:
                return
            return self._fin(self.opciones[self.sel_lista][0])
        if self.tipo == "varias":
            if not self.sel_varias:
                return                      # nada marcado: el botón no hace nada
            return self._fin([o[0] for o in self.opciones if o[0] in self.sel_varias])
        self._fin(True)

    def no(self):
        self._fin(False)

    def cancelar(self):
        if self.tipo in ("si_no", "advertencia"):
            return self._fin(False)
        self._fin(None)

    def _fin(self, valor):
        try:
            if self.var.get():
                return
            self.resultado = valor
            self.var.set(1)
        except tk.TclError:
            pass

    def esperar(self):
        try:
            self.root.wait_variable(self.var)
        except tk.TclError:
            return None
        self._quitar()
        return self.resultado

    def _quitar(self):
        """Se va con un fundido corto (~110 ms). Se hace aquí mismo, esperando: lo que venga después (p. ej. redibujar
        una pantalla) no lo deja a medias. Solo cambia la transparencia de las ventanitas: no se redibuja nada."""
        global abierto
        if abierto is self:
            abierto = None
        self.cerrado = True
        anim = self.cv._anims.pop(("aviso_entra",), None)
        try:
            if anim:
                self.cv.after_cancel(anim)
            for s in ("<Return>", "<KP_Enter>", "<Escape>"):
                self._foco.unbind(s)
            if self.app_cv is not None:
                self.app_cv.modal = None
                self.app_cv._sobre = None
                self.app_cv.configure(cursor="")
            if pinta.ANIMAR:
                a0 = float(self.top.attributes("-alpha"))
                v0 = self.a_velo * min(1.0, a0 / OPACO)
                dur, t0 = 0.11, time.perf_counter()
                while True:
                    f = min(1.0, (time.perf_counter() - t0) / dur)
                    k = (1 - f) ** 2
                    self.top.attributes("-alpha", a0 * k)
                    self.top.geometry(f"+{self.px}+{round(self.py + 6 * f)}")
                    if self.velo:
                        self.velo.alfa(v0 * k)
                    if f >= 1:
                        break
                    time.sleep(0.008)
        except tk.TclError:
            pass
        try:
            self.top.destroy()
        except tk.TclError:
            pass
        if self.velo:
            self.velo.quitar()
        try:
            if self.app_cv is not None:
                self.app_cv.focus_set()
        except tk.TclError:
            pass


def _corto(cv, s, ancho, tam=13):
    """Recorta un texto con «…» para que quepa en `ancho` px."""
    s = idioma.t(s)
    if cv.ancho_texto(s, tam, "sb") <= ancho:
        return s
    while s and cv.ancho_texto(s + "…", tam, "sb") > ancho:
        s = s[:-1]
    return s + "…"


def _boton_peligro(cv, x, y, w, h, txt, al_clic, tags):
    """Botón rojo (Sí en «Borrar…»)."""
    hund = cv._tag_hundir()
    tags = tuple(tags) + (hund,)
    t = C["tema"]
    rojo = "#dc2626"
    if t == "tactil":
        r = 12
        cv.pieza(x, y, w, h, r, ("#ef4444", rojo), canto=("#991b1b", 3), brillo_sup=True, sombra=True, tags=tags)
    else:
        r = 8 if t == "instrumento" else 4
        cv.pieza(x, y, w, h, r, rojo, tags=tags)
    entrar, salir = cv.capa_hover(x, y, w, h, r, (255, 255, 255), 30, tags)
    cv.tx(x + w / 2, y + h / 2, txt, 14, "#ffffff", "sb", "mm", tags)
    cv.zona(tags, x, y, x + w, y + h, al_clic, entrar, salir, onda=(r, (255, 255, 255), 70), hundir=hund)


def _preguntar(v, tipo, titulo, texto, **datos):
    if responder is not None:
        return responder(tipo, titulo, texto, **datos)
    if getattr(v.cv, "modal", None):                 # ya hay un aviso abierto: no se apilan
        return None
    a = _Aviso(v, tipo, titulo, texto, **datos)
    return a.esperar()


# ================================================================================================ ventanita suelta
def ventanita(titulo, texto, tema_ui=None):
    """Aviso suelto, sin la ventana de la app (p. ej. «ya está abierto» o un fallo al cerrar). Usa el tema guardado.
    Ventana sin bordes de Windows, centrada, encima de todo; Intro o Esc la cierran."""
    import tema as tema_mod
    ui = tema_ui or {}
    tema_mod.poner_tema(ui.get("tema", "tactil"), ui.get("modo", "oscuro"))
    root = tk.Tk()
    tema_mod.ajustar_letras()
    root.withdraw()
    root.title(titulo)

    class _V:                                          # lo poco que _Aviso necesita de la ventana
        pass
    falso = _V()
    falso.root = root
    a = _Aviso(falso, "info", titulo, texto, suelta=True)
    a.var.trace_add("write", lambda *x: root.after(0, lambda: (a._quitar(), root.destroy())))
    root.mainloop()


_flotante = None


def flotante(root, titulo, texto, segundos=1.8):
    """Aviso pequeño abajo a la derecha de la pantalla, encima de todo y SIN quitar el foco al juego (p. ej. al
    cambiar de perfil con el mando con el juego delante). Se va solo; si sale otro, sustituye al anterior."""
    global _flotante
    if _flotante is not None:
        try:
            _flotante.destroy()
        except tk.TclError:
            pass
    w, h = 300, 70
    try:
        import ctypes
        antes = ctypes.windll.user32.GetForegroundWindow()     # el juego: el foco se le devuelve si se pierde
    except Exception:
        antes = None
    t = tk.Toplevel(root)
    t.withdraw()
    _flotante = t
    t.overrideredirect(True)
    t.attributes("-topmost", True)
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)    # zona de trabajo (sin barra)
        x, y = r.right - w - 24, r.bottom - h - 24
    except Exception:
        x, y = t.winfo_screenwidth() - w - 24, t.winfo_screenheight() - h - 72
    t.geometry(f"{w}x{h}+{x}+{y}")
    cv = tk.Canvas(t, width=w, height=h, bg=C["panel"], highlightthickness=1, highlightbackground=C["acc"])
    cv.pack()
    cv.create_text(16, 18, text=titulo, anchor="w", font=F(11), fill=C["txt3"])
    cv.create_text(16, 44, text=texto, anchor="w", font=F(15, "b"), fill=C["txt"], width=w - 32)
    try:                                    # que no se lleve el foco ni salga en la barra de tareas
        import ctypes
        t.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(t.winfo_id()) or t.winfo_id()
        GWL_EXSTYLE, NOACTIVATE, TOOLWINDOW, TOPMOST = -20, 0x08000000, 0x00000080, 0x00000008
        est = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, est | NOACTIVATE | TOOLWINDOW | TOPMOST)
    except Exception:
        pass
    t.deiconify()
    t.update_idletasks()
    try:
        if antes and ctypes.windll.user32.GetForegroundWindow() != antes:
            ctypes.windll.user32.SetForegroundWindow(antes)
    except Exception:
        pass

    def quitar():
        global _flotante
        try:
            t.destroy()
        except tk.TclError:
            pass
        if _flotante is t:
            _flotante = None
    t.after(int(segundos * 1000), quitar)
    return t
