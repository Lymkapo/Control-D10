"""Pantalla «Teclado → mando»: las teclas elegidas hacen de botones y sticks del mando virtual. F8 suelta todo."""
import datos
import elegir_tecla
from datos import ACCIONES_KBM, nombre_kbm
from pagina_base import PY, X0, Y0, Pagina
from tema import C, PANEL_W
from teclado_tabla import F8, FILAS, ident, nombre_tecla

KX, KY, KW = 236, Y0 + 58, 730               # tarjeta del teclado
U, G, KH = (KW - 40) / 15, 4, 26
KAL = 32 + 6 * (KH + G) - G                 # alto de la tarjeta del teclado (6 filas)
TX, TY, TW = 236, KY + KAL + 12, 730        # tarjeta de la tabla (hasta abajo)
TH = 672 - TY
FILAS_T, FH = 5, 36
OPUESTAS = [("ultima", "Gana la última"), ("primera", "Gana la primera"), ("neutro", "Se anulan (stick quieto)")]


class PaginaTeclado(Pagina):
    APARTADO = "teclado"
    def __init__(self, v):
        super().__init__(v)
        self.sel = None
        self.desde = 0

    @property
    def k(self):
        return self.e.config()["kbm"]

    def tipo(self):
        return self.e.config()["tipo"]

    def opciones_accion(self, al_elegir):
        tipo = self.tipo()
        ops = []
        for i, a in enumerate(ACCIONES_KBM):
            if i == 8:
                ops.append(None)
            ops.append((nombre_kbm(a, tipo), lambda a=a: al_elegir(a)))
        return ops + [None, ("Sin asignar", lambda: al_elegir("nada"))]

    # ================================================================================ dibujo
    def dibujar(self):
        cv = self.cv
        self.titulo("Teclado → mando", "Las teclas que elijas hacen de botones del mando virtual. F8 suelta todo.")
        d = self.e.dispositivos()
        cv.rr(746, Y0 - 2, 220, 48, 12, fill=C["card"], outline=C["line"], tags="pag")
        cv.icono("teclado", 770, Y0 + 22, C["acc2"], tags="pag")
        cv.tx(790, Y0 + 14, d["teclado"], 12, C["txt"], "sb", "lm", tags="pag")
        cv.circ(794, Y0 + 32, 3.5, fill=C["ok"], tags="pag")
        cv.tx(802, Y0 + 32, "Conectado", 11, C["txt2"], anchor="lm", tags="pag")
        cv.rr(KX, KY, KW, KAL, 16, fill=C["card"], outline=C["line"], tags="pag")
        cv.rr(TX, TY, TW, TH, 16, fill=C["card"], outline=C["line"], tags="pag")
        self.dibujar_teclado()
        self.dibujar_tabla()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)

    def dibujar_teclado(self):
        cv = self.cv
        cv.borrar("teclado")
        t = ("teclado", "pag")
        teclas = self.k["teclas"]
        for r, fila in enumerate(FILAS):
            x, y = KX + 20, KY + 16 + r * (KH + G)
            for sc, w in fila:
                aw = U * w - G
                if sc is not None:
                    idt = ident(sc)
                    on = idt in teclas and teclas[idt] != "nada"
                    elegida = idt == self.sel
                    f8 = sc == F8
                    cv.rr(x, y, aw, KH, 7, fill=C["acc"] if elegida else (C["acc_suave"] if on else C["card2"]),
                          outline=C["acc"] if on or elegida else (C["txt2"] if f8 else C["line"]),
                          ancho=1.4 if on else 1, tags=t)
                    txt = nombre_tecla(idt, True)
                    cv.tx(x + aw / 2, y + KH / 2, txt, 12 if len(txt) < 3 else 10,
                          C["sobre_acc"] if elegida else (C["txt"] if on or f8 else C["txt2"]), "sb" if on or f8 else "r",
                          "mm", tags=t)
                    cv.zona(t, x, y, x + aw, y + KH, lambda i=idt, f=f8, xx=x, yy=y: self.tocar_tecla(i, f, xx, yy))
                x += U * w

    def dibujar_tabla(self):
        cv = self.cv
        cv.borrar("tabla")
        t = ("tabla", "pag")
        teclas = list(self.k["teclas"].items())
        self.desde = max(0, min(self.desde, len(teclas) - FILAS_T))
        for txt, x in (("Tecla", TX + 20), ("En el mando", TX + 164), ("Bloquear", TX + 520)):
            cv.tx(x, TY + 18, txt, 11, C["txt3"], "sb", tags=t)
        cv.boton(TX + TW - 132, TY + 10, 116, 30, "+ Añadir tecla", "acc", 12, tags=t, apagado=self.bloq,
                 al_clic=self.anadir)
        tipo = self.tipo()
        apag = self.bloq
        for f, (idt, accion) in enumerate(teclas[self.desde:self.desde + FILAS_T]):
            y = TY + 48 + f * FH
            cv.ln([(TX + 20, y - 4), (TX + TW - 20, y - 4)], C["line"], tags=t)
            if idt == self.sel:
                cv.rr(TX + 10, y, TW - 20, FH - 6, 9, fill=C["acc_suave"], tags=t)
            self.chip(TX + 20, y, nombre_tecla(idt), idt == self.sel, h=30, tags=t,
                      al_clic=lambda i=idt: self.elegir(i))
            nombre = nombre_kbm(accion, tipo)
            cv.tx(TX + 164, y + 15, nombre, 13, C["txt3"] if accion == "nada" else C["txt"], "sb", "lm", tags=t)
            ax = TX + 164 + cv.ancho_texto(nombre, 13, "sb") + 14
            cv.icono("flecha_abajo", ax, y + 15, C["txt2"], tags=t)
            cv.zona(t, TX + 160, y, ax + 14, y + 30,
                    lambda i=idt, yy=y: self.menu_accion(i, TX + 160, yy + 30))
            cv.interruptor(TX + 528, y + 3, self.k["bloquear"].get(idt, True) is not False, tags=t, apagado=apag,
                           al_clic=lambda i=idt: self.cambiar_bloquear(i))
            cv.tx(TX + TW - 34, y + 15, "×", 16, C["txt3"], anchor="mm", tags=t)
            cv.zona(t, TX + TW - 48, y, TX + TW - 20, y + 30, lambda i=idt: self.quitar(i))
        if not teclas:
            cv.tx(TX + TW / 2, TY + 120, "Ninguna tecla asignada todavía.", 13, C["txt2"], anchor="mm", tags=t)
        n = len(teclas)
        pie = f"{n} tecla{'s' if n != 1 else ''} asignada{'s' if n != 1 else ''}"
        if n > FILAS_T:
            pie += " · usa la rueda para ver el resto"
        cv.tx(TX + TW / 2, TY + TH - 16, pie, 11, C["txt3"], anchor="mm", tags=t)

    # ----------------------------------------------------------------- panel derecho
    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        k = self.k
        apag = self.bloq
        cv.tx(X0 + 20, PY + 18, "Stick con teclas", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Cómo se mueve el stick con W A S D.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        self.dibujar_desl("rampa0")
        self.dibujar_desl("rampa_t")
        self.campo(X0 + 20, PY + 222, PANEL_W - 40, dict(OPUESTAS).get(k["opuestas"], "Gana la última"),
                   [(n, lambda c=c: self.cambiar(("kbm", "opuestas"), c, self.dibujar_panel)) for c, n in OPUESTAS],
                   etiqueta="Dos teclas opuestas", tags=t, apagado=apag)
        cv.ln([(X0 + 20, PY + 276), (X0 + PANEL_W - 20, PY + 276)], C["line"], tags=t)
        self.seccion(X0 + 20, PY + 290, "Uso y seguridad", tags=t)
        prog = k["programa"]
        self.campo(X0 + 20, PY + 330, PANEL_W - 40, "Todo el equipo" if prog == datos.TODO_EL_EQUIPO else prog,
                   self.opciones_programa, etiqueta="Funciona en", tags=t, apagado=apag)
        cv.tx(X0 + 20, PY + 384, "Tecla de emergencia", 14, C["txt"], "sb", tags=t)
        cv.tx(X0 + 20, PY + 405, "Suelta todo al momento", 11, C["txt2"], tags=t)
        cv.rr(X0 + PANEL_W - 74, PY + 384, 54, 32, 10, outline=C["txt"], ancho=1.5, tags=t)
        cv.tx(X0 + PANEL_W - 47, PY + 400, "F8", 13, C["txt"], "b", "mm", tags=t)
        cv.zona(t, X0 + PANEL_W - 74, PY + 384, X0 + PANEL_W - 20, PY + 416,
                lambda: self.v.toast("F8 siempre suelta todas las teclas y el mando virtual; no se puede cambiar."))
        self.fila_interruptor(X0 + 20, PY + 440, PANEL_W - 40, "Vigilante", "Suelta solo si algo se atasca",
                              k["vigilante"], tags=t, apagado=apag,
                              al_clic=lambda: self.cambiar(("kbm", "vigilante"), not self.k["vigilante"],
                                                           self.dibujar_panel))

    def dibujar_desl(self, clave):
        tag = f"desl_{clave}"
        self.cv.borrar(tag)
        v = self.k[clave]
        if clave == "rampa0":
            frac, y, etq, txt = v / 100, PY + 92, "Empieza en", f"{v} %"
        else:
            frac, y, etq, txt = v / 0.5, PY + 146, "Llega a tope en", ("Al momento" if v == 0 else
                                                                       f"{v:.2f} s".replace(".", ","))

        def mover(f, fin):
            nuevo = round(f * 100) if clave == "rampa0" else round(f * 0.5, 2)
            if nuevo != self.k[clave]:
                self.e.poner(("kbm", clave), nuevo)
                self.dibujar_desl(clave)
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(X0 + 20, y, PANEL_W - 40, frac, etq, txt, tags=(tag, "panel", "pag"), apagado=self.bloq,
                           al_mover=mover, al_bloqueado=self.aviso_bloqueo)

    # ================================================================================ acciones
    def elegir(self, idt):
        self.sel = idt
        claves = list(self.k["teclas"])
        if idt in claves:
            i = claves.index(idt)
            if not self.desde <= i < self.desde + FILAS_T:
                self.desde = max(0, i - FILAS_T + 1) if i >= self.desde else i
        self.dibujar_teclado()
        self.dibujar_tabla()

    def tocar_tecla(self, idt, f8, x, y):
        if f8:
            return self.v.toast("F8 es la tecla de emergencia: siempre suelta todo.")
        if idt in self.k["teclas"]:
            return self.elegir(idt)
        if self.bloq:
            return self.aviso_bloqueo()
        self.sel = idt
        self.dibujar_teclado()
        self.v.menu(self.opciones_accion(lambda a: self.poner_accion(idt, a)), x, y + KH + 2)

    def anadir(self):
        if self.bloq:
            return self.aviso_bloqueo()
        marcadas = set(self.k["teclas"])
        elegir_tecla.abrir(self.v, "Añadir tecla", self._tras_anadir, raton=False, nada=False, marcadas=marcadas)

    def _tras_anadir(self, idt):
        if idt in self.k["teclas"]:
            return self.elegir(idt)
        self.sel = idt
        self.v.menu(self.opciones_accion(lambda a: self.poner_accion(idt, a)), TX + TW - 132, TY + 42)

    def menu_accion(self, idt, x, y):
        if self.bloq:
            return self.aviso_bloqueo()
        self.elegir(idt)
        self.v.menu(self.opciones_accion(lambda a: self.poner_accion(idt, a)), x, y)

    def poner_accion(self, idt, accion):
        nuevo = idt not in self.k["teclas"]
        self.cambiar(("kbm", "teclas", idt), accion, lambda: self.elegir(idt))
        if nuevo and not self.bloq:
            self.v.toast(f"{nombre_tecla(idt)} → {nombre_kbm(accion, self.tipo())}")

    def cambiar_bloquear(self, idt):
        bloquear = dict(self.k["bloquear"])          # como kbm.py: lo que no está se bloquea; False = no
        if bloquear.get(idt, True) is not False:
            bloquear[idt] = False
        else:
            bloquear.pop(idt)
        self.cambiar(("kbm", "bloquear"), bloquear, self.dibujar_tabla)

    def quitar(self, idt):
        if self.bloq:
            return self.aviso_bloqueo()
        teclas = {a: b for a, b in self.k["teclas"].items() if a != idt}
        bloquear = {a: b for a, b in self.k["bloquear"].items() if a != idt}
        self.e.poner(("kbm", "bloquear"), bloquear)
        self.cambiar(("kbm", "teclas"), teclas, self._tras_quitar)

    def _tras_quitar(self):
        self.sel = None
        self.dibujar_teclado()
        self.dibujar_tabla()

    def rueda(self, x, y, arriba):
        if TX <= x <= TX + TW and TY <= y <= TY + TH:
            self.desde += -1 if arriba else 1
            self.dibujar_tabla()

    def opciones_programa(self):
        ops = [("Todo el equipo", lambda: self.poner_programa(datos.TODO_EL_EQUIPO))]
        guardados = self.e.config()["como_teclado"].get("guardados", [])
        if guardados:
            ops.append(None)
            ops += [(p, lambda p=p: self.poner_programa(p)) for p in guardados]
        ops += [None, ("Escribir el nombre del programa…", self.escribir_programa)]
        return ops

    def escribir_programa(self):
        p = self.pedir_texto("Programa", "Nombre del programa (por ejemplo RobloxPlayerBeta.exe):")
        if p:
            self.poner_programa(p if p.lower().endswith(".exe") else p + ".exe")

    def poner_programa(self, p):
        self.cambiar(("kbm", "programa"), p, self.dibujar_panel)

    def al_restablecer(self):
        self.sel = None
        self.desde = 0
        self.v.dibujar_pagina()
