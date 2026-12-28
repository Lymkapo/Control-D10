"""Cálculos de la pantalla «Prueba», sin ventana.

- decodificar(r): reporte de 14 bytes estilo Xbox (lo que sale al mando virtual) → botones y ejes.
- codificar(salida): lo contrario (lo usa la simulación para imitar al puente).
- BOTONES_ESTANDAR: B0–B16 en el orden estándar de los mandos (el de las webs de prueba), con nombres PS4 / Xbox.
- valores_estandar(estado): los 17 valores (0..1; B6/B7 = gatillos analógicos).
- Circularidad: 32 sectores de 11,25°, distancia máxima en cada uno y «error medio».
"""
import math

# (byte, bit) de cada botón en el reporte: los mismos que motor.BITS
BITS = {"Arriba": (2, 0x01), "Abajo": (2, 0x02), "Izq": (2, 0x04), "Der": (2, 0x08),
        "Start": (2, 0x10), "Back": (2, 0x20), "L3": (2, 0x40), "R3": (2, 0x80),
        "LB": (3, 0x01), "RB": (3, 0x02), "Guide": (3, 0x04),
        "A": (3, 0x10), "B": (3, 0x20), "X": (3, 0x40), "Y": (3, 0x80)}

# (índice, clave, nombre PS4, nombre Xbox)
BOTONES_ESTANDAR = [(0, "A", "✕", "A"), (1, "B", "○", "B"), (2, "X", "□", "X"), (3, "Y", "△", "Y"),
                    (4, "LB", "L1", "LB"), (5, "RB", "R1", "RB"), (6, "LT", "L2", "LT"), (7, "RT", "R2", "RT"),
                    (8, "Back", "Share", "Back"), (9, "Start", "Options", "Start"), (10, "L3", "L3", "LS"),
                    (11, "R3", "R3", "RS"), (12, "Arriba", "↑", "↑"), (13, "Abajo", "↓", "↓"),
                    (14, "Izq", "←", "←"), (15, "Der", "→", "→"), (16, "Guide", "PS", "Guide")]


def _i16(r, i):
    return int.from_bytes(r[i:i + 2], "little", signed=True)


def _eje(v):
    """int16 → -1..1 (el -32768 también da -1)."""
    return max(-1.0, v / 32767)


def decodificar(r):
    """14 bytes → {botones (set), lt, rt (0..1), lx, ly, rx, ry (-1..1, Y positiva = arriba)}. None si no vale."""
    if not r or len(r) < 14:
        return None
    return {"botones": {k for k, (i, bit) in BITS.items() if r[i] & bit},
            "lt": r[4] / 255, "rt": r[5] / 255,
            "lx": _eje(_i16(r, 6)), "ly": _eje(_i16(r, 8)), "rx": _eje(_i16(r, 10)), "ry": _eje(_i16(r, 12))}


def codificar(botones, lt, rt, lx, ly, rx, ry):
    """Lo contrario de decodificar (igual que puente_nuevo.reporte)."""
    r = bytearray(14)
    r[1] = 0x14
    for b in botones:
        if b in BITS:
            i, bit = BITS[b]
            r[i] |= bit
    r[4] = max(0, min(255, int(round(lt * 255))))
    r[5] = max(0, min(255, int(round(rt * 255))))
    for off, v in ((6, lx), (8, ly), (10, rx), (12, ry)):
        r[off:off + 2] = max(-32768, min(32767, int(round(v * 32767)))).to_bytes(2, "little", signed=True)
    return bytes(r)


def valores_estandar(est):
    """[(índice, clave, valor 0..1)] de B0–B16. Los gatillos van en analógico."""
    out = []
    for i, k, _p, _x in BOTONES_ESTANDAR:
        if k == "LT":
            v = est["lt"]
        elif k == "RT":
            v = est["rt"]
        else:
            v = 1.0 if k in est["botones"] else 0.0
        out.append((i, k, v))
    return out


def nombre_estandar(clave, tipo):
    for _i, k, p, x in BOTONES_ESTANDAR:
        if k == clave:
            return p if tipo == "ps4" else x
    return clave


def dec(v, n=5):
    """Número con coma decimal y signo menos tipográfico: 0,83875 / −0,12000."""
    return f"{v:.{n}f}".replace(".", ",").replace("-", "−")


# ================================================================================================ circularidad
SECTORES = 32
MINIMO = 0.2            # solo cuentan las muestras lejos del centro
TOLERANCIA = 0.03       # ±3 % del borde = «en el borde»


class Circularidad:
    """Distancia máxima del stick en cada uno de los 32 sectores (de 11,25°)."""

    def __init__(self):
        self.borrar()

    def borrar(self):
        self.maximo = [0.0] * SECTORES
        self.muestras = 0

    def anadir(self, x, y):
        d = math.hypot(x, y)
        if d <= MINIMO:
            return False
        ang = math.atan2(y, x) % (2 * math.pi)
        s = int(ang / (2 * math.pi / SECTORES)) % SECTORES
        if d > self.maximo[s]:
            self.maximo[s] = d
        self.muestras += 1
        return True

    def sectores_con_datos(self):
        return [m for m in self.maximo if m > 0]

    def error_medio(self):
        """Raíz de la media de (1 − máx)² en %, sobre los sectores que ya tienen datos (None si ninguno)."""
        ms = self.sectores_con_datos()
        if not ms:
            return None
        return math.sqrt(sum((1 - m) ** 2 for m in ms) / len(ms)) * 100

    @staticmethod
    def color(m):
        """«borde» (llega justo), «corto» (no llega) o «pasa» (se pasa del círculo); None sin datos."""
        if m <= 0:
            return None
        if m < 1 - TOLERANCIA:
            return "corto"
        if m > 1 + TOLERANCIA:
            return "pasa"
        return "borde"
