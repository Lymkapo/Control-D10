"""La puerta global \\Device\\XboxGIP: por ahí Windows.Gaming.Input (navegadores, juegos de la Store) ve TODOS los mandos
Xbox One/Series, y HidHide no la puede filtrar. Mientras el Xbox tiene la Ranura 1 (método HidHide) se cierra a los
programas normales: se quedan solo SYSTEM y Administradores.

El cambio es SOLO en memoria (permisos del objeto del driver): no toca drivers, archivos del sistema ni registro, y
Windows lo deshace solo al reiniciar.

    cerrada()                      → sin admin: True = cerrada, False = abierta, None = no existe (sin driver xboxgip)
    python xboxgip.py cerrar       → (admin) guarda los permisos de fábrica y cierra. Salida 0 = bien
    python xboxgip.py abrir        → (admin) devuelve los guardados (o los de fábrica). Salida 0 = bien
Salidas: 0 bien, 1 fallo, 2 no existe la puerta, 3 sin admin. Registro en xboxgip.log.
"""
import ctypes
import ctypes.wintypes as w
import json
import os
import re
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PUERTA = r"\\.\XboxGIP"
DACL_CERRADA = "D:P(A;;FA;;;SY)(A;;0x1201bf;;;BA)"
DACL_FABRICA = ("D:P(A;;FA;;;SY)(A;;0x1201bf;;;BA)(A;;0x12019f;;;WD)(A;;FR;;;RC)(A;;0x12019f;;;AC)"
                "(A;;0x12019f;;;S-1-15-3-1024-1502825166-1963708345-2616377461-2562897074-4192028372-3968301570-"
                "1997628692-1435953622)")
REGLA_TODOS = "(A;;0x12019f;;;WD)"          # la regla de «Todos»: si está, la puerta está abierta (de fábrica)
GUARDADO = os.path.join(AQUI, "xboxgip_original.json")
LOG = os.path.join(AQUI, "xboxgip.log")

_k = ctypes.WinDLL("kernel32", use_last_error=True)
_a = ctypes.WinDLL("advapi32", use_last_error=True)
_k.CreateFileW.restype = w.HANDLE
_k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
_k.CloseHandle.argtypes = [w.HANDLE]
_k.LocalFree.argtypes = [w.HLOCAL]
_a.GetSecurityInfo.argtypes = [w.HANDLE, ctypes.c_int, w.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                               ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
_a.SetSecurityInfo.argtypes = [w.HANDLE, ctypes.c_int, w.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                               ctypes.c_void_p]
_a.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [ctypes.c_void_p, w.DWORD, w.DWORD,
                                                                    ctypes.POINTER(w.LPWSTR), ctypes.c_void_p]
_a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [w.LPCWSTR, w.DWORD,
                                                                    ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
_a.GetSecurityDescriptorDacl.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.BOOL), ctypes.POINTER(ctypes.c_void_p),
                                         ctypes.POINTER(w.BOOL)]
_INVALIDO = w.HANDLE(-1).value
_SE_FILE_OBJECT, _DACL_INFO, _PROTEGIDA = 1, 0x4, 0x80000000
_GENERIC_READ, _READ_CONTROL, _WRITE_DAC = 0x80000000, 0x00020000, 0x00040000


def _log(s):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}\n")
    except OSError:
        pass


# ---------------------------------------------------------------- Win32
def _abrir_handle(acceso):
    h = _k.CreateFileW(PUERTA, acceso, 3, None, 3, 0, None)
    if h in (None, _INVALIDO):
        raise ctypes.WinError(ctypes.get_last_error())
    return h


def _probar_abrir():
    """Código de error de Windows al abrir la puerta para leer (0 = se abrió)."""
    h = _k.CreateFileW(PUERTA, _GENERIC_READ, 3, None, 3, 0, None)
    if h in (None, _INVALIDO):
        return ctypes.get_last_error()
    _k.CloseHandle(h)
    return 0


def leer_dacl():
    h = _abrir_handle(_READ_CONTROL)
    try:
        sd = ctypes.c_void_p()
        r = _a.GetSecurityInfo(h, _SE_FILE_OBJECT, _DACL_INFO, None, None, None, None, ctypes.byref(sd))
        if r:
            raise ctypes.WinError(r)
        try:
            s = w.LPWSTR()
            if not _a.ConvertSecurityDescriptorToStringSecurityDescriptorW(sd, 1, _DACL_INFO, ctypes.byref(s), None):
                raise ctypes.WinError(ctypes.get_last_error())
            texto = s.value
            _k.LocalFree(s)
            return texto
        finally:
            _k.LocalFree(sd)
    finally:
        _k.CloseHandle(h)


def poner_dacl(texto):
    """Pone la DACL del texto SDDL (protegida, como la de fábrica). Hace falta admin (dueño = Administradores)."""
    sd = ctypes.c_void_p()
    if not _a.ConvertStringSecurityDescriptorToSecurityDescriptorW(texto, 1, ctypes.byref(sd), None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        hay, dacl, defecto = w.BOOL(), ctypes.c_void_p(), w.BOOL()
        _a.GetSecurityDescriptorDacl(sd, ctypes.byref(hay), ctypes.byref(dacl), ctypes.byref(defecto))
        h = _abrir_handle(_WRITE_DAC | _READ_CONTROL)
        try:
            r = _a.SetSecurityInfo(h, _SE_FILE_OBJECT, _DACL_INFO | _PROTEGIDA, None, None, dacl, None)
            if r:
                raise ctypes.WinError(r)
        finally:
            _k.CloseHandle(h)
    finally:
        _k.LocalFree(sd)


def es_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


# ---------------------------------------------------------------- lógica
def cerrada(abrir=None):
    """Sin admin: True = cerrada (acceso denegado), False = abierta, None = no existe u otro error."""
    cod = (abrir or _probar_abrir)()
    if cod == 0:
        return False
    if cod == 5:
        return True
    return None


def reglas(sddl):
    """Las reglas «(...)» de la DACL, en orden (sin las banderas como «P» o «AI», para comparar)."""
    return re.findall(r"\([^()]*\)", sddl or "")


def _no_existe(err):
    return getattr(err, "winerror", None) in (2, 3)


def _guardado_valido(guardado):
    """La DACL guardada si sirve para abrir (tiene la regla de «Todos»); si no, None."""
    try:
        with open(guardado, encoding="utf-8") as f:
            d = json.load(f).get("dacl")
    except (OSError, ValueError, AttributeError):
        return None
    return d if isinstance(d, str) and REGLA_TODOS in reglas(d) else None


def cerrar_admin(leer=None, poner=None, guardado=GUARDADO):
    """Guarda la DACL actual si aún está abierta y pone la cerrada. 0 = cerrada, 1 = fallo, 2 = no existe."""
    leer, poner = leer or leer_dacl, poner or poner_dacl
    try:
        antes = leer()
    except OSError as err:
        _log(f"cerrar: no se lee la puerta ({err})")
        return 2 if _no_existe(err) else 1
    if REGLA_TODOS in reglas(antes):
        try:
            with open(guardado, "w", encoding="utf-8") as f:
                json.dump({"dacl": antes, "hora": time.strftime("%Y-%m-%d %H:%M:%S")}, f, ensure_ascii=False)
        except OSError as err:
            _log(f"cerrar: no se pudo guardar la DACL ({err})")
            return 1
    try:
        poner(DACL_CERRADA)
        ahora = leer()
    except OSError as err:
        _log(f"cerrar: FALLO al poner la cerrada ({err})")
        _volver(leer, poner, antes)
        return 1
    if reglas(ahora) == reglas(DACL_CERRADA):
        _log("cerrar: puerta CERRADA")
        return 0
    _log(f"cerrar: FALLO, quedó {ahora}")
    _volver(leer, poner, antes)
    return 1


def _volver(leer, poner, antes):
    """Tras un fallo al cerrar: si la puerta no quedó como antes, intenta dejarla como estaba."""
    try:
        if reglas(leer()) != reglas(antes):
            poner(antes)
            _log("cerrar: devuelta la DACL de antes")
    except OSError as err:
        _log(f"cerrar: no se pudo devolver la de antes ({err})")


def abrir_admin(leer=None, poner=None, guardado=GUARDADO):
    """Pone la DACL guardada (o la de fábrica). 0 = abierta, 1 = fallo, 2 = no existe."""
    leer, poner = leer or leer_dacl, poner or poner_dacl
    objetivo = _guardado_valido(guardado) or DACL_FABRICA
    try:
        poner(objetivo)
        ahora = leer()
    except OSError as err:
        _log(f"abrir: FALLO ({err})")
        return 2 if _no_existe(err) else 1
    if reglas(ahora) == reglas(objetivo):
        _log("abrir: puerta ABIERTA")
        return 0
    _log(f"abrir: FALLO, quedó {ahora}")
    return 1


def main(argv):
    orden = argv[0] if argv else ""
    if orden not in ("cerrar", "abrir"):
        _log(f"orden desconocida: {orden!r}")
        return 1
    if not es_admin():
        _log(f"{orden}: sin admin")
        return 3
    _log(f"orden: {orden}")
    return cerrar_admin() if orden == "cerrar" else abrir_admin()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:      # noqa: BLE001  (nunca una ventana de error: solo el registro)
        _log(f"error: {e!r}")
        sys.exit(1)
