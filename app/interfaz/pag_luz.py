"""Pantalla «Vibración y luz» de los mandos de PlayStation: los motores en el centro y la barra de luz y la
batería en el panel derecho. Los demás mandos siguen con «Vibración» (pag_vibracion.py).
"""
import time

from PIL import Image, ImageDraw, ImageFilter

import luz
import mando_cache
from dibujo_trazos import camino, espejo
from pag_vibracion import MOTORES, NIVELES, PaginaVibracion
from pagina_base import PY, X0, Y0
import zoom
from tema import C, F, PANEL_W, rgba

ANCHO, MX, MY = 320, 440, 210
CY, CH = 440, 108
MODOS = ["perfil", "bateria", "apagada"]
# por dónde sale la luz en cada dibujo (medidas de la maqueta, 320 × 210)
LUZ = {"ps4": ("M72 45 C110 38 210 38 248 45", False), "ps5": ("M109 48 L116 88", True), "edge": ("M109 48 L116 88", True)}


def _barra(dibujo, color):
    """La luz encendida, con su brillo, sobre el dibujo del mando a ANCHO px."""
    d, dos = LUZ[dibujo]
    k = 2 * ANCHO / 1000
    m = 40
    im = Image.new("RGBA", (2 * ANCHO + 2 * m, round(720 * k) + 2 * m), (*color, 0))
    trazos = [camino(d)] + ([espejo(camino(d))] if dos else [])
    capa = im.copy()
    for pts in trazos:
        ImageDraw.Draw(capa).line([(x * k + m, y * k + m) for x, y in pts], fill=(*color, 235), width=22 if not dos else 14, joint="curve")
    im.alpha_composite(capa.filter(ImageFilter.GaussianBlur(13)))
    dr = ImageDraw.Draw(im)
    for pts in trazos:
        dr.line([(x * k + m, y * k + m) for x, y in pts], fill=(*color, 255), width=6, joint="curve")
    return zoom.final(im, (im.width // 2, im.height // 2))


def pila(cv, x, y, w, h, bateria, tags):
    """Dibujo de la pila con su carga. bateria = (%, cargando)."""
    pct, carga = bateria
    col = C["ok"] if pct >= luz.MEDIA or carga else C["aviso"] if pct >= luz.BAJA else C["mal"]
    cv.rr(x, y, w, h, h * 0.25, fill=None, outline=C["txt3"], ancho=max(1.3, h / 14), tags=tags)
    cv.rr(x + w + 1.5, y + h * 0.3, max(2, h * 0.14), h * 0.4, 1, fill=C["txt3"], tags=tags)
    g = max(2, h / 8)
    cv.rr(x + g, y + g, max(2, (w - 2 * g) * pct / 100), h - 2 * g, h * 0.12, fill=col, tags=tags)
    if carga:
        cx, cy, s = x + w / 2, y + h / 2, h / 14
        cv.create_polygon([cx + 1 * s, cy - 6 * s, cx - 3.5 * s, cy + 1 * s, cx - 0.3 * s, cy + 1 * s, cx - 1 * s, cy + 6 * s, cx + 3.5 * s, cy - 1 * s,
                           cx + 0.3 * s, cy - 1 * s], fill=C["txt"], outline=C["bg"], tags=tags)


class PaginaLuz(PaginaVibracion):
    VIVAS = ("vivo", "bat")
    def __init__(self, v):
        super().__init__(v)
        self._luz = None
        self._t_bat = None

    @property
    def cfg_luz(self):
        return self.e.config()["luz"]

    def dibujar(self):
        self.titulo("Vibración y luz", "Cuánto vibra cada motor y de qué color se enciende la barra de luz.")
        self.dibujar_mando()
        self.dibujar_tarjetas()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)
        self.ultimo = self._luz = None
        self.dibujar_vivo((0.0, 0.0))

    def dibujar_mando(self):
        cv, t = self.cv, ("mando", "pag")
        cv.borrar("mando")
        cx = MX + ANCHO / 2
        if mando_cache.hay_base("frente", 360, modelo=self.modelo):
            foto = cv.foto(("mando_luz", mando_cache.dibujo(self.modelo)),
                           lambda: zoom.final(zoom.de(mando_cache.base("frente", 360, modelo=self.modelo)[0]), (ANCHO, round(ANCHO * 0.72))))
            cv.poner(foto, MX, MY, tags=t)
        else:
            cv.tx(cx, 330, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm", tags=t)
            self.v.root.after(500, lambda: self.v.pagina_obj is self and self.v.dibujar_pagina())
        for clave, nombre, _, _, lado, tipo in MOTORES:
            x, nivel = (250 if lado < 0 else 810), self.cfg[clave]
            cv.rr(x, 300, 150, 44, 10, fill=C["card"], outline=C["line"], tags=t)
            cv.tx(x + 12, 313, nombre.upper(), 10, C["txt3"], "sb", "lm", tags=t)
            cv.tx(x + 12, 330, "Apagado" if nivel == 0 or not self.cfg["activa"] else f"{tipo} · nivel {nivel}", 12, C["txt"], "sb", "lm", tags=t)
        self._luz = None

    def dibujar_tarjetas(self):
        cv, t = self.cv, ("tarjetas", "pag")
        cv.borrar("tarjetas")
        for i, (clave, nombre, sub, *_r) in enumerate(MOTORES):
            x, w = 236 + i * 370, 359
            cv.rr(x, CY, w, CH, 16, fill=C["card"], outline=C["line"], tags=t)
            cv.tx(x + 18, CY + 12, nombre, 15, C["txt"], "b", tags=t)
            cv.tx(x + w - 18, CY + 15, "Por defecto: nivel 3", 11, C["txt3"], anchor="ra", tags=t)
            cv.tx(x + 18, CY + 34, sub, 12, C["txt2"], tags=t)
            cv.segmentado(x + 18, CY + 56, NIVELES, self.cfg[clave], 52, 32, tags=t, apagado=self.bloq,
                          al_elegir=lambda j, c=clave: self.cambiar(("vibracion", c), j, self._tras_nivel))
        y, on = CY + CH + 12, self.cfg["activa"]
        cv.rr(236, y, 729, 92, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(254, y + 12, "Vibración activada", 14, C["txt3"] if self.bloq else C["txt"], "sb", tags=t)
        cv.interruptor(905, y + 12, on, tags=t, apagado=self.bloq, al_clic=lambda: self.cambiar(("vibracion", "activa"), not self.cfg["activa"], self._tras_activa))
        for j, (txt, iz, de) in enumerate((("Probar izq.", 1, 0), ("Probar der.", 0, 1), ("Los dos", 1, 1))):
            cv.boton(640 + j * 104, y + 48, 98, 32, txt, "sec", 12, tags=t, al_clic=lambda a=iz, b=de: self.probar(float(a), float(b)))
        self._y_int = y + 40
        self.dibujar_intensidad()

    def dibujar_intensidad(self):
        self.cv.borrar("intensidad")
        v = self.cfg["intensidad"]

        def mover(frac, fin):
            nuevo = round(frac * 150 / 5) * 5
            if nuevo != self.cfg["intensidad"]:
                self.e.poner(("vibracion", "intensidad"), nuevo)
                self.dibujar_intensidad()
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(254, self._y_int, 350, v / 150, "Intensidad general", f"{v} %", tags=("intensidad", "tarjetas", "pag"),
                           apagado=self.bloq or not self.cfg["activa"], al_mover=mover,
                           al_bloqueado=self.aviso_bloqueo if self.bloq else (lambda: self.v.toast("La vibración está apagada.")))

    def _tras_nivel(self):
        self.dibujar_mando()
        self.dibujar_tarjetas()

    _tras_activa = _tras_nivel

    # ---------------------------------------------------------------- panel: la barra de luz
    def poner_luz(self, clave, valor):
        self.cambiar(("luz", clave), valor, self._tras_luz)

    def _tras_luz(self):
        self._luz = None
        self.dibujar_panel()

    def dibujar_panel(self):
        cv, c, t = self.cv, self.cfg_luz, ("panel", "pag")
        cv.borrar("panel")
        apag = self.bloq
        cv.tx(X0 + 20, PY + 18, "Barra de luz", 18, C["txt"], "b", tags=t)
        cv.create_text(X0 + 20, PY + 46, anchor="nw", width=PANEL_W - 40, font=F(12), fill=C["txt2"], tags=t,
                       text="La luz del mando. Cada perfil puede tener su color.")
        cv.segmentado(X0 + 20, PY + 80, ["Por perfil", "Batería", "Apagada"], MODOS.index(c["modo"]), 98, 32, tags=t, apagado=apag,
                      al_elegir=lambda i: self.poner_luz("modo", MODOS[i]))
        y = PY + 138
        if c["modo"] != "apagada":
            if c["modo"] == "perfil":
                self._colores(y, t, apag)
                y += 118
            else:
                cv.create_text(X0 + 20, y, anchor="nw", width=PANEL_W - 40, font=F(12), fill=C["txt2"], tags=t,
                               text="Verde con carga, ámbar a medias, rojo cuando queda poca. Mientras carga, la luz respira.")
                self._escala(y + 48, t)
                y += 118
            self._brillo(y)
            y += 56
            if c["modo"] == "perfil":
                self.fila_interruptor(X0 + 20, y, PANEL_W - 40, "Parpadear con batería baja", f"Por debajo del {luz.BAJA} %", c["parpadeo"], tags=t,
                                      apagado=apag, al_clic=lambda: self.poner_luz("parpadeo", not self.cfg_luz["parpadeo"]))
                y += 50
        self._y_bat, self._t_bat = y + 6, None

    def _colores(self, y, t, apag):
        cv, c = self.cv, self.cfg_luz
        cv.tx(X0 + 20, y, f"Color del perfil «{self.e.perfil()}»"[:46], 12, C["txt2"], tags=t)
        propio = c["color"].lower() not in dict(luz.COLORES)
        for i, (col, _) in enumerate(luz.COLORES + [(c["color"] if propio else None, "")]):
            x, yy = X0 + 37 + (i % 7) * 44, y + 38 + (i // 7) * 44
            on = col is not None and col.lower() == c["color"].lower()
            if on:
                cv.circ(x, yy, 21, outline=C["txt"], ancho=2, tags=t)
            if i < len(luz.COLORES):
                cv.circ(x, yy, 16, fill=col, outline=C["line2"], tags=t)
                cv.zona(t, x - 18, yy - 18, x + 18, yy + 18, lambda col=col: self.poner_luz("color", col))
            else:
                cv.poner(cv.foto(("rueda_color",), _rueda), x, yy, tags=t, anchor="center")
                if propio:
                    cv.circ(x, yy, 9, fill=col, outline="#ffffff", ancho=1.5, tags=t)
                else:
                    cv.tx(x, yy - 1, "+", 16, "#000000", "b", "mm", tags=t)
                cv.zona(t, x - 18, yy - 18, x + 18, yy + 18, self.elegir_color)

    def elegir_color(self):
        if self.bloq:
            return self.aviso_bloqueo()
        from tkinter import colorchooser
        col = colorchooser.askcolor(self.cfg_luz["color"], parent=self.v.root, title="Color de la barra de luz")[1]
        if col:
            self.poner_luz("color", col.lower())

    def _escala(self, y, t):
        cv, w = self.cv, PANEL_W - 40
        a = 0
        for hasta, col in ((luz.BAJA, C["mal"]), (luz.MEDIA, C["aviso"]), (100, C["ok"])):
            cv.rr(X0 + 20 + w * a / 100, y, w * (hasta - a) / 100 - 1, 12, 3, fill=col, tags=t)
            a = hasta
        for n, txt, an in ((0, "0 %", "la"), (luz.BAJA, f"{luz.BAJA} %", "ma"), (luz.MEDIA, f"{luz.MEDIA} %", "ma"), (100, "100 %", "ra")):
            cv.tx(X0 + 20 + w * n / 100, y + 18, txt, 11, C["txt3"], anchor=an, tags=t)

    def _brillo(self, y):
        cv, tag = self.cv, "d_brillo"
        cv.borrar(tag)
        v = self.cfg_luz["brillo"]

        def mover(f, fin):
            n = max(5, round(f * 20) * 5)
            if n != self.cfg_luz["brillo"]:
                self.e.poner(("luz", "brillo"), n)
                self._luz = None
                self._brillo(y)
            if fin:
                self.pie_dibujar()
        cv.deslizador(X0 + 20, y, PANEL_W - 40, v / 100, "Brillo", f"{v} %", (tag, "panel", "pag"), apagado=self.bloq, al_mover=mover,
                      al_bloqueado=self.aviso_bloqueo)

    # ---------------------------------------------------------------- en vivo
    def dibujar_vivo(self, pedido):
        pass

    def tick(self, ent):
        bat = self.e.bateria(self.mando)
        t = time.monotonic()
        rgb, par = luz.color(self.cfg_luz, bat, t)
        ve = par is None or t % sum(par) < par[0]
        clave = (tuple(v // 8 for v in rgb), ve, C["nombre"])
        cv = self.cv
        if clave != self._luz:
            self._luz = clave
            cv.borrar("vivo")
            tg = ("vivo", "pag")
            if any(rgb) and ve:
                d, col = mando_cache.dibujo(self.modelo), tuple(min(255, v // 8 * 8 + 4) for v in rgb)
                if d in LUZ:
                    cv.poner(cv.foto(("barra_luz", d, col), lambda: _barra(d, col)), MX - 20, MY - 20, tags=tg)
            m = self.cfg_luz["modo"]
            txt = "Barra de luz · " + ("apagada" if m == "apagada" else "batería" if m == "bateria" else luz.nombre(self.cfg_luz["color"]))
            w = cv.ancho_texto(txt, 11, "sb") + 22
            cv.rr(600 - w / 2, 194, w, 22, 8, fill=C["card2"], outline=C["line"], tags=tg)
            cv.tx(600, 205, txt, 11, C["acc2"], "sb", "mm", tags=tg)
        horas = self.e.horas_bateria(self.mando)
        clave = (bat, horas and round(horas))
        if clave != self._t_bat:
            self._t_bat = clave
            cv.borrar("bat")
            tg, y = ("bat", "panel", "pag"), self._y_bat
            cv.tx(X0 + 20, y, "Batería", 12, C["txt2"], tags=tg)
            if bat is None:
                cv.tx(X0 + 20, y + 22, "El mando aún no lo ha dicho." if self.e.estado()["conexion"] != "sin_mando" else "Conecta el mando para verla.", 12, C["txt3"], tags=tg)
                return
            pila(cv, X0 + 20, y + 24, 54, 26, bat, tg)
            cv.tx(X0 + 90, y + 20, f"{bat[0]} %", 18, C["txt"], "b", tags=tg)
            via = {"cable": "por cable", "bluetooth": "por Bluetooth", "receptor": "con receptor"}.get(self.e.via(self.mando), "")
            partes = ["cargando" if bat[1] else f"unas {max(1, round(horas))} h" if horas else "", via]
            cv.tx(X0 + 90, y + 44, " · ".join(p for p in partes if p), 12, C["txt3"], tags=tg)


def _rueda():
    """Círculo con todos los colores («elige el tuyo»)."""
    import colorsys
    import math
    n = 64
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    px = im.load()
    for y in range(n):
        for x in range(n):
            dx, dy = x - n / 2 + .5, y - n / 2 + .5
            if math.hypot(dx, dy) < n / 2 - 1:
                r, g, b = colorsys.hsv_to_rgb((math.atan2(dy, dx) / (2 * math.pi)) % 1, 0.9, 1)
                px[x, y] = (int(r * 255), int(g * 255), int(b * 255), 255)
    return zoom.final(im, (32, 32))


assert Y0 and rgba
