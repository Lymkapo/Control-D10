"""Pantalla «Panel táctil»: el panel de los mandos de PlayStation.
En «Botones por zonas» cada zona se edita con el mismo panel derecho que un botón (PaginaBotones).
"""
import collections
import time

import datos
import tactil as tc
from datos import texto_accion
from pag_botones import PaginaBotones, _recortar
from pagina_base import PH, PY, X0, Pagina
from pag_movimiento import NECESITA, PaginaMovimiento, coma
from tema import C, F, PANEL_W, mezcla

PX, PYY, PW, PHH = 330, 276, 540, 263       # el panel dibujado
OPCIONES = ["Apagado", "Ratón", "Botones por zonas", "Solo el clic", "Al juego"]
SUBS = {"apagado": "El panel no hace nada, ni siquiera al hundirlo.", "raton": "Deslizas el dedo → se mueve el puntero. Pulsar el panel = clic.",
        "clic": "El panel es un botón más. Lo que hace se elige en Botones, en «Panel táctil».",
        "juego": "El juego recibe los dedos y el clic del panel tal cual, como con un mando de PS4."}
ZONAS = [2, 4, 6]


class PaginaTactil(PaginaBotones):
    APARTADO = "tactil"
    con_combos = False
    clave_ui = None

    @property
    def VIVAS(self):                          # con zonas, tocar una en el mando la elige: cambian el dibujo y el panel
        return ("vivo", "centro", "panel") if self.cfg["modo"] == "zonas" else ("vivo",)

    def __init__(self, v):
        Pagina.__init__(self, v)
        self.vista = "frente"
        self.sel = f"Z{min(self.v.__dict__.get('_zona_sel', 1), self.cfg['zonas'])}"
        self.hueco, self.pestana, self.antes, self.combo_i = 0, None, set(), 0
        self.estela = collections.deque(maxlen=60)
        self._vivo = None

    @property
    def cfg(self):
        return self.e.config()["tactil"]

    # ---------------------------------------------------------------- lo que pide el editor de Botones
    def cfg_boton(self, k):
        return self.cfg["acciones"][int(k[1:]) - 1]

    def ruta_b(self, campo):
        return ("tactil", "acciones", int(self.sel[1:]) - 1, campo)

    def restablecer_boton(self, k):
        self.e.poner(("tactil", "acciones", int(k[1:]) - 1), datos.zona_defecto())

    def _redibujar_etq(self, k):
        self.dibujar_centro()

    def refrescar_resaltes(self, pulsados):
        pass

    def al_restablecer(self):
        self.v.dibujar_pagina()

    def elegir(self, k):
        self.sel = k
        self.v._zona_sel = int(k[1:])
        self.hueco, self.pestana = 0, self.cfg_boton(k)["tipo"]
        self.dibujar_centro()
        self.dibujar_panel()

    # ================================================================================ dibujo
    def dibujar(self):
        self.titulo("Panel táctil", "El panel grande del centro del mando: úsalo como ratón o divídelo en botones.")
        self.cv.segmentado(250, 206, OPCIONES, tc.MODOS.index(self.cfg["modo"]), 139, 33, tags="pag", al_elegir=self.elegir_modo)
        self.dibujar_centro()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)

    def elegir_modo(self, i):
        modo = tc.MODOS[i]
        if modo == "juego" and self.e.config()["tipo"] != "ps4" and not self.bloq:
            self.v.toast("«Al juego» necesita «El juego ve: PS4». Cámbialo arriba.")
            return self.v.dibujar_pagina()
        self.cambiar(("tactil", "modo"), modo, self.v.dibujar_pagina)

    def dibujar_centro(self):
        cv, c, t = self.cv, self.cfg, ("centro", "pag")
        cv.borrar("centro")
        self._vivo = None
        modo = c["modo"]
        arriba, abajo = ("#3b3e48", "#2a2c34") if C["nombre"] == "oscuro" else ("#dfe2ea", "#c9cdd8")
        cv.pieza(PX, PYY, PW, PHH, 22, (arriba, abajo), outline="#555862" if C["nombre"] == "oscuro" else "#a9adba", ancho=1.5, sombra=C["tema"] == "tactil", tags=t)
        cx = PX + PW / 2
        if modo == "zonas":
            self.dibujar_zonas(t)
            cv.tx(cx, 560, "Toca una zona del dibujo, o la del mando, para cambiar lo que hace.", 12, C["txt3"], anchor="mm", tags=t)
        elif modo == "raton":
            der = "Clic der." if c["clic"] == "mitad" else "Clic izq."
            self._pies([("Izquierda", "Clic izq."), ("Derecha", der), ("Dos dedos", "Rueda" if c["dos_dedos"] else "Nada")], t)
        elif modo == "juego":
            cv.tx(cx, 560, "Lo que tocas aquí es lo que recibe el juego.", 12, C["txt3"], anchor="mm", tags=t)
        elif modo == "clic":
            self._pies([("Pulsar el panel", texto_accion(self.e.config()["botones"]["Touch"], self.e.config()["tipo"]))], t)
        else:
            cv.tx(cx, PYY + PHH / 2, "Apagado", 15, C["txt3"], "sb", "mm", tags=t)

    def _pies(self, pares, t):
        cv = self.cv
        anchos = [cv.ancho_texto(a + "  ", 12) + cv.ancho_texto(b, 12, "sb") + 26 for a, b in pares]
        x = PX + PW / 2 - (sum(anchos) + 8 * (len(pares) - 1)) / 2
        for (a, b), w in zip(pares, anchos):
            cv.rr(x, 556, w, 28, 9, fill=C["card"], outline=C["line"], tags=t)
            cv.tx(x + 13, 570, a, 12, C["txt3"], anchor="lm", tags=t)
            cv.tx(x + w - 13, 570, b, 12, C["txt"], "sb", "rm", tags=t)
            x += w + 8

    def dibujar_zonas(self, t):
        cv, n = self.cv, self.cfg["zonas"]
        col, fil = {2: (2, 1), 4: (2, 2), 6: (3, 2)}[n]
        w, h = PW / col, PHH / fil
        tipo = self.e.config()["tipo"]
        for i in range(n):
            x, y, k = PX + (i % col) * w, PYY + (i // col) * h, f"Z{i + 1}"
            on = k == self.sel
            cv.rr(x + 4, y + 4, w - 8, h - 8, 14, fill=(*[int(C["acc"].lstrip("#")[j:j + 2], 16) for j in (0, 2, 4)], 75) if on else (255, 255, 255, 9),
                  outline=C["acc"] if on else "#5a5e6a", ancho=2 if on else 1, tags=t)
            cv.tx(x + w / 2, y + h / 2 - 10, f"Zona {i + 1}", 12, C["txt3"], anchor="mm", tags=t)
            txt = texto_accion(self.cfg_boton(k), tipo)
            cv.tx(x + w / 2, y + h / 2 + 11, _recortar(cv, "Sin asignar" if txt == "Sin función" else txt, 15, "b", w - 30), 15, C["txt"], "b", "mm", tags=t)
            cv.zona(t, x, y, x + w, y + h, lambda k=k: self.elegir(k), onda=(14, (255, 255, 255), 40))

    # ---------------------------------------------------------------- panel derecho
    _aviso = PaginaMovimiento._aviso

    def desl(self, y, clave, titulo, a, b, paso, texto, sub=None):
        cv, tag = self.cv, "d_" + clave

        def pintar():
            cv.borrar(tag)
            v = self.cfg[clave]

            def mover(f, fin):
                n = round(round((a + f * (b - a)) / paso) * paso, 2)
                n = n if isinstance(paso, float) else int(n)
                if n != self.cfg[clave]:
                    self.e.poner(("tactil", clave), n)
                    pintar()
                if fin:
                    self.pie_dibujar()
            cv.deslizador(X0 + 20, y, PANEL_W - 40, (v - a) / (b - a), titulo, texto(v), (tag, "panel", "pag"), apagado=self.bloq,
                          al_mover=mover, al_bloqueado=self.aviso_bloqueo)
        pintar()
        if sub:
            cv.tx(X0 + 20, y + 44, sub, 11, C["txt3"], tags=("panel", "pag"))
        return y + (68 if sub else 54)

    def alternar(self, clave):
        self.cambiar(("tactil", clave), not self.cfg[clave], self._tras)

    def _tras(self):
        self.dibujar_centro()
        self.dibujar_panel()

    def dibujar_panel(self):
        cv, c, t = self.cv, self.cfg, ("panel", "pag")
        modo = c["modo"]
        if modo == "zonas":
            return self.panel_zona()
        cv.borrar("panel")
        self._filas_panel = None
        cv.tx(X0 + 20, PY + 18, OPCIONES[tc.MODOS.index(modo)], 18, C["txt"], "b", tags=t)
        i = cv.create_text(X0 + 20, PY + 46, anchor="nw", width=PANEL_W - 40, font=F(12), fill=C["txt2"], text=SUBS[modo], tags=t)
        y = cv.bbox(i)[3] + 16
        if modo == "raton":
            y = self.desl(y, "velocidad", "Velocidad del puntero", 0.2, 4.0, 0.1, coma)
            y = self.desl(y, "aceleracion", "Aceleración", 0, 4, 1, lambda v: tc.ACELERACIONES[v], "Deslizar rápido llega más lejos")
            cv.tx(X0 + 20, y + 2, "Pulsar el panel hace", 12, C["txt2"], tags=t)
            cv.segmentado(X0 + 20, y + 22, ["Clic izq.", "Izq. / der. por mitad"], 0 if c["clic"] == "izq" else 1, 148, 32, tags=t, tam=12,
                          apagado=self.bloq, al_elegir=lambda j: self.cambiar(("tactil", "clic"), ("izq", "mitad")[j], self._tras))
            self.fila_interruptor(X0 + 20, y + 80, PANEL_W - 40, "Tocar = clic", "Un toque ligero, sin hundir el panel", c["tocar"], tags=t,
                                  apagado=self.bloq, al_clic=lambda: self.alternar("tocar"))
            self.fila_interruptor(X0 + 20, y + 132, PANEL_W - 40, "Dos dedos = rueda", "Desliza con dos dedos para subir o bajar", c["dos_dedos"],
                                  tags=t, apagado=self.bloq, al_clic=lambda: self.alternar("dos_dedos"))
        elif modo == "clic":
            cv.boton(X0 + 20, y + 4, PANEL_W - 40, 40, "Elegir lo que hace en Botones", "sec", 13, tags=t, al_clic=self.ir_a_botones)
        elif modo == "juego":
            y = self._aviso(y, NECESITA, "Con Xbox 360 no se puede: ese mando no tiene panel táctil. Si lo cambias, esta opción se apaga y la app "
                                         "te avisa.")
            y = self._aviso(y + 12, None, "Solo sirve en juegos que ya usan el panel del mando de PS4 (por ejemplo, para abrir el mapa).")
            cv.tx(X0 + 20, y + 16, "Llega al juego", 12, C["txt2"], tags=t)
            self._filas_y = y + 46
        self._vivo = None

    def ir_a_botones(self):
        self.e.guardar_ui(botones_sel="Touch", botones_vista="frente")
        self.v.ir_a("botones")

    def panel_zona(self):
        cv, t, n = self.cv, ("panel", "pag"), int(self.sel[1:])
        cv.borrar("panel")
        b = self.cfg_boton(self.sel)
        if self.pestana is None:
            self.pestana = b["tipo"]
        cv.rr(X0 + 20, PY + 18, 46, 46, 12, fill=C["acc"], tags=t)
        cv.tx(X0 + 43, PY + 41, self.sel, 15, C["sobre_acc"], "b", "mm", tags=t)
        cv.tx(X0 + 78, PY + 22, f"Zona {n}", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 78, PY + 48, _recortar(cv, "Ahora hace: " + texto_accion(b, self.e.config()["tipo"]), 12, "r", 240), 12, C["txt2"], tags=t)
        cv.tx(X0 + 20, PY + 78, "Dividir el panel en", 12, C["txt2"], tags=t)
        cv.segmentado(X0 + 20, PY + 98, ["2", "4", "6"], ZONAS.index(self.cfg["zonas"]), 98, 28, tags=t, apagado=self.bloq,
                      al_elegir=lambda i: self.poner_zonas(ZONAS[i]))
        filas = self.filas_panel()
        filas.insert(1, ("hundir", 50, lambda y: self.fila_interruptor(
            X0 + 20, y + 4, PANEL_W - 40, "Hundir para activar", "Hundir el panel (clic) o solo tocar", self.cfg["hundir"], tags=t, apagado=self.bloq,
            al_clic=lambda: self.alternar("hundir"))))
        self.panel_filas(filas, y0=PY + 144, pista_arriba=(X0 + PANEL_W - 20, PY + 146))

    def poner_zonas(self, n):
        if int(self.sel[1:]) > n and not self.bloq:
            self.sel, self.pestana = "Z1", None
        self.cambiar(("tactil", "zonas"), n, self._tras)

    # ================================================================================ en vivo
    def tick(self, ent):
        ex, modo = self.e.extras(), self.cfg["modo"]
        dedos = ex.dedos
        hundido = "Touch" in ex.botones
        if modo == "zonas" and dedos and (hundido or not self.cfg["hundir"]):       # tocar la zona en el mando la elige
            k = f"Z{tc.zona_de(dedos[0][1], dedos[0][2], self.cfg['zonas']) + 1}"
            if k != self.sel and k not in self.antes:
                self.elegir(k)
            self.antes = {k}
        else:
            self.antes = set()
        ahora = time.monotonic()
        if len(dedos) == 1:
            self.estela.append((ahora, dedos[0][0], dedos[0][1], dedos[0][2]))
        while self.estela and (ahora - self.estela[0][0] > 0.6 or dedos and self.estela[0][1] != dedos[0][0]):
            self.estela.popleft()
        clave = (dedos, hundido, len(self.estela), modo)
        if clave == self._vivo:
            return
        self._vivo = clave
        cv, t = self.cv, ("vivo", "pag")
        cv.borrar("vivo")
        if modo == "juego":
            filas = [(f"Dedo {i + 1}", "tocando" if len(dedos) > i else "—", len(dedos) > i) for i in (0, 1)] + \
                    [("Clic del panel", "pulsado" if hundido else "—", hundido)]
            for i, (n, v, on) in enumerate(filas):
                y = self._filas_y + i * 24
                cv.circ(X0 + 26, y, 4, fill=C["ok"] if on else C["line2"], tags=t)
                cv.tx(X0 + 40, y, n, 13, C["txt2"], anchor="lm", tags=t)
                cv.tx(X0 + PANEL_W - 20, y, v, 13, C["txt"], "sb", "rm", tags=t)
        if modo == "apagado":
            return
        lugar = lambda x, y: (PX + 14 + x * (PW - 28), PYY + 14 + y * (PHH - 28))      # noqa: E731
        if len(self.estela) > 2 and modo != "zonas":
            cv.create_line(*[v for *_, x, y in self.estela for v in lugar(x, y)], fill=mezcla(C["acc"], "#33353e", 0.35), width=4, smooth=True,
                           capstyle="round", tags=t)
        for d in dedos:
            x, y = lugar(d[1], d[2])
            cv.circ(x, y, 22, fill=(*[int(C["acc"].lstrip("#")[j:j + 2], 16) for j in (0, 2, 4)], 130 if hundido else 70), tags=t)
            cv.circ(x, y, 11, fill="#ffffff", tags=t)


assert PH
