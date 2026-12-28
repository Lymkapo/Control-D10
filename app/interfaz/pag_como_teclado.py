"""Pantalla «Mando como teclado»: en el programa elegido, el mando entero hace de teclado y ratón.

Mismo dibujo etiquetado que «Botones»: cada etiqueta dice la tecla; al tocarla se abre «Elige una tecla».
Stick izquierdo → W A S D; stick derecho → ratón.
"""
import datos
import elegir_tecla
import modelos
from pag_botones import Y_CARTA, PaginaBotones, _recortar
from pagina_base import PY, X0, Y0
from teclado_tabla import nombre_tecla
from tema import C, PANEL_W, PANEL_X


class PaginaComoTeclado(PaginaBotones):
    con_combos = False
    APARTADO = "como_teclado"
    tinte = True
    clave_ui = None
    lleva_carta = True               # «Dónde funciona», también con el Xbox

    @property
    def fichas(self):
        return modelos.fichas_teclado(self.modelo)

    def __init__(self, v):
        super().__init__(v)
        self.vista = "frente"
        self.sel = None

    @property
    def ct(self):
        return self.e.config()["como_teclado"]

    def tecla(self, k):
        return self.ct["teclas"].get(k, "nada")

    def _accion(self, k):
        if k == "Cruceta":
            partes = [nombre_tecla(self.tecla(d), True) for d in datos.CRUCETA if self.tecla(d) != "nada"]
            return " · ".join(partes) or "—"
        if k == "M":
            return "—"
        idt = self.tecla(k)
        txt = nombre_tecla(idt) if idt != "nada" else "—"
        if k == "L3":
            return "W A S D" + (f" · {txt}" if idt != "nada" else "")
        if k == "R3":
            return "Ratón" + (f" · {txt}" if idt != "nada" else "")
        return txt

    @property
    def atenuar(self):
        return {k for k in self.botones_m + ["Cruceta"] if self._accion(k) in ("—",)}

    # ================================================================================ dibujo
    def dibujar(self):
        cv = self.cv
        self.titulo("Mando como teclado", "En el programa elegido, el mando entero hace de teclado y ratón.")
        cv.tx(900, Y0 + 20, "Activado", 13, C["txt3"] if self.bloq else C["txt"], "sb", "rm", tags="pag")
        cv.interruptor(912, Y0 + 8, self.ct["activo"], tags="pag", apagado=self.bloq,
                       al_clic=lambda: self.cambiar(("como_teclado", "activo"), not self.ct["activo"],
                                                    self.v.dibujar_pagina))
        self.dibujar_centro()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)

    def dibujar_carta_traseros(self):
        """En esta pantalla la tarjeta de abajo dice dónde funciona."""
        cv = self.cv
        cv.borrar("carta")
        t = ("carta", "centro", "pag")
        x0, y0, w, h = 236, Y_CARTA, PANEL_X - 16 - 236, 142
        cv.rr(x0, y0, w, h, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(x0 + 20, y0 + 16, "Dónde funciona", 15, C["txt"], "b", tags=t)
        prog = self.ct["programa"]
        self.campo(x0 + 20, y0 + 48, 330, "Todo el equipo" if prog == datos.TODO_EL_EQUIPO else prog,
                   self.opciones_programa, tags=t, apagado=self.bloq)
        cv.tx(x0 + 20, y0 + 112, "Guardados:", 12, C["txt3"], anchor="lm", tags=t)
        x = x0 + 96
        for p in self.ct.get("guardados", [])[:3]:
            x += self.chip(x, y0 + 98, _recortar(cv, p, 12, "sb", 150), p == prog, h=28, tags=t,
                           al_clic=lambda p=p: self.poner_programa(p)) + 8
        self.chip(x, y0 + 98, "+ Añadir…", False, h=28, tags=t, al_clic=self.anadir_programa)
        tx = x0 + 380
        cv.tx(tx, y0 + 50, "Fuera de ese programa el mando vuelve", 12, C["txt2"], tags=t)
        cv.tx(tx, y0 + 68, "a ser un mando normal, con su perfil.", 12, C["txt2"], tags=t)
        cv.tx(tx, y0 + 96, "Con «Todo el equipo» sirve para", 12, C["txt3"], tags=t)
        cv.tx(tx, y0 + 114, "manejar vídeos o series a distancia.", 12, C["txt3"], tags=t)

    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        apag = self.bloq
        ct = self.ct
        cv.tx(X0 + 20, PY + 18, "Ratón y teclas", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Ajustes del modo teclado.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        self.dibujar_desl("nivel")
        self.dibujar_desl("umbral")
        cv.ln([(X0 + 20, PY + 204), (X0 + PANEL_W - 20, PY + 204)], C["line"], tags=t)
        todo = ct["programa"] == datos.TODO_EL_EQUIPO
        self.fila_interruptor(X0 + 20, PY + 220, PANEL_W - 40, "Mantener clic derecho",
                              "Solo cuando funciona en un programa", ct["clic"] and not todo, tags=t,
                              apagado=apag or todo, al_clic=self.cambiar_clic)
        cv.boton(X0 + 20, PY + 282, PANEL_W - 40, 40, "Asignar teclas…", "sec", 13, tags=t, apagado=apag,
                 al_clic=lambda: self.elegir(self.sel or "A"))
        cv.boton(X0 + 20, PY + 332, PANEL_W - 40, 40, "Valores predeterminados", "sec", 13, tags=t, apagado=apag,
                 al_clic=self.predeterminados)
        self.info(X0 + 20, PY + 394, PANEL_W - 40, "Toca un botón del dibujo para cambiar su tecla. F8 suelta "
                                                    "todas las teclas si algo se queda pulsado.", tags=t)

    def dibujar_desl(self, clave):
        tag = f"desl_{clave}"
        self.cv.borrar(tag)
        v = self.ct[clave]
        if clave == "nivel":
            lo, hi, y, etq, txt = 1, 10, PY + 92, "Velocidad del ratón", str(v)
        else:
            lo, hi, y, etq, txt = 10, 90, PY + 146, "Stick izquierdo → WASD desde", f"{v} %"

        def mover(frac, fin):
            nuevo = lo + round(frac * (hi - lo))
            if nuevo != self.ct[clave]:
                self.e.poner(("como_teclado", clave), nuevo)
                self.dibujar_desl(clave)
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(X0 + 20, y, PANEL_W - 40, (v - lo) / (hi - lo), etq, txt, tags=(tag, "panel", "pag"),
                           apagado=self.bloq, al_mover=mover, al_bloqueado=self.aviso_bloqueo)

    # ================================================================================ acciones
    def elegir(self, k):
        """Tocar una etiqueta: se elige y se abre el teclado para cambiar su tecla."""
        if k not in self.botones_m:
            return
        anterior, self.sel = self.sel, k
        self._redibujar_sel(anterior)
        if k == "M":
            return self.v.toast("El botón M lo usa el propio mando y no llega al PC.")
        if self.bloq:
            return self.aviso_bloqueo()
        actual = self.tecla(k)
        titulo = f"{self.tit(k)}" + (" (clic)" if k in ("L3", "R3") else "") + " → tecla"
        elegir_tecla.abrir(self.v, titulo, lambda idt, k=k: self.poner_tecla(k, idt),
                           marcadas={actual} if actual != "nada" else ())

    def _redibujar_sel(self, anterior):
        for k in {anterior, self.sel} - {None}:
            self._redibujar_etq(k)
        self.refrescar_resaltes(self.antes)

    def poner_tecla(self, k, idt):
        self.cambiar(("como_teclado", "teclas", k), idt, lambda: self._redibujar_etq(k))

    def cambiar_clic(self):
        if self.ct["programa"] == datos.TODO_EL_EQUIPO and not self.bloq:
            return self.v.toast("Elige antes un programa: con «Todo el equipo» no se mantiene el clic.")
        self.cambiar(("como_teclado", "clic"), not self.ct["clic"], self.dibujar_panel)

    def opciones_programa(self):
        ops = [("Todo el equipo", lambda: self.poner_programa(datos.TODO_EL_EQUIPO))]
        guardados = self.ct.get("guardados", [])
        if guardados:
            ops.append(None)
            ops += [(p, lambda p=p: self.poner_programa(p)) for p in guardados]
        ops += [None, ("Escribir el nombre del programa…", self.anadir_programa)]
        return ops

    def poner_programa(self, p):
        self.cambiar(("como_teclado", "programa"), p, self._tras_programa)

    def _tras_programa(self):
        self.dibujar_carta_traseros()
        self.dibujar_panel()

    def anadir_programa(self):
        if self.bloq:
            return self.aviso_bloqueo()
        p = self.pedir_texto("Programa", "Nombre del programa (por ejemplo RobloxPlayerBeta.exe):")
        if not p:
            return
        if not p.lower().endswith(".exe"):
            p += ".exe"
        guardados = [g for g in self.ct.get("guardados", []) if g.lower() != p.lower()]
        self.e.poner(("como_teclado", "guardados"), [p] + guardados[:5])
        self.poner_programa(p)

    def predeterminados(self):
        if self.bloq:
            return self.aviso_bloqueo()
        if not self.confirmar("Valores predeterminados", "¿Volver a tus teclas de siempre (Espacio, clic izquierdo, "
                                                         "F, Q, 1–4…)?"):
            return
        self.cambiar(("como_teclado", "teclas"), dict(datos.TECLAS_FAVORITAS), self.dibujar_centro)

    def al_restablecer(self):
        self.v.dibujar_pagina()

    # ================================================================================ en vivo
    def tick(self, ent):
        """Solo ilumina lo que se pulsa (aquí pulsar no elige: el panel es de ajustes)."""
        pulsados = set(ent["botones"])
        if pulsados == self.antes:
            return
        cambiados = pulsados ^ self.antes
        self.antes = pulsados
        for k in cambiados:
            self._redibujar_etq(k)
        self.refrescar_resaltes(pulsados)
