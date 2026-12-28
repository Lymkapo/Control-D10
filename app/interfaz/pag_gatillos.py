"""Pantalla «Gatillos»: dónde empieza y acaba el recorrido, la curva y el disparo rápido. Se ve en vivo."""
import datos
import modelos
import procesado
from pagina_base import PH, PY, X0, Y0, Pagina
from tema import C, PANEL_W, rgba

LADOS = [("izq", "Izquierdo · LT"), ("der", "Derecho · RT")]
CURVAS = [("lineal", "Lineal"), ("concava", "Cóncava"), ("s", "En S"), ("personalizada", "Personalizada")]
DISPAROS = [("normal", "Normal", "Todo el recorrido"), ("fijo", "Rápido · fijo", "Dispara al pasar un punto"),
            ("adaptativo", "Rápido · adaptativo", "Se suelta al aflojar un poco")]
RAPIDEZ = ["Lenta", "Media", "Rápida"]
# deslizadores: clave, etiqueta, mínimo, máximo, paso
DESL = [("inicio", "Empieza a contar en", 0, 40, 1),
        ("maximo", "Llega al máximo en", 60, 100, 1),
        ("antimuerta", "Zona antimuerta", 0, 30, 1),
        ("punto", "Punto de disparo (rápido · fijo)", 5, 95, 1),
        ("rapidez", "Rapidez del adaptativo", 0, 2, 1)]

VX, VY, VW, VH = 236, Y0 + 58, 330, 280         # «En vivo»
BX, BY, BW, BH = VX + 60, VY + 54, 60, 196      # barra del gatillo
GX0, GW0 = 584, 380                             # «Curva de respuesta»
GX, GY, GW, GH = GX0 + 54, VY + 56, 300, 182
YB = VY + VH                                    # bajo las dos tarjetas


class PaginaGatillos(Pagina):
    VIVAS = ("vivo", "barra", "grafica")
    APARTADO = "gatillos"
    def __init__(self, v):
        super().__init__(v)
        self.lado = self.e.ui().get("gatillos_lado", "izq")
        self.proc = {"izq": procesado.Gatillo(), "der": procesado.Gatillo()}
        self.ultimo = None

    @property
    def cfg(self):
        return self.e.config()["gatillos"][self.lado]

    def ruta(self, clave=None):
        return ("gatillos", self.lado) + ((clave,) if clave else ())

    # ================================================================================ dibujo
    def dibujar(self):
        cv = self.cv
        self.titulo("Gatillos", "Dónde empieza y acaba el recorrido, la curva y el disparo rápido.")
        cv.segmentado(712, Y0 + 2, [n for _, n in LADOS], [k for k, _ in LADOS].index(self.lado), 122, tags="pag",
                      al_elegir=self.poner_lado)
        cv.rr(VX, VY, VW, VH, 16, fill=C["card"], outline=C["line"], tags="pag")
        cv.tx(VX + 20, VY + 16, "En vivo", 15, C["txt"], "b", tags="pag")
        cv.rr(GX0, VY, GW0, VH, 16, fill=C["card"], outline=C["line"], tags="pag")
        cv.tx(GX0 + 20, VY + 16, "Curva de respuesta", 15, C["txt"], "b", tags="pag")
        self.dibujar_barra()
        self.dibujar_grafica()
        self.dibujar_tipo()
        self.dibujar_disparo()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)
        self.ultimo = None
        self.dibujar_vivo(0.0)

    def poner_lado(self, i):
        self.lado = LADOS[i][0]
        self.e.guardar_ui(gatillos_lado=self.lado)
        self.v.dibujar_pagina()

    # ----------------------------------------------------------------- barra «En vivo» (fija)
    def dibujar_barra(self):
        cv = self.cv
        cv.borrar("barra")
        t = ("barra", "pag")
        c = self.cfg
        cv.rr(BX, BY, BW, BH, 16, fill=C["pozo"], outline=C["line2"], tags=t)
        cv.tx(BX - 12, BY + 4, "0 %", 11, C["txt3"], anchor="ra", tags=t)
        cv.tx(BX - 12, BY + BH - 16, "100 %", 11, C["txt3"], anchor="ra", tags=t)
        # leyenda
        items = [("Zona muerta 0–%d %%" % c["inicio"] if c["inicio"] else "Sin zona muerta", "zona"),
                 ("Máximo al %d %%" % c["maximo"], "max")]
        if c["dos_etapas"]:
            items.insert(1, ("2.ª etapa al %d %%" % c["etapa_punto"], "etapa"))
        elif c["disparo"] == "fijo" and not c["como_boton"]:
            items.insert(1, ("Dispara al %d %%" % c["punto"], "disparo"))
        for i, (txt, tipo) in enumerate(items):
            yy = VY + VH - 80 + i * 24
            x = BX + BW + 44
            if tipo == "zona":
                cv.rr(x, yy - 6, 14, 12, 3, fill=rgba(C["acc"], 70), tags=t)
            elif tipo == "disparo":
                cv.ln([(x, yy), (x + 14, yy)], C["txt"], 2, tags=t)
            elif tipo == "etapa":
                cv.create_line(x, yy, x + 14, yy, fill=C["aviso"], dash=(4, 2), width=2, tags=t)
            else:
                cv.create_line(x, yy, x + 14, yy, fill=C["txt2"], dash=(3, 2), width=1.5, tags=t)
            cv.tx(x + 22, yy, txt, 12, C["txt2"], anchor="lm", tags=t)

    # ----------------------------------------------------------------- gráfica
    def _puntos_curva(self):
        c = self.cfg
        if c["como_boton"] or c["disparo"] != "normal":
            u = c["punto"] / 100 if (c["disparo"] == "fijo" and not c["como_boton"]) else max(0.02, c["inicio"] / 100)
            return [(0, 0), (u, 0), (u, 1), (1, 1)]
        return [(i / 120, procesado.gatillo_magnitud(i / 120, c)) for i in range(121)]

    def _xy(self, r, m):
        return GX + GW * r, GY + GH * (1 - m)

    def _puntos_edit(self):
        c = self.cfg
        a, b = c["inicio"] / 100, max(c["inicio"] / 100 + 0.01, c["maximo"] / 100)
        out = []
        for i in range(4):
            r = a + (i + 1) / 5 * (b - a)
            out.append(self._xy(r, procesado.gatillo_magnitud(r, c)))
        return out

    def dibujar_grafica(self):
        cv = self.cv
        cv.borrar("grafica")
        t = ("grafica", "pag")
        c = self.cfg
        self.grafica(GX, GY, GW, GH, self._puntos_curva(), t)
        if c["como_boton"]:
            nombre = "Como botón"
        elif c["disparo"] != "normal":
            nombre = dict((k, n) for k, n, _ in DISPAROS)[c["disparo"]]
        else:
            nombre = dict(CURVAS)[c["curva"]]
        cv.tx(GX0 + GW0 - 20, VY + 20, nombre, 12, C["acc2"], "sb", "ra", tags=t)
        if c["curva"] == "personalizada" and c["disparo"] == "normal" and not c["como_boton"]:
            for i, (px, py) in enumerate(self._puntos_edit()):
                cv.circ(px, py, 7, fill=C["blanco"], outline=C["acc"], ancho=2.5, tags=t)
                cv.zona(t, px - 11, py - 11, px + 11, py + 11, None,
                        arrastrar=lambda x, y, fase, i=i: self.arrastrar_punto(i, y, fase))
        cv.tag_raise("vivo")

    def arrastrar_punto(self, i, py, fase):
        if self.bloq:
            if fase == "inicio":
                self.aviso_bloqueo()
            return
        c = self.cfg
        m = max(0.0, min(1.0, 1 - (py - GY) / GH))
        am = c["antimuerta"] / 100
        p = (m - am) / (1 - am) if am < 1 else 0
        puntos = list(c["puntos"])
        abajo = puntos[i - 1] if i > 0 else 0.0
        arriba = puntos[i + 1] if i < 3 else 1.0
        puntos[i] = round(max(abajo, min(arriba, p)), 3)
        self.e.poner(self.ruta("puntos"), puntos)
        self.dibujar_grafica()
        if fase == "fin":
            self.pie_dibujar()

    def dibujar_tipo(self):
        cv = self.cv
        cv.borrar("tipo")
        t = ("tipo", "pag")
        self.seccion(236, YB + 16, "Tipo de curva", tags=t)
        claves = [k for k, _ in CURVAS]
        apag = self.bloq or self.cfg["como_boton"] or self.cfg["disparo"] != "normal"
        cv.segmentado(236, YB + 34, [n for _, n in CURVAS], claves.index(self.cfg["curva"]), 104, tags=t,
                      apagado=apag, al_elegir=lambda i: self.poner_curva(claves[i]))

    def dibujar_disparo(self):
        cv = self.cv
        cv.borrar("disparo")
        t = ("disparo", "pag")
        self.seccion(236, YB + 94, "Modo de disparo", tags=t)
        for i, (clave, titulo, sub) in enumerate(DISPAROS):
            self.tarjeta_opcion(236 + i * 246, YB + 112, 238, 72, titulo, sub, self.cfg["disparo"] == clave,
                                lambda c=clave: self.poner_disparo(c), tags=t)

    # ----------------------------------------------------------------- panel derecho
    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        cv.tx(X0 + 20, PY + 18, "Gatillo " + ("izquierdo (LT)" if self.lado == "izq" else "derecho (RT)"), 18,
              C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Los cambios se notan al momento.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        self.panel_filas(self.filas_panel())

    def filas_panel(self):
        """Filas del panel (la rueda las mueve): lo de siempre y, debajo, «Más ajustes» (gatillo de dos etapas)."""
        filas = [(f"desl_{d[0]}", 54, lambda y, i=i: self.dibujar_desl(i, y)) for i, d in enumerate(DESL)]
        filas.append(("como_boton", 64, self._fila_como_boton))
        if "motores_gatillo" not in modelos.ficha(self.modelo).extras:
            filas.append(("info", 56, lambda y: self.info(X0 + 20, y + 4, PANEL_W - 40,
                                                          f"El {modelos.corto(self.modelo)} no tiene vibración en los gatillos.")))
        filas += [("mas", 40, lambda y: self.seccion_panel(y, "MÁS AJUSTES")),
                  ("dos_etapas", 56, self._fila_dos_etapas),
                  ("etapa_media", 48, lambda y: self._fila_etapa(y, "etapa_media", "Media pulsación hace")),
                  ("etapa_fondo", 48, lambda y: self._fila_etapa(y, "etapa_fondo", "A fondo hace")),
                  ("etapa_sigue", 56, self._fila_etapa_sigue),
                  ("desl_etapa_punto", 54, self._desl_etapa_punto)]
        return filas

    def _fila_como_boton(self, y):
        t = ("panel", "pag")
        self.cv.ln([(X0 + 20, y + 2), (X0 + PANEL_W - 20, y + 2)], C["line"], tags=t)
        self.fila_interruptor(X0 + 20, y + 18, PANEL_W - 40, "Como botón", "Todo o nada, sin recorrido",
                              self.cfg["como_boton"], self.poner_como_boton, tags=t, apagado=self.bloq)

    def _fila_dos_etapas(self, y):
        self.fila_interruptor(X0 + 20, y + 8, PANEL_W - 40, "Dos etapas", "Media pulsación hace una cosa; a fondo, otra",
                              self.cfg["dos_etapas"], self.poner_dos_etapas, apagado=self.bloq)

    def _txt_salidas(self, lista):
        tipo = self.e.config()["tipo"]
        return " + ".join(datos.nombre_salida(k, tipo) for k in lista) if lista else "Nada"

    def _aviso_etapas(self):
        if self.bloq:
            return self.aviso_bloqueo()
        self.v.toast("Activa primero «Dos etapas».")

    def _fila_etapa(self, y, clave, texto):
        c = self.cfg
        apag = self.bloq or not c["dos_etapas"]
        tipo = self.e.config()["tipo"]
        self.cv.tx(X0 + 20, y + 21, texto, 13, C["txt3"] if apag else C["txt2"], "sb", "lm", tags=("panel", "pag"))
        valor = list(c[clave])
        if clave == "etapa_fondo" and c["etapa_sigue"] and valor:
            valor = list(dict.fromkeys(list(c["etapa_media"]) + valor))
        opciones = lambda: ([(datos.nombre_salida(k, tipo), lambda k=k: self.cambiar(self.ruta(clave), [k], self._todo))
                             for k in datos.SALIDAS_MANDO] + [None, ("Nada", lambda: self.cambiar(self.ruta(clave), [],
                                                                                                  self._todo))])
        self.campo(X0 + PANEL_W - 20 - 130, y + 4, 130, self._txt_salidas(valor), opciones, h=34, apagado=apag,
                   al_bloqueado=self._aviso_etapas)

    def _fila_etapa_sigue(self, y):
        c = self.cfg
        self.fila_interruptor(X0 + 20, y + 8, PANEL_W - 40, "A fondo, sin soltar la media",
                              "Manda las dos a la vez (p. ej. LT + RB)", c["etapa_sigue"],
                              lambda: self.cambiar(self.ruta("etapa_sigue"), not self.cfg["etapa_sigue"], self._todo),
                              apagado=self.bloq or not c["dos_etapas"])

    def _desl_etapa_punto(self, y):
        tag = "desl_etapa_punto"
        self.cv.borrar(tag)
        c = self.cfg
        lo, hi = 50, 95
        v = c["etapa_punto"]

        def mover(frac, fin):
            nuevo = round(lo + frac * (hi - lo))
            if nuevo != self.cfg["etapa_punto"]:
                self.e.poner(self.ruta("etapa_punto"), nuevo)
                self._desl_etapa_punto(self.y_fila.get(tag, y))
                self.dibujar_barra()
                self.ultimo = None
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(X0 + 20, y, PANEL_W - 40, (v - lo) / (hi - lo), "La 2.ª etapa empieza en", f"{v} %",
                           tags=(tag, "panel", "pag"), apagado=self.bloq or not c["dos_etapas"], al_mover=mover,
                           al_bloqueado=self._aviso_etapas)

    def poner_dos_etapas(self):
        if self.bloq:
            return self.aviso_bloqueo()
        nuevo = not self.cfg["dos_etapas"]
        if nuevo and not self.cfg["etapa_media"]:          # de entrada, la media pulsación hace lo del propio gatillo
            self.e.poner(self.ruta("etapa_media"), ["LT" if self.lado == "izq" else "RT"])
        self.cambiar(self.ruta("dos_etapas"), nuevo, self._todo)

    def dibujar_desl(self, i, y=None):
        clave, etiqueta, lo, hi, paso = DESL[i]
        tag = f"desl_{clave}"
        if y is None:
            y = getattr(self, "y_fila", {}).get(tag)
            if y is None:
                return
        self.cv.borrar(tag)
        c = self.cfg
        v = c[clave]
        texto = RAPIDEZ[v] if clave == "rapidez" else f"{v} %"
        apag = self.bloq or (clave == "punto" and (c["disparo"] != "fijo" or c["como_boton"])) or \
            (clave == "rapidez" and (c["disparo"] != "adaptativo" or c["como_boton"]))

        def mover(frac, fin):
            nuevo = lo + round(frac * (hi - lo) / paso) * paso
            if clave == "inicio":
                nuevo = min(nuevo, self.cfg["maximo"] - 10)
            if clave == "maximo":
                nuevo = max(nuevo, self.cfg["inicio"] + 10)
            if nuevo != self.cfg[clave]:
                self.e.poner(self.ruta(clave), nuevo)
                self.dibujar_desl(i)
                self.dibujar_barra()
                self.dibujar_grafica()
                self.ultimo = None
            if fin:
                self.pie_dibujar()

        def bloqueado():
            if self.bloq:
                return self.aviso_bloqueo()
            if clave == "punto":
                return self.v.toast("El punto de disparo solo cuenta en «Rápido · fijo».")
            self.v.toast("La rapidez solo cuenta en «Rápido · adaptativo».")
        self.cv.deslizador(X0 + 20, y, PANEL_W - 40, (v - lo) / (hi - lo), etiqueta, texto,
                           tags=(tag, "panel", "pag"), apagado=apag, al_mover=mover, al_bloqueado=bloqueado)

    # ================================================================================ acciones
    def _todo(self):
        self.dibujar_barra()
        self.dibujar_grafica()
        self.dibujar_tipo()
        self.dibujar_disparo()
        self.dibujar_panel()
        self.ultimo = None

    def poner_curva(self, curva):
        c = self.cfg
        if self.bloq:
            return self.aviso_bloqueo()
        if c["como_boton"] or c["disparo"] != "normal":
            return self.v.toast("La curva solo cuenta con el disparo «Normal».")
        if curva == "personalizada" and c["curva"] != "personalizada":
            self.e.poner(self.ruta("puntos"), [round(procesado.curva((i + 1) / 5, c), 3) for i in range(4)])
        self.cambiar(self.ruta("curva"), curva, self._todo)

    def poner_disparo(self, modo):
        self.cambiar(self.ruta("disparo"), modo, self._todo)

    def poner_como_boton(self):
        self.cambiar(self.ruta("como_boton"), not self.cfg["como_boton"], self._todo)

    # ================================================================================ en vivo
    def tick(self, ent):
        v = ent["lt"] if self.lado == "izq" else ent["rt"]
        if self.cfg["dos_etapas"]:
            e = procesado.etapa(v, self.cfg)
            salida, on = (1.0 if e else 0.0), e
        else:
            salida, on = self.proc[self.lado].procesar(v, self.cfg)
        clave = (round(v, 3), round(salida, 3), on)
        if clave == self.ultimo:
            return
        self.ultimo = clave
        self.dibujar_vivo(v, salida, on)

    def dibujar_vivo(self, v, salida=0.0, on=False):
        cv = self.cv
        cv.delete("vivo")
        t = ("vivo", "pag")
        c = self.cfg
        # relleno: hasta donde llega el dedo
        if v > 0.005:
            h = max(10, round((BH - 6) * v))
            cv.brillo(BX + 3, BY + 3, BW - 6, h, 13, C["acc"], 110, 8, tags=t)
            cv.rr(BX + 3, BY + 3, BW - 6, h, 13, fill=C["acc"], tags=t)
        if c["inicio"]:
            cv.rr(BX + 3, BY + 3, BW - 6, max(6, round((BH - 6) * c["inicio"] / 100)), 6,
                  fill=rgba(C["acc"], 70), tags=t)
        if c["dos_etapas"]:
            yd = BY + 3 + (BH - 6) * c["etapa_punto"] / 100
            cv.create_line(BX - 8, yd, BX + BW + 8, yd, fill=C["aviso"], dash=(4, 2), width=2, tags=t)
        elif c["disparo"] == "fijo" and not c["como_boton"]:
            yd = BY + 3 + (BH - 6) * c["punto"] / 100
            cv.ln([(BX - 8, yd), (BX + BW + 8, yd)], C["txt"], 2, tags=t)
        ym = BY + 3 + (BH - 6) * c["maximo"] / 100
        cv.create_line(BX - 8, ym, BX + BW + 8, ym, fill=C["txt2"], dash=(3, 2), width=1.5, tags=t)
        yn = BY + 3 + (BH - 6) * v
        cv.create_polygon(BX + BW + 6, yn, BX + BW + 16, yn - 7, BX + BW + 16, yn + 7, fill=C["txt"], tags=t)
        # números
        x = BX + BW + 44
        cv.tx(x, VY + 60, f"{round(salida * 100)} %", 34, C["txt"], "b", tags=t)
        cv.tx(x + 2, VY + 108, f"{round(salida * 255)} de 255 · dedo al {round(v * 100)} %", 12, C["txt2"], tags=t)
        if c["dos_etapas"]:
            txt = ("Suelto", "Media: " + self._txt_salidas(c["etapa_media"]),
                   "A fondo: " + self._txt_salidas(list(dict.fromkeys(
                       (list(c["etapa_media"]) if c["etapa_sigue"] else []) + list(c["etapa_fondo"])))))[int(on)]
            wb = cv.ancho_texto(txt, 12, "sb") + 24
            cv.rr(x + 2, VY + 134, wb, 26, 13, fill=C["acc_suave"] if on else C["card2"],
                  outline=C["acc"] if on else C["line"], tags=t)
            cv.tx(x + 2 + wb / 2, VY + 147, txt, 12, C["txt"] if on else C["txt3"], "sb", "mm", tags=t)
        elif on:
            cv.rr(x + 2, VY + 134, 104, 26, 13, fill=C["acc_suave"], outline=C["acc"], tags=t)
            cv.tx(x + 54, VY + 147, "Disparando", 12, C["txt"], "sb", "mm", tags=t)
        else:
            cv.rr(x + 2, VY + 134, 104, 26, 13, fill=C["card2"], outline=C["line"], tags=t)
            cv.tx(x + 54, VY + 147, "Suelto", 12, C["txt3"], "sb", "mm", tags=t)
        # en la gráfica: dónde está ahora el dedo
        if v > 0.005:
            gx = GX + GW * v
            cv.create_line(gx, GY, gx, GY + GH, fill=C["line2"], dash=(3, 3), tags=t)
            cv.circ(gx, GY + GH * (1 - salida), 5, fill=C["blanco"], tags=t)
