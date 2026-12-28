"""Pantalla «Botones»: el D10 con una etiqueta por botón y el panel para cambiar lo que hace cada uno."""
from PIL import ImageTk

import datos
import idioma
import mando_cache
import modelos
from datos import nombre_salida, texto_accion
from teclado_tabla import nombre_tecla
from pagina_base import PH, PY, X0, Y0, Pagina, titulo
from tema import C, LAT, PANEL_W, PANEL_X, mezcla, rgba

# Medidas del dibujo del frente (ver PaginaBotones._medidas): con la tarjeta de abajo (traseros del D10, «Dónde
# funciona»…) el dibujo es el de 360 (con las pestañas arriba el de 430 ya no cabe) y las etiquetas mantienen la
# separación que tenían con el de 430 (FL) para no pisarse; sin tarjeta (Xbox), el de 430.
ANCHO, ANCHO_CARTA, ANCHO_ATRAS = 360, 180, 430
F, FL = ANCHO / 1000, 0.42
MX, MY = round((LAT + PANEL_X) / 2 - ANCHO / 2), Y0 + 92
Y_FICHAS, Y_CARTA, Y_ATRAS = MY + 277, MY + 302, Y0 + 98
LX_I, W_I = 236, 104
LX_D, W_D = 852, 112

# etiqueta: clave, lado, nombre, camino (unidades del dibujo 1000×720, desde la pieza hacia fuera), y de la etiqueta
ETQ = [("LT", "i", "LT", [(222, 40), (180, -44)], -44), ("LB", "i", "LB", [(136, 100), (96, 48)], 48),
       ("L3", "i", "Stick izq.", [(190, 232)], 232), ("Cruceta", "i", "Cruceta", [(310, 372)], 372),
       ("RT", "d", "RT", [(778, 40), (820, -66)], -66), ("RB", "d", "RB", [(866, 98), (906, 30)], 30),
       ("X", "d", "X", [(688, 202), (688, 124)], 124), ("Y", "d", "Y", [(778, 172), (850, 218)], 218),
       ("B", "d", "B", [(838, 232), (884, 312)], 312), ("A", "d", "A", [(769, 313), (830, 406)], 406),
       ("R3", "d", "Stick der.", [(694, 372), (760, 500)], 500)]
# el Xbox: el mismo reparto, con el primer punto sobre su dibujo (sus piezas están algo más abajo)
ETQ_XBOX = [("LT", "i", "LT", [(225, 50), (180, -44)], -44), ("LB", "i", "LB", [(142, 114), (96, 48)], 48),
            ("L3", "i", "Stick izq.", [(180, 262)], 262), ("Cruceta", "i", "Cruceta", [(290, 406)], 406),
            ("RT", "d", "RT", [(775, 50), (820, -66)], -66), ("RB", "d", "RB", [(860, 112), (906, 30)], 30),
            ("X", "d", "X", [(682, 226), (682, 124)], 124), ("Y", "d", "Y", [(772, 196), (850, 218)], 218),
            ("B", "d", "B", [(832, 256), (884, 312)], 312), ("A", "d", "A", [(763, 337), (830, 406)], 406),
            ("R3", "d", "Stick der.", [(710, 406), (760, 500)], 500)]
# zona de clic de cada pieza sobre el dibujo (media anchura / altura, unidades del dibujo); en orden: la última gana
GOLPE = [("LT", 60, 26), ("RT", 60, 26), ("LB", 110, 24), ("RB", 110, 24), ("L3", 62, 62), ("R3", 62, 62),
         ("Arriba", 22, 30), ("Abajo", 22, 30), ("Izq", 30, 22), ("Der", 30, 22), ("Back", 30, 16),
         ("Start", 30, 16), ("Guide", 34, 16), ("M", 24, 24), ("A", 32, 32), ("B", 32, 32), ("X", 32, 32),
         ("Y", 32, 32)]
GOLPE_XBOX = [g for g in GOLPE if g[0] != "M"]
ETQ_DIBUJO = {"d10": (ETQ, GOLPE), "xbox": (ETQ_XBOX, GOLPE_XBOX)}


def etq_dibujo(modelo):
    """Dónde van las etiquetas y las zonas de clic de ese dibujo (los demás las llevan en su módulo)."""
    d = mando_cache.dibujo(modelo)
    if d not in ETQ_DIBUJO:
        m = mando_cache._modulo(d)
        ETQ_DIBUJO[d] = m.ETQ, m.GOLPE
    return ETQ_DIBUJO[d]


PESTANAS = [("mando", "Mando"), ("teclado", "Teclado"), ("raton", "Ratón"), ("macro", "Macro")]
COMBO = "Combos"                 # «botón» elegido especial: el panel enseña los combos (varios botones a la vez)
MAX_COMBOS = 8
CORTO = {"Touch": "▭", "Captura": "◉", "FnI": "Fn", "FnD": "Fn", "L3": "L3", "R3": "R3", "Arriba": "↑", "Abajo": "↓", "Izq": "←", "Der": "→", "Back": "⧉", "Start": "≡",
         "Guide": "⌂"}


_RECORTES = {}          # (vista, ancho, botón) → (PhotoImage, posición): los resaltes ya cargados


def _recortar(cv, s, tam, peso, ancho):
    s = idioma.t(s)
    if cv.ancho_texto(s, tam, peso) <= ancho:
        return s
    while len(s) > 1 and cv.ancho_texto(s + "…", tam, peso) > ancho:
        s = s[:-1]
    return s.rstrip() + "…"


class PaginaBotones(Pagina):
    VIVAS = ("etqs", "fichas", "carta", "panel")
    APARTADO = "botones"
    def __init__(self, v):
        super().__init__(v)
        ui = self.e.ui()
        self.vista = ui.get("botones_vista", "frente") if modelos.con_vista_atras(self.modelo) else "frente"
        self.sel = ui.get("botones_sel", "A") if ui.get("botones_sel") in self.botones_m else "A"
        self._medidas()
        self.hueco = 0                     # cuál de los 3 «a la vez» se está eligiendo
        self.pestana = None
        self.encendidos = {}               # clave → id de la imagen de su recorte resaltado
        self.antes = set()                 # botones pulsados en el tick anterior
        self.fotos = []
        self.combo_i = 0                   # combo elegido en el panel de Combos

    con_combos = True      # ficha «Combos» y «Solo 4 direcciones» (Capa Shift y Mando como teclado no los tienen)

    # ----------------------------------------------------------------- acceso a la configuración (las pantallas
    # Capa Shift y Mando como teclado cambian estas tres)
    def cfg_boton(self, k):
        if k == COMBO:
            return self._combo() or datos.combo_nuevo()
        return self._letras(k, self.e.config()["botones"][k])

    def _letras(self, k, c):
        """Con «Como Switch Pro», A/B/X/Y hacen de fábrica lo de su letra."""
        return datos.con_letras(k, c) if self.e.letras() == "letra" else c

    def ruta_b(self, campo):
        if self.sel == COMBO:
            return ("combos", self.combo_i, campo)
        return ("botones", self.sel, campo)

    def _combos(self):
        return self.e.config().get("combos") or []

    def _combo(self):
        cs = self._combos()
        if not cs:
            return None
        self.combo_i = max(0, min(self.combo_i, len(cs) - 1))
        return cs[self.combo_i]

    def restablecer_boton(self, k):
        self.e.poner(("botones", k), datos.boton_defecto(k, self.modelo))

    def _medidas(self):
        """Dónde va el dibujo del frente según el mando de la pestaña y si la pantalla lleva tarjeta abajo."""
        grande = not self.lleva_carta
        self.ancho = 430 if grande else ANCHO
        self.f, self.fl = self.ancho / 1000, (0.43 if grande else FL)
        self.mx = round((LAT + PANEL_X) / 2 - self.ancho / 2)
        self.my = Y0 + 90 if grande else MY
        self.y_fichas = self.my + (328 if grande else 277)
        self.etq, self.golpe = etq_dibujo(self.modelo)

    @property
    def linea(self):
        """Color de las líneas a las etiquetas: los mandos grises piden una más clara para que se vea encima."""
        gris = mando_cache.dibujo(self.modelo) not in ("d10", "xbox") and C["nombre"] == "oscuro"
        return mezcla(C["linea_mando"], "#ffffff", 0.36) if gris else C["linea_mando"]

    @property
    def lleva_carta(self):
        """¿Tarjeta abajo? Los traseros del D10 y el Edge, o los botones de más del genérico; si no hay, una nota."""
        return bool(modelos.atras(self.modelo))

    @property
    def fichas(self):                            # botones pequeños de debajo del dibujo
        return modelos.fichas(self.modelo)

    @property
    def nota_sin_atras(self):
        f = modelos.ficha(self.modelo)
        return f"El {'Xbox' if f.familia == 'xusb' and not f.corto else modelos.corto(self.modelo)} no tiene botones traseros."

    tinte = False          # etiquetas con borde morado (otra capa)
    atenuar = ()           # etiquetas en gris (p. ej. «igual que la principal»)
    clave_ui = "botones_sel"                     # dónde se recuerda el botón elegido (None = no se recuerda)
    carta_textos = ("Botones traseros", "Asígnales un botón,", "una tecla o una macro.")

    # ================================================================================ dibujo
    def dibujar(self):
        cv = self.cv
        titulo(cv, "Botones", "Toca un botón del dibujo, o púlsalo en el mando, para cambiar lo que hace.")
        if modelos.con_vista_atras(self.modelo):
            cv.segmentado(806, Y0 + 2, ["Frente", "Atrás"], 0 if self.vista == "frente" else 1, 74, tags="pag",
                          al_elegir=lambda i: self.poner_vista("frente" if i == 0 else "atras"))
        self.dibujar_centro()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)

    def poner_vista(self, vista):
        self.vista = vista
        self.e.guardar_ui(botones_vista=vista)
        self.v.dibujar_pagina()

    def dibujar_centro(self):
        cv = self.cv
        cv.borrar("centro")
        self.encendidos.clear()
        self.fotos.clear()
        vista = "frente" if self.vista == "frente" else "atras"
        ancho = self.ancho if vista == "frente" else ANCHO_ATRAS
        if not mando_cache.hay_base(vista, ancho, modelo=self.modelo):
            cv.tx((LAT + PANEL_X) / 2, self.my + 130, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm",
                  tags=("centro", "pag"))
            self.v.root.after(500, lambda: self.v.pagina_obj is self and self.dibujar_centro())
            return
        im, self.anclas = mando_cache.base(vista, ancho, modelo=self.modelo)
        self.base_xy = (self.mx, self.my if vista == "frente" else Y_ATRAS)
        self._poner_imagen(im, *self.base_xy)
        if vista == "frente":
            self._zonas_dibujo()
            for k, *_ in self.etq:
                self.dibujar_etiqueta(k)
            self.dibujar_fichas()
            if self.lleva_carta:
                self.dibujar_carta_traseros()
            else:
                self.dibujar_nota()
        else:
            self.anclas_atras = self.anclas
            for k in ("LT", "RT", "M1", "M2"):
                self.dibujar_etiqueta_atras(k)
                ax, ay = self.anclas[k]
                x, y = self.base_xy[0] + ax, self.base_xy[1] + ay
                cv.zona(("centro", "pag"), x - 26, y - 18, x + 26, y + 18, lambda k=k: self.elegir(k))
        self.refrescar_resaltes(set())

    def _poner_imagen(self, im, x, y, tags=("centro", "pag")):
        foto = mando_cache.foto_tk(im)
        self.fotos.append(foto)
        return self.cv.poner(foto, x, y, tags=tags)

    def _zonas_dibujo(self):
        f = self.f
        for k, hw, hh in self.golpe:
            ax, ay = self.anclas[k]
            x, y = self.mx + ax, self.my + ay
            self.cv.zona(("centro", "pag"), x - hw * f, y - hh * f, x + hw * f, y + hh * f, lambda k=k: self.elegir(k))

    # ----------------------------------------------------------------- etiquetas
    def _estado_etq(self, k):
        pulsados = self.antes
        if k == "Cruceta":
            on = self.sel in datos.CRUCETA
            vivo = bool(pulsados & set(datos.CRUCETA))
        else:
            on, vivo = self.sel == k, k in pulsados
        return on, vivo

    def _accion(self, k):
        cfg = self.e.config()
        tipo = cfg["tipo"]
        if k == "Cruceta":
            if all(datos.es_de_fabrica(d, self.cfg_boton(d), self.modelo) for d in datos.CRUCETA):
                return "↑ ↓ ← →"
            return "Cambiada"
        sh = cfg.get("shift", {})
        if sh.get("activa") and k == sh.get("boton"):
            return "Botón Shift"
        return texto_accion(self.cfg_boton(k), tipo)

    def dibujar_etiqueta(self, k):
        cv = self.cv
        t = (f"etq_{k}", "etqs", "centro", "pag")
        cv.borrar(f"etq_{k}")
        _, lado, nombre, camino, yl = next(e for e in self.etq if e[0] == k)
        nombre = nombre if k == "Cruceta" else self.fis(k)     # lo impreso en este mando
        on, vivo = self._estado_etq(k)
        col = C["acc"] if on or vivo else self.linea
        mx, my, f, fl = self.mx, self.my, self.f, self.fl
        ly = my + yl * fl
        lw, lx = (W_I, LX_I) if lado == "i" else (W_D, LX_D)
        borde = lx + lw if lado == "i" else lx
        # el primer punto está sobre el dibujo; los codos, a la altura de la etiqueta (escala fl)
        pts = [(mx + x * f, my + y * (f if i == 0 else fl)) for i, (x, y) in enumerate(camino)] + [(borde, ly)]
        cv.ln_suave(pts, col, 1.5 if on or vivo else 1.1, tags=t)
        cv.circ(*pts[0], 4, fill=C["blanco"], outline=C["acc"] if on or vivo else C["bg"], ancho=1.5, tags=t)
        if on:
            cv.brillo(lx, ly - 18, lw, 36, 10, C["acc"], 140, 8, tags=t)
        cv.rr(lx, ly - 18, lw, 36, 10, fill=C["acc_suave"] if on or vivo or self.tinte else C["card"],
              outline=C["acc"] if on or vivo else (C["acc_borde"] if self.tinte else C["line"]),
              ancho=1.5 if on else 1, tags=t)
        cv.tx(lx + 12, ly - 8, nombre, 10, C["acc2"] if on or vivo or self.tinte else C["txt3"], "sb", "lm", tags=t)
        gris = k in self.atenuar and not on
        cv.tx(lx + 12, ly + 7, _recortar(cv, self._accion(k), 12, "sb", lw - 22), 12,
              C["txt3"] if gris else C["txt"], "sb", "lm", tags=t)
        destino = "Arriba" if k == "Cruceta" else k
        n = datos.num_gestos(self.cfg_boton(k)) if k in self.botones_m else 1
        if n > 1:                                     # tiene pulsación doble / larga / al soltar
            cv.circ(lx + lw - 12, ly - 8, 8, fill=C["acc"], tags=t)
            cv.tx(lx + lw - 12, ly - 8, str(n), 10, C["blanco"], "b", "mm", tags=t)
        cv.zona(t, lx, ly - 18, lx + lw, ly + 18, lambda: self.elegir(destino), onda=(10, rgba(C["acc2"])[:3], 45))

    def dibujar_etiqueta_atras(self, k):
        cv = self.cv
        t = (f"etq_{k}", "etqs", "centro", "pag")
        cv.borrar(f"etq_{k}")
        ax, ay = self.anclas[k]
        x, y = self.base_xy[0] + ax, self.base_xy[1] + ay
        izq = ax < ANCHO_ATRAS / 2
        lw = W_I if izq else W_D
        lx = LX_I if izq else LX_D
        on, vivo = self.sel == k, k in self.antes
        borde = lx + lw if izq else lx
        cv.ln_suave([(x, y), (borde, y)], C["acc"] if on or vivo else self.linea, 1.5 if on else 1.1, tags=t)
        cv.circ(x, y, 4, fill=C["blanco"], outline=C["acc"] if on or vivo else C["bg"], ancho=1.5, tags=t)
        if on:
            cv.brillo(lx, y - 18, lw, 36, 10, C["acc"], 140, 8, tags=t)
        cv.rr(lx, y - 18, lw, 36, 10, fill=C["acc_suave"] if on or vivo else C["card"],
              outline=C["acc"] if on or vivo else C["line"], ancho=1.5 if on else 1, tags=t)
        cv.tx(lx + 12, y - 8, self.fis(k), 10, C["acc2"] if on or vivo else C["txt3"], "sb", "lm", tags=t)
        cv.tx(lx + 12, y + 7, _recortar(cv, self._accion(k), 12, "sb", lw - 22), 12, C["txt"], "sb", "lm", tags=t)
        cv.zona(t, lx, y - 18, lx + lw, y + 18, lambda: self.elegir(k), onda=(10, rgba(C["acc2"])[:3], 45))

    def dibujar_fichas(self):
        cv = self.cv
        cv.borrar("fichas")
        t = ("fichas", "centro", "pag")
        textos = []
        for k in self.fichas:
            accion = "Turbo del mando" if k == "M" else self._accion(k)
            accion = {"Sin función": "Nada", "Panel táctil": "Clic"}.get(accion, accion)
            textos.append((k, self.fis(k), _recortar(cv, accion, 12, "sb", 120)))
        if self.con_combos:
            n = len(self._combos())
            textos.append((COMBO, "⊕", f"Combos  {n}" if n else "Combos"))
        cabe = PANEL_X - 16 - 236
        # muchos botones (Edge): primero letra y huecos más pequeños, y si no basta se recortan los textos
        for tam, m, hueco, largo in ((12, 13, 8, 120), (11, 9, 5, 120), (11, 9, 5, 80), (11, 8, 4, 56), (10, 7, 3, 40)):
            textos = [(k, a, _recortar(cv, b, tam, "sb", largo)) for k, a, b in textos]
            anchos = [cv.ancho_texto(f"{a}  {b}", tam, "sb") + 2 * m for _, a, b in textos]
            if sum(anchos) + hueco * (len(anchos) - 1) <= cabe:
                break
        x = (LAT + PANEL_X) / 2 - (sum(anchos) + hueco * (len(anchos) - 1)) / 2
        y = self.y_fichas
        for (k, a, b), w in zip(textos, anchos):
            on = self.sel == k or k in self.antes
            cv.rr(x, y - 14, w, 28, 14, fill=C["acc_suave"] if on else C["card"],
                  outline=C["acc"] if on else C["line"], tags=t)
            wa = cv.ancho_texto(a + "  ", tam, "sb")
            cv.tx(x + m, y, a, tam, C["acc2"] if on else C["txt3"], "sb", "lm", tags=t)
            cv.tx(x + m + wa, y, b, tam, C["txt"], "sb", "lm", tags=t)
            cv.zona(t, x, y - 14, x + w, y + 14, (lambda: self.abrir_combos()) if k == COMBO
                    else (lambda k=k: self.elegir(k)))
            x += w + hueco

    def dibujar_nota(self):
        """En lugar de la tarjeta de traseros (el Xbox no tiene)."""
        cv = self.cv
        cv.borrar("carta")
        self.info(236, self.y_fichas + 50, PANEL_X - 16 - 236, self.nota_sin_atras, tags=("carta", "centro", "pag"))

    def dibujar_carta_traseros(self):
        cv = self.cv
        cv.borrar("carta")
        t = ("carta", "centro", "pag")
        x0, y0, w, h = 236, Y_CARTA, PANEL_X - 16 - 236, 142
        cv.rr(x0, y0, w, h, 16, fill=C["card"], outline=C["line"], tags=t)
        if not modelos.con_vista_atras(self.modelo):
            return self._carta_de_mas(x0, y0, w, t)
        t1, t2, t3 = self.carta_textos
        cv.tx(x0 + 20, y0 + 16, t1, 15, C["txt"], "b", tags=t)
        cv.tx(x0 + 20, y0 + 44, t2, 12, C["txt2"], tags=t)
        cv.tx(x0 + 20, y0 + 62, t3, 12, C["txt2"], tags=t)
        if not mando_cache.hay_base("atras", ANCHO_CARTA, modelo=self.modelo):
            return
        im, an = mando_cache.base("atras", ANCHO_CARTA, modelo=self.modelo)
        bx, by = round((LAT + PANEL_X) / 2 - im.width / 2), y0 + 6
        self.carta_xy, self.carta_anclas = (bx, by), an
        self._poner_imagen(im, bx, by, tags=t)
        for k, lx in (("M2", x0 + 20), ("M1", x0 + w - 180)):
            ax, ay = an[k]
            ax, ay = bx + ax, by + ay
            on, vivo = self.sel == k, k in self.antes
            yb = y0 + 88
            cv.rr(lx, yb, 160, 44, 12, fill=C["acc_suave"] if on or vivo else C["card2"],
                  outline=C["acc"] if on or vivo else C["line"], tags=t)
            cv.tx(lx + 14, yb + 13, k, 11, C["acc2"], "b", "lm", tags=t)
            cv.tx(lx + 14, yb + 30, _recortar(cv, self._accion(k), 13, "sb", 136), 13, C["txt"], "sb", "lm", tags=t)
            borde = lx + 160 if k == "M2" else lx
            col = C["acc"] if on or vivo else self.linea
            cv.ln_suave([(borde, yb + 22), (ax + (-14 if k == "M2" else 14), yb + 22), (ax, ay)], col, 1.1, tags=t)
            cv.circ(ax, ay, 4, fill=C["blanco"], outline=C["acc"] if on else C["bg"], ancho=1.5, tags=t)
            cv.zona(t, lx, yb, lx + 160, yb + 44, lambda k=k: self.elegir(k))
            cv.zona(t, ax - 16, ay - 16, ax + 16, ay + 16, lambda k=k: self.elegir(k))

    def _carta_de_mas(self, x0, y0, w, t):
        """Genérico: los botones que su mando tiene de más salen como M1, M2…"""
        cv, cuales = self.cv, modelos.atras(self.modelo)
        cv.tx(x0 + 20, y0 + 16, "Botones de más", 15, C["txt"], "b", tags=t)
        mapa = self.e.mapa() or {}
        cv.boton(x0 + w - 190, y0 + 12, 170, 30, "Repetir el asistente…" if mapa else "Conocer mi mando…", "sec" if mapa else "acc", 12, tags=t,
                 al_clic=lambda: self.v.abrir_asistente(self.mando))
        hay = [k for k in cuales if mapa.get(k)]
        cv.tx(x0 + 20, y0 + 44, "Este mando tiene botones que no están en el dibujo normal: salen como M1, M2, M3…" if hay or not mapa
              else "Este mando no tiene botones de más. Si los tuviera, saldrían como M1, M2, M3…", 12, C["txt2"], tags=t)
        bw = (w - 40 - 3 * 10) / 4
        for i, k in enumerate(cuales):
            x, y = x0 + 20 + i * (bw + 10), y0 + 76
            on, vivo, falta = self.sel == k, k in self.antes, bool(mapa) and not mapa.get(k)
            cv.rr(x, y, bw, 46, 12, fill=C["acc_suave"] if on or vivo else C["card2"],
                  outline=C["acc"] if on or vivo else C["line"], tags=t)
            cv.tx(x + 14, y + 14, k, 11, C["txt3"] if falta else C["acc2"], "b", "lm", tags=t)
            txt = "No lo tiene" if falta else self._accion(k)
            cv.tx(x + 14, y + 31, _recortar(cv, "Sin asignar" if txt in ("Sin función", "—") else txt, 13, "sb", bw - 24), 13,
                  C["txt3"] if falta else C["txt"], "sb", "lm", tags=t)
            if not falta:
                cv.zona(t, x, y, x + bw, y + 46, lambda k=k: self.elegir(k))

    # ----------------------------------------------------------------- resaltes (recortes de la caché)
    def refrescar_resaltes(self, pulsados):
        """Pone encima del mando el recorte resaltado de cada botón pulsado o elegido."""
        vista = "frente" if self.vista == "frente" else "atras"
        ancho = self.ancho if vista == "frente" else ANCHO_ATRAS
        validos = set(modelos.frente(self.modelo)) if vista == "frente" else {"LT", "RT", "M1", "M2"}
        quiero = (set(pulsados) | {self.sel}) & validos
        for k in list(self.encendidos):
            if k not in quiero:
                self.cv.delete(self.encendidos.pop(k))
        for k in sorted(quiero - set(self.encendidos)):
            clave = (self.modelo, vista, ancho, k)
            if clave not in _RECORTES:              # se lee del disco una sola vez por sesión
                r = mando_cache.resalte(vista, ancho, k, crear=False, modelo=self.modelo)
                if not r:
                    continue
                _RECORTES[clave] = (ImageTk.PhotoImage(r[0]), r[1])
            foto, (ox, oy) = _RECORTES[clave]
            self.encendidos[k] = self.cv.poner(foto, self.base_xy[0] + ox, self.base_xy[1] + oy,
                                               tags=("centro", "pag", "suelto"))
        # las etiquetas (líneas y puntos) siempre por encima de los recortes
        if self.cv.find_withtag("etqs"):
            for i in self.encendidos.values():
                self.cv.tag_lower(i, "etqs")

    # ================================================================================ panel derecho
    def dibujar_panel(self):
        if self.sel == COMBO:
            return self.dibujar_panel_combos()
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        k = self.sel
        cfg = self.e.config()
        b = self.cfg_boton(k)
        tipo_mando = cfg["tipo"]
        apag = self.bloq
        if self.pestana is None:
            self.pestana = b["tipo"]
        # cabecera
        cv.rr(X0 + 20, PY + 20, 44, 44, 22, fill=C["acc"], tags=t)
        letra = CORTO.get(k, modelos.ficha(self.modelo).rotulos.get(k, k))
        cv.tx(X0 + 42, PY + 42, letra, 20 if len(letra) == 1 else 15, C["blanco"], "b", "mm", tags=t)
        cv.tx(X0 + 76, PY + 24, self.tit(k), 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 76, PY + 50, _recortar(cv, "Ahora hace: " + texto_accion(b, tipo_mando), 12, "r", 240), 12,
              C["txt2"], tags=t)
        if k in datos.CRUCETA:
            cv.segmentado(X0 + PANEL_W - 20 - 4 * 30 - 8, PY + 18, ["↑", "↓", "←", "→"],
                          datos.CRUCETA.index(k), 30, 22, tags=t, tam=12,
                          al_elegir=lambda i: self.elegir(datos.CRUCETA[i]))
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)

        sh = cfg.get("shift", {})
        if sh.get("activa") and k == sh.get("boton"):
            cv.create_text(X0 + 20, PY + 100, anchor="nw", width=PANEL_W - 40, tags=t, fill=C["txt2"],
                           font=("Segoe UI", -13),
                           text="Este es el botón Shift: mientras lo " + ("mantienes" if sh.get("modo") == "mantener"
                                                                         else "activas") +
                                ", los demás botones hacen lo de la Capa Shift. Se cambia en la sección «Capa Shift».")
            cv.boton(X0 + 20, PY + 170, PANEL_W - 40, 38, "Ir a Capa Shift", "sec", 13, tags=t,
                     al_clic=lambda: self.v.ir_a("shift"))
            self._filas_panel = None
            return
        if k == "M":
            cv.create_text(X0 + 20, PY + 100, anchor="nw", width=PANEL_W - 40, tags=t, fill=C["txt2"],
                           font=("Segoe UI", -13),
                           text="El botón M lo usa el propio mando (turbo de fábrica) y no llega al PC, así que "
                                "no se puede cambiar desde aquí.")
            self._filas_panel = None
            return

        # «Asignar a», turbo, mantener y (con la rueda) las otras formas de pulsarlo
        self.panel_filas(self.filas_panel(), y0=PY + 84, pista_arriba=(X0 + PANEL_W - 20, PY + 88))

    def _fila_asignar(self, y):
        cv, t, apag = self.cv, ("panel", "pag"), self.bloq
        b = self.cfg_boton(self.sel)
        cv.tx(X0 + 20, y + 4, "Asignar a", 12, C["txt2"], "sb", tags=t)
        pest = [p for p, _ in PESTANAS]
        cv.segmentado(X0 + 20, y + 20, [n for _, n in PESTANAS], pest.index(self.pestana), 74, 28, tags=t,
                      al_elegir=lambda i: self.poner_pestana(pest[i]), apagado=apag)
        self.dibujar_rejilla(b, self.e.config()["tipo"], apag, y + 64)

    def filas_panel(self):
        filas = [("asignar", 288, self._fila_asignar)]
        if self.con_combos and self.sel in datos.CRUCETA:
            filas += [("cruz_sec", 40, lambda y: self.seccion_panel(y, "CRUCETA")),
                      ("cruz4", 56, self._fila_cruz4), ("cruz_gana", 52, self._fila_cruz_gana)]
        filas += [
                 ("turbo", 48, lambda y: self._fila_tm(y, "turbo", "Turbo", "Repite la pulsación mientras lo mantienes",
                                                       True)),
                 ("mantener", 50, lambda y: self._fila_tm(y, "mantener", "Pulsar para mantener",
                                                          "Una pulsación lo deja pulsado; otra lo suelta")),
                 ("desl_turbo", 56, lambda y: self.dibujar_desl_turbo(y + 12)),
                 ("formas", 40, lambda y: self.seccion_panel(y, "MÁS FORMAS DE PULSARLO")),
                 ("formas_txt", 30, self._fila_formas_txt),
                 ("doble", 52, lambda y: self._fila_gesto(y, "doble", "Doble pulsación", "Dos toques rápidos")),
                 ("larga", 52, lambda y: self._fila_gesto(y, "larga", "Pulsación larga", "Mantenerlo un rato")),
                 ("desl_larga", 54, self._desl_larga),
                 ("soltar", 52, lambda y: self._fila_gesto(y, "soltar", "Al soltar", "Justo cuando lo sueltas"))]
        return filas

    # ----------------------------------------------------------------- cruceta en 4 direcciones
    def _cruceta(self):
        return {**datos.cruceta_defecto(), **(self.e.config().get("cruceta") or {})}

    def _fila_cruz4(self, y):
        cz = self._cruceta()
        self.fila_interruptor(X0 + 20, y + 8, PANEL_W - 40, "Solo 4 direcciones", "Bloquea las diagonales de la "
                              "cruceta", cz["cuatro"],
                              lambda: self.cambiar(("cruceta",), {**cz, "cuatro": not cz["cuatro"]}, self.dibujar_panel),
                              apagado=self.bloq)

    def _fila_cruz_gana(self, y):
        cv, t, cz = self.cv, ("panel", "pag"), self._cruceta()
        apag = self.bloq or not cz["cuatro"]
        cv.tx(X0 + 20, y + 27, "Si pulsas dos, gana", 13, C["txt3"] if apag else C["txt2"], "sb", "lm", tags=t)
        opciones = ["ultima", "primera"]
        cv.segmentado(X0 + PANEL_W - 20 - 2 * 76 - 8, y + 14, ["La última", "La primera"],
                      opciones.index(cz["gana"]) if cz["gana"] in opciones else 0, 76, 26, tags=t, tam=12,
                      apagado=apag, al_elegir=lambda j: self._poner_gana(opciones[j]))

    def _poner_gana(self, gana):
        cz = self._cruceta()
        if not cz["cuatro"] and not self.bloq:
            return self.v.toast("Activa primero «Solo 4 direcciones».")
        self.cambiar(("cruceta",), {**cz, "gana": gana}, self.dibujar_panel)

    # ----------------------------------------------------------------- combos
    def abrir_combos(self):
        anterior, self.sel = self.sel, COMBO
        self.hueco = 0
        self.desde_panel = 0                     # la lista de combos, arriba del todo
        self.pestana = self.cfg_boton(COMBO)["tipo"]
        self._redibujar_etq(anterior)
        self.dibujar_fichas()
        self.dibujar_panel()

    def dibujar_panel_combos(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        cv.rr(X0 + 20, PY + 20, 44, 44, 22, fill=C["acc"], tags=t)
        cv.tx(X0 + 42, PY + 42, "⊕", 20, C["blanco"], "b", "mm", tags=t)
        cv.tx(X0 + 76, PY + 24, "Combos", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 76, PY + 50, "Varios botones a la vez hacen otra cosa", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        cs = self._combos()
        filas = [("c_lista", 40 * len(cs) + 64, self._fila_lista_combos)]
        if cs:
            filas += [("c_botones", 78, self._fila_botones_combo), ("asignar", 288, self._fila_asignar),
                      ("c_nota", 56, self._fila_nota_combo)]
        self.panel_filas(filas, y0=PY + 84, pista_arriba=(X0 + PANEL_W - 20, PY + 88))

    def _fila_lista_combos(self, y):
        cv, t, apag = self.cv, ("panel", "pag"), self.bloq
        tipo = self.e.config()["tipo"]
        cs = self._combos()
        cv.tx(X0 + 20, y + 4, "Tus combos" if cs else "Aún no tienes combos", 12, C["txt2"], "sb", tags=t)
        y += 20
        for i, c in enumerate(cs):
            yy = y + 4 + i * 40
            on = i == self.combo_i
            cv.rr(X0 + 20, yy, PANEL_W - 40, 34, 10, fill=C["acc_suave"] if on else C["card2"],
                  outline=C["acc"] if on else C["line"], tags=t)
            cv.tx(X0 + 34, yy + 17, _recortar(cv, datos.texto_combo(c, self.modelo), 13, "sb", 120), 13,
                  C["txt3"] if apag else C["txt"], "sb", "lm", tags=t)
            hace = "→ " + (texto_accion(c, tipo) if c.get("valor") else "Sin función")
            cv.tx(X0 + PANEL_W - 52, yy + 17, _recortar(cv, hace, 12, "r", 140), 12, C["txt2"], anchor="rm", tags=t)
            cv.zona(t, X0 + 20, yy, X0 + PANEL_W - 60, yy + 34, lambda i=i: self.elegir_combo(i))
            cv.tx(X0 + PANEL_W - 34, yy + 17, "×", 15, C["txt2"], "sb", "mm", tags=t)
            cv.zona(t, X0 + PANEL_W - 50, yy, X0 + PANEL_W - 20, yy + 34, lambda i=i: self.borrar_combo(i))
        yb = y + 4 + len(cs) * 40
        cv.boton(X0 + 20, yb, PANEL_W - 40, 32, "+  Nuevo combo", "sec", 12, tags=t, al_clic=self.nuevo_combo)

    def _fila_botones_combo(self, y):
        cv, t, apag = self.cv, ("panel", "pag"), self.bloq
        c = self._combo()
        cv.tx(X0 + 20, y + 4, "Cuando pulsas a la vez (2 o 3 botones)", 12, C["txt2"], "sb", tags=t)
        botones = list(c.get("botones", []))
        posibles = datos.botones_combo(self.modelo)
        for j in range(3):
            x = X0 + 20 + j * 104
            if j < len(botones):
                txt = self.fis(botones[j])
            else:
                txt = "+"
            libres = [k for k in posibles if k not in botones or (j < len(botones) and k == botones[j])]

            def opciones(j=j, libres=libres):
                ops = [(self.fis(k), lambda k=k: self.poner_boton_combo(j, k)) for k in libres]
                if j < len(botones):
                    ops = [("Quitar", lambda: self.poner_boton_combo(j, None)), None] + ops
                return ops
            if j <= len(botones):
                self.campo(x, y + 24, 96, _recortar(cv, txt, 13, "sb", 64), opciones, h=34, apagado=apag)
            else:
                cv.rr(x, y + 24, 96, 34, 10, fill=None, outline=C["line"], tags=t)
                cv.tx(x + 48, y + 41, "+", 13, C["txt3"], "sb", "mm", tags=t)

    def _fila_nota_combo(self, y):
        c = self._combo()
        if len(set(c.get("botones", []))) < 2:
            txt = "Elige al menos 2 botones para que funcione."
        elif not c.get("valor"):
            txt = "Elige arriba qué hace el combo."
        else:
            txt = (f"{datos.texto_combo(c, self.modelo)}: esos botones esperan 40 ms antes de hacer lo suyo, por si pulsas el "
                   "combo. Los demás no esperan nada.")
        self.cv.create_text(X0 + 20, y + 4, anchor="nw", width=PANEL_W - 40, text=txt, font=("Segoe UI", -11),
                            fill=C["txt3"], tags=("panel", "pag"))

    def elegir_combo(self, i):
        self.combo_i = i
        self.hueco = 0
        self.pestana = self.cfg_boton(COMBO)["tipo"]
        self.dibujar_panel()

    def nuevo_combo(self):
        if self.bloq:
            return self.aviso_bloqueo()
        cs = [dict(c) for c in self._combos()]
        if len(cs) >= MAX_COMBOS:
            return self.v.toast(f"Como mucho {MAX_COMBOS} combos.")
        cs.append(datos.combo_nuevo())
        self.combo_i = len(cs) - 1
        self.hueco = 0
        self.pestana = "mando"
        self.cambiar(("combos",), cs, self._tras_combos)

    def borrar_combo(self, i):
        if self.bloq:
            return self.aviso_bloqueo()
        cs = [c for j, c in enumerate(self._combos()) if j != i]
        if self.combo_i >= i:
            self.combo_i = max(0, self.combo_i - 1)
        self.hueco = 0
        self.cambiar(("combos",), cs, self._tras_combos)

    def poner_boton_combo(self, j, k):
        c = self._combo()
        botones = list(c.get("botones", []))
        if k is None:
            del botones[j]
        elif j < len(botones):
            botones[j] = k
        else:
            botones.append(k)
        otro = next((i for i, o in enumerate(self._combos()) if i != self.combo_i and botones
                     and set(o.get("botones", [])) == set(botones)), None)
        self.cambiar(self.ruta_b("botones"), botones, self._tras_combos)
        if otro is not None:
            self.v.toast("Otro combo usa los mismos botones: solo funcionará uno de los dos.")

    def _fijar(self, valor):
        """Con «Como Switch Pro», elegir justo la salida del sitio es un cambio a propósito (ver datos.con_letras)."""
        if self.sel in datos.LETRAS and not self.bloq and self.e.letras() == "letra":
            self.e.poner(self.ruta_b("fijo"), valor == [self.sel])

    def _tras_combos(self):
        self.dibujar_fichas()
        self.dibujar_panel()

    def _fila_tm(self, y, clave, titulo, sub, raya=False):
        cv, t, apag = self.cv, ("panel", "pag"), self.bloq
        b = self.cfg_boton(self.sel)
        if raya:
            cv.ln([(X0 + 20, y), (X0 + PANEL_W - 20, y)], C["line"], tags=t)
        yy = y + 12
        cv.tx(X0 + 20, yy, titulo, 14, C["txt3"] if apag else C["txt"], "sb", tags=t)
        cv.tx(X0 + 20, yy + 21, sub, 11, C["txt3"] if apag else C["txt2"], tags=t)
        cv.interruptor(X0 + PANEL_W - 62, yy + 6, b[clave], tags=t, apagado=apag,
                       al_clic=lambda c=clave: self.cambiar(self.ruta_b(c), not self.cfg_boton(self.sel)[c],
                                                            self.redibujar_todo))

    def _fila_formas_txt(self, y):
        b = self.cfg_boton(self.sel)
        tipo = self.e.config()["tipo"]
        txt = _recortar(self.cv, f"Pulsación normal: {texto_accion(b, tipo)} (arriba). Cada forma puede hacer otra "
                                 "cosa.", 11, "r", PANEL_W - 40)
        self.cv.tx(X0 + 20, y + 4, txt, 11, C["txt3"], tags=("panel", "pag"))

    def _fila_gesto(self, y, clave, titulo, sub):
        cv, t, apag = self.cv, ("panel", "pag"), self.bloq
        b = self.cfg_boton(self.sel)
        tipo = self.e.config()["tipo"]
        valor = b.get(clave) or []
        cv.tx(X0 + 20, y + 8, titulo, 14, C["txt3"] if apag else C["txt"], "sb", tags=t)
        cv.tx(X0 + 20, y + 29, sub, 11, C["txt3"] if apag else C["txt2"], tags=t)
        txt = " + ".join(nombre_salida(k, tipo) for k in valor) if valor else "Nada"

        def poner(lista):
            self.cambiar(self.ruta_b(clave), lista, self.redibujar_todo)
        opciones = lambda: ([("Nada", lambda: poner([])), None] +
                            [(nombre_salida(k, tipo), lambda k=k: poner([k])) for k in datos.SALIDAS_MANDO])
        self.campo(X0 + PANEL_W - 20 - 120, y + 8, 120, txt, opciones, h=34, apagado=apag)

    def _desl_larga(self, y):
        tag = "desl_larga"
        self.cv.borrar(tag)
        b = self.cfg_boton(self.sel)
        ms = b.get("larga_ms", 400)
        apag = self.bloq or not b.get("larga")

        def mover(frac, fin):
            nuevo = int(round((200 + frac * 800) / 50) * 50)
            if nuevo != self.cfg_boton(self.sel).get("larga_ms", 400):
                self.e.poner(self.ruta_b("larga_ms"), nuevo)
                self._desl_larga(self.y_fila.get("desl_larga", y))
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(X0 + 20, y, PANEL_W - 40, (ms - 200) / 800, "Cuánto es «un rato»", f"{ms} ms",
                           tags=(tag, "panel", "pag"), apagado=apag, al_mover=mover,
                           al_bloqueado=self.aviso_bloqueo if self.bloq else
                           (lambda: self.v.toast("Elige primero qué hace la pulsación larga.")))

    def dibujar_desl_turbo(self, y=None):
        if y is None:
            yf = getattr(self, "y_fila", {}).get("desl_turbo")
            if yf is None:
                return
            y = yf + 12
        self.y_turbo = y
        self.cv.borrar("desl_turbo")
        b = self.cfg_boton(self.sel)
        apag = self.bloq
        hz = b["turbo_hz"]
        self.cv.deslizador(X0 + 20, self.y_turbo, PANEL_W - 40, (hz - 5) / 25, "Velocidad del turbo", f"{hz} / s",
                           tags=("desl_turbo", "panel", "pag"), apagado=apag or not b["turbo"],
                           al_mover=self.mover_turbo,
                           al_bloqueado=self.aviso_bloqueo if apag else (lambda: self.v.toast("Activa primero el Turbo.")))

    def dibujar_rejilla(self, b, tipo_mando, apag, y0=PY + 148):
        cv = self.cv
        cv.borrar("rejilla")
        t = ("rejilla", "panel", "pag")
        p = self.pestana
        valor = b["valor"] if b["tipo"] == p else []
        if p in ("mando", "teclado"):
            items = (datos.SALIDAS_MANDO + ["Nada"]) if p == "mando" else (datos.TECLAS + ["Más…"])
            self.hueco = min(self.hueco, len(valor)) if valor else 0
            elegido = valor[self.hueco] if self.hueco < len(valor) else None
            for i, it in enumerate(items):
                cx, cy = X0 + 20 + (i % 5) * 62, y0 + (i // 5) * 38
                txt = (nombre_salida(it, tipo_mando) if p == "mando" else nombre_tecla(it, True)) if it not in ("Nada", "Más…") else it
                on = it == elegido
                cv.rr(cx, cy, 56, 32, 9, fill=(C["line2"] if apag else C["acc"]) if on else C["card2"],
                      outline=C["acc2"] if on and not apag else C["line"], tags=t)
                cv.tx(cx + 28, cy + 16, txt, 13 if len(txt) <= 4 else 11,
                      C["sobre_acc"] if on else (C["txt3"] if apag else C["txt"]), "sb", "mm", tags=t)
                cv.zona(t, cx, cy, cx + 56, cy + 32, lambda it=it: self.elegir_salida(it), onda=(9, (255, 255, 255), 55))
            # hasta 3 a la vez
            y = y0 + 4 * 38 + 4
            cv.tx(X0 + 20, y, "Hasta 3 a la vez", 12, C["txt2"], "sb", tags=t)
            for i in range(3):
                cx = X0 + 20 + i * 104
                lleno = i < len(valor)
                activo = i == self.hueco and not apag
                nombre = (nombre_salida(valor[i], tipo_mando) if p == "mando" else nombre_tecla(valor[i], True)) if lleno else "+"
                cv.rr(cx, y + 18, 96, 30, 15, fill=C["acc_suave"] if lleno else None,
                      outline=C["acc"] if activo else C["line2"], ancho=1.5 if activo else 1, tags=t)
                cv.tx(cx + 48 - (8 if lleno and i > 0 else 0), y + 33, _recortar(cv, nombre, 13, "sb", 64), 13,
                      C["txt"] if lleno else C["txt3"], "sb", "mm", tags=t)
                if i <= len(valor):
                    cv.zona(t, cx, y + 18, cx + 96, y + 48, lambda i=i: self.elegir_hueco(i))
                if lleno and i > 0:
                    cv.tx(cx + 82, y + 33, "×", 14, C["txt2"], "sb", "mm", tags=t)
                    cv.zona(t, cx + 70, y + 18, cx + 96, y + 48, lambda i=i: self.quitar_hueco(i))
        elif p == "raton":
            for i, it in enumerate(datos.RATON):
                cx, cy = X0 + 20 + (i % 2) * 154, y0 + (i // 2) * 40
                on = it in valor
                cv.rr(cx, cy, 148, 34, 10, fill=(C["line2"] if apag else C["acc"]) if on else C["card2"],
                      outline=C["acc2"] if on and not apag else C["line"], tags=t)
                cv.tx(cx + 74, cy + 17, it, 13, C["sobre_acc"] if on else (C["txt3"] if apag else C["txt"]), "sb", "mm",
                      tags=t)
                cv.zona(t, cx, cy, cx + 148, cy + 34, lambda it=it: self.elegir_unico("raton", it), onda=(9, (255, 255, 255), 55))
        else:
            macros = self.e.macros()
            for i, it in enumerate(macros[:5]):
                cy = y0 + i * 40
                on = it in valor
                cv.rr(X0 + 20, cy, PANEL_W - 40, 34, 10, fill=(C["line2"] if apag else C["acc"]) if on else C["card2"],
                      outline=C["acc2"] if on and not apag else C["line"], tags=t)
                cv.icono("macros", X0 + 40, cy + 17, C["sobre_acc"] if on else C["txt2"], tags=t)
                cv.tx(X0 + 60, cy + 17, it, 13, C["sobre_acc"] if on else (C["txt3"] if apag else C["txt"]), "sb", "lm",
                      tags=t)
                cv.zona(t, X0 + 20, cy, X0 + PANEL_W - 20, cy + 34, lambda it=it: self.elegir_unico("macro", it),
                        onda=(9, (255, 255, 255), 55))
            cv.tx(X0 + 20, y0 + min(5, len(macros)) * 40 + 8, "Las macros se crean en la sección «Macros».", 12,
                  C["txt3"], tags=t)

    # ================================================================================ acciones
    def elegir(self, k):
        if k == COMBO:
            return self.abrir_combos()
        if k not in self.botones_m:
            return
        anterior, self.sel = self.sel, k
        if self.clave_ui:
            self.e.guardar_ui(**{self.clave_ui: k})
        self.hueco = 0
        self.pestana = self.cfg_boton(k)["tipo"]
        self._redibujar_sel(anterior)

    def _redibujar_sel(self, anterior):
        for k in {anterior, self.sel}:
            self._redibujar_etq(k)
        self.refrescar_resaltes(self.antes)
        self.dibujar_panel()

    def _redibujar_etq(self, k):
        if self.vista == "frente":
            if k in datos.CRUCETA:
                self.dibujar_etiqueta("Cruceta")
            elif any(e[0] == k for e in self.etq):
                self.dibujar_etiqueta(k)
            elif k in self.fichas or k == COMBO:
                self.dibujar_fichas()
            elif k in modelos.atras(self.modelo):
                self.dibujar_carta_traseros()
        elif k in ("LT", "RT", "M1", "M2"):
            self.dibujar_etiqueta_atras(k)

    def redibujar_todo(self):
        """Tras cambiar lo que hace el botón elegido: su etiqueta y el panel."""
        self._redibujar_etq(self.sel)
        self.dibujar_panel()

    def poner_pestana(self, p):
        if self.bloq:
            return self.aviso_bloqueo()
        self.pestana = p
        self.hueco = 0
        self.dibujar_panel()

    def elegir_hueco(self, i):
        if self.bloq:
            return self.aviso_bloqueo()
        self.hueco = i
        self.dibujar_panel()

    def quitar_hueco(self, i):
        b = self.cfg_boton(self.sel)
        valor = list(b["valor"])
        if i < len(valor):
            del valor[i]
        self.hueco = 0
        self._fijar(valor)
        self.cambiar(self.ruta_b("valor"), valor, self.redibujar_todo)

    def elegir_salida(self, it):
        """Clic en la rejilla de Mando o Teclado: pone esa salida en el hueco elegido."""
        if self.bloq:
            return self.aviso_bloqueo()
        if it == "Más…":
            import elegir_tecla
            return elegir_tecla.abrir(self.v, "Elige una tecla", lambda idt: self.elegir_salida(idt), raton=False)
        b = self.cfg_boton(self.sel)
        valor = list(b["valor"]) if b["tipo"] == self.pestana else []
        if it == "Nada":
            valor = []
        elif it in valor:
            if valor.index(it) == self.hueco:
                return
            return self.v.toast("Ya está en la combinación.")
        elif self.hueco < len(valor):
            valor[self.hueco] = it
        else:
            valor.append(it)
        self.e.poner(self.ruta_b("tipo"), self.pestana)
        self._fijar(valor)
        self.cambiar(self.ruta_b("valor"), valor, self.redibujar_todo)

    def elegir_unico(self, tipo, it):
        if self.bloq:
            return self.aviso_bloqueo()
        self.e.poner(self.ruta_b("tipo"), tipo)
        self.cambiar(self.ruta_b("valor"), [it], self.redibujar_todo)

    def mover_turbo(self, frac, fin):
        hz = round(5 + frac * 25)
        if hz != self.cfg_boton(self.sel)["turbo_hz"] or fin:
            self.e.poner(self.ruta_b("turbo_hz"), hz)
            self.dibujar_desl_turbo()
            self.pie_dibujar()
            if fin:
                self._redibujar_etq(self.sel)

    def al_restablecer(self):
        self.pestana = "mando"
        self.hueco = 0
        self.redibujar_todo()

    # ================================================================================ en vivo
    def tick(self, ent):
        pulsados = set(ent["botones"])
        if pulsados == self.antes:
            return
        nuevos = pulsados - self.antes
        cambiados = pulsados ^ self.antes
        self.antes = pulsados
        if len(nuevos) == 1:                     # al pulsar un botón suelto, se elige
            k = next(iter(nuevos))
            if k != self.sel and k in self.botones_m and self.sel != COMBO:
                anterior, self.sel = self.sel, k
                self.hueco = 0
                self.pestana = self.cfg_boton(k)["tipo"]
                # primero se ilumina el botón; el panel (lo que más tarda) va en el fotograma siguiente
                self.v.root.after(18, lambda: self.v.pagina_obj is self and self.sel == k and self.dibujar_panel())
                cambiados |= {anterior, k}
        for k in cambiados:
            self._redibujar_etq(k)
        self.refrescar_resaltes(pulsados)
