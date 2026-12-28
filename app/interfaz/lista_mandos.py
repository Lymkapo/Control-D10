"""Reglas de la lista de mandos: cada tarjeta es un mando físico. Lógica pura sobre la config (no toca nada más).

    cfg = {"formato": 2, "mandos": {"t1": {"modelo", "nombre", "de_fabrica", "claves": [...], "vias": {clave: conexión},
           "vidpid": [v, p], "perfil", "perfiles", "calibracion", …}}, "orden": ["t1"], "siguiente": 2,
           "pestana": "t1" | None, "juega": None | "t1", "kbm", "kbm_raton", "ui", …}

Ningún mando se añade solo: casar() dice cuál es cada tarjeta, cuáles son nuevos y cuáles hay que preguntar.
"""
import copy

import datos
from mandos import catalogo

SE_QUEDAN = ("version", "ui", "kbm", "kbm_raton", "hidhide", "xboxgip", "migrado")
LARGO = 40


def empezar_vacia(cfg):
    """La config de siempre, sin mandos: cada uno se añade con «+ Añadir mando»."""
    c = {k: copy.deepcopy(cfg[k]) for k in SE_QUEDAN if k in cfg}
    c.setdefault("kbm", datos.kbm_defecto())
    c.setdefault("ui", {"tema": "oscuro", "pagina": "botones"})
    c.update(formato=2, mandos={}, orden=[], siguiente=1, pestana=None, juega=None)
    return c


def _libre(cfg, nombre):
    usados = {t.get(k) for t in cfg["mandos"].values() for k in ("nombre", "de_fabrica")}
    n, i = nombre, 2
    while n in usados:
        n, i = f"{nombre} ({i})", i + 1
    return n


def nombre_nuevo(cfg, aparato):
    f = catalogo.ficha(aparato.modelo)
    nombre = f.nombre if f.modelo not in ("generico", "xinput") else " ".join(aparato.nombre_windows.split()) or "Mando genérico"
    return _libre(cfg, nombre[:LARGO])


def tarjeta(modelo, nombre):
    tipo = "ps4" if catalogo.ficha(modelo).familia in ("ds4", "dualsense") else "x360"      # así sale también el panel
    p = datos.perfil_defecto(tipo, modelo)
    p.pop("kbm", None)
    return {"modelo": modelo, "nombre": nombre, "de_fabrica": nombre, "claves": [], "vias": {}, "vidpid": [0, 0],
            "perfil": "Normal", "perfiles": {"Normal": datos.completar(p, modelo)}, "calibracion": {}}


def anadir(cfg, aparato):
    """Tarjeta nueva para ese mando, al final de la lista y abierta. → su id (no se reutilizan)."""
    t = tarjeta(aparato.modelo, nombre_nuevo(cfg, aparato))
    t["perfiles"]["Normal"].pop("kbm", None)
    n = cfg.get("siguiente", 1)
    while f"t{n}" in cfg["mandos"]:
        n += 1
    cfg["siguiente"] = n + 1
    cfg["mandos"][f"t{n}"] = t
    cfg["orden"].append(f"t{n}")
    cfg["pestana"] = f"t{n}"
    _apuntar(t, aparato)
    return f"t{n}"


def _apuntar(t, aparato):
    if aparato.clave not in t["claves"]:
        t["claves"].append(aparato.clave)
    t["vias"][aparato.clave] = aparato.conexion
    t["vidpid"] = [aparato.vid, aparato.pid]


def renombrar(cfg, i, texto):
    t = cfg["mandos"][i]
    t["nombre"] = " ".join(str(texto).split())[:LARGO].strip() or t["de_fabrica"]


def quitar(cfg, i):
    cfg["mandos"].pop(i, None)
    pos = cfg["orden"].index(i) if i in cfg["orden"] else 0
    cfg["orden"] = [x for x in cfg["orden"] if x != i]
    if cfg.get("juega") == i:
        cfg["juega"] = None
    if cfg.get("pestana") not in cfg["orden"]:
        cfg["pestana"] = cfg["orden"][min(pos, len(cfg["orden"]) - 1)] if cfg["orden"] else None


def es_este(cfg, i, aparato):
    """«Es este»: ese mando es la tarjeta i. Un mando sin serie solo se reconoce por el último puerto donde estuvo."""
    t = cfg["mandos"][i]
    if aparato.serie is None:
        for k in [k for k in t["claves"] if k.startswith("puerto:")]:
            t["claves"].remove(k)
            t["vias"].pop(k, None)
    _apuntar(t, aparato)


def _tuyo(t, a):
    if a.clave in t["claves"]:
        return True
    return not t["claves"] and t["modelo"] == a.modelo           # tarjeta de antes, sin serie apuntada


def _via(a):
    return "receptor" if a.conexion == "receptor" else "cable"


def casar(cfg, aparatos):
    """→ ({id: aparato}, mandos nuevos, [(id, [aparatos que podrían ser ese])…]). Apunta en la tarjeta la serie o el
    puerto que se acaba de reconocer; quien llama guarda la config si cambió."""
    mandos = cfg["mandos"]
    casados, quedan = {}, []
    for a in sorted(aparatos, key=lambda a: (a.conexion != "cable", a.clave)):      # cable y receptor: manda el cable
        i = next((i for i in cfg["orden"] if _tuyo(mandos[i], a)), None)
        if i is None:
            quedan.append(a)
            continue
        if i not in casados:
            casados[i] = a
        if a.clave not in mandos[i]["claves"] or i not in casados or casados[i] is a:
            _apuntar(mandos[i], a)
    nuevos, dudas = [], []
    for a in quedan:
        libres = [i for i in cfg["orden"] if mandos[i]["modelo"] == a.modelo]
        if a.modelo == "d10":
            otra = "cable" if _via(a) == "receptor" else "receptor"
            posibles = [i for i in libres if set(mandos[i]["vias"].values()) == {otra}]
            if len(posibles) == 1:
                i = posibles[0]
                _apuntar(mandos[i], a)
                casados.setdefault(i, a)
                continue
        else:
            posibles = [i for i in libres if i not in casados and a.serie is None and mandos[i]["vidpid"] == [a.vid, a.pid]
                        and all(k.startswith("puerto:") for k in mandos[i]["claves"])]
        nuevos.append(a)
        for i in posibles:
            d = next((d for d in dudas if d[0] == i), None)
            d[1].append(a) if d else dudas.append((i, [a]))
    return casados, nuevos, dudas
