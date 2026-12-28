"""Palancas · Opciones avanzadas: «Filtros del stick» (antitemblor + filtrado, con UN interruptor por perfil y una
advertencia al encenderlo) y «Medir mi stick» (centro, temblor y la zona muerta recomendada).

Se mezcla con PaginaPalancas (class PaginaPalancas(Avanzadas, Pagina)): tapa las tarjetas del centro; el panel de la
derecha sigue igual. El estado (si está abierta, lo medido) vive en la ventana porque la pantalla se rehace a menudo.
"""
import math
import time

import avisos
import procesado
from pagina_base import PH, PY, Y0, titulo
from tema import C, rgba

NIVELES = ["Apagado", "Bajo", "Medio", "Alto"]
TEXTO_AVISO = "Esta opción puede ser peligrosa para algunos juegos, ¿estás de acuerdo en usar esta opción?"
AVISO_GRIS = "Activa «Filtros del stick» con su interruptor para poder usarlos."
MEDIR_S = 5.0                      # segundos con la palanca quieta
MOVIDA = 0.30                      # si pasa de aquí, es que la has movido: se para la medida
ZOOM = 0.15                        # el círculo de «Medir» enseña el 15 % central del recorrido (se ve el temblor)

AX, AY = 236, Y0 + 58              # tarjetas
AW, AH = 356, PY + PH - (Y0 + 58)
MX = AX + AW + 16                  # «Medir mi stick»
LADOS_MEDIR = ("izq", "der")
MCX, MCY, MR = MX + AW / 2, AY + 186, 74


def _pct1(v):
    return f"{v * 100:+.1f} %".replace(".", ",").replace("-", "−")


def _txt_filtrado(f):
    if f == 0:
        return "Apagado"
    return f"Suavidad {-f}" if f < 0 else f"Vibración {f}"


class Avanzadas:
    # ----------------------------------------------------------------- estado (en la ventana)
    @property
    def avanzadas(self):
        return getattr(self.v, "_palancas_avanzadas", False)

    @property
    def medidas(self):
        if not hasattr(self.v, "_medidas_stick"):
            self.v._medidas_stick = {}
        return self.v._medidas_stick

    def alternar_avanzadas(self):
        self.v._palancas_avanzadas = not self.avanzadas
        self.v._midiendo = None
        self.v.dibujar_pagina()

    # ----------------------------------------------------------------- dibujo
    def dibujar_avanzadas(self):
        cv = self.cv
        lado = "izquierda" if self.lado == "izq" else "derecha"
        titulo(cv, "Palancas · Opciones avanzadas", f"Solo ajustes de las palancas. Se aplican a la palanca {lado}.")
        cv.boton(664, Y0 + 2, 96, 34, "‹  Volver", "sec", 13, tags="pag", al_clic=self.alternar_avanzadas)
        cv.segmentado(772, Y0 + 2, ["Izquierda", "Derecha"], 0 if self.lado == "izq" else 1, 92, tags="pag",
                      al_elegir=self.poner_lado)
        self.dibujar_filtros()
        self.dibujar_medir()
        self.panel_fondo()
        self.dibujar_panel()
        self.pie(self.restablecer)

    # ----------------------------------------------------------------- Filtros del stick
    def dibujar_filtros(self):
        cv = self.cv
        cv.borrar("filtros")
        t = ("filtros", "pag")
        c = self.cfg
        on = bool(c.get("filtros"))
        gris = self.bloq or not on
        x, y, w = AX, AY, AW
        cv.rr(x, y, w, AH, 16, fill=C["card"], outline=C["acc_borde"] if on else C["line"], tags=t)
        cv.tx(x + 20, y + 16, "Filtros del stick", 15, C["txt"], "b", tags=t)
        cv.interruptor(x + w - 62, y + 14, on, tags=t, apagado=self.bloq, al_clic=self.poner_filtros)
        if on:
            cv.tx(x + 20, y + 42, "●  Activados en este perfil", 12, C["acc2"], "sb", tags=t)
        else:
            cv.tx(x + 20, y + 42, "Apagados de fábrica", 12, C["txt3"], tags=t)
        cv.create_text(x + 20, y + 66, anchor="nw", width=w - 40, tags=t, fill=C["txt2"],
                       font=("Segoe UI", -12), text="Todo lo que quita o añade temblor al stick, junto.")
        bloqueado = self.aviso_bloqueo if self.bloq else (lambda: self.v.toast(AVISO_GRIS))
        # antitemblor
        n = int(c.get("antitemblor", 0))
        cv.deslizador(x + 20, y + 100, w - 40, n / 3, "Filtro antitemblor", NIVELES[n], tags=t + ("desl_at",),
                      apagado=gris, al_mover=lambda f, fin: self._mover_filtro("antitemblor", round(f * 3), fin),
                      al_bloqueado=bloqueado)
        cv.tx(x + 20, y + 150, "Suaviza el temblor de la mano.", 11, C["txt3"], tags=t)
        cv.ln([(x + 20, y + 176), (x + w - 20, y + 176)], C["line"], tags=t)
        # filtrado
        cv.tx(x + 20, y + 190, "Filtrado del stick", 14, C["txt3"] if gris else C["txt"], "sb", tags=t)
        wn = cv.ancho_texto("Filtrado del stick", 14, "sb")
        cv.rr(x + 28 + wn, y + 191, 46, 18, 9, fill=C["acc_suave"], outline=C["acc_borde"], tags=t)
        cv.tx(x + 51 + wn, y + 200, "NUEVO", 9, C["acc2"], "b", "mm", tags=t)
        cv.create_text(x + 20, y + 214, anchor="nw", width=w - 40, tags=t, fill=C["txt3"] if gris else C["txt2"],
                       font=("Segoe UI", -12), text="Izquierda: más suavidad. Derecha: micro-vibración para la ayuda "
                                                    "de apuntado de algunos juegos.")
        f = int(c.get("filtrado", 0))
        cv.ln([(x + w / 2, y + 278), (x + w / 2, y + 284)], C["line2"], tags=t)
        cv.deslizador(x + 20, y + 258, w - 40, (f + 10) / 20, "Nivel", _txt_filtrado(f), tags=t + ("desl_ft",),
                      apagado=gris, al_mover=lambda fr, fin: self._mover_filtro("filtrado", round(fr * 20) - 10, fin),
                      al_bloqueado=bloqueado)
        cv.tx(x + 20, y + 310, "◀ Suavidad", 11, C["txt3"] if gris else C["txt2"], "sb", tags=t)
        cv.tx(x + w - 20, y + 310, "Vibración ▶", 11, C["txt3"] if gris else C["aviso"], "sb", "ra", tags=t)
        self.dibujar_vista_filtro(gris)
        if gris and not self.bloq:
            cv.tx(x + w / 2, y + AH - 22, "🔒  Actívalos con el interruptor para poder usarlos.", 12, C["txt3"], "sb",
                  "mm", tags=t)

    def dibujar_vista_filtro(self, gris):
        """Vista previa: un movimiento de ejemplo con temblor (gris) y lo que recibiría el juego (morado)."""
        cv = self.cv
        cv.borrar("vista_ft")
        t = ("vista_ft", "filtros", "pag")
        x, y, w, h = AX + 20, AY + 338, AW - 40, 110
        cv.rr(x, y, w, h, 10, fill=C["pozo"], outline=C["line"], tags=t)
        cv.tx(x + 10, y + 8, "Vista previa", 10, C["txt3"], "sb", tags=t)
        c = self.cfg
        cfg = dict(c, dz_in=0, dz_out=100, antimuerta=0, sens=100, curva="lineal", escala_x=100, escala_y=100,
                   anti_rebote=False, centro_int=False, recorrido="bruto", inv_x=False, inv_y=False)
        pa = procesado.Palanca()
        dedo, juego = [], []
        for ms in range(0, 1200, 3):
            s = ms / 1000
            v = 0.55 * math.sin(2 * math.pi * 0.8 * s) + 0.06 * math.sin(2 * math.pi * 11 * s)
            ox, _ = pa.procesar(v, 0.0, cfg, s)
            dedo.append(v)
            juego.append(ox)
        cy, a = y + h / 2 + 6, h / 2 - 14

        def pts(serie):
            return [(x + 8 + (w - 16) * i / (len(serie) - 1), cy - serie[i] * a) for i in range(len(serie))]
        cv.create_line(*[q for p in pts(dedo) for q in p], fill=C["txt3"], width=1.2, tags=t)
        cv.create_line(*[q for p in pts(juego) for q in p], fill=C["line2"] if gris else C["acc2"], width=2, tags=t)
        cv.circ(x + w - 150, y + 14, 4, fill=C["txt3"], tags=t)
        cv.tx(x + w - 142, y + 14, "Tu dedo", 10, C["txt3"], anchor="lm", tags=t)
        cv.circ(x + w - 82, y + 14, 4, fill=C["line2"] if gris else C["acc2"], tags=t)
        cv.tx(x + w - 74, y + 14, "El juego", 10, C["txt3"], anchor="lm", tags=t)

    def _mover_filtro(self, clave, valor, fin):
        if valor != self.cfg.get(clave):
            self.e.poner(("palancas", self.lado, clave), valor)
            self.dibujar_filtros()
        if fin:
            self.pie_dibujar()

    def poner_filtros(self):
        """El interruptor de «Filtros del stick»: SOLO en este perfil (y esta palanca). Al encenderlo, advertencia."""
        if self.bloq:
            return self.aviso_bloqueo()
        nuevo = not self.cfg.get("filtros")
        if nuevo and not avisos.advertir(self.v, "Filtros del stick", TEXTO_AVISO):
            return
        if self.v.pagina_obj is not self:              # (la pantalla se rehízo mientras estaba el aviso)
            return
        self.cambiar(("palancas", self.lado, "filtros"), nuevo, self.dibujar_filtros)
        lado = "izquierda" if self.lado == "izq" else "derecha"
        self.v.toast(f"Filtros del stick {'activados' if nuevo else 'apagados'} en el perfil «{self.e.perfil()}» "
                     f"(palanca {lado}). Los demás perfiles no cambian.")

    # ----------------------------------------------------------------- Medir mi stick
    def _pal(self, lado):
        return self.e.config()["palancas"][lado]

    def _medida(self, lado=None):
        """Resultado de lo medido ahora en esa palanca (con su «Centro inteligente») o, si no hay muestras (p. ej. tras
        reiniciar la app), la medición aplicada que guarda el perfil. None si no hay nada."""
        lado = lado or self.lado
        m = self.medidas.get(lado)
        if m:
            return procesado.medir(m, bool(self._pal(lado).get("centro_int", False)))
        return self._pal(lado).get("medida")

    def _hay_medicion(self):
        """¿Hay algo que borrar en alguna de las dos palancas de este perfil?"""
        return any(self.medidas.get(l) or self._pal(l).get("medida") is not None
                   or any(self._pal(l).get("centro") or (0.0, 0.0)) for l in LADOS_MEDIR)

    def dibujar_medir(self):
        cv = self.cv
        cv.borrar("medir")
        t = ("medir", "pag")
        x, y, w = MX, AY, AW
        c = self.cfg
        cv.rr(x, y, w, AH, 16, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(x + 20, y + 16, "Medir mi stick", 15, C["txt"], "b", tags=t)
        wn = cv.ancho_texto("Medir mi stick", 15, "b")
        midiendo = bool(getattr(self.v, "_midiendo", None))
        ci_on = self._vista_ci()["on"]
        if ci_on:                                   # (sin la etiqueta NUEVO: no cabe junto a este botón)
            wb = cv.ancho_texto("Borrar centro inteligente", 12, "sb") + 28
            cv.boton(x + w - 20 - wb, y + 11, wb, 30, "Borrar centro inteligente", "sec", 12, tags=t,
                     al_clic=self.borrar_centro_int, apagado=not self._hay_centro_int())
        else:
            cv.rr(x + 28 + wn, y + 17, 46, 18, 9, fill=C["acc_suave"], outline=C["acc_borde"], tags=t)
            cv.tx(x + 51 + wn, y + 26, "NUEVO", 9, C["acc2"], "b", "mm", tags=t)
            cv.boton(x + w - 20 - 136, y + 11, 136, 30, "Borrar medición", "sec", 12, tags=t,
                     al_clic=self.borrar_medicion, apagado=midiendo or not self._hay_medicion())
        cv.create_text(x + 20, y + 44, anchor="nw", width=w - 40, tags=t, fill=C["txt2"], font=("Segoe UI", -12),
                       text="Al soltar la palanca, el punto va al centro exacto. Elige el margen y pulsa «Aplicar»."
                       if ci_on else
                       "Deja la palanca quieta 5 segundos. La app mide su centro y cuánto tiembla, y te propone la "
                       "zona muerta más pequeña que no se mueve sola. Tú decides si la pones.")
        # círculo (aumentado: el 15 % central del recorrido)
        cv.circ(MCX, MCY, MR, fill=C["pozo"], outline=C["line2"], ancho=1.5, tags=t)
        cv.ln([(MCX - MR, MCY), (MCX + MR, MCY)], C["line"], tags=t)
        cv.ln([(MCX, MCY - MR), (MCX, MCY + MR)], C["line"], tags=t)
        dz = c["dz_in"] / 100
        cv.circ(MCX, MCY, min(MR, max(2, MR * dz / ZOOM)), fill=rgba(C["acc"], 60), outline=C["acc"], ancho=1,
                tags=t)
        m = self._medida()
        if m and not ci_on:
            rp = min(MR, MR * (m["dz"] / 100) / ZOOM)
            cv.create_oval(MCX - rp, MCY - rp, MCX + rp, MCY + rp, outline=C["aviso"], dash=(4, 3), width=1.5, tags=t)
            for px, py in (self.medidas.get(self.lado) or [])[::6]:
                cv.circ(MCX + px / ZOOM * MR, MCY - py / ZOOM * MR, 1.6, fill=C["acc2"], tags=t)
        if ci_on:
            self.dibujar_margen(t)
        cv.tx(MCX + MR + 12, MCY - MR + 4, "×%d" % round(1 / ZOOM), 10, C["txt3"], "sb", tags=t)
        y2 = MCY + MR + 18
        if ci_on:
            self.dibujar_centro_int(t, y2)
            return
        if getattr(self.v, "_midiendo", None) and self.v._midiendo[0] == self.lado:
            self._dibujar_progreso()
        elif m:
            filas = [("Centro desviado", f"X {_pct1(m['cx'])} · Y {_pct1(m['cy'])}"),
                     ("Temblor en reposo", f"{m['temblor'] * 100:.1f} %".replace(".", ",")),
                     ("Zona muerta recomendada", f"{m['dz']:.1f} %".replace(".", ","))]
            for i, (a, b) in enumerate(filas):
                cv.tx(x + 20, y2 + i * 22, a, 12, C["txt2"], tags=t)
                cv.tx(x + w - 20, y2 + i * 22, b, 12, C["valor"] if i < 2 else C["acc2"], "sb", "ra", tags=t)
            # solo mide y recomienda: la zona muerta la pone el usuario en el panel de la derecha
            cv.tx(x + 20, y2 + 3 * 22 - 4, "Ponla en «Zona muerta interior».", 11, C["txt3"], tags=t)
            cv.tx(x + w - 20, y2 + 3 * 22 - 4, f"ahora tienes {c['dz_in']:g} %".replace(".", ","), 11, C["txt3"],
                  anchor="ra", tags=t)
        else:
            cv.create_text(x + 20, y2, anchor="nw", width=w - 40, tags=t, fill=C["txt3"], font=("Segoe UI", -12),
                           text="Aún no has medido esta palanca. Suéltala y pulsa «Medir».")
        y3 = y2 + 84
        self.fila_interruptor(x + 20, y3, w - 40, "Centro inteligente", "Al soltarla, la lleva al centro (dentro del margen).",
                              False, self.poner_centro_int, tags=t, apagado=self.bloq)
        yb = y3 + 54
        cv.boton(x + 20, yb, w - 40, 38, "Medir otra vez" if m else "Medir", "sec" if m else "pri", 13, tags=t,
                 al_clic=self.empezar_medida, apagado=midiendo)

    # El interruptor «Centro inteligente» y el margen 3/6 % de esta tarjeta son una VISTA PREVIA (no tocan el perfil
    # ni encienden «Guardar»): en el círculo se ve cómo quedaría. Solo «Aplicar N %» y «Borrar centro inteligente»
    # cambian el perfil (centro_int / ci_margen de esa palanca), y lo guardan al momento.
    def _vista_ci(self, lado=None):
        lado = lado or self.lado
        vs = self.v.__dict__.setdefault("_ci_vista", {})
        clave = (self.e.perfil(), lado)
        c = self._pal(lado)
        if clave not in vs:
            vs[clave] = {"on": bool(c.get("centro_int", False)), "m": round(procesado.margen_ci(c) * 100)}
        if c.get("centro_int", False):              # aplicado: el interruptor siempre encendido
            vs[clave]["on"] = True
        return vs[clave]

    def _cfg_vivo(self):
        """Lo que usa la vista en vivo de la página: con la vista previa encendida, el centro inteligente con el
        margen elegido (aunque aún no esté aplicado)."""
        if not getattr(self, "avanzadas", False):
            return self.cfg
        v = self._vista_ci()
        if not v["on"]:
            return self.cfg
        return dict(self.cfg, centro_int=True, ci_margen=v["m"])

    def dibujar_centro_int(self, t, y2):
        """Con «Centro inteligente» encendido no hace falta medir: explicación, el interruptor y «Aplicar N %»."""
        cv = self.cv
        x, w = MX, AW
        aplicado = self._margen_aplicado()
        cv.create_text(x + 20, y2, anchor="nw", width=w - 40, tags=t, fill=C["txt3"], font=("Segoe UI", -12),
                       text=("" if aplicado else "Vista previa: aún no está aplicado. ") +
                            "Dentro del anillo morado, al soltarla va al centro. Fuera de él, o si la mueves, "
                            "no la toca.")
        y3 = y2 + 84
        self.fila_interruptor(x + 20, y3, w - 40, "Centro inteligente", "Al soltarla, la lleva al centro (dentro del "
                              "margen).", True, self.poner_centro_int, tags=t, apagado=self.bloq)
        yb = y3 + 54
        elegido = self._vista_ci()["m"]
        if aplicado:
            cv.boton(x + 20, yb, w - 40, 38, f"✓  {elegido} % aplicado", "ok", 13, tags=t,
                     al_clic=lambda: self.v.toast(f"El margen del {elegido} % ya está aplicado."))
        else:
            cv.boton(x + 20, yb, w - 40, 38, f"Aplicar {elegido} %", "pri", 13, tags=t,
                     al_clic=self.aplicar_margen, apagado=self.bloq)

    def _margen_aplicado(self):
        """¿Esta palanca tiene aplicado el centro inteligente con el margen elegido ahora?"""
        c = self.cfg
        return bool(c.get("centro_int")) and round(procesado.margen_ci(c) * 100) == self._vista_ci()["m"]

    def _hay_centro_int(self):
        """¿Hay un centro inteligente aplicado que borrar en ESTA palanca?"""
        return bool(self.cfg.get("centro_int") or self.e._guardado()["palancas"][self.lado].get("centro_int"))

    def _quitar_ci(self, lado):
        def quitar(perfil):
            perfil["palancas"][lado].update(centro_int=False, ci_aplicado=None)
        self.e.retocar_y_guardar(quitar)

    def borrar_centro_int(self):
        """«Borrar centro inteligente»: SOLO esta palanca (la otra no cambia). Quita lo aplicado y lo guarda al
        momento; el interruptor sigue encendido (vista previa) para volver a aplicar si quieres."""
        if self.bloq:
            return self.aviso_bloqueo()
        lado = self.lado
        self._quitar_ci(lado)
        self.dibujar_medir()
        self.pie_dibujar()
        nombre, otra = ("izquierda", "derecha") if lado == "izq" else ("derecha", "izquierda")
        self.v.toast(f"Centro inteligente borrado en la palanca {nombre}. La {otra} no cambia.")

    def aplicar_margen(self):
        """Guarda al momento SOLO en esta palanca: centro inteligente encendido con el margen elegido (el resto de
        cambios sin guardar siguen igual)."""
        if self.bloq:
            return self.aviso_bloqueo()
        lado, m = self.lado, self._vista_ci()["m"]

        def poner(perfil):
            perfil["palancas"][lado].update(centro_int=True, ci_margen=m, ci_aplicado=m)
        self.e.retocar_y_guardar(poner)
        self.dibujar_medir()
        self.pie_dibujar()
        nombre = "izquierda" if lado == "izq" else "derecha"
        self.v.toast(f"Centro inteligente con margen del {m} % aplicado a la palanca {nombre}.")

    def dibujar_margen(self, t):
        """Los anillos del 3 y 6 % en el círculo aumentado y, a su izquierda, «Margen» para elegir uno (es también
        la leyenda: el anillo elegido va en morado). Solo con el centro inteligente encendido."""
        cv = self.cv
        elegido = self._vista_ci()["m"]
        for m in procesado.CI_MARGENES:
            r = MR * (m / 100) / ZOOM
            if m == elegido:
                cv.create_oval(MCX - r, MCY - r, MCX + r, MCY + r, outline=C["acc2"], dash=(4, 3), width=1.5, tags=t)
            else:
                cv.create_oval(MCX - r, MCY - r, MCX + r, MCY + r, outline=C["txt3"], dash=(2, 4), width=1, tags=t)
        x0 = MX + 20
        cv.tx(x0, MCY - 52, "Margen", 11, C["txt3"], "sb", tags=t)
        for i, m in enumerate(procesado.CI_MARGENES):
            self.chip(x0, MCY - 34 + i * 36, f"{m} %", on=m == elegido, w=64, h=28, tags=t,
                      al_clic=lambda m=m: self.poner_margen(m))

    def poner_margen(self, m):
        """Solo la vista previa (no enciende «Guardar»): se guarda con «Aplicar»."""
        if self.bloq:
            return self.aviso_bloqueo()
        self._vista_ci()["m"] = m
        self.dibujar_medir()

    def _dibujar_progreso(self):
        cv = self.cv
        cv.borrar("medir_prog")
        t = ("medir_prog", "medir", "pag")
        lado, t0 = self.v._midiendo
        f = min(1.0, (time.perf_counter() - t0) / MEDIR_S)
        y2 = MCY + MR + 18
        cv.tx(MX + 20, y2, "Midiendo… no toques la palanca", 12, C["acc2"], "sb", tags=t)
        cv.rr(MX + 20, y2 + 24, AW - 40, 8, 4, fill=C["hundido"], tags=t)
        cv.rr(MX + 20, y2 + 24, max(8, (AW - 40) * f), 8, 4, fill=C["acc"], tags=t)
        cv.tx(MX + AW - 20, y2 + 42, f"{max(0, MEDIR_S * (1 - f)):.0f} s", 11, C["txt3"], anchor="ra", tags=t)

    def empezar_medida(self):
        self.v._midiendo = (self.lado, time.perf_counter())
        self.v._muestras_medir = []
        self.dibujar_medir()

    def tick_avanzadas(self, x, y):
        """Cada ~25 ms con la posición de la palanca SIN procesar."""
        md = getattr(self.v, "_midiendo", None)
        if md and md[0] == self.lado:
            if math.hypot(x, y) > MOVIDA:
                self.v._midiendo = None
                self.dibujar_medir()
                return self.v.toast("Has movido la palanca: suéltala y vuelve a pulsar «Medir».")
            self.v._muestras_medir.append((x, y))
            if time.perf_counter() - md[1] >= MEDIR_S:
                self.v._midiendo = None
                self.medidas[self.lado] = list(self.v._muestras_medir)
                self.dibujar_medir()
            else:
                self._dibujar_progreso()
        # el punto de ahora, en el círculo aumentado. Con «Centro inteligente», el punto blanco es la palanca YA
        # corregida (en el centro exacto al soltarla) y el aro gris, dónde está de verdad
        cv = self.cv
        cv.delete("medir_vivo")
        t = ("medir_vivo", "pag")

        def punto(vx, vy):
            return MCX + max(-1.0, min(1.0, vx / ZOOM)) * MR, MCY - max(-1.0, min(1.0, vy / ZOOM)) * MR
        ci = self.proc[self.lado].ci if self._vista_ci()["on"] else None
        if ci is not None:
            if ci.reposo or ci.asentando:
                cx_, cy_ = 0.0, 0.0
            else:
                cx_, cy_ = x - ci.c[0], y - ci.c[1]
            rx, ry = punto(x, y)
            cv.circ(rx, ry, 4, outline=C["txt3"], ancho=1.5, tags=t)
            x, y = cx_, cy_
        px, py = punto(x, y)
        cv.circ(px, py, 4, fill=C["blanco"], outline=C["acc"], ancho=1.5, tags=t)

    def poner_centro_int(self):
        """El interruptor: solo la vista previa (no enciende «Guardar»). Apagarlo con el centro inteligente aplicado
        también lo quita de esta palanca (guardado al momento): apagado = sin centro inteligente."""
        if self.bloq:
            return self.aviso_bloqueo()
        v = self._vista_ci()
        nuevo = not v["on"]
        if nuevo and getattr(self.v, "_midiendo", None):
            self.v._midiendo = None                    # con el centro inteligente ya no se mide
        if not nuevo and self.cfg.get("centro_int", False):
            self._quitar_ci(self.lado)
            self.pie_dibujar()
            nombre = "izquierda" if self.lado == "izq" else "derecha"
            self.v.toast(f"Centro inteligente quitado de la palanca {nombre}.")
        v["on"] = nuevo
        self.dibujar_medir()

    def borrar_medicion(self):
        """Borra las mediciones de LAS DOS palancas de ESTE perfil y lo guarda al momento (solo eso: el resto de
        cambios sin guardar siguen igual). Quita las muestras y, de perfiles de antes (cuando Medir aplicaba), lo
        aplicado y el centro medido: la zona muerta vuelve a la de antes, salvo que la cambiaras a mano después."""
        if self.bloq:
            return self.aviso_bloqueo()
        self.medidas.clear()
        self.v._midiendo = None

        def quitar(perfil):
            for lado in LADOS_MEDIR:
                c = perfil["palancas"][lado]
                a = c.get("medida")
                if a and abs(c["dz_in"] - a["dz"]) < 0.05:
                    c["dz_in"] = a["dz_antes"]
                c["medida"] = None
                c["centro"] = [0.0, 0.0]
        self.e.retocar_y_guardar(quitar)
        self._tras_aplicar()
        self.pie_dibujar()
        self.v.toast("Mediciones borradas")

    def _tras_aplicar(self):
        self.dibujar_medir()
        self.dibujar_panel()
