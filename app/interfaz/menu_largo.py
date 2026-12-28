"""Menú desplegable LARGO, recortado.

Las listas largas (p. ej. «Stick izq. ↑ … PS») ya no salen enteras: se ve un cuadro de FILAS_VISIBLES filas y el
resto aparece con la rueda del ratón, SOLO con el cursor encima del menú (fuera, la rueda no hace nada mientras el
menú está abierto). A la izquierda, abajo, una flecha ▼ avisa de que hay más opciones debajo (y ▲ arriba si hay más
opciones encima). Un clic en esas flechas mueve 4 filas (igual que la rueda, por si la rueda no funciona).

Mismo aspecto que el menú de Windows de la app (fondo «card», fila elegida en el color de acento, letra 13).
Se cierra al elegir, con Esc, con un clic fuera (ese clic no hace nada más), al mover la ventana o al cambiar a otro
programa. Como el menú de Windows, `abrir()` espera aquí hasta que se cierra y luego ejecuta la opción elegida.
Las listas cortas siguen con el menú de Windows de siempre (ver Ventana.menu).
"""
import tkinter as tk
import tkinter.font as tkfont

from tema import C, F

FILAS_VISIBLES = 10       # filas que se ven a la vez
ALTO_FILA = 22
ALTO_SEP = 9
MARGEN_IZQ = 24           # columna de la izquierda (ahí van las flechas ▲ ▼)
MARGEN_DER = 26
PASO_RUEDA = 2            # filas por cada golpe de rueda
PASO_FLECHA = 4           # filas por cada clic en la flecha ▲ / ▼ (por si la rueda no funciona)
ALTO_VISIBLE = FILAS_VISIBLES * ALTO_FILA


def _alto(o):
    return ALTO_SEP if o is None else ALTO_FILA


def es_largo(opciones):
    """¿No cabe entero en el cuadro? Entonces se usa este menú."""
    return sum(_alto(o) for o in opciones) > ALTO_VISIBLE + 2


class MenuLargo:
    def __init__(self, root, opciones):
        self.root = root
        self.ops = list(opciones)
        self.primera = 0          # índice de la primera opción que se ve
        self.activa = None        # índice de la opción resaltada
        self.elegida = None
        self.top = None
        # la primera posición más baja: desde ahí hasta el final cabe todo en el cuadro
        resto, self.max_primera = 0, len(self.ops)
        for i in range(len(self.ops) - 1, -1, -1):
            resto += _alto(self.ops[i])
            if resto > ALTO_VISIBLE:
                break
            self.max_primera = i
        self.alto = min(ALTO_VISIBLE, sum(_alto(o) for o in self.ops))

    # ------------------------------------------------------------------ abrir / cerrar
    def abrir(self, x, y):
        """Abre el menú con su esquina de arriba a la izquierda en (x, y) de la PANTALLA y espera a que se cierre."""
        f = tkfont.Font(root=self.root, font=F(13))
        ancho = MARGEN_IZQ + MARGEN_DER + max([f.measure(o[0]) for o in self.ops if o] + [120])
        alto = self.alto + 2
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if y + alto > sh - 48:                    # no cabe debajo (barra de tareas): se abre hacia arriba
            y = max(0, y - alto - 44)
        x = max(0, min(x, sw - ancho))
        self.top = top = tk.Toplevel(self.root)
        top.withdraw()
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.geometry(f"{ancho}x{alto}+{int(x)}+{int(y)}")
        self.cv = cv = tk.Canvas(top, width=ancho, height=alto, bg=C["card"], highlightthickness=1,
                                 highlightbackground=C["line2"], bd=0)
        cv.pack()
        self.ancho = ancho
        self.dibujar()
        top.deiconify()
        top.lift()
        cv.bind("<Motion>", self._mover)
        cv.bind("<Leave>", lambda e: self._resaltar(None))
        cv.bind("<ButtonRelease-1>", self._soltar)
        top.bind("<ButtonPress>", self._pulsar)
        top.bind("<MouseWheel>", self._rueda)
        top.bind("<Escape>", lambda e: self.cerrar())
        top.bind("<Up>", lambda e: self._tecla(-1))
        top.bind("<Down>", lambda e: self._tecla(1))
        top.bind("<Return>", lambda e: self._elegir(self.activa))
        self._sitio = self._sitio_ventana()
        self._id_conf = self.root.bind("<Configure>", self._al_mover, add="+")
        self._tuvo_foco = False
        try:
            top.grab_set()                         # clics y rueda fuera del menú llegan aquí (y no hacen nada)
        except tk.TclError:
            pass
        top.focus_force()
        self._vigilar_id = self.root.after(300, self._vigilar)
        self.root.wait_window(top)
        if self.elegida is not None:
            self.ops[self.elegida][1]()

    def cerrar(self):
        if not self.top:
            return
        top, self.top = self.top, None
        try:
            self.root.after_cancel(self._vigilar_id)
        except (tk.TclError, AttributeError):
            pass
        try:
            self.root.unbind("<Configure>", self._id_conf)
        except tk.TclError:
            pass
        try:
            top.grab_release()
            top.destroy()
        except tk.TclError:
            pass

    def _sitio_ventana(self):
        r = self.root
        return r.winfo_rootx(), r.winfo_rooty(), r.winfo_width(), r.winfo_height()

    def _al_mover(self, e):
        """Si mueves la ventana o cambia de tamaño, el menú se cierra (se quedaría suelto en otro sitio)."""
        if e.widget is self.root and self.top and self._sitio_ventana() != self._sitio:
            self.cerrar()

    def _vigilar(self):
        """Si cambias a otro programa (la app pierde el foco), el menú se cierra, como el de Windows."""
        if not self.top:
            return
        try:
            foco = self.top.focus_get()
        except (tk.TclError, KeyError):
            foco = None
        if foco is not None:
            self._tuvo_foco = True
        elif self._tuvo_foco:
            return self.cerrar()
        self._vigilar_id = self.root.after(150, self._vigilar)

    # ------------------------------------------------------------------ dibujo
    def _visibles(self):
        """[(índice, y)] de las opciones que caben en el cuadro, desde self.primera."""
        res, y = [], 1
        for i in range(self.primera, len(self.ops)):
            h = _alto(self.ops[i])
            if y + h > self.alto + 1 + 0.5:
                break
            res.append((i, y))
            y += h
        return res

    def hay_debajo(self):
        vis = self._visibles()
        return bool(vis) and vis[-1][0] < len(self.ops) - 1

    def hay_encima(self):
        return self.primera > 0

    def dibujar(self):
        cv = self.cv
        cv.delete("all")
        w = self.ancho
        for i, y in self._visibles():
            o = self.ops[i]
            if o is None:
                cv.create_line(1, y + ALTO_SEP // 2, w - 1, y + ALTO_SEP // 2, fill=C["line2"])
                continue
            col = C["txt"]
            if i == self.activa:
                cv.create_rectangle(1, y, w - 1, y + ALTO_FILA, fill=C["acc"], width=0)
                col = C["sobre_acc"]
            cv.create_text(MARGEN_IZQ, y + ALTO_FILA / 2, text=o[0], anchor="w", fill=col, font=F(13))
        # flechas a la izquierda: ▲ hay más arriba, ▼ hay más abajo
        if self.hay_encima():
            self._flecha(1 + ALTO_FILA / 2, arriba=True)
        if self.hay_debajo():
            self._flecha(self.alto + 1 - ALTO_FILA / 2, arriba=False)

    def _flecha(self, cy, arriba):
        vis = dict(self._visibles())
        fila = next((i for i, y in vis.items() if y <= cy < y + _alto(self.ops[i])), None)
        col = C["sobre_acc"] if fila is not None and fila == self.activa else C["acc2"]
        cx, a, b = MARGEN_IZQ / 2, 5, 3.5
        pts = (cx - a, cy + b, cx + a, cy + b, cx, cy - b) if arriba else (cx - a, cy - b, cx + a, cy - b, cx, cy + b)
        self.cv.create_polygon(*pts, fill=col, outline="")

    # ------------------------------------------------------------------ ratón y teclado
    def _fila_en(self, y):
        for i, y0 in self._visibles():
            if y0 <= y < y0 + _alto(self.ops[i]):
                return i if self.ops[i] is not None else None
        return None

    def _resaltar(self, i):
        if i != self.activa:
            self.activa = i
            self.dibujar()

    def flecha_en(self, x, y):
        """-1 si (x, y) del menú cae en la flecha ▲, +1 en la ▼, 0 si no (toda la columna izquierda de esa fila)."""
        if x >= MARGEN_IZQ:
            return 0
        if self.hay_encima() and 1 <= y < 1 + ALTO_FILA:
            return -1
        if self.hay_debajo() and self.alto + 1 - ALTO_FILA <= y < self.alto + 1:
            return 1
        return 0

    def _mover(self, e):
        sobre_flecha = self.flecha_en(e.x, e.y)
        self.cv.configure(cursor="hand2" if sobre_flecha else "")
        self._resaltar(None if sobre_flecha else self._fila_en(e.y))

    def dentro(self, x_raiz, y_raiz):
        t = self.top
        return bool(t) and t.winfo_rootx() <= x_raiz < t.winfo_rootx() + t.winfo_width() and \
            t.winfo_rooty() <= y_raiz < t.winfo_rooty() + t.winfo_height()

    def _pulsar(self, e):
        if not self.dentro(e.x_root, e.y_root):    # clic fuera: solo cierra el menú
            self.cerrar()
            return "break"

    def _soltar(self, e):
        if not self.dentro(e.x_root, e.y_root):
            return
        f = self.flecha_en(e.x, e.y)
        if f:                                      # clic en ▲ / ▼: mueve 4 filas (como la rueda)
            self.desplazar(f * PASO_FLECHA)
            sigue = self.flecha_en(e.x, e.y)
            self.cv.configure(cursor="hand2" if sigue else "")
            self._resaltar(None if sigue else self._fila_en(e.y))
        else:
            self._elegir(self._fila_en(e.y))

    def _elegir(self, i):
        if i is None or self.ops[i] is None:
            return
        self.elegida = i
        self.cerrar()

    def desplazar(self, filas):
        nueva = max(0, min(self.max_primera, self.primera + filas))
        if nueva != self.primera:
            self.primera = nueva
            self.dibujar()

    def _rueda(self, e):
        """La rueda solo mueve las opciones con el cursor ENCIMA del menú; fuera no hace nada."""
        if self.top:
            px, py = self.top.winfo_pointerxy()
            if self.dentro(px, py):
                golpes = -int(e.delta / 120) if abs(e.delta) >= 120 else (-1 if e.delta > 0 else 1)
                self.desplazar(golpes * PASO_RUEDA)
                self._resaltar(self._fila_en(py - self.top.winfo_rooty()))
        return "break"

    def _tecla(self, paso):
        validos = [i for i, o in enumerate(self.ops) if o is not None]
        if not validos:
            return
        if self.activa not in validos:
            i = validos[0] if paso > 0 else validos[-1]
        else:
            k = validos.index(self.activa) + paso
            i = validos[max(0, min(len(validos) - 1, k))]
        # que se vea la opción elegida con el teclado
        while i < self.primera:
            self.desplazar(-1)
        while self.primera < self.max_primera and i not in dict(self._visibles()):
            self.desplazar(1)
        self.activa = None
        self._resaltar(i)
