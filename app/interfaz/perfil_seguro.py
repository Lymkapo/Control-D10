"""Un perfil importado puede venir de cualquiera. Antes de guardarlo se comprueba que cada dato es de su tipo y que el motor lo
entiende: uno estropeado, una vez guardado, no dejaría abrir la app. Un perfil solo son datos; nunca se ejecuta nada de él."""
import math
import time

import datos

MAX_ARCHIVO = 1 << 20                        # un perfil de verdad ocupa menos de 50 KB
MAX_NUMERO, MAX_TEXTO, MAX_LISTA, MAX_HONDO = 1e5, 120, 64, 6
_SALIDAS = ("valor", "doble", "larga", "soltar")            # lo que hace un botón: siempre una lista de textos


def _numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= MAX_NUMERO and math.isfinite(v)


def _sano(v, hondo=0):
    """Un dato que no se sabe de qué tipo debe ser: que al menos sea normal."""
    if v is None or isinstance(v, bool) or _numero(v):
        return True
    if isinstance(v, str):
        return len(v) <= MAX_TEXTO
    if hondo >= MAX_HONDO or not isinstance(v, (list, dict)) or len(v) > MAX_LISTA:
        return False
    return all(_sano(x, hondo + 1) for x in (v.values() if isinstance(v, dict) else v))


def _como(v, base):
    """¿Es v del mismo tipo que base, por dentro también?"""
    if base is None:
        return _sano(v)
    if isinstance(base, bool):
        return isinstance(v, bool)
    if isinstance(base, (int, float)):
        return _numero(v)
    if isinstance(base, str):
        return isinstance(v, str) and len(v) <= MAX_TEXTO
    if isinstance(base, dict):
        return isinstance(v, dict) and len(v) <= MAX_LISTA and all(k in v for k in base) and all(
            isinstance(x, list) and len(x) <= 8 and all(isinstance(t, str) and len(t) <= MAX_TEXTO for t in x) if k in _SALIDAS
            else _como(x, base[k]) if k in base else _sano(x) for k, x in v.items())
    if not isinstance(v, list) or len(v) > MAX_LISTA:
        return False
    if base and _numero(base[0]) and len(v) != len(base):   # puntos de una curva, centro…
        return False
    return all(_como(x, base[0]) for x in v) if base else _sano(v)


def vale(p, modelo):
    """¿Se puede guardar este perfil, ya completo (datos.completar)?"""
    try:
        base = datos.perfil_defecto(modelo=modelo)
        base.pop("kbm", None)
        boton = datos.boton_defecto("A", modelo)
        if not (_como(p, base) and all(_como({**boton, **b}, boton) for b in p["shift"]["botones"].values())
                and all(_como(c, datos.combo_nuevo()) for c in p["combos"])):
            return False
        import motor_perfil
        t = motor_perfil.Transformador(p, modelo)
        t0, n = time.perf_counter(), 0
        for k in list(p["botones"]) + [None]:                # cada botón, pulsado y suelto, con las palancas a varias alturas
            for fis, v in (({k} if k else set(), 1.0), (set(), 0.4), (set(), 0.0)):
                t.procesar(fis, v, -v, -v, v, v, v, t0 + n * 0.05)
                n += 1
        t.soltar()
        return True
    except Exception:       # noqa: BLE001  (lo que el motor no entienda, no vale)
        return False
