"""Pantalla «Drivers»: estado de HidHide y ViGEmBus con su botón para instalarlos (un permiso de Windows). El estado y la
instalación los lleva la ventana (ventana.leer_drivers / ventana.instalar_drivers) para que sigan aunque se cambie de pantalla."""
import time

import drivers
import tema
from pagina_base import PH, PY, X0, Y0, Pagina
from tema import C, PANEL_W

SUB = "Lo que necesita la app para la Ranura 1. Viene incluido: no se descarga nada."
FICHAS = [
    ("hidhide", "HidHide", "Esconde el mando real a los juegos."),
    ("vigem", "ViGEmBus", "Crea el mando virtual (PS4 o Xbox 360)."),
]
PANEL = [
    ("HidHide", "Hace que los juegos no vean tu mando de verdad mientras la app lo usa. Si no, el juego vería "
                "dos mandos y cada botón contaría dos veces."),
    ("ViGEmBus", "Es el «mando de mentira» por el que la app manda al juego tus botones ya cambiados (perfiles, "
                 "macros, Shift…)."),
]
X, W = 236, 730                              # fichas: izquierda y ancho
H_FICHA = 78


class PaginaDrivers(Pagina):
    APARTADO = None

    MIRAR_CADA = 2.0                         # s: el estado se vuelve a leer solo (p. ej. al reconectar el mando)

    def __init__(self, v):
        super().__init__(v)
        if not v.instalando:
            v.leer_drivers()                 # al entrar, el estado del momento
        self._mirado = time.monotonic()

    def tick(self, ent):
        if self.v.instalando or time.monotonic() - self._mirado < self.MIRAR_CADA:
            return
        self._mirado = time.monotonic()
        antes = self.v.est_drivers
        if self.v.leer_drivers() != antes:
            self.v.dibujar_pagina()

    def volver_a_comprobar(self):
        self.v.leer_drivers()
        self.v.dibujar_pagina()

    def texto_estado(self, clave):
        """(texto, color del punto) de una ficha."""
        if clave in self.v.instalando:
            return "Instalando…", C["acc2"]
        est = (self.v.est_drivers or {}).get(clave)
        if not est:
            return "No se pudo comprobar", C["line2"]
        if est["estado"] == "reiniciar" or (clave in self.v.reiniciar and est["estado"] != "falta"):
            return "Reinicia Windows para terminar", C["aviso"]
        if est["estado"] == "ok":
            return ("Instalado" if est["version"] == "?" else f"Instalado · versión {est['version']}"), C["ok"]
        if est["estado"] == "reconectar":
            return "Instalado · desconecta y conecta el mando una vez", C["aviso"]
        return "Falta", C["mal"]

    def faltan(self):
        return drivers.falta(self.v.est_drivers) if self.v.est_drivers else []

    def instalar(self, claves):
        self.v.instalar_drivers(claves)

    def instalar_falta(self):
        self.instalar(self.faltan())

    def dibujar(self):
        cv = self.cv
        t = ("pag",)
        self.titulo("Drivers", SUB)
        y = Y0 + 58
        ocupado = bool(self.v.instalando)
        for clave, nombre, desc in FICHAS:
            h = H_FICHA
            cv.rr(X, y, W, h, 16, fill=C["card"], outline=C["line"], tags=t)
            cv.icono("drivers", X + 36, y + h / 2, C["acc2"], tags=t)
            cv.tx(X + 62, y + 16, nombre, 15, C["txt"], "b", tags=t)
            cv.tx(X + 62, y + 40, desc, 12, C["txt2"], tags=t)
            est = (self.v.est_drivers or {}).get(clave)
            puede = est["estado"] == "falta" if est else self.v.est_drivers is None   # ilegible: se deja instalar
            boton = puede and clave not in self.v.instalando
            txt, col = self.texto_estado(clave)
            derecha = X + W - 22 - (136 if boton else 0)
            cv.ficha(derecha - cv.ancho_texto(txt, 12, "sb") - 24, y + h / 2 - 14, txt, col, tags=t)
            if boton:
                cv.boton(X + W - 142, y + h / 2 - 19, 120, 38, "Instalar", "sec", 13, tags=t, apagado=ocupado,
                         al_clic=lambda c=clave: self.instalar([c]))
            y += h + 10
        y += 4
        faltan = self.faltan()
        if self.v.est_drivers is None and not ocupado:
            cv.boton(X + W - 230, y, 230, 42, "Volver a comprobar", "sec", 14, tags=t, al_clic=self.volver_a_comprobar)
            self.info(X, y + 54, W - 250, "No se pudo comprobar qué hay instalado. Puedes instalarlos igualmente.",
                      tags=t)
        elif faltan or ocupado:
            cv.boton(X + W - 230, y, 230, 42, "Instalando…" if ocupado else "Instalar lo que falta", "acc", 14,
                     tags=t, apagado=ocupado, al_clic=self.instalar_falta)
            self.info(X, y + 54, W - 250, "Windows pedirá permiso una vez. No hace falta Internet.", tags=t)
        elif (self.v.est_drivers and not drivers.hay_aviso(self.v.est_drivers)
              and not self.v.reiniciar):
            self.info(X, y, W, "Todo listo: ya puedes usar «Aplicar a Ranura 1».", tags=t)
        self.panel_fondo()
        self.dibujar_panel()

    def dibujar_panel(self):
        cv = self.cv
        t = ("panel", "pag")
        cv.tx(X0 + 20, PY + 18, "Qué es cada uno", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Se instalan una vez y valen para todos los mandos.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        y = PY + 94
        for titulo, desc in PANEL:
            cv.tx(X0 + 20, y, titulo, 14, C["txt"], "sb", tags=t)
            d = cv.create_text(X0 + 20, y + 22, text=desc, anchor="nw", width=PANEL_W - 40, font=tema.F(12),
                               fill=C["txt2"], tags=t)
            y = cv.bbox(d)[3] + 22
        self.info(X0 + 20, PY + PH - 84, PANEL_W - 40, "La app nunca los desinstala: otros programas, como "
                                                       "DS4Windows, también pueden usarlos.", tags=t)
