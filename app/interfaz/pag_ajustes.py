"""Pantalla «Ajustes»: dos vistas (arriba a la derecha) y los valores de fábrica del perfil activo (panel).
- «Aspecto»: 3 temas, oscuro / claro y ventana / pantalla completa (comunes a todos los mandos).
- «Mandos»: copiar un perfil de un mando a otro (lo que el otro no tiene no se copia) y exportar / importar el perfil
  activo de la pestaña en un archivo .json.

Valores de fábrica (con pregunta antes, solo en el perfil activo, se guardan al momento):
- del mando: Botones (cada uno lo suyo; M1 → L3, M2 → R3), Palancas (zona muerta 5 %, máximo 96 %, círculo),
  Gatillos, Vibración y Capa Shift (apagada y sin cambios). NO toca Macros ni PS4/Xbox.
- de Mando como teclado: teclas sin configurar y desactivado.
- de Teclado y ratón: Teclado y Ratón sin asignaciones; los ajustes (velocidad, umbral…) a su valor normal.
"""
from PIL import Image, ImageDraw, ImageFilter, ImageTk

import os
from tkinter import filedialog

import apartados
import datos
import aviso_legal
import idioma
import informe
import marca
import primera_vez
import zoom
import mando_cache
import modelos
import tema
from avisos import _corto as corto
from pagina_base import PH, PY, X0, Y0, Pagina
from tema import C, NOMBRE_TEMA, PANEL_W, TEMAS, rgba

DESCRIPCION = {"tactil": "Piezas en relieve que se hunden al elegirlas.",
               "instrumento": "Plano, con líneas finas y subrayados.",
               "plano": "Azul con rejilla, ámbar y cian."}
MW, MH = 204, 105                        # miniatura


def fabrica_mando(modelo="d10"):
    """[(apartado, ruta, valor)] de «Valores de fábrica del mando» (solo los botones que tiene ese mando)."""
    return [("botones", ("botones",), {k: datos.boton_defecto(k, modelo) for k in modelos.botones(modelo)}),
            ("botones", ("cruceta",), datos.cruceta_defecto()),
            ("botones", ("combos",), []),
            ("palancas", ("palancas",), {"izq": datos.palanca_defecto(), "der": datos.palanca_defecto()}),
            ("palancas", ("cambiar_palancas",), False),
            ("gatillos", ("gatillos",), {"izq": datos.gatillo_defecto(), "der": datos.gatillo_defecto()}),
            ("vibracion", ("vibracion",), datos.vibracion_defecto()),
            ("shift", ("shift",), datos.shift_defecto(modelo))]


def fabrica_como_teclado(modelo="d10"):
    ct = datos.como_teclado_defecto(modelo)
    ct["activo"] = False
    ct["teclas"] = {k: "nada" for k in ct["teclas"]}
    return [("como_teclado", ("como_teclado",), ct)]


def fabrica_kbm():
    base = datos.kbm_defecto()
    vacios = {"teclas": {}, "bloquear": {}, "raton": {"izq": "nada", "mover": "nada"}}
    return ([("teclado", ("kbm", c), vacios.get(c, base[c])) for c in apartados.KBM_TECLADO] +
            [("raton", ("kbm", c), vacios.get(c, base[c])) for c in apartados.KBM_RATON])


def aplicar_fabrica(e, cambios):
    """Pone los valores en el borrador y guarda SOLO esos apartados (el resto del perfil no se toca)."""
    antes = getattr(e, "apartado", None)
    hechos = []
    for ap, ruta, valor in cambios:
        e.apartado = ap
        e.poner(ruta, valor)
        if ap not in hechos:
            hechos.append(ap)
    for ap in hechos:
        e.guardar(ap)
    e.apartado = antes


# ================================================================================================ archivos (.json)
def pedir_guardar(titulo, inicial):
    """Diálogo de Windows para guardar; devuelve la ruta o "" (las pruebas lo cambian)."""
    return filedialog.asksaveasfilename(title=idioma.t(titulo), initialfile=inicial, defaultextension=".json",
                                        filetypes=[(idioma.t("Perfil de Control D10"), "*.json")])


def pedir_abrir(titulo):
    return filedialog.askopenfilename(title=idioma.t(titulo), filetypes=[(idioma.t("Perfil de Control D10"), "*.json")])


def _nombre_archivo(texto):
    return "".join(c if c.isalnum() or c in " -_()" else "_" for c in texto).strip() or "perfil"


def exportar_activo(v):
    """Exporta el perfil activo del mando de la pestaña (Ajustes → Exportar… y «Exportar» del menú lateral)."""
    e = v.e
    if not v.preguntar_guardar():                # se exporta lo guardado: antes, guardar o descartar lo que haya
        return
    m, nombre = e.pestana(), e.perfil()
    ruta = pedir_guardar("Exportar perfil", f"{_nombre_archivo(nombre)} ({e.nombre_de(m)}).json")
    if not ruta:
        return
    try:
        e.exportar_perfil(m, nombre, ruta)
    except OSError as err:
        return v.toast(f"No se pudo guardar: {err.strerror or err}")
    v.toast(f"Perfil «{nombre}» exportado a {os.path.basename(ruta)}.")


class PaginaAjustes(Pagina):
    APARTADO = None

    def __init__(self, v):
        super().__init__(v)
        self.vista = self.e.ui().get("ajustes_vista", "aspecto")
        otro = next((m for m in self.e.orden() if m != self.mando), self.mando)
        self.de = (otro, self.e._mando(otro)["perfil"])      # copiar de: (tarjeta, perfil)
        self.a = self.mando                      # copiar a: tarjeta (siempre como perfil nuevo)

    def poner_vista(self, vista):
        self.vista = vista
        self.e.guardar_ui(ajustes_vista=vista)
        self.v.dibujar_pagina()

    ver_aspecto = False                          # sin mandos: «Cambiar el aspecto de la app» (hasta salir de Ajustes)

    def dibujar_vacio(self):
        """Usuario nuevo: nada aparece solo."""
        primera_vez.dibujar(self)

    def tick(self, ent):
        if not self.mando and not self.ver_aspecto:
            primera_vez.tick(self)

    F = staticmethod(tema.F)

    def _aspecto_sin_mandos(self):
        self.ver_aspecto = True
        self.cv.borrar("pag")
        self.titulo("Ajustes", "El aspecto de la app.")
        self.cv.boton(800, Y0 + 2, 164, 34, "+ Añadir mando", "acc", 13, tags="pag", al_clic=self.v.anadir_mando)
        self.dibujar_aspecto()

    def dibujar(self):
        cv = self.cv
        if not self.mando:
            return self.dibujar_vacio()
        self.titulo("Ajustes", "El aspecto de la app y la configuración de cada mando.")
        vistas = ["aspecto", "mandos"]
        cv.segmentado(772, Y0 + 2, ["Aspecto", "Mandos"], vistas.index(self.vista) if self.vista in vistas else 0, 92,
                      tags="pag", al_elegir=lambda i: self.poner_vista(vistas[i]))
        if self.vista == "mandos":
            self.dibujar_mandos()
        else:
            self.dibujar_aspecto()
        self.panel_fondo()
        self.dibujar_panel()

    def dibujar_aspecto(self):
        cv = self.cv
        self.seccion(250, Y0 + 64, "Tema")
        self._fotos = []
        x = 250
        for t in TEMAS:
            self._tarjeta_tema(x, Y0 + 88, t)
            x += 236
        self.seccion(250, Y0 + 312, "Modo")
        cv.segmentado(250, Y0 + 336, ["Oscuro", "Claro"], 0 if C["nombre"] == "oscuro" else 1, 110, tags="pag",
                      al_elegir=lambda i: self.v.poner_tema(C["tema"], ("oscuro", "claro")[i]))
        cv.tx(250, Y0 + 396, "La luna de arriba también cambia entre oscuro y claro.", 12, C["txt2"], tags="pag")
        self.seccion(600, Y0 + 312, "Pantalla")
        cv.segmentado(600, Y0 + 336, ["Ventana", "Pantalla completa"], 1 if self.v.completa else 0, 150, tags="pag",
                      al_elegir=lambda i: self.v.poner_pantalla(i == 1))
        cv.tx(600, Y0 + 396, "También con la tecla F11.", 12, C["txt2"], tags="pag")
        self.seccion(250, Y0 + 432, "Idioma / Language")
        idiomas = list(idioma.NOMBRES)
        cv.segmentado(250, Y0 + 456, [idioma.NOMBRES[i] for i in idiomas], idiomas.index(idioma.actual()), 110, tags="pag",
                      al_elegir=lambda i: self.v.poner_idioma(idiomas[i]))
        self.seccion(600, Y0 + 432, "¿Algo falla?")
        cv.boton(600, Y0 + 458, 150, 38, "Copiar informe", "sec", 13, tags="pag", al_clic=self.copiar_informe)
        cv.boton(760, Y0 + 458, 104, 38, "Acerca de", "sec", 13, tags="pag", al_clic=lambda: aviso_legal.acerca(self.v))
        cv.tx(878, Y0 + 477, f"Versión {marca.VERSION}", 12, C["txt3"], anchor="lm", tags="pag")
        cv.tx(250, Y0 + 516, "Todo esto se guarda solo y vale para todos los perfiles y todos los mandos.", 12, C["txt3"], tags="pag")

    def copiar_informe(self):
        """Lo que hace falta para entender un fallo, al portapapeles (sin datos personales: ver informe.py)."""
        self.v.root.clipboard_clear()
        self.v.root.clipboard_append(informe.hacer(self.v))
        self.v.toast("Informe copiado: pégalo donde cuentes el fallo. No lleva datos personales.")

    # ----------------------------------------------------------------- vista «Mandos»
    def dibujar_mandos(self):
        cv = self.cv
        cv.borrar("mandos")
        t = ("mandos", "pag")
        x0, w = 236, 730
        y = Y0 + 58
        letras = self.modelo == "switchpro"         # con la tarjeta de las letras de Nintendo, todo más junto
        cv.rr(x0, y, w, 190 if letras else 200, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(x0 + 22, y + 18, "Copiar configuración a otro mando", 16, C["txt"], "b", tags=t)
        cv.tx(x0 + 22, y + 46, "Cada mando tiene sus perfiles. Aquí copias uno de un mando a otro; el original no cambia.",
              12, C["txt2"], tags=t)
        de_m, de_p = self.de
        self.campo(x0 + 22, y + 92, 250, f"{self.e.nombre_de(de_m)} · {de_p}", self._opciones_de, etiqueta="De", tags=t,
                   apagado=self.bloq)
        cv.tx(x0 + 290, y + 111, "→", 18, C["txt2"], anchor="mm", tags=t)
        self.campo(x0 + 308, y + 92, 250, f"{self.e.nombre_de(self.a)} · perfil nuevo", self._opciones_a, etiqueta="A" if idioma.actual() == "es" else "To",
                   tags=t, apagado=self.bloq)
        cv.boton(x0 + 576, y + 92, 120, 38, "Copiar", "acc", 13, tags=t, apagado=self.bloq, al_clic=self.copiar)
        if de_m == self.a:
            nota = "Se crea una copia del perfil en el mismo mando."
        elif self.e.modelo(de_m) == self.e.modelo(self.a):
            nota = "Mismo modelo: se copia todo tal cual."
        else:
            falta = modelos.que_no_tiene(self.e.modelo(de_m), self.e.modelo(self.a))
            nota = (f"Lo que el {corto(cv, self.e.nombre_de(self.a), 180, 12)} no tiene ({falta}) no se copia. Lo demás pasa tal cual."
                    if falta else "Todo pasa tal cual.")
        self.info(x0 + 22, y + 146, w - 44, nota, tags=t)
        y += 200 if letras else 216
        cv.rr(x0, y, w, 86, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(x0 + 22, y + 18, "Exportar e importar", 16, C["txt"], "b", tags=t)
        cv.tx(x0 + 22, y + 46, f"Guarda el perfil activo del {corto(cv, self.nombre, 200, 12)} en un archivo, o carga uno.",
              12, C["txt2"], tags=t)
        cv.boton(x0 + w - 252, y + 24, 112, 38, "Exportar…", "sec", 13, tags=t, al_clic=self.exportar)
        cv.boton(x0 + w - 130, y + 24, 108, 38, "Importar…", "sec", 13, tags=t, apagado=self.bloq,
                 al_clic=self.importar)
        if letras:
            self.dibujar_letras(x0, y + 94, w, t)
        elif datos.CAMBIO_PERFIL_DISPONIBLE:      # desactivada: no se dibuja
            self.dibujar_cambio_perfil(x0, y + 102, w, t)

    # ----------------------------------------------------------------- Switch Pro: por sitio o por letra
    def dibujar_letras(self, x0, y, w, t):
        cv = self.cv
        cv.rr(x0, y, w, 190, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(x0 + 20, y + 12, f"Botones A, B, X, Y del {corto(cv, self.nombre, 260, 16)}", 16, C["txt"], "b", tags=t)
        cv.tx(x0 + 20, y + 37, "Nintendo los tiene cambiados de sitio respecto a Xbox. Elige qué recibe el juego.", 12, C["txt2"], tags=t)
        ahora = self.e.letras()
        for i, (valor, titulo, sub, pares) in enumerate((
                ("sitio", "Como Xbox 360", "Cada botón según su sitio", ("XY", "AB", "BA", "YX")),
                ("letra", "Como Switch Pro", "Cada botón según su letra", ("XX", "AA", "BB", "YY")))):
            x, yy, ww, on = x0 + 20 + i * 352, y + 62, 338, ahora == valor
            hund = cv._tag_hundir()
            tt = (*t, hund)
            cv.rr(x, yy, ww, 114, 12, fill=C["acc_suave"] if on else C["card2"], outline=C["acc"] if on else C["line"], ancho=1.5 if on else 1, tags=tt)
            for (dx, dy), par in zip(((52, 22), (82, 57), (52, 92), (22, 57)), pares):       # arriba, derecha, abajo, izquierda
                cv.circ(x + dx + 6, yy + dy, 14, fill=C["pozo"], outline=C["line2"], tags=tt)
                cv.tx(x + dx + 6, yy + dy, par[0], 13, C["txt"], "b", "mm", tags=tt)
            cv.tx(x + 118, yy + 24, titulo, 14, C["txt"], "sb", tags=tt)
            cv.tx(x + 118, yy + 46, sub, 12, C["txt3"], tags=tt)
            if on:
                cv.rr(x + 118, yy + 70, 62, 22, 8, fill=C["acc"], tags=tt)
                cv.tx(x + 149, yy + 81, "Elegido", 11, C["sobre_acc"], "sb", "mm", tags=tt)
            else:
                cv.zona(tt, x, yy, x + ww, yy + 114, lambda v=valor: self.poner_letras(v), hundir=hund)
            for j, (a, b) in enumerate(pares):
                cv.tx(x + ww - 58, yy + 24 + j * 22, a, 12, C["txt2"], anchor="lm", tags=tt)
                cv.tx(x + ww - 42, yy + 24 + j * 22, "→", 12, C["txt3"], anchor="lm", tags=tt)
                cv.tx(x + ww - 24, yy + 24 + j * 22, b, 12, C["txt"], "b", "lm", tags=tt)

    def poner_letras(self, valor):
        self.e.poner_letras(valor)
        self.dibujar_mandos()
        self.v.toast("Cada botón hace lo de su sitio, como en un Xbox." if valor == "sitio" else "Cada botón hace lo de su letra.")

    # ----------------------------------------------------------------- cambiar de perfil con el mando
    def dibujar_cambio_perfil(self, x0, y, w, t):
        cv = self.cv
        cp = self.e.cambio_perfil() if hasattr(self.e, "cambio_perfil") else datos.cambio_perfil_defecto()
        on = cp["activo"]
        cv.rr(x0, y, w, 150, 16, fill=C["card"], outline=C["acc_borde"] if on else C["line"], tags=t)
        cv.tx(x0 + 22, y + 18, "Cambiar de perfil con el mando", 16, C["txt"], "b", tags=t)
        cv.interruptor(x0 + w - 64, y + 16, on, tags=t, al_clic=lambda: self._poner_cambio(activo=not on))
        col = C["txt2"] if on else C["txt3"]
        fila = y + 64
        cv.tx(x0 + 22, fila, "Mantén", 13, col, "sb", "lm", tags=t)
        botones = datos.BOTONES_CAMBIO[self.modelo]
        boton = cp["boton"] if cp["boton"] in botones else botones[0]
        self.campo(x0 + 80, fila - 17, 112, datos.FISICO.get(boton, boton),
                   lambda: [(datos.FISICO.get(k, k), lambda k=k: self._poner_cambio(boton=k)) for k in botones],
                   h=34, tags=t, apagado=not on,
                   al_bloqueado=lambda: self.v.toast("Activa primero «Cambiar de perfil con el mando»."))
        x = x0 + 206
        for txt, chip in (("y pulsa", None), (None, "LB"), ("perfil anterior  ·", None), (None, "RB"),
                          ("perfil siguiente", None)):
            if chip:
                cv.rr(x, fila - 14, 40, 28, 9, fill=C["card2"], outline=C["line"], tags=t)
                cv.tx(x + 20, fila, chip, 13, C["txt"] if on else C["txt3"], "sb", "mm", tags=t)
                x += 50
            else:
                cv.tx(x, fila, txt, 13, col, "sb", "lm", tags=t)
                x += cv.ancho_texto(txt, 13, "sb") + 10
        nombre = datos.FISICO.get(boton, boton)
        cv.create_text(x0 + 22, y + 96, anchor="nw", width=430, font=("Segoe UI", -11), fill=C["txt3"], tags=t,
                       text=f"Mientras mantienes {nombre}, el juego no lo recibe. Si lo sueltas sin pulsar LB ni RB, "
                            f"{nombre} se manda normal. Funciona con el juego delante.")
        cv.tx(x0 + w - 84, y + 112, "Vibración corta al cambiar", 13, C["txt"] if on else C["txt3"], "sb", "rm",
              tags=t)
        cv.interruptor(x0 + w - 64, y + 100, cp["vibrar"], tags=t, apagado=not on,
                       al_clic=lambda: self._poner_cambio(vibrar=not cp["vibrar"]))

    def _poner_cambio(self, **cambios):
        self.e.poner_cambio_perfil(**cambios)
        self.dibujar_mandos()
        if cambios.get("activo"):
            self.v.toast("Listo: mantén el botón elegido y pulsa LB o RB para cambiar de perfil.")

    def _opciones_de(self):
        ops = []
        for m in self.e.orden():
            for n in self.e.cfg["mandos"][m]["perfiles"]:
                ops.append((f"{self.e.nombre_de(m)} · {n}", lambda m=m, n=n: self._poner(de=(m, n))))
        return ops

    def _opciones_a(self):
        return [(f"{self.e.nombre_de(m)} · perfil nuevo", lambda m=m: self._poner(a=m)) for m in self.e.orden()]

    def _poner(self, de=None, a=None):
        self.de = de or self.de
        self.a = a or self.a
        self.dibujar_mandos()

    def copiar(self):
        if self.bloq:
            return self.aviso_bloqueo()
        de_m, de_p = self.de
        if (de_m, de_p) == (self.mando, self.e.perfil()) and not self.v.preguntar_guardar():
            return
        try:
            n = self.e.copiar_perfil(de_m, de_p, self.a, de_p)
        except ValueError as err:
            return self.v.toast(str(err))
        if self.a == self.mando:
            self.v.lista_perfiles()
        self.v.toast(f"Copiado al {self.e.nombre_de(self.a)} como «{n}».")

    def exportar(self):
        exportar_activo(self.v)

    def importar(self):
        if self.bloq:
            return self.aviso_bloqueo()
        ruta = pedir_abrir(f"Importar un perfil al {self.nombre}")
        if not ruta:
            return
        try:
            n = self.e.importar_perfil(self.mando, ruta)
        except ValueError as err:
            return self.v.toast(f"{err}.")
        self.v.lista_perfiles()
        self.v.toast(f"Importado al {self.nombre} como «{n}».")

    def _tarjeta_tema(self, x, y, t):
        cv = self.cv
        w, h = 224, 196
        on = C["tema"] == t
        hund = cv._tag_hundir()
        tags = ("pag", hund)
        cv.rr(x, y, w, h, 16, fill=C["acc_suave"] if on else C["card"],
              outline=C["acc"] if on else C["line"], ancho=1.5 if on else 1, tags=tags)
        entrar = salir = None
        if not on:
            entrar, salir = cv.capa_hover(x, y, w, h, 16, C["acc"], 26, tags)
        foto = ImageTk.PhotoImage(miniatura(t, C["nombre"]))
        self._fotos.append(foto)
        cv.poner(foto, x + 10, y + 10, tags=tags)
        cv.tx(x + 14, y + 136, NOMBRE_TEMA[t], 15, C["acc2"] if on else C["txt"], "b", tags=tags)
        if t == "tactil":
            cv.tx(x + w - 14, y + 138, "por defecto", 11, C["txt3"], anchor="ra", tags=tags)
        cv.create_text(x + 14, y + 160, text=DESCRIPCION[t], anchor="nw", width=w - 28, font=tema.F(12),
                       fill=C["txt2"], tags=tags)
        if on:
            cv.circ(x + w - 22, y + 22, 9, fill=C["acc"], tags=tags)
            cv.ln([(x + w - 26, y + 22), (x + w - 23, y + 25), (x + w - 18, y + 19)], C["sobre_acc"], 2, tags=tags)
        else:
            cv.zona(tags, x, y, x + w, y + h, lambda: self.v.poner_tema(t, C["nombre"]), entrar, salir,
                    onda=(16, rgba(C["acc2"])[:3], 50), hundir=hund)

    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        cv.tx(X0 + 20, PY + 18, "Valores de fábrica", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, corto(cv, f"Solo el perfil «{self.e.perfil()}» del {self.nombre}", PANEL_W - 130, 12) + ". Pregunta antes.",
              12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        y = PY + 94
        bloques = [
            ("Del " + corto(cv, self.nombre, PANEL_W - 80, 14), "Botones, palancas, gatillos, vibración y capa Shift como venían. "
                                                   "No toca las macros ni PS4 / Xbox.",
             "Valores de fábrica del " + corto(cv, self.nombre, 130), self.fab_mando),
            ("Mando como teclado", "Todas las teclas sin configurar y la función desactivada.",
             "Valores de fábrica de Mando como teclado", self.fab_como_teclado),
            ("Teclado y ratón → mando", "Teclado y ratón sin asignaciones. Velocidad, umbral… a su valor normal.",
             "Valores de fábrica de Teclado y ratón", self.fab_kbm),
        ]
        for titulo, desc, boton, f in bloques:
            cv.tx(X0 + 20, y, titulo, 14, C["txt"], "sb", tags=t)
            d = cv.create_text(X0 + 20, y + 22, text=desc, anchor="nw", width=PANEL_W - 40, font=tema.F(12),
                               fill=C["txt2"], tags=t)
            y = cv.bbox(d)[3] + 12
            cv.boton(X0 + 20, y, PANEL_W - 40, 40, boton, "sec", 13, tags=t, al_clic=f, apagado=self.bloq)
            y += 64
        if {modelos.ficha(self.e.modelo(i)).familia for i in self.e.orden()} & {"ds4", "dualsense", "switch"}:
            self.info(X0 + 20, PY + PH - (142 if self.bloq else 92), PANEL_W - 40, "¿Botones dobles en un juego de Steam? Desactiva Steam Input para "
                                                                                    "este juego: Propiedades → Mando.", tags=t)
        if self.bloq:
            self.info(X0 + 20, PY + PH - 84, PANEL_W - 40, "Con el mando en modo normal los perfiles no se pueden "
                                                           "cambiar. Pulsa «Aplicar a Ranura 1».", tags=t)

    # ----------------------------------------------------------------- valores de fábrica
    def _hacer(self, titulo, texto, cambios, hecho):
        if self.bloq:
            return self.aviso_bloqueo()
        if not self.confirmar(titulo, texto):
            return
        aplicar_fabrica(self.e, cambios)
        self.v.toast(hecho)

    def fab_mando(self):
        p, nombre = self.e.perfil(), self.nombre
        self._hacer(f"Valores de fábrica del {nombre}",
                    f"¿Poner el {nombre} de fábrica en el perfil «{p}»?\n\nBotones, palancas, gatillos, vibración y "
                    "capa Shift vuelven a como venían (la capa Shift, apagada). Las macros y PS4 / Xbox no se tocan.",
                    fabrica_mando(self.modelo), f"{nombre} de fábrica en el perfil «{p}».")

    def fab_como_teclado(self):
        p = self.e.perfil()
        self._hacer("Valores de fábrica de Mando como teclado",
                    f"¿Dejar «Mando como teclado» sin configurar en el perfil «{p}»?\n\nSe borran sus teclas y se "
                    "desactiva. El botón «Valores predeterminados» de esa pantalla sigue ahí.",
                    fabrica_como_teclado(self.modelo), f"Mando como teclado de fábrica en el perfil «{p}».")

    def fab_kbm(self):
        p = self.e.perfil()
        self._hacer("Valores de fábrica de Teclado y ratón",
                    f"¿Dejar Teclado y Ratón sin configurar en el perfil «{p}»?\n\nSe borran sus asignaciones; la "
                    "velocidad, el umbral y lo demás vuelven a su valor normal.",
                    fabrica_kbm(), f"Teclado y ratón de fábrica en el perfil «{p}».")


# ================================================================================================ miniaturas
_CACHE = {}


def miniatura(t, modo):
    """Dibujo pequeño de la app con los colores y formas de un tema (para elegirlo)."""
    clave = (t, modo)
    if clave in _CACHE:
        return _CACHE[clave]
    P = tema.PALETAS[(t, modo)]
    k = 3
    w, h = MW * k, MH * k
    im = Image.new("RGBA", (w, h), rgba(P["bg"]))
    d = ImageDraw.Draw(im)
    if t == "tactil":
        capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(capa).ellipse([w * 0.1, -h * 0.6, w * 1.0, h * 0.45], fill=rgba(P["brillo_arriba"], 255))
        im.alpha_composite(capa.filter(ImageFilter.GaussianBlur(14 * k)))
        d = ImageDraw.Draw(im)
    elif t == "plano":
        for gx in range(0, w, 6 * k):
            d.line([(gx, 0), (gx, h)], fill=rgba(P["reja"]))
        for gy in range(0, h, 6 * k):
            d.line([(0, gy), (w, gy)], fill=rgba(P["reja"]))
    rad = {"tactil": 4, "instrumento": 2, "plano": 1}[t] * k

    def caja(x0, y0, x1, y1, rol="card", sel=False):
        box = [x0 * k, y0 * k, x1 * k, y1 * k]
        if t == "tactil":
            if rol == "hundido" or sel:
                d.rounded_rectangle(box, rad, fill=rgba(P["hundido"]),
                                    outline=rgba(P["acc"]) if sel else None, width=k if sel else 0)
            else:
                sombra = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                ImageDraw.Draw(sombra).rounded_rectangle([box[0], box[1] + 2 * k, box[2], box[3] + 2 * k], rad,
                                                         fill=tuple(P["sombra"]) + (P["sombra_a"],))
                im.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(2 * k)))
                ImageDraw.Draw(im).rounded_rectangle(box, rad, fill=rgba(P["alto1"]))
        else:
            fill = P["acc_suave"] if sel else (P["card2"] if rol == "hundido" else P["card"])
            d.rounded_rectangle(box, rad, fill=rgba(fill), outline=rgba(P["acc"] if sel else P["line"]), width=k)
            if t == "plano" and rol == "card" and not sel:
                d.line([(box[0], box[1]), (box[0] + 5 * k, box[1])], fill=rgba(P["acc"]), width=k)
                d.line([(box[0], box[1]), (box[0], box[1] + 5 * k)], fill=rgba(P["acc"]), width=k)

    # barra superior y menú
    if t != "tactil":
        d.line([(0, 12 * k), (w, 12 * k)], fill=rgba(P["line"]), width=1)
        d.line([(38 * k, 12 * k), (38 * k, h)], fill=rgba(P["line"]), width=1)
    d.rounded_rectangle([4 * k, 3 * k, 10 * k, 9 * k], k * 2, fill=rgba(P["acc"]))
    d.rectangle([13 * k, 5 * k, 30 * k, 7 * k], fill=rgba(P["txt2"]))
    caja(62, 3, 92, 9, "hundido")
    d.rounded_rectangle([77 * k, 4 * k, 91 * k, 8 * k], k * 2 if t == "tactil" else k, fill=rgba(P["acc"]))
    d.rounded_rectangle([168 * k, 3 * k, 199 * k, 9 * k], k * 2 if t != "plano" else k,
                        fill=rgba(P["acc"] if t != "plano" else P["acc_suave"]),
                        outline=rgba(P["acc"]), width=k)
    for i in range(7):
        y = 17 + i * 8
        if i == 1:
            if t == "tactil":
                caja(3, y - 2, 35, y + 4)
            elif t == "instrumento":
                d.rectangle([0, (y - 2) * k, 1.2 * k, (y + 4) * k], fill=rgba(P["acc"]))
            else:
                d.rounded_rectangle([3 * k, (y - 2) * k, 35 * k, (y + 4) * k], k, fill=rgba(P["acc_suave"]),
                                    outline=rgba(P["acc"]), width=k)
        d.rectangle([7 * k, y * k, (22 + (i * 5) % 9) * k, (y + 1.6) * k],
                    fill=rgba(P["acc2"] if i == 1 else P["txt3"]))
    # centro: título y dos tarjetas
    d.rectangle([44 * k, 17 * k, 74 * k, 20 * k], fill=rgba(P["txt"]))
    d.rectangle([44 * k, 23 * k, 100 * k, 24.5 * k], fill=rgba(P["txt3"]))
    caja(44, 30, 92, 74)
    caja(96, 30, 146, 74)
    d.ellipse([56 * k, 40 * k, 80 * k, 64 * k], fill=rgba(P["pozo"]), outline=rgba(P["line2"]), width=k)
    d.ellipse([66 * k, 50 * k, 70 * k, 54 * k], fill=rgba(P["valor"] if t == "plano" else P["acc"]))
    d.line([(101 * k, 70 * k), (141 * k, 35 * k)], fill=rgba(P["valor"] if t == "plano" else P["acc"]), width=k)
    for i in range(4):
        caja(44 + i * 25.5, 80, 67 + i * 25.5, 96, sel=i == 0)
    # panel derecho con deslizadores y el botón principal
    if t == "tactil":
        caja(152, 15, 200, 102)
    else:
        d.rectangle([152 * k, 12 * k, w, h], fill=rgba(P["panel"]))
        d.line([(152 * k, 12 * k), (152 * k, h)], fill=rgba(P["line"]), width=1)
    for i in range(4):
        y = 26 + i * 13
        f = (0.15, 0.9, 0.5, 0.3)[i]
        grosor = 1.6 if t == "tactil" else 0.6
        d.rounded_rectangle([157 * k, y * k, 195 * k, (y + grosor) * k], k, fill=rgba(P["hundido"] if t == "tactil"
                                                                                       else P["line2"]))
        d.rounded_rectangle([157 * k, y * k, (157 + 38 * f) * k, (y + grosor) * k], k, fill=rgba(P["acc"]))
        cx = (157 + 38 * f) * k
        if t == "plano":
            d.polygon([(cx, (y - 2) * k), (cx + 2.2 * k, (y + 0.3) * k), (cx, (y + 2.6) * k),
                       (cx - 2.2 * k, (y + 0.3) * k)], fill=rgba(P["acc"]))
        elif t == "instrumento":
            d.rounded_rectangle([cx - k, (y - 2) * k, cx + k, (y + 2.6) * k], k, fill=(255, 255, 255, 255),
                                outline=rgba(P["acc"]), width=1)
        else:
            d.ellipse([cx - 2.4 * k, (y - 1.6) * k, cx + 2.4 * k, (y + 3.2) * k], fill=(255, 255, 255, 255),
                      outline=rgba(P["line2"]), width=1)
    d.rounded_rectangle([177 * k, 88 * k, 196 * k, 96 * k], rad, fill=rgba(P["pri"]))
    d.rounded_rectangle([156 * k, 88 * k, 174 * k, 96 * k], rad, outline=rgba(P["line2"]), width=k)
    im = zoom.final(im, (MW, MH))
    masc = Image.new("L", im.size, 0)
    ImageDraw.Draw(masc).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 8 * zoom.K, fill=255)
    im.putalpha(masc)
    _CACHE[clave] = im
    return im
