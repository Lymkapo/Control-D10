"""Pantalla «Ratón → mando»: solo el ratón elegido hace de mando; otro ratón sigue moviendo el cursor."""
import math

from PIL import Image, ImageDraw, ImageFilter, ImageTk

import datos
from datos import ACCIONES_KBM, BOTONES_RATON, nombre_kbm
from pagina_base import PY, X0, Y0, Pagina
import zoom
from tema import C, LAT, PANEL_W, PANEL_X, rgba

ESC = 0.7                                   # el ratón se dibuja en 240×380 y se reduce (0,8 antes de las pestañas)
RW, RH = round(240 * ESC), round(380 * ESC)
RX, RY = round((LAT + PANEL_X) / 2 - RW / 2), Y0 + 58
LW = 180
# botón: (lado, y de la etiqueta con el ratón a 0,8 en y=150, punto en el dibujo 240×380)
ETQ = {"izq": ("i", 176, (70, 70)), "x2": ("i", 290, (18, 182)), "x1": ("i", 350, (18, 234)),
       "der": ("d", 150, (170, 70)), "rueda_arriba": ("d", 206, (120, 50)), "centro": ("d", 262, (128, 74)),
       "rueda_abajo": ("d", 318, (120, 98)), "mover": ("d", 392, (156, 250))}
_IMGS = {}
SS = 3


def _raton(zona):
    """El ratón dibujado (con una zona resaltada: izq, der, centro, x1, x2 o None)."""
    clave = (zona, C["acc"], C["acc2"])           # lo resaltado, con el color del tema
    if clave in _IMGS:
        return _IMGS[clave]
    K = SS
    im = Image.new("RGBA", (240 * K, 380 * K), (0, 0, 0, 0))
    sombra = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([22 * K, 30 * K, 218 * K, 370 * K], 98 * K, fill=(0, 0, 0, 150))
    im.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(14 * K)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([20 * K, 14 * K, 220 * K, 354 * K], 100 * K, fill="#3a3e49", outline="#5a6070", width=3 * K)
    cuerpo = Image.new("L", im.size, 0)
    ImageDraw.Draw(cuerpo).rounded_rectangle([20 * K, 14 * K, 220 * K, 354 * K], 100 * K, fill=255)
    rect = {"izq": [20, 14, 118, 132], "der": [122, 14, 220, 132]}.get(zona)
    if rect:
        z = Image.new("L", im.size, 0)
        ImageDraw.Draw(z).rectangle([v * K for v in rect], fill=255)
        m = Image.composite(cuerpo, Image.new("L", im.size, 0), z)
        im.paste(Image.new("RGBA", im.size, (124, 92, 255, 255)), (0, 0), m)
    d = ImageDraw.Draw(im)
    d.line([(120 * K, 14 * K), (120 * K, 132 * K)], fill="#22252c", width=3 * K)
    d.line([(22 * K, 134 * K), (218 * K, 134 * K)], fill="#22252c", width=3 * K)
    rueda = "#7c5cff" if zona == "centro" else "#1f2128"
    d.rounded_rectangle([108 * K, 44 * K, 132 * K, 104 * K], 12 * K, fill=rueda, outline="#5a6070", width=2 * K)
    for i in range(6):
        d.line([(112 * K, (52 + i * 8) * K), (128 * K, (52 + i * 8) * K)], fill="#5a6070", width=K)
    for nombre, y0 in (("x2", 160), ("x1", 212)):
        d.rounded_rectangle([12 * K, y0 * K, 28 * K, (y0 + 44) * K], 6 * K,
                            fill="#7c5cff" if zona == nombre else "#2a2d35", outline="#5a6070", width=2 * K)
    d.ellipse([84 * K, 214 * K, 156 * K, 286 * K], outline="#7c5cff", width=3 * K)
    for ang in range(4):
        a = ang * math.pi / 2
        cx, cy = 120 + math.cos(a) * 24, 250 + math.sin(a) * 24
        d.regular_polygon(((cx * K, cy * K), 6 * K), 3, rotation=-math.degrees(a) - 90, fill="#a58bff")
    d.ellipse([113 * K, 243 * K, 127 * K, 257 * K], fill="#ffffff")
    _IMGS[clave] = zoom.final(im, (RW, RH))     # (antes se guardaba con otra clave y se rehacía siempre)
    return _IMGS[clave]


class PaginaRaton(Pagina):
    VIVAS = ("vivo",)
    APARTADO = "raton"
    def __init__(self, v):
        super().__init__(v)
        self.sel = None
        self.fotos = {}
        self.ultimo = None
        self.eligiendo = False

    @property
    def k(self):
        return self.e.config()["kbm"]

    def accion(self, b):
        return self.k["raton"].get(b, "nada")

    def texto(self, b):
        a = self.accion(b)
        if b == "mover":
            return {"RS": "Stick derecho", "LS": "Stick izquierdo"}.get(a, "Sin asignar")
        return "Sin asignar" if a == "nada" else nombre_kbm(a, self.e.config()["tipo"])

    # ================================================================================ dibujo
    def dibujar(self):
        cv = self.cv
        self.titulo("Ratón → mando", "Solo el ratón elegido hace de mando; otro ratón sigue moviendo el cursor.")
        self.dibujar_raton()
        cv.tx((LAT + PANEL_X) / 2, RY + RH + 16, "Lo que no asignes sigue funcionando como siempre.", 12, C["txt3"],
              anchor="mm", tags="pag")
        self.dibujar_carta()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)
        self.ultimo = None
        self.dibujar_vivo((0.0, 0.0))

    def dibujar_raton(self):
        cv = self.cv
        cv.borrar("raton")
        t = ("raton", "pag")
        zona = self.sel if self.sel in ("izq", "der", "centro", "x1", "x2") else None
        foto = ImageTk.PhotoImage(_raton(zona))
        self.fotos["raton"] = foto
        cv.poner(foto, RX, RY, tags=t)
        for b, nombre in BOTONES_RATON:
            self.dibujar_etiqueta(b, nombre)

    def dibujar_etiqueta(self, b, nombre):
        cv = self.cv
        t = (f"etq_{b}", "raton", "pag")
        cv.borrar(f"etq_{b}")
        lado, ly, (px, py) = ETQ[b]
        ly = RY + round((ly - 150) * ESC / 0.8)
        tx, ty = RX + px * ESC, RY + py * ESC
        lx = 236 if lado == "i" else PANEL_X - 16 - LW
        on = b == self.sel
        asignado = self.accion(b) != "nada"
        borde = lx + LW if lado == "i" else lx
        codo = borde + (24 if lado == "i" else -24)
        cv.ln_suave([(borde, ly + 22), (codo, ly + 22), (tx, ty)], C["acc"] if on else C["linea_mando"],
                    1.5 if on else 1.1, tags=t)
        cv.circ(tx, ty, 4, fill=C["blanco"], outline=C["acc"] if on else C["bg"], ancho=1.5, tags=t)
        if on:
            cv.brillo(lx, ly, LW, 44, 12, C["acc"], 140, 8, tags=t)
        cv.rr(lx, ly, LW, 44, 12, fill=C["acc_suave"] if on or asignado else C["card"],
              outline=C["acc"] if on else (C["acc_borde"] if asignado else C["line"]), ancho=1.5 if on else 1, tags=t)
        cv.tx(lx + 14, ly + 14, nombre, 10, C["acc2"] if on or asignado else C["txt3"], "sb", "lm", tags=t)
        cv.tx(lx + 14, ly + 30, self.texto(b), 13, C["txt"] if asignado else C["txt2"], "sb", "lm", tags=t)
        cv.icono("flecha_abajo", lx + LW - 18, ly + 22, C["txt3"], tags=t)
        cv.zona(t, lx, ly, lx + LW, ly + 44, lambda: self.menu_boton(b, lx, ly + 46))

    def dibujar_carta(self):
        cv = self.cv
        cv.borrar("carta")
        t = ("carta", "pag")
        x0, y0 = 236, RY + RH + 34
        w, h = PANEL_X - 16 - 236, 672 - y0
        cv.rr(x0, y0, w, h, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(x0 + 20, y0 + 16, "Ratón que será el mando", 15, C["txt"], "b", tags=t)
        d = self.e.dispositivos()
        cv.rr(x0 + 20, y0 + 52, 300, 60, 12, fill=C["card2"], outline=C["line"], tags=t)
        cv.icono("raton", x0 + 48, y0 + 82, C["acc2"], tags=t)
        if self.eligiendo:
            cv.tx(x0 + 70, y0 + 72, "Esperando un clic…", 13, C["txt"], "sb", "lm", tags=t)
            cv.tx(x0 + 70, y0 + 92, "Haz clic con el ratón que quieras usar", 11, C["txt2"], anchor="lm", tags=t)
        else:
            cv.tx(x0 + 70, y0 + 72, d["raton"], 13, C["txt"], "sb", "lm", tags=t)
            cv.tx(x0 + 70, y0 + 92, f"Elegido · {d['raton_hz']} Hz", 11, C["txt2"], anchor="lm", tags=t)
        cv.boton(x0 + 340, y0 + 62, 200, 40, "Elegir otro con un clic", "sec", 12, tags=t,
                 apagado=self.bloq or self.eligiendo, al_clic=self.elegir_raton)
        cv.tx(x0 + 20, y0 + 146, "Tu otro ratón (o el touchpad) sigue moviendo el cursor con normalidad.", 12,
              C["txt3"], tags=t)

    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        cv.tx(X0 + 20, PY + 18, "Movimiento → stick", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Cómo pasa el ratón al stick.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        for i, clave in enumerate(("sens", "anti", "vuelta")):
            self.dibujar_desl(clave, PY + 92 + i * 54)
        cx, cy, r = X0 + PANEL_W / 2, PY + 340, 74
        fondo = C["pozo"]
        cv.circ(cx, cy, r, fill=fondo, outline=C["line2"], ancho=1.2, tags=t)
        cv.ln([(cx - r, cy), (cx + r, cy)], C["line"], tags=t)
        cv.ln([(cx, cy - r), (cx, cy + r)], C["line"], tags=t)
        cv.tx(cx, cy + r + 16, self.texto("mover") + " (en vivo)", 11, C["txt3"], anchor="mm", tags=t)
        cv.tag_raise("vivo")

    def dibujar_desl(self, clave, y):
        tag = f"desl_{clave}"
        self.cv.borrar(tag)
        v = self.k[clave]
        lo, hi, etq, fmt = {"sens": (1, 10, "Sensibilidad", "{}"), "anti": (0, 30, "Anti-zona muerta", "{} %"),
                            "vuelta": (5, 100, "Vuelta al centro", "{} ms")}[clave]

        def mover(f, fin):
            nuevo = lo + round(f * (hi - lo))
            if nuevo != self.k[clave]:
                self.e.poner(("kbm", clave), nuevo)
                self.dibujar_desl(clave, y)
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(X0 + 20, y, PANEL_W - 40, (v - lo) / (hi - lo), etq, fmt.format(v),
                           tags=(tag, "panel", "pag"), apagado=self.bloq, al_mover=mover,
                           al_bloqueado=self.aviso_bloqueo)

    # ================================================================================ acciones
    def menu_boton(self, b, x, y):
        anterior, self.sel = self.sel, b
        if (anterior in ("izq", "der", "centro", "x1", "x2")) or (b in ("izq", "der", "centro", "x1", "x2")):
            self.dibujar_raton()
        else:
            for k in {anterior, b} - {None}:
                self.dibujar_etiqueta(k, dict(BOTONES_RATON)[k])
        if self.bloq:
            return self.aviso_bloqueo()
        if b == "mover":
            ops = [("Stick derecho", lambda: self.poner(b, "RS")), ("Stick izquierdo", lambda: self.poner(b, "LS")),
                   None, ("Sin asignar (mueve el cursor)", lambda: self.poner(b, "nada"))]
        else:
            tipo = self.e.config()["tipo"]
            ops = []
            for i, a in enumerate(ACCIONES_KBM):
                if i == 8:
                    ops.append(None)
                ops.append((nombre_kbm(a, tipo), lambda a=a: self.poner(b, a)))
            ops += [None, ("Sin asignar (hace lo normal)", lambda: self.poner(b, "nada"))]
        self.v.menu(ops, x, y)

    def poner(self, b, accion):
        raton = dict(self.k["raton"])
        if accion == "nada":
            raton.pop(b, None)
        else:
            raton[b] = accion
        self.cambiar(("kbm", "raton"), raton, self._tras_poner)

    def _tras_poner(self):
        self.dibujar_raton()
        self.dibujar_panel()

    def elegir_raton(self):
        if self.bloq:
            return self.aviso_bloqueo()
        self.eligiendo = True
        self.dibujar_carta()

        def listo(nombre):                     # llega desde otro hilo: lo recoge tick() en el de la ventana
            self._elegido = nombre
        self._elegido = None
        self.e.elegir_raton(listo)

    def _ya_elegido(self, nombre):
        self.eligiendo = False
        if self.v.pagina_obj is self:
            self.dibujar_carta()
        self.v.toast(f"Ratón elegido: {nombre}.")

    def al_restablecer(self):
        self.sel = None
        self.v.dibujar_pagina()

    # ================================================================================ en vivo
    def tick(self, ent):
        if self.eligiendo and getattr(self, "_elegido", None):
            self._ya_elegido(self._elegido)
            self._elegido = None
        x, y = self.e.stick_raton() if self.accion("mover") != "nada" else (0.0, 0.0)
        clave = (round(x, 2), round(y, 2))
        if clave == self.ultimo:
            return
        self.ultimo = clave
        self.dibujar_vivo((x, y))

    def dibujar_vivo(self, xy):
        cv = self.cv
        cv.delete("vivo")
        cx, cy, r = X0 + PANEL_W / 2, PY + 340, 74
        x, y = xy
        cv.brillo(cx + x * r - 8, cy - y * r - 8, 16, 16, 8, C["blanco"], 120, 5, tags=("vivo", "pag"))
        cv.circ(cx + x * r, cy - y * r, 8, fill=C["blanco"], outline=C["acc"], ancho=2.5, tags=("vivo", "pag"))
