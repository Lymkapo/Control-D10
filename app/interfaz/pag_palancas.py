"""Pantalla «Palancas»: zona muerta, curva de respuesta, sensibilidad y qué hace cada palanca. Se ve en vivo."""
import collections
import math
import time

from PIL import Image, ImageDraw, ImageFilter, ImageTk

import datos
import procesado
from pagina_base import PH, PY, X0, Y0, Pagina, imagen_curva, titulo
from palancas_avanzadas import Avanzadas
from tema import C, PANEL_W, mezcla, rgba

LADOS = [("izq", "Izquierda"), ("der", "Derecha")]
CURVAS = [("lineal", "Lineal"), ("concava", "Cóncava"), ("s", "En S"), ("personalizada", "Personalizada")]
MODOS = [("palanca", "Palanca", "Normal"), ("cruceta", "Cruceta", "8 direcciones"), ("wasd", "W A S D", "+ Shift a fondo"),
         ("raton", "Ratón", "Mover el cursor")]
NIVELES = ["Apagado", "Bajo", "Medio", "Alto"]
# deslizadores: clave, etiqueta, mínimo, máximo, paso, texto del valor
# (la zona muerta interior va en pasos de 0,1 %; el antitemblor pasó a «Opciones avanzadas» → Filtros del stick)
DESL = [("dz_in", "Zona muerta interior", 0, 30, 0.1, None),
        ("dz_out", "Zona muerta exterior", 70, 100, 1, "{} %"),
        ("antimuerta", "Zona antimuerta", 0, 30, 1, "{} %"),
        ("sens", "Sensibilidad", 100, 300, 5, "{} %"),
        ("curvatura", "Curvatura (Cóncava y En S)", 0, 100, 5, "{}"),
        ("escala_x", "Escala horizontal", 50, 150, 5, "{} %"),
        ("escala_y", "Escala vertical", 50, 150, 5, "{} %"),
        ("rotacion", "Rotación", -45, 45, 1, "{:+d}°"),
        ("diag", "Ancho de las diagonales", 0, 90, 5, "{}°")]
RECORRIDOS = [("circulo", "Círculo"), ("cuadrado", "Cuadrado"), ("bruto", "Bruto")]
SIN_GRAFICA = ("escala_x", "escala_y", "rotacion", "diag")      # no cambian la curva de respuesta
UMBRALES_BORDE = [70, 75, 80, 85, 90, 95]


def pct(v):
    """5 → «5 %», 2.4 → «2,4 %»."""
    v = round(float(v), 1)
    return (f"{int(v)} %" if v == int(v) else f"{v:.1f} %".replace(".", ","))

# tarjetas
VX, VY, VW, VH = 236, Y0 + 58, 330, 280         # «En vivo»
CX, CY, R = VX + VW / 2, VY + 152, 96
GX0, GW0 = 584, 380                             # «Curva de respuesta»
GX, GY, GW, GH = GX0 + 54, VY + 56, 300, 182
YB = VY + VH                                    # bajo las dos tarjetas


def _num(v):
    return f"{v:+.2f}".replace(".", ",").replace("+", " ").replace("-", "−")


class PaginaPalancas(Avanzadas, Pagina):
    VIVAS = ("vivo", "vivo_g", "circulo", "grafica", "medir_vivo", "medir_prog")
    APARTADO = "palancas"
    def __init__(self, v):
        super().__init__(v)
        self.lado = self.e.ui().get("palancas_lado", "izq")
        self.proc = {"izq": procesado.Palanca(), "der": procesado.Palanca()}
        self.rastro = collections.deque(maxlen=18)
        self.fotos = {}
        self.ultimo = None

    @property
    def cfg(self):
        return self.e.config()["palancas"][self.lado]

    # ================================================================================ dibujo
    def dibujar(self):
        cv = self.cv
        if self.avanzadas:
            return self.dibujar_avanzadas()
        titulo(cv, "Palancas", "Zona muerta, curva de respuesta y lo que hace cada palanca.")
        cv.segmentado(772, Y0 + 2, [n for _, n in LADOS], [k for k, _ in LADOS].index(self.lado), 92, tags="pag",
                      al_elegir=self.poner_lado)
        cv.rr(VX, VY, VW, VH, 16, fill=C["card"], outline=C["line"], tags="pag")
        cv.tx(VX + 20, VY + 16, "En vivo", 15, C["txt"], "b", tags="pag")
        cv.rr(GX0, VY, GW0, VH, 16, fill=C["card"], outline=C["line"], tags="pag")
        cv.tx(GX0 + 20, VY + 16, "Curva de respuesta", 15, C["txt"], "b", tags="pag")
        self.dibujar_circulo()
        self.dibujar_grafica()
        self.dibujar_tipo()
        self.dibujar_modos()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)
        self.dibujar_vivo(None)

    def poner_lado(self, i):
        self.lado = LADOS[i][0]
        self.e.guardar_ui(palancas_lado=self.lado)
        self.rastro.clear()
        self.v.dibujar_pagina()

    # ----------------------------------------------------------------- círculo «En vivo»
    def dibujar_circulo(self):
        cv = self.cv
        cv.borrar("circulo")
        t = ("circulo", "pag")
        c = self.cfg
        cv.circ(CX, CY, R, fill=C["pozo"], outline=C["line2"], ancho=1.5,
                tags=t)
        if c["modo"] in ("cruceta", "wasd"):
            self._dibujar_sectores(t)
        for f in (0.25, 0.5, 0.75):
            cv.circ(CX, CY, R * f, outline=C["line"], ancho=1, tags=t)
        cv.ln([(CX - R, CY), (CX + R, CY)], C["line"], tags=t)
        cv.ln([(CX, CY - R), (CX, CY + R)], C["line"], tags=t)
        cv.circ(CX, CY, R * c["dz_out"] / 100, outline=C["acc2"], ancho=1, tags=t)
        if c["recorrido"] == "cuadrado":
            cv.create_rectangle(CX - R, CY - R, CX + R, CY + R, outline=C["acc2"], dash=(5, 4), width=1.5, tags=t)
        rot = c.get("rotacion", 0)
        if rot:                                          # hacia dónde va ahora «arriba»
            a = math.radians(rot)
            cv.create_line(CX, CY, CX + R * math.sin(a), CY - R * math.cos(a), fill=C["acc2"], width=1.5,
                           dash=(4, 3), tags=t)
            cv.tx(CX + (R + 12) * math.sin(a), CY - (R + 12) * math.cos(a), f"{rot:+d}°", 11, C["acc2"], "sb",
                  anchor="mm", tags=t)
        if c["dz_in"]:
            cv.circ(CX, CY, max(2, R * c["dz_in"] / 100), fill=rgba(C["acc"], 90), outline=C["acc"], ancho=1.2, tags=t)
        y = VY + VH - 20
        cv.circ(VX + 26, y, 5, fill=C["txt3"], tags=t)
        cv.tx(VX + 36, y, "Tu dedo", 11, C["txt3"], anchor="lm", tags=t)
        cv.circ(VX + 106, y, 5, fill=C["blanco"], outline=C["acc"], ancho=2, tags=t)
        cv.tx(VX + 116, y, "Lo que recibe el juego", 11, C["txt3"], anchor="lm", tags=t)
        cv.tag_raise("vivo")

    def _dibujar_sectores(self, t):
        """Palanca como Cruceta / W A S D: las 8 zonas; las diagonales, más marcadas, con su ancho."""
        cv, diag = self.cv, self.cfg.get("diag", 45)
        rr = R * procesado.UMBRAL_DIRECCION
        fuerte, suave_ = mezcla(C["pozo"], C["acc"], 0.42), mezcla(C["pozo"], C["acc"], 0.12)
        recta = 90 - diag
        for i in range(4):                               # rectas (centradas en 0, 90, 180, 270) y diagonales
            centro = i * 90
            cv.create_arc(CX - R, CY - R, CX + R, CY + R, start=centro - recta / 2, extent=recta, style="pieslice",
                          fill=suave_, outline="", tags=t)
            if diag:
                cv.create_arc(CX - R, CY - R, CX + R, CY + R, start=centro + recta / 2, extent=diag,
                              style="pieslice", fill=fuerte, outline="", tags=t)
        for i in range(8):                               # rayas entre zonas
            a = math.radians(i // 2 * 90 + (recta / 2 if i % 2 == 0 else recta / 2 + diag))
            if diag or i % 2 == 0:
                cv.create_line(CX + rr * math.cos(a), CY - rr * math.sin(a), CX + R * math.cos(a),
                               CY - R * math.sin(a), fill=C["acc"], width=1, tags=t)
        cv.circ(CX, CY, rr, fill=C["pozo"], outline=C["acc"], ancho=1, tags=t)

    # ----------------------------------------------------------------- gráfica
    def _puntos_curva(self):
        c = self.cfg
        return [(i / 120, procesado.magnitud(i / 120, c)) for i in range(121)]

    def _xy(self, r, m):
        return GX + GW * r, GY + GH * (1 - m)

    def _puntos_edit(self):
        """Los 4 puntos que se arrastran (en la curva personalizada), en coordenadas de la gráfica."""
        c = self.cfg
        dz_in, dz_out = c["dz_in"] / 100, max(c["dz_in"] / 100 + 0.01, c["dz_out"] / 100)
        out = []
        for i in range(4):
            r = dz_in + (i + 1) / 5 * (dz_out - dz_in)
            out.append(self._xy(r, procesado.magnitud(r, c)))
        return out

    def dibujar_grafica(self):
        cv = self.cv
        cv.borrar("grafica")
        t = ("grafica", "pag")
        c = self.cfg
        foto = ImageTk.PhotoImage(imagen_curva(GW, GH, self._puntos_curva()))
        self.fotos["grafica"] = foto
        cv.poner(foto, GX, GY, tags=t)
        cv.tx(GX + GW / 2, GY + GH + 14, "Lo que mueves", 11, C["txt3"], anchor="mm", tags=t)
        cv.create_text(GX - 18, GY + GH / 2, text="Lo que recibe el juego", angle=90, font=("Segoe UI", -11),
                       fill=C["txt3"], tags=t)
        nombre = dict(CURVAS)[c["curva"]]
        cv.tx(GX0 + GW0 - 20, VY + 20, nombre, 12, C["acc2"], "sb", "ra", tags=t)
        if c["curva"] == "personalizada":
            for i, (px, py) in enumerate(self._puntos_edit()):
                cv.circ(px, py, 7, fill=C["blanco"], outline=C["acc"], ancho=2.5, tags=t)
                cv.zona(t, px - 11, py - 11, px + 11, py + 11, None,
                        arrastrar=lambda x, y, fase, i=i: self.arrastrar_punto(i, y, fase))
        cv.tag_raise("vivo")
        cv.tag_raise("vivo_g")

    def arrastrar_punto(self, i, py, fase):
        if self.bloq:
            if fase == "inicio":
                self.aviso_bloqueo()
            return
        c = self.cfg
        m = max(0.0, min(1.0, 1 - (py - GY) / GH))
        am, sens = c["antimuerta"] / 100, c["sens"] / 100
        p = (m / sens - am) / (1 - am) if am < 1 else 0          # al revés: de la gráfica al punto de la curva
        puntos = list(c["puntos"])
        abajo = puntos[i - 1] if i > 0 else 0.0
        arriba = puntos[i + 1] if i < 3 else 1.0
        puntos[i] = round(max(abajo, min(arriba, p)), 3)
        self.e.poner(("palancas", self.lado, "puntos"), puntos)
        self.dibujar_grafica()
        if fase == "fin":
            self.pie_dibujar()

    def dibujar_tipo(self):
        cv = self.cv
        cv.borrar("tipo")
        t = ("tipo", "pag")
        cv.tx(236, YB + 16, "Tipo de curva", 12, C["txt2"], "sb", tags=t)
        claves = [k for k, _ in CURVAS]
        cv.segmentado(236, YB + 34, [n for _, n in CURVAS], claves.index(self.cfg["curva"]), 104, tags=t,
                      apagado=self.bloq, al_elegir=lambda i: self.poner_curva(claves[i]))

    def dibujar_modos(self):
        cv = self.cv
        cv.borrar("modos")
        t = ("modos", "pag")
        cv.tx(236, YB + 94, "La palanca funciona como", 12, C["txt2"], "sb", tags=t)
        for i, (clave, nombre, sub) in enumerate(MODOS):
            bx = 236 + i * 184
            on = self.cfg["modo"] == clave
            apag = self.bloq
            y = YB + 112
            cv.rr(bx, y, 176, 72, 14, fill=C["acc_suave"] if on else C["card"],
                  outline=(C["line2"] if apag else C["acc"]) if on else C["line"], ancho=1.5 if on else 1, tags=t)
            cv.tx(bx + 16, y + 22, nombre, 15, C["txt3"] if apag and not on else C["txt"], "b", "lm", tags=t)
            cv.tx(bx + 16, y + 48, sub, 12, C["txt3"] if apag else C["txt2"], anchor="lm", tags=t)
            if on:
                cv.circ(bx + 156, y + 22, 8, fill=C["line2"] if apag else C["acc"], tags=t)
                cv.ln([(bx + 152, y + 22), (bx + 155, y + 25), (bx + 160, y + 19)], C["blanco"], 2, tags=t)
            cv.zona(t, bx, y, bx + 176, y + 72, lambda c=clave: self.poner_modo(c))

    # ----------------------------------------------------------------- panel derecho
    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        apag = self.bloq
        cv.tx(X0 + 20, PY + 18, "Palanca " + ("izquierda" if self.lado == "izq" else "derecha"), 18, C["txt"], "b",
              tags=t)
        cv.tx(X0 + 20, PY + 46, "Los cambios se notan al momento.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        self.panel_filas(self.filas_panel())

    def filas_panel(self):
        """Filas del panel (la rueda del ratón las mueve): lo de siempre y, debajo, «Más ajustes»."""
        desl = {d[0]: i for i, d in enumerate(DESL)}

        def f_desl(k):
            return (f"desl_{k}", 54, lambda y, i=desl[k]: self.dibujar_desl(i, y))
        return ([f_desl(k) for k in ("dz_in", "dz_out", "antimuerta", "sens", "curvatura")] +
                [("invertir", 50, self._fila_invertir), ("recorrido", 46, self._fila_recorrido),
                 ("mas", 40, lambda y: self.seccion_panel(y, "MÁS AJUSTES")),
                 f_desl("escala_x"), f_desl("escala_y"), f_desl("rotacion"), f_desl("diag"),
                 ("cambiar_pal", 56, self._fila_cambiar),
                 ("anti_rebote", 56, self._fila_anti_rebote), ("borde", 56, self._fila_borde),
                 ("borde_cfg", 50, self._fila_borde_cfg), ("avanzadas", 58, self._fila_avanzadas)])

    def _fila_invertir(self, y):
        cv, t, c, apag = self.cv, ("panel", "pag"), self.cfg, self.bloq
        cv.ln([(X0 + 20, y + 2), (X0 + PANEL_W - 20, y + 2)], C["line"], tags=t)
        for i, (clave, txt) in enumerate((("inv_x", "Invertir X"), ("inv_y", "Invertir Y"))):
            bx = X0 + 20 + i * 160
            cv.tx(bx, y + 28, txt, 13, C["txt3"] if apag else C["txt"], "sb", "lm", tags=t)
            cv.interruptor(bx + 96, y + 16, c[clave], tags=t, apagado=apag,
                           al_clic=lambda k=clave: self.cambiar(("palancas", self.lado, k), not self.cfg[k],
                                                                self.dibujar_panel))

    def _fila_recorrido(self, y):
        cv, t, c, apag = self.cv, ("panel", "pag"), self.cfg, self.bloq
        cv.tx(X0 + 20, y + 22, "Recorrido", 13, C["txt3"] if apag else C["txt"], "sb", "lm", tags=t)
        claves = [k for k, _ in RECORRIDOS]
        cv.segmentado(X0 + PANEL_W - 20 - 3 * 72 - 8, y + 9, [n for _, n in RECORRIDOS],
                      claves.index(c["recorrido"]) if c["recorrido"] in claves else 0, 72, 26, tags=t, apagado=apag,
                      al_elegir=lambda j: self.cambiar(("palancas", self.lado, "recorrido"), claves[j],
                                                       self._tras_recorrido))

    def _tras_recorrido(self):
        self.dibujar_panel()
        if not self.avanzadas:
            self.dibujar_circulo()

    def _fila_cambiar(self, y):
        on = bool(self.e.config().get("cambiar_palancas"))
        self.fila_interruptor(X0 + 20, y + 8, PANEL_W - 40, "Intercambiar palancas", "Las dos: la izquierda hace de "
                              "derecha y al revés", on,
                              lambda: self.cambiar(("cambiar_palancas",), not on, self.dibujar_panel),
                              apagado=self.bloq)

    def _fila_anti_rebote(self, y):
        self.fila_interruptor(X0 + 20, y + 8, PANEL_W - 40, "Anti-rebote al soltar", "Quita el tirón al lado contrario "
                              "al soltar de golpe", self.cfg["anti_rebote"],
                              lambda: self.cambiar(("palancas", self.lado, "anti_rebote"),
                                                   not self.cfg["anti_rebote"], self.dibujar_panel),
                              apagado=self.bloq)

    def _fila_borde(self, y):
        self.fila_interruptor(X0 + 20, y + 8, PANEL_W - 40, "Botón al empujar a fondo", "Pulsa un botón al llevar el "
                              "stick al borde", self.cfg["borde"],
                              lambda: self.cambiar(("palancas", self.lado, "borde"), not self.cfg["borde"],
                                                   self.dibujar_panel),
                              apagado=self.bloq)

    def _fila_borde_cfg(self, y):
        cv, t, c = self.cv, ("panel", "pag"), self.cfg
        apag = self.bloq or not c["borde"]
        tipo = self.e.config()["tipo"]
        col = C["txt3"] if apag else C["txt2"]
        cv.tx(X0 + 20, y + 21, "Pulsa", 13, col, "sb", "lm", tags=t)
        aviso = self.aviso_bloqueo if self.bloq else (lambda: self.v.toast("Activa primero «Botón al empujar a fondo»."))
        self.campo(X0 + 66, y + 4, 104, datos.nombre_salida(c["borde_boton"], tipo),
                   lambda: [(datos.nombre_salida(k, tipo), lambda k=k: self.cambiar(
                       ("palancas", self.lado, "borde_boton"), k, self.dibujar_panel)) for k in datos.SALIDAS_MANDO],
                   h=34, apagado=apag, al_bloqueado=aviso)
        cv.tx(X0 + 184, y + 21, "desde", 13, col, "sb", "lm", tags=t)
        self.campo(X0 + 234, y + 4, PANEL_W - 254, f"{c['borde_umbral']} %",
                   lambda: [(f"{u} %", lambda u=u: self.cambiar(("palancas", self.lado, "borde_umbral"), u,
                                                                self.dibujar_panel)) for u in UMBRALES_BORDE],
                   h=34, apagado=apag, al_bloqueado=aviso)

    def _fila_avanzadas(self, y):
        self.cv.boton(X0 + 20, y + 10, PANEL_W - 40, 40,
                      "‹  Cerrar opciones avanzadas" if self.avanzadas else "⚙  Opciones avanzadas de palancas  ›",
                      "sec", 13, tags=("panel", "pag"), al_clic=self.alternar_avanzadas)

    def dibujar_desl(self, i, y=None):
        clave, etiqueta, lo, hi, paso, fmt = DESL[i]
        tag = f"desl_{clave}"
        if y is None:                                  # redibujarlo donde está (si se ve)
            y = getattr(self, "y_fila", {}).get(tag)
            if y is None:
                return
        self.cv.borrar(tag)
        c = self.cfg
        v = c[clave]
        texto = pct(v) if fmt is None else fmt.format(int(v) if clave == "rotacion" else v)
        if clave == "rotacion" and v == 0:
            texto = "0°"
        if clave == "diag" and v == 45:
            texto = "45° (normal)"
        sin_cruceta = clave == "diag" and c["modo"] not in ("cruceta", "wasd")
        apag = self.bloq or (clave == "curvatura" and c["curva"] not in ("concava", "s")) or sin_cruceta
        if clave == "sens" and v == 100:
            texto = "100 % (normal)"

        def mover(frac, fin):
            nuevo = round(lo + round(frac * (hi - lo) / paso) * paso, 1)
            nuevo = int(nuevo) if nuevo == int(nuevo) else nuevo
            if clave == "dz_in":
                nuevo = min(nuevo, self.cfg["dz_out"] - 10)
            if clave == "dz_out":
                nuevo = max(nuevo, self.cfg["dz_in"] + 10)
            if nuevo != self.cfg[clave]:
                self.e.poner(("palancas", self.lado, clave), nuevo)
                self.dibujar_desl(i)
                if clave in ("dz_in", "dz_out", "rotacion", "diag") and not self.avanzadas:
                    self.dibujar_circulo()
                if clave not in SIN_GRAFICA and not self.avanzadas:
                    self.dibujar_grafica()
            if fin:
                self.pie_dibujar()

        if self.bloq:
            bloqueado = self.aviso_bloqueo
        elif sin_cruceta:
            bloqueado = lambda: self.v.toast("El ancho de las diagonales solo cuenta si la palanca funciona como "   # noqa: E731
                                             "«Cruceta» o «W A S D».")
        else:
            bloqueado = lambda: self.v.toast("La curvatura solo cambia las curvas Cóncava y En S.")   # noqa: E731
        self.cv.deslizador(X0 + 20, y, PANEL_W - 40, (v - lo) / (hi - lo), etiqueta, texto,
                           tags=(tag, "panel", "pag"), apagado=apag, al_mover=mover, al_bloqueado=bloqueado)

    # ================================================================================ acciones
    def poner_curva(self, curva):
        if self.bloq:
            return self.aviso_bloqueo()
        c = self.cfg
        if curva == "personalizada" and c["curva"] != "personalizada":
            # empieza con la forma de la curva que había, para retocarla
            self.e.poner(("palancas", self.lado, "puntos"),
                         [round(procesado.curva((i + 1) / 5, c), 3) for i in range(4)])
        self.cambiar(("palancas", self.lado, "curva"), curva, self._tras_curva)

    def _tras_curva(self):
        self.dibujar_tipo()
        self.dibujar_grafica()
        self.dibujar_desl([d[0] for d in DESL].index("curvatura"))

    def poner_modo(self, modo):
        self.cambiar(("palancas", self.lado, "modo"), modo, self._tras_modo)

    def _tras_modo(self):
        self.dibujar_modos()
        self.dibujar_circulo()
        self.dibujar_desl([d[0] for d in DESL].index("diag"))

    # ================================================================================ en vivo
    def tick(self, ent):
        x, y = (ent["lx"], ent["ly"]) if self.lado == "izq" else (ent["rx"], ent["ry"])
        ox, oy = self.proc[self.lado].procesar(x, y, self._cfg_vivo(), time.perf_counter())
        if self.avanzadas:
            return self.tick_avanzadas(x, y)
        clave = (round(x, 3), round(y, 3), round(ox, 3), round(oy, 3))
        if clave == self.ultimo:
            return
        self.ultimo = clave
        self.rastro.append((ox, oy))
        self.dibujar_vivo((x, y, ox, oy))

    def dibujar_vivo(self, d):
        cv = self.cv
        cv.delete("vivo")
        if d is None:
            d = (0.0, 0.0, 0.0, 0.0)
        x, y, ox, oy = d
        t = ("vivo", "pag")
        # rastro de lo que recibe el juego
        pts = list(self.rastro)
        fondo, acc = rgba(C["pozo"]), rgba(C["acc2"])
        for i in range(1, len(pts)):
            a = i / len(pts)
            col = "#%02x%02x%02x" % tuple(int(fondo[j] + (acc[j] - fondo[j]) * a) for j in range(3))
            (x0, y0), (x1, y1) = pts[i - 1], pts[i]
            cv.create_line(CX + x0 * R, CY - y0 * R, CX + x1 * R, CY - y1 * R, fill=col, width=2.5, tags=t,
                           capstyle="round")
        r = math.hypot(x, y)
        dx, dy = (x / r, y / r) if r > 1 else (x, y)
        cv.circ(CX + dx * R, CY - dy * R, 5, fill=C["txt3"], tags=t)
        cv.brillo(CX + ox * R - 8, CY - oy * R - 8, 16, 16, 8, C["blanco"], 120, 5, tags=t)
        cv.circ(CX + ox * R, CY - oy * R, 7, fill=C["blanco"], outline=C["acc"], ancho=2.5, tags=t)
        cv.tx(VX + VW - 20, VY + 20, f"X {_num(ox)}   Y {_num(oy)}", 12, C["txt2"], "sb", "ra", tags=t)
        # en la gráfica: dónde está ahora el dedo. Como mucho 20 veces/s: está en la otra tarjeta y redibujar las dos
        # a la vez cuesta casi el doble
        ahora = time.perf_counter()
        if ahora - getattr(self, "_t_marca", 0) >= 0.05 or (x, y) == (0.0, 0.0):
            self._t_marca = ahora
            cv.delete("vivo_g")
            tg = ("vivo_g", "pag")
            rr_ = min(1.0, r)
            gx, gy = self._xy(rr_, procesado.magnitud(rr_, self.cfg))
            if rr_ > 0.005:
                cv.create_line(gx, GY, gx, GY + GH, fill=C["line2"], dash=(3, 3), tags=tg)
                cv.circ(gx, gy, 5, fill=C["blanco"], tags=tg)
        # qué manda si no funciona como palanca
        modo = self.cfg["modo"]
        if modo != "palanca":
            s = procesado.como_salida(ox, oy, modo, self.cfg.get("diag", procesado.DIAG_DEFECTO))
            if "cruceta" in s:
                txt = "Cruceta: " + (" ".join(datos.nombre_salida(k, "x360") for k in
                                              ("Arriba", "Abajo", "Izq", "Der") if k in s["cruceta"]) or "—")
            elif "teclas" in s:
                txt = "Teclas: " + (" + ".join(sorted(s["teclas"], key=lambda k: (k == "Shift", k))) or "—")
            else:
                txt = f"Ratón: {round(math.hypot(*s['raton']) * 100)} %"
            cv.tx(VX + VW - 20, VY + VH - 20, txt, 11, C["acc2"], "sb", "rm", tags=t)
