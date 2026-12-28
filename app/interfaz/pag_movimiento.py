"""Pantalla «Movimiento»: para qué se usa el giroscopio.
Solo sale en los mandos que lo tienen (ficha.extras «giro»). La lógica es movimiento.py.
"""
import math
import time

from PIL import Image, ImageDraw

import dialogos
import mando_cache
import movimiento as mv
from pagina_base import PH, PY, X0, Y0, Pagina
import zoom
from tema import C, F, PANEL_W, rgba

CX, CY = 600, 368                    # centro del dibujo que se inclina
V_ANCHO, V_Y, V_R = 188, 376, 113    # «Volante»: mando más pequeño, con su arco alrededor (mismo centro)
OPCIONES = ["Apagado", "Mueve el ratón", "Como palanca", "Volante", "Al juego"]
CUANDO = ["siempre", "pulsado", "alterna"]
SUBS = {"apagado": "El giroscopio no hace nada. Elige arriba para qué quieres usarlo.",
        "raton": "Giras el mando → se mueve la mira, como con un ratón.",
        "palanca": "Giras el mando → se mueve el stick derecho, como si lo empujaras.",
        "volante": "Inclina el mando como un volante → se mueve el stick izquierdo a los lados.",
        "juego": "El juego recibe el giroscopio tal cual, como si tuvieras un mando de PS4 conectado."}
NECESITA = "Necesita «El juego ve: PS4»."
EJES = [("lx", "Stick izquierdo · horizontal"), ("rx", "Stick derecho · horizontal")]
V0, V1 = 600, 20000                  # píxeles de una vuelta: del juego más sensible al que menos


def coma(v, n=1):
    return f"{v:.{n}f}".replace(".", ",")


class PaginaMovimiento(Pagina):
    VIVAS = ("vivo", "recal")
    APARTADO = "movimiento"

    def __init__(self, v):
        super().__init__(v)
        self.ver_flick = False
        self._vivo = None

    @property
    def cfg(self):
        return self.e.config()["movimiento"]

    def poner(self, clave, valor, despues=None):
        self.cambiar(("movimiento", *(clave if isinstance(clave, tuple) else (clave,))), valor, despues or self.redibujar)

    def redibujar(self):
        self._vivo = None
        self.dibujar_tarjetas()
        self.dibujar_panel()
        self.tick(None)

    def dibujar(self):
        self.titulo("Movimiento", "Usa el giroscopio del mando: muévelo para apuntar, mirar o conducir.")
        self.cv.segmentado(250, 206, OPCIONES, mv.MODOS.index(self.cfg["modo"]), 139, 33, tags="pag", al_elegir=self.elegir_modo)
        self.dibujar_tarjetas()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)
        self._vivo = None
        self.tick(None)

    def elegir_modo(self, i):
        modo = mv.MODOS[i]
        if modo == "juego" and self.e.config()["tipo"] != "ps4" and not self.bloq:
            self.v.toast("«Al juego» necesita «El juego ve: PS4». Cámbialo arriba.")
            return self.v.dibujar_pagina()
        self.ver_flick = False
        self.cambiar(("movimiento", "modo"), modo, self.v.dibujar_pagina)

    # ---------------------------------------------------------------- tarjetas de abajo
    def dibujar_tarjetas(self):
        cv, c, t = self.cv, self.cfg, ("tarjetas", "pag")
        cv.borrar("tarjetas")
        usa = c["modo"] in ("raton", "palanca", "volante")
        apag = self.bloq or not usa
        cv.rr(236, 520, 466, 120, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(256, 536, "Cuándo funciona", 15, C["txt3"] if apag else C["txt"], "b", tags=t)
        cv.tx(256, 560, "Para no mover la mira sin querer.", 12, C["txt3"], tags=t)
        b = self.fis(c["boton"])
        self.campo(576, 534, 108, b, lambda: [(self.fis(k), lambda k=k: self.poner("boton", k)) for k in self.botones_m if k not in ("M", "Touch")],
                   h=32, tags=t, apagado=apag, al_bloqueado=self._no_toca)
        cv.segmentado(252, 586, ["Siempre", f"Con {b} pulsado", f"{b} enciende / apaga"], CUANDO.index(c["cuando"]), 142, 32, tags=t, tam=12,
                      apagado=apag, al_elegir=(lambda i: self._no_toca()) if apag else (lambda i: self.poner("cuando", CUANDO[i])))
        on = c["flick"]["activo"]
        sel = self.ver_flick and usa
        cv.rr(714, 520, 251, 120, 16, fill=C["card"], outline=C["acc"] if sel else C["line"], ancho=1.5 if sel else 1, tags=t)
        cv.zona(t, 714, 520, 965, 640, self.abrir_flick)
        cv.tx(734, 536, "Flick stick", 15, C["txt3"] if apag else C["txt"], "b", tags=t)
        cv.create_text(734, 562, anchor="nw", width=158, font=F(12), fill=C["txt3"], tags=t,
                       text="El stick derecho gira la cámara de golpe. Mejor junto a «Mueve el ratón».")
        cv.interruptor(903, 560, on, tags=t, apagado=apag, al_clic=self.alternar_flick)

    def _no_toca(self):
        self.aviso_bloqueo() if self.bloq else self.v.toast("Elige antes arriba para qué quieres usar el giroscopio.")

    def abrir_flick(self):
        if self.cfg["modo"] not in ("raton", "palanca", "volante"):
            return self._no_toca()
        self.ver_flick = not self.ver_flick
        self.redibujar()

    def alternar_flick(self):
        if self.bloq or self.cfg["modo"] not in ("raton", "palanca", "volante"):
            return self._no_toca()
        on = not self.cfg["flick"]["activo"]
        self.ver_flick = on
        self.poner(("flick", "activo"), on)

    # ---------------------------------------------------------------- panel derecho
    def desl(self, y, clave, titulo, a, b, paso, texto, sub=None):
        """Deslizador de un ajuste (clave: nombre o (grupo, nombre)). → y siguiente."""
        cv = self.cv
        tag = "d_" + "_".join(clave if isinstance(clave, tuple) else (clave,))
        ruta = clave if isinstance(clave, tuple) else (clave,)

        def valor():
            d = self.cfg
            for k in ruta:
                d = d[k]
            return d

        def pintar():
            cv.borrar(tag)
            v = valor()

            def mover(f, fin):
                n = round((a + f * (b - a)) / paso) * paso
                n = round(n, 3) if isinstance(paso, float) else int(n)
                if n != valor():
                    self.e.poner(("movimiento", *ruta), n)
                    pintar()
                if fin:
                    self.pie_dibujar()
            cv.deslizador(X0 + 20, y, PANEL_W - 40, (v - a) / (b - a), titulo, texto(v), (tag, "panel", "pag"), apagado=self.bloq,
                          al_mover=mover, al_bloqueado=self.aviso_bloqueo)
        pintar()
        if sub:
            cv.tx(X0 + 20, y + 44, sub, 11, C["txt3"], tags=("panel", "pag"))
        return y + (66 if sub else 52)

    def dibujar_panel(self):
        cv, c, t = self.cv, self.cfg, ("panel", "pag")
        cv.borrar("panel")
        modo = c["modo"]
        if self.ver_flick:
            return self.panel_flick()
        cv.tx(X0 + 20, PY + 18, OPCIONES[mv.MODOS.index(modo)], 18, C["txt"], "b", tags=t)
        i = cv.create_text(X0 + 20, PY + 46, anchor="nw", width=PANEL_W - 40, font=F(12), fill=C["txt2"], text=SUBS[modo], tags=t)
        y = cv.bbox(i)[3] + 14
        if modo in ("raton", "palanca"):
            y = self.desl(y, "sens_h", "Sensibilidad horizontal", 0.1, 4.0, 0.1, coma)
            y = self.desl(y, "sens_v", "Sensibilidad vertical", 0.1, 4.0, 0.1, coma)
            cv.tx(X0 + 20, y, "Girar a los lados con", 12, C["txt2"], tags=t)
            cv.segmentado(X0 + 20, y + 20, ["Girar", "Inclinar"], 0 if c["lados"] == "girar" else 1, 148, 32, tags=t, apagado=self.bloq,
                          al_elegir=lambda j: self.poner("lados", ("girar", "inclinar")[j]))
            y += 74
            self.fila_interruptor(X0 + 20, y, PANEL_W - 40, "Invertir vertical", "Subir el mando baja la mira", c["inv_v"], tags=t,
                                  apagado=self.bloq, al_clic=lambda: self.poner("inv_v", not self.cfg["inv_v"]))
            y = self.desl(y + 52, "suavizado", "Suavizado", 0, 4, 1, lambda v: mv.SUAVES[v], "Quita el temblor de la mano") + 6
        elif modo == "volante":
            y = self.desl(y, ("volante", "giro_max"), "Giro máximo", 20, 180, 5, lambda v: f"{v}°", "Cuánto inclinar para girar del todo")
            y = self.desl(y, ("volante", "zona"), "Zona muerta central", 0, 30, 1, lambda v: f"{v}°")
            cv.tx(X0 + 20, y, "Mueve", 12, C["txt2"], tags=t)
            self.campo(X0 + 20, y + 20, PANEL_W - 40, dict(EJES)[c["volante"]["eje"]],
                       [(n, lambda k=k: self.poner(("volante", "eje"), k)) for k, n in EJES], tags=t, apagado=self.bloq)
            cv.tx(X0 + 20, y + 72, "Ahora mismo", 12, C["txt2"], tags=t)
            cv.rr(X0 + 20, y + 92, PANEL_W - 40, 44, 12, fill=C["card2"], outline=C["line"], tags=t)
            self._barra = y + 92
            y += 152
        elif modo == "juego":
            y = self._aviso(y + 4, NECESITA, "Con Xbox 360 no se puede: ese mando no tiene giroscopio. Si lo cambias, esta opción se apaga y la "
                                             "app te avisa.")
            y = self._aviso(y + 12, None, "Solo sirve en juegos que ya usan el giroscopio del mando de PS4. La sensibilidad se cambia dentro del juego.")
            cv.tx(X0 + 20, y + 14, "Llega al juego", 12, C["txt2"], tags=t)
            self._filas = y + 44
            y += 88
        self.fila_recalibrar(y)

    def _aviso(self, y, fuerte, texto):
        cv, t = self.cv, ("panel", "pag")
        w = PANEL_W - 40
        yy = y + 12
        ids = []
        for s, peso, col in ((fuerte, "sb", C["txt"]), (texto, "r", C["txt2"])):
            if s:
                i = cv.create_text(X0 + 34, yy, anchor="nw", width=w - 28, font=F(13 if peso == "sb" else 12, peso), fill=col, text=s, tags=t)
                yy = cv.bbox(i)[3] + 4
                ids.append(i)
        f = cv.rr(X0 + 20, y, w, yy + 8 - y, 12, fill=C["info"], outline=C["info_borde"], tags=t)
        cv.tag_lower(f, ids[0])
        return yy + 8

    def fila_recalibrar(self, y):
        self._recal = min(y, PY + PH - 116)
        self._estado = None

    def _pintar_recalibrar(self, m):
        est = (m.calibrado, m.midiendo, round(m.avance, 1))
        if est == self._estado:
            return
        self._estado = est
        cv, t, y = self.cv, ("panel", "recal", "pag"), self._recal
        cv.borrar("recal")
        cv.rr(X0 + 20, y, PANEL_W - 40, 44, 12, fill=C["card2"], outline=C["line"], tags=t)
        txt, col = ("Giroscopio sin desvío", C["ok"]) if m.calibrado and not m.midiendo else ("Deja el mando quieto 3 s…", C["aviso"])
        cv.circ(X0 + 38, y + 22, 4.5, fill=col, tags=t)
        cv.tx(X0 + 52, y + 22, txt, 12, C["txt2"], anchor="lm", tags=t)
        cv.boton(X0 + PANEL_W - 116, y + 7, 88, 30, "Recalibrar", "sec", 12, tags=t, al_clic=self.recalibrar)

    def recalibrar(self):
        if self.e.extras().giro is None:
            return self.v.toast("Conecta el mando para medir su giroscopio.")
        if dialogos.recalibrar_giro(self.v):
            self.v.toast("Giroscopio recalibrado.")
        self._estado = None

    # ---------------------------------------------------------------- flick stick (B2)
    def panel_flick(self):
        cv, c, t = self.cv, self.cfg["flick"], ("panel", "pag")
        cv.tx(X0 + 20, PY + 18, "Flick stick", 18, C["txt"], "b", tags=t)
        cv.create_text(X0 + 20, PY + 46, anchor="nw", width=PANEL_W - 40, font=F(12), fill=C["txt2"], tags=t,
                       text="Empujas el stick derecho → la cámara gira de golpe hacia ese lado. Girándolo en círculo das la vuelta.")
        cv.rr(X0 + 20, PY + 92, PANEL_W - 40, 112, 14, fill=C["card2"], outline=C["line"], tags=t)
        cv.circ(X0 + PANEL_W / 2, PY + 148, 42, outline=C["line2"], ancho=6, tags=t)
        cv.circ(X0 + PANEL_W / 2, PY + 148, 5, fill=C["blanco"] if C["nombre"] == "oscuro" else C["txt"], tags=t)
        y = PY + 218
        cv.tx(X0 + 20, y, "Ajustar al juego", 12, C["txt2"], tags=t)
        cv.boton(X0 + 20, y + 20, 176, 38, "Medir una vuelta", "sec", 13, tags=t, al_clic=self.medir_vuelta)
        cv.create_text(X0 + 208, y + 18, anchor="nw", width=118, font=F(11), fill=C["txt3"], tags=t,
                       text="Pulsa y mira si el juego da la vuelta entera")
        self.desl_vuelta(y + 70)
        y = self.desl(y + 138, ("flick", "tiempo"), "Tiempo del giro", 0.0, 0.40, 0.01, lambda v: coma(v, 2) + " s", "Más bajo = más de golpe")
        self.fila_interruptor(X0 + 20, y + 2, PANEL_W - 40, "Solo girar, no mirar arriba", "Lo vertical se queda en el giroscopio", c["solo_girar"],
                              tags=t, apagado=self.bloq, al_clic=lambda: self.poner(("flick", "solo_girar"), not self.cfg["flick"]["solo_girar"]))
        self._estado, self._recal = None, None

    def desl_vuelta(self, y):
        cv, tag = self.cv, "d_vuelta"
        cv.borrar(tag)
        v = self.cfg["flick"]["vuelta"] or mv.VUELTA

        def mover(f, fin):
            n = int(round(V0 * (V1 / V0) ** f / 10) * 10)
            if n != self.cfg["flick"]["vuelta"]:
                self.e.poner(("movimiento", "flick", "vuelta"), n)
                self.desl_vuelta(y)
            if fin:
                self.pie_dibujar()
        cv.deslizador(X0 + 20, y, PANEL_W - 40, math.log(v / V0) / math.log(V1 / V0), "Una vuelta", f"{int(v)} puntos", (tag, "panel", "pag"),
                      apagado=self.bloq, al_mover=mover, al_bloqueado=self.aviso_bloqueo)
        cv.tx(X0 + 20, y + 44, "¿Giró de más? Bájalo. ¿De menos? Súbelo.", 11, C["txt3"], tags=(tag, "panel", "pag"))

    def medir_vuelta(self):
        if self.bloq:
            return self.aviso_bloqueo()
        self.e.girar_vuelta(self.cfg["flick"]["vuelta"] or int(mv.VUELTA))
        self.v.toast("Ponte en el juego: en 3 segundos la cámara dará una vuelta.")

    # ================================================================================ en vivo
    def tick(self, ent):
        c = self.cfg
        m = self.e.movimiento()
        if self._recal is not None:
            self._pintar_recalibrar(m)
        modo, ex = c["modo"], self.e.extras()
        g, hay = m.giro, ex.giro is not None
        if modo == "volante":
            ang = round(max(-180, min(180, m.angulo)))
            txt = f"Inclinado {abs(ang)}°" if hay else "Conecta el mando para verlo en vivo"
        else:
            lado = (-g[1] if c["lados"] == "girar" else g[2]) if hay else 0
            ang = round(max(-24, min(24, lado / 6)))
            que = "girando a la derecha" if lado > 12 else "girando a la izquierda" if lado < -12 else \
                "subiendo" if g[0] > 12 else "bajando" if g[0] < -12 else "quieto"
            txt = "Conecta el mando para verlo en vivo" if not hay else "En vivo · lo mismo que recibe el juego" if modo == "juego" else f"En vivo · {que}"
        flick = (round(m.flick_giro), m._flick is not None) if self.ver_flick else None
        clave = (ang, txt, round(m.eje, 2) if modo == "volante" else 0, flick, modo, (round(g[1]), round(math.degrees(math.atan2(
            -(ex.acel or (0, 1, 0))[0], (ex.acel or (0, 1, 0))[1] or 1e-6)))) if modo == "juego" else None)
        if clave == self._vivo:
            return
        self._vivo = clave
        cv, t = self.cv, ("vivo", "pag")
        cv.borrar("vivo")
        self.dibujar_mando(ang, modo, t)
        w = cv.ancho_texto(txt, 11, "sb") + 22
        y = 490 if modo == "volante" else 480             # el arco del volante baja un poco más que el mando
        cv.rr(CX - w / 2, y, w, 24, 8, fill=C["card2"], outline=C["line"], tags=t)
        cv.tx(CX, y + 12, txt, 11, C["acc2"], "sb", "mm", tags=t)
        if modo == "volante" and not self.ver_flick:
            y, x = self._barra, X0 + PANEL_W / 2 - 20
            cv.ln([(x, y + 8), (x, y + 36)], C["line2"], 2, tags=t)
            if abs(m.eje) > 0.01:
                cv.rr(x if m.eje > 0 else x + 110 * m.eje, y + 14, max(4, 110 * abs(m.eje)), 16, 5, fill=C["acc"], tags=t)
            cv.tx(X0 + PANEL_W - 32, y + 22, f"{m.eje * 100:+.0f} %".replace("+0 %", "0 %").replace("-0 %", "0 %").replace("-", "−"), 12, C["txt"], "sb", "rm", tags=t)
        if modo == "juego":
            a = clave[5]
            for i, (n, v) in enumerate((("Giro", f"{abs(a[0])} °/s"), ("Inclinación", f"{a[1]}°".replace("-", "−")))):
                y = self._filas + i * 24
                cv.circ(X0 + 26, y, 4, fill=C["ok"] if hay else C["txt3"], tags=t)
                cv.tx(X0 + 40, y, n, 13, C["txt2"], anchor="lm", tags=t)
                cv.tx(X0 + PANEL_W - 20, y, v if hay else "—", 13, C["txt"], "sb", "rm", tags=t)
        if flick:
            gr = max(-359, min(359, flick[0]))
            if gr:
                cv.poner(cv.foto(("arco_flick", gr, C["acc"]), lambda: _arco(42, 6, gr, C["acc"])), X0 + PANEL_W / 2, PY + 148, tags=t, anchor="center")
            cv.tx(X0 + PANEL_W - 34, PY + 188, f"{abs(gr)}°", 12, C["txt"], "sb", "rm", tags=t)

    def dibujar_mando(self, ang, modo, t):
        cv = self.cv
        if not mando_cache.hay_base("frente", 360, modelo=self.modelo):
            cv.tx(CX, CY, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm", tags=t)
            return
        paso = 3 if abs(ang) > 30 else 2
        ang = int(round(ang / paso) * paso)

        ancho, y = (V_ANCHO, V_Y) if modo == "volante" else (276, CY)

        def crear():
            im = zoom.final(zoom.de(mando_cache.base("frente", 360, modelo=self.modelo)[0]), (ancho, round(ancho * 0.72)))
            medida = 380 if ancho == 276 else ancho + 60
            n = zoom.px(medida)
            lienzo = Image.new("RGBA", (n, n), (0, 0, 0, 0))
            lienzo.alpha_composite(im, ((n - im.width) // 2, (n - im.height) // 2))
            lienzo = lienzo.rotate(-ang, Image.BICUBIC)
            lienzo.medida = (medida, medida)
            return lienzo
        if modo == "volante":
            # arco pequeño pegado al mando: los dos giran alrededor del mismo centro
            cv.poner(cv.foto(("arco_volante", C["line2"]), lambda: _arco(V_R, 7, None, C["line2"], 70)), CX, y, tags=t, anchor="center")
            a = max(-70, min(70, self.e.movimiento().eje * 70))
            if abs(a) > 1:
                a = int(a)
                cv.poner(cv.foto(("arco_volante", a, C["acc"]), lambda: _arco(V_R, 7, a, C["acc"])), CX, y, tags=t, anchor="center")
        cv.poner(cv.foto(("mando_giro", mando_cache.dibujo(self.modelo), ancho, ang), crear), CX, y, tags=t, anchor="center")


def _arco(r, g, grados, color, medio=None):
    """Arco desde arriba (0°) hacia la derecha (+) o la izquierda (−); con `medio`, de −medio a +medio."""
    k = 3
    n = (2 * (r + g)) * k
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    a, b = (-medio, medio) if medio else sorted((0, grados))
    d = ImageDraw.Draw(im)
    c = n / 2
    d.arc([c - r * k - g * k / 2, c - r * k - g * k / 2, c + r * k + g * k / 2, c + r * k + g * k / 2], a - 90, b - 90, fill=rgba(color), width=g * k)
    for x in (a, b):
        px, py = c + math.sin(math.radians(x)) * r * k, c - math.cos(math.radians(x)) * r * k
        d.ellipse([px - g * k / 2, py - g * k / 2, px + g * k / 2, py + g * k / 2], fill=rgba(color))
    return zoom.final(im, (n // k, n // k))


assert time and Y0
