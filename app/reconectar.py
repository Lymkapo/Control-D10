"""Reconecta el puerto USB del EasySMX D10 (cable o receptor): es como desenchufarlo y volver a enchufarlo. Así un juego que ya
estaba abierto deja de ver el mando real. Lo lanza la app con «Reconectar», con el permiso de administrador de Windows.

    python -I reconectar.py      0 = el mando volvió · 2 = sin administrador · 5 = no volvió (o no hay ninguno conectado)

Solo se le pide al hub USB que reinicie ese puerto: al mando no se le envía nada y no se cambia ningún driver.
Registro: reconectar.log (la app enseña su última línea)."""
import ctypes
import ctypes.wintypes as w
import os
import sys
import time
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import aparatos  # noqa: E402
import pnp  # noqa: E402

LOG = os.path.join(AQUI, "reconectar.log")
GUID_HUB = "f18a0e88-c30c-11d0-8815-00a0c906bed8"          # interfaz de los hubs USB
CICLO_PUERTO = 0x220444                                    # IOCTL_USB_HUB_CYCLE_PORT
SE_VA, VUELVE = 3.0, 10.0                                  # segundos que se espera a cada cosa


def _hub_y_puerto(instancia):
    """(ruta del hub, número de puerto) de un aparato USB conectado, o (None, 0)."""
    cm = ctypes.windll.cfgmgr32
    dn, padre, puerto, n = w.DWORD(), w.DWORD(), w.DWORD(), w.ULONG(4)
    if cm.CM_Locate_DevNodeW(ctypes.byref(dn), instancia, 0) != 0:
        return None, 0
    cm.CM_Get_DevNode_Registry_PropertyW(dn, 0x1D, None, ctypes.byref(puerto), ctypes.byref(n), 0)      # CM_DRP_ADDRESS
    if cm.CM_Get_Parent(ctypes.byref(padre), dn, 0) != 0:
        return None, 0
    hub = ctypes.create_unicode_buffer(512)
    cm.CM_Get_Device_IDW(padre, hub, 512, 0)
    g = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(GUID_HUB).bytes_le)
    tam = ctypes.c_ulong()
    cm.CM_Get_Device_Interface_List_SizeW(ctypes.byref(tam), g, hub.value, 0)
    lista = ctypes.create_unicode_buffer(max(tam.value, 1))
    cm.CM_Get_Device_Interface_ListW(g, hub.value, lista, tam.value, 0)
    rutas = [r for r in ctypes.wstring_at(ctypes.addressof(lista), tam.value).split("\0") if r]
    return (rutas[0] if rutas else None), puerto.value


def _ciclo(hub, puerto):
    """0 si el hub lo aceptó; si no, el error de Windows."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = w.HANDLE
    k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    k.CloseHandle.argtypes = [w.HANDLE]
    k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.LPVOID]
    h = k.CreateFileW(hub, 0xC0000000, 3, None, 3, 0, None)
    if h in (None, w.HANDLE(-1).value):
        return ctypes.get_last_error() or -1
    try:
        params, leido = (w.ULONG * 2)(puerto, 0), w.DWORD()
        if k.DeviceIoControl(h, CICLO_PUERTO, params, 8, params, 8, ctypes.byref(leido), None):
            return 0
        return ctypes.get_last_error() or -1
    finally:
        k.CloseHandle(h)


def reconectar(out, hub_y_puerto=_hub_y_puerto, ciclo=_ciclo, ids=pnp.ids, funcionando=pnp.funcionando, reloj=time.monotonic, dormir=time.sleep):
    """True si el mando volvió."""
    ap = aparatos.presente()                               # se fija ANTES: mientras está fuera no se sabe cuál era
    entero = ids(ap["usb"] + "\\*", presentes=True)
    if not entero:
        out("No encuentro el mando USB")
        return False
    hub, puerto = hub_y_puerto(entero[0])
    if not hub or not puerto:
        out("No encuentro el puerto USB del mando")
        return False
    t0 = reloj()
    error = ciclo(hub, puerto)
    if error:
        out(f"El hub no dejó reconectar el puerto {puerto} (error {error})")
        return False
    vivo = lambda: any(funcionando(i) for i in ids(ap["usb"] + "&MI_00\\*", presentes=True))      # noqa: E731
    while reloj() - t0 < SE_VA and vivo():                 # primero se tiene que ir…
        dormir(0.02)
    while reloj() - t0 < VUELVE:                           # …y luego volver
        if vivo():
            out(f"Mando de vuelta en {reloj() - t0:.1f} s")
            return True
        dormir(0.05)
    out(f"El mando no volvió en {VUELVE:.0f} s")
    return False


def main():
    with open(LOG, "w", encoding="utf-8") as f:
        def out(s):
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {s}\n")
            f.flush()
        if not ctypes.windll.shell32.IsUserAnAdmin():
            out("Hace falta permiso de administrador")
            return 2
        return 0 if reconectar(out) else 5


if __name__ == "__main__":
    sys.exit(main())
