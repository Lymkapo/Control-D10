"""Pasa config.json (versión 1) al formato de la interfaz nueva, SIN perder perfiles.

config.json solo se LEE: el resultado va a un archivo aparte (config_nueva.json) y antes se guarda una copia de
config.json en copias/. Así la versión 1 sigue funcionando igual.

    python migrar.py            → enseña lo que saldría (no escribe nada)
    python migrar.py --escribir → copia de seguridad + config_nueva.json (si ya existe, no la pisa)
"""
import copy
import datetime
import json
import os
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)

import rutas  # noqa: E402

VIEJO = os.path.join(rutas.DATOS, "config.json")
NUEVO = os.path.join(rutas.DATOS, "config_nueva.json")
COPIAS = os.path.join(rutas.DATOS, "copias")

import datos  # noqa: E402

ACCIONES_MANDO = set(datos.SALIDAS_MANDO)


def perfil_nuevo(viejo):
    """Un perfil de la versión 1 → perfil de la interfaz nueva que se comporta IGUAL."""
    tipo = "ps4" if viejo.get("tipo", "ds4") == "ds4" else "x360"
    p = datos.perfil_defecto(tipo)
    # traseros
    for m, acc in (viejo.get("traseros") or {}).items():
        if m in ("M1", "M2"):
            p["botones"][m]["valor"] = [acc] if acc in ACCIONES_MANDO else []
    # palancas: la versión 1 NO tocaba la palanca (solo la sensibilidad): mismo tacto → sin zonas muertas
    # extra (el D10 ya trae la suya), lineal y recorrido «bruto» (sin recortar a círculo)
    sens = viejo.get("sensibilidad") or {}
    for lado in ("izq", "der"):
        pal = p["palancas"][lado]
        pal.update(dz_in=0, dz_out=100, recorrido="bruto",
                   sens=max(100, min(300, int(round(float(sens.get(lado, 1.0)) * 100 / 5) * 5))))
    # mando como teclado (antes «raton»)
    rt = viejo.get("raton") or {}
    ct = p["como_teclado"]
    for k in ("activo", "clic", "programa"):
        if k in rt:
            ct[k] = rt[k]
    if "nivel" in rt:
        ct["nivel"] = max(1, min(10, int(rt["nivel"])))
    ct["umbral"] = 40                                   # la versión 1 usaba 40 % fijo
    if rt.get("teclas"):
        ct["teclas"] = {**datos.TECLAS_FAVORITAS, **rt["teclas"]}
    # teclado + ratón → mando: mismo formato (bloquear: lo que no está = se bloquea, igual que kbm.py)
    if viejo.get("kbm"):
        k = copy.deepcopy(viejo["kbm"])
        p["kbm"] = {**p["kbm"], **k}
        p["kbm"]["raton"] = {**k.get("raton", {})} if k.get("raton") else p["kbm"]["raton"]
    p["macros"] = []                                   # la versión 1 no tenía macros
    return datos.completar(p, "d10")


def migrar(cfg_vieja):
    nuevo = {"version": 2, "perfil": cfg_vieja.get("perfil", "Normal"), "perfiles": {},
             "ui": {"tema": cfg_vieja.get("tema", "oscuro"), "pagina": "botones"},
             "kbm_raton": cfg_vieja.get("kbm_raton", {}),
             "migrado": {"de": "config.json", "cuando": datetime.datetime.now().isoformat(timespec="seconds")}}
    for nombre, pv in (cfg_vieja.get("perfiles") or {}).items():
        pn = perfil_nuevo(pv)
        guardados = [x for x in cfg_vieja.get("programas", []) if x and x != datos.TODO_EL_EQUIPO]
        if guardados:
            pn["como_teclado"]["guardados"] = guardados[:6]
        nuevo["perfiles"][nombre] = pn
    if not nuevo["perfiles"]:
        nuevo["perfiles"]["Normal"] = datos.perfil_defecto()
    if nuevo["perfil"] not in nuevo["perfiles"]:
        nuevo["perfil"] = next(iter(nuevo["perfiles"]))
    return nuevo


def copia_de_seguridad():
    """Copia config.json a copias/AAAA-MM-DD_HHMMSS_config.json (no borra nada)."""
    os.makedirs(COPIAS, exist_ok=True)
    destino = os.path.join(COPIAS, datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S") + "_config.json")
    shutil.copy2(VIEJO, destino)
    return destino


def asegurar(ruta_nueva=NUEVO, ruta_vieja=VIEJO):
    """Si no existe la config nueva, la crea migrando la vieja (con copia de seguridad). Devuelve un texto o ''."""
    if os.path.exists(ruta_nueva):
        return ""
    vieja = {}
    copia = ""
    if os.path.exists(ruta_vieja):
        with open(ruta_vieja, encoding="utf-8") as f:
            vieja = json.load(f)
        if ruta_vieja == VIEJO:
            copia = copia_de_seguridad()
    nueva = migrar(vieja)
    tmp = ruta_nueva + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(nueva, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta_nueva)
    if not vieja:
        return ""
    return f"Perfiles pasados al formato nuevo ({len(nueva['perfiles'])})." + (f" Copia: {copia}" if copia else "")


def main():
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    vieja = json.load(open(VIEJO, encoding="utf-8"))
    nueva = migrar(vieja)
    if "--escribir" in sys.argv:
        print(asegurar() or f"{NUEVO} ya existe: no se toca.")
    else:
        print(json.dumps(nueva, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
