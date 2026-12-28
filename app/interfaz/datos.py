"""Datos del perfil: valores por defecto, nombres de botones (Xbox / PS4) y textos de lo que hace cada uno."""
import copy
import os
import sys

from teclado_tabla import nombre_tecla

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _RAIZ not in sys.path:
    sys.path.append(_RAIZ)               # al final: no se cuela delante de los módulos de la interfaz
from mandos.catalogo import FICHAS, ficha   # noqa: E402  (qué botones tiene cada modelo)

# Botones físicos del D10 (las claves son las del dibujo)
FRENTE = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "L3", "R3", "Arriba", "Abajo", "Izq", "Der",
          "Back", "Start", "Guide", "M"]
ATRAS = ["M1", "M2"]
TODOS = FRENTE + ATRAS
# Botones físicos de cada modelo de mando
BOTONES = {m: list(f.botones) for m, f in FICHAS.items()}
CRUCETA = ("Arriba", "Abajo", "Izq", "Der")

# Salidas posibles del mando virtual (pestaña «Mando» del panel)
SALIDAS_MANDO = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "L3", "R3", "Back", "Start",
                 "Arriba", "Abajo", "Izq", "Der", "Guide"]
# teclas frecuentes (código de posición, como en kbm.py): Espacio, Shift, Ctrl, Alt, Tab, Esc, Enter, Q E R F G C V 1–5
TECLAS = ["sc:39", "sc:2A", "sc:1D", "sc:38", "sc:0F", "sc:01", "sc:1C", "sc:10", "sc:12", "sc:13", "sc:21", "sc:22",
          "sc:2E", "sc:2F", "sc:02", "sc:03", "sc:04", "sc:05", "sc:06"]
RATON = ["Clic izquierdo", "Clic derecho", "Clic central", "Rueda arriba", "Rueda abajo", "Atrás", "Adelante"]

_XBOX = {"Back": "Vista", "Start": "Menú", "Guide": "Guía", "Arriba": "↑", "Abajo": "↓", "Izq": "←", "Der": "→"}
_PS4 = {"A": "✕", "B": "○", "X": "□", "Y": "△", "LB": "L1", "RB": "R1", "LT": "L2", "RT": "R2",
        "Back": "Share", "Start": "Options", "Guide": "PS", "Arriba": "↑", "Abajo": "↓", "Izq": "←", "Der": "→"}
# «Panel»: el clic del panel táctil del PS4 virtual (con «El juego ve: Xbox 360» no hace nada). Solo la manda de
# fábrica el panel de los mandos de PlayStation: no está en SALIDAS_MANDO (la rejilla «Mando»)
SALIDA_PANEL = "Panel"

# Cómo se llama cada botón físico en la interfaz (el mando, no lo que hace)
FISICO = {"A": "A", "B": "B", "X": "X", "Y": "Y", "LB": "LB", "RB": "RB", "LT": "LT", "RT": "RT",
          "L3": "Stick izq.", "R3": "Stick der.", "Arriba": "Cruceta ↑", "Abajo": "Cruceta ↓", "Izq": "Cruceta ←",
          "Der": "Cruceta →", "Back": "Vista", "Start": "Menú", "Guide": "Home", "M": "M",
          "M1": "M1", "M2": "M2", "M3": "M3", "M4": "M4", "Touch": "Panel táctil", "Mic": "Micro",
          "Captura": "Captura", "FnI": "Fn izq.", "FnD": "Fn der."}
TITULO = {"A": "Botón A", "B": "Botón B", "X": "Botón X", "Y": "Botón Y", "LB": "Bumper LB", "RB": "Bumper RB",
          "LT": "Gatillo LT", "RT": "Gatillo RT", "L3": "Stick izq. (L3)", "R3": "Stick der. (R3)",
          "Arriba": "Cruceta", "Abajo": "Cruceta", "Izq": "Cruceta", "Der": "Cruceta", "Back": "Botón Vista",
          "Start": "Botón Menú", "Guide": "Botón Home", "M": "Botón M", "M1": "Trasero M1", "M2": "Trasero M2",
          "M3": "Trasero M3", "M4": "Trasero M4", "Touch": "Panel táctil", "Mic": "Botón Micro",
          "Captura": "Botón Captura", "FnI": "Botón Fn izq.", "FnD": "Botón Fn der."}
# El D10 de fábrica: los traseros copian los sticks y M no manda nada al juego (los demás mandos: su ficha)
DE_FABRICA = ficha("d10").fabrica


def nombre_fisico(k, modelo="d10"):
    """Cómo se llama el botón físico k en ese mando: lo impreso en él o, si no, lo de siempre."""
    return ficha(modelo).rotulos.get(k) or FISICO.get(k, k)


def nombre_salida(k, tipo):
    """Nombre de una salida del mando virtual según lo que ve el juego (PS4 o Xbox 360)."""
    if k == SALIDA_PANEL:
        return "Panel táctil"
    return (_PS4 if tipo == "ps4" else _XBOX).get(k, k)


def boton_defecto(k, modelo="d10"):
    # doble / larga / soltar: otras formas de pulsarlo (botones del mando virtual; [] = nada)
    return {"tipo": "mando", "valor": list(ficha(modelo).fabrica.get(k, [k])), "turbo": False, "turbo_hz": 15,
            "mantener": False, "doble": [], "larga": [], "soltar": [], "larga_ms": 400}


def tiene_gestos(cfg_boton):
    """¿Usa pulsación doble, larga o al soltar?"""
    return bool(cfg_boton.get("doble") or cfg_boton.get("larga") or cfg_boton.get("soltar"))


def palanca_defecto():
    # filtros: interruptor de «Filtros del stick» (antitemblor + filtrado), POR PERFIL y apagado de fábrica.
    # filtrado: -10..10 (negativo = Suavidad, positivo = Vibración, 0 = apagado). centro: lo medido en «Medir mi
    # stick» (punto de partida del centro inteligente). centro_int: «Centro inteligente», APAGADO de fábrica
    # (procesado.CentroInteligente). medida: lo aplicado de «Medir mi stick» (cx, cy, temblor, dz, dz_antes) o None.
    # corregir_centro: viejo, ya no se usa. escala_x/y en %. borde: pulsar borde_boton desde borde_umbral %.
    # recorrido: «circulo», «cuadrado» o «bruto». rotacion: grados (−45..45, + = como las agujas del reloj).
    # diag: ancho de las diagonales (grados, 0..90) cuando la palanca funciona como Cruceta o W A S D.
    return {"dz_in": 5, "dz_out": 96, "antimuerta": 0, "sens": 100, "curva": "lineal", "curvatura": 50,
            "puntos": [0.2, 0.4, 0.6, 0.8], "antitemblor": 0, "inv_x": False, "inv_y": False,
            "recorrido": "circulo", "modo": "palanca", "filtros": False, "filtrado": 0, "escala_x": 100,
            "escala_y": 100, "anti_rebote": False, "borde": False, "borde_boton": "L3", "borde_umbral": 90,
            "centro": [0.0, 0.0], "corregir_centro": False, "centro_int": False, "ci_margen": 3, "ci_aplicado": None,
            "medida": None, "rotacion": 0, "diag": 45}


def modelo_de(perfil):
    """Modelo de mando de un perfil guardado: el del Xbox tiene botones y ninguno del D10 (M, M1, M2); si no, D10.
    Es una adivinanza: solo para archivos exportados viejos que no dicen de qué mando son."""
    b = perfil.get("botones") or {}
    return "xbox" if b and not {"M", "M1", "M2"} & set(b) else "d10"


def movimiento_defecto():
    """Giroscopio (movimiento.py). sens_*: 0,1–4 · suavizado: 0–4 · cuando: siempre | pulsado | alterna (con `boton`)."""
    return {"modo": "apagado", "cuando": "siempre", "boton": "RB", "sens_h": 1.8, "sens_v": 1.5, "lados": "girar", "inv_v": False,
            "suavizado": 1, "volante": {"giro_max": 90, "zona": 3, "eje": "lx"},
            "flick": {"activo": False, "tiempo": 0.10, "vuelta": None, "solo_girar": False}}


def zona_defecto():
    """Una zona del panel: como un botón, pero sin hacer nada."""
    return {**boton_defecto("A"), "valor": []}


def tactil_defecto():
    """Panel táctil (tactil.py). De fábrica, «Solo el clic»: el panel es un botón más (Touch, en Botones)."""
    return {"modo": "clic", "velocidad": 1.4, "aceleracion": 2, "clic": "izq", "tocar": True, "dos_dedos": True, "zonas": 4,
            "hundir": True, "acciones": [zona_defecto() for _ in range(6)]}


def luz_defecto():
    return {"modo": "perfil", "color": "#7c4dff", "brillo": 70, "parpadeo": True}


def extras_defecto(modelo):
    """Los apartados que solo tienen algunos mandos (según su ficha)."""
    e = ficha(modelo).extras
    return {**({"movimiento": movimiento_defecto()} if "giro" in e else {}), **({"tactil": tactil_defecto()} if "tactil" in e else {}),
            **({"luz": luz_defecto()} if "luz" in e else {})}


def _completar_extras(p, modelo):
    base = extras_defecto(modelo)
    for k in ("movimiento", "tactil", "luz"):
        if k not in base:
            p.pop(k, None)                      # perfil de otro mando: lo que este no tiene se quita
            continue
        v = {**base[k], **(p.get(k) or {})}
        if k == "movimiento":
            for g in ("volante", "flick"):
                v[g] = {**base[k][g], **(v.get(g) or {})}
        if k == "tactil":
            acc = [{**zona_defecto(), **a} for a in (v.get("acciones") or [])][:6]
            v["acciones"] = acc + [zona_defecto() for _ in range(6 - len(acc))]
        p[k] = v


def perfil_defecto(tipo="x360", modelo="d10"):
    return {**extras_defecto(modelo), "tipo": tipo, "botones": {k: boton_defecto(k, modelo) for k in ficha(modelo).botones},
            "palancas": {"izq": palanca_defecto(), "der": palanca_defecto()},
            "gatillos": {"izq": gatillo_defecto(), "der": gatillo_defecto()},
            "vibracion": vibracion_defecto(), "macros": [macro_nueva("Combo 1")], "shift": shift_defecto(modelo),
            "como_teclado": como_teclado_defecto(modelo), "kbm": kbm_defecto(), "juego": None,
            "cambiar_palancas": False, "cruceta": cruceta_defecto(), "combos": []}


def completar(perfil, modelo):
    """Rellena lo que falte en un perfil guardado (perfiles viejos o a medias) y deja solo los botones del modelo
    (un perfil del D10 pasado al Xbox pierde M/M1/M2, y al revés los gana de fábrica; Compartir, de perfiles viejos
    del Xbox, se quita). El modelo no se adivina: un perfil de PS4 perdería el panel."""
    base = perfil_defecto(perfil.get("tipo", "x360"), modelo)
    p = copy.deepcopy(perfil)
    p.setdefault("tipo", base["tipo"])
    _completar_extras(p, modelo)
    p.setdefault("juego", None)                 # perfil automático: el .exe que lo activa (o None)
    p["cambiar_palancas"] = bool(p.get("cambiar_palancas", False))
    p["cruceta"] = {**cruceta_defecto(), **(p.get("cruceta") or {})}
    viejos = p.get("botones") or {}
    p["botones"] = {k: {**v, **viejos.get(k, {})} for k, v in base["botones"].items()}
    for grupo in ("palancas", "gatillos"):
        p.setdefault(grupo, {})
        for k, v in base[grupo].items():
            p[grupo][k] = {**v, **p[grupo].get(k, {})}
    for grupo in ("vibracion", "shift", "como_teclado", "kbm"):
        p[grupo] = {**base[grupo], **p.get(grupo, {})}
    p["vibracion"].pop("cambiar", None)         # «Intercambiar motores» quitado: perfiles viejos lo pierden
    validos = set(ficha(modelo).botones)
    sh = p["shift"]
    sh["botones"] = {k: v for k, v in (sh.get("botones") or {}).items() if k in validos}
    if sh.get("boton") not in validos:
        sh["boton"] = base["shift"]["boton"]
    t = {k: v for k, v in (p["como_teclado"].get("teclas") or {}).items() if k in validos}
    p["como_teclado"]["teclas"] = {**{k: v for k, v in base["como_teclado"]["teclas"].items() if k not in t}, **t}
    p["kbm"]["raton"] = {**base["kbm"]["raton"], **p["kbm"].get("raton", {})}
    validos_combo = set(botones_combo(modelo))
    p["combos"] = [{**combo_nuevo(), **c, "botones": [k for k in c.get("botones", []) if k in validos_combo]}
                   for c in (p.get("combos") or []) if isinstance(c, dict)]
    p.setdefault("macros", base["macros"])
    p["macros"] = [{**macro_nueva(m.get("nombre", "Macro")), **m} for m in p["macros"]]
    return p


def texto_accion(cfg_boton, tipo, macros=None):
    """Lo que hace un botón, en corto (para las etiquetas): «A», «A + B», «Tecla Espacio», «Salto + Turbo»…"""
    v = cfg_boton.get("valor") or []
    t = cfg_boton.get("tipo", "mando")
    if not v:
        txt = "Sin función"
    elif t == "mando":
        txt = " + ".join(nombre_salida(x, tipo) for x in v)
    elif t == "teclado":
        txt = "Tecla " + " + ".join(nombre_tecla(x) for x in v)
    elif t == "raton":
        txt = v[0]
    else:
        txt = "Macro: " + v[0]
    if v and cfg_boton.get("turbo"):
        txt += " · Turbo"
    if v and cfg_boton.get("mantener"):
        txt += " · Fijo"
    return txt


def num_gestos(cfg_boton):
    """Cuántas formas de pulsarlo tiene, contando la normal (1 = solo la normal)."""
    return 1 + sum(bool(cfg_boton.get(k)) for k in ("doble", "larga", "soltar"))


# Nintendo tiene A/B y X/Y cambiados de sitio respecto a Xbox: «Como Switch Pro» manda la letra impresa y no el sitio
LETRAS = {"A": "B", "B": "A", "X": "Y", "Y": "X"}


def con_letras(k, cfg_boton):
    """Lo que hace el botón k con «Como Switch Pro»: si nadie lo ha cambiado, la letra que lleva impresa.
    («fijo»: el usuario eligió a propósito la salida que coincide con la de fábrica.)"""
    if k in LETRAS and cfg_boton.get("tipo", "mando") == "mando" and cfg_boton.get("valor") == [k] and not cfg_boton.get("fijo"):
        return {**cfg_boton, "valor": [LETRAS[k]]}
    return cfg_boton


def es_de_fabrica(k, cfg_boton, modelo="d10"):
    return cfg_boton == boton_defecto(k, modelo)


# ------------------------------------------------------------------------------------------------ fase 3
NIVELES_VIB = [0, 0.4, 0.7, 1.0, 1.3, 1.6]           # «No», 1…5 (3 = lo que pide el juego, tal cual)
RAPIDEZ = ["Baja", "Media", "Alta"]                  # disparo adaptativo: cuánto hay que aflojar (10 / 5 / 2 %)

# Acciones del mando que puede hacer una tecla o un botón del ratón (como ACCIONES_KBM de kbm.py)
ACCIONES_KBM = ["LS_arriba", "LS_abajo", "LS_izq", "LS_der", "RS_arriba", "RS_abajo", "RS_izq", "RS_der",
                "A", "B", "X", "Y", "LB", "RB", "LT", "RT", "L3", "R3", "Arriba", "Abajo", "Izq", "Der",
                "Back", "Start", "Guide"]
_STICKS = {"LS_arriba": "Stick izq. ↑", "LS_abajo": "Stick izq. ↓", "LS_izq": "Stick izq. ←", "LS_der": "Stick izq. →",
           "RS_arriba": "Stick der. ↑", "RS_abajo": "Stick der. ↓", "RS_izq": "Stick der. ←", "RS_der": "Stick der. →",
           "RS": "Stick derecho", "nada": "Sin asignar"}
BOTONES_RATON = [("izq", "Clic izquierdo"), ("der", "Clic derecho"), ("centro", "Clic de la rueda"),
                 ("x1", "Lateral X1 (atrás)"), ("x2", "Lateral X2 (adelante)"),
                 ("rueda_arriba", "Rueda arriba"), ("rueda_abajo", "Rueda abajo"), ("mover", "Movimiento")]
TODO_EL_EQUIPO = "*"

# la configuración de fábrica para «Mando como teclado» (= motor.TECLAS_FAVORITAS)
TECLAS_FAVORITAS = {
    "A": "sc:39", "B": "raton:izq", "X": "sc:21", "Y": "sc:10", "LB": "sc:02", "LT": "sc:03", "RT": "sc:04",
    "RB": "sc:05", "Start": "sc:01", "Back": "nada", "Guide": "nada", "L3": "nada", "R3": "nada",
    "Arriba": "nada", "Abajo": "sc:2A", "Izq": "sc:13", "Der": "sc:22", "M1": "nada", "M2": "nada",
}


def nombre_kbm(accion, tipo="x360"):
    """«LS_arriba» → «Stick izq. ↑»; «A» → «A» o «✕»."""
    return _STICKS.get(accion) or nombre_salida(accion, tipo)


def gatillo_defecto(lado=None):
    # dos etapas: media pulsación manda etapa_media; a fondo (desde etapa_punto %) etapa_fondo (+ la media si
    # etapa_sigue). Listas de botones del mando virtual; [] en la media = «la del propio gatillo» (se rellena al
    # encenderlo, ver pag_gatillos).
    return {"inicio": 0, "maximo": 100, "antimuerta": 0, "curva": "lineal", "curvatura": 50,
            "puntos": [0.2, 0.4, 0.6, 0.8], "disparo": "normal", "punto": 30, "rapidez": 1, "como_boton": False,
            "dos_etapas": False, "etapa_media": [], "etapa_fondo": [], "etapa_sigue": True, "etapa_punto": 80}


def vibracion_defecto():
    return {"activa": True, "intensidad": 100, "izq": 3, "der": 3}


# ------------------------------------------------------------------------------------------------ funciones extra 2
def cruceta_defecto():
    """«Solo 4 direcciones» de la cruceta física: si pulsas dos, gana la última («ultima») o la primera."""
    return {"cuatro": False, "gana": "ultima"}


def combo_nuevo():
    """Combo: los botones físicos que se pulsan a la vez (2 o 3) y lo que hacen (como un botón: mando, teclado,
    ratón o macro)."""
    return {"botones": [], "tipo": "mando", "valor": []}


def botones_combo(modelo="d10"):
    """Botones que pueden formar un combo: sin gatillos (van en analógico) ni M (en el D10 es el turbo del mando)."""
    return [k for k in ficha(modelo).botones if k not in ("LT", "RT", "M")]


def texto_combo(c, modelo="d10"):
    """«LB + RB»."""
    return " + ".join(nombre_fisico(k, modelo) for k in c.get("botones", [])) or "Sin botones"


def combo_valido(c):
    return len(set(c.get("botones", []))) >= 2 and bool(c.get("valor"))


# Cambiar de perfil con el mando (de cada mando, no de cada perfil): mantener «boton» y pulsar LB / RB
# DESACTIVADA: no sale en Ajustes y siempre va apagada.
# El código sigue dentro; para recuperarla, poner True.
CAMBIO_PERFIL_DISPONIBLE = False
BOTONES_CAMBIO = {m: ["Guide", "Back", "Start", *f.atras] for m, f in FICHAS.items()}


def cambio_perfil_defecto():
    return {"activo": False, "boton": "Guide", "vibrar": True}


def macro_nueva(nombre):
    return {"nombre": nombre, "pasos": [{"boton": "A", "pulsado": 100, "espera": 50}], "modo": "una",
            "repetir": 500, "parar_al_soltar": True}


def shift_defecto(modelo="d10"):
    return {"activa": False, "boton": ficha(modelo).shift, "modo": "mantener", "botones": {}}


def como_teclado_defecto(modelo="d10"):
    validos = ficha(modelo).botones
    t = {k: v for k, v in TECLAS_FAVORITAS.items() if k in validos}
    t.update({k: "nada" for k in validos if k not in t and k != "M"})
    return {"activo": False, "nivel": 5, "umbral": 40, "clic": False, "programa": TODO_EL_EQUIPO, "teclas": t}


def kbm_defecto():
    """Como KBM_BASE de kbm.py: teclado + ratón → mando."""
    return {"teclas": {"sc:11": "LS_arriba", "sc:1E": "LS_izq", "sc:1F": "LS_abajo", "sc:20": "LS_der", "sc:39": "A",
                       "sc:2A": "Abajo", "sc:10": "Y", "sc:21": "X", "sc:1D": "L3"},
            "bloquear": {}, "raton": {"izq": "B", "mover": "RS"}, "rampa0": 21, "rampa_t": 0.10,
            "opuestas": "ultima", "sens": 5, "anti": 7, "vuelta": 30, "programa": TODO_EL_EQUIPO, "vigilante": True}
