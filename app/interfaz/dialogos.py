"""Ventanitas de la lista de mandos: añadir, cambiar nombre, quitar y «¿Cuál es
tu mando?». Usan la misma ventana, velo y animación que los avisos (avisos.py), con su propio dibujo.

    cambiar_nombre(v, nombre, de_fabrica)   → texto nuevo («» = volver al de fábrica) o None (Cancelar)
    quitar_mando(v, nombre, n_perfiles)     → True / False
    anadir(v)                               → clave del mando elegido o None
    cual_es(v, tarjeta, aparatos)           → clave del mando elegido o None («Ahora no»)

Es el único sitio donde se enseña el número de serie o el puerto. En las pruebas contesta avisos.responder.
"""
import re
import time
import tkinter as tk

import avisos
import lista_mandos
import mando_cache
import modelos
from avisos import _Aviso, _boton_peligro, _corto
import zoom
from tema import C, F

DURA_PULSADO = 1.2          # s que sigue encendida la fila después de soltar el botón


def serie_o_puerto(a):
    if a.serie:
        return f"N.º de serie: {a.serie}"
    n = "-".join(re.findall(r"USB\((\d+)\)", a.puerto or "")) or None
    return f"Sin n.º de serie · puerto USB {n}" if n else "Sin n.º de serie"


VIA = {"cable": "USB", "bluetooth": "Bluetooth", "receptor": "Receptor USB"}


def icono(cv, modelo, ancho=62):
    """Dibujo pequeño del mando, o el genérico mientras se prepara el suyo; None si no hay ninguno."""
    for m in (modelo, "generico"):
        if mando_cache.hay_base("frente", 360, modelo=m):
            def crear(m=m):
                from PIL import Image
                im = mando_cache.base("frente", 360, modelo=m)[0]
                return zoom.final(zoom.de(im), (ancho, round(im.height * ancho / im.width)))
            return cv.foto(("icono_mando", mando_cache.dibujo(m), ancho), crear)
    return None


class Dialogo(_Aviso):
    ANCHO, ALTO = 480, 300
    T = ("aviso", "aviso_caja", "dlg")

    def __init__(self, v):
        self.tipo, self.opciones = "propio", []
        self._abrir(v)
        self.pintar()
        self._presentar(self.ANCHO, self.ALTO)
        if self.entrada:
            self.entrada.select_range(0, "end")

    # ---- piezas
    def fondo(self):
        cv = self.cv
        cv.borrar("dlg")
        cv.rr(self.M, self.M, self.ANCHO, self.ALTO, 18, fill=C["panel"], outline=C["line2"], tags=self.T)

    def tx(self, x, y, s, tam=13, color=None, peso="r", anchor="la", tags=()):
        return self.cv.tx(self.M + x, self.M + y, s, tam, color or C["txt"], peso, anchor, self.T + tuple(tags))

    def parrafo(self, x, y, w, s, tam=13, color=None, peso="r", centro=False):
        """Texto que se parte solo. → alto."""
        i = self.cv.create_text(self.M + x, self.M + y, text=s, width=w, anchor="n" if centro else "nw", font=F(tam, peso),
                                fill=color or C["txt2"], justify="center" if centro else "left", tags=self.T)
        b = self.cv.bbox(i)
        return b[3] - b[1]

    def pie(self, no, si, al_si, tipo="acc"):
        """«Cancelar» como texto y el botón principal, abajo a la derecha."""
        cv, y = self.cv, self.M + self.ALTO - 62
        w = round(cv.ancho_texto(si, 14, "sb")) + 40
        x = self.M + self.ANCHO - 28 - w
        if tipo == "peligro":
            _boton_peligro(cv, x, y, w, 40, si, al_si, self.T)
        else:
            cv.boton(x, y, w, 40, si, tipo, 14, al_clic=al_si, tags=self.T, apagado=tipo == "sec")
        self.enlace(x - 14 - cv.ancho_texto(no, 14, "sb") - self.M, self.ALTO - 42, no, self.cancelar)

    def enlace(self, x, yc, texto, al_clic):
        cv, w = self.cv, self.cv.ancho_texto(texto, 14, "sb")
        x, yc = x + self.M, yc + self.M
        entrar, salir = cv.capa_hover(x - 10, yc - 17, w + 20, 34, 10, (128, 128, 128), 40, self.T)
        cv.tx(x, yc, texto, 14, C["txt2"], "sb", "lm", tags=self.T)
        cv.zona(self.T, x - 10, yc - 17, x + w + 10, yc + 17, al_clic, entrar, salir)

    def chip_pulsando(self, x, yc, anchor="r"):
        cv, s = self.cv, "●  Lo estás pulsando"
        w = cv.ancho_texto(s, 11, "sb") + 18
        x = x + self.M - (w if anchor == "r" else w / 2)
        yc += self.M
        cv.brillo(x, yc - 11, w, 22, 8, C["acc"], 110, 6, tags=self.T)
        cv.rr(x, yc - 11, w, 22, 8, fill=C["acc"], tags=self.T)
        cv.tx(x + w / 2, yc, s, 11, C["sobre_acc"], "sb", "mm", tags=self.T)

    def cancelar(self):
        self._fin(None)


class _Nombre(Dialogo):
    ANCHO, ALTO = 480, 300

    def __init__(self, v, nombre, de_fabrica):
        self.nombre, self.de_fabrica = nombre, de_fabrica
        super().__init__(v)

    def pintar(self):
        self.fondo()
        cv = self.cv
        self.tx(28, 26, "Cambiar nombre", 21, peso="b")
        self.tx(28, 62, _corto(cv, f"Nombre de fábrica: {self.de_fabrica}", 420), 13, C["txt2"])
        cv.rr(self.M + 28, self.M + 96, 424, 44, 11, fill=C["card2"], outline=C["acc"], ancho=1.5, tags=self.T)
        self.var_txt = tk.StringVar(value=self.nombre)
        self.var_txt.trace_add("write", self._largo)
        e = tk.Entry(cv, textvariable=self.var_txt, font=F(15), bd=0, relief="flat", highlightthickness=0,
                     bg=C["hundido"] if C["tema"] == "tactil" else C["card2"], fg=C["txt"], insertbackground=C["txt"],
                     selectbackground=C["acc"], selectforeground=C["sobre_acc"])
        cv.create_window(self.M + 42, self.M + 118, window=e, anchor="w", width=396, height=28, tags=self.T)
        self.entrada = e
        self.tx(28, 152, "Sale en la tarjeta, el menú, la Ranura 1, Ajustes y Valores de fábrica.", 12, C["txt3"])
        self.enlace(28, 192, "↺ Volver al nombre de fábrica", lambda: self._fin(""))
        self.pie("Cancelar", "Guardar", self.aceptar)

    def _largo(self, *_):
        s = self.var_txt.get()
        if len(s) > lista_mandos.LARGO:
            self.var_txt.set(s[:lista_mandos.LARGO])

    def aceptar(self):
        self._fin(self.var_txt.get().strip())


class _Quitar(Dialogo):
    ANCHO, ALTO = 480, 260

    def __init__(self, v, nombre, n):
        self.nombre, self.n = nombre, n
        super().__init__(v)

    def pintar(self):
        self.fondo()
        cv = self.cv
        x, y = self.M + 50, self.M + 48
        cv.circ(x, y, 22, fill=avisos.mezcla(C["mal"], C["panel"], 0.8), tags=self.T)
        cv.icono("papelera", x, y, C["mal"], tags=self.T)
        self.tx(86, 48, _corto(cv, f"¿Quitar «{self.nombre}»?", 290, 21), 21, peso="b", anchor="lm")
        s1, s2 = textos_quitar(self.n)
        h = self.parrafo(28, 86, 424, s1)
        self.parrafo(28, 86 + h + 10, 424, s2)
        self.pie("Cancelar", "Quitar y borrar", self.aceptar, "peligro")

    def aceptar(self):
        self._fin(True)


def textos_quitar(n):
    que = "su perfil" if n == 1 else f"sus {n} perfiles"
    return (f"Se borra{'' if n == 1 else 'n'} {que} y toda su configuración. No se puede deshacer.",
            "El soporte del mando sigue en la app: si lo vuelves a añadir, empezará de cero.")


class _Vivo(Dialogo):
    """Diálogo que mira los mandos mientras está abierto (qué hay conectado y cuál se está pulsando)."""
    CADA = 120

    def __init__(self, v):
        self.e, self.sel, self.luz = v.e, None, {}
        self._clave = None
        super().__init__(v)
        self._mirar()

    def lista(self):
        raise NotImplementedError

    def _mirar(self):
        if self.cerrado or self.var.get():
            return
        ahora = time.monotonic()
        lista = self.lista()
        for a in lista:
            if self.e.pulsando(a.clave):
                self.luz[a.clave] = ahora
                self.sel = a.clave
        claves = [a.clave for a in lista]
        if self.sel not in claves:
            self.sel = claves[0] if len(claves) == 1 else None
        clave = (tuple(claves), self.sel, tuple(self.encendido(c) for c in claves),
                 tuple(mando_cache.hay_base("frente", 360, modelo=a.modelo) for a in lista))
        if clave != self._clave:
            self._clave = clave
            self.pintar()
        self.root.after(self.CADA, self._mirar)

    def encendido(self, clave):
        return time.monotonic() - self.luz.get(clave, -9) < DURA_PULSADO

    def elegir(self, clave):
        self.sel = clave
        self.pintar()

    def aceptar(self):
        if self.sel:
            self._fin(self.sel)


class _Anadir(_Vivo):
    ANCHO, ALTO = 660, 540
    CABEN, FILA_ALTA = 5, 69

    def __init__(self, v):
        self.desde = 0
        super().__init__(v)
        self.cv.bind("<MouseWheel>", self._rueda)

    def lista(self):
        return self.e.nuevos()

    def _rueda(self, ev):
        n = max(0, len(self.lista()) - self.CABEN)
        self.desde = max(0, min(n, self.desde + (-1 if ev.delta > 0 else 1)))
        self.pintar()

    def pintar(self):
        self.fondo()
        cv, lista = self.cv, self.lista()
        self.tx(28, 26, "Añadir un mando", 21, peso="b")
        if not lista:                               # se desenchufó mientras elegía
            self.parrafo(self.ANCHO / 2, 238, 560, "No hay ningún mando nuevo conectado.", centro=True)
            self.parrafo(self.ANCHO / 2, 260, 560, "Conecta el mando por cable o Bluetooth.", 13, C["txt"], "sb", True)
            return self.pie("Cerrar", "Añadir", self.aceptar, "sec")
        self.parrafo(28, 60, 604, "Mandos conectados que aún no tienen tarjeta. Pulsa un botón en tu mando y su fila se "
                                  "iluminará: así sabes cuál es.")
        self.desde = max(0, min(self.desde, len(lista) - self.CABEN))
        nombres = self._nombres(lista)
        for i, a in enumerate(lista[self.desde:self.desde + self.CABEN]):
            x, y, w = self.M + 28, self.M + 112 + i * self.FILA_ALTA, 604
            on = a.clave == self.sel
            cv.rr(x, y, w, 62, 12, fill=C["acc_suave"] if on else C["card2"], outline=C["acc"] if on else C["line"],
                  ancho=1.5 if on else 1, tags=self.T)
            ico = icono(cv, a.modelo)
            if ico:
                cv.poner(ico, x + 14, y + 31, tags=self.T, anchor="w")
            luz = self.encendido(a.clave)
            ancho = w - 88 - (150 if luz else 14)
            cv.tx(x + 88, y + 22, _corto(cv, nombres[a.clave], ancho, 15), 15, C["txt"], "sb", "lm", tags=self.T)
            cv.tx(x + 88, y + 42, _corto(cv, f"{serie_o_puerto(a)} · {VIA.get(a.conexion, a.conexion)}", ancho, 12), 12, C["txt3"],
                  anchor="lm", tags=self.T)
            if luz:
                self.chip_pulsando(28 + w - 14, 112 + i * self.FILA_ALTA + 31)
            cv.zona(self.T, x, y, x + w, y + 62, lambda c=a.clave: self.elegir(c))
        if len(lista) > self.CABEN:
            quedan = len(lista) - self.CABEN - self.desde
            self.tx(28, 470, f"▼ {quedan} más con la rueda" if quedan else "▲ Más arriba con la rueda", 11, C["acc2"], "sb")
        self.tx(28, 498, "El nombre se puede cambiar luego (clic derecho en la tarjeta).", 12, C["txt3"], anchor="lm")
        self.pie("Cancelar", "Añadir", self.aceptar, "acc" if self.sel else "sec")

    def _nombres(self, lista):
        """El nombre con el que se añadiría cada uno («DualShock 4 (2)»…)."""
        usados, out = {"mandos": dict(self.e.cfg["mandos"])}, {}
        for a in lista:
            n = lista_mandos.nombre_nuevo(usados, a)
            out[a.clave] = n
            usados["mandos"]["#" + a.clave] = {"nombre": n}
        return out


class _AnadirVacio(_Vivo):
    """F03: no hay ninguno nuevo. En cuanto se conecta uno, se pasa solo a la lista."""
    ANCHO, ALTO = 480, 340

    def lista(self):
        nuevos = self.e.nuevos()
        if nuevos and not self.var.get():
            self._fin("otra")
        return []

    def pintar(self):
        self.fondo()
        cv = self.cv
        self.tx(28, 26, "Añadir un mando", 21, peso="b")
        ico = icono(cv, "vacio", 150)
        if ico:
            cv.poner(ico, self.M + 240, self.M + 134, tags=self.T, anchor="center")
        self.parrafo(240, 197, 424, "No hay ningún mando nuevo conectado.", centro=True)
        self.parrafo(240, 216, 424, "Conecta el mando por cable o Bluetooth y vuelve a pulsar.", 13, C["txt"], "sb", True)
        self.pie("Cerrar", "Buscar otra vez", self.buscar)

    def buscar(self):
        self.e.buscar_ya()
        self.lista()

    aceptar = buscar


class _Cual(_Vivo):
    ANCHO, ALTO = 560, 470

    def __init__(self, v, tarjeta, aparatos):
        self.tarjeta, self.aparatos = tarjeta, aparatos[:3]
        super().__init__(v)

    def lista(self):
        return self.aparatos

    def pintar(self):
        self.fondo()
        cv, n = self.cv, len(self.aparatos)
        nombre = _corto(cv, self.e.nombre_de(self.tarjeta), 260)
        self.tx(28, 26, "¿Cuál es tu mando?", 21, peso="b")
        self.parrafo(28, 60, 504, texto_cual(nombre, self.aparatos))
        w = (504 - 16 * (max(n, 2) - 1)) / max(n, 2)
        x0 = 28 if n > 1 else 28 + (504 - w) / 2
        base = modelos.nombre(self.aparatos[0].modelo)
        for i, a in enumerate(self.aparatos):
            x, on = x0 + i * (w + 16), a.clave == self.sel
            cv.rr(self.M + x, self.M + 120, w, 143, 14, fill=C["acc_suave"] if on else C["card2"],
                  outline=C["acc"] if on else C["line"], ancho=1.5 if on else 1, tags=self.T)
            ico = icono(cv, a.modelo)
            if ico:
                cv.poner(ico, self.M + x + w / 2, self.M + 155, tags=self.T, anchor="center")
            self.tx(x + w / 2, 192, _corto(cv, base if i == 0 else f"{base} ({i + 1})", w - 20, 14), 14, peso="sb", anchor="mm")
            self.tx(x + w / 2, 211, _corto(cv, serie_o_puerto(a), w - 12, 11), 11, C["txt3"], anchor="mm")
            if self.encendido(a.clave):
                self.chip_pulsando(x + w / 2, 238, "c")
            cv.zona(self.T, self.M + x, self.M + 120, self.M + x + w, self.M + 263, lambda c=a.clave: self.elegir(c))
        cv.rr(self.M + 28, self.M + 281, 504, 46, 12, fill=C["card2"], outline=C["line"], tags=self.T)
        cv.brillo(self.M + 44, self.M + 298, 12, 12, 6, C["acc"], 160, 5, tags=self.T)
        cv.circ(self.M + 50, self.M + 304, 6, fill=C["acc"], tags=self.T)
        self.tx(68, 304, _corto(cv, f"Pulsa cualquier botón en el mando que usas como «{nombre}».", 450), 13, peso="sb", anchor="lm")
        self.parrafo(28, 339, 504, "Solo pasa con mandos sin número de serie y cuando hay dos iguales." if n > 1 else
                     "Si es otro mando, pulsa «Ahora no» y añádelo con «+».", 12, C["txt3"])
        self.pie("Ahora no", "Es este", self.aceptar, "acc" if self.sel else "sec")


def texto_cual(nombre, aparatos):
    if len(aparatos) > 1:
        cuantos = {2: "dos", 3: "tres"}.get(len(aparatos), str(len(aparatos)))
        return (f"Hay {cuantos} «{nombre}» conectados y no tienen número de serie, así que la app no sabe cuál es cuál.")
    if aparatos[0].conexion == "receptor":
        return f"Hay un receptor conectado y la app no sabe de cuál de tus mandos es. ¿Es el de «{nombre}»?"
    return f"Hay un mando igual que «{nombre}» en otro puerto y no tiene número de serie: la app no sabe si es el mismo."


class _Oferta(Dialogo):
    """X0: al añadir un mando que la app no conoce."""
    ANCHO, ALTO = 520, 470

    def __init__(self, v, nombre):
        self.nombre = nombre
        super().__init__(v)

    def pintar(self):
        self.fondo()
        cv = self.cv
        self.tx(28, 26, "Vamos a conocer tu mando", 21, peso="b")
        h = self.parrafo(28, 60, 464, texto_oferta(_corto(cv, self.nombre, 260)))
        ico = icono(cv, "generico", 240)
        if ico:
            cv.poner(ico, self.M + 260, self.M + 60 + h + 104, tags=self.T, anchor="center")
        self.parrafo(28, 338, 464, "Si un botón no existe en tu mando, pulsa «Saltar». Puedes repetirlo cuando quieras desde Botones.", 12, C["txt3"])
        self.pie("Ahora no", "Empezar", self.aceptar)

    def aceptar(self):
        self._fin(True)


class _Giro(Dialogo):
    """C2: 3 segundos con el mando quieto. Si se mueve, vuelve a empezar solo."""
    ANCHO, ALTO = 480, 420

    def __init__(self, v):
        self.m, self._p = v.e.movimiento(), None
        self.m.recalibrar()
        super().__init__(v)
        self._mirar()

    def _mirar(self):
        if self.cerrado or self.var.get():
            return
        self.m = self.v.e.movimiento()
        if not self.m.midiendo:
            self._fin(True)
            return
        p = round(self.m.avance * 60)
        if p != self._p:
            self._p = p
            self.pintar()
        self.root.after(40, self._mirar)

    def pintar(self):
        import math
        from pag_movimiento import _arco
        self.fondo()
        cv = self.cv
        self.tx(28, 26, "Recalibrar el giroscopio", 21, peso="b")
        self.parrafo(28, 60, 424, "Deja el mando quieto sobre la mesa. Así la mira no se mueve sola.")
        x, y = self.M + 240, self.M + 182
        cv.circ(x, y, 67, outline=C["line2"], ancho=10, tags=self.T)
        g = int(self.m.avance * 359)
        if g > 3:
            cv.poner(cv.foto(("arco_giro", g, C["acc"]), lambda: _arco(62, 10, g, C["acc"])), x, y, tags=self.T, anchor="center")
        cv.tx(x, y, f"{max(1, math.ceil(3 * (1 - self.m.avance)))} s", 26, C["txt"], "b", "mm", tags=self.T)
        self.parrafo(240, 268, 420, "Se hace solo cada vez que conectas el mando; esto es por si la mira se desvía.", 12, C["txt3"], centro=True)
        self.pie("Cancelar", "Midiendo…", lambda: None, "sec")

    def aceptar(self):
        pass


def texto_oferta(nombre):
    return (f"«{nombre}» no está en la lista de mandos conocidos. Para que cada botón haga lo que esperas, pulsa los botones "
            "que te vayamos pidiendo. Tardas unos 2 minutos.")


# ================================================================================================ uso
def _pedir(v, tipo, titulo, texto, crear, **datos):
    if avisos.responder is not None:
        return avisos.responder(tipo, titulo, texto, **datos)
    if getattr(v.cv, "modal", None):
        return None
    return crear().esperar()


def cambiar_nombre(v, nombre, de_fabrica):
    return _pedir(v, "nombre", "Cambiar nombre", f"Nombre de fábrica: {de_fabrica}", lambda: _Nombre(v, nombre, de_fabrica),
                  inicial=nombre)


def quitar_mando(v, nombre, n_perfiles):
    return bool(_pedir(v, "quitar", f"¿Quitar «{nombre}»?", "\n\n".join(textos_quitar(n_perfiles)),
                       lambda: _Quitar(v, nombre, n_perfiles)))


def anadir(v):
    while True:
        r = _pedir(v, "anadir", "Añadir un mando", "", lambda: _Anadir(v) if v.e.nuevos() else _AnadirVacio(v))
        if r != "otra":
            return r


def recalibrar_giro(v):
    return bool(_pedir(v, "giro", "Recalibrar el giroscopio", "", lambda: _Giro(v)))


def ofrecer_asistente(v, nombre):
    return bool(_pedir(v, "oferta", "Vamos a conocer tu mando", texto_oferta(nombre), lambda: _Oferta(v, nombre)))


def cual_es(v, tarjeta, aparatos):
    return _pedir(v, "cual", "¿Cuál es tu mando?", texto_cual(v.e.nombre_de(tarjeta), aparatos),
                  lambda: _Cual(v, tarjeta, aparatos), tarjeta=tarjeta, aparatos=aparatos)


