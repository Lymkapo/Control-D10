"""Apartado «Movimiento»: lo que hace el giroscopio (ratón, palanca, volante) y el flick stick. Lógica pura.

    m = Movimiento()
    palancas, (dx, dy) = m.paso(extras, (lx, ly, rx, ry), cfg, dt, ahora, pulsados)
    m.recalibrar() · m.calibrado · m.avance (0..1 mientras mide)

extras.giro en °/s: cabeceo (morro arriba +), guiñada (a la izquierda +), alabeo (a la derecha +); extras.acel en g.
dx, dy: píxeles del ratón (con decimales: quien lo usa guarda el resto). Nada depende de cuántos informes por segundo
manda el mando: se integra con el tiempo de cada uno.
"""
import math

MODOS = ["apagado", "raton", "palanca", "volante", "juego"]
PX_GRADO = 10.0                    # píxeles por grado con sensibilidad 1
DT_MAX = 0.05                      # una pausa más larga entre informes no cuenta entera (la mira no salta)
MEDIR = 3.0                        # s quieto para medir el desvío
MOVIDO, LEJOS = 4.0, 25.0          # °/s: si varía más de esto se está moviendo; un desvío mayor que LEJOS no es desvío
TEMBLOR = 0.6                      # °/s: por debajo se va apagando (la mano nunca está quieta del todo)
SUAVE = [0.0, 0.012, 0.025, 0.045, 0.08]     # s de cada nivel de suavizado
SUAVES = ["Nada", "Bajo", "Medio", "Alto", "Máximo"]
GRADOS_PALANCA = 150.0             # «Como palanca»: °/s que llevan el stick al tope con sensibilidad 1
VUELTA = 360 * PX_GRADO            # píxeles de una vuelta entera si no se ha medido
FLICK_ON, FLICK_OFF = 0.85, 0.6


def _signo(v):
    return (v > 0) - (v < 0)


class Movimiento:
    def __init__(self):
        self.desvio = (0.0, 0.0, 0.0)
        self.calibrado = False
        self.angulo = 0.0                             # volante: grados inclinado (derecha +)
        self.eje = 0.0                                # volante: lo que manda ahora (-1..1)
        self.giro = (0.0, 0.0, 0.0)                   # giro sin desvío, para enseñarlo
        self.encendido = True                         # «R1 enciende / apaga»
        self._boton = False
        self._v = (0.0, 0.0)
        self._flick = None                            # [grados que faltan, s que faltan, último ángulo del stick]
        self.flick_giro = 0.0                         # para el dibujo: grados del último flick
        self.recalibrar()

    # ---------------------------------------------------------------- desvío
    def recalibrar(self):
        """Mide 3 s con el mando quieto; si se mueve, vuelve a empezar. Mientras, vale el desvío de antes."""
        self._medida, self.avance = None, 0.0

    @property
    def midiendo(self):
        return self.avance < 1.0

    def _medir(self, g, dt):
        m = self._medida
        if m is None:
            m = self._medida = [0.0, list(g), list(g), [0.0, 0.0, 0.0]]
        for i in range(3):
            m[1][i], m[2][i] = min(m[1][i], g[i]), max(m[2][i], g[i])
            m[3][i] += g[i] * dt
        m[0] += dt
        if any(b - a > MOVIDO for a, b in zip(m[1], m[2])) or any(abs(x) > LEJOS for x in g):
            self._medida, self.avance = None, 0.0
            return
        self.avance = min(1.0, m[0] / MEDIR)
        if m[0] >= MEDIR:
            self.desvio = tuple(x / m[0] for x in m[3])
            self.calibrado, self.avance = True, 1.0

    # ---------------------------------------------------------------- un informe
    def paso(self, extras, palancas, cfg, dt, ahora=None, pulsados=frozenset()):
        dt = max(0.0, min(DT_MAX, dt))
        g = extras.giro
        if g is not None and dt > 0:
            if self.midiendo:
                self._medir(g, dt)
            g = tuple(x - d for x, d in zip(g, self.desvio))
            f = min(1.0, math.sqrt(sum(x * x for x in g)) / TEMBLOR)
            self.giro = g = tuple(x * f for x in g)
        modo = cfg.get("modo", "apagado")
        if modo in ("apagado", "juego"):
            self._flick, self._v, self.eje = None, (0.0, 0.0), 0.0
            return palancas, (0.0, 0.0)
        boton = cfg.get("boton", "RB") in pulsados
        if boton and not self._boton:
            self.encendido = not self.encendido if cfg.get("cuando") == "alterna" else self.encendido
        self._boton = boton
        activo = {"pulsado": boton, "alterna": self.encendido}.get(cfg.get("cuando"), True)
        lx, ly, rx, ry = palancas
        dx = dy = 0.0
        if g is None:                                 # sin giroscopio (mando callado o en informe simple): nada se queda girando
            self._v = (0.0, 0.0)
        if modo == "volante":
            lx, ly, rx, ry = self._volante(extras, cfg, dt, activo, lx, ly, rx, ry)
        elif g is not None and dt > 0:
            lado = -g[1] if cfg.get("lados", "girar") == "girar" else g[2]           # a la derecha +
            v = (lado * cfg.get("sens_h", 1.8), g[0] * cfg.get("sens_v", 1.5) * (-1 if cfg.get("inv_v") else 1)) if activo else (0.0, 0.0)
            tau = SUAVE[max(0, min(len(SUAVE) - 1, int(cfg.get("suavizado", 1))))]
            a = dt / (tau + dt)
            self._v = v = (self._v[0] + (v[0] - self._v[0]) * a, self._v[1] + (v[1] - self._v[1]) * a)
            if modo == "raton":
                dx, dy = v[0] * PX_GRADO * dt, -v[1] * PX_GRADO * dt                 # morro arriba = mira arriba
        if modo == "palanca":
            rx, ry = _sumar(rx, ry, self._v[0] / GRADOS_PALANCA, self._v[1] / GRADOS_PALANCA)
        fl = cfg.get("flick") or {}
        if fl.get("activo"):
            dx += self._flick_stick(rx, ry, fl, dt)
            rx, ry = 0.0, 0.0 if fl.get("solo_girar") else ry
        else:
            self._flick = None
        return (lx, ly, rx, ry), (dx, dy)

    # ---------------------------------------------------------------- volante
    def _volante(self, extras, cfg, dt, activo, lx, ly, rx, ry):
        if extras.acel is not None:
            ax, ay, az = extras.acel
            arriba = math.hypot(ay, az) * (1 if ay - az >= 0 else -1)                # plano o de pie, como se coja
            ang = math.degrees(math.atan2(-ax, arriba)) if ax or arriba else 0.0
            if abs(ang) > 120 and self.angulo and _signo(ang) != _signo(self.angulo) and abs(self.angulo) > 60:
                ang = _signo(self.angulo) * 180.0                                    # pasó de media vuelta: sigue al tope
            a = dt / (0.03 + dt) if dt else 1.0
            self.angulo += (ang - self.angulo) * a
        else:
            self.angulo = 0.0
        v = cfg.get("volante") or {}
        zona, tope = v.get("zona", 3), max(10, v.get("giro_max", 90))
        m = abs(self.angulo)
        self.eje = _signo(self.angulo) * max(0.0, min(1.0, (m - zona) / max(1, tope - zona))) if activo and m > zona else 0.0
        if v.get("eje", "lx") == "rx":
            return lx, ly, max(-1.0, min(1.0, rx + self.eje)), ry
        return max(-1.0, min(1.0, lx + self.eje)), ly, rx, ry

    # ---------------------------------------------------------------- flick stick
    def _flick_stick(self, x, y, cfg, dt):
        """El stick derecho empujado a fondo gira la cámara hacia ese lado; girándolo en círculo, da la vuelta."""
        m = math.hypot(x, y)
        px = (cfg.get("vuelta") or VUELTA) / 360
        if self._flick is None:
            if m < FLICK_ON:
                return 0.0
            a = math.degrees(math.atan2(x, y))                                        # 0 = arriba, derecha +
            self._flick, self.flick_giro = [a, max(0.001, cfg.get("tiempo", 0.10)), a], a
        elif m < FLICK_OFF:                                                           # al soltar no se deshace
            self._flick = None
            return 0.0
        f = self._flick
        out = 0.0
        if f[1] > 0:
            parte = min(1.0, dt / f[1])
            out = f[0] * parte
            f[0] -= out
            f[1] -= dt
        a = math.degrees(math.atan2(x, y))
        d = (a - f[2] + 180) % 360 - 180
        f[2] = a
        self.flick_giro += d
        return (out + d) * px


def _sumar(x, y, dx, dy):
    """Suma sin salirse del círculo."""
    x, y = x + dx, y + dy
    m = math.hypot(x, y)
    return (x / m, y / m) if m > 1 else (x, y)


class Restos:
    """Píxeles con decimales → enteros, sin perder lo que sobra."""

    def __init__(self):
        self.x = self.y = 0.0

    def __call__(self, dx, dy):
        self.x += dx
        self.y += dy
        ix, iy = int(self.x), int(self.y)
        self.x -= ix
        self.y -= iy
        return ix, iy
