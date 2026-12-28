"""Piezas comunes de las pantallas: panel derecho, pie (Restablecer / Guardar) y cambios en el borrador."""
from PIL import Image, ImageDraw, ImageFilter, ImageTk

import apartados
import avisos
import modelos
import zoom
from tema import C, F, H, PANEL_W, PANEL_X, Y_CONTENIDO, rgba

AVISO_NORMAL = "Para usar esta función el mando debe estar en modo virtual. Pulsa «Aplicar a Ranura 1» para activarlo."
X0 = PANEL_X
PY, PH = 80, H - 80 - 16           # panel derecho: arriba y alto (no baja: las pestañas solo van sobre el centro)
Y0 = Y_CONTENIDO                   # columna central: título (y Y0+34 el subtítulo; el contenido desde Y0+58)
BANDA0, BANDA1 = PY + 92, PY + PH - 66     # panel derecho: dónde van las filas (entre la cabecera y el pie)
ALTO_PISTA = 22                    # la pista «▼ Más opciones abajo»


class Pagina:
    APARTADO = None        # parte del perfil que guardan / restablecen Guardar y Restablecer (ver apartados.py)
    VIVAS = None           # etiquetas de lo que se mueve solo (ver plano.py): lo demás se pinta como una sola imagen.
    #                        None = pantalla quieta: ni imagen ni ritmo de 60 por segundo

    def __init__(self, v):
        self.v, self.cv, self.e = v, v.cv, v.e
        self.e.apartado = self.APARTADO      # lo que cambie esta pantalla cuenta como de su apartado

    # la ventana llama a estas
    def dibujar(self):
        raise NotImplementedError

    def tick(self, ent):
        """Cada `intervalo` ms con lo que hace el mando (enchufe.entrada())."""

    @property
    def intervalo(self):
        return 25 if self.VIVAS is None else 16

    def salir(self):
        """Al dejar la pantalla."""

    # ----------------------------------------------------------------- el mando de la pestaña
    @property
    def modelo(self):
        return self.e.modelo()

    @property
    def mando(self):
        """Id de la tarjeta abierta (None si no hay mandos)."""
        return self.e.pestana()

    @property
    def nombre(self):
        """El nombre de la tarjeta abierta, el que eligió el usuario."""
        return self.e.nombre_de(self.mando) if self.mando else "mando"

    @property
    def botones_m(self):
        """Botones físicos del mando de la pestaña (el Xbox: sin M ni traseros; Compartir no se usa)."""
        return modelos.botones(self.modelo)

    def fis(self, k):
        return modelos.fisico(self.modelo, k)

    def tit(self, k):
        return modelos.titulo(self.modelo, k)

    # ----------------------------------------------------------------- ayudas
    @property
    def bloq(self):
        return self.v.bloqueado

    def aviso_bloqueo(self):
        self.v.toast(AVISO_NORMAL)

    def cambiar(self, ruta, valor, despues=None):
        """Cambia el borrador (si no está bloqueado) y redibuja lo que haga falta."""
        if self.bloq:
            return self.aviso_bloqueo()
        self.e.poner(ruta, valor)
        if despues:
            despues()
        self.pie_dibujar()

    def panel_fondo(self, tags="pag"):
        self.cv.rr(X0, PY, PANEL_W, PH, 18, fill=C["panel"], outline=C["line"], tags=tags)

    def pie(self, al_restablecer, texto="Restablecer"):
        self._al_restablecer, self._texto_rest = al_restablecer, texto
        self.pie_dibujar()

    def pie_dibujar(self):
        if not hasattr(self, "_al_restablecer"):
            return
        cv, t = self.cv, ("pie", "pag")
        cv.borrar("pie")
        y = PY + PH - 56

        def rest():
            if self.bloq:
                return self.aviso_bloqueo()
            self._al_restablecer()
            if self.v.pagina_obj is self:        # (si la pantalla se rehízo, la nueva ya dibujó su pie)
                self.pie_dibujar()
        cv.boton(X0 + 20, y, 140, 40, self._texto_rest, "sec", tags=t, al_clic=rest, apagado=self.bloq)
        if self.e.sin_guardar(self.APARTADO):
            cv.boton(X0 + 172, y, 152, 40, "Guardar", "pri", tags=t, al_clic=self.guardar)
        else:
            cv.boton(X0 + 172, y, 152, 40, "Guardado ✓", "sec", tags=t, apagado=True,
                     al_clic=lambda: self.v.toast(f"No hay cambios sin guardar en {self.nombre_apartado}."))

    @property
    def nombre_apartado(self):
        return apartados.NOMBRES.get(self.APARTADO, "este apartado")

    def guardar(self):
        self.e.guardar(self.APARTADO)
        self.pie_dibujar()
        self.v.toast(f"{self.nombre_apartado} guardado en el perfil «{self.e.perfil()}».")

    def restablecer(self):
        """Vuelve a lo último guardado, SOLO en este apartado (p. ej. las dos palancas). Lo demás no se toca."""
        if self.bloq:
            return self.aviso_bloqueo()
        nombre = self.nombre_apartado
        if not self.e.sin_guardar(self.APARTADO):
            return self.v.toast(f"No hay cambios sin guardar en {nombre}.")
        if not self.confirmar("Restablecer", f"¿Volver a lo último guardado en {nombre}?\n\n"
                                             "Se quitan los cambios sin guardar de este apartado. "
                                             "Los demás apartados no se tocan."):
            return
        self.e.descartar(self.APARTADO)
        self.al_restablecer()
        self.v.toast(f"{nombre}: vuelto a lo último guardado.")

    def al_restablecer(self):
        """Tras Restablecer: redibujar (cada pantalla puede cambiarlo)."""
        self.v.dibujar_pagina()

    # ----------------------------------------------------------------- preguntas (avisos propios, ver avisos.py)
    def pedir_texto(self, titulo, pregunta, inicial=""):
        return avisos.pedir_texto(self.v, titulo, pregunta, inicial)

    def pedir_numero(self, titulo, pregunta, inicial, lo, hi):
        return avisos.pedir_numero(self.v, titulo, pregunta, inicial, lo, hi)

    def confirmar(self, titulo, texto):
        return avisos.confirmar(self.v, titulo, texto)

    def rueda(self, x, y, arriba):
        """Rueda del ratón sobre la página: sobre el panel derecho lo mueve (si tiene filas que no caben)."""
        if x >= X0 and getattr(self, "_filas_panel", None) and self._mas_panel(arriba):
            self.desde_panel += -1 if arriba else 1
            self.dibujar_panel()

    # ----------------------------------------------------------------- panel derecho con rueda
    _filas_panel = None

    @property
    def desde_panel(self):
        """Primera fila que se ve (la rueda la cambia). Se guarda en la ventana: la pantalla se rehace a menudo."""
        return getattr(self.v, "_desde_panel", {}).get(self.__class__.__name__, 0)

    @desde_panel.setter
    def desde_panel(self, n):
        if not hasattr(self.v, "_desde_panel"):
            self.v._desde_panel = {}
        self.v._desde_panel[self.__class__.__name__] = n

    def seccion_panel(self, y, texto, tags=("panel", "pag")):
        """Raya y título en mayúsculas pequeñas dentro del panel (p. ej. «MÁS AJUSTES»)."""
        cv = self.cv
        cv.ln([(X0 + 20, y + 6), (X0 + PANEL_W - 20, y + 6)], C["line"], tags=tags)
        cv.tx(X0 + 20, y + 18, texto, 11, C["txt3"], "sb", tags=tags)

    def _max_desde(self, filas, y0):
        """La primera fila desde la que todo lo que queda cabe entero."""
        cabe = BANDA1 - y0
        resto = sum(a for _, a, _ in filas)
        for i, (_, a, _) in enumerate(filas):
            if resto <= cabe:
                return i
            resto -= a
        return max(0, len(filas) - 1)

    def _mas_panel(self, arriba):
        filas, y0 = self._filas_panel, self._y0_panel
        return self.desde_panel > 0 if arriba else self.desde_panel < self._max_desde(filas, y0)

    def panel_filas(self, filas, y0=None, tags=("panel", "pag"), pista_arriba=None):
        """Filas del panel derecho, entre la cabecera y el pie: filas = [(clave, alto, dibujar(y))].
        Se dibujan seguidas desde self.desde_panel mientras quepan enteras (la rueda mueve una fila cada vez, como
        la lista de perfiles). Si no caben todas: barra de desplazamiento a la derecha y, si hay más abajo, la pista
        «▼ Más opciones abajo» (o, con pista_arriba = (x derecha, y), un «▼ Más con la rueda» ahí, sin quitar sitio).
        self.y_fila[clave] = dónde quedó cada fila visible (None si no se ve)."""
        cv = self.cv
        y0 = BANDA0 if y0 is None else y0
        self._filas_panel, self._y0_panel = filas, y0
        self.y_fila = {}
        maxd = self._max_desde(filas, y0)
        self.desde_panel = max(0, min(self.desde_panel, maxd))
        limite = BANDA1 if self.desde_panel >= maxd or pista_arriba else BANDA1 - ALTO_PISTA
        y = y0
        hay_mas = False
        for clave, alto, dibujar in filas[self.desde_panel:]:
            if y + alto > limite + 0.5:
                hay_mas = True
                break
            self.y_fila[clave] = y
            dibujar(y)
            y += alto
        total = sum(a for _, a, _ in filas)
        if total > BANDA1 - y0:
            visto = y - y0
            arriba = sum(a for _, a, _ in filas[:self.desde_panel])
            alto_b = BANDA1 - y0
            h = max(24, alto_b * visto / total)
            pos = (alto_b - h) * arriba / max(1, total - visto)
            cv.rr(X0 + PANEL_W - 9, y0 + pos, 3, h, 1.5, fill=C["line2"], tags=tags)
        if hay_mas and pista_arriba:
            cv.tx(pista_arriba[0], pista_arriba[1], "▼ Más con la rueda", 11, C["acc2"], "sb", "ra", tags=tags)
        elif hay_mas:
            cv.tx(X0 + 20, BANDA1 - ALTO_PISTA / 2, "▼  Más opciones abajo · rueda del ratón", 11, C["acc2"], "sb",
                  "lm", tags=tags)
            cv.zona(tags, X0 + 14, BANDA1 - ALTO_PISTA, X0 + PANEL_W - 14, BANDA1,
                    lambda: self.rueda(X0 + 1, BANDA1, False))

    # ----------------------------------------------------------------- piezas que usan varias pantallas
    def info(self, x, y, w, texto, tags=("panel", "pag")):
        """Cuadro morado con una «i» y un texto (se parte en líneas solo)."""
        cv = self.cv
        tid = cv.create_text(x + 38, y + 12, text=texto, anchor="nw", width=w - 52, font=F(12), fill=C["txt2"],
                             tags=tags)
        x0, y0, x1, y1 = cv.bbox(tid)
        h = y1 - y + 12
        fondo = cv.rr(x, y, w, h, 12, fill=C["info"], outline=C["info_borde"], tags=tags)
        cv.tag_lower(fondo, tid)
        cv.circ(x + 20, y + 21, 9, outline=C["acc2"], ancho=1.5, tags=tags)
        cv.tx(x + 20, y + 21, "i", 11, C["acc2"], "b", "mm", tags=tags)
        cv.tag_raise(tid)
        return h

    def radio(self, x, y, txt, on, al_clic, tags=("panel", "pag"), apagado=False):
        cv = self.cv
        col = C["line2"] if apagado else C["acc"]
        cv.circ(x + 9, y, 9, outline=col if on else C["line2"], ancho=2, tags=tags)
        if on:
            cv.circ(x + 9, y, 4.5, fill=col, tags=tags)
        cv.tx(x + 28, y, txt, 13, (C["txt3"] if apagado else C["txt"]) if on else C["txt2"], "sb" if on else "r",
              "lm", tags=tags)
        cv.zona(tags, x - 4, y - 14, x + 28 + cv.ancho_texto(txt, 13, "sb") + 4, y + 14, al_clic)

    def tarjeta_opcion(self, x, y, w, h, titulo, sub, on, al_clic, tags=("pag",)):
        cv = self.cv
        apag = self.bloq
        hund = cv._tag_hundir()
        tags = tuple(tags) + (hund,)
        cv.rr(x, y, w, h, 14, fill=C["acc_suave"] if on else C["card"],
              outline=(C["line2"] if apag else C["acc"]) if on else C["line"], ancho=1.5 if on else 1, tags=tags)
        entrar = salir = None
        if not on and not apag:                    # al pasar el ratón: borde morado tenue con fundido
            entrar, salir = cv.capa_hover(x, y, w, h, 14, C["acc"], 28, tags)
        cv.tx(x + 16, y + 22, titulo, 15, C["txt3"] if apag and not on else (C["acc2"] if on else C["txt"]), "b", "lm",
              tags=tags)
        cv.tx(x + 16, y + 48, sub, 12, C["txt3"] if apag else C["txt2"], anchor="lm", tags=tags)
        if on:
            cv.circ(x + w - 20, y + 22, 8, fill=C["line2"] if apag else C["acc"], tags=tags)
            cv.ln([(x + w - 24, y + 22), (x + w - 21, y + 25), (x + w - 16, y + 19)], C["sobre_acc"], 2, tags=tags)
        cv.zona(tags, x, y, x + w, y + h, al_clic, entrar, salir, onda=(14, rgba(C["acc2"])[:3], 50), hundir=hund)

    def chip(self, x, y, txt, on=False, w=None, h=30, al_clic=None, tags=("pag",)):
        cv = self.cv
        w = w or cv.ancho_texto(txt, 12, "sb") + 24
        hund = cv._tag_hundir()
        tags = tuple(tags) + (hund,)
        if on:
            cv.pastilla(x, y, w, h, tags=tags) if C["tema"] != "instrumento" else cv.rr(
                x, y, w, h, h / 2, fill=C["acc_suave"], outline=C["acc"], tags=tags)
        else:
            cv.rr(x, y, w, h, h / 2, fill=C["card2"], outline=C["line2"], tags=tags)
        entrar = salir = None
        if al_clic and not on:
            entrar, salir = cv.capa_hover(x, y, w, h, h / 2, (255, 255, 255) if C["nombre"] == "oscuro" else (0, 0, 0),
                                          22, tags)
        cv.tx(x + w / 2, y + h / 2, txt, 12, cv.texto_elegido() if on else C["txt"], "sb", "mm", tags=tags)
        if al_clic:
            cv.zona(tags, x, y, x + w, y + h, al_clic, entrar, salir, onda=(h / 2, (255, 255, 255), 55), hundir=hund)
        return w

    def campo(self, x, y, w, valor, opciones, h=38, etiqueta=None, tags=("panel", "pag"), apagado=False,
              al_bloqueado=None):
        """Desplegable: opciones = [(texto, función)] (None = separador)."""
        cv = self.cv
        if etiqueta:
            cv.tx(x, y - 20, etiqueta, 12, C["txt2"], tags=tags)
        cv.rr(x, y, w, h, 10, fill=C["card2"], outline=C["line"], tags=tags)
        cv.tx(x + 14, y + h / 2, avisos._corto(cv, valor, w - 48), 13, C["txt3"] if apagado else C["txt"], "sb", "lm", tags=tags)
        cv.icono("flecha_abajo", x + w - 20, y + h / 2, C["txt2"], tags=tags)

        def abrir():
            if apagado:
                return (al_bloqueado or self.aviso_bloqueo)()
            self.v.menu(opciones() if callable(opciones) else opciones, x, y + h + 2)
        cv.zona(tags, x, y, x + w, y + h, abrir)

    def fila_interruptor(self, x, y, w, titulo, sub, on, al_clic, tags=("panel", "pag"), apagado=False):
        cv = self.cv
        cv.tx(x, y, titulo, 14, C["txt3"] if apagado else C["txt"], "sb", tags=tags)
        if sub:
            cv.tx(x, y + 21, sub, 11, C["txt3"] if apagado else C["txt2"], tags=tags)
        cv.interruptor(x + w - 42, y + 4, on, tags=tags, apagado=apagado, al_clic=al_clic)

    def seccion(self, x, y, t, tags=("pag",)):
        self.cv.tx(x, y, t, 12, C["txt2"], "sb", tags=tags)

    def titulo(self, t, sub):
        titulo(self.cv, t, sub)

    def grafica(self, gx, gy, gw, gh, pts, tags, clave="grafica"):
        """Gráfica de una curva (pts = [(x, y)] en 0..1) con brillo morado, como en las maquetas."""
        foto = ImageTk.PhotoImage(imagen_curva(gw, gh, pts))
        if not hasattr(self, "_fotos_graf"):
            self._fotos_graf = {}
        self._fotos_graf[clave] = foto
        self.cv.poner(foto, gx, gy, tags=tags)
        self.cv.tx(gx + gw / 2, gy + gh + 14, "Lo que mueves", 11, C["txt3"], anchor="mm", tags=tags)
        self.cv.create_text(gx - 18, gy + gh / 2, text="Lo que recibe el juego", angle=90, font=F(11),
                            fill=C["txt3"], tags=tags)


_REJILLAS = {}                     # (tamaño, tema) → rejilla de la gráfica y su recorte redondeado


def imagen_curva(gw, gh, pts):
    """Imagen de una gráfica: rejilla (guardada) + brillo + curva. Se rehace en cada paso al arrastrar un deslizador,
    así que va ligera: el brillo se desenfoca a media escala y solo se trabaja con la transparencia."""
    medida, e, gw, gh = (gw, gh), zoom.K, zoom.px(gw), zoom.px(gh)
    fino = max(1, round(e))
    clave = (gw, gh, C["tema"], C["nombre"])
    if clave not in _REJILLAS:
        k = 2
        im = Image.new("RGB", (gw * k, gh * k), rgba(C["pozo"])[:3])
        d = ImageDraw.Draw(im)
        for i in range(1, 4):
            d.line([(gw * k * i / 4, 0), (gw * k * i / 4, gh * k)], fill=C["line"], width=fino)
            d.line([(0, gh * k * i / 4), (gw * k, gh * k * i / 4)], fill=C["line"], width=fino)
        for i in range(0, 30, 2):                                       # diagonal de referencia (lineal)
            a, b = i / 30, (i + 1) / 30
            d.line([(gw * k * a, gh * k * (1 - a)), (gw * k * b, gh * k * (1 - b))], fill=C["line2"], width=2 * fino)
        mascara = Image.new("L", im.size, 0)
        ImageDraw.Draw(mascara).rounded_rectangle([0, 0, im.width - 1, im.height - 1], 8 * k * e, fill=255)
        _REJILLAS[clave] = im.resize((gw, gh), Image.LANCZOS), mascara.resize((gw, gh), Image.LANCZOS)
    rejilla, mascara = _REJILLAS[clave]
    im = rejilla.copy()
    color = Image.new("RGB", (gw, gh), rgba(C["curva"])[:3])
    tono = Image.new("L", (gw, gh), 0)
    ImageDraw.Draw(tono).line([(gw * x, gh * (1 - y)) for x, y in pts], fill=255, width=round(5 * e), joint="curve")
    tono = tono.filter(ImageFilter.GaussianBlur(3 * e))
    halo = tono.point([v * C["brillo_curva"] // 255 for v in range(256)])
    im.paste(Image.composite(color, Image.new("RGB", (gw, gh)), tono), (0, 0), halo)     # se oscurece al alejarse
    linea = Image.new("L", (gw * 2, gh * 2), 0)
    ImageDraw.Draw(linea).line([(gw * 2 * x, gh * 2 * (1 - y)) for x, y in pts], fill=255, width=round(5 * e), joint="curve")
    im.paste(color, (0, 0), linea.reduce(2))
    im.putalpha(mascara)
    im.medida = medida
    return im


def titulo(cv, t, sub, tam=26):
    """Título y subtítulo de la columna central (bajo la fila de pestañas)."""
    cv.tx(250, Y0 - 4, t, tam, C["txt"], "b", tags="pag")
    cv.tx(250, Y0 + 32, sub, 13, C["txt2"], tags="pag")
