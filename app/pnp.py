"""Consultas rápidas a Windows sobre dispositivos, sin abrir PowerShell (cada PowerShell tardaba ~0,6 s; esto, ms).

    ids(r"USB\\VID_11C0&PID_5506\\*")          → instancias que encajan (también las no conectadas)
    ids(..., presentes=True)                   → solo las conectadas ahora
    funcionando(instancia)                     → True si está conectada, arrancada y sin problemas
    servicio(instancia)                        → driver que usa ("xusb22"…)
"""
import ctypes
import ctypes.wintypes as w
import fnmatch

cm = ctypes.windll.cfgmgr32
FILTRO_ENUMERADOR, FILTRO_PRESENTES = 0x1, 0x100
DN_STARTED = 0x8
CM_DRP_SERVICE = 0x5


def ids(patron, presentes=False):
    enum = patron.split("\\")[0]
    flags = FILTRO_ENUMERADOR | (FILTRO_PRESENTES if presentes else 0)
    tam = w.ULONG()
    if cm.CM_Get_Device_ID_List_SizeW(ctypes.byref(tam), enum, flags) != 0 or tam.value <= 1:
        return []
    buf = ctypes.create_unicode_buffer(tam.value)
    if cm.CM_Get_Device_ID_ListW(enum, buf, tam.value, flags) != 0:
        return []
    todos = ctypes.wstring_at(ctypes.addressof(buf), tam.value).split("\0")
    p = patron.upper()
    return [i for i in todos if i and fnmatch.fnmatchcase(i.upper(), p)]


def _nodo(instancia):
    dn = w.DWORD()
    return dn if cm.CM_Locate_DevNodeW(ctypes.byref(dn), instancia, 0) == 0 else None   # 0 = solo conectados


def funcionando(instancia):
    dn = _nodo(instancia)
    if dn is None:
        return False
    st, prob = w.ULONG(), w.ULONG()
    if cm.CM_Get_DevNode_Status(ctypes.byref(st), ctypes.byref(prob), dn, 0) != 0:
        return False
    return bool(st.value & DN_STARTED) and prob.value == 0


def servicio(instancia):
    dn = _nodo(instancia)
    if dn is None:
        return ""
    buf = ctypes.create_unicode_buffer(256)
    n = w.ULONG(ctypes.sizeof(buf))
    if cm.CM_Get_DevNode_Registry_PropertyW(dn, CM_DRP_SERVICE, None, buf, ctypes.byref(n), 0) != 0:
        return ""
    return buf.value


if __name__ == "__main__":
    import time
    t = time.perf_counter()
    for i in ids(r"USB\VID_11C0*") + ids(r"HID\VID_054C&PID_05C4&REV_0100\*"):
        print(f"{'OK ' if funcionando(i) else '-- '} {servicio(i):10} {i}")
    print(f"{(time.perf_counter() - t) * 1000:.0f} ms")
