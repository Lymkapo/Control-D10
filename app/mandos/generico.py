"""Mandos que la app no conoce: se leen con lo que ellos mismos declaran a Windows (su descriptor HID) y un «mapa» que
dice qué es cada cosa. El mapa lo hace el usuario una vez con el asistente.

    crudo = {"ejes": {nombre: valor}, "botones": {1, 2…}}                 lo que da el mando ahora
    declarado = {"ejes": {nombre: (mínimo, máximo)}, "botones": [1, 2…]}  lo que dice que tiene
    mapa = {"A": ["boton", 1], "LT": ["eje", "Freno", reposo, tope], "Arriba": ["cruz", "Cruceta", 0],
            "LX": ["eje", "X", izquierda, centro, derecha], "LY": ["eje", "Y", arriba, centro, abajo], "M3": None…}
    None = el mando no lo tiene · si falta la clave = aún no se sabe
Solo se lee: a estos mandos no se les manda nada.
"""
import ctypes
import ctypes.wintypes as w
import struct
import time

import xinput_d10
from mandos import hid_win
from mandos.extras import Extras, Lector

BIEN = 0x00110000                                    # HIDP_STATUS_SUCCESS
EJES = {0x30: "X", 0x31: "Y", 0x32: "Z", 0x33: "Rx", 0x34: "Ry", 0x35: "Rz", 0x36: "Deslizador", 0x37: "Dial", 0x38: "Rueda",
        0x39: "Cruceta", 0xBA: "Timón", 0xBB: "Potencia", 0xC4: "Acelerador", 0xC5: "Freno"}
BITS = {"A": 0x1000, "B": 0x2000, "X": 0x4000, "Y": 0x8000, "LB": 0x0100, "RB": 0x0200, "Back": 0x0020, "Start": 0x0010, "L3": 0x0040,
        "R3": 0x0080, "Guide": 0x0400, "Arriba": 1, "Abajo": 2, "Izq": 4, "Der": 8}
MAS = ("M1", "M2", "M3", "M4")
NEUTRO = xinput_d10.reporte14(0, 0, 0, 0, 0, 0, 0)


class Descriptor:
    """Lo que el mando declara, y cómo sacar sus valores de un informe."""

    def __init__(self, h):
        hid = self.hid = hid_win.hid
        hid.HidP_GetValueCaps.argtypes = hid.HidP_GetButtonCaps.argtypes = [ctypes.c_int, w.LPVOID, ctypes.POINTER(w.USHORT), w.LPVOID]
        hid.HidP_GetUsageValue.argtypes = [ctypes.c_int, w.USHORT, w.USHORT, w.USHORT, ctypes.POINTER(w.ULONG), w.LPVOID, w.LPVOID, w.ULONG]
        hid.HidP_GetUsages.argtypes = [ctypes.c_int, w.USHORT, w.USHORT, w.LPVOID, ctypes.POINTER(w.ULONG), w.LPVOID, w.LPVOID, w.ULONG]
        self.pp = w.LPVOID()
        if not hid.HidD_GetPreparsedData(h, ctypes.byref(self.pp)):
            raise OSError("el mando no se describe")
        caps = (w.USHORT * 32)()
        hid.HidP_GetCaps(self.pp, ctypes.cast(caps, ctypes.POINTER(hid_win._Caps)))
        self.ejes, self.grupos, numeros = [], [], set()
        for n, fn in ((caps[24], hid.HidP_GetValueCaps), (caps[23], hid.HidP_GetButtonCaps)):
            if not n:
                continue
            buf, cuantos = (ctypes.c_ubyte * (72 * n))(), w.USHORT(n)
            fn(0, buf, ctypes.byref(cuantos), self.pp)
            for i in range(cuantos.value):
                self._capacidad(bytes(buf[72 * i:72 * i + 72]), fn is hid.HidP_GetButtonCaps, numeros)
        self.declarado = {"ejes": {n: (a, b) for n, *_, a, b in self.ejes}, "botones": sorted(numeros)}

    def _capacidad(self, c, boton, numeros):
        pag, rid, link = struct.unpack_from("<H", c)[0], c[2], struct.unpack_from("<H", c, 6)[0]
        umin, umax = struct.unpack_from("<HH", c, 56)
        umax = umax if c[12] else umin
        if boton:
            if pag == 9 and umin:
                numeros.update(range(umin, min(umax, umin + 63) + 1))
                self.grupos.append((pag, link))
            return
        bits, (lmin, lmax) = struct.unpack_from("<H", c, 18)[0], struct.unpack_from("<ii", c, 40)
        if pag not in (1, 2) or bits > 32:
            return
        if lmax <= lmin:                             # hay mandos que declaran mal el máximo (sale negativo)
            lmax = (1 << bits) - 1
        for u in range(umin, min(umax, umin + 15) + 1):
            if u not in EJES:
                continue
            nombre, n = EJES[u], 2
            while any(nombre == e[0] for e in self.ejes):
                nombre, n = f"{EJES[u]} {n}", n + 1
            self.ejes.append((nombre, pag, link, u, bits, lmin, lmax))

    def crudo(self, d, antes=None):
        """Los valores del informe d. Lo que ese informe no trae se queda como estaba (mandos con varios informes)."""
        ejes = dict(antes["ejes"]) if antes else {}
        b = ctypes.create_string_buffer(d, len(d))
        for nombre, pag, link, u, bits, lmin, _ in self.ejes:
            v = w.ULONG()
            if self.hid.HidP_GetUsageValue(0, pag, link, u, ctypes.byref(v), self.pp, b, len(d)) == BIEN:
                x = v.value
                if lmin < 0 and x >> (bits - 1) & 1:
                    x -= 1 << bits
                ejes[nombre] = x
        bot, vale = set(), False
        for pag, link in dict.fromkeys(self.grupos):
            us, n = (w.USHORT * 128)(), w.ULONG(128)
            if self.hid.HidP_GetUsages(0, pag, link, us, ctypes.byref(n), self.pp, b, len(d)) == BIEN:
                bot |= set(us[:n.value])
                vale = True
        return {"ejes": ejes, "botones": bot if vale or not antes else set(antes["botones"])}

    def cerrar(self):
        if self.pp:
            self.hid.HidD_FreePreparsedData(self.pp)
            self.pp = None


# ---------------------------------------------------------------- crudo + mapa → informe
def _pulsado(origen, crudo, declarado=None):
    """¿Está pulsado lo que dice ese origen del mapa?"""
    if not origen:
        return False
    tipo, que, *v = origen
    if tipo == "boton":
        return que in crudo["botones"]
    x = crudo["ejes"].get(que)
    if x is None:
        return False
    if tipo == "cruz":                               # 0 = arriba y sigue como el reloj, de 45 en 45 grados
        base = (declarado or {}).get("ejes", {}).get(que, (0, 7))[0]
        return 0 <= x - base <= 7 and (x - base - v[0]) % 8 in (0, 1, 7)
    return abs(x - v[0]) > abs(v[-1] - v[0]) / 2 and (x > v[0]) == (v[-1] > v[0])


def _gatillo(origen, crudo):
    if not origen:
        return 0
    if origen[0] != "eje":
        return 255 * _pulsado(origen, crudo)
    x, (reposo, tope) = crudo["ejes"].get(origen[1], origen[2]), origen[2:4]
    return max(0, min(255, round((x - reposo) * 255 / (tope - reposo)))) if tope != reposo else 0


def _palanca(origen, crudo):
    if not origen:
        return 0
    a, c, b = origen[2:5]
    x = crudo["ejes"].get(origen[1], c) - c
    extremo = b if (x > 0) == (b > c) else a
    if not x or extremo == c:
        return 0
    signo = 1 if extremo == b else -1
    return signo * min(32767, round(abs(x) * 32767 / abs(extremo - c)))


def traducir(crudo, mapa, declarado=None):
    """→ (14 bytes, Extras)."""
    if not mapa:
        return NEUTRO, Extras()
    n = sum(bit for k, bit in BITS.items() if _pulsado(mapa.get(k), crudo, declarado))
    return (xinput_d10.reporte14(n, _gatillo(mapa.get("LT"), crudo), _gatillo(mapa.get("RT"), crudo), _palanca(mapa.get("LX"), crudo),
                                 -_palanca(mapa.get("LY"), crudo), _palanca(mapa.get("RX"), crudo), -_palanca(mapa.get("RY"), crudo)),
            Extras(botones=frozenset(k for k in MAS if _pulsado(mapa.get(k), crudo, declarado))))


class LectorGenerico(Lector):
    BLOQUEA = True
    MANDA_SIEMPRE = False                            # muchos solo mandan al cambiar algo

    def __init__(self, aparato, mapa=lambda: None, abrir=hid_win.HidWin, describir=None):
        self.aparato = aparato if callable(aparato) else lambda: aparato
        self.mapa = mapa if callable(mapa) else lambda: mapa
        self._abrir, self._describir = abrir, describir or (lambda h: Descriptor(h._h))
        self.extras, self._h, self._desc = Extras(), None, None
        self.crudo = self.declarado = self._reposo = None

    def ranura_de(self, _):
        self.cerrar()
        a = self.aparato()
        if a is None or a.tipo != "hid":
            return None
        try:
            h = self._abrir(a.ruta)
        except OSError:
            return None
        try:
            self._desc = self._describir(h)
        except OSError:
            h.cerrar()
            return None
        self.declarado, self.crudo, self._reposo = self._desc.declarado, None, None
        self.extras, self._n, self._r, self.apuntados = Extras(), 0, NEUTRO, 0
        self._h = h
        return h

    def leer(self, h):
        if h is None or h is not self._h:
            return None
        d = h.leer(8)
        if d is None:
            return (self._n, self._r) if h.vivo else None
        if d:
            self.apunta(d)
            self.crudo = self._desc.crudo(d, self.crudo)
            self._reposo = self._reposo or self.crudo
            self._r, ex = traducir(self.crudo, self.mapa(), self.declarado)
            self.extras = Extras(ex.botones, t=time.perf_counter())
            self._n += 1
        return self._n, self._r

    @property
    def algo_pulsado(self):
        """¿Se está pulsando algo? (sin saber qué es: para «Lo estás pulsando»)"""
        c, r = self.crudo, self._reposo
        if not c:
            return False
        lim = self.declarado["ejes"]
        return bool(c["botones"] - r["botones"] or any(
            abs(v - r["ejes"].get(n, v)) > (lim[n][1] - lim[n][0]) * (0.05 if n.startswith("Cruceta") else 0.4) for n, v in c["ejes"].items()))

    def cerrar(self):
        h, self._h = self._h, None
        if self._desc is not None and hasattr(self._desc, "cerrar"):
            self._desc.cerrar()
        self._desc = None
        if h is not None:
            h.cerrar()
