"""Pantalla «Vibración»: cuánto vibra cada motor del D10 cuando el juego lo pide. Se ve en vivo y se puede probar."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

import datos
import mando_cache
import modelos
from pagina_base import PY, X0, Y0, Pagina
import zoom
from tema import C, LAT, PANEL_W, PANEL_X, rgba

ANCHO = 360                                # (con las pestañas arriba, el de 430 ya no cabe con las tarjetas)
F = ANCHO / 1000
MX, MY = round((LAT + PANEL_X) / 2 - ANCHO / 2), Y0 + 48
GI = (MX + 150 * F, MY + 560 * F)          # empuñadura izquierda (motor fuerte)
GD = (MX + 850 * F, MY + 560 * F)          # empuñadura derecha (motor suave)
MOTORES = [("izq", "Motor izquierdo", "Vibración fuerte: golpes, explosiones", GI, -1, "Fuerte"),
           ("der", "Motor derecho", "Vibración suave: pasos, motores", GD, 1, "Suave")]
NIVELES = ["No", "1", "2", "3", "4", "5"]
CY = MY + 284                              # tarjetas de abajo
CW, CH = 357, 176
SS = 3


def _ondas(lado, fuerza):
    """Arcos que salen de la empuñadura (imagen con brillo), fuerza 0..1."""
    n, r0, paso = 3, 52, 17
    lado_px = (r0 + paso * n + 14) * 2
    a0, a1 = (140, 220) if lado < 0 else (-40, 40)
    g = lado_px * SS
    ondas = Image.new("L", (g, g), 0)                     # solo la transparencia, en gris (4 veces menos trabajo)
    hueco = Image.new("L", (g, g), 255)                   # donde hay onda, el brillo de debajo no se suma
    d, dh, c = ImageDraw.Draw(ondas), ImageDraw.Draw(hueco), g / 2
    for i in range(n):
        r = (r0 + i * paso) * SS
        d.arc([c - r, c - r, c + r, c + r], a0, a1, fill=int(235 * (1 - i / (n + 0.5)) * (0.35 + 0.65 * fuerza)), width=int(3.5 * SS))
        dh.arc([c - r, c - r, c + r, c + r], a0, a1, fill=0, width=int(3.5 * SS))
    ondas, hueco = (m.reduce(SS) if zoom.K == 1 else zoom.final(m, (lado_px, lado_px)) for m in (ondas, hueco))
    halo = ondas.filter(ImageFilter.GaussianBlur(6 * zoom.K))      # el brillo, desenfocado ya a tamaño normal
    lleno = ImageChops.invert(hueco)                      # el brillo se va oscureciendo al alejarse de la onda
    tono = ImageChops.lighter(lleno.filter(ImageFilter.GaussianBlur(6 * zoom.K)), lleno)
    im = Image.composite(Image.new("RGB", ondas.size, rgba(C["acc2"])[:3]), Image.new("RGB", ondas.size), tono)
    im.putalpha(ImageChops.add(ImageChops.multiply(halo, hueco), ondas))
    im.medida = (lado_px, lado_px)
    return im


def pagina(v):
    """«Vibración», o «Vibración y luz» en los mandos con barra de luz."""
    if "luz" in modelos.ficha(v.e.modelo()).extras:
        import pag_luz
        return pag_luz.PaginaLuz(v)
    return PaginaVibracion(v)


class PaginaVibracion(Pagina):
    VIVAS = ("vivo",)
    APARTADO = "vibracion"
    def __init__(self, v):
        super().__init__(v)
        self.ultimo = None
        self.foto_mando = None

    @property
    def cfg(self):
        return self.e.config()["vibracion"]

    def dibujar(self):
        self.titulo("Vibración", "Cuánto vibra cada motor del mando cuando el juego lo pide.")
        self.dibujar_mando()
        self.dibujar_tarjetas()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)
        self.ultimo = None
        self.dibujar_vivo((0.0, 0.0))

    # ----------------------------------------------------------------- mando y etiquetas de los motores
    def dibujar_mando(self):
        cv = self.cv
        cv.borrar("mando")
        t = ("mando", "pag")
        if not mando_cache.hay_base("frente", ANCHO, modelo=self.modelo):
            cv.tx((LAT + PANEL_X) / 2, MY + 130, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm", tags=t)
            self.v.root.after(500, lambda: self.v.pagina_obj is self and self.dibujar_mando())
            return
        im, _ = mando_cache.base("frente", ANCHO, modelo=self.modelo)
        self.foto_mando = ImageTk.PhotoImage(im)
        cv.poner(self.foto_mando, MX, MY, tags=t)
        for clave, nombre, _, (x, y), lado, tipo in MOTORES:
            lx = 236 if lado < 0 else 966 - 140
            ly = MY + 50
            nivel = self.cfg[clave]
            sub = "Apagado" if nivel == 0 or not self.cfg["activa"] else f"{tipo} · nivel {nivel}"
            cv.rr(lx, ly, 140, 46, 12, fill=C["card"], outline=C["line"], tags=t)
            cv.tx(lx + 12, ly + 14, nombre.upper(), 10, C["txt3"], "sb", "lm", tags=t)
            cv.tx(lx + 12, ly + 31, sub, 12, C["txt"], "sb", "lm", tags=t)
            bx = lx + 140 if lado < 0 else lx
            px = x + lado * 40 * ANCHO / 430
            cv.ln([(bx, ly + 23), (px, ly + 23), (px, y - 30)], C["linea_mando"], 1.2, tags=t)
            cv.circ(px, y - 30, 4, fill=C["blanco"], outline=C["bg"], ancho=1.5, tags=t)
        cv.tag_raise("vivo")

    # ----------------------------------------------------------------- tarjetas de los motores
    def dibujar_tarjetas(self):
        cv = self.cv
        cv.borrar("tarjetas")
        t = ("tarjetas", "pag")
        for i, (clave, nombre, sub, *_rest) in enumerate(MOTORES):
            x = 236 + i * (CW + 16)
            cv.rr(x, CY, CW, CH, 16, fill=C["card"], outline=C["line"], tags=t)
            cv.tx(x + 20, CY + 16, nombre, 15, C["txt"], "b", tags=t)
            cv.tx(x + CW - 20, CY + 20, "Por defecto: nivel 3", 11, C["txt3"], anchor="ra", tags=t)
            cv.tx(x + 20, CY + 42, sub, 12, C["txt2"], tags=t)
            cv.segmentado(x + 20, CY + 66, NIVELES, self.cfg[clave], 52, tags=t, apagado=self.bloq,
                          al_elegir=lambda j, c=clave: self.cambiar(("vibracion", c), j, self._tras_nivel))
            self.seccion(x + 20, CY + 126, "Lo que pide el juego ahora", tags=t)

    def _tras_nivel(self):
        self.dibujar_mando()
        self.dibujar_tarjetas()
        self.ultimo = None

    # ----------------------------------------------------------------- panel derecho
    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        apag = self.bloq
        c = self.cfg
        cv.tx(X0 + 20, PY + 18, "Vibración", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Para todos los juegos de este perfil.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        self.fila_interruptor(X0 + 20, PY + 92, PANEL_W - 40, "Vibración activada", "Apágala si te molesta",
                              c["activa"], lambda: self.cambiar(("vibracion", "activa"), not self.cfg["activa"],
                                                                self._tras_activa), tags=t, apagado=apag)
        self.dibujar_intensidad()
        self.seccion(X0 + 20, PY + 222, "Probar", tags=t)
        cv.boton(X0 + 20, PY + 242, 146, 38, "Probar izquierdo", "sec", 12, tags=t,
                 al_clic=lambda: self.probar(1.0, 0.0))
        cv.boton(X0 + 178, PY + 242, 146, 38, "Probar derecho", "sec", 12, tags=t,
                 al_clic=lambda: self.probar(0.0, 1.0))
        cv.boton(X0 + 20, PY + 292, PANEL_W - 40, 40, "Probar los dos", "pri", tags=t,
                 al_clic=lambda: self.probar(1.0, 1.0))
        self.info(X0 + 20, PY + 356, PANEL_W - 40,
                  "Este mando no vibra desde el PC: Windows no dice cómo pedírselo. Lo demás funciona igual."
                  if "sin_salida" in modelos.ficha(self.modelo).banderas else
                  "El Xbox tiene dos motores en las empuñaduras y uno en cada gatillo; los juegos solo piden "
                  "los de las empuñaduras." if "motores_gatillo" in modelos.ficha(self.modelo).extras else
                  f"El {modelos.corto(self.modelo)} tiene dos motores, uno en cada empuñadura; no tiene en los gatillos.", tags=t)

    def dibujar_intensidad(self):
        self.cv.borrar("intensidad")
        v = self.cfg["intensidad"]

        def mover(frac, fin):
            nuevo = round(frac * 150 / 5) * 5
            if nuevo != self.cfg["intensidad"]:
                self.e.poner(("vibracion", "intensidad"), nuevo)
                self.dibujar_intensidad()
                self.ultimo = None
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(X0 + 20, PY + 150, PANEL_W - 40, v / 150, "Intensidad general",
                           f"{v} %" + (" (normal)" if v == 100 else ""), tags=("intensidad", "panel", "pag"),
                           apagado=self.bloq or not self.cfg["activa"], al_mover=mover,
                           al_bloqueado=self.aviso_bloqueo if self.bloq else
                           (lambda: self.v.toast("La vibración está apagada.")))

    def _tras_activa(self):
        self.dibujar_panel()
        self.dibujar_mando()
        self.ultimo = None

    # ================================================================================ acciones
    def probar(self, izq, der):
        if "sin_salida" in modelos.ficha(self.modelo).banderas:
            return self.v.toast("Este mando no vibra desde el PC.")
        if self.e.estado()["conexion"] == "sin_mando":
            return self.v.toast("No hay ningún mando conectado.")
        self.e.vibrar(izq, der, 1.0)
        self.v.toast("Vibrando 1 segundo con tus ajustes…")

    # ================================================================================ en vivo
    def al_motor(self, clave, pedido):
        """Lo que llega de verdad al motor (0..1) con el nivel y la intensidad."""
        c = self.cfg
        if not c["activa"]:
            return 0.0
        return min(1.0, pedido * datos.NIVELES_VIB[c[clave]] * c["intensidad"] / 100)

    def tick(self, ent):
        pedido = self.e.vibracion()
        clave = tuple(round(p, 2) for p in pedido)
        if clave == self.ultimo:
            return
        self.ultimo = clave
        self.dibujar_vivo(pedido)

    def dibujar_vivo(self, pedido):
        cv = self.cv
        cv.delete("vivo")
        t = ("vivo", "pag")
        for i, (clave, _, _, (x, y), lado, _) in enumerate(MOTORES):
            p = pedido[i]
            m = round(self.al_motor(clave, p) * 10) / 10
            if m > 0:
                foto = cv.foto(("ondas", lado, m, C["nombre"]), lambda l=lado, f=m: _ondas(l, f))
                cv.poner(foto, x, y, tags=t, anchor="center")
            bx = 236 + i * (CW + 16) + 20
            cv.tx(bx + CW - 40, CY + 126, f"{round(p * 100)} %", 12, C["txt"], "sb", "ra", tags=t)
            cv.rr(bx, CY + 148, CW - 40, 10, 5, fill=C["line"], tags=t)
            if p > 0.005:
                cv.rr(bx, CY + 148, max(10, (CW - 40) * p), 10, 5, fill=C["acc2"], tags=t)
