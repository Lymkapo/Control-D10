"""«Copiar informe» (Ajustes): lo que hace falta para entender un fallo, sin datos personales.

tapar(texto)   quita nombre de usuario, carpetas personales, nombre del PC, series y direcciones. También lo usa errores.log.
hacer(v)       el informe, como texto."""
import os
import platform
import re
import sys

_REGLAS = [
    (r"[A-Z]:[\\/]+Users[\\/]+[^\\/\r\n\"'<>|:*?]+", "%USERPROFILE%"),
    (r"(VID_[0-9A-F]{4}&PID_[0-9A-F]{4}[^\\#\s\"']*[\\#]+)[^\\#\s\"']+", r"\1(serie)"),
    (r"(?:DEV_|BluetoothDevice_|&)[0-9A-F]{12}(?![0-9A-F])", "(bluetooth)"),
    (r"(?<![0-9A-F])(?:[0-9A-F]{2}[:-]){5}[0-9A-F]{2}(?![0-9A-F])", "(bluetooth)"),
    (r"S-1-5-21(?:-\d+)+", "(cuenta)"),
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "(correo)"),
    (r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", "(ip)"),
]


def tapar(texto):
    for patron, por in _REGLAS:
        texto = re.sub(patron, por, texto, flags=re.I)
    for variable, por in (("USERNAME", "(usuario)"), ("COMPUTERNAME", "(pc)")):
        v = os.environ.get(variable, "")
        if len(v) > 1:
            texto = re.sub(rf"(?<!\w){re.escape(v)}(?!\w)", por, texto, flags=re.I)
    return texto


def _windows():
    v = sys.getwindowsversion()
    return f"Windows {'11' if v.build >= 22000 else '10'} ({v.build}, {platform.machine()})"


def _pantalla(v):
    import zoom
    r = v.root
    return f"{r.real_winfo_screenwidth()}×{r.real_winfo_screenheight()} · Windows {zoom.de_windows() * 100:.0f} % · app {zoom.K * 100:.0f} %"


def _drivers():
    import drivers
    return ", ".join(f"{k} {d.get('version') or '-'} ({d.get('estado')})" for k, d in drivers.estado().items())


def _mandos(v):
    e, res = v.e, []
    for i in e.orden():
        t = e.cfg["mandos"][i]
        a = (getattr(e, "aparatos", None) or {}).get(i)
        vid, pid = t.get("vidpid") or (0, 0)
        res.append(f"  - {e.modelo(i)} · {vid:04X}:{pid:04X} · "
                   + (f"{a.conexion}, {a.tipo}" if a else "sin conectar"))
    return "\n" + "\n".join(res) if res else "ninguno"


def _errores(n=60):
    import registro_errores
    try:
        with open(registro_errores.LOG, encoding="utf-8", errors="replace") as f:
            return "\n" + "".join(f.readlines()[-n:]).rstrip()
    except OSError:
        return "ninguno"


def _nombres_puestos(v):
    """Los nombres que alguien puso a sus mandos (los de fábrica no dicen nada de nadie)."""
    try:
        return {t["nombre"] for t in v.e.cfg["mandos"].values() if len(t.get("nombre", "")) > 2 and t["nombre"] != t.get("de_fabrica")}
    except (AttributeError, KeyError, TypeError):
        return set()


def hacer(v):
    import idioma
    import marca
    partes = [("Windows", _windows), ("Pantalla", lambda: _pantalla(v)), ("Idioma", lambda: idioma.actual()),
              ("Drivers", _drivers), ("Mandos", lambda: _mandos(v)),
              ("Aviso", lambda: str(v.e.estado().get("aviso") or "ninguno")), ("Últimos errores", _errores)]
    lineas = [f"{marca.NOMBRE} {marca.VERSION}"]
    for nombre, dato in partes:
        try:
            lineas.append(f"{nombre}: {dato()}")
        except Exception as e:           # noqa: BLE001  (un dato que falla no deja sin informe)
            lineas.append(f"{nombre}: no se pudo leer ({type(e).__name__})")
    texto = "\n".join(lineas)
    for nombre in sorted(_nombres_puestos(v), key=len, reverse=True):      # «El mando de Ana»: tampoco hace falta
        texto = texto.replace(nombre, "(nombre del mando)")
    return tapar(texto)
