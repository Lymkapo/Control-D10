"""Drivers que necesita la Ranura 1 (parte 2): HidHide (esconde el mando real) y ViGEmBus (mando virtual).

- estado(): qué hay instalado, leído del registro de Windows (Desinstalar programas), sin permiso de administrador.
- instalar(claves): lanza app/instalar_drivers.py como administrador (UN permiso de Windows), que instala los
  instaladores oficiales de app/drivers/.
Nunca desinstala nada ni toca las listas de HidHide.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

ORDEN = ["hidhide", "vigem"]
NOMBRES = {"hidhide": "HidHide", "vigem": "ViGEm Bus Driver"}      # DisplayName en «Desinstalar programas»
INSTALADOR = os.path.join(RAIZ, "instalar_drivers.py")
LOG = os.path.join(RAIZ, "instalar_drivers.log")
VP_D10 = ("VID_11C0&PID_5506", "VID_2345&PID_E062")               # cable, receptor
_CLAVES_REG = (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
               r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall")


def _leer_registro():
    """[{"DisplayName", "DisplayVersion"}, …] de los programas instalados (64 y 32 bits)."""
    import winreg
    res = []
    for ruta in _CLAVES_REG:
        try:
            raiz = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ruta)
        except OSError:
            continue
        with raiz:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(raiz, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(raiz, sub) as k:
                        d = {}
                        for campo in ("DisplayName", "DisplayVersion"):
                            try:
                                d[campo] = winreg.QueryValueEx(k, campo)[0]
                            except OSError:
                                pass
                        if "DisplayName" in d:
                            res.append(d)
                except OSError:
                    pass
    return res


SERVICIOS = {"hidhide": "HidHide", "vigem": "ViGEmBus"}         # servicio de Windows del driver


def servicio_valido(valores, existe=os.path.isfile):
    """¿El servicio es de un driver instalado de verdad? Tras desinstalar, Windows deja el servicio hasta reiniciar,
    marcado para borrar (DeleteFlag 1, Start 4) y sin su archivo .sys: ese no cuenta."""
    if valores.get("DeleteFlag") == 1 or valores.get("Start") == 4:
        return False
    ruta = valores.get("ImagePath") or ""
    windir = os.environ.get("SystemRoot", r"C:\Windows")
    if ruta.lower().startswith("\\systemroot\\"):
        ruta = windir + ruta[len("\\SystemRoot"):]
    elif ruta.startswith("\\??\\"):
        ruta = ruta[4:]
    elif ruta and not os.path.isabs(ruta):
        ruta = os.path.join(windir, ruta)
    return bool(ruta) and existe(ruta)


def _hay_servicio(clave):
    """¿Está el servicio del driver? (vale aunque se instalara con otro nombre o por otro programa)"""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Services\{SERVICIOS[clave]}") as k:
            valores = {}
            for campo in ("DeleteFlag", "Start", "ImagePath"):
                try:
                    valores[campo] = winreg.QueryValueEx(k, campo)[0]
                except OSError:
                    pass
    except OSError:
        return False
    return servicio_valido(valores)


def instalado(clave, leer=None, servicio=None):
    """¿Está el driver? Por su nombre en «Desinstalar programas» o, si no, por su servicio de Windows."""
    return version(clave, leer) is not None or (servicio or _hay_servicio)(clave)


def version(clave, leer=None):
    """Versión instalada de «hidhide» o «vigem», o None si no está."""
    for d in (leer or _leer_registro)():
        if d.get("DisplayName") == NOMBRES[clave]:
            return d.get("DisplayVersion") or "?"
    return None


def _mi00_d10():
    """Instancia de la parte Xbox (MI_00) del D10 conectado (cable o receptor), o None."""
    try:
        import pnp
        for vp in VP_D10:
            l = pnp.ids(rf"USB\{vp}&MI_00\*", presentes=True)
            if l:
                return l[0]
    except Exception:
        pass
    return None


def estado(leer=None, mi00="auto", en_pila=None, activo=None, servicio=None):
    """{"hidhide": {"version", "estado"}, "vigem": {...}}. estado: «ok», «falta» o, solo HidHide:
    «reiniciar» = instalado pero su driver aún no responde (Windows tiene que reiniciar) ·
    «reconectar» = instalado pero aún no está en la pila del mando conectado (desconectarlo y conectarlo una vez).
    version = "?" si se encontró solo por su servicio."""
    lista = (leer or _leer_registro)()
    servicio = servicio or _hay_servicio
    res = {}
    for clave in ORDEN:
        v = version(clave, leer=lambda: lista) or ("?" if servicio(clave) else None)
        res[clave] = {"version": v, "estado": "ok" if v else "falta"}
    if res["hidhide"]["version"]:
        if activo is None:
            import hidhide
            activo = hidhide.instalado
        if not activo():
            res["hidhide"]["estado"] = "reiniciar"
            return res
        inst = _mi00_d10() if mi00 == "auto" else mi00
        if inst:
            if en_pila is None:
                import hidhide
                en_pila = hidhide.en_pila
            if not en_pila(inst):
                res["hidhide"]["estado"] = "reconectar"
    return res


def falta(est):
    """Lo que hay que instalar, en orden."""
    return [c for c in ORDEN if est[c]["estado"] == "falta"]


def hay_aviso(est):
    """¿Hay que llamar la atención (punto rojo en el menú)? Falta algo o hay que reconectar el mando."""
    return any(est[c]["estado"] != "ok" for c in ORDEN)


def instalar(claves, ejecutar=None):
    """Instala «hidhide»/«vigem» con UN permiso de Windows. Devuelve el código de instalar_drivers.py
    (0 bien · 10 hay que reiniciar · 2 falta un instalador o no es el oficial · 1 falló) o None (permiso denegado)."""
    if ejecutar is None:
        import enchufe_real
        # sin límite: va en un hilo aparte; si se cortara, la app diría «falló» con el instalador aún en marcha
        ejecutar = lambda args: enchufe_real.ejecutar_admin(args, espera_ms=0xFFFFFFFF)  # noqa: E731
    return ejecutar([INSTALADOR, *claves])
