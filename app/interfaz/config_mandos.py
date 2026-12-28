"""Configuración con varios mandos: cada mando con sus perfiles; teclado+ratón → mando, común.

La forma de la config está en lista_mandos.py (una tarjeta por mando físico, con id «t1», «t2»…).
Una config de antes de la lista se lee como dos tarjetas con id «d10» y «xbox»; la de verdad se vacía después
(lista_mandos.empezar_vacia). La forma vieja (perfil / perfiles arriba, un kbm dentro de cada perfil) se pasa sola con asegurar():
los perfiles van al D10, el kbm común es el del perfil activo y el Xbox empieza con «Normal» de fábrica.
Lógica pura: no lee ni escribe archivos (eso lo hace el enchufe, con copia de seguridad).
"""
import copy

import datos
import modelos
import perfil_seguro

MAX_PERFILES = 8
NO_VALE = "No es un perfil de Control D10"


def _limpio(perfil, modelo):
    """Perfil completo para ese modelo y sin kbm (va aparte, común)."""
    p = datos.completar(perfil, modelo)
    p.pop("kbm", None)
    return p


DE_ANTES = ("d10", "xbox")              # los dos mandos de la config sin lista: su id es su modelo


def modelo(cfg, mando):
    """Modelo de la tarjeta (en las de antes, el id)."""
    return cfg["mandos"][mando].get("modelo") or mando


def _completa(d, m):
    """Que a la tarjeta d, del modelo m, no le falte nada. → ¿cambió?"""
    cambiado = False
    if not d.get("perfiles"):
        d["perfiles"] = {"Normal": _limpio(datos.perfil_defecto(modelo=m), m)}
        cambiado = True
    if d.get("perfil") not in d["perfiles"]:
        d["perfil"] = next(iter(d["perfiles"]))
        cambiado = True
    for n, p in list(d["perfiles"].items()):
        q = _limpio(p, m)                   # completo para su modelo y sin kbm
        if q != p:
            d["perfiles"][n] = q
            cambiado = True
    nombre = d.get("nombre") or modelos.nombre(m)
    for k, v in {"modelo": m, "nombre": nombre, "de_fabrica": nombre, "claves": [], "vias": {}, "vidpid": [0, 0]}.items():
        if k not in d:
            d[k] = v
            cambiado = True
    return cambiado


def asegurar(cfg):
    """→ (cfg en la forma nueva, cambiado). No toca el diccionario que recibe."""
    c = copy.deepcopy(cfg)
    cambiado = False
    if "mandos" not in c:
        perfiles = c.pop("perfiles", None) or {"Normal": datos.perfil_defecto()}
        activo = c.pop("perfil", None)
        if activo not in perfiles:
            activo = next(iter(perfiles))
        kbm = (perfiles[activo].get("kbm") or {})
        c["kbm"] = {**datos.kbm_defecto(), **kbm}
        c["kbm"]["raton"] = {**datos.kbm_defecto()["raton"], **kbm.get("raton", {})} if kbm.get("raton") \
            else datos.kbm_defecto()["raton"]
        c["mandos"] = {"d10": {"perfil": activo, "perfiles": {n: _limpio(p, "d10") for n, p in perfiles.items()}}}
        c.setdefault("pestana", "d10")
        c.setdefault("juega", None)
        cambiado = True
    if c.get("formato") != 2:               # de antes de la lista: un D10 y un Xbox
        for m in DE_ANTES:
            if m not in c["mandos"]:
                c["mandos"][m] = {"perfil": "Normal", "perfiles": {"Normal": _limpio(datos.perfil_defecto(modelo=m), m)}}
        c["orden"] = [m for m in DE_ANTES] + [m for m in c["mandos"] if m not in DE_ANTES]
        c["formato"] = 2
        cambiado = True
    orden = [i for i in c.get("orden", []) if i in c["mandos"]]
    orden += [i for i in c["mandos"] if i not in orden]
    if orden != c.get("orden"):
        c["orden"] = orden
        cambiado = True
    for i in orden:
        cambiado |= _completa(c["mandos"][i], modelo(c, i))
    if "siguiente" not in c:
        c["siguiente"] = 1 + max([int(i[1:]) for i in orden if i[:1] == "t" and i[1:].isdigit()], default=0)
        cambiado = True
    if "kbm" not in c:
        c["kbm"] = datos.kbm_defecto()
        cambiado = True
    if c.get("pestana") not in orden and (orden or c.get("pestana") is not None or "pestana" not in c):
        c["pestana"] = orden[0] if orden else None
        cambiado = True
    if "juega" not in c or c["juega"] not in (None, *orden):
        c["juega"] = None
        cambiado = True
    return c, cambiado


def para_guardar(cfg):
    """Copia para escribir en el archivo: los perfiles sin kbm (en memoria pueden llevar el común enganchado)."""
    c = dict(cfg)
    c["mandos"] = {m: {**d, "perfiles": {n: {k: v for k, v in p.items() if k != "kbm"}
                                         for n, p in d["perfiles"].items()}}
                   for m, d in cfg["mandos"].items()}
    return c


def nombre_libre(cfg, mando, nombre):
    nombre = (str(nombre).strip() or "Perfil")[:40]
    ps = cfg["mandos"][mando]["perfiles"]
    if nombre not in ps:
        return nombre
    i = 2
    while f"{nombre} ({i})" in ps:
        i += 1
    return f"{nombre} ({i})"


def _meter(cfg, mando, nombre, perfil):
    ps = cfg["mandos"][mando]["perfiles"]
    if len(ps) >= MAX_PERFILES:
        raise ValueError(f"Ese mando ya tiene {MAX_PERFILES} perfiles: borra uno antes.")
    n = nombre_libre(cfg, mando, nombre)
    perfil["juego"] = None                 # el perfil automático no viaja con la copia
    ps[n] = _limpio(perfil, modelo(cfg, mando))
    return n


def copiar(cfg, de, nombre, a, nombre_nuevo):
    """Copia el perfil «nombre» del mando «de» al mando «a». Lo que «a» no tiene no se copia. → nombre final."""
    return _meter(cfg, a, nombre_nuevo, copy.deepcopy(cfg["mandos"][de]["perfiles"][nombre]))


def exportar(cfg, mando, nombre):
    p = copy.deepcopy(cfg["mandos"][mando]["perfiles"][nombre])
    p.pop("kbm", None)
    p.pop("juego", None)
    return {"control_d10": 1, "mando": modelo(cfg, mando), "nombre": nombre, "perfil": p}


def importar(cfg, mando, dic):
    """Perfil exportado (dict) → perfiles de «mando». ValueError si no es un perfil de Control D10. → nombre final."""
    if not isinstance(dic, dict) or dic.get("control_d10") != 1 or not isinstance(dic.get("perfil"), dict) \
            or not isinstance(dic["perfil"].get("botones", {}), dict):
        raise ValueError(NO_VALE)
    try:
        p = _limpio(dic["perfil"], modelo(cfg, mando))
    except (TypeError, AttributeError, KeyError, ValueError, RecursionError):
        raise ValueError(NO_VALE)
    p["juego"] = None
    if not perfil_seguro.vale(p, modelo(cfg, mando)):
        raise ValueError(NO_VALE)
    return _meter(cfg, mando, dic.get("nombre") or "Importado", p)
