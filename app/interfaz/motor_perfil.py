"""Motor del perfil nuevo: lo que el D10 hace (botones, palancas, gatillos) → lo que recibe el juego.

Lógica pura (sin Windows): se prueba en seco con entradas inventadas. La usa puente_nuevo.py ~1000 veces por segundo.
Usa el modelo de perfil de datos.py y el procesado de palancas y gatillos de procesado.py (lo mismo que enseña
la interfaz en sus vistas previas).

Entrada de procesar(): botones físicos pulsados (los de la ficha del mando, con LT/RT digitales aparte), palancas
-1..1 (y hacia arriba), gatillos 0..1 y el momento (segundos).
Salida (Salida): botones del mando virtual (claves de datos.SALIDAS_MANDO y «Panel»), gatillos 0..1, palancas -1..1,
«destinos» de teclado/ratón que hay que mantener pulsados («sc:XX», «raton:izq», «rueda:arriba»…) y velocidad del
ratón (vx, vy en -1..1) para las palancas que hacen de ratón.

Si el perfil no cambia nada (todo de fábrica), `identidad` es True y el puente copia el mando tal cual (latencia mínima).
"""
import collections
import math

import datos
import procesado

# Botón del ratón (nombres de datos.RATON) → destino de salida
RATON_DESTINO = {"Clic izquierdo": "raton:izq", "Clic derecho": "raton:der", "Clic central": "raton:centro",
                 "Rueda arriba": "rueda:arriba", "Rueda abajo": "rueda:abajo", "Atrás": "raton:x1",
                 "Adelante": "raton:x2"}
WASD = {"W": "sc:11", "A": "sc:1E", "S": "sc:1F", "D": "sc:20", "Shift": "sc:2A"}
UMBRAL_GATILLO = 0.12            # gatillo cambiado de función: cuenta como pulsado a partir de aquí
PULSO = 0.08                     # toque corto (pulsación normal tras dudar, «al soltar»)
VENTANA_DOBLE = 0.25             # 2.ª pulsación antes de esto = doble
ESPERA_COMBO = 0.04              # un botón que forma parte de un combo espera esto por si llega el resto del combo
CAMBIO_PASOS = {"LB": -1, "RB": 1}   # cambiar de perfil con el mando: mantener el botón elegido + LB / RB


class Salida:
    __slots__ = ("botones", "lt", "rt", "lx", "ly", "rx", "ry", "destinos", "raton")

    def __init__(self):
        self.botones = set()
        self.lt = self.rt = 0.0
        self.lx = self.ly = self.rx = self.ry = 0.0
        self.destinos = set()
        self.raton = (0.0, 0.0)


def _palanca_identidad(c):
    return (c.get("dz_in", 5) == 0 and c.get("dz_out", 96) >= 100 and c.get("antimuerta", 0) == 0
            and c.get("sens", 100) == 100 and c.get("curva", "lineal") == "lineal" and not c.get("antitemblor")
            and not c.get("inv_x") and not c.get("inv_y") and c.get("recorrido") == "bruto"
            and c.get("modo", "palanca") == "palanca" and not c.get("filtros") and not c.get("centro_int", False)
            and c.get("escala_x", 100) == 100 and c.get("escala_y", 100) == 100 and not c.get("anti_rebote")
            and not c.get("borde") and not c.get("rotacion", 0))


def _gatillo_identidad(c):
    return (c.get("inicio", 0) == 0 and c.get("maximo", 100) >= 100 and c.get("antimuerta", 0) == 0
            and c.get("curva", "lineal") == "lineal" and c.get("disparo", "normal") == "normal"
            and not c.get("como_boton") and not c.get("dos_etapas"))


def _simple(c):
    """Botón que solo manda botones del mando, sin turbo, «mantener» ni otras formas de pulsarlo: va por tabla."""
    return (c.get("tipo", "mando") == "mando" and not c.get("turbo") and not c.get("mantener")
            and not datos.tiene_gestos(c))


class Plan:
    """El perfil «compilado» para ir rápido: tablas por capa y lo que necesita estado (turbo, mantener, macros…)."""

    def __init__(self, perfil, modelo, letras="sitio"):
        p = datos.completar(perfil, modelo)
        self.perfil = p
        sh = p["shift"]
        self.shift = sh if sh.get("activa") else None
        principal = dict(p["botones"])
        self.mov = p.get("movimiento")         # giroscopio y panel táctil: los usa puente_hid
        self.tac = p.get("tactil")
        if self.tac and self.tac["modo"] == "zonas":      # cada zona del panel es un botón más: «Z1»…
            principal.update({f"Z{i + 1}": a for i, a in enumerate(self.tac["acciones"][:self.tac["zonas"]])})
        capas = {"principal": principal}
        if self.shift:
            capas["shift"] = {k: sh["botones"].get(k) or principal[k] for k in principal}
        if letras == "letra":              # Switch Pro, «Como Switch Pro» (es de la tarjeta, no del perfil)
            capas = {n: {k: datos.con_letras(k, c) for k, c in b.items()} for n, b in capas.items()}
            principal = capas["principal"]
        self.capas = {}
        self.analogicos = {}
        for nombre, botones in capas.items():
            simples, complejos = {}, {}
            self.analogicos[nombre] = {k for k in ("LT", "RT") if self._gatillo_analogico(botones[k], k)}
            for k, c in botones.items():
                if self.shift and k == self.shift["boton"]:
                    continue                       # el botón Shift no manda nada mientras la capa está activa
                if k in ("LT", "RT") and self._gatillo_analogico(c, k):
                    continue                       # el gatillo va por su camino analógico (procesado.Gatillo)
                if _simple(c):
                    if c.get("valor"):
                        simples[k] = tuple(c["valor"])
                else:
                    complejos[k] = c
            self.capas[nombre] = (simples, complejos)
        self.macros = {m["nombre"]: _Macro(m) for m in p["macros"]}
        self.palancas = p["palancas"]
        self.gatillos = p["gatillos"]
        self.pal_id = {k: _palanca_identidad(c) for k, c in self.palancas.items()}
        self.gat_id = {k: _gatillo_identidad(c) for k, c in self.gatillos.items()}
        # ¿hace falta MI_02? (traseros por separado o L3/R3 de verdad)
        fab = all(datos.es_de_fabrica(k, principal[k], modelo) for k in ("L3", "R3", "M1", "M2") if k in principal)
        self.necesita_mi02 = not fab or bool(self.shift) or bool(p["como_teclado"].get("activo"))
        self.cambiar_pal = bool(p.get("cambiar_palancas"))
        self.cruceta = p["cruceta"] if p["cruceta"].get("cuatro") else None
        # combos válidos, los de más botones primero (si comparten botones, gana el más grande)
        self.combos = sorted(((i, frozenset(c["botones"]), c) for i, c in enumerate(p["combos"])
                              if datos.combo_valido(c)), key=lambda t: -len(t[1]))
        self.en_combo = frozenset().union(*(b for _, b, _ in self.combos)) if self.combos else frozenset()
        self.quieto = (not self.mov or self.mov["modo"] in ("apagado", "juego")) and (not self.tac or self.tac["modo"] in ("clic", "juego"))
        self.identidad = (self.quieto and all(datos.es_de_fabrica(k, c, modelo) for k, c in principal.items())
                          and not self.shift
                          and all(self.pal_id.values()) and all(self.gat_id.values())
                          and not p["como_teclado"].get("activo") and not self.cambiar_pal
                          and not self.cruceta and not self.combos)
        self.vibracion = p["vibracion"]

    @staticmethod
    def _gatillo_analogico(c, k):
        return c.get("tipo", "mando") == "mando" and list(c.get("valor") or []) == [k] and not c.get("turbo") \
            and not c.get("mantener") and not datos.tiene_gestos(c)


class _Macro:
    def __init__(self, m):
        self.nombre = m["nombre"]
        self.modo = m.get("modo", "una")
        self.repetir = max(0.05, m.get("repetir", 500) / 1000)
        self.parar_al_soltar = bool(m.get("parar_al_soltar", True))
        self.tramos = []                   # (inicio, fin, botón) en segundos desde el principio
        t = 0.0
        for paso in m.get("pasos", []):
            pul, esp = max(0, paso.get("pulsado", 100)) / 1000, max(0, paso.get("espera", 50)) / 1000
            if paso.get("boton") in datos.SALIDAS_MANDO:
                self.tramos.append((t, t + pul, paso["boton"]))
            t += pul + esp
        self.dura = max(t, 0.001)

    def botones_en(self, tau):
        return {b for t0, t1, b in self.tramos if t0 <= tau < t1}


class Transformador:
    """Guarda el estado (turbo, mantener, macros en marcha, antitemblor, disparo adaptativo, capa Shift)."""

    def __init__(self, perfil, modelo, letras="sitio"):
        self.modelo = modelo               # de qué mando es el perfil (qué botones tiene): no cambia
        self.letras = letras               # Switch Pro: «sitio» (como un Xbox) o «letra» (la impresa)
        self.plan = Plan(perfil, modelo, letras)
        self.palancas = {"izq": procesado.Palanca(), "der": procesado.Palanca()}
        self.gatillos = {"izq": procesado.Gatillo(), "der": procesado.Gatillo()}
        self.antes = set()                 # botones físicos del paquete anterior
        self.fijos = set()                 # «pulsar para mantener»: botones enganchados
        self.t_on = {}                     # turbo: cuándo empezó a estar activo cada botón
        self.shift_on = False
        self.en_marcha = {}                # macro → [inicio, botón que la lanzó, en bucle]
        self.gestos = {}                   # pulsación doble / larga / al soltar: estado por botón
        self.antes_n = set()               # botones cuya acción normal estaba activa en el paquete anterior
        self.antes_fis = set()             # botones físicos de verdad del paquete anterior (antes de combos…)
        # cambiar de perfil con el mando (lo pone el enchufe: es de cada mando, no del perfil)
        self.cambio = None
        self.eventos = collections.deque(maxlen=16)   # -1 / +1 (perfil anterior / siguiente): los lee la interfaz
        self._cp = {"abajo": False, "usado": False, "pulso": 0.0, "comidos": set()}
        self._cruz_t = {}                  # cruceta en 4 direcciones: cuándo se pulsó cada dirección
        self._cmb_t = {}                   # combos: botón pulsado que aún espera (momento en que se pulsó)
        self._cmb_libres = set()           # ya no esperan: hacen lo suyo hasta soltarlos
        self._cmb_comidos = set()          # los usó un combo: no hacen lo suyo hasta soltarlos
        self._cmb_toque = {}               # soltado mientras esperaba: un toque corto de lo suyo
        self._cmb_on = set()               # combos activos (índice)
        self._cmb_antes = set()

    @property
    def directo(self):
        """El puente puede copiar el mando tal cual (sin procesar nada)."""
        return self.plan.identidad and not (self.cambio and self.cambio.get("activo"))

    def cambiar(self, perfil):
        """Perfil nuevo (se cambió algo en la interfaz): se conserva el estado que siga teniendo sentido."""
        antes = [(i, b) for i, b, _ in self.plan.combos]
        self.plan = Plan(perfil, self.modelo, self.letras)
        self.en_marcha = {n: v for n, v in self.en_marcha.items() if n in self.plan.macros}
        if not self.plan.shift:
            self.shift_on = False
        if antes != [(i, b) for i, b, _ in self.plan.combos]:   # cambiaron los combos: se empieza de cero
            self._cmb_on.clear()
            self._cmb_antes = set()
            self._cmb_t.clear()

    @property
    def identidad(self):
        return self.plan.identidad

    def procesar(self, fis, lx, ly, rx, ry, lt, rt, ahora):
        pl = self.plan
        s = Salida()
        crudo = set(fis)
        if self.cambio and self.cambio.get("activo"):
            fis = self._cambio_perfil(fis, crudo, ahora)
        if pl.cruceta:
            fis = self._cruceta4(fis, ahora)
        if pl.combos:
            fis = self._combos(fis, ahora)
        self.antes_fis = crudo
        # ---- capa Shift (el botón Shift nunca es un gatillo)
        sh = pl.shift
        if sh:
            b = sh["boton"]
            if sh.get("modo") == "alternar":
                if b in fis and b not in self.antes:
                    self.shift_on = not self.shift_on
            else:
                self.shift_on = b in fis
        capa = "shift" if sh and self.shift_on else "principal"
        simples, complejos = pl.capas[capa]
        analogicos = pl.analogicos[capa]
        # ---- gatillos (analógicos) y si cuentan como botón físico pulsado
        g_out = {}
        etapas = set()
        for lado, val, k in (("izq", lt, "LT"), ("der", rt, "RT")):
            cg = pl.gatillos[lado]
            if cg.get("dos_etapas"):                         # dos etapas: el gatillo manda lo que se eligió en Gatillos
                etapas |= procesado.salida_etapas(val, cg)
                continue
            if pl.gat_id[lado]:
                v, on = val, val > 0
            else:
                v, on = self.gatillos[lado].procesar(val, pl.gatillos[lado])
            if k in analogicos:                              # de fábrica en esta capa: va en analógico
                g_out[k] = v
            elif (val > UMBRAL_GATILLO if pl.gat_id[lado] else on):
                fis = fis | {k}
        out = s.botones
        out |= etapas
        for k in fis:
            v = simples.get(k)
            if v:
                out.update(v)
        antes_n, ahora_n = self.antes_n, set()
        for k, c in complejos.items():
            p = self._gesto(k, c, k in fis, ahora, out) if datos.tiene_gestos(c) else k in fis
            if p:
                ahora_n.add(k)
            if c.get("mantener"):
                if p and k not in antes_n:
                    self.fijos ^= {k}
                act = k in self.fijos
            else:
                act = p
            if act and c.get("turbo"):
                t0 = self.t_on.setdefault(k, ahora)
                per = 1 / max(1, c.get("turbo_hz", 15))
                act = (ahora - t0) % per < per / 2
            elif not act:
                self.t_on.pop(k, None)
            tipo = c.get("tipo", "mando")
            valor = c.get("valor") or []
            if tipo == "macro":
                if valor:
                    self._macro(valor[0], k, p, k in antes_n, ahora)
            elif act and valor:
                if tipo == "mando":
                    out.update(valor)
                elif tipo == "teclado":
                    s.destinos.update(valor)
                elif tipo == "raton":
                    d = RATON_DESTINO.get(valor[0])
                    if d:
                        s.destinos.add(d)
        # ---- macros en marcha
        for nombre, est in list(self.en_marcha.items()):
            m = pl.macros.get(nombre)
            if not m:
                del self.en_marcha[nombre]
                continue
            tau = ahora - est[0]
            if tau >= m.dura:
                if m.modo == "una":
                    del self.en_marcha[nombre]
                    continue
                if m.modo == "mantener":
                    est[0] += m.dura * (tau // m.dura)
                else:                                          # bucle: empieza otra vez cada «repetir»
                    per = max(m.repetir, m.dura)
                    if tau < per:
                        continue
                    est[0] += per * (tau // per)
                tau = ahora - est[0]
            out.update(m.botones_en(tau))
        # ---- gatillos de salida
        # ---- combos activos: hacen lo suyo (como un botón)
        for i, _, c in pl.combos:
            on = i in self._cmb_on
            tipo, valor = c.get("tipo", "mando"), c.get("valor") or []
            if tipo == "macro":
                if valor:
                    self._macro(valor[0], ("combo", i), on, i in self._cmb_antes, ahora)
            elif on:
                if tipo == "mando":
                    out.update(valor)
                elif tipo == "teclado":
                    s.destinos.update(valor)
                elif tipo == "raton":
                    d = RATON_DESTINO.get(valor[0])
                    if d:
                        s.destinos.add(d)
        self._cmb_antes = set(self._cmb_on)
        s.lt = max(g_out.get("LT", 0.0), 1.0 if "LT" in out else 0.0)
        s.rt = max(g_out.get("RT", 0.0), 1.0 if "RT" in out else 0.0)
        out.discard("LT")
        out.discard("RT")
        self.antes_n = ahora_n
        # ---- palancas
        for lado, x, y in (("izq", lx, ly), ("der", rx, ry)):
            if pl.pal_id[lado]:
                ox, oy = x, y
                modo = "palanca"
            else:
                c = pl.palancas[lado]
                ox, oy = self.palancas[lado].procesar(x, y, c, ahora)
                modo = c.get("modo", "palanca")
                if c.get("borde") and c.get("borde_boton") in datos.SALIDAS_MANDO and \
                        self.palancas[lado].r >= c.get("borde_umbral", 90) / 100:
                    bb = c["borde_boton"]                      # «Botón al empujar a fondo»
                    if bb == "LT":
                        s.lt = 1.0
                    elif bb == "RT":
                        s.rt = 1.0
                    else:
                        out.add(bb)
            if modo == "palanca":
                destino = ("der" if lado == "izq" else "izq") if pl.cambiar_pal else lado
                if destino == "izq":
                    s.lx, s.ly = ox, oy
                else:
                    s.rx, s.ry = ox, oy
                continue
            r = procesado.como_salida(ox, oy, modo, c.get("diag", procesado.DIAG_DEFECTO))
            if "cruceta" in r:
                out.update(r["cruceta"])
            elif "teclas" in r:
                s.destinos.update(WASD[t] for t in r["teclas"])
            elif "raton" in r:
                rx_, ry_ = r["raton"]
                s.raton = (s.raton[0] + rx_, s.raton[1] + ry_)
        self.antes = fis
        return s

    def _gesto(self, k, c, p, ahora, out):
        """Pulsación doble / larga / al soltar de un botón. Añade a `out` lo que mandan esas formas y devuelve si la
        acción NORMAL del botón está activa ahora.
        - Larga: al pulsar se espera; si lo sueltas antes de «larga_ms» = pulsación normal (un toque de 80 ms al
          soltar); si lo mantienes más, manda «larga» mientras lo sigas pulsando (y la normal no).
        - Doble: sin larga, la normal va al momento; si vuelves a pulsarlo antes de 250 ms, esa 2.ª pulsación manda
          «doble» en vez de la normal.
        - Al soltar: un toque de 80 ms de «soltar» justo al soltarlo (además de lo demás)."""
        dob, lar, sol = c.get("doble") or [], c.get("larga") or [], c.get("soltar") or []
        g = self.gestos.get(k)
        if g is None:
            g = self.gestos[k] = {"abajo": None, "largo": False, "doble": False, "pulso": 0.0, "pulso_sol": 0.0,
                                  "suelta": -9.0}
        normal = False
        if p and g["abajo"] is None:                                   # acaba de pulsarlo
            g["abajo"], g["largo"] = ahora, False
            g["doble"] = bool(dob) and ahora - g["suelta"] <= VENTANA_DOBLE
            g["suelta"] = -9.0
        if p:
            if g["doble"]:
                out.update(dob)
            elif lar:
                if ahora - g["abajo"] >= max(50, c.get("larga_ms", 400)) / 1000:
                    g["largo"] = True
                if g["largo"]:
                    out.update(lar)
            else:
                normal = True
        elif g["abajo"] is not None:                                   # acaba de soltarlo
            if lar and not g["largo"] and not g["doble"]:
                g["pulso"] = ahora + PULSO
            if sol:
                g["pulso_sol"] = ahora + PULSO
            if not g["doble"] and not g["largo"]:
                g["suelta"] = ahora                                     # una 2.ª pulsación rápida será «doble»
            g["abajo"] = None
        if ahora < g["pulso"]:
            normal = True
        if ahora < g["pulso_sol"]:
            out.update(sol)
        return normal

    def _macro(self, nombre, k, p, antes, ahora):
        m = self.plan.macros.get(nombre)
        if not m:
            return
        flanco = p and not antes
        est = self.en_marcha.get(nombre)
        if m.modo == "una":
            if flanco:
                self.en_marcha[nombre] = [ahora, k]
            elif est and not p and est[1] == k and m.parar_al_soltar:
                del self.en_marcha[nombre]
        elif m.modo == "mantener":
            if p and not est:
                self.en_marcha[nombre] = [ahora, k]
            elif not p and est and est[1] == k:
                del self.en_marcha[nombre]
        else:                                                   # bucle: pulsar = empezar / parar
            if flanco:
                if est:
                    del self.en_marcha[nombre]
                else:
                    self.en_marcha[nombre] = [ahora, k]

    # ------------------------------------------------------------ antes de todo: lo que llega del mando
    def _cambio_perfil(self, fis, crudo, ahora):
        """Mantener el botón elegido + LB / RB = perfil anterior / siguiente (lo apunta en self.eventos). Mientras
        se mantiene, el juego no lo recibe; si se suelta sin cambiar de perfil, se manda un toque corto."""
        b = self.cambio.get("boton", "Guide")
        st = self._cp
        if b in crudo:
            if not st["abajo"]:
                st["abajo"], st["usado"] = True, False
            for k, paso in CAMBIO_PASOS.items():
                if k in crudo and k not in self.antes_fis and k not in st["comidos"]:
                    st["usado"] = True
                    st["comidos"].add(k)
                    self.eventos.append(paso)
            fis = fis - {b}
        else:
            if st["abajo"]:
                st["abajo"] = False
                if not st["usado"]:
                    st["pulso"] = ahora + PULSO
            if ahora < st["pulso"]:
                fis = fis | {b}
        st["comidos"] &= crudo                        # LB / RB usados: no llegan al juego hasta soltarlos
        return fis - st["comidos"]

    def _cruceta4(self, fis, ahora):
        """Cruceta en 4 direcciones: si hay dos pulsadas, solo cuenta la última (o la primera)."""
        t = self._cruz_t
        dirs = fis & set(datos.CRUCETA)
        for d in list(t):
            if d not in dirs:
                del t[d]
        for d in dirs:
            t.setdefault(d, ahora)
        if len(dirs) < 2:
            return fis
        orden = sorted(dirs, key=lambda d: (t[d], datos.CRUCETA.index(d)))
        queda = orden[0] if self.plan.cruceta.get("gana") == "primera" else orden[-1]
        return fis - (dirs - {queda})

    def _combos(self, fis, ahora):
        """Combos: varios botones a la vez hacen otra cosa. Un botón que forma parte de un combo espera
        ESPERA_COMBO por si llega el resto; si no llega, hace lo suyo (y si lo sueltas antes, un toque corto)."""
        pl = self.plan
        miembros = fis & pl.en_combo
        for k in list(self._cmb_t):
            if k not in miembros:                     # soltado mientras esperaba: un toque de lo suyo
                del self._cmb_t[k]
                self._cmb_toque[k] = ahora + PULSO
        self._cmb_libres &= miembros
        self._cmb_comidos &= miembros
        for k in miembros:
            if k not in self._cmb_t and k not in self._cmb_libres and k not in self._cmb_comidos:
                self._cmb_t[k] = ahora
        for i, botones, _ in pl.combos:               # los activos siguen mientras estén todos pulsados
            if i in self._cmb_on and not botones <= miembros:
                self._cmb_on.discard(i)
        for i, botones, _ in pl.combos:               # combos nuevos: todos sus botones esperando a la vez
            if i not in self._cmb_on and botones <= miembros and all(k in self._cmb_t for k in botones):
                self._cmb_on.add(i)
                for k in botones:
                    del self._cmb_t[k]
                self._cmb_comidos |= botones
        for k, t0 in list(self._cmb_t.items()):
            if ahora - t0 >= ESPERA_COMBO:
                del self._cmb_t[k]
                self._cmb_libres.add(k)
        toques = {k for k, t in self._cmb_toque.items() if ahora < t}
        self._cmb_toque = {k: t for k, t in self._cmb_toque.items() if ahora < t}
        return (fis - self._cmb_comidos - set(self._cmb_t)) | toques

    def soltar(self):
        """Al parar el puente o salir del juego: nada enganchado ni macros a medias."""
        self.fijos.clear()
        self._cp = {"abajo": False, "usado": False, "pulso": 0.0, "comidos": set()}
        self._cruz_t.clear()
        self._cmb_t.clear()
        self._cmb_libres.clear()
        self._cmb_comidos.clear()
        self._cmb_toque.clear()
        self._cmb_on.clear()
        self._cmb_antes = set()
        self.antes_fis = set()
        self.t_on.clear()
        self.en_marcha.clear()
        self.gestos.clear()
        self.antes_n = set()
        self.antes = set()
        self.shift_on = False


def vibracion(pedido_izq, pedido_der, cfg):
    """Lo que pide el juego (0..1) → lo que se manda a cada motor (0..1), con el nivel y la intensidad."""
    if not cfg.get("activa", True):
        return 0.0, 0.0
    k = cfg.get("intensidad", 100) / 100
    return (min(1.0, pedido_izq * datos.NIVELES_VIB[cfg.get("izq", 3)] * k),
            min(1.0, pedido_der * datos.NIVELES_VIB[cfg.get("der", 3)] * k))


def como_teclado(fis, lx, ly, cfg):
    """«Mando como teclado»: destinos (teclas / clics) que hay que mantener con los botones pulsados y el stick
    izquierdo como WASD (umbral en %). El stick derecho mueve el ratón (lo hace el hilo del ratón)."""
    teclas = cfg.get("teclas") or {}
    d = {teclas.get(k, "nada") for k in fis} - {"nada", None}
    u = cfg.get("umbral", 40) / 100
    if ly > u:
        d.add(WASD["W"])
    if ly < -u:
        d.add(WASD["S"])
    if lx < -u:
        d.add(WASD["A"])
    if lx > u:
        d.add(WASD["D"])
    return d


def magnitud_raton(x, y):
    return math.hypot(x, y)
