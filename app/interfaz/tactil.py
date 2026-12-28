"""Apartado «Panel táctil»: el panel del mando como ratón o dividido en botones. Lógica pura.

    t = Tactil()
    zonas, (dx, dy), rueda, clics = t.paso(extras, cfg, ahora)

extras.dedos = hasta 2 de (id, x, y) en 0..1, con (0, 0) arriba a la izquierda; «Touch» en extras.botones = panel hundido.
zonas: {"Z1"…} pulsadas · dx, dy: píxeles · rueda: muescas (arriba +) · clics: {"izq", "der"} apretados ahora.
"""
import math

MODOS = ["apagado", "raton", "zonas", "clic", "juego"]
PX_PANEL = 900.0                   # píxeles al cruzar el panel despacio con velocidad 1
ACEL = [0.0, 0.25, 0.5, 0.9, 1.4]  # cuánto más lejos llega deslizando rápido
ACELERACIONES = ["Nada", "Baja", "Media", "Alta", "Máxima"]
TOQUE_S, TOQUE_D = 0.20, 0.03      # un toque: menos de esto y casi sin moverse
CLIC_S = 0.05                      # lo que dura el clic de un toque
MUESCA = 0.07                      # alto del panel por muesca de rueda
ANCHO_ALTO = 2.04                  # el panel es el doble de ancho que de alto


def zona_de(x, y, n):
    """Índice de zona (0…) de un punto, con 2 (izquierda y derecha), 4 (2 × 2) o 6 (3 × 2)."""
    col, fil = {2: (2, 1), 4: (2, 2), 6: (3, 2)}[n]
    return min(col - 1, int(x * col)) + col * min(fil - 1, int(y * fil))


class Tactil:
    def __init__(self):
        self.soltar()

    def soltar(self):
        self._antes = {}                              # id → (x, y) del informe anterior
        self._t = None
        self._toque = None                            # [id, x, y, cuándo se posó, ¿sigue valiendo?]
        self._clic_hasta = 0.0
        self._lado = None
        self._zona = None
        self._rueda = 0.0

    def paso(self, extras, cfg, ahora):
        modo = cfg.get("modo", "clic")
        hundido = "Touch" in extras.botones
        dedos = {d[0]: (d[1], d[2]) for d in extras.dedos}
        zonas, mueve, rueda, clics = set(), (0.0, 0.0), 0, set()
        if modo == "raton":
            mueve, rueda = self._deslizar(dedos, cfg, ahora)
            if cfg.get("tocar", True):
                self._tocar(dedos, hundido, ahora)
                if ahora < self._clic_hasta:
                    clics.add("izq")
            if hundido:
                if self._lado is None:                # el lado se decide al hundirlo y no cambia hasta soltar
                    x = next(iter(dedos.values()))[0] if dedos else 0.0
                    self._lado = "der" if cfg.get("clic") == "mitad" and x >= 0.5 else "izq"
                clics.add(self._lado)
            else:
                self._lado = None
        elif modo == "zonas":
            if (hundido or not cfg.get("hundir", True)) and dedos:
                primero = next(iter(dedos)) if self._zona is None or self._zona not in dedos else self._zona
                self._zona = primero
                zonas.add(f"Z{zona_de(*dedos[primero], cfg.get('zonas', 4)) + 1}")
            else:
                self._zona = None
        self._antes, self._t = dedos, ahora
        return zonas, mueve, rueda, clics

    def _deslizar(self, dedos, cfg, ahora):
        comunes = [i for i in dedos if i in self._antes]
        mismos = len(dedos) == len(self._antes) == len(comunes)        # posar o levantar un dedo no mueve nada
        if not dedos or not mismos:
            self._rueda = 0.0
            return (0.0, 0.0), 0
        if len(dedos) == 2:
            if not cfg.get("dos_dedos", True):
                return (0.0, 0.0), 0
            self._rueda -= sum(dedos[i][1] - self._antes[i][1] for i in comunes) / 2
            n = int(self._rueda / MUESCA)
            self._rueda -= n * MUESCA
            return (0.0, 0.0), n
        i = comunes[0]
        dx, dy = dedos[i][0] - self._antes[i][0], (dedos[i][1] - self._antes[i][1]) / ANCHO_ALTO
        dt = max(0.001, min(0.05, ahora - (self._t if self._t is not None else ahora)))
        rapido = math.hypot(dx, dy) / dt                                # paneles por segundo
        k = PX_PANEL * cfg.get("velocidad", 1.4) * (1 + ACEL[max(0, min(4, int(cfg.get("aceleracion", 2))))] * min(4.0, rapido))
        return (dx * k, dy * k), 0

    def _tocar(self, dedos, hundido, ahora):
        t = self._toque
        if t is None:
            if len(dedos) == 1 and not self._antes:
                i, (x, y) = next(iter(dedos.items()))
                self._toque = [i, x, y, ahora, True]
            return
        if hundido or len(dedos) > 1:
            t[4] = False
        if t[0] in dedos:
            x, y = dedos[t[0]]
            if math.hypot(x - t[1], (y - t[2]) / ANCHO_ALTO) > TOQUE_D or ahora - t[3] > TOQUE_S:
                t[4] = False
        elif not dedos:
            if t[4] and ahora - t[3] <= TOQUE_S:
                self._clic_hasta = ahora + CLIC_S
            self._toque = None
