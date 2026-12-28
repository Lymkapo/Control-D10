"""Lo que el instalador y el desinstalador de la app piden hacer, ya como administrador.

    python -I instalador.py drivers                     pone los drivers que falten. Salidas: las de instalar_drivers.py
                                                        (0 bien · 11/12/13 hay que reiniciar Windows · otra = no se pudo)
    python -I instalador.py puestos                     0 = esta app puso algún driver que sigue instalado · 1 = ninguno
    python -I instalador.py desinstalar [quitar]        deja Windows como estaba: devuelve los mandos escondidos, quita el arreglo
                                                        de inicio y, con «quitar», los drivers que puso esta app
                                                        (0 bien · 10 hay que reiniciar · 1 algo no se pudo · 4 un mando sigue escondido)

Los drivers que ya estaban antes, o que puso otro programa, no se tocan. Registro: instalador.log
"""
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(AQUI, "interfaz")]

LOG = os.path.join(AQUI, "instalador.log")
PUESTOS = os.path.join(AQUI, "drivers_puestos.txt")            # lo escribe instalar_drivers.py
PERFILES = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList"
EXE = os.path.join(os.path.dirname(AQUI), "Control D10.exe")
SIN_VENTANA = 0x08000000


def _log(s):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {s}\n")
    except OSError:
        pass


# ---------------------------------------------------------------- instalar
def drivers(estado=None, instalar=None):
    import drivers as d
    est = (estado or (lambda: d.estado(mi00=None)))()
    faltan = d.falta(est)
    _log(f"drivers: {est} → faltan {faltan or 'ninguno'}")
    if not faltan:
        return 11 if est["hidhide"]["estado"] == "reiniciar" else 0
    if instalar is None:
        import instalar_drivers
        instalar = instalar_drivers.instalar
    return instalar(faltan)


# ---------------------------------------------------------------- desinstalar
def configs():
    """Los ajustes de la app de cada usuario de este Windows (el que desinstala puede ser otro)."""
    import winreg
    casas = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, PERFILES) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as s:
                        casas.append(os.path.expandvars(winreg.QueryValueEx(s, "ProfileImagePath")[0]))
                except OSError:
                    pass
    except OSError:
        pass
    import rutas
    todas = [rutas.DATOS] + [os.path.join(c, "AppData", "Roaming", "Control D10") for c in casas]
    todas = [os.path.join(c, "config_nueva.json") for c in todas]
    return [c for c in dict.fromkeys(todas) if os.path.isfile(c)]


def cerrar_ayudantes(carpeta=os.path.dirname(AQUI)):
    """Cierra lo que quede en marcha desde esta carpeta (el que dibuja los mandos): si no, Windows no deja borrarla."""
    import ctypes
    import ctypes.wintypes as w
    k, ps = ctypes.windll.kernel32, ctypes.windll.psapi
    k.OpenProcess.restype = w.HANDLE
    pids, n = (w.DWORD * 4096)(), w.DWORD()
    ps.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(n))
    nuestros = {os.path.join(carpeta, x).lower() for x in ("Control D10.exe", "pythonw.exe", "python.exe")}
    for pid in pids[:n.value // 4]:
        h = pid not in (0, os.getpid()) and k.OpenProcess(0x1000 | 0x0001 | 0x00100000, False, pid)
        if not h:
            continue
        h = w.HANDLE(h)
        ruta, tam = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        if k.QueryFullProcessImageNameW(h, 0, ruta, ctypes.byref(tam)) and ruta.value.lower() in nuestros:
            k.TerminateProcess(h, 0)
            k.WaitForSingleObject(h, 3000)
            _log("ayudante cerrado")
        k.CloseHandle(h)


def devolver_mandos(hh=None, archivos=None, exe_nt=None):
    """Destapa lo que esta app dejó escondido y se quita de la lista de HidHide. Lo de otros programas no se toca."""
    import arreglo_inicio
    import hidhide
    if hh is None:
        if not hidhide.instalado():
            return
        hh = hidhide.HidHide()
    negra = set(hh.negra())
    for c in archivos if archivos is not None else configs():
        ap = arreglo_inicio._apunte(c)
        # un apunte viejo, ya deshecho, no se repite: apagaría HidHide a otro programa que lo esté usando ahora
        if isinstance(ap, dict) and negra & set(ap.get("escondidos", [])):
            hidhide.mostrar(hh, ap)
            _log("mando devuelto")
    exe_nt = (exe_nt or hidhide.ruta_nt(EXE)).lower()
    blanca = hh.blanca()
    queda = [x for x in blanca if x.lower() != exe_nt]
    if queda != blanca:
        hh.poner_blanca(queda)


def abrir_puerta(leer=None, abrir=None):
    """La puerta XboxGIP, solo si la cerró esta app."""
    import xboxgip
    try:
        ahora = (leer or xboxgip.leer_dacl)()
    except OSError:
        return                                                  # no existe: no hay nada que abrir
    if xboxgip.reglas(ahora) == xboxgip.reglas(xboxgip.DACL_CERRADA) and (abrir or xboxgip.abrir_admin)() != 0:
        raise OSError("la puerta XboxGIP sigue cerrada hasta reiniciar")


def quitar_inicio(raiz=None):
    """El arreglo al iniciar Windows, en todos los usuarios con la sesión abierta y solo si es de ESTA carpeta."""
    import arreglo_inicio
    import winreg
    raiz = raiz or winreg.HKEY_USERS
    usuarios = [winreg.EnumKey(raiz, i) for i in range(winreg.QueryInfoKey(raiz)[0])]
    for u in usuarios:
        try:
            with winreg.OpenKey(raiz, u + "\\" + arreglo_inicio.CLAVE, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
                if AQUI.lower() + "\\" in str(winreg.QueryValueEx(k, arreglo_inicio.NOMBRE)[0]).lower():
                    winreg.DeleteValue(k, arreglo_inicio.NOMBRE)
        except OSError:
            pass


def _puestos():
    try:
        with open(PUESTOS, encoding="utf-8") as f:
            return [c for c in dict.fromkeys(f.read().split()) if c in ("hidhide", "vigem")]
    except OSError:
        return []


def _codigo_msi(clave):
    """El {código} con el que Windows desinstala ese driver, o None."""
    import drivers as d
    import winreg
    for ruta in d._CLAVES_REG:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ruta) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    sub = winreg.EnumKey(k, i)
                    try:
                        with winreg.OpenKey(k, sub) as s:
                            if (sub.startswith("{") and winreg.QueryValueEx(s, "DisplayName")[0] == d.NOMBRES[clave]
                                    and winreg.QueryValueEx(s, "WindowsInstaller")[0] == 1):
                                return sub
                    except OSError:
                        pass
        except OSError:
            pass
    return None


def puestos(codigo=_codigo_msi):
    return [c for c in _puestos() if codigo(c)]


def _ejecutar(args):
    return subprocess.run(args, creationflags=SIN_VENTANA).returncode


def quitar_drivers(codigo=_codigo_msi, ejecutar=_ejecutar):
    """Quita los drivers que puso esta app. → True si hay que reiniciar Windows."""
    msiexec = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "msiexec.exe")
    reiniciar, mal = False, []
    for c in _puestos():
        id_ = codigo(c)
        if not id_:
            continue
        rc = ejecutar([msiexec, "/x", id_, "/qn", "/norestart"])
        _log(f"quitar {c}: código {rc}")
        reiniciar |= rc in (3010, 1641)
        if rc not in (0, 3010, 1641, 1605):                     # 1605 = ya no estaba
            mal.append(c)
    if mal:
        raise OSError("no se pudo quitar: " + ", ".join(mal))
    return reiniciar


def es_admin():
    import xboxgip
    return xboxgip.es_admin()


def desinstalar(quitar=False, mandos=devolver_mandos, puerta=abrir_puerta, inicio=quitar_inicio, drivers_fuera=quitar_drivers,
                admin=es_admin, ayudantes=cerrar_ayudantes):
    res, reiniciar = 0, False
    ayudantes()
    try:
        mandos()
    except Exception as e:      # noqa: BLE001  (cada paso se intenta aunque falle otro)
        _log(f"mandos: {e!r}")
        return 4                                                # nada más: se puede reintentar
    pasos = [inicio] + ([puerta] if admin() else [])
    for paso in pasos:
        try:
            paso()
        except Exception as e:  # noqa: BLE001
            _log(f"{getattr(paso, '__name__', paso)}: {e!r}")
            res = 1
    if quitar:
        try:
            reiniciar = drivers_fuera()
        except Exception as e:  # noqa: BLE001
            _log(f"drivers: {e!r}")
            res = 1
    return res or (10 if reiniciar else 0)


def main(args):
    if args == ["drivers"]:
        return drivers()
    if args == ["puestos"]:
        return 0 if puestos() else 1
    if args in (["desinstalar"], ["desinstalar", "quitar"]):
        return desinstalar(len(args) == 2)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:      # noqa: BLE001  (sin ventanas: solo al registro)
        _log(f"error: {e!r}")
        sys.exit(1)
