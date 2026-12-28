"""Asistente de los mandos genéricos: lógica pura (sin ventana). Va pidiendo 17 piezas y apunta en `mapa` qué es cada
una en el mando (la forma del mapa está en mandos/generico.py). La pantalla es pag_asistente.py.

    a = Asistente(declarado, mapa)          mapa: lo que ya se sabía (para seguir o repetir)
    a.meter(crudo, t) → Paso                en cada fotograma, con lo que da el mando
    a.saltar() · a.atras() · a.ir(i) · a.repetir() · a.poner(pieza, origen) · a.resumen() · a.faltan()
"""
from dataclasses import dataclass

from mandos import generico

# (nombre en la lista, claves del mapa, cómo se pide: [(clave, frase)…])
PIEZAS = [
    ("A", ("A",), [("A", "pulsa A (el botón de abajo)")]), ("B", ("B",), [("B", "pulsa B (el de la derecha)")]),
    ("X", ("X",), [("X", "pulsa X (el de la izquierda)")]), ("Y", ("Y",), [("Y", "pulsa Y (el de arriba)")]),
    ("LB", ("LB",), [("LB", "pulsa LB (arriba a la izquierda)")]), ("RB", ("RB",), [("RB", "pulsa RB (arriba a la derecha)")]),
    ("LT", ("LT",), [("LT", "aprieta LT (el gatillo izquierdo)")]), ("RT", ("RT",), [("RT", "aprieta RT (el gatillo derecho)")]),
    ("Vista", ("Back",), [("Back", "pulsa Vista (Select)")]), ("Menú", ("Start",), [("Start", "pulsa Menú (Start)")]),
    ("Guía (Home)", ("Guide",), [("Guide", "pulsa Guía (Home)")]),
    ("L3", ("L3",), [("L3", "pulsa el stick izquierdo hacia dentro")]), ("R3", ("R3",), [("R3", "pulsa el stick derecho hacia dentro")]),
    ("Cruceta", ("Arriba", "Abajo", "Izq", "Der"), [("Arriba", "pulsa la cruceta hacia arriba"), ("Abajo", "pulsa la cruceta hacia abajo"),
                                                    ("Izq", "pulsa la cruceta a la izquierda"), ("Der", "pulsa la cruceta a la derecha")]),
    ("Stick izquierdo", ("LX", "LY"), [("LX", "mueve el stick izquierdo a la DERECHA"), ("LY", "mueve el stick izquierdo hacia ABAJO")]),
    ("Stick derecho", ("RX", "RY"), [("RX", "mueve el stick derecho a la DERECHA"), ("RY", "mueve el stick derecho hacia ABAJO")]),
    ("Botones de más", ("M1", "M2", "M3", "M4"), [(f"M{i}", "pulsa otro botón que te quede, o «Saltar»") for i in range(1, 5)]),
]
DE_MAS = len(PIEZAS) - 1
PALANCAS = ("LX", "LY", "RX", "RY")
CORTOS = {"Guía (Home)": "Guía", "Stick izquierdo": "Stick izq.", "Stick derecho": "Stick der.", "Botones de más": "M1–M4"}
REPOSO = 0.6                       # s midiendo el mando quieto al empezar
SOLO = 0.08                        # un eje que se mueve más de esto (de su recorrido) sin tocarlo, no vale
ESPERA_EJE = 0.35                  # un gatillo puede salir como botón Y como eje: se espera por si llega el eje


@dataclass
class Paso:
    pieza: int                     # índice en PIEZAS; len(PIEZAS) = terminado
    clave: str = ""                # clave del mapa que se pide ahora
    pide: str = ""
    estado: str = "esperando"      # quieto (midiendo) · esperando · detectado · repetido · fin
    texto: str = ""


class Asistente:
    def __init__(self, declarado, mapa=None):
        self.declarado = declarado
        self.mapa = dict(mapa or {})
        self.reposo = None                              # {eje: valor suelto}
        self.solos = set()                              # ejes que se mueven solos: se ignoran
        self._medida, self._t0 = {}, None
        self._soltar, self._boton_t, self._candidato = False, None, None
        self._aviso = self._hecho = ""
        self._sub = 0
        self.fallidas = set()                           # saltadas después de no poder detectarlas: «sin detectar»
        self.paso = next((i for i in range(len(PIEZAS)) if not self.sabida(i)), len(PIEZAS))

    # ---- qué se sabe
    def sabida(self, i):
        claves = PIEZAS[i][1]
        return any(k in self.mapa for k in claves) if i == DE_MAS else all(k in self.mapa for k in claves)

    def tiene(self, i):
        return any(self.mapa.get(k) for k in PIEZAS[i][1])

    def hechas(self):
        return sum(self.sabida(i) for i in range(len(PIEZAS)))

    def faltan(self):
        """Piezas que aún no se sabe qué son (los botones de más no cuentan)."""
        return [i for i in range(DE_MAS) if not self.sabida(i)]

    @property
    def terminado(self):
        return self.paso >= len(PIEZAS)

    def usado(self, origen, menos=()):
        """La pieza que ya usa ese botón o eje, o None."""
        for i, (nombre, claves, _) in enumerate(PIEZAS):
            for k in claves:
                o = self.mapa.get(k)
                if not o or k in menos or o[0:2] != origen[0:2]:
                    continue
                if o[0] == "boton" or o[0] == "cruz" or len(o) != len(origen) or len(o) == 5 or (o[3] > o[2]) == (origen[3] > origen[2]):
                    return nombre if i != DE_MAS else k
        return None

    # ---- moverse
    def _nuevo_paso(self, i):
        self.paso, self._sub, self._aviso, self._hecho = i, 0, "", ""
        self._soltar, self._boton_t, self._candidato = True, None, None

    def ir(self, i):
        """Repetir una pieza (clic en la lista)."""
        for k in PIEZAS[i][1]:
            self.mapa.pop(k, None)
        self.fallidas.discard(i)
        self._nuevo_paso(i)

    def _siguiente(self):
        self._nuevo_paso(next((i for i in range(self.paso + 1, len(PIEZAS)) if not self.sabida(i)), len(PIEZAS)))

    def saltar(self):
        if self.terminado:
            return
        if self._aviso and self.paso != DE_MAS:         # lo intentó y no salió: «sin detectar», se arregla luego
            self.fallidas.add(self.paso)
        else:
            for k in PIEZAS[self.paso][1]:
                self.mapa.setdefault(k, None)
        self._siguiente()

    def atras(self):
        if self.paso > 0:
            self.ir(self.paso - 1)

    def repetir(self):
        self.mapa.clear()
        self.fallidas.clear()
        self.reposo, self._t0, self._medida = None, None, {}
        self._nuevo_paso(0)

    def poner(self, clave, origen):
        """A mano: origen del mapa, o None («Mi mando no lo tiene»)."""
        i = next(i for i, p in enumerate(PIEZAS) if clave in p[1])
        self.mapa[clave] = list(origen) if origen else None
        if origen is None:
            for k in PIEZAS[i][1]:
                self.mapa[k] = None
        self.fallidas.discard(i)

    # ---- detectar
    def _span(self, eje):
        a, b = self.declarado["ejes"][eje]
        return max(1, b - a)

    def _es_cruz(self, eje):
        a, b = self.declarado["ejes"].get(eje, (0, 0))
        return eje.startswith("Cruceta") and b - a in (7, 8)

    def _movido(self, crudo, parte):
        """[(cuánto, eje)] de los ejes que están lejos de su reposo, el que más primero."""
        out = [(abs(v - self.reposo[e]) / self._span(e), e) for e, v in crudo["ejes"].items()
               if e in self.reposo and e not in self.solos and not self._es_cruz(e)]
        return sorted((x for x in out if x[0] >= parte), reverse=True)

    def _cruz(self, crudo):
        for e, v in crudo["ejes"].items():
            if self._es_cruz(e) and 0 <= v - self.declarado["ejes"][e][0] <= 7:
                return e, v - self.declarado["ejes"][e][0]
        return None

    def _suelto(self, crudo):
        return not crudo["botones"] - self._fijos and not self._movido(crudo, 0.25) and not self._cruz(crudo)

    def _quieto(self, crudo, t):
        if self._t0 is None:
            self._t0 = t
        for e, v in crudo["ejes"].items():
            a, b = self._medida.get(e, (v, v))
            self._medida[e] = (min(a, v), max(b, v))
        if t - self._t0 < REPOSO:
            return
        self.reposo = {e: (a + b) / 2 for e, (a, b) in self._medida.items()}
        self.solos = {e for e, (a, b) in self._medida.items() if not self._es_cruz(e) and (b - a) / self._span(e) > SOLO}
        self._fijos = set(crudo["botones"])             # lo que ya esté pulsado (interruptores) no cuenta

    def meter(self, crudo, t):
        if crudo is None:
            return self._decir("esperando" if not self.terminado else "fin")
        if self.reposo is None:
            self._quieto(crudo, t)
            return self._decir("quieto" if not self.terminado else "fin")
        if self.terminado:
            return self._decir("fin")
        if self._soltar:
            if not self._suelto(crudo):
                return self._decir("detectado" if self._hecho else "repetido" if self._aviso else "esperando")
            self._soltar, self._hecho = False, ""
        clave = PIEZAS[self.paso][2][self._sub][0]
        origen = self._detectar(clave, crudo, t)
        if origen is None:
            return self._decir("repetido" if self._aviso else "esperando")
        de = self.usado(origen, menos=(clave,))
        if de:
            self._aviso, self._soltar, self._boton_t = f"Eso ya es {CORTOS.get(de, de)}. Prueba con otro, o «Saltar».", True, None
            return self._decir("repetido")
        self._apuntar(clave, origen)
        return self._decir("detectado")

    def _detectar(self, clave, crudo, t):
        nuevos = sorted(crudo["botones"] - self._fijos)
        if clave in PALANCAS:
            m = self._movido(crudo, 0.33)               # del centro al tope hay medio recorrido
            if not m:
                return None
            e = m[0][1]
            a, b = self.declarado["ejes"][e]
            c = self.reposo[e]
            if not a + (b - a) * 0.2 < c < a + (b - a) * 0.8:          # descansa en un extremo: es un gatillo
                return None
            mas = crudo["ejes"][e] > c                  # se pidió derecha / abajo: hacia ahí está el tercer número
            return ["eje", e, a if mas else b, c, b if mas else a]
        if clave in ("Arriba", "Abajo", "Izq", "Der"):
            z = self._cruz(crudo)
            if z:
                return ["cruz", z[0], z[1]]
            m = self._movido(crudo, 0.4)
            if m:
                e = m[0][1]
                a, b = self.declarado["ejes"][e]
                return ["eje", e, self.reposo[e], b if crudo["ejes"][e] > self.reposo[e] else a]
        if clave in ("LT", "RT"):
            m = self._movido(crudo, 0.4)                # (hay mandos con los dos gatillos en un eje, uno a cada lado)
            if m:
                e = m[0][1]
                a, b = self.declarado["ejes"][e]
                return ["eje", e, self.reposo[e], b if crudo["ejes"][e] > self.reposo[e] else a]
            if nuevos and self._boton_t is None:        # puede que además tenga eje: un momento
                self._boton_t, self._candidato = t, nuevos[0]
            if self._boton_t is not None and (t - self._boton_t >= ESPERA_EJE):
                n, self._boton_t = self._candidato, None
                return ["boton", n]
            return None
        return ["boton", nuevos[0]] if nuevos else None

    def _apuntar(self, clave, origen):
        nombre, claves, pide = PIEZAS[self.paso]
        self._aviso = ""
        if origen[0] == "cruz":                         # con «arriba» basta: las demás van detrás, en orden
            for k, n in (("Arriba", 0), ("Der", 2), ("Abajo", 4), ("Izq", 6)):
                self.mapa[k] = ["cruz", origen[1], (origen[2] + n) % 8]
            hecho = "la cruceta"
            self._sub = len(pide)
        else:
            self.mapa[clave] = origen
            hecho = que_es(origen, self.declarado)
            self._sub += 1
        self.fallidas.discard(self.paso)
        texto = f"Detectado: {hecho}  ✓"
        if self._sub >= len(pide):
            self._siguiente()
        self._hecho, self._soltar, self._boton_t = texto, True, None

    def _decir(self, estado):
        if self.terminado:
            return Paso(self.paso, estado="fin", texto=self._hecho)
        clave, pide = PIEZAS[self.paso][2][self._sub]
        texto = {"quieto": "Deja el mando quieto un momento…", "repetido": self._aviso, "detectado": self._hecho}.get(
            estado, f"Esperando… {pide} en tu mando")
        return Paso(self.paso, clave, pide, estado, texto)

    # ---- para enseñar
    def resumen(self):
        """[(nombre corto, qué es, estado)] con estado «ok», «falta» o «no»; una fila por pieza."""
        out = []
        for i, (nombre, claves, _) in enumerate(PIEZAS):
            corto = CORTOS.get(nombre, nombre)
            os_ = [self.mapa.get(k) for k in claves]
            hay = [o for o in os_ if o]
            if i == DE_MAS:
                n = [o[1] for o in hay]
                txt = "no tiene" if not n else f"Botón {n[0]}" if len(n) == 1 else "Botones " + ", ".join(map(str, n))
                out.append((corto, txt, "ok" if n else "no"))
            elif not self.sabida(i):
                out.append((corto, "sin detectar", "falta"))
            elif not hay:
                out.append((corto, "no tiene", "no"))
            elif len(claves) == 1:
                out.append((corto, que_es(hay[0], self.declarado), "ok"))
            elif hay[0][0] == "cruz":
                out.append((corto, "Cruceta", "ok"))
            elif hay[0][0] == "boton":
                out.append((corto, "Botones " + ", ".join(str(o[1]) for o in hay), "ok"))
            else:
                out.append((corto, "ejes " + " · ".join(dict.fromkeys(str(numero_eje(o[1], self.declarado)) for o in hay)), "ok"))
        return out

    def opciones(self, clave):
        """[(texto, origen)] de lo que el mando tiene y aún no se usa, para elegir a mano."""
        usados = {tuple(o[:2]) for k, o in self.mapa.items() if o and k != clave}
        ops = []
        if clave not in PALANCAS:
            ops += [(f"Botón {n}", ["boton", n]) for n in self.declarado["botones"] if ("boton", n) not in usados]
        for e, (a, b) in self.declarado["ejes"].items():
            if ("eje", e) in usados or self._es_cruz(e):
                continue
            c = (self.reposo or {}).get(e, (a + b) / 2)
            if clave in PALANCAS:
                ops.append((f"Eje {numero_eje(e, self.declarado)}", ["eje", e, a, c, b]))
            elif clave in ("LT", "RT"):
                ops.append((f"Eje {numero_eje(e, self.declarado)}", ["eje", e, c, b if c < (a + b) / 2 + 1 else a]))
        return ops

    def pulsadas(self, crudo):
        """[(nombre de la pieza, qué es)] de lo que se está pulsando ahora, con lo ya apuntado."""
        out = []
        for i, (nombre, claves, _) in enumerate(PIEZAS):
            for k in claves:
                o = self.mapa.get(k)
                if not o or not crudo:
                    continue
                on = abs(generico._palanca(o, crudo)) > 16000 if k in PALANCAS else generico._pulsado(o, crudo, self.declarado)
                if on:
                    out.append((k if i == DE_MAS else CORTOS.get(nombre, nombre), que_es(o, self.declarado).lower(), i))
        return out


def numero_eje(nombre, declarado):
    return list(declarado["ejes"]).index(nombre) if nombre in declarado["ejes"] else nombre


def que_es(origen, declarado):
    """«Botón 2», «Eje 4», «Cruceta»."""
    if origen[0] == "boton":
        return f"Botón {origen[1]}"
    return "Cruceta" if origen[0] == "cruz" else f"Eje {numero_eje(origen[1], declarado)}"
