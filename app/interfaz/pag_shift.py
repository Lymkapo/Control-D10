"""Pantalla «Capa Shift»: mientras mantienes el botón Shift, los botones hacen otra cosa.

Usa el mismo dibujo etiquetado que «Botones»; lo que no se cambia aquí hace lo mismo que en la capa principal
(etiqueta en gris). Sin botón elegido, el panel muestra los ajustes de la capa; con uno elegido, lo que hace.
"""
import copy

import datos
import modelos
from pag_botones import PaginaBotones
from pagina_base import PH, PY, X0, Y0
from tema import C, PANEL_W


class PaginaShift(PaginaBotones):
    con_combos = False
    APARTADO = "shift"
    tinte = True
    clave_ui = None
    carta_textos = ("Botón Shift", "Mantén el botón Shift y", "el mando cambia a esta capa.")

    @property
    def nota_sin_atras(self):
        return f"Mantén el botón Shift ({self.fis(self.sh['boton'])}) y el mando cambia a esta capa."

    def __init__(self, v):
        super().__init__(v)
        self.vista = "frente"
        self.sel = None

    # ----------------------------------------------------------------- la capa
    @property
    def sh(self):
        return self.e.config()["shift"]

    def cfg_boton(self, k):
        return self._letras(k, self.sh["botones"].get(k) or self.e.config()["botones"][k])

    def ruta_b(self, campo):
        if self.sel not in self.sh["botones"] and not self.bloq:
            self.e.poner(("shift", "botones", self.sel), copy.deepcopy(self.e.config()["botones"][self.sel]))
        return ("shift", "botones", self.sel, campo)

    def restablecer_boton(self, k):
        botones = dict(self.sh["botones"])
        botones.pop(k, None)
        self.e.poner(("shift", "botones"), botones)

    @property
    def atenuar(self):
        propios = set(self.sh["botones"])
        fuera = {k for k in self.botones_m if k not in propios}
        if not propios & set(datos.CRUCETA):
            fuera.add("Cruceta")
        return fuera

    def _accion(self, k):
        if k == self.sh["boton"]:
            if not self.sh["activa"]:
                return "Shift (apagada)"
            return "Shift · " + ("Mantener" if self.sh["modo"] == "mantener" else "Alternar")
        return super()._accion(k)

    # ================================================================================ dibujo
    def dibujar(self):
        cv = self.cv
        self.titulo("Capa Shift", "Mientras mantienes el botón Shift, los botones hacen otra cosa.")
        cv.segmentado(766, Y0 + 2, ["Principal", "Capa Shift"], 1, 96, tags="pag",
                      al_elegir=lambda i: i == 0 and self.v.ir_a("botones"))
        self.dibujar_centro()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)

    def dibujar_panel(self):
        if self.sel is None:
            return self.dibujar_ajustes()
        if self.sel == self.sh["boton"]:
            return self.dibujar_aviso_shift()
        super().dibujar_panel()

    def dibujar_aviso_shift(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        cv.tx(X0 + 20, PY + 18, f"{self.fis(self.sel)} · Botón Shift", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, self.tit(self.sel), 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        self.info(X0 + 20, PY + 92, PANEL_W - 40, "Este botón cambia de capa, así que en la Capa Shift no hace "
                                                    "nada más. Para usar otro, vuelve a los ajustes de la capa.",
                  tags=t)

    def dibujar_ajustes(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        sh = self.sh
        apag = self.bloq
        cv.tx(X0 + 20, PY + 18, "Capa Shift", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Una segunda configuración de botones.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        self.fila_interruptor(X0 + 20, PY + 92, PANEL_W - 40, "Capa Shift activada",
                              "Apagada, el botón Shift hace lo normal", sh["activa"], tags=t, apagado=apag,
                              al_clic=lambda: self.cambiar(("shift", "activa"), not self.sh["activa"],
                                                           self.redibujar_capa))
        self.seccion(X0 + 20, PY + 148, "Botón Shift", tags=t)
        b = sh["boton"]
        w = self.chip(X0 + 20, PY + 168, self.fis(b), True, max(52, cv.ancho_texto(self.fis(b), 12, "sb") + 24),
                      tags=t)
        cv.tx(X0 + 32 + w, PY + 183, self.tit(b), 13, C["txt"], "sb", "lm", tags=t)
        cv.boton(X0 + PANEL_W - 110, PY + 166, 90, 34, "Cambiar", "sec", 12, tags=t, apagado=apag,
                 al_clic=self.menu_boton_shift)
        self.seccion(X0 + 20, PY + 222, "Cómo se usa", tags=t)
        cv.segmentado(X0 + 20, PY + 242, ["Mantener", "Pulsar y alternar"], 0 if sh["modo"] == "mantener" else 1, 148,
                      tags=t, apagado=apag,
                      al_elegir=lambda i: self.cambiar(("shift", "modo"), "mantener" if i == 0 else "alternar",
                                                       self.redibujar_capa))
        cv.boton(X0 + 20, PY + 306, PANEL_W - 40, 38, "Copiar la capa principal", "sec", 13, tags=t, apagado=apag,
                 al_clic=self.copiar_principal)
        n = len(sh["botones"])
        self.info(X0 + 20, PY + 362, PANEL_W - 40,
                  "Toca un botón del dibujo para cambiar lo que hace en esta capa. Lo que no cambies (en gris) hace "
                  "lo mismo que en la principal." + (f" Cambiados: {n}." if n else ""), tags=t)

    def pie_dibujar(self):
        if self.sel is None or not hasattr(self, "_al_restablecer"):
            self._texto_rest = "Restablecer"
            return super().pie_dibujar()
        cv, t = self.cv, ("pie", "pag")
        cv.borrar("pie")
        y = PY + PH - 56
        cv.boton(X0 + 20, y, 40, 40, "‹", "sec", 18, tags=t, al_clic=self.volver)
        propio = self.sel in self.sh["botones"]

        def rest():
            if self.bloq:
                return self.aviso_bloqueo()
            if not propio:
                return self.v.toast("Ya hace lo mismo que en la capa principal.")
            self.como_principal()
        cv.boton(X0 + 68, y, 124, 40, "Como principal", "sec", 12, tags=t, al_clic=rest,
                 apagado=self.bloq or not propio)
        if self.e.sin_guardar(self.APARTADO):
            cv.boton(X0 + 200, y, 124, 40, "Guardar", "pri", tags=t, al_clic=self.guardar)
        else:
            cv.boton(X0 + 200, y, 124, 40, "Guardado ✓", "sec", tags=t, apagado=True,
                     al_clic=lambda: self.v.toast(f"No hay cambios sin guardar en {self.nombre_apartado}."))

    # ================================================================================ acciones
    def volver(self):
        anterior, self.sel = self.sel, None
        self._redibujar_sel(anterior)
        self.pie_dibujar()

    def elegir(self, k):
        super().elegir(k)
        self.pie_dibujar()

    def redibujar_todo(self):
        super().redibujar_todo()
        self.pie_dibujar()

    def redibujar_capa(self):
        """Tras cambiar un ajuste de la capa: etiquetas y panel."""
        self.dibujar_centro()
        self.dibujar_panel()

    def menu_boton_shift(self):
        if self.bloq:
            return self.aviso_bloqueo()
        ops = [(f"{self.fis(k)} — {self.tit(k)}" + ("  ✓" if k == self.sh["boton"] else ""),
                lambda k=k: self.poner_boton_shift(k)) for k in modelos.botones_shift(self.modelo)]
        self.v.menu(ops, X0 + PANEL_W - 110, PY + 202)

    def poner_boton_shift(self, k):
        if self.bloq:
            return self.aviso_bloqueo()
        self.restablecer_boton(k)                 # el botón Shift no puede hacer otra cosa en la capa
        self.cambiar(("shift", "boton"), k, self.redibujar_capa)
        self.v.toast(f"Ahora el botón Shift es {self.fis(k)}.")

    def copiar_principal(self):
        if self.bloq:
            return self.aviso_bloqueo()
        if self.sh["botones"] and not self.confirmar("Copiar la capa principal",
                                                      "¿Sustituir los cambios de la Capa Shift por una copia de la "
                                                      "principal?"):
            return
        principal = self.e.config()["botones"]
        copia = {k: copy.deepcopy(principal[k]) for k in self.botones_m if k != self.sh["boton"]}
        self.cambiar(("shift", "botones"), copia, self.redibujar_capa)
        self.v.toast("Capa principal copiada: ahora cambia solo lo que quieras.")

    def como_principal(self):
        """Pie con un botón elegido: ese botón vuelve a hacer lo mismo que en la capa principal."""
        self.restablecer_boton(self.sel)
        self.pestana = "mando"
        self.hueco = 0
        self.redibujar_todo()

    def al_restablecer(self):
        self.v.dibujar_pagina()
