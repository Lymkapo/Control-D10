"""Lo que le pasa a una palanca entre el mando y el juego (zona muerta, curva, sensibilidad, antitemblor…).

La interfaz lo usa para la vista previa; el motor real usará esta misma función, así lo que se ve es lo que hay.
Entrada y salida en -1..1 (x a la derecha, y hacia arriba).
"""
import math

CURVAS = ["lineal", "concava", "s", "personalizada"]
ANTITEMBLOR_MS = [0, 4, 8, 16]          # Apagado, Bajo, Medio, Alto (constante de tiempo del suavizado)


def curva(t, cfg):
    """t (0..1, ya sin zonas muertas) → 0..1 según el tipo de curva."""
    tipo = cfg.get("curva", "lineal")
    c = cfg.get("curvatura", 50) / 100
    if tipo == "concava":                       # empieza suave, acaba rápido (más precisión al apuntar fino)
        return t ** (1 + 2 * c)
    if tipo == "s":                             # suave en el centro y al final
        p = 1 + 2 * c
        return t ** p / (t ** p + (1 - t) ** p) if 0 < t < 1 else t
    if tipo == "personalizada":                 # tramos rectos entre (0,0), 4 puntos y (1,1)
        ys = [0.0] + list(cfg.get("puntos", [0.2, 0.4, 0.6, 0.8])) + [1.0]
        n = len(ys) - 1
        i = min(int(t * n), n - 1)
        u = t * n - i
        return ys[i] + (ys[i + 1] - ys[i]) * u
    return t


def magnitud(r, cfg):
    """Distancia al centro (0..1) → lo que recibe el juego (0..1). Es la línea de la gráfica."""
    dz_in = cfg.get("dz_in", 5) / 100
    dz_out = max(dz_in + 0.01, cfg.get("dz_out", 96) / 100)
    if r <= dz_in:
        return 0.0
    t = min(1.0, (r - dz_in) / (dz_out - dz_in))
    t = curva(t, cfg)
    am = cfg.get("antimuerta", 0) / 100
    if t > 0:
        t = am + (1 - am) * t
    return min(1.0, t * cfg.get("sens", 100) / 100)


SUAVIDAD_MS = 3                         # filtrado hacia «Suavidad»: cada nivel (1–10) añade 3 ms al suavizado
VIBRACION_MAX = 0.05                    # filtrado hacia «Vibración»: nivel 10 = círculo de 5 % de radio
VIBRACION_HZ = 25                       # vueltas por segundo de la micro-vibración
REBOTE_LEJOS = 0.5                      # anti-rebote: el stick estaba lejos del centro (≥ 50 %)…
REBOTE_S = 0.045                        # …y en menos de 45 ms aparece al lado contrario → era el rebote: se ignora


def filtros_activos(cfg):
    """«Filtros del stick» (antitemblor + filtrado) solo cuentan con su interruptor encendido (en ESE perfil)."""
    return bool(cfg.get("filtros"))


def tau_suavizado(cfg):
    """Constante de tiempo total del suavizado (s): antitemblor + la parte «Suavidad» del filtrado."""
    if not filtros_activos(cfg):
        return 0.0
    ms = ANTITEMBLOR_MS[min(3, max(0, int(cfg.get("antitemblor", 0))))]
    f = int(cfg.get("filtrado", 0))
    if f < 0:
        ms += -f * SUAVIDAD_MS
    return ms / 1000


def vibracion_stick(cfg):
    """Radio de la micro-vibración (0..VIBRACION_MAX) o 0."""
    f = int(cfg.get("filtrado", 0)) if filtros_activos(cfg) else 0
    return VIBRACION_MAX * min(10, f) / 10 if f > 0 else 0.0


def medir(muestras, corregir_centro=True):
    """«Medir mi stick»: muestras (x, y) del stick quieto → dict con centro (cx, cy), temblor (radio alrededor del
    centro que cubre el 98 % de las muestras) y la zona muerta interior recomendada en % (pasos de 0,1).
    Con el centro corregido, la zona solo tiene que tapar el temblor; si no, también la desviación del centro."""
    if not muestras:
        return None
    n = len(muestras)
    cx = sum(p[0] for p in muestras) / n
    cy = sum(p[1] for p in muestras) / n
    dist = sorted(math.hypot(x - cx, y - cy) for x, y in muestras)
    temblor = dist[min(n - 1, int(n * 0.98))]
    alcance = temblor + (0.0 if corregir_centro else math.hypot(cx, cy))
    dz = math.ceil((alcance * 1.15 + 0.003) * 1000) / 10          # % con un decimal, hacia arriba
    return {"cx": cx, "cy": cy, "temblor": temblor, "dz": max(0.5, min(30.0, dz)), "n": n}


CI_MARGENES = (3, 6)  # «Margen» del centro inteligente que se puede elegir (%); de fábrica el primero
CI_BANDA = 0.006      # la palanca suelta tiembla menos que esto (de punta a punta)
CI_SALIDA = 0.006     # en reposo: alejarse más que esto del centro = la estás moviendo
CI_QUIETA_S = 0.06    # quieta 60 ms dentro del margen tras volver hacia el centro → está suelta: al centro
CI_SUJETA_S = 0.25    # quieta dentro del margen sin haber vuelto hacia el centro (la sujetas inclinada): 250 ms
CI_VUELTA = 0.008     # «volver hacia el centro» = acercarse al menos esto desde lo más lejos que llegó
CI_LEJOS = 0.5        # suelta de golpe = estaba a ≥ 50 %…
CI_SNAP_S = 0.12      # …y en menos de 120 ms vuelve dentro del margen (el muelle la devuelve de golpe)
CI_ASIENTA_MAX = 0.2  # tras esa suelta la salida va a 0; si en 0,2 s no se queda quieta (la tocas), deja de esperar
CI_SIGUE_S = 0.25     # en reposo el centro sigue despacio a la palanca (por si se va moviendo muy poco a poco)


def margen_ci(cfg):
    """Margen del centro inteligente (0..1) según «ci_margen» (%)."""
    m = cfg.get("ci_margen", CI_MARGENES[0])
    return (m if m in CI_MARGENES else CI_MARGENES[0]) / 100


class CentroInteligente:
    """Lleva la palanca al centro cada vez que la sueltas. Las palancas no vuelven siempre al mismo sitio (en el D10
    entre 0 y 3 %) y tiemblan un poco: con una zona muerta fija habría que tapar todo eso.

    Suelta = quieta (solo el temblor) dentro del «margen» (3 o 6 % alrededor del centro de fábrica): ese sitio pasa
    a ser el centro y la salida se queda en 0 justa mientras siga así. Si vuelve de golpe desde lejos, la salida va
    a 0 al instante (tapa también el rebote del muelle). Para no cortarte al apuntar fino: si NO ha vuelto hacia el
    centro (la sujetas inclinada), tiene que estar quieta 250 ms en vez de 60. Al moverla más que el temblor, sale
    del reposo y la salida empieza desde ese centro (sin saltos). Fuera del margen nunca toca nada.
    Coste fijo por muestra (sin listas): vale para 1000 lecturas por segundo."""

    def __init__(self, inicial=(0.0, 0.0), margen=CI_MARGENES[0] / 100):
        self.c = (float(inicial[0]), float(inicial[1]))
        self.margen = margen
        self.reposo = False              # suelta y quieta: la salida es 0
        self.asentando = False           # acaba de volver de golpe desde lejos: salida 0 mientras se calma
        self.t_lejos = -9.0
        self.pendiente = False           # estuvo lejos y aún no ha vuelto
        self.dir = (0.0, 0.0)            # dirección en la que estaba lejos
        self.t_suelta = 0.0
        self.r_pico = 0.0                # lo más lejos que ha llegado desde la última vez en reposo
        self.tm = None
        self._tramo(0.0, 0.0, -9.0)

    def _tramo(self, x, y, t):
        """Empieza un tramo «quieta» en esta muestra."""
        self.t0 = t
        self.mnx = self.mxx = x
        self.mny = self.mxy = y
        self.sx, self.sy, self.n = x, y, 1

    def actualizar(self, x, y, t):
        """Muestra en bruto (-1..1, sin invertir) → True si la salida debe ser 0 (suelta)."""
        mnx, mxx = min(self.mnx, x), max(self.mxx, x)
        mny, mxy = min(self.mny, y), max(self.mxy, y)
        if mxx - mnx > CI_BANDA or mxy - mny > CI_BANDA:
            self._tramo(x, y, t)
        else:
            self.mnx, self.mxx, self.mny, self.mxy = mnx, mxx, mny, mxy
            self.sx += x
            self.sy += y
            self.n += 1
        dt = 0.0 if self.tm is None else max(0.0, t - self.tm)
        self.tm = t
        r = math.hypot(x, y)
        mg = self.margen
        if r >= CI_LEJOS:
            self.t_lejos, self.pendiente = t, True
            self.dir = (x / r, y / r)
        elif self.pendiente and t - self.t_lejos <= CI_SNAP_S and (
                r < mg or (t - self.t_lejos <= REBOTE_S and x * self.dir[0] + y * self.dir[1] < 0)):
            self.pendiente, self.asentando, self.t_suelta = False, True, t   # suelta (o su rebote al otro lado)
        if self.reposo:
            cx, cy = self.c
            if r >= mg or math.hypot(x - cx, y - cy) > CI_SALIDA:
                self.reposo = False              # la estás moviendo
                self.r_pico = r
            else:
                a = 1 - math.exp(-dt / CI_SIGUE_S)
                self.c = (cx + (x - cx) * a, cy + (y - cy) * a)
                return True
        else:
            self.r_pico = max(self.r_pico, r)
        quieta = t - self.t0
        if r < mg and quieta >= CI_QUIETA_S:
            volvio = self.asentando or self.r_pico - r >= CI_VUELTA
            if volvio or quieta >= CI_SUJETA_S:
                self.c = (self.sx / self.n, self.sy / self.n)
                self.reposo, self.asentando, self.r_pico = True, False, r
                return True
        if self.asentando:                       # el rebote del muelle puede salir del margen: se sigue esperando
            if t - self.t_suelta > CI_ASIENTA_MAX or (r >= mg and t - self.t_suelta > REBOTE_S):
                self.asentando = False           # pasado el rebote sigue lejos (o no se calma): la estás moviendo
        return self.asentando


class Palanca:
    """Procesa una palanca muestra a muestra (guarda el estado del suavizado y del anti-rebote).

    Orden: centro inteligente → invertir → rotación → recorrido → zonas/curva/sensibilidad → escala X/Y →
    cuadrado → anti-rebote → filtros (suavizado + micro-vibración). `self.r` = distancia al centro de la entrada (para «Botón a fondo»)."""

    def __init__(self):
        self.sx = self.sy = 0.0
        self.t = None
        self.r = 0.0
        self.lejos = None                # anti-rebote: (dirección x, y, momento) la última vez que estuvo lejos
        self.ci = None                   # centro inteligente (se crea al usarlo, con el centro medido de inicio)
        self.ci_ini = None

    def procesar(self, x, y, cfg, ahora):
        asentando = False
        if cfg.get("centro_int", False):
            ini = tuple(cfg.get("centro") or (0.0, 0.0))
            if self.ci is None or ini != self.ci_ini:      # al medir / borrar la medición se empieza de ahí
                self.ci, self.ci_ini = CentroInteligente(ini), ini
            self.ci.margen = margen_ci(cfg)
            asentando = self.ci.actualizar(x, y, ahora)
            cx, cy = self.ci.c
            x, y = x - cx, y - cy
        if cfg.get("inv_x"):
            x = -x
        if cfg.get("inv_y"):
            y = -y
        rot = cfg.get("rotacion", 0)
        if rot:
            x, y = rotar(x, y, rot)
        r = math.hypot(x, y)
        self.r = r
        recorrido = cfg.get("recorrido", "circulo")
        if recorrido != "bruto" and r > 1:
            x, y, r = x / r, y / r, 1.0
        if r > 0:
            m = magnitud(min(r, 1.0), cfg)
            ox, oy = x / r * m, y / r * m
        else:
            ox = oy = 0.0
        ex, ey = cfg.get("escala_x", 100), cfg.get("escala_y", 100)
        if ex != 100 or ey != 100:
            ox = max(-1.0, min(1.0, ox * ex / 100))
            oy = max(-1.0, min(1.0, oy * ey / 100))
        if recorrido == "cuadrado":
            ox, oy = a_cuadrado(ox, oy)
        if asentando:                             # acabas de soltarla: el rebote del muelle no llega al juego
            ox = oy = 0.0
        if cfg.get("anti_rebote"):
            ox, oy = self._anti_rebote(x, y, r, ox, oy, ahora)
        tau = tau_suavizado(cfg)
        if tau and self.t is not None and (ox or oy):
            a = 1 - math.exp(-max(0.0, ahora - self.t) / tau)
            ox, oy = self.sx + (ox - self.sx) * a, self.sy + (oy - self.sy) * a
        self.t, self.sx, self.sy = ahora, ox, oy
        amp = vibracion_stick(cfg)
        if amp and (ox or oy):                    # solo mientras se usa el stick (en reposo no se mueve solo)
            ang = 2 * math.pi * VIBRACION_HZ * ahora
            ox = max(-1.0, min(1.0, ox + amp * math.cos(ang)))
            oy = max(-1.0, min(1.0, oy + amp * math.sin(ang)))
        return ox, oy

    def _anti_rebote(self, x, y, r, ox, oy, ahora):
        """Al soltar el stick de golpe, el muelle lo pasa un instante al lado contrario: eso no llega al juego."""
        if r >= REBOTE_LEJOS:
            self.lejos = (x / r, y / r, ahora)
            return ox, oy
        if self.lejos and (ox or oy):
            dx, dy, t0 = self.lejos
            if ahora - t0 <= REBOTE_S and x * dx + y * dy < 0:
                return 0.0, 0.0
        return ox, oy


def rotar(x, y, grados):
    """Gira el punto «grados» como las agujas del reloj (y hacia arriba)."""
    a = math.radians(grados)
    c, s = math.cos(a), math.sin(a)
    return x * c + y * s, -x * s + y * c


def a_cuadrado(x, y):
    """Del círculo al cuadrado: en las diagonales llega a fondo en los dos ejes (lo que ve el juego)."""
    m = max(abs(x), abs(y))
    if m <= 0:
        return 0.0, 0.0
    k = math.hypot(x, y) / m
    return max(-1.0, min(1.0, x * k)), max(-1.0, min(1.0, y * k))


DIAG_DEFECTO = 45                       # ancho de las diagonales de «Cruceta» y «W A S D» (grados)
UMBRAL_DIRECCION = 0.5                  # Cruceta / W A S D: desde aquí (50 %) cuenta la dirección


def direcciones(ox, oy, diag=DIAG_DEFECTO):
    """Palanca → direcciones de la cruceta. Cada recta ocupa 90° − diag y cada diagonal «diag» grados
    (0 = sin diagonales, 45 = las 8 iguales, 90 = solo diagonales salvo justo en los ejes)."""
    dirs = set()
    if math.hypot(ox, oy) < UMBRAL_DIRECCION:
        return dirs
    mitad = 45 + max(0, min(90, diag)) / 2
    ang = math.degrees(math.atan2(oy, ox)) % 360
    for centro, d in ((0, "Der"), (90, "Arriba"), (180, "Izq"), (270, "Abajo")):
        if abs((ang - centro + 180) % 360 - 180) < mitad:
            dirs.add(d)
    return dirs


def como_salida(ox, oy, modo, diag=DIAG_DEFECTO):
    """Lo que manda la palanca según «funciona como»: dict con stick / cruceta / teclas / raton."""
    if modo == "cruceta" or modo == "wasd":
        dirs = direcciones(ox, oy, diag)
        if modo == "cruceta":
            return {"cruceta": dirs}
        teclas = {{"Arriba": "W", "Izq": "A", "Abajo": "S", "Der": "D"}[d] for d in dirs}
        if math.hypot(ox, oy) >= 0.95 and teclas:
            teclas.add("Shift")
        return {"teclas": teclas}
    if modo == "raton":
        return {"raton": (ox, oy)}
    return {"stick": (ox, oy)}


# ------------------------------------------------------------------------------------------------ gatillos
RAPIDEZ_DELTA = [0.10, 0.05, 0.02]      # disparo adaptativo: cuánto hay que aflojar / volver a apretar


def gatillo_magnitud(v, cfg):
    """Recorrido del gatillo (0..1) → lo que recibe el juego (0..1), sin contar el modo de disparo."""
    return magnitud(v, {**cfg, "dz_in": cfg.get("inicio", 0), "dz_out": cfg.get("maximo", 100), "sens": 100})


def etapa(v, cfg):
    """Gatillo de dos etapas: 0 = suelto, 1 = media pulsación, 2 = a fondo (desde «etapa_punto» %)."""
    inicio = max(cfg.get("inicio", 0) / 100, 0.05)
    if v >= cfg.get("etapa_punto", 80) / 100:
        return 2
    return 1 if v > inicio else 0


def salida_etapas(v, cfg):
    """Botones del mando virtual que manda el gatillo de dos etapas con el recorrido v (0..1)."""
    e = etapa(v, cfg)
    if e == 0:
        return set()
    media = set(cfg.get("etapa_media") or [])
    if e == 1:
        return media
    fondo = set(cfg.get("etapa_fondo") or [])
    return fondo | media if cfg.get("etapa_sigue", True) else fondo


class Gatillo:
    """Procesa un gatillo muestra a muestra (el disparo adaptativo necesita recordar el pico y el valle)."""

    def __init__(self):
        self.on = False
        self.pico = self.valle = 0.0

    def procesar(self, v, cfg):
        """Devuelve (salida 0..1, disparando)."""
        inicio = cfg.get("inicio", 0) / 100
        if cfg.get("como_boton"):
            self.on = v > max(inicio, 0.02)
            return (1.0 if self.on else 0.0), self.on
        modo = cfg.get("disparo", "normal")
        if modo == "fijo":
            self.on = v >= cfg.get("punto", 30) / 100
            return (1.0 if self.on else 0.0), self.on
        if modo == "adaptativo":
            d = RAPIDEZ_DELTA[min(2, max(0, int(cfg.get("rapidez", 1))))]
            if v <= max(inicio, 0.02):
                self.on, self.valle = False, v
            elif self.on:
                self.pico = max(self.pico, v)
                if v < self.pico - d:
                    self.on, self.valle = False, v
            else:
                self.valle = min(self.valle, v)
                if v > self.valle + d:
                    self.on, self.pico = True, v
            return (1.0 if self.on else 0.0), self.on
        m = gatillo_magnitud(v, cfg)
        self.on = m > 0
        return m, self.on
