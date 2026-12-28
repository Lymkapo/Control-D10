"""Instala los drivers que necesita la Ranura 1 (parte 2). Se ejecuta COMO ADMINISTRADOR (un permiso de Windows),
lanzado por la app (interfaz/drivers.py → enchufe_real.ejecutar_admin).

    python instalar_drivers.py hidhide vigem

Usa SOLO los instaladores oficiales de app/drivers/ (Advanced Installer, firmados por Nefarius). Antes de ejecutar
nada comprueba que existen y que son exactamente esos (huella SHA-256); si alguno falla, no ejecuta ninguno.
Una sola instalación a la vez (cerrojo con nombre).
Nunca desinstala nada ni toca las listas de HidHide ni los drivers del mando.

Si el modo silencioso falla, se abre una vez el instalador normal (con sus ventanas).
Salida: 0 todo bien · 11/12/13 hay que reiniciar Windows (10 + 1 HidHide + 2 ViGEmBus) · 2 falta un instalador o no
es el oficial · 3 ya hay otra instalación en marcha · 1 un instalador falló.
Registro: app/instalar_drivers.log
"""
import ctypes
import hashlib
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.join(AQUI, "drivers")
LOG = os.path.join(AQUI, "instalar_drivers.log")
EXES = {"hidhide": "HidHide_1.5.230_x64.exe", "vigem": "ViGEmBus_1.22.0_x64_x86_arm64.exe"}
PARAMS = ["/exenoui", "/qn", "/norestart"]          # Advanced Installer: sin ventanas, sin reiniciar
# huella SHA-256 de los instaladores oficiales (Nefarius, firmados). Si se cambian los .exe, poner aquí las nuevas.
HUELLAS = {"f4bbbcb82e6258641b887c74bc81c4c5f66e4aa811808dfc304347687b7605f6",      # HidHide_1.5.230_x64.exe
           "89220a7865076b342892f98865f3499fb7c4cfd673159e89d352c360fd014c6a",      # ViGEmBus_1.22.0_x64_x86_arm64.exe
           "a9f5d2eaf67bf0db0178b6552a71c523c707df0e2cc66c06bfbc08bdc53387e7"}      # VC_redist.x64.exe (de Microsoft)
VC = "VC_redist.x64.exe"                             # la misma versión que baja el instalador de HidHide
VC_VERSION = (14, 30, 30704)
PARAMS_VC = ["/install", "/quiet", "/norestart"]
CERROJO = "Local\\ControlD10_instalar_drivers"
BIT_REINICIO = {"hidhide": 1, "vigem": 2}            # salida 10 + bits: 11 HidHide, 12 ViGEmBus, 13 los dos
REINICIO = (3010, 1641)
CANCELADO = 1602                                     # el usuario canceló: no se insiste
SIN_VENTANA = 0x08000000                             # CREATE_NO_WINDOW


def es_oficial(ruta):
    """¿Es exactamente el instalador oficial que va con la app? (huella SHA-256; sin PowerShell)"""
    try:
        with open(ruta, "rb") as f:
            h = hashlib.sha256()
            for trozo in iter(lambda: f.read(1 << 20), b""):
                h.update(trozo)
    except OSError:
        return False
    return h.hexdigest() in HUELLAS


def _version_vc():
    """Versión del Visual C++ (x64) de este Windows, como «v14.30.30704.00», o None."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64") as k:
            return winreg.QueryValueEx(k, "Version")[0] if winreg.QueryValueEx(k, "Installed")[0] == 1 else None
    except OSError:
        return None


def falta_vc(version=_version_vc):
    """¿Falta el Visual C++ que necesita HidHide, o es más viejo?"""
    try:
        return tuple(int(x) for x in version().lstrip("v").split(".")[:3]) < VC_VERSION
    except (AttributeError, ValueError):
        return True


def tomar_cerrojo():
    """Que no haya dos instalaciones a la vez (p. ej. desde dos ventanas de la app). Devuelve el «cerrojo» o None si
    ya lo tiene otra."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    h = k.CreateMutexW(None, True, CERROJO)
    if not h:
        return None
    if ctypes.get_last_error() == 183:                # ERROR_ALREADY_EXISTS
        k.CloseHandle(ctypes.c_void_p(h))
        return None
    return h


def soltar_cerrojo(h):
    if h and h != 1:
        k = ctypes.windll.kernel32
        k.ReleaseMutex(ctypes.c_void_p(h))
        k.CloseHandle(ctypes.c_void_p(h))


def _ejecutar(args):
    return subprocess.run(args, creationflags=SIN_VENTANA).returncode


def instalar(claves, carpeta=CARPETA, firma=es_oficial, ejecutar=_ejecutar, log=LOG, cerrojo=tomar_cerrojo, sin_vc=falta_vc):
    def apuntar(txt):
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {txt}\n")

    h = cerrojo()
    if h is None:
        apuntar(f"{' '.join(claves)}: ya hay otra instalación en marcha")
        return 3
    try:
        return _instalar(claves, carpeta, firma, ejecutar, apuntar, os.path.join(os.path.dirname(log), "drivers_puestos.txt"), sin_vc)
    finally:
        soltar_cerrojo(h)


def _instalar(claves, carpeta, firma, ejecutar, apuntar, puestos, sin_vc):
    apuntar(f"inicio: {' '.join(claves)}")
    rutas = []
    for c in claves:                                   # todo comprobado ANTES de ejecutar nada
        if c not in EXES:
            apuntar(f"{c}: clave desconocida")
            return 2
        ruta = os.path.join(carpeta, EXES[c])
        if not os.path.isfile(ruta):
            apuntar(f"{c}: falta {ruta}")
            return 2
        if not firma(ruta):
            apuntar(f"{c}: no es el instalador oficial (huella distinta) ({ruta})")
            return 2
        rutas.append((c, ruta))
    fallo, reinicio = False, 0
    if "hidhide" in claves and sin_vc():
        ruta = os.path.join(carpeta, VC)
        if not firma(ruta):                            # solo va en la app instalada; sin él, HidHide aún puede bajarlo
            apuntar(f"visual c++: falta o no es el oficial ({ruta})")
        else:
            t = time.time()
            try:
                rc = ejecutar([ruta, *PARAMS_VC])
            except Exception as e:
                apuntar(f"visual c++: no se pudo lanzar: {e}")
                rc = -1
            apuntar(f"visual c++: código {rc} en {time.time() - t:.1f} s")
            if rc in REINICIO:
                reinicio |= BIT_REINICIO["hidhide"]
    for c, ruta in rutas:
        rc = None
        for params in (PARAMS, []):                    # si el modo silencioso falla: el instalador normal, visible
            t = time.time()
            try:
                rc = ejecutar([ruta, *params])
            except Exception as e:
                apuntar(f"{c}: no se pudo lanzar: {e}")
                rc = -1
            apuntar(f"{c} {' '.join(params) or '(con ventanas)'}: código {rc} en {time.time() - t:.1f} s")
            if rc == 0 or rc in REINICIO or rc == CANCELADO:
                break
        if rc == 0 or rc in REINICIO:
            with open(puestos, "a", encoding="utf-8") as f:
                f.write(c + "\n")
        if rc in REINICIO:
            reinicio |= BIT_REINICIO[c]
        elif rc != 0:
            fallo = True
    res = 1 if fallo else (10 + reinicio) if reinicio else 0
    apuntar(f"fin: {res}")
    return res


if __name__ == "__main__":
    sys.exit(instalar(sys.argv[1:]))
