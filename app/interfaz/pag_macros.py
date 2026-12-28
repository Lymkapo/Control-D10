"""Pantalla «Macros»: series de pulsaciones que el mando hace solo. Lista, editor de pasos, grabar y cómo se lanza."""
import json
import math
import time

import datos
from datos import SALIDAS_MANDO, TITULO, nombre_salida
from pagina_base import PY, X0, Y0, Pagina
from tema import C, PANEL_W

MAX_MACROS, MAX_PASOS, FILAS = 5, 32, 5
LX, LW = 236, 194                          # lista de la izquierda
EX, EY, EW, EH = 446, Y0 + 58, 520, 478    # editor
TX0, TW, LY0, LH = 506, 440, EY + 78, 92   # línea de tiempo
RY = EY + 228                              # primera fila de la tabla
MODOS = [("una", "Una pulsación = una vez"), ("mantener", "Mientras lo mantienes"),
         ("bucle", "En bucle hasta pulsar otra vez")]
TIEMPOS = [16, 33, 50, 80, 100, 150, 200, 300, 500, 1000]


def _ms(v):
    return f"{v / 1000:.2f} s".replace(".", ",")


def duracion(m):
    return sum(p["pulsado"] + p["espera"] for p in m["pasos"])


class PaginaMacros(Pagina):
    APARTADO = "macros"
    def __init__(self, v):
        super().__init__(v)
        self.sel = int(self.e.ui().get("macros_sel", 0) or 0)
        self.paso = 0
        self.desde = 0
        self.grabando = None            # [(botón, t_pulsado, t_soltado | None)]
        self.antes = set()

    # ----------------------------------------------------------------- datos
    @property
    def lista(self):
        return self.e.config()["macros"]

    @property
    def m(self):
        return self.lista[self.sel] if self.lista else None

    def tipo(self):
        return self.e.estado().get("tipo", "x360")

    def asignada_a(self, nombre):
        cfg = self.e.config()["botones"]
        return [k for k in self.botones_m if cfg[k].get("tipo") == "macro" and (cfg[k].get("valor") or [None])[0] == nombre]

    # ================================================================================ dibujo
    def dibujar(self):
        self.sel = max(0, min(self.sel, len(self.lista) - 1))
        self.titulo("Macros", "Una serie de pulsaciones que el mando hace solo al pulsar un botón.")
        self.dibujar_lista()
        self.dibujar_editor()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.borrar_macro, "Borrar macro")

    def redibujar(self):
        self.dibujar_lista()
        self.dibujar_editor()
        self.dibujar_panel()
        self.pie_dibujar()

    # ----------------------------------------------------------------- lista de macros
    def dibujar_lista(self):
        cv = self.cv
        cv.borrar("lista")
        t = ("lista", "pag")
        for i, m in enumerate(self.lista):
            y = EY + i * 60
            on = i == self.sel
            cv.rr(LX, y, LW, 52, 12, fill=C["acc_suave"] if on else C["card"], outline=C["acc"] if on else C["line"],
                  ancho=1.5 if on else 1, tags=t)
            cv.tx(LX + 16, y + 18, m["nombre"], 14, C["txt"], "sb", "lm", tags=t)
            botones = self.asignada_a(m["nombre"])
            quien = self.fis(botones[0]) if botones else "Sin asignar"
            n = len(m["pasos"])
            cv.tx(LX + 16, y + 37, f"{quien} · {n} paso{'s' if n != 1 else ''}"
                  + (" · en bucle" if m["modo"] == "bucle" else ""), 11, C["acc2"] if on else C["txt2"], anchor="lm",
                  tags=t)
            cv.zona(t, LX, y, LX + LW, y + 52, lambda i=i: self.elegir(i))
        y = EY + len(self.lista) * 60
        if len(self.lista) < MAX_MACROS:
            cv.create_rectangle(LX + 1, y + 1, LX + LW - 1, y + 51, outline=C["line2"], dash=(4, 3), tags=t)
            cv.tx(LX + LW / 2, y + 26, "+ Nueva macro", 13, C["txt2"], "sb", "mm", tags=t)
            cv.zona(t, LX, y, LX + LW, y + 52, self.nueva)
        self.seccion(LX, EY + EH - 120, "Compartir", tags=t)
        cv.boton(LX, EY + EH - 100, LW, 34, "Copiar como texto", "sec", 12, tags=t, al_clic=self.copiar)
        cv.boton(LX, EY + EH - 58, LW, 34, "Pegar macro", "sec", 12, tags=t, al_clic=self.pegar, apagado=self.bloq)

    # ----------------------------------------------------------------- editor
    def dibujar_editor(self):
        cv = self.cv
        cv.borrar("editor")
        t = ("editor", "pag")
        cv.rr(EX, EY, EW, EH, 16, fill=C["card"], outline=C["line"], tags=t)
        m = self.m
        if not m:
            cv.tx(EX + EW / 2, EY + EH / 2 - 14, "No hay macros en este perfil.", 15, C["txt2"], "sb", "mm", tags=t)
            cv.boton(EX + EW / 2 - 80, EY + EH / 2 + 10, 160, 38, "+ Nueva macro", "acc", 13, tags=t,
                     al_clic=self.nueva)
            return
        cv.tx(EX + 20, EY + 12, m["nombre"], 18, C["txt"], "b", tags=t)
        if self.grabando is not None:
            cv.boton(EX + EW - 124, EY + 10, 104, 32, "■ Parar", "pri", 12, tags=t, al_clic=self.parar_grabar)
            n = len(self.grabando)
            cv.tx(EX + EW - 136, EY + 26, f"Grabando… {n} paso{'s' if n != 1 else ''}", 12, C["mal"], "sb", "rm",
                  tags=t)
        else:
            cv.boton(EX + EW - 238, EY + 10, 104, 32, "Borrar todo", "sec", 12, tags=t, al_clic=self.borrar_todo,
                     apagado=self.bloq)
            cv.boton(EX + EW - 124, EY + 10, 104, 32, "● Grabar", "acc", 12, tags=t, al_clic=self.grabar,
                     apagado=self.bloq)
        self.dibujar_tiempo()
        self.dibujar_tabla()

    def dibujar_tiempo(self):
        cv = self.cv
        cv.borrar("tiempo")
        t = ("tiempo", "editor", "pag")
        m = self.m
        self.seccion(EX + 20, LY0 - 20, "Línea de tiempo", tags=t)
        carriles = []
        for p in m["pasos"]:
            if p["boton"] not in carriles:
                carriles.append(p["boton"])
        n = max(1, len(carriles))
        paso_y = min(23, LH / n)
        alto = max(4, paso_y - 6)
        fondo = C["pozo"]
        tipo = self.tipo()
        for i, b in enumerate(carriles):
            yy = LY0 + i * paso_y
            if paso_y >= 14:
                cv.tx(EX + 20, yy + alto / 2, nombre_salida(b, tipo), 11, C["txt2"], "sb", "lm", tags=t)
            cv.rr(TX0, yy, TW, alto, min(4, alto / 2), fill=fondo, tags=t)
        total = max(1, duracion(m))
        fin = next(f for f in (200, 400, 600, 800, 1000, 1500, 2000, 3000, 5000, 10000, 20000, 60000, 10 ** 9)
                   if f >= total)
        if fin == 10 ** 9:
            fin = math.ceil(total / 10000) * 10000
        esc = TW / fin
        tt = 0
        for j, p in enumerate(m["pasos"]):
            yy = LY0 + carriles.index(p["boton"]) * paso_y
            on = j == self.paso
            cv.rr(TX0 + tt * esc, yy + 1, max(3, p["pulsado"] * esc), max(2, alto - 2), min(4, alto / 2),
                  fill=C["txt"] if on else C["acc"], tags=t)
            tt += p["pulsado"] + p["espera"]
        for i in range(6):
            ms = fin * i / 5
            x = TX0 + ms * esc
            cv.ln([(x, LY0 + LH + 6), (x, LY0 + LH + 11)], C["line2"], tags=t)
            txt = "0" if not ms else (f"{int(ms)} ms" if fin <= 2000 else _ms(ms))
            cv.tx(x, LY0 + LH + 22, txt, 10, C["txt3"], anchor=("rm" if i == 5 else "mm"), tags=t)

    def dibujar_tabla(self):
        cv = self.cv
        cv.borrar("tabla")
        t = ("tabla", "editor", "pag")
        m = self.m
        pasos = m["pasos"]
        self.desde = max(0, min(self.desde, len(pasos) - FILAS))
        for txt, x in (("#", EX + 20), ("Botón", EX + 54), ("Pulsado", EX + 174), ("Espera después", EX + 314)):
            cv.tx(x, RY - 18, txt, 11, C["txt3"], "sb", tags=t)
        tipo = self.tipo()
        apag = self.bloq
        for fila, j in enumerate(range(self.desde, min(len(pasos), self.desde + FILAS))):
            p = pasos[j]
            y = RY + fila * 40
            on = j == self.paso
            if on:
                cv.rr(EX + 10, y, EW - 20, 36, 10, fill=C["acc_suave"], tags=t)
            cv.zona(t, EX + 10, y, EX + EW - 10, y + 36, lambda j=j: self.elegir_paso(j))
            cv.tx(EX + 24, y + 18, str(j + 1), 12, C["txt2"], "sb", "mm", tags=t)
            nombre = nombre_salida(p["boton"], tipo)
            w = max(56, cv.ancho_texto(nombre, 12, "sb") + 20)
            cv.rr(EX + 54, y + 4, w, 28, 14, fill=C["acc"] if on else C["card2"],
                  outline=C["acc2"] if on else C["line2"], tags=t)
            cv.tx(EX + 54 + w / 2, y + 18, nombre, 12, C["sobre_acc"] if on else C["txt"], "sb", "mm", tags=t)
            cv.zona(t, EX + 54, y + 4, EX + 54 + w, y + 32, lambda j=j: self.menu_boton(j))
            for x, campo in ((EX + 174, "pulsado"), (EX + 314, "espera")):
                cv.rr(x, y + 4, 110, 28, 8, fill=C["card2"], outline=C["acc"] if on and campo == "pulsado" else C["line"],
                      tags=t)
                cv.tx(x + 12, y + 18, str(p[campo]), 12, C["txt3"] if apag else C["txt"], "sb", "lm", tags=t)
                cv.tx(x + 98, y + 18, "ms", 11, C["txt3"], anchor="rm", tags=t)
                cv.zona(t, x, y + 4, x + 110, y + 32, lambda j=j, c=campo, x=x, y=y: self.menu_tiempo(j, c, x, y + 32))
            cv.tx(EX + EW - 26, y + 18, "×", 16, C["txt3"], anchor="mm", tags=t)
            cv.zona(t, EX + EW - 40, y + 4, EX + EW - 12, y + 32, lambda j=j: self.quitar_paso(j))
        yb = EY + EH - 46
        cv.boton(EX + 20, yb, 140, 34, "+ Añadir paso", "sec", 12, tags=t, al_clic=self.anadir_paso,
                 apagado=apag or len(pasos) >= MAX_PASOS)
        txt = f"{len(pasos)} de {MAX_PASOS} pasos · dura {_ms(duracion(m))}"
        cv.tx(EX + EW - 20, yb + 17, txt, 12, C["txt2"], anchor="rm", tags=t)
        if len(pasos) > FILAS:
            x = EX + EW - 28 - cv.ancho_texto(txt, 12) - 76
            for k, (s, d) in enumerate((("▲", -FILAS), ("▼", FILAS))):
                cv.boton(x + k * 36, yb + 2, 30, 30, s, "sec", 11, tags=t, al_clic=lambda d=d: self.mover_tabla(d))

    # ----------------------------------------------------------------- panel derecho
    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        m = self.m
        cv.tx(X0 + 20, PY + 18, "Ajustes de la macro", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, m["nombre"] if m else "—", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, PY + 76), (X0 + PANEL_W - 20, PY + 76)], C["line"], tags=t)
        if not m:
            return
        apag = self.bloq
        self.seccion(X0 + 20, PY + 92, "Nombre", tags=t)
        cv.rr(X0 + 20, PY + 110, PANEL_W - 40, 38, 10, fill=C["card2"], outline=C["line"], tags=t)
        cv.tx(X0 + 34, PY + 129, m["nombre"], 13, C["txt3"] if apag else C["txt"], "sb", "lm", tags=t)
        cv.tx(X0 + PANEL_W - 34, PY + 129, "Cambiar", 12, C["acc2"], "sb", "rm", tags=t)
        cv.zona(t, X0 + 20, PY + 110, X0 + PANEL_W - 20, PY + 148, self.renombrar)
        self.seccion(X0 + 20, PY + 168, "Se lanza con", tags=t)
        botones = self.asignada_a(m["nombre"])
        if botones:
            b0 = self.fis(botones[0])
            w = self.chip(X0 + 20, PY + 188, b0, True, max(52, cv.ancho_texto(b0, 12, "sb") + 24), tags=t)
            cv.tx(X0 + 32 + w, PY + 203, self.tit(botones[0]) + (f" y {len(botones) - 1} más" if len(botones) > 1 else ""),
                  12, C["txt"], "sb", "lm", tags=t)
        else:
            cv.tx(X0 + 20, PY + 203, "Ningún botón todavía", 13, C["txt2"], anchor="lm", tags=t)
        cv.boton(X0 + PANEL_W - 110, PY + 186, 90, 34, "Cambiar", "sec", 12, tags=t, apagado=apag,
                 al_clic=self.menu_asignar)
        self.seccion(X0 + 20, PY + 242, "Cómo se lanza", tags=t)
        for i, (clave, txt) in enumerate(MODOS):
            self.radio(X0 + 20, PY + 274 + i * 34, txt, m["modo"] == clave, tags=t, apagado=apag,
                       al_clic=lambda c=clave: self.cambiar(("macros", self.sel, "modo"), c, self.redibujar))
        self.dibujar_repetir()
        cv.ln([(X0 + 20, PY + 432), (X0 + PANEL_W - 20, PY + 432)], C["line"], tags=t)
        quien = self.fis(botones[0]) if botones else "el botón"
        self.fila_interruptor(X0 + 20, PY + 448, PANEL_W - 40, "Parar al soltar", f"Corta la macro si sueltas {quien}",
                              m["parar_al_soltar"], tags=t, apagado=apag or m["modo"] != "una",
                              al_clic=lambda: self.cambiar(("macros", self.sel, "parar_al_soltar"),
                                                           not self.m["parar_al_soltar"], self.dibujar_panel))

    def dibujar_repetir(self):
        self.cv.borrar("repetir")
        m = self.m
        v = m["repetir"]

        def mover(frac, fin):
            nuevo = 100 + round(frac * 1900 / 50) * 50
            if nuevo != self.m["repetir"]:
                self.e.poner(("macros", self.sel, "repetir"), nuevo)
                self.dibujar_repetir()
            if fin:
                self.pie_dibujar()
        self.cv.deslizador(X0 + 20, PY + 378, PANEL_W - 40, (v - 100) / 1900, "Repetir cada (solo en bucle)", f"{v} ms",
                           tags=("repetir", "panel", "pag"), apagado=self.bloq or m["modo"] != "bucle", al_mover=mover,
                           al_bloqueado=self.aviso_bloqueo if self.bloq else
                           (lambda: self.v.toast("Solo cuenta con «En bucle hasta pulsar otra vez».")))

    # ================================================================================ acciones
    def elegir(self, i):
        if self.grabando is not None:
            return self.v.toast("Para la grabación primero.")
        self.sel, self.paso, self.desde = i, 0, 0
        self.e.guardar_ui(macros_sel=i)
        self.redibujar()

    def elegir_paso(self, j):
        self.paso = j
        self.dibujar_tiempo()
        self.dibujar_tabla()

    def mover_tabla(self, d):
        self.desde += d
        self.dibujar_tabla()

    def rueda(self, x, y, arriba):
        if self.m and EX <= x <= EX + EW and RY <= y <= RY + FILAS * 40:
            self.desde += -1 if arriba else 1
            self.dibujar_tabla()

    def _nombre_libre(self, base):
        nombres = {m["nombre"] for m in self.lista}
        if base not in nombres:
            return base
        n = 2
        while f"{base} {n}" in nombres:
            n += 1
        return f"{base} {n}"

    def nueva(self):
        if self.bloq:
            return self.aviso_bloqueo()
        if len(self.lista) >= MAX_MACROS:
            return self.v.toast(f"Caben {MAX_MACROS} macros por perfil.")
        nombres = {m["nombre"] for m in self.lista}
        n = 1
        while f"Combo {n}" in nombres:
            n += 1
        lista = self.lista + [datos.macro_nueva(f"Combo {n}")]
        self.e.poner(("macros",), lista)
        self.elegir(len(lista) - 1)

    def _cambiar_referencias(self, viejo, nuevo):
        """Cambia (o quita, si nuevo es None) la macro en los botones que la lanzan (capa principal y Shift)."""
        cfg = self.e.config()
        for ruta, botones in ((("botones",), cfg["botones"]), (("shift", "botones"), cfg["shift"]["botones"])):
            for k, b in list(botones.items()):
                if b.get("tipo") == "macro" and (b.get("valor") or [None])[0] == viejo:
                    if nuevo is None:
                        if ruta == ("botones",):
                            self.e.poner(ruta + (k,), datos.boton_defecto(k, self.modelo))
                        else:
                            self.e.poner(ruta + (k,), {**b, "tipo": "mando", "valor": []})
                    else:
                        self.e.poner(ruta + (k, "valor"), [nuevo])

    def renombrar(self):
        if self.bloq:
            return self.aviso_bloqueo()
        viejo = self.m["nombre"]
        nuevo = self.pedir_texto("Nombre de la macro", "Escribe el nombre:", viejo)
        if not nuevo or nuevo == viejo:
            return
        nuevo = nuevo[:24]
        if nuevo in {m["nombre"] for m in self.lista}:
            return self.v.toast(f"Ya hay una macro llamada «{nuevo}».")
        self.e.poner(("macros", self.sel, "nombre"), nuevo)
        self._cambiar_referencias(viejo, nuevo)
        self.redibujar()

    def borrar_macro(self):
        if self.bloq:
            return self.aviso_bloqueo()
        if not self.m:
            return
        nombre = self.m["nombre"]
        if not self.confirmar("Borrar macro", f"¿Borrar la macro «{nombre}»? Los botones que la lanzan se quedan "
                                              "como venían de fábrica."):
            return
        self._cambiar_referencias(nombre, None)
        lista = [m for i, m in enumerate(self.lista) if i != self.sel]
        self.e.poner(("macros",), lista)
        self.sel = max(0, self.sel - 1)
        self.e.guardar_ui(macros_sel=self.sel)
        self.v.dibujar_pagina()

    def menu_asignar(self):
        if self.bloq:
            return self.aviso_bloqueo()
        nombre = self.m["nombre"]
        actuales = self.asignada_a(nombre)
        cfg = self.e.config()["botones"]
        ops = []
        bm = self.botones_m
        primero = [k for k in ("M1", "M2", "M") if k in bm]          # los «de sobra» del mando, arriba
        for k in primero + [k for k in bm if k not in primero]:
            ocupado = cfg[k].get("tipo") == "macro" and k not in actuales
            txt = f"{self.fis(k)} — {self.tit(k)}" + ("  ✓" if k in actuales else "") + \
                  (f"  (ahora: {cfg[k]['valor'][0]})" if ocupado and cfg[k].get("valor") else "")
            ops.append((txt, lambda k=k: self.asignar(k)))
        ops += [None, ("Sin botón", lambda: self.asignar(None))]
        self.v.menu(ops, X0 + PANEL_W - 110, PY + 222)

    def asignar(self, k):
        if self.bloq:
            return self.aviso_bloqueo()
        nombre = self.m["nombre"]
        for b in self.asignada_a(nombre):
            self.e.poner(("botones", b), datos.boton_defecto(b, self.modelo))
        if k:
            self.e.poner(("botones", k), {**datos.boton_defecto(k, self.modelo), "tipo": "macro", "valor": [nombre]})
            self.v.toast(f"{self.fis(k)} lanza ahora «{nombre}».")
        self.redibujar()

    # ----------------------------------------------------------------- pasos
    def _poner_pasos(self, pasos, despues=None):
        self.cambiar(("macros", self.sel, "pasos"), pasos, despues or self.redibujar)

    def menu_boton(self, j):
        if self.bloq:
            return self.aviso_bloqueo()
        self.elegir_paso(j)
        tipo = self.tipo()
        ops = [(f"{nombre_salida(k, tipo)}" + (f"  ({TITULO[k]})" if k in TITULO and k not in "ABXY" else ""),
                lambda k=k: self.poner_campo(j, "boton", k)) for k in SALIDAS_MANDO]
        fila = j - self.desde
        self.v.menu(ops, EX + 54, RY + fila * 40 + 34)

    def menu_tiempo(self, j, campo, x, y):
        if self.bloq:
            return self.aviso_bloqueo()
        self.elegir_paso(j)
        ops = [(f"{t} ms", lambda t=t: self.poner_campo(j, campo, t)) for t in ([0] if campo == "espera" else []) + TIEMPOS]
        ops += [None, ("Escribir…", lambda: self.escribir_tiempo(j, campo))]
        self.v.menu(ops, x, y + 2)

    def escribir_tiempo(self, j, campo):
        v = self.pedir_numero("Tiempo", "Milisegundos (" + ("cuánto se mantiene pulsado" if campo == "pulsado"
                                                            else "espera antes del siguiente paso") + "):",
                              self.m["pasos"][j][campo], 0 if campo == "espera" else 10, 10000)
        if v is not None:
            self.poner_campo(j, campo, v)

    def poner_campo(self, j, campo, valor):
        pasos = [dict(p) for p in self.m["pasos"]]
        pasos[j][campo] = valor
        self._poner_pasos(pasos)

    def quitar_paso(self, j):
        if self.bloq:
            return self.aviso_bloqueo()
        pasos = [dict(p) for p in self.m["pasos"]]
        if len(pasos) <= 1:
            return self.v.toast("La macro necesita al menos un paso.")
        del pasos[j]
        self.paso = min(self.paso, len(pasos) - 1)
        self._poner_pasos(pasos)

    def anadir_paso(self):
        if self.bloq:
            return self.aviso_bloqueo()
        pasos = [dict(p) for p in self.m["pasos"]]
        if len(pasos) >= MAX_PASOS:
            return self.v.toast(f"Caben {MAX_PASOS} pasos por macro.")
        nuevo = dict(pasos[self.paso]) if pasos else {"boton": "A", "pulsado": 100, "espera": 50}
        pasos.insert(self.paso + 1, nuevo)
        self.paso += 1
        if self.paso >= self.desde + FILAS:
            self.desde = self.paso - FILAS + 1
        self._poner_pasos(pasos)

    def borrar_todo(self):
        if self.bloq:
            return self.aviso_bloqueo()
        if not self.confirmar("Borrar todo", "¿Quitar todos los pasos de esta macro?"):
            return
        self.paso = self.desde = 0
        self._poner_pasos([{"boton": "A", "pulsado": 100, "espera": 50}])

    # ----------------------------------------------------------------- grabar con el mando
    def grabar(self):
        if self.bloq:
            return self.aviso_bloqueo()
        if self.e.estado()["conexion"] == "sin_mando":
            return self.v.toast("No hay ningún mando conectado.")
        self.grabando = []
        self.antes = set(self.e.entrada()["botones"])
        self.v.toast("Grabando: pulsa los botones en el mando y luego «Parar».")
        self.dibujar_editor()

    def parar_grabar(self):
        ev, self.grabando = self.grabando or [], None
        ahora = time.perf_counter()
        ev = [(b, t0, t1 if t1 is not None else ahora) for b, t0, t1 in ev]
        if not ev:
            self.v.toast("No se grabó nada; la macro sigue como estaba.")
            return self.dibujar_editor()
        ev.sort(key=lambda e: e[1])
        pasos = []
        for i, (b, t0, t1) in enumerate(ev[:MAX_PASOS]):
            sig = ev[i + 1][1] if i + 1 < len(ev) else t1
            pasos.append({"boton": b, "pulsado": max(16, round((t1 - t0) * 1000)),
                          "espera": max(0, round((sig - t1) * 1000))})
        self.paso = self.desde = 0
        self._poner_pasos(pasos)
        self.v.toast(f"Grabados {len(pasos)} pasos.")

    def tick(self, ent):
        if self.grabando is None:
            return
        ahora = time.perf_counter()
        pulsados = set(ent["botones"]) & set(SALIDAS_MANDO)
        antes = self.antes & set(SALIDAS_MANDO)
        cambio = False
        for b in pulsados - antes:
            if len(self.grabando) < MAX_PASOS:
                self.grabando.append((b, ahora, None))
                cambio = True
        for b in antes - pulsados:
            for i in range(len(self.grabando) - 1, -1, -1):
                if self.grabando[i][0] == b and self.grabando[i][2] is None:
                    self.grabando[i] = (b, self.grabando[i][1], ahora)
                    break
        self.antes = set(ent["botones"])
        if cambio:
            self.dibujar_editor()
            if len(self.grabando) >= MAX_PASOS:
                self.parar_grabar()

    def salir(self):
        self.grabando = None

    # ----------------------------------------------------------------- compartir
    def copiar(self):
        if not self.m:
            return
        texto = json.dumps({"macro_d10": 1, **self.m}, ensure_ascii=False)
        self.v.root.clipboard_clear()
        self.v.root.clipboard_append(texto)
        self.v.toast(f"«{self.m['nombre']}» copiada. Pégala en otro perfil o envíala como texto.")

    def pegar(self):
        if self.bloq:
            return self.aviso_bloqueo()
        if len(self.lista) >= MAX_MACROS:
            return self.v.toast(f"Caben {MAX_MACROS} macros por perfil.")
        try:
            d = json.loads(self.v.root.clipboard_get())
            assert isinstance(d, dict) and d.get("macro_d10") == 1
            pasos = [{"boton": p["boton"], "pulsado": int(p["pulsado"]), "espera": int(p["espera"])}
                     for p in d["pasos"] if p["boton"] in SALIDAS_MANDO][:MAX_PASOS]
            assert pasos
        except Exception:
            return self.v.toast("En el portapapeles no hay ninguna macro copiada.")
        m = datos.macro_nueva(self._nombre_libre(str(d.get("nombre", "Macro"))[:24]))
        m.update(pasos=pasos, modo=d.get("modo", "una") if d.get("modo") in dict(MODOS) else "una",
                 repetir=int(d.get("repetir", 500)), parar_al_soltar=bool(d.get("parar_al_soltar", True)))
        self.e.poner(("macros",), self.lista + [m])
        self.elegir(len(self.lista) - 1)
        self.v.toast(f"Macro «{m['nombre']}» pegada.")
