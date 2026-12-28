"""Arreglo al iniciar Windows: si se fue la luz o el PC se reinició de golpe con la Ranura 1 puesta (método HidHide),
el mando se quedó escondido en HidHide. Al entrar en la sesión, esto lo destapa sin abrir la app.

- Sin ventanas (pythonw) y sin admin. Lo lanza Windows desde HKCU\\...\\Run («Control D10 · arreglo»); la app lo
  pone (o corrige la ruta) cada vez que se abre.
- Si la app está abierta (su cerrojo «ControlD10_app»), no hace nada.
- Lee el apunte `hidhide` de config_nueva.json y llama a hidhide.mostrar:
  quita SOLO lo nuestro de la lista negra y deja Active como estaba. Vale para cualquier mando (el apunte guarda las instancias).
- NUNCA escribe la config (la app, al abrirse, ve el apunte, lo deshace otra vez sin daño y lo borra), ni toca la
  puerta XboxGIP (tras reiniciar Windows ya la devolvió de fábrica).
- Registro corto en arreglo_inicio.log.
"""
import ctypes
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)

NOMBRE = "Control D10 · devolver el mando"
CLAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"
sys.path.insert(0, os.path.join(AQUI, "interfaz"))
import rutas  # noqa: E402

CONFIG = os.path.join(rutas.DATOS, "config_nueva.json")
LOG = os.path.join(rutas.DATOS, "arreglo_inicio.log")
MUTEX = "ControlD10_app"            # = enchufe_real.MUTEX


def _log(s):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}\n")
    except OSError:
        pass


def app_abierta():
    """¿Está la app abierta? (su cerrojo existe)."""
    k = ctypes.windll.kernel32
    k.OpenMutexW.restype = ctypes.c_void_p
    h = k.OpenMutexW(0x00100000, False, MUTEX)          # SYNCHRONIZE
    if h:
        k.CloseHandle(ctypes.c_void_p(h))
        return True
    return False


def _apunte(config):
    """El apunte `hidhide` de una config; None si no hay, no existe el archivo o está roto."""
    try:
        with open(config, encoding="utf-8") as f:
            return (json.load(f) or {}).get("hidhide")
    except (OSError, ValueError, AttributeError):
        return None


def arreglar(configs=(CONFIG,), app_abierta=app_abierta, hh=None):
    """«app abierta» | «nada» | «destapado» | «no se pudo: …». Solo destapa; nunca escribe las configs.
    Si una falla, sigue con la otra."""
    if app_abierta():
        r = "app abierta"
    else:
        r, error = "nada", None
        for ap in filter(None, map(_apunte, configs)):
            try:
                import hidhide
                hidhide.mostrar(hh or hidhide.HidHide(), ap)
                r = "destapado"
            except Exception as e:      # noqa: BLE001  (HidHide ocupado o no instalado, apunte raro)
                error = e
        if error is not None:
            r = f"no se pudo: {error}"[:200]
    _log(r)
    return r


def orden():
    """Lo que Windows ejecuta al entrar: el pythonw de la instalación de Python (como ejecutar_admin) y este script."""
    pyw = os.path.join(sys.base_exec_prefix, "pythonw.exe")
    return f'"{pyw}" "{os.path.join(AQUI, "arreglo_inicio.py")}"'


def _leer_reg():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE) as k:
            return winreg.QueryValueEx(k, NOMBRE)[0]
    except OSError:
        return None


def _escribir_reg(valor):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, CLAVE, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, NOMBRE, 0, winreg.REG_SZ, valor)


def registrar(leer=None, escribir=None):
    """Pone el arreglo en el inicio de Windows si falta o la ruta cambió. True si queda bien."""
    leer, escribir = leer or _leer_reg, escribir or _escribir_reg
    try:
        v = orden()
        if leer() != v:
            escribir(v)
        return True
    except OSError as e:
        _log(f"no se pudo registrar en el inicio: {e}")
        return False


if __name__ == "__main__":
    try:
        arreglar()
    except Exception as e:              # noqa: BLE001  (sin ventanas: solo al registro)
        _log(f"error: {e!r}")
