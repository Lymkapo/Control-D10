"""Apartados del perfil: qué parte guarda y restablece cada pantalla.

Cada pantalla (Botones, Palancas, Gatillos…) tiene su propio Guardar y Restablecer, y solo tocan SU parte del perfil:
- Guardar: pasa al perfil guardado solo lo de ese apartado.
- Restablecer: vuelve a lo último guardado solo en ese apartado (las dos palancas, los dos gatillos, todos los
  botones…). Los cambios sin guardar de los demás apartados se quedan como están.

Si una pantalla cambia algo de otra parte (p. ej. Macros pone «Se lanza con» en un botón), ese cambio cuenta como de
la pantalla que lo hizo: se guarda y se restablece con ella (`apuntar`).
"""
import copy

KBM_TECLADO = ("teclas", "bloquear", "rampa0", "rampa_t", "opuestas", "programa", "vigilante")
KBM_RATON = ("raton", "sens", "anti", "vuelta")

RUTAS = {
    "botones": [("botones",), ("cruceta",), ("combos",)],
    "palancas": [("palancas",), ("cambiar_palancas",)],
    "gatillos": [("gatillos",)],
    "vibracion": [("vibracion",), ("luz",)],
    "movimiento": [("movimiento",)],
    "tactil": [("tactil",)],
    "macros": [("macros",)],
    "shift": [("shift",)],
    "como_teclado": [("como_teclado",)],
    "teclado": [("kbm", c) for c in KBM_TECLADO],
    "raton": [("kbm", c) for c in KBM_RATON],
}

NOMBRES = {"botones": "Botones", "palancas": "Palancas", "gatillos": "Gatillos", "vibracion": "Vibración",
           "macros": "Macros", "shift": "Capa Shift", "como_teclado": "Mando como teclado", "teclado": "Teclado",
           "raton": "Ratón", "movimiento": "Movimiento", "tactil": "Panel táctil"}

_FALTA = object()


def _leer(d, ruta):
    for k in ruta:
        try:
            d = d[k]
        except (KeyError, IndexError, TypeError):
            return _FALTA
    return d


def _escribir(d, ruta, valor):
    for k in ruta[:-1]:
        if isinstance(d, dict):
            d = d.setdefault(k, {})
        else:
            d = d[k]
    if valor is _FALTA:
        if isinstance(d, dict):
            d.pop(ruta[-1], None)
    else:
        d[ruta[-1]] = copy.deepcopy(valor)


def _cubierta(ap, ruta):
    return any(tuple(ruta[:len(r)]) == r for r in RUTAS.get(ap, ()))


def apuntar(extra, ap, ruta):
    """Una pantalla cambió `ruta`: si no es de su apartado, se apunta como suya."""
    if ap in RUTAS and not _cubierta(ap, ruta):
        extra.setdefault(ap, set()).add(tuple(ruta))


def rutas(ap, extra):
    return list(RUTAS[ap]) + sorted(extra.get(ap, ()), key=len)


def distinto(borrador, guardado, ap, extra):
    return any(_leer(borrador, r) != _leer(guardado, r) for r in rutas(ap, extra))


def copiar(origen, destino, ap, extra):
    """Pasa el apartado `ap` de `origen` a `destino` (sin tocar lo demás)."""
    for r in rutas(ap, extra):
        _escribir(destino, r, _leer(origen, r))
    extra.pop(ap, None)
