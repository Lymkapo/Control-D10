"""Calibración + drift: corrige palancas y gatillos de cada mando, SOLO en el mando virtual.

Nunca se escribe nada en el mando (ni en MI_02 del D10). Lógica pura (sin Windows): se prueba en seco.

Qué corrige, por palanca (medido en las pantallas F1–F4):
- Centro desviado (drift fijo): con «Corregir drift» se resta el centro medido → suelta da 0 exacto.
- Rango corto y forma: el aro de 32 trozos guarda hasta dónde llega en cada dirección (desde el centro); la salida se
  estira para que llegue al 100 % en todas. Entre trozos se interpola: sin saltos.
- Nada de tapar el drift: no añade zona muerta, no arrastra la palanca y no pierde precisión (solo resta y estira).
- Holgura (al soltar en 8 direcciones queda en sitios algo distintos: normal en muchos mandos, p. ej. el Xbox): la
  calibración pone sola una zona muerta justa («zm», lo que se aparta + lo que tiembla) y estira el resto → suelta da
  0 exacto y a fondo sigue llegando al 100 %. Solo si la holgura es muy grande o tiembla mucho: aviso honesto.
Gatillos: reposo (lo que marca suelto) + 5 rondas a fondo → «91 % → 100 %».

Se guarda POR MANDO en cfg["mandos"][m]["calibracion"]:
    {"izq": palanca, "der": palanca, "lt": gatillo, "rt": gatillo}   (borrar() quita las que se elijan)
    palanca = {"cx", "cy", "aro": [32 radios], "drift": bool, "temblor", "salto", "zm"}
    gatillo = {"reposo", "fondo"}
El puente la aplica la PRIMERA, sobre el paquete en bruto (14 bytes estilo Xbox 360), antes de todo lo demás.
"""
import math

try:                                  # drift de mentira (Mayús+F8): solo existe en la versión de pruebas
    import drift_falso
except ImportError:
    drift_falso = None

TROZOS = 32                  # trozos del aro (F2)
VUELTAS = 3                  # 3 vueltas en un sentido + 3 en el otro
ARO_MIN = 0.5                # un trozo se pone verde si la palanca llega ahí al menos a este radio (desde el centro)
ARO_SUELO = 0.3              # nunca se estira más de 1 / 0,3 (protege de un trozo mal medido)
HOLGURA_MIN = 0.04           # al soltar en 8 direcciones, si el centro cambia más que esto → «holgura» (se tapa sola)
SALTO_AVISO = 0.20           # … y si cambia más que esto → aviso honesto (gastada de verdad)
TEMBLOR_AVISO = 0.03         # temblor en reposo mayor que esto → aviso honesto
ZM_FACTOR = 2.0              # la zona muerta justa: 2 × (lo más lejos que se quedó al soltarla + lo que tiembla) +
                             # ZM_MARGEN: las sueltas son pocas y la siguiente puede quedarse algo más lejos (con 1,5 aún se
                             # colaba un poco en los mandos simulados con holgura repartida al azar)
ZM_MARGEN = 0.01
ZM_MAX = 0.25
RONDAS = 5                   # rondas a fondo por gatillo (F3)
GATILLO_MIN = 0.2            # un fondo por debajo de esto es una ronda mal hecha (no cuenta)
_PASO = 2 * math.pi / TROZOS


# ------------------------------------------------------------------ medir (pantallas F2 / F3)
def centro(muestras):
    """Muestras (x, y) de la palanca suelta → (cx, cy, temblor). Temblor = radio que cubre el 98 % de las muestras."""
    if not muestras:
        return 0.0, 0.0, 0.0
    n = len(muestras)
    cx = sum(p[0] for p in muestras) / n
    cy = sum(p[1] for p in muestras) / n
    d = sorted(math.hypot(x - cx, y - cy) for x, y in muestras)
    return cx, cy, d[min(n - 1, int(n * 0.98))]


def trozo(x, y):
    """Índice del trozo del aro (0 = derecha, en sentido antihorario: 8 = arriba, 16 = izquierda, 24 = abajo)."""
    return int(round(math.atan2(y, x) / _PASO)) % TROZOS


def aro(muestras, cx=0.0, cy=0.0):
    """Muestras de las vueltas → lista de 32 radios máximos (desde el centro). 0 = ese trozo no se ha tocado."""
    r = [0.0] * TROZOS
    ant = None
    for x, y in muestras:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        i = trozo(dx, dy)
        if d > r[i]:
            r[i] = d
        # girando rápido se saltan trozos entre dos lecturas: se rellenan con el radio más corto de las dos (igual
        # que en la pantalla de las vueltas; si no, el aro guardado salía con huecos y no se estiraba nada)
        if ant and ant[1] >= ARO_MIN and d >= ARO_MIN:
            salto = (i - ant[0] + TROZOS // 2) % TROZOS - TROZOS // 2
            if 2 <= abs(salto) <= 4:
                paso_i = 1 if salto > 0 else -1
                for k in range(1, abs(salto)):
                    j = (ant[0] + k * paso_i) % TROZOS
                    r[j] = max(r[j], min(ant[1], d))
        ant = (i, d)
    # Lo que se guarda: lo que llega en TODO el trozo, no lo más lejos. Cada trozo (11°) se mira en 4 trocitos; donde el
    # borde cambia rápido (una palanca que no llega a un lado, el tope cuadrado) lo más lejos queda en una punta del
    # trozo y en el resto no se llegaba → a fondo daba ~96 %. Solo cuentan las lecturas pegadas al borde (≥ 85 % de lo
    # más lejos del trozo): las de ir o volver del centro no son el borde.
    fino = [0.0] * (TROZOS * 4)
    for x, y in muestras:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        if d < ARO_MIN:
            continue
        j = int(round(math.atan2(dy, dx) / (_PASO / 4))) % (TROZOS * 4)
        if d > fino[j]:
            fino[j] = d
    out = []
    for i in range(TROZOS):
        trocitos = [fino[(4 * i + k) % (TROZOS * 4)] for k in (-2, -1, 0, 1, 2)]
        borde = [v for v in trocitos if v >= 0.85 * r[i]]
        out.append(min(borde) if borde and r[i] >= ARO_MIN else r[i])
    return out


def aro_verde(radios):
    """Trozos ya hechos (True = verde). Si falta alguno al acabar las vueltas, se pide una vuelta más."""
    return [v >= ARO_MIN for v in radios]


def falta(radios):
    return [i for i, ok in enumerate(aro_verde(radios)) if not ok]


def palanca(reposo, vueltas, sueltas=(), drift=True):
    """Calibración de una palanca.
    reposo: muestras suelta al empezar · vueltas: muestras de las 3+3 vueltas · sueltas: [(muestras tras soltar en
    cada una de las 8 direcciones)] · drift: «Corregir drift» sí/no (se puede cambiar luego en Revisar)."""
    grupos = [g for g in ([reposo] + list(sueltas)) if g]
    centros = [centro(g) for g in grupos]
    # el centro: el punto medio de los sitios donde se queda (cada suelta cuenta igual, sea larga o corta)
    cx = sum(c[0] for c in centros) / len(centros) if centros else 0.0
    cy = sum(c[1] for c in centros) / len(centros) if centros else 0.0
    salto = max((math.hypot(a[0] - b[0], a[1] - b[1]) for a in centros for b in centros), default=0.0)
    # temblor: lo que se mueve QUIETA en cada medida (no la distancia entre una suelta y otra: eso es el salto)
    temblor = max([c[2] for c in centros], default=0.0)
    # zona muerta justa: el sitio más lejano donde se queda al soltarla (y lo que tiembla ahí) → suelta da 0 exacto
    lejos = max((math.hypot(a[0] - cx, a[1] - cy) for a in centros), default=0.0)
    zm = min(ZM_MAX, ZM_FACTOR * (lejos + temblor) + ZM_MARGEN) if grupos else 0.0
    radios = aro(vueltas, cx, cy)
    return {"cx": cx, "cy": cy, "aro": radios, "drift": bool(drift), "temblor": temblor, "salto": salto, "zm": zm}


def gatillo(reposo, fondos):
    """reposo: valores 0..1 del gatillo suelto · fondos: el máximo de cada ronda (5). → {"reposo", "fondo"}.
    El fondo es la mediana de las rondas buenas (una ronda floja no estropea la calibración)."""
    base = max(reposo) if reposo else 0.0
    buenos = sorted(f for f in fondos if f - base >= GATILLO_MIN)
    if not buenos:
        return None
    n = len(buenos)
    fondo = buenos[n // 2] if n % 2 else (buenos[n // 2 - 1] + buenos[n // 2]) / 2
    return {"reposo": base, "fondo": fondo}


# ------------------------------------------------------------------ avisos honestos (pantalla F4)
def avisos(cal_palanca):
    """Lo que la calibración NO puede arreglar del todo (texto para Revisar). Lista vacía = todo se corrige."""
    out = []
    if cal_palanca.get("salto", 0) > SALTO_AVISO:
        out.append("salta")
    elif cal_palanca.get("salto", 0) > HOLGURA_MIN:
        out.append("holgura")
    if cal_palanca.get("temblor", 0) > TEMBLOR_AVISO:
        out.append("tiembla")
    if falta(cal_palanca.get("aro") or [0.0] * TROZOS):
        out.append("aro_incompleto")
    return out


TEXTO_AVISO = {
    "salta": "Al soltarla se queda muy lejos del centro, y cada vez en un sitio: la palanca está gastada. La "
             "calibración lo tapa, pero al empezar a moverla se nota un poco.",
    "holgura": "Al soltarla no vuelve siempre al mismo punto (normal en muchos mandos): ya se tapa sola y suelta da 0.",
    "tiembla": "La palanca tiembla mucho estando suelta. Eso es del propio mando y no se puede quitar del todo.",
    "aro_incompleto": "Faltan trozos del aro: da una vuelta más.",
}


# ------------------------------------------------------------------ corregir
def _radio_max(radios, ang):
    """Radio máximo en ese ángulo, interpolado entre los dos trozos vecinos."""
    f = (ang / _PASO) % TROZOS
    i = int(f)
    t = f - i
    # cada trozo guarda lo MÁS lejos que llegó en su tramo; donde el borde cambia de golpe (tope cuadrado, drift
    # grande que lo corta por un lado) eso es más que lo que llega en el resto del tramo, y a fondo no llegaba al
    # 100 %. Por eso se usa lo menos de cada trozo y sus vecinos (así a fondo siempre llega), sin escalones.
    n = TROZOS
    a = min(radios[(i - 1) % n], radios[i % n], radios[(i + 1) % n])
    b = min(radios[i % n], radios[(i + 1) % n], radios[(i + 2) % n])
    return max(ARO_SUELO, a + (b - a) * t)


def corregir_palanca(cal, x, y):
    """(x, y) en -1..1 → corregido. Sin calibración, igual. Con «Corregir drift»: se resta el centro y dentro de la zona
    muerta justa (zm) da 0 exacto; fuera, se estira para que el borde siga llegando al 100 %."""
    if not cal:
        return x, y
    drift = cal.get("drift", True)
    if drift:
        dx, dy = x - cal["cx"], y - cal["cy"]
    else:
        dx, dy = x, y
    d = math.hypot(dx, dy)
    zm = cal.get("zm", 0.0) if drift else 0.0
    if d <= zm or d == 0.0:
        return 0.0, 0.0
    radios = cal.get("aro")
    if not radios or falta(radios):          # sin aro completo: solo el centro (y la zona muerta)
        k = max(0.0, d - zm) / (1.0 - zm) / d if zm else 1.0
        return max(-1.0, min(1.0, dx * k)), max(-1.0, min(1.0, dy * k))
    ang = math.atan2(dy, dx)
    # el aro guarda lo MÁS lejos de cada trozo, y si la palanca tiembla eso incluye el temblor: se le quita
    rmax = max(ARO_SUELO, _radio_max(radios, ang) - cal.get("temblor", 0.0))
    if not drift:                            # sin corregir el centro: el borde se mide desde 0 (no desde el centro)
        rmax = max(ARO_SUELO, rmax + cal["cx"] * math.cos(ang) + cal["cy"] * math.sin(ang))
    rmax = min(1.0, rmax)                    # solo se estira lo que no llega; lo que ya llega no se encoge
    k = min(1.0, (d - zm) / max(1e-6, rmax - zm)) / d
    return max(-1.0, min(1.0, dx * k)), max(-1.0, min(1.0, dy * k))


def corregir_gatillo(cal, v):
    """v en 0..1 → corregido (reposo → 0, fondo medido → 1)."""
    if not cal:
        return v
    r, f = cal["reposo"], cal["fondo"]
    if f - r <= 0:
        return v
    return max(0.0, min(1.0, (v - r) / (f - r)))


def alcance(cal, corregido=True):
    """Para «antes / después» (F4): % que llega la palanca a fondo en 8 direcciones (0 = derecha, 2 = arriba,
    4 = izquierda, 6 = abajo). corregido=False → lo que llegaba sin calibrar (distancia real desde 0, sobre 1)."""
    out = []
    for k in range(8):
        i = k * TROZOS // 8
        a, r = i * _PASO, cal["aro"][i]
        px, py = cal["cx"] + r * math.cos(a), cal["cy"] + r * math.sin(a)
        if corregido:
            px, py = corregir_palanca(cal, px, py)
        out.append(round(min(1.0, math.hypot(px, py)) * 100))
    return out


def centro_pct(cal, corregido=True):
    """Para «antes / después»: % que se aparta del centro la palanca suelta (antes: el desvío medido)."""
    if corregido and cal.get("drift", True):
        return 0.0
    return round(math.hypot(cal["cx"], cal["cy"]) * 100, 1)


# ------------------------------------------------------------------ el puente (cada paquete)
_I16 = int.from_bytes


def _a16(v):
    return max(-32768, min(32767, int(round(v * 32767)))).to_bytes(2, "little", signed=True)


class Corrector:
    """Lo usa el puente con cada paquete (14 bytes estilo Xbox 360). Sin calibración devuelve el mismo paquete."""

    def __init__(self, cal=None):
        self._falso = drift_falso.Palanca() if drift_falso else None
        self.poner(cal)

    def poner(self, cal):
        cal = cal or {}
        self.izq, self.der = cal.get("izq"), cal.get("der")
        self.lt, self.rt = cal.get("lt"), cal.get("rt")
        self.activo = bool(self.izq or self.der or self.lt or self.rt)

    def aplicar(self, r):
        if self._falso is not None and drift_falso.ACTIVO:
            r = self._falso.paquete(r)
        if not self.activo or len(r) < 14:
            return r
        b = bytearray(r)
        if self.lt:
            b[4] = max(0, min(255, int(round(corregir_gatillo(self.lt, r[4] / 255) * 255))))
        if self.rt:
            b[5] = max(0, min(255, int(round(corregir_gatillo(self.rt, r[5] / 255) * 255))))
        for cal, o in ((self.izq, 6), (self.der, 10)):
            if cal:
                x, y = corregir_palanca(cal, _I16(r[o:o + 2], "little", signed=True) / 32767,
                                        _I16(r[o + 2:o + 4], "little", signed=True) / 32767)
                b[o:o + 2] = _a16(x)
                b[o + 2:o + 4] = _a16(y)
        return bytes(b)


# ------------------------------------------------------------------ guardar / borrar
PIEZAS = ("izq", "der", "lt", "rt")


def guardar(datos_mando, pieza, cal):
    """Guarda la calibración de una pieza ("izq", "der", "lt", "rt") en el dict del mando. cal=None la quita."""
    nueva = {k: v for k, v in (datos_mando.get("calibracion") or {}).items() if k in PIEZAS}   # («anterior»: viejo)
    if cal is None:
        nueva.pop(pieza, None)
    else:
        nueva[pieza] = cal
    datos_mando["calibracion"] = nueva
    return nueva


def borrar(datos_mando, piezas):
    """«Borrar calibraciones»: quita las de esas piezas (las otras se quedan). → cuántas se borraron."""
    actual = {k: v for k, v in (datos_mando.get("calibracion") or {}).items() if k in PIEZAS}
    hechas = [p for p in piezas if p in actual]
    for p in hechas:
        del actual[p]
    datos_mando["calibracion"] = actual
    return len(hechas)


def poner_drift(datos_mando, pieza, si):
    """«Corregir drift» sí/no de una palanca ya guardada."""
    cal = (datos_mando.get("calibracion") or {}).get(pieza)
    if cal is None:
        return False
    cal["drift"] = bool(si)
    return True


# ------------------------------------------------------------------ los pasos de las pantallas (lógica pura)
N_CENTRO = 60                # muestras con la palanca / el gatillo suelto (~1,5 s a 40 por segundo)
QUIETA = 0.15                # moverse más que esto mientras se mide el centro = la has tocado: se empieza otra vez
N_SUELTA = 16                # muestras tras soltar en cada dirección (~0,4 s)
SUELTA_R = 0.25              # «ha vuelto al centro» = más cerca que esto del centro medido
SUELTA_QUIETA = 0.04         # mientras se mide la suelta no debe moverse más que esto
IR_R = 0.6                   # «a fondo hacia esa dirección» = más lejos que esto…
IR_ANG = math.pi / 6         # …y a menos de 30° de la dirección pedida
_D = math.sqrt(0.5)
DIRECCIONES = (("arriba", 0.0, 1.0), ("arriba-derecha", _D, _D), ("derecha", 1.0, 0.0), ("abajo-derecha", _D, -_D),
               ("abajo", 0.0, -1.0), ("abajo-izquierda", -_D, -_D), ("izquierda", -1.0, 0.0),
               ("arriba-izquierda", -_D, _D))      # 8 sueltas: la holgura sale de todos los lados
SUELTO_G = 0.3               # gatillo «suelto» mientras se mide el reposo
BAJA_G = 0.08                # ronda acabada = el gatillo vuelve por debajo de reposo + esto


class PasosPalanca:
    """Centro → 3 vueltas en el sentido del reloj → 3 al revés (y más si falta un trozo) → soltar en 8 direcciones →
    revisar. meter(x, y) con cada lectura en bruto de la palanca (-1..1, y hacia arriba)."""

    def __init__(self):
        self.fase = "centro"
        self.reposo, self.vueltas, self.sueltas = [], [], []
        self.movida = False          # se tocó la palanca mientras se medía el centro
        self.cx = self.cy = 0.0
        self.radios = [0.0] * TROZOS
        self.sentido = 1             # 1 = sentido del reloj, -1 = al revés
        self.vuelta = 0              # vueltas completas en el sentido actual
        self.extra = False           # ya hizo las 6 y falta algún trozo: una vuelta más
        self._giro = 0.0
        self._ang = None
        self._prev = None
        self.dir = 0                 # dirección de «soltar» (índice de DIRECCIONES)
        self.sub = "ir"              # soltar: «ir» (llévala a fondo) → «volver» (suéltala, se mide)
        self._suelta = []
        self.cal = None
        self.visto = [False] * TROZOS   # para la pantalla: trozos por los que has pasado EN ESTA vuelta
        self._vuelta_vista = 0
        self.espera = False          # hay que soltar la palanca antes de seguir (al cambiar de sentido y antes de
                                     # «soltar en 8 direcciones»): mientras, no se cuenta ni se mide nada

    # -- ayudas para la pantalla
    @property
    def progreso_centro(self):
        return min(1.0, len(self.reposo) / N_CENTRO)

    @property
    def progreso_vuelta(self):
        """Lo que va de la vuelta actual (0..1)."""
        return max(0.0, min(1.0, self._giro / (2 * math.pi) - self.vuelta))

    def verdes(self):
        return aro_verde(self.radios)

    def verdes_vista(self):
        """Lo que se ve verde en el aro: en cada vuelta empieza gris y se ilumina por donde pasas (la «vuelta extra»
        enseña lo que falta de verdad); mientras hay que soltarla, todo gris; en «soltar», los 11 trozos del lado al
        que la has llevado."""
        if self.espera:
            return [False] * TROZOS
        if self.fase == "vueltas":
            return self.verdes() if self.extra else list(self.visto)
        if self.fase == "soltar":
            if self.sub != "volver":
                return [False] * TROZOS
            _, ux, uy = DIRECCIONES[self.dir]
            c = trozo(ux, uy)
            lado = {(c + k) % TROZOS for k in range(-5, 6)}
            return [i in lado for i in range(TROZOS)]
        return self.verdes()

    def meter(self, x, y):
        if self.espera:                         # aún la tienes sujeta de la parte anterior: no cuenta nada
            if math.hypot(x - self.cx, y - self.cy) < SUELTA_R:
                self.espera, self._ang, self._prev, self._giro = False, None, None, 0.0
            return
        if self.fase == "centro":
            if self.reposo and math.hypot(x - self.reposo[0][0], y - self.reposo[0][1]) > QUIETA:
                self.reposo, self.movida = [], True
                return
            self.reposo.append((x, y))
            if len(self.reposo) >= N_CENTRO:
                self.cx, self.cy, _ = centro(self.reposo)
                self.fase = "vueltas"
        elif self.fase == "vueltas":
            self._meter_vuelta(x, y)
        elif self.fase == "soltar":
            self._meter_suelta(x, y)

    def _meter_vuelta(self, x, y):
        dx, dy = x - self.cx, y - self.cy
        d = math.hypot(dx, dy)
        self.vueltas.append((x, y))
        i = trozo(dx, dy)
        if d > self.radios[i]:
            self.radios[i] = d
        if d >= ARO_MIN:
            self.visto[i] = True
        # girando rápido, entre dos lecturas (40 por segundo) se pueden saltar trozos: se rellenan con el radio más
        # corto de las dos (nunca se mide de más), solo si el salto es pequeño
        ant = self._prev
        self._prev = (i, d)
        if ant and ant[1] >= ARO_MIN and d >= ARO_MIN:
            salto = (i - ant[0] + TROZOS // 2) % TROZOS - TROZOS // 2
            if 2 <= abs(salto) <= 4:
                paso_i = 1 if salto > 0 else -1
                for k in range(1, abs(salto)):
                    j = (ant[0] + k * paso_i) % TROZOS
                    self.radios[j] = max(self.radios[j], min(ant[1], d))
                    self.visto[j] = True
        if d < ARO_MIN:
            self._ang = None
            return
        a = math.atan2(dy, dx)
        if self._ang is not None:
            paso = (a - self._ang + math.pi) % (2 * math.pi) - math.pi
            if self.extra:
                self._giro += abs(paso)
            else:
                self._giro = max(0.0, self._giro - paso * self.sentido)   # sentido del reloj = el ángulo baja
        self._ang = a
        hechas = int(self._giro / (2 * math.pi))
        if self.extra:
            if not falta(self.radios):
                self.fase, self.espera = "soltar", True
            return
        self.vuelta = min(VUELTAS, hechas)
        if hechas > self._vuelta_vista:          # vuelta completa: el aro vuelve a gris para la siguiente
            self._vuelta_vista = hechas
            self.visto = [False] * TROZOS
            self.visto[i] = True
        if hechas >= VUELTAS:
            if self.sentido == 1:
                self.sentido, self._giro, self.vuelta = -1, 0.0, 0
                self.espera = True               # suéltala y luego, al revés
                self.visto, self._vuelta_vista = [False] * TROZOS, 0
            elif falta(self.radios):
                self.extra, self._giro = True, 0.0
            else:
                self.fase, self.espera = "soltar", True

    def _meter_suelta(self, x, y):
        nombre, ux, uy = DIRECCIONES[self.dir]
        dx, dy = x - self.cx, y - self.cy
        d = math.hypot(dx, dy)
        if self.sub == "ir":
            if d > IR_R:
                dif = abs((math.atan2(dy, dx) - math.atan2(uy, ux) + math.pi) % (2 * math.pi) - math.pi)
                if dif < IR_ANG:
                    self.sub, self._suelta = "volver", []
            return
        if d > SUELTA_R:                       # aún no la ha soltado (o la vuelve a mover)
            self._suelta = []
            return
        if self._suelta and math.hypot(x - self._suelta[0][0], y - self._suelta[0][1]) > SUELTA_QUIETA:
            self._suelta = []                  # todavía se está asentando
        self._suelta.append((x, y))
        if len(self._suelta) >= N_SUELTA:
            self.sueltas.append(self._suelta)
            self._suelta, self.sub = [], "ir"
            self.dir += 1
            if self.dir >= len(DIRECCIONES):
                self.cal = palanca(self.reposo, self.vueltas, self.sueltas, drift=True)
                self.fase = "revisar"


class PasosGatillo:
    """Reposo → 5 rondas a fondo → revisar. meter(v) con cada lectura en bruto del gatillo (0..1)."""

    def __init__(self):
        self.fase = "reposo"
        self.reposo, self.fondos = [], []
        self.movido = False
        self.base = 0.0
        self.arriba = False
        self.pico = 0.0
        self.tu_fondo = 0.0           # lo más hondo que ha llegado en las rondas (la raya «tu fondo»)
        self.floja = False            # la última ronda no llegó (no cuenta)
        self.cal = None

    @property
    def progreso_reposo(self):
        return min(1.0, len(self.reposo) / N_CENTRO)

    def meter(self, v):
        if self.fase == "reposo":
            if v > SUELTO_G:
                self.reposo, self.movido = [], True
                return
            self.reposo.append(v)
            if len(self.reposo) >= N_CENTRO:
                self.base = max(self.reposo)
                self.fase = "rondas"
        elif self.fase == "rondas":
            if not self.arriba:
                if v - self.base >= GATILLO_MIN:
                    self.arriba, self.pico = True, v
            else:
                self.pico = max(self.pico, v)
                self.tu_fondo = max(self.tu_fondo, self.pico)
                if v < self.base + BAJA_G:
                    self.arriba = False
                    self.fondos.append(self.pico)
                    if len(self.fondos) >= RONDAS:
                        self.cal = gatillo(self.reposo, self.fondos)
                        if self.cal:
                            self.fase = "revisar"
                        else:
                            self.fondos, self.floja = [], True
