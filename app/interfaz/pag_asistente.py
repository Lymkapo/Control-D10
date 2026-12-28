"""Pantalla «Conocer tu mando»: el asistente de los mandos genéricos. No está en el menú: se abre al
añadir un mando que no se conoce, desde su tarjeta (clic derecho) o desde Botones. La lógica es asistente.py.
"""
import time

import asistente
import avisos
import mando_cache
from asistente import CORTOS, DE_MAS, PALANCAS, PIEZAS
from pag_botones import etq_dibujo
from pagina_base import PH, PY, X0, Y0, Pagina
from tema import C, F, PANEL_W, mezcla

ANCHO, MX, MY = 430, 395, 210
TITULOS = {"LT": "Gatillo izquierdo (LT)", "RT": "Gatillo derecho (RT)", "LX": "Stick izquierdo", "LY": "Stick izquierdo",
           "RX": "Stick derecho", "RY": "Stick derecho"}
AROS = {"L3": 27, "R3": 27, "Stick izquierdo": 33, "Stick derecho": 33, "Cruceta": 34}


class PaginaAsistente(Pagina):
    intervalo = 25
    ocupada = True                                      # sin trabajos de fondo mientras se pulsa

    def __init__(self, v):
        super().__init__(v)
        self.i = self.mando
        self.dec = None
        self.a = None
        self.globo = None                               # clave del mapa que se está arreglando a mano
        self._clave = self._fila_sel = None
        self._oido = None

    # ---------------------------------------------------------------- datos
    def _leer(self):
        """(crudo o None). Al llegar los primeros datos nace el asistente con lo que ya se sabía."""
        dec, crudo = self.e.crudo()
        if dec and self.a is None:
            self.dec, self.a = dec, asistente.Asistente(dec, self.e.mapa())
        return crudo

    def guardar_mapa(self):
        if self.a:
            self.e.poner_mapa(self.i, dict(self.a.mapa))

    # ---------------------------------------------------------------- dibujo fijo
    def dibujar(self):
        self.dibujar_mando()
        self.panel_fondo()
        self._clave = None
        self.pintar(self._leer())

    def dibujar_mando(self):
        cv, t = self.cv, ("pag",)
        if not mando_cache.hay_base("frente", ANCHO, modelo="generico"):
            cv.tx(MX + ANCHO / 2, MY + 130, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm", tags=t)
            self.v.root.after(600, lambda: self.v.pagina_obj is self and self.v.dibujar_pagina())
            self.an = None
            return
        im, self.an = mando_cache.base("frente", ANCHO, modelo="generico")
        cv.poner(mando_cache.foto_tk(im), MX, MY, tags=t)
        for i, (nombre, claves, _) in enumerate(PIEZAS):
            x, y = self.sitio(i)
            r = AROS.get(nombre, 17)
            if i != DE_MAS and nombre not in ("L3", "R3"):
                cv.zona(t, x - r, y - r, x + r, y + r, lambda i=i: self.tocar(i))

    def sitio(self, i):
        nombre, claves, _ = PIEZAS[i]
        k = {"Stick izquierdo": "L3", "Stick derecho": "R3", "Cruceta": "Cruceta", "Botones de más": "M1"}.get(nombre, claves[0])
        x, y = self.an[k] if self.an else (0, 0)
        return MX + x, MY + y

    # ---------------------------------------------------------------- lo que cambia
    def tick(self, ent):
        self.pintar(self._leer())

    def pintar(self, crudo):
        a = self.a
        t = time.monotonic()
        if a is None:
            paso, pulsadas = None, []
        elif self.globo:
            paso, pulsadas = a.meter(crudo, t) if a.terminado else None, []
            self._escuchar(crudo, t)
        else:
            antes = a.hechas()
            paso = a.meter(crudo, t)
            if a.hechas() != antes:
                self.guardar_mapa()                     # lo hecho no se pierde (desconexión, salir…)
            pulsadas = a.pulsadas(crudo) if crudo and a.terminado else []
        clave = (crudo is not None, a and a.terminado, a and tuple(sorted((k, str(v)) for k, v in a.mapa.items())), a and tuple(a.fallidas),
                 paso and (paso.pieza, paso.clave, paso.estado, paso.texto), tuple(pulsadas), self.globo, C["nombre"], C["tema"])
        if clave == self._clave:
            return
        self._clave = clave
        self.cv.borrar("asis")
        self.dibujar_centro(paso, pulsadas, crudo)
        if a:
            self.dibujar_resumen(pulsadas) if a.terminado else self.dibujar_lista(paso)
        if self.globo:
            self.dibujar_globo()

    def aro(self, x, y, r, color, ancho=2.4, relleno=None, tags=("asis", "pag")):
        self.cv.circ(x, y, r, fill=relleno, outline=color, ancho=ancho, tags=tags)

    def dibujar_centro(self, paso, pulsadas, crudo):
        cv, a, t = self.cv, self.a, ("asis", "pag")
        n = len(PIEZAS)
        if a is None:
            sub = "Conecta el mando para empezar."
        elif not a.terminado:
            sub = f"Pulsa en tu mando lo que te pide la app. {a.hechas()} de {n} hechos."
        else:
            f, no = len(a.faltan()), sum(e == "no" for _, _, e in a.resumen())
            if f:
                sub = ("Terminado. Una pieza no se detectó: tócala en el dibujo para arreglarla a mano." if f == 1 else
                       f"Terminado. {f} piezas no se detectaron: tócalas en el dibujo para arreglarlas a mano.")
            else:
                sub = f"Terminado: {n - no} piezas" + (f", {no} que tu mando no tiene" if no else "") + ". Ya puedes guardar."
        cv.tx(250, Y0 - 4, "Conocer tu mando", 26, C["txt"], "b", tags=t)
        cv.tx(250, Y0 + 32, sub, 13, C["txt2"], tags=t)
        vivas = {i for *_, i in pulsadas}
        if a and self.an:
            for i, (nombre, claves, _) in enumerate(PIEZAS):
                x, y = self.sitio(i)
                r = AROS.get(nombre, 17)
                if i == DE_MAS:
                    for k in claves:
                        if a.mapa.get(k):
                            self.aro(MX + self.an[k][0], MY + self.an[k][1], 11, C["ok"])
                elif i in vivas or self.globo in claves or (not a.terminado and paso and i == paso.pieza):
                    self.aro(x, y, r + 6, mezcla(C["acc"], C["bg"], 0.4), 1.5)
                    self.aro(x, y, r, C["acc2"], 2.4, (*[int(C["acc"].lstrip("#")[j:j + 2], 16) for j in (0, 2, 4)], 90))
                    continue
                elif a.sabida(i) and a.tiene(i) and nombre not in ("L3", "R3"):
                    self.aro(x, y, r, C["ok"])
                elif i in a.fallidas or a.terminado and not a.sabida(i):
                    self.aro(x, y, r, C["aviso"], 2.4, (*[int(C["aviso"].lstrip("#")[j:j + 2], 16) for j in (0, 2, 4)], 45))
                    cv.tx(x, y - r - 11, "?", 15, C["aviso"], "b", "mm", tags=t)
            if not a.terminado and paso and paso.clave in PALANCAS and paso.estado != "detectado":
                x, y = self.sitio(paso.pieza)            # flecha: hacia dónde hay que moverlo
                dx, dy = (30, 0) if paso.clave[1] == "X" else (0, 30)
                cv.create_line(x, y, x + dx, y + dy, fill="#ffffff", width=3, arrow="last", tags=t)
        # qué está pasando
        if crudo is None:
            txt, col = "Mando desconectado. Lo hecho está guardado: conéctalo y sigue por donde iba.", C["mal"]
        elif a.terminado:
            txt, col = (f"Pulsado: {pulsadas[0][0]}  ({pulsadas[0][1]})", C["ok"]) if pulsadas else ("Pulsa cualquier botón para comprobar.", C["txt3"])
        else:
            txt, col = paso.texto if paso else "", {"detectado": C["ok"]}.get(paso and paso.estado, C["aviso"])
        w = max(360, cv.ancho_texto(txt, 13) + 60)
        x0 = 610 - w / 2
        cv.rr(x0, 530, w, 44, 12, fill=C["card2"], outline=C["line"], tags=t)
        cv.brillo(x0 + 16, 547, 10, 10, 5, col, 120, 4, tags=t)
        cv.circ(x0 + 21, 552, 5, fill=col, tags=t)
        cv.tx(x0 + 38, 552, txt, 13, C["txt2"], anchor="lm", tags=t)
        if a is None or not a.terminado:
            fin = cv.ancho_texto("Salir y guardar", 13, "sb")
            x = 610 - (90 + 12 + 78 + 24 + fin) / 2
            cv.boton(x, 592, 90, 40, "← Atrás", "sec", 13, tags=t, apagado=not a or a.paso == 0, al_clic=lambda: self.hacer(self.a.atras))
            cv.boton(x + 102, 592, 78, 40, "Saltar", "sec", 13, tags=t, apagado=not a, al_clic=lambda: self.hacer(self.a.saltar))
            xe = x + 204
            entrar, salir = cv.capa_hover(xe - 10, 595, fin + 20, 34, 10, (128, 128, 128), 40, t)
            cv.tx(xe, 612, "Salir y guardar", 13, C["txt2"], "sb", "lm", tags=t)
            cv.zona(t, xe - 10, 595, xe + fin + 10, 629, self.salir_y_guardar, entrar, salir)

    def dibujar_lista(self, paso):
        """B1 · «Lo que falta»."""
        cv, a, t = self.cv, self.a, ("asis", "pag")
        cv.tx(X0 + 20, PY + 18, "Lo que falta", 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, PY + 46, "Puedes tocar uno para repetirlo.", 12, C["txt3"], tags=t)
        for i, (nombre, claves, _) in enumerate(PIEZAS):
            y = PY + 84 + i * 27.5
            ahora = i == a.paso
            if ahora:
                cv.rr(X0 + 20, y - 13, PANEL_W - 40, 26, 8, fill=C["acc_suave"], outline=C["acc"], tags=t)
            if a.sabida(i):
                m, col = ("✓", C["ok"]) if a.tiene(i) else ("—", C["txt3"])
            elif i in a.fallidas:
                m, col = "?", C["aviso"]
            else:
                m, col = ("●", C["acc"]) if ahora else ("", C["line2"])
            cv.circ(X0 + 38, y, 9, outline=col, ancho=1.5, tags=t)
            if m:
                cv.tx(X0 + 38, y, m, 10, col, "b", "mm", tags=t)
            cv.tx(X0 + 58, y, nombre, 13, C["txt"] if ahora or a.sabida(i) and a.tiene(i) else C["txt3"], anchor="lm", tags=t)
            if a.sabida(i) and not a.tiene(i) or i in a.fallidas:
                cv.tx(X0 + PANEL_W - 28, y, "sin detectar" if i in a.fallidas else "no tiene", 12,
                      C["aviso"] if i in a.fallidas else C["txt3"], anchor="rm", tags=t)
            cv.zona(t, X0 + 20, y - 13, X0 + PANEL_W - 20, y + 13, lambda i=i: self.hacer(lambda: self.a.ir(i)))

    def dibujar_resumen(self, pulsadas):
        """B2 y B4 · «Casi listo» / «¡Listo!»."""
        cv, a, t = self.cv, self.a, ("asis", "pag")
        falta = len(a.faltan())
        cv.tx(X0 + 20, PY + 18, "Casi listo" if falta else "¡Listo!", 18, C["txt"], "b", tags=t)
        cv.create_text(X0 + 20, PY + 46, anchor="nw", width=PANEL_W - 40, font=F(12), fill=C["txt3"], tags=t,
                       text="Toca en el dibujo lo que salga en ámbar y dinos qué es. Pulsa cualquier botón para comprobar." if falta else
                       "Todo asignado. Pulsa cualquier botón para comprobarlo.")
        y0 = PY + (100 if falta else 82)
        vivas = {i for *_, i in pulsadas}
        for i, (nombre, que, est) in enumerate(a.resumen()):
            y = y0 + i * 25.5
            if i in vivas or self.globo in PIEZAS[i][1]:
                cv.rr(X0 + 14, y - 12, PANEL_W - 28, 24, 6, fill=C["acc_suave"], outline=C["acc"], tags=t)
            elif est == "falta":
                cv.rr(X0 + 14, y - 12, PANEL_W - 28, 24, 6, fill=mezcla(C["aviso"], C["panel"], 0.82), tags=t)
            else:
                cv.ln([(X0 + 20, y + 12.5), (X0 + PANEL_W - 20, y + 12.5)], C["line"], tags=t)
            cv.tx(X0 + 20, y, nombre, 13, C["txt"], anchor="lm", tags=t)
            cv.tx(X0 + PANEL_W - 20, y, avisos._corto(cv, que, 190), 13, {"falta": C["aviso"], "no": C["txt3"]}.get(est, C["txt2"]), anchor="rm", tags=t)
            cv.zona(t, X0 + 14, y - 12, X0 + PANEL_W - 14, y + 12, lambda i=i: self.tocar(i))
        y = PY + PH - 56
        cv.boton(X0 + 20, y, 146, 40, "Repetir todo", "sec", 13, tags=t, al_clic=self.repetir)
        cv.boton(X0 + 178, y, 146, 40, f"Guardar · falta {falta}" if falta else "Guardar", "sec" if falta else "acc", 13, tags=t, apagado=bool(falta),
                 al_clic=(lambda: self.v.toast("Toca en el dibujo lo que sale en ámbar.")) if falta else self.salir_y_guardar)

    # ---------------------------------------------------------------- B3 · arreglar una pieza a mano
    def tocar(self, i):
        """Clic en una pieza del dibujo o del resumen."""
        if self.a is None:
            return
        if not self.a.terminado:
            return self.hacer(lambda: self.a.ir(i))
        if i == DE_MAS:
            return self.hacer(lambda: self.a.ir(i))
        claves = PIEZAS[i][1]
        self.globo = next((k for k in claves if k not in self.a.mapa), claves[0])
        self._oido = None
        self._clave = None

    def _escuchar(self, crudo, t):
        """Con el globo abierto: lo que se pulse es esa pieza."""
        if crudo is None:
            return
        if self._oido is None:
            otro = asistente.Asistente(self.dec, {k: o for k, o in self.a.mapa.items() if k != self.globo})
            i = next(i for i, p in enumerate(PIEZAS) if self.globo in p[1])
            otro.reposo, otro.solos, otro._fijos = dict(self.a.reposo or {}), set(self.a.solos), set(getattr(self.a, "_fijos", ()))
            for k in PIEZAS[i][1]:
                otro.mapa.pop(k, None)
            otro._nuevo_paso(i)
            self._oido = otro, i
        otro, i = self._oido
        p = otro.meter(crudo, t)
        self._texto_globo = p.texto if p.estado == "repetido" else ""
        if otro.sabida(i):
            for k in PIEZAS[i][1]:
                self.a.mapa[k] = otro.mapa.get(k)
            self.a.fallidas.discard(i)
            self.cerrar_globo()
        else:
            self._clave = self._clave if not self._texto_globo else None
            self.globo = p.clave or self.globo

    def poner(self, origen):
        self.a.poner(self.globo, origen)
        self.cerrar_globo()

    def cerrar_globo(self):
        self.globo = self._oido = None
        self.guardar_mapa()
        self._clave = None

    def dibujar_globo(self):
        cv, t = self.cv, ("asis", "globo", "pag")
        k = self.globo
        i = next(i for i, p in enumerate(PIEZAS) if k in p[1])
        ops = self.a.opciones(k)[:6] + [("Mi mando no lo tiene", None)]
        w, h = 300, 128 + 32 * len(ops)
        x, y = self.sitio(i)
        gx = 250 if x > 610 - 60 and x < 610 + 60 or x < 610 else 660
        gy = min(max(Y0 + 70, y + 34), 660 - h)
        cv.rr(gx, gy, w, h, 16, fill=C["panel"], outline=C["acc"], ancho=1.5, tags=t)
        cv.zona(t, gx, gy, gx + w, gy + h, lambda: None)
        cv.tx(gx + 18, gy + 14, TITULOS.get(k) or self.tit(k), 15, C["txt"], "b", tags=t)
        frase = next(f for c, f in PIEZAS[i][2] if c == k)
        frase = (f"{frase[0].upper()}{frase[1:]}…" if len(PIEZAS[i][1]) > 1 else
                 "Apriétalo ahora en tu mando…" if k in ("LT", "RT") else "Púlsalo ahora en tu mando…")
        cv.tx(gx + 18, gy + 38, avisos._corto(cv, frase, w - 30, 12), 12, C["txt3"], tags=t)
        cv.rr(gx + 18, gy + 60, w - 36, 34, 10, fill=C["card2"], outline=C["line"], tags=t)
        cv.circ(gx + 34, gy + 77, 4.5, fill=C["aviso"], tags=t)
        cv.tx(gx + 48, gy + 77, avisos._corto(cv, getattr(self, "_texto_globo", "") or "Escuchando el mando…", w - 80, 12), 12, C["txt3"], anchor="lm", tags=t)
        cv.tx(gx + 18, gy + 102, "…o elige qué es:", 12, C["txt3"], tags=t)
        for j, (texto, origen) in enumerate(ops):
            yy = gy + 122 + j * 32
            entrar, salir = cv.capa_hover(gx + 12, yy, w - 24, 30, 9, C["acc"], 70, t)
            cv.tx(gx + 28, yy + 15, texto, 13, C["txt"], anchor="lm", tags=t)
            if origen:
                cv.tx(gx + w - 24, yy + 15, "sin usar", 12, C["txt3"], anchor="rm", tags=t)
            cv.zona(t, gx + 12, yy, gx + w - 12, yy + 30, lambda o=origen: self.poner(o), entrar, salir)
        # la X de cerrar
        xx = gx + w - 24
        cv.ln([(xx - 5, gy + 19), (xx + 5, gy + 29)], C["txt2"], 1.6, tags=t)
        cv.ln([(xx + 5, gy + 19), (xx - 5, gy + 29)], C["txt2"], 1.6, tags=t)
        cv.zona(t, xx - 12, gy + 12, xx + 12, gy + 36, self.cerrar_globo)

    # ---------------------------------------------------------------- acciones
    def hacer(self, f):
        if self.a:
            f()
            self.guardar_mapa()
            self._clave = None

    def repetir(self):
        if avisos.confirmar(self.v, "Repetir todo", "¿Empezar otra vez desde el principio?\n\nSe olvida lo que has dicho hasta ahora."):
            self.hacer(self.a.repetir)

    def salir_y_guardar(self):
        self.guardar_mapa()
        falta = len(self.a.faltan()) if self.a else 0
        self.v.ir_a("botones")
        self.v.toast("Guardado. Tu mando ya funciona como uno normal." if self.a and not falta else
                     "Guardado lo hecho. Sigue cuando quieras: clic derecho en su tarjeta.")

    def salir(self):
        self.guardar_mapa()


assert CORTOS and etq_dibujo
