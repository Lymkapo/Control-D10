"""Pantalla «Prueba»: lo que de verdad recibe el juego (mando virtual) o el D10 tal cual (mando físico).

- Mando virtual: el reporte que sale al mando virtual, con todos los cambios de la app (enchufe.salida_virtual).
- Mando físico: el D10 sin cambios ni zona muerta extra (enchufe.entrada_fisica). Funciona en modo normal: es la
  única pantalla que no se bloquea.
- Sticks con X / Y a 5 decimales y test de circularidad (32 sectores). Gatillos a 5 decimales.
- B0–B16 en el orden estándar (como las webs de prueba de mandos), con nombres PS4 o Xbox.
- Vibrar 1 s y «Sin parar» (repite hasta apagarlo o salir de la pantalla).

Rendimiento: lo que se mueve (~40 veces/s) son formas de Tk que se mueven o cambian de texto; lo fijo, imágenes
en caché. Solo se toca lo que cambió.
"""
import collections
import math
import time

from PIL import ImageTk

import mando_cache
import modelos
import prueba_datos as pd
from pag_botones import _RECORTES
from pagina_base import PH, PY, X0, Y0, Pagina
from tema import C, LAT, PANEL_W, PANEL_X, mezcla

ANCHO = 360                                  # dibujo del mando (360 × 260)
MX, MY = round((LAT + PANEL_X) / 2 - ANCHO / 2) + 6, Y0 + 40
CY, CH = MY + 262, 180                       # tarjetas
SW, GW = 234, 105                            # ancho de tarjeta de stick / de gatillo
FY = CY + CH + 10                            # fila del test de circularidad
R_STICK = 60
G_ARRIBA, G_ABAJO = 43, 125                  # gatillos: borde de arriba y de abajo de la barra (desde CY)

TW, TH, TGX, TGY = 96, 32, 6, 7              # fichas B0–B16
_ESTADO = {"test": False, "circ": {"izq": pd.Circularidad(), "der": pd.Circularidad()}}   # dura mientras la app
AVISO_VIRTUAL = "Con el mando en modo normal no hay mando virtual: aquí se ve el mando físico."


def _tarjetas():
    x = 248
    out = []
    for tipo, lado, w in (("stick", "izq", SW), ("stick", "der", SW), ("gatillo", "izq", GW), ("gatillo", "der", GW)):
        out.append((tipo, lado, x, w))
        x += w + 12
    return out


class PaginaPrueba(Pagina):
    VIVAS = ("vivo", "hz")

    def __init__(self, v):
        super().__init__(v)
        self.foto = None
        self.encendidos = {}
        self.circ = _ESTADO["circ"]
        self.sin_parar = False
        self._vib_id = None
        self.hist = collections.deque(maxlen=48)
        self.t_hz = 0
        self.vista = self.e.ui().get("prueba_vista", "virtual")
        self.h = {}                          # elementos de Tk que se mueven
        self.antes = {}

    @property
    def test(self):
        return _ESTADO["test"]

    @test.setter
    def test(self, on):
        _ESTADO["test"] = on

    def redibujar(self):
        """Vuelve a dibujar la pantalla sin crear otra (no corta «Sin parar»)."""
        self.cv.borrar("pag")
        self.dibujar()
        self.cv.tag_raise("toast")

    # la Prueba no se bloquea en modo normal (allí solo se ve el mando físico)
    @property
    def bloq(self):
        return False

    @property
    def normal(self):
        """¿Este mando no está en modo virtual? También si el que juega es otro: aquí solo se enseña lo de este."""
        st = self.e.estado()
        juega = st.get("juega")
        return self.v.bloqueado or st.get("fuente") != "kbm" and juega is not None and juega != self.mando

    @property
    def fisico(self):
        return self.vista == "fisico" or self.normal

    # ================================================================================ dibujo fijo
    def dibujar(self):
        cv = self.cv
        self.h.clear()
        self.antes.clear()
        self._dibujada = self.fisico
        if self.fisico:
            self.titulo("Prueba", f"El {self.nombre} tal cual, sin los cambios de la app.")
        else:
            self.titulo("Prueba", "Lo mismo que ve el juego, con todos tus cambios.")
        cv.segmentado(668, Y0 + 6, ["Mando virtual", "Mando físico"], 1 if self.fisico else 0, 144, tags="pag",
                      al_elegir=self.elegir_vista)
        self.dibujar_mando()
        tipo = self.e.config()["tipo"]
        for tipo_t, lado, x, w in _tarjetas():
            cv.rr(x, CY, w, CH, 16, fill=C["card"], outline=C["line"], tags="pag")
            if tipo_t == "stick":
                cv.tx(x + 16, CY + 22, "Stick izquierdo" if lado == "izq" else "Stick derecho", 14, C["txt"], "b",
                      "lm", tags="pag")
                self._dibujar_stick_fijo(x, lado)
            else:
                nombre = ("L2" if lado == "izq" else "R2") if tipo == "ps4" else ("LT" if lado == "izq" else "RT")
                cv.tx(x + 16, CY + 22, nombre, 14, C["txt"], "b", "lm", tags="pag")
                self._dibujar_gatillo_fijo(x, w, lado)
        # fila del test
        cv.rr(248, FY, 210, 40, 12, fill=C["card"], outline=C["line"], tags="pag")
        cv.interruptor(262, FY + 8, self.test, tags="pag", al_clic=self.alternar_test)
        cv.tx(316, FY + 20, "Test de circularidad", 13, C["acc2"] if self.test else C["txt"], "sb", "lm", tags="pag")
        cv.zona("pag", 248, FY, 458, FY + 40, self.alternar_test)
        cv.tx(474, FY + 20, "Gira las palancas despacio, pegadas al borde", 12, C["txt2"], anchor="lm", tags="pag")
        cv.boton(962 - 92, FY, 92, 40, "Borrar", "sec", 13, tags="pag", al_clic=self.borrar_test)
        self.panel_fondo()
        self.dibujar_panel()

    def elegir_vista(self, i):
        nueva = ("virtual", "fisico")[i]
        if nueva == "virtual" and self.normal:
            self.v.toast(AVISO_VIRTUAL)
            self.cv.memoria.pop(("seg", 668, 90), None)
            self.redibujar()
            return
        self.vista = nueva
        self.e.guardar_ui(prueba_vista=nueva)
        self.redibujar()

    def dibujar_mando(self):
        cv = self.cv
        cv.borrar("mando")
        self.encendidos.clear()
        t = ("mando", "pag")
        if not mando_cache.hay_base("frente", ANCHO, modelo=self.modelo):
            cv.tx(MX + ANCHO / 2, MY + 120, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm", tags=t)
            if not getattr(self.v, "_cache_prueba", None):
                self.v._cache_prueba = mando_cache.precalentar_en_segundo_plano([ANCHO], [], self.modelo)
            self.v.root.after(700, lambda: self.v.pagina_obj is self and self.dibujar_mando())
            return
        self.foto = mando_cache.foto_tk(mando_cache.base("frente", ANCHO, modelo=self.modelo)[0])
        cv.poner(self.foto, MX, MY, tags=t)
        if cv.find_withtag("pastilla"):
            cv.tag_raise("pastilla")

    def _dibujar_stick_fijo(self, x, lado):
        cv = self.cv
        cx, cy = x + 16 + R_STICK + 2, CY + 110
        h = self.h
        if self.test:
            cv.rr(x + SW - 104, CY + 10, 90, 24, 8, fill=C["acc_suave"], outline=C["acc"], tags="pag")
            cv.tx(x + SW - 59, CY + 22, "Circularidad", 11, C["acc2"], "sb", "mm", tags="pag")
        else:
            cv.rr(x + SW - 72, CY + 10, 58, 24, 8, fill=C["card2"], outline=C["line2"], tags="pag")
            cv.tx(x + SW - 43, CY + 22, "En vivo", 11, C["txt2"], "sb", "mm", tags="pag")
        cv.circ(cx, cy, R_STICK, fill=C["pozo"], outline=C["line2"], ancho=1.2, tags="pag")
        if self.test:
            polis = []
            for s in range(pd.SECTORES):
                polis.append(cv.create_polygon(cx, cy, cx, cy, cx, cy, fill="", outline="", tags=("pag", "vivo")))
            h["sect_" + lado] = polis
            cv.create_oval(cx - R_STICK, cy - R_STICK, cx + R_STICK, cy + R_STICK, outline=C["txt3"], dash=(2, 3),
                           tags=("pag", "vivo"))
        else:
            for f in (0.33, 0.66):
                cv.circ(cx, cy, R_STICK * f, outline=C["line"], tags="pag")
            cv.ln([(cx - R_STICK, cy), (cx + R_STICK, cy)], C["line"], tags="pag")
            cv.ln([(cx, cy - R_STICK), (cx, cy + R_STICK)], C["line"], tags="pag")
        # el punto y su línea (se mueven)
        # (grosores enteros: con 1,5 o 2,5 px Windows no borra del todo el trazo al moverse y deja restos)
        h["raya_" + lado] = cv.create_line(cx, cy, cx, cy, fill=C["txt2"], width=2, tags=("pag", "vivo"))
        h["halo_" + lado] = cv.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="", outline=C["acc"], width=2,
                                           tags=("pag", "vivo"))
        h["punto_" + lado] = cv.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, fill="#ffffff", outline=C["acc"],
                                            width=3, tags=("pag", "vivo"))
        h["c_" + lado] = (cx, cy)
        vx = x + 160
        cv.tx(vx, CY + 54, "X", 11, C["txt3"], tags="pag")
        h["x_" + lado] = cv.tx(x + SW - 14, CY + 82, "0,00000", 15, C["valor"], "sb", "rm", tags=("pag", "vivo"))
        cv.tx(vx, CY + 100, "Y", 11, C["txt3"], tags="pag")
        h["y_" + lado] = cv.tx(x + SW - 14, CY + 128, "0,00000", 15, C["valor"], "sb", "rm", tags=("pag", "vivo"))
        if self.test:
            cv.tx(vx, CY + 146, "Error medio", 11, C["txt3"], tags="pag")
            h["err_" + lado] = cv.tx(vx, CY + 168, "—", 14, C["acc2"], "b", "lm", tags=("pag", "vivo"))

    def _dibujar_gatillo_fijo(self, x, w, lado):
        cv = self.cv
        cx = round(x + w / 2)               # en píxel entero: si cae en medio, el hueco y la barra se descuadran
        cv.rr(cx - 15, CY + 40, 30, 88, 9, fill=C["pozo"], outline=C["line2"], tags="pag")
        # la barra: imagen redondeada (bordes suaves) como el hueco; al 100 %, lo llena entero (3 px alrededor)
        self.h["barra_" + lado] = cv.create_image(cx - 12, CY + G_ABAJO, anchor="sw", state="hidden",
                                                  tags=("pag", "vivo"))
        self.h["gr_" + lado] = max(1.0, cv.radio(30, 88, 9) - 3)
        self.h["gx_" + lado] = cx
        self.h["g_" + lado] = cv.tx(cx, CY + 146, "0,00000", 13, C["valor"], "sb", "mm", tags=("pag", "vivo"))
        self.h["gp_" + lado] = cv.tx(cx, CY + 168, "0 %", 11, C["txt2"], anchor="mm", tags=("pag", "vivo"))

    # ----------------------------------------------------------------- panel derecho
    def dibujar_panel(self):
        cv = self.cv
        cv.borrar("panel")
        t = ("panel", "pag")
        self.h.pop("fichas", None)
        if self.fisico:
            cv.tx(X0 + 20, PY + 18, "Botones del mando", 18, C["txt"], "b", tags=t)
            cv.tx(X0 + 20, PY + 46, f"B0–B16 del {modelos.corto(self.modelo)} tal cual" +
                  (", y sus traseros (0 a 1)." if modelos.atras(self.modelo) else " (0 a 1)."), 12,
                  C["txt2"], tags=t)
        else:
            cv.tx(X0 + 20, PY + 18, "Botones del juego", 18, C["txt"], "b", tags=t)
            cv.tx(X0 + 20, PY + 46, "B0–B16, como los ve el juego (0 a 1).", 12, C["txt2"], tags=t)
        tipo = self.e.config()["tipo"]
        fichas = [(f"B{i}", pd.nombre_estandar(k, tipo), k) for i, k, _p, _x in pd.BOTONES_ESTANDAR]
        if self.fisico:
            normales = {k for _i, k, _p, _x in pd.BOTONES_ESTANDAR} | {"M"} | set(modelos.atras(self.modelo))
            fichas += [("De más", {"Touch": "Panel"}.get(k) or self.fis(k), k) for k in self.botones_m if k not in normales]
            fichas += [("Trasero" if modelos.con_vista_atras(self.modelo) else "De más", k, k) for k in modelos.atras(self.modelo)]
        self.h["fichas"] = {}
        for n, (b, nombre, k) in enumerate(fichas):
            col, fila = n % 3, n // 3
            x = X0 + 20 + col * (TW + TGX)
            y = PY + 72 + fila * (TH + TGY)
            self._ficha_fija(x, y, b, nombre, k)
        y_abajo = PY + PH - 58
        if self.fisico:
            corto = modelos.corto(self.modelo)
            texto = (f"En modo normal: así llega el {corto} a Windows." if self.normal else
                     f"Lo que manda el {corto} antes de pasar por la app.")
            self.info(X0 + 20, y_abajo - 74, PANEL_W - 40, texto, tags=t)
        else:
            self.h["hz_y"] = y_abajo - 132
            self.dibujar_hz()
            cv.tx(X0 + 20, y_abajo - 26, "Paquetes que llegan al juego · últimos 5 s", 11, C["txt3"], tags=t)
        cv.boton(X0 + 20, y_abajo, 148, 40, "Vibrar 1 s", "sec", 13, tags=t, al_clic=self.vibrar_1s)
        cv.boton(X0 + 20 + 156, y_abajo, PANEL_W - 40 - 156, 40, "Parar" if self.sin_parar else "Sin parar",
                 "acc" if self.sin_parar else "sec", 13, tags=t, al_clic=self.alternar_sin_parar)

    def _ficha_fija(self, x, y, b, nombre, k):
        cv = self.cv
        t = ("panel", "pag")
        cv.rr(x, y, TW, TH, 8, fill=C["card2"], outline=C["line"], tags=t)
        t = (*t, "suelto")                   # (lo de encima cambia al pulsar; el fondo de la ficha, no)
        luz = cv.rr(x, y, TW, TH, 8, fill=C["acc_suave"], outline=C["acc"], ancho=1.5, tags=t)
        cv.itemconfigure(luz, state="hidden")
        barra = cv.create_rectangle(x + 2, y + TH - 4, x + 2, y + TH - 2, fill=C["acc"], outline="", tags=t,
                                    state="hidden")
        cv.tx(x + 9, y + 9, b, 9, C["txt3"], anchor="lm", tags=t)
        nom = cv.tx(x + 9, y + 22, nombre, 11, C["txt2"], "sb", "lm", tags=t)
        val = cv.tx(x + TW - 9, y + TH / 2, "0,00", 12, C["txt3"], "sb", "rm", tags=t)
        self.h["fichas"][k] = (luz, barra, nom, val, x, y, None)

    # ================================================================================ en vivo
    def tick(self, ent):
        ahora = time.perf_counter()
        if self.fisico != self._dibujada:          # la Ranura pasó a este mando, o a otro: cambia lo que se enseña
            return self.redibujar()
        if not self.fisico and ahora - self.t_hz > 0.104:          # 48 barras ≈ 5 segundos
            self.t_hz = ahora
            self.hist.append(self.e.estado().get("hz") or 0)
            self.dibujar_hz()
        if self.fisico:
            est = self.e.entrada_fisica()
        else:
            est = self.e.salida_virtual()
            if est is None:
                est = {"botones": set(), "lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "lt": 0.0, "rt": 0.0}
        self.dibujar_vivo(est)

    def _cambia(self, clave, valor):
        if self.antes.get(clave) == valor:
            return False
        self.antes[clave] = valor
        return True

    def dibujar_vivo(self, est):
        cv, h = self.cv, self.h
        if not h:
            return
        botones = set(est["botones"])
        if est["lt"] > 0.12:
            botones.add("LT")
        if est["rt"] > 0.12:
            botones.add("RT")
        if self._cambia("botones", frozenset(botones)):
            self.resaltes(botones)
            self._pastilla(botones)
        for lado, x, y in (("izq", est["lx"], est["ly"]), ("der", est["rx"], est["ry"])):
            if self.test:
                self.circ[lado].anadir(x, y)
            self._stick(lado, x, y, ("L3" if lado == "izq" else "R3") in botones)
        for lado, v in (("izq", est["lt"]), ("der", est["rt"])):
            if self._cambia("g" + lado, round(v, 5)):
                alto = round((G_ABAJO - G_ARRIBA) * min(1.0, max(0.0, v)))
                if v > 0.004 and alto >= 1:
                    r, col = h["gr_" + lado], C["acc"]
                    foto = cv.foto(("barra_gatillo", alto, r, col),          # una por altura (se guardan)
                                   lambda: cv._forma_rr(24, alto, r, col, None, 1))
                    cv.itemconfigure(h["barra_" + lado], image=foto, state="normal")
                else:
                    cv.itemconfigure(h["barra_" + lado], state="hidden")
                cv.itemconfigure(h["g_" + lado], text=pd.dec(v))
                cv.itemconfigure(h["gp_" + lado], text=f"{round(v * 100)} %")
        # fichas B0–B16 (+ M1/M2)
        valores = {k: v for _i, k, v in pd.valores_estandar(est)}
        if self.fisico:
            valores.update({k: 1.0 if k in est["botones"] else 0.0 for k in self.botones_m if k not in valores})
        for k, (luz, barra, nom, val, x, y, _a) in h.get("fichas", {}).items():
            v = round(valores.get(k, 0.0), 2)
            if not self._cambia("f" + k, v):
                continue
            on = v > 0
            cv.itemconfigure(luz, state="normal" if on else "hidden")
            cv.itemconfigure(nom, fill=C["txt"] if on else C["txt2"])
            cv.itemconfigure(val, text=pd.dec(v, 2), fill=C["acc2"] if on else C["txt3"])
            analogico = k in ("LT", "RT")
            if analogico and 0 < v < 1:
                cv.coords(barra, x + 2, y + TH - 4, x + 2 + (TW - 4) * v, y + TH - 2)
                cv.itemconfigure(barra, state="normal")
            else:
                cv.itemconfigure(barra, state="hidden")
            if on:
                cv.tag_raise(nom)
                cv.tag_raise(val)

    def _stick(self, lado, x, y, pulsado):
        cv, h = self.cv, self.h
        clave = (round(x, 5), round(y, 5), pulsado)
        if not self._cambia("s" + lado, clave):
            return
        cx, cy = h["c_" + lado]
        m = math.hypot(x, y)
        tope = 1.12 if self.test else 1.0
        dx, dy = (x / m * tope, y / m * tope) if m > tope else (x, y)
        px, py = cx + dx * R_STICK, cy - dy * R_STICK
        cv.coords(h["punto_" + lado], px - 7, py - 7, px + 7, py + 7)
        cv.coords(h["halo_" + lado], px - 11, py - 11, px + 11, py + 11)
        cv.itemconfigure(h["halo_" + lado], state="normal" if pulsado else "hidden")
        cv.itemconfigure(h["punto_" + lado], fill=C["acc"] if pulsado else "#ffffff")
        cv.coords(h["raya_" + lado], cx, cy, px, py)
        cv.itemconfigure(h["x_" + lado], text=pd.dec(x))
        cv.itemconfigure(h["y_" + lado], text=pd.dec(y))
        if self.test:
            self._sectores(lado)

    def _sectores(self, lado):
        cv, h = self.cv, self.h
        c = self.circ[lado]
        firma = tuple(round(m, 3) for m in c.maximo)
        if not self._cambia("sec" + lado, firma):
            return
        cx, cy = h["c_" + lado]
        paso = 2 * math.pi / pd.SECTORES
        borde = C["valor"] if C["tema"] == "plano" else C["acc"]
        colores = {"borde": borde, "corto": "#f59e0b", "pasa": C["mal"]}
        for s, poli in enumerate(h["sect_" + lado]):
            m = c.maximo[s]
            col = pd.Circularidad.color(m)
            if col is None:
                cv.itemconfigure(poli, fill="")
                continue
            r = R_STICK * min(m, 1.15)
            pts = [cx, cy]
            for k in range(4):
                a = (s + k / 3) * paso
                pts += [cx + math.cos(a) * r, cy - math.sin(a) * r]
            cv.coords(poli, *pts)
            cv.itemconfigure(poli, fill=mezcla(colores[col], C["pozo"], 0.45))
        err = c.error_medio()
        cv.itemconfigure(h["err_" + lado], text="—" if err is None else pd.dec(err, 2) + " %")

    def _pastilla(self, botones):
        cv = self.cv
        cv.delete("pastilla")
        if not botones:
            return
        t = ("pastilla", "pag", "vivo")
        tipo = self.e.config()["tipo"]
        if self.fisico:
            txt = " + ".join(self.fis(k) for k in self.botones_m if k in botones)
        else:
            txt = " + ".join(pd.nombre_estandar(k, tipo) for _i, k, _p, _x in pd.BOTONES_ESTANDAR if k in botones)
        w = cv.ancho_texto(txt, 13, "sb") + 32
        cx = MX + ANCHO / 2
        y = MY + 228
        cv.rr(cx - w / 2, y, w, 30, 10, fill=C["acc_suave"], outline=C["acc"], tags=t)
        cv.tx(cx, y + 15, txt, 13, C["txt"], "sb", "mm", tags=t)

    def resaltes(self, pulsados):
        quiero = set(pulsados) & set(modelos.frente(self.modelo))
        for k in list(self.encendidos):
            if k not in quiero:
                self.cv.delete(self.encendidos.pop(k))
        for k in sorted(quiero - set(self.encendidos)):
            clave = (self.modelo, "frente", ANCHO, k)
            if clave not in _RECORTES:
                r = mando_cache.resalte("frente", ANCHO, k, crear=False, modelo=self.modelo)
                if not r:
                    continue
                _RECORTES[clave] = (ImageTk.PhotoImage(r[0]), r[1])
            foto, (ox, oy) = _RECORTES[clave]
            self.encendidos[k] = self.cv.poner(foto, MX + ox, MY + oy, tags=("mando", "pag", "suelto"))
        self.cv.tag_raise("pastilla")

    def dibujar_hz(self):
        cv = self.cv
        cv.delete("hz")
        if self.fisico or "hz_y" not in self.h:
            return
        t = ("hz", "pag")
        y0 = self.h["hz_y"]
        hz = self.hist[-1] if self.hist else 0
        cv.tx(X0 + 20, y0 + 18, f"{hz} Hz" if hz else "—", 26, C["txt"], "b", "lm", tags=t)
        cv.tx(X0 + PANEL_W - 20, y0 + 18, f"{1000 / hz:.2f} ms de media".replace(".", ",") if hz else "Sin datos",
              12, C["txt2"], anchor="rm", tags=t)
        tope = max(self.hist) if self.hist else 1
        n = len(self.hist)
        base = y0 + 78
        for i, v in enumerate(self.hist if hz else ()):
            alto = 4 + 22 * (v / tope if tope else 0)
            x = X0 + 20 + (48 - n + i) * 6.35
            cv.create_rectangle(x, base - alto, x + 4, base, outline="",
                                fill=C["acc"] if i >= n - 8 else mezcla(C["acc"], C["panel"], 0.55), tags=t)

    # ================================================================================ acciones
    def alternar_test(self):
        self.test = not self.test
        self.redibujar()

    def borrar_test(self):
        for c in self.circ.values():
            c.borrar()
        if self.test:
            self.redibujar()

    def _sin_mando(self):
        return self.e.estado()["conexion"] == "sin_mando"

    def vibrar_1s(self):
        if self._sin_mando():
            return self.v.toast("No hay ningún mando conectado.")
        self.e.vibrar(1.0, 1.0, 1.0)
        self.v.toast("Vibrando 1 segundo…")

    def alternar_sin_parar(self):
        if not self.sin_parar and self._sin_mando():
            return self.v.toast("No hay ningún mando conectado.")
        self.sin_parar = not self.sin_parar
        if self.sin_parar:
            self._vibrar_otra()
        else:
            self._parar_vib()
        self.dibujar_panel()

    def _vibrar_otra(self):
        if not self.sin_parar or self.v.pagina_obj is not self:
            return
        self.e.vibrar(1.0, 1.0, 1.2)
        self._vib_id = self.v.root.after(1000, self._vibrar_otra)

    def _parar_vib(self):
        self.sin_parar = False
        if self._vib_id:
            self.v.root.after_cancel(self._vib_id)
            self._vib_id = None
        self.e.vibrar(0.0, 0.0, 0.0)

    def salir(self):
        if self.sin_parar:
            self._parar_vib()
