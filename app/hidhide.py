"""HidHide (Nefarius): esconder un mando a los juegos sin tocar su driver.

Órdenes a \\\\.\\HidHide (no necesitan administrador). HidHide solo deja abrir un aparato de la lista negra a los
programas de la lista blanca, y solo cuando Active=1. Aquí solo se añade y se quita LO NUESTRO: lo que otros
programas (DS4Windows…) tengan en las listas, y su Active=1, se respeta.

    hh = HidHide()
    ap = esconder(hh, instancias, ruta_nt(sys.executable), apunte_viejo, guardar)   # guardar(ap) va ANTES de tocar
    mostrar(hh, ap)
"""
import ctypes
import ctypes.wintypes as w
import uuid

k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateFileW.restype = w.HANDLE
k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD), w.LPVOID]
k.CloseHandle.argtypes = [w.HANDLE]
INVALIDO = w.HANDLE(-1).value
RUTA = r"\\.\HidHide"


def _abrir():
    h = k.CreateFileW(RUTA, 0xC0000000, 3, None, 3, 0, None)
    if h in (None, INVALIDO):
        raise OSError(f"No se abre {RUTA} (error {ctypes.get_last_error()}). ¿Está instalado HidHide?")
    return h


def _io_real():
    """Abre y cierra \\\\.\\HidHide en cada orden: el driver solo admite UNA apertura a la vez (error 5 si otro
    programa, p. ej. el cliente de HidHide, la tiene abierta)."""
    def io(code, entrada=None, tam_salida=0):
        h = _abrir()
        try:
            return _orden(h, code, entrada, tam_salida)
        finally:
            k.CloseHandle(h)
    return io


def _orden(h, code, entrada, tam_salida):
    n = w.DWORD()
    bin_ = ctypes.create_string_buffer(entrada, len(entrada)) if entrada else None
    bout = ctypes.create_string_buffer(tam_salida) if tam_salida else None
    if not k.DeviceIoControl(h, code, bin_, len(entrada) if entrada else 0, bout, tam_salida, ctypes.byref(n),
                             None):
        raise OSError(f"HidHide: la orden {code:#x} falló (error {ctypes.get_last_error()})")
    return (bout.raw[:n.value] if bout else b""), n.value


class HidHide:
    GET_WL, SET_WL, GET_BL, SET_BL = 0x80016000, 0x80016004, 0x80016008, 0x8001600C
    GET_ACT, SET_ACT = 0x80016010, 0x80016014

    def __init__(self, io=None):
        """io(code, entrada, tam_salida) -> (bytes, n). Por defecto, el driver de verdad."""
        self._io = io or _io_real()

    def _leer(self, code):
        _, tam = self._io(code)                    # 1.º el tamaño
        if not tam:
            return []
        datos, _ = self._io(code, None, tam)       # 2.º los datos
        return [s for s in datos.decode("utf-16le").split("\0") if s]

    def _poner(self, code, lista):
        self._io(code, ("\0".join(lista) + "\0\0").encode("utf-16le"), 0)

    def blanca(self): return self._leer(self.GET_WL)
    def negra(self): return self._leer(self.GET_BL)
    def activo(self): return bool(self._io(self.GET_ACT, None, 1)[0][0])
    def poner_blanca(self, l): self._poner(self.SET_WL, l)
    def poner_negra(self, l): self._poner(self.SET_BL, l)
    def poner_activo(self, v): self._io(self.SET_ACT, bytes([1 if v else 0]), 0)


def instalado():
    """¿Está HidHide? (error 5 = otro programa lo tiene abierto ahora mismo: también está instalado)"""
    h = k.CreateFileW(RUTA, 0xC0000000, 3, None, 3, 0, None)
    if h in (None, INVALIDO):
        return ctypes.get_last_error() == 5
    k.CloseHandle(h)
    return True


def ruta_nt(ruta_dos):
    """C:\\x\\y.exe → \\Device\\HarddiskVolumeN\\x\\y.exe (el formato de la lista blanca)."""
    buf = ctypes.create_unicode_buffer(1024)
    if not k.QueryDosDeviceW(ruta_dos[:2], buf, 1024):
        raise OSError(f"QueryDosDevice {ruta_dos[:2]} falló")
    return buf.value + ruta_dos[2:]


# DEVPKEY_Device_Stack: la pila de drivers del aparato («\Driver\HidHide» si HidHide está cargado en él)
class _DEVPROPKEY(ctypes.Structure):
    _fields_ = [("fmtid", ctypes.c_ubyte * 16), ("pid", ctypes.c_ulong)]


_PILA = _DEVPROPKEY((ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("540b947e-8b40-45bc-a8a2-6a0b894cbda2").bytes_le),
                    14)


def pila(instancia):
    """Drivers de la pila del aparato conectado, p. ej. ['\\Driver\\HidHide', '\\Driver\\xusb22', …]. [] si no está."""
    cm = ctypes.windll.cfgmgr32
    dn = w.DWORD()
    if cm.CM_Locate_DevNodeW(ctypes.byref(dn), instancia, 0) != 0:
        return []
    tipo, tam = w.ULONG(), w.ULONG(0)
    cm.CM_Get_DevNode_PropertyW(dn, ctypes.byref(_PILA), ctypes.byref(tipo), None, ctypes.byref(tam), 0)
    if not tam.value:
        return []
    buf = ctypes.create_string_buffer(tam.value)
    if cm.CM_Get_DevNode_PropertyW(dn, ctypes.byref(_PILA), ctypes.byref(tipo), buf, ctypes.byref(tam), 0) != 0:
        return []
    return [s for s in buf.raw.decode("utf-16le").split("\0") if s]


def en_pila(instancia):
    return any(s.lower().endswith("\\hidhide") for s in pila(instancia))


def esconder(hh, instancias, exe_nt, apunte, guardar):
    """Esconde `instancias` a todos menos a `exe_nt`. Suma a un apunte anterior (cambio cable↔receptor).
    Llama a guardar(apunte) ANTES de tocar HidHide (si la app muere en medio, al abrir sabe qué deshacer)."""
    negra = hh.negra()
    ap = {"escondidos": list((apunte or {}).get("escondidos", [])),
          "activo_antes": (apunte or {}).get("activo_antes", hh.activo())}
    for i in instancias:                        # lo que otro programa ya escondía no se apunta: no es nuestro
        if i not in ap["escondidos"] and i not in negra:
            ap["escondidos"].append(i)
    guardar(ap)
    blanca = hh.blanca()
    if exe_nt not in blanca:
        hh.poner_blanca(blanca + [exe_nt])
    nuevas = [i for i in ap["escondidos"] if i not in negra]
    if nuevas:
        hh.poner_negra(negra + nuevas)
    if not hh.activo():
        hh.poner_activo(True)
    return ap


def mostrar(hh, apunte):
    """Deshace lo de `apunte`: quita solo lo nuestro de la lista negra y deja Active como estaba antes de esconder
    (si estaba en 0 y se dejara en 1, lo que otro programa tuviera en la lista negra quedaría escondido de golpe)."""
    if not apunte:
        return
    nuestros = set(apunte.get("escondidos", []))
    hh.poner_negra([i for i in hh.negra() if i not in nuestros])
    if not apunte.get("activo_antes"):
        hh.poner_activo(False)
