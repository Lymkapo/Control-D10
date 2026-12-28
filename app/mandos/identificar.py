"""Qué mandos hay conectados y cuál es cuál: conectados() → un Aparato por mando físico, sin los virtuales.

    python -m mandos.identificar        (desde la carpeta app) escribe la lista

Real o virtual se sabe por la cadena de aparatos (los virtuales cuelgan de ViGEmBus), nunca por el número VID:PID.
Casi todo se pregunta a Windows sin abrir el mando, así que vale también para los escondidos con HidHide; solo a los
de Sony por cable se les pide su dirección Bluetooth, para que por cable y por Bluetooth sean el mismo.
"""
import ctypes
import ctypes.wintypes as w
import re
import uuid
from dataclasses import dataclass, replace

import aparatos
import pnp
from mandos import catalogo, hid_win

XUSB, HID = "ec87f1e3-c13b-4100-b5f7-8b84d54260cb", "4d1e55b2-f16f-11cf-88cb-001111000030"
USOS_MANDO = {(1, 4), (1, 5), (1, 8)}                        # joystick, mando y mando de varios ejes
# Receptores con varios mandos detrás: cada mando es el aparato que cuelga de ellos
MULTIMANDO = {(0x045E, p) for p in (0x0719, 0x0291, 0x02A9, 0x02E6, 0x02FE, 0x02F9, 0x091E)}
RECEPTORES = MULTIMANDO | {(0x2345, 0xE062), (0x2345, 0xE02F), (0x054C, 0x0BA0), (0x045E, 0x02A1), (0x146B, 0x0D08), (0x146B, 0x0D06),
                           (0x1532, 0x1026), (0x1532, 0x0A59), (0x3285, 0x0D16), (0x3285, 0x0D18), (0x2DC8, 0x3101),
                           (0x2DC8, 0x3102), (0x2DC8, 0x3103), (0x2DC8, 0x3104), (0x3537, 0x103E), (0x046D, 0xC211),
                           (0x20BC, 0x5134), (0x20BC, 0x514A), (0x1B1C, 0x2B2B)}
PEDIR_SERIE = {"ds4": (0x12, 16), "dualsense": (0x09, 20)}   # informe donde los mandos de Sony dan su dirección

_NUMEROS = re.compile(r"VID[_&]([0-9A-F]{4,8})[&_]PID[_&]([0-9A-F]{4})")
_MAC = re.compile(r"(?:&([0-9A-F]{12})_C[0-9A-F]+$)|(?:_([0-9A-F]{12})\\)")


@dataclass(frozen=True)
class Aparato:
    ruta: str                       # por dónde se lee
    tipo: str                       # "xusb" "hid"
    modelo: str                     # clave de catalogo.FICHAS; sin ficha propia: "xinput" (habla XInput) o "generico"
    vid: int
    pid: int
    serie: str | None               # n.º de serie o dirección Bluetooth, si vale para distinguirlo
    puerto: str
    conexion: str                   # "cable" "bluetooth" "receptor"
    nombre_windows: str
    piezas: tuple[str, ...]         # lo que HidHide debe esconder

    @property
    def clave(self):
        """Con qué se guarda este mando: su serie o, si no tiene una que valga, el puerto donde está."""
        return self.serie or "puerto:" + self.puerto


class Windows:
    """Las consultas a Windows, juntas para que las pruebas pongan uno falso."""
    cm = ctypes.WinDLL("cfgmgr32")

    def rutas(self, tipo):
        g, n = (ctypes.c_ubyte * 16)(*uuid.UUID(XUSB if tipo == "xusb" else HID).bytes_le), w.ULONG()
        for _ in range(3):                                   # la lista puede crecer entre medir y leer
            self.cm.CM_Get_Device_Interface_List_SizeW(ctypes.byref(n), g, None, 0)
            b = ctypes.create_unicode_buffer(n.value + 1)
            if self.cm.CM_Get_Device_Interface_ListW(g, None, b, n.value, 0) == 0:
                return [r for r in ctypes.wstring_at(ctypes.addressof(b), n.value).split("\0") if r]
        return []

    def _nodo(self, inst):
        dn = w.DWORD()
        return dn if self.cm.CM_Locate_DevNodeW(ctypes.byref(dn), inst, 0) == 0 else None

    def _dato(self, inst, cual):
        """Propiedad de texto (una o varias cadenas) de un aparato."""
        dn = self._nodo(inst)
        b = ctypes.create_unicode_buffer(2048)
        n = w.ULONG(ctypes.sizeof(b))
        if dn is None or self.cm.CM_Get_DevNode_Registry_PropertyW(dn, cual, None, b, ctypes.byref(n), 0):
            return []
        return [t for t in ctypes.wstring_at(ctypes.addressof(b), n.value // 2).split("\0") if t]

    def padres(self, inst):
        """Él mismo y los aparatos de los que cuelga, hacia arriba: [(id, driver)…]."""
        dn, l = self._nodo(inst), []
        while dn is not None:
            b = ctypes.create_unicode_buffer(400)
            self.cm.CM_Get_Device_IDW(dn, b, 400, 0)
            l.append((b.value.upper(), pnp.servicio(b.value)))
            p = w.DWORD()
            dn = p if self.cm.CM_Get_Parent(ctypes.byref(p), dn, 0) == 0 else None
        return l

    def uso(self, inst):
        """(página, uso) de un aparato HID, de sus identificadores: no hace falta abrirlo."""
        for t in self._dato(inst, 0x2):                      # CM_DRP_HARDWAREID
            m = re.search(r"HID_DEVICE_UP:([0-9A-F]{4})_U:([0-9A-F]{4})", t.upper())
            if m:
                return int(m[1], 16), int(m[2], 16)
        return None

    def nombre(self, inst):
        """El nombre que da el propio mando."""
        m = _MAC.search(inst) if inst.startswith("BTHENUM\\") else None
        if m:                                                # en Bluetooth lo tiene el aparato emparejado, no su servicio
            inst = next(iter(pnp.ids(rf"BTHENUM\DEV_{m[1] or m[2]}\*", presentes=True)), inst)
        elif inst.startswith("USB\\"):
            clave = (ctypes.c_ubyte * 20)(*uuid.UUID("540b947e-8b40-45bc-a8a2-6a0b894cbda2").bytes_le, 4, 0, 0, 0)
            dn, tipo, b = self._nodo(inst), w.ULONG(), ctypes.create_unicode_buffer(512)
            n = w.ULONG(ctypes.sizeof(b))
            if dn is not None and self.cm.CM_Get_DevNode_PropertyW(dn, clave, ctypes.byref(tipo), b, ctypes.byref(n), 0) == 0 and b.value:
                return b.value.strip()
        return next(iter(self._dato(inst, 0xD) or self._dato(inst, 0x1)), "")       # nombre visible o descripción

    def puerto(self, inst):
        return next(iter(self._dato(inst, 0x24)), "")        # CM_DRP_LOCATION_PATHS

    def funcion(self, ruta, numero, largo):
        try:
            d = hid_win.HidWin(ruta)
        except OSError:
            return None
        try:
            return d.funcion(numero, largo)
        finally:
            d.cerrar()


def _instancia(ruta):
    return "\\".join(ruta[4:].split("#")[:3]).upper()


def _numeros(inst):
    m = _NUMEROS.search(inst)
    return (int(m[1][-4:], 16), int(m[2], 16)) if m else (0, 0)


def _serie(texto):
    """El n.º de serie, o None si no distingue: vacío, inventado por Windows (con «&»: es el puerto) o de relleno."""
    t = texto.strip().upper()
    if len(t) < 4 or "&" in t or re.fullmatch(r"0*1", t) or len(set(t)) == 1 or t in "0123456789ABCDEF":
        return None
    return t


def _raiz(cadena):
    """Índice en la cadena del aparato entero (el que se enchufa o se empareja). None = virtual o no se sabe."""
    if any(s.lower() == "vigembus" for _, s in cadena):
        return None
    for n, (i, _) in enumerate(cadena):
        if i.startswith(("BTHENUM\\", "BTHLE")):
            return n
        if i.startswith("USB\\VID_") and "&MI_" not in i and "&IG_" not in i:
            return n
    return None


def _piezas(cadena, n, receptor):
    """Qué esconder: la parte de mando y lo que cuelga de ella. Nunca el aparato entero si tiene otras partes (el D10
    lleva teclado y el canal del fabricante) ni un receptor con más mandos."""
    ids = [i for i, _ in cadena[:n + 1]]
    if ids[-1].startswith("BTH"):
        return ids[:1]
    parte = next((x for x, i in enumerate(ids) if i.startswith("USB\\") and "&MI_" in i), None)
    if parte is not None:
        return ids[:parte + 1]
    return ids[:-1] if receptor else ids


def _modelo(vid, pid, nombre, xinput):
    m = catalogo.reconocer(vid, pid)
    # Hay mandos de otras marcas con el número del 360 o del D10: se les nota en el nombre
    if m in ("x360", "d10") and nombre and nombre.upper() != "CONTROLLER" and not re.search("XBOX|EASY ?SMX", nombre.upper()):
        m = None
    return m or ("xinput" if xinput else "generico")


def _serie_sony(sistema, ruta, vid, modelo):
    pedir = PEDIR_SERIE.get(catalogo.ficha(modelo).familia)
    if vid != 0x054C or not pedir:
        return None
    r = sistema.funcion(ruta, *pedir)
    if not r or len(r) < 7 or r[0] != pedir[0]:
        return None
    return _serie(r[6:0:-1].hex())


def conectados(sistema=None):
    """Los mandos reales conectados ahora, uno por mando físico y siempre en el mismo orden."""
    sistema = sistema or Windows()
    grupos = {}                                              # aparato entero → sus canales [(tipo, ruta, cadena, n)…]
    canales = [("xusb", r, _instancia(r)) for r in sistema.rutas("xusb")]
    canales += [("hid", r, i) for r in sistema.rutas("hid") if sistema.uso(i := _instancia(r)) in USOS_MANDO]
    for tipo, ruta, inst in canales:
        cadena = sistema.padres(inst)
        n = _raiz(cadena)
        if n is None or re.search(r"VID_(11C0|2345)&.*&MI_0[12]", inst):
            continue
        raiz = cadena[n][0]
        dueno = cadena[n - 1][0] if _numeros(raiz) in MULTIMANDO and n else raiz
        mac = _MAC.search(raiz) if raiz.startswith("BTH") else None
        grupos.setdefault(mac[1] or mac[2] if mac else dueno, []).append((tipo, ruta, cadena, n))

    lista = [a for g, c in sorted(grupos.items()) if (a := _aparato(sistema, g, c))]
    return sorted(_sin_repetir(lista), key=lambda a: a.clave)


def _aparato(sistema, grupo, canales):
    tipo, ruta, cadena, n = min(canales, key=lambda c: (("xusb", "hid").index(c[0]), c[1]))
    raiz = cadena[n][0]
    vid, pid = _numeros(raiz)
    if catalogo.sin_soporte(vid, pid):
        return None
    bt, multi = raiz.startswith("BTH"), (vid, pid) in MULTIMANDO
    entero = [i for i, _ in cadena if i.startswith(("BTHENUM\\", "BTHLE"))][-1] if bt else raiz
    nombre = sistema.nombre(entero)
    modelo = _modelo(vid, pid, nombre, tipo != "hid")
    puerto = sistema.puerto(raiz) or raiz
    if bt:
        serie = _serie(grupo) if "\\" not in grupo else None
    elif multi:                                              # la serie es del receptor, no del mando
        serie, puerto = None, puerto + "/" + grupo.split("\\")[-1]
    else:
        serie = _serie_sony(sistema, ruta, vid, modelo) or _serie(raiz.split("\\")[-1])
    piezas = dict.fromkeys(p for _, _, c, x in canales for p in reversed(_piezas(c, x, multi)))
    return Aparato(ruta, tipo, modelo, vid, pid, serie, puerto, "bluetooth" if bt else "receptor" if (vid, pid) in RECEPTORES else "cable",
                   nombre, tuple(piezas))


def canal_d10(aparato, sistema=None):
    """La ruta del canal del fabricante (traseros, solo se lee) que cuelga del mismo USB que ese D10, o None."""
    sistema = sistema or Windows()

    def entero(inst):
        return next((i for i, _ in sistema.padres(inst) if i.startswith("USB\\VID_") and "&MI_" not in i and "&IG_" not in i), None)
    raiz = entero(_instancia(aparato.ruta) if aparato.ruta.startswith("\\\\") else aparato.ruta)
    return next((r for r in sistema.rutas("hid") if aparatos.es_canal(r) and raiz and entero(_instancia(r)) == raiz), None)


def _sin_repetir(lista):
    """Un mando de Sony por Bluetooth y con el cable puesto es uno solo (manda el cable). Otras series repetidas no
    sirven para distinguir: esos mandos van por su puerto."""
    por_serie, salida = {}, []
    for a in lista:
        por_serie.setdefault(a.serie, []).append(a)
    for serie, l in por_serie.items():
        if serie and len(l) == 2 and l[0].modelo == l[1].modelo and l[0].vid == 0x054C and {a.conexion for a in l} == {"cable", "bluetooth"}:
            c, b = sorted(l, key=lambda a: a.conexion != "cable")
            l = [replace(c, piezas=c.piezas + b.piezas)]
        elif serie and len(l) > 1:
            l = [replace(a, serie=None) for a in l]
        salida += l
    return salida


if __name__ == "__main__":
    import sys
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    t = time.perf_counter()
    lista = conectados()
    ms = (time.perf_counter() - t) * 1000
    for a in lista:
        print(f"{a.modelo} · {a.tipo} · {a.conexion} · {a.vid:04X}:{a.pid:04X} · «{a.nombre_windows}» · clave {a.clave}\n    {a.ruta}")
        for p in a.piezas:
            print("    pieza", p)
    print(f"{len(lista)} mandos en {ms:.0f} ms")
