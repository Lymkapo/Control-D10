"""Tamaño de la ventana, temas (paleta + forma de las piezas + letra) y fuentes de la interfaz.

Tres temas, cada uno con versión OSCURA y CLARA (el botón de la luna cambia entre las dos):
- «tactil» (por defecto): piezas en relieve que se hunden al elegirlas, morado con brillo, Segoe UI Variable.
- «instrumento»: plano, líneas finas, lo elegido con subrayado morado, Bahnschrift.
- «plano»: plano técnico azul noche con rejilla, ámbar para lo elegido y cian para los valores, Bahnschrift.
Textos con contraste ≥ 4,5 sobre su fondo.

C["nombre"] = «oscuro» | «claro» (el modo; muchas piezas lo miran) y C["tema"] = «tactil» | «instrumento» | «plano».
"""
W, H = 1340, 688

TOP = 64            # alto de la barra superior
LAT = 220           # ancho del menú lateral
PANEL_X = 980       # inicio del panel derecho
PANEL_W = 344
PESTANAS_Y = 72     # fila de pestañas (una por mando) bajo la barra superior, solo sobre la columna central
PESTANAS_H = 46
Y_CONTENIDO = 136   # donde empieza el contenido de la columna central (antes 80, sin pestañas)

TEMAS = ("tactil", "instrumento", "plano")
NOMBRE_TEMA = {"tactil": "Táctil", "instrumento": "Instrumento", "plano": "Plano técnico"}

_COMUN_OSC = dict(ok="#4ade80", aviso="#fbbf24", mal="#f87171", azul="#60a5fa", rosa="#f472b6", blanco="#ffffff")
_COMUN_CLA = dict(ok="#15803d", aviso="#b45309", mal="#dc2626", azul="#2563eb", rosa="#db2777", blanco="#ffffff")

PALETAS = {
    ("tactil", "oscuro"): dict(
        _COMUN_OSC, bg="#1b1d24", barra="#1b1d24", panel="#262934", card="#272a34", card2="#14161b",
        line="#2c303b", line2="#3d4250", txt="#f5f5f8", txt2="#b3b7c5", txt3="#9195a6", acc="#7a58f5",
        acc2="#bca9ff", acc_suave="#17151f", sobre_acc="#ffffff", pri="#ffffff", sobre_pri="#14161b",
        hover="#272a34", pozo="#121419", valor="#f5f5f8", linea_mando="#4a5163", acc_borde="#5b46b8",
        info="#211d33", info_borde="#3d3366", alto1="#2a2d37", alto2="#22252e", hundido="#14161b",
        sombra=(0, 0, 0), sombra_a=110, canto="#111318", canto_pri="#9ea2b0", canto_acc="#4b36a8",
        brillo_arriba="#262236", reja=None, sobre_blanco="#14161b"),
    ("tactil", "claro"): dict(
        _COMUN_CLA, bg="#e9ebf0", barra="#e9ebf0", panel="#f6f7fa", card="#f7f8fb", card2="#dcdfe7",
        line="#d3d6de", line2="#b9bdc9", txt="#171920", txt2="#454a58", txt3="#555a6a", acc="#7656f0",
        acc2="#5a3cdb", acc_suave="#d9d5ec", sobre_acc="#ffffff", pri="#1d1f27", sobre_pri="#ffffff",
        hover="#f4f5f8", pozo="#e4e7ee", valor="#171920", linea_mando="#a9a4c0", acc_borde="#c9bbff",
        info="#ece8fb", info_borde="#cfc4f7", alto1="#fbfbfd", alto2="#f0f1f5", hundido="#dcdfe7",
        sombra=(60, 64, 90), sombra_a=46, canto="#c5c9d4", canto_pri="#000000", canto_acc="#4a32ad",
        brillo_arriba="#e3dcfa", reja=None, sobre_blanco="#171920"),
    ("instrumento", "oscuro"): dict(
        _COMUN_OSC, bg="#111318", barra="#111318", panel="#15181e", card="#14171d", card2="#0c0e12",
        line="#262a33", line2="#353a45", txt="#f3f4f7", txt2="#aab0bd", txt3="#8b92a1", acc="#7a58f5",
        acc2="#b6a1ff", acc_suave="#1e1b31", sobre_acc="#ffffff", pri="#ffffff", sobre_pri="#111318",
        hover="#181b22", pozo="#0c0e12", valor="#f3f4f7", linea_mando="#4a5163", acc_borde="#4b3d8f",
        info="#19172a", info_borde="#2f2852", reja=None, sobre_blanco="#111318"),
    ("instrumento", "claro"): dict(
        _COMUN_CLA, bg="#fbfbfd", barra="#fbfbfd", panel="#f3f4f7", card="#f6f7f9", card2="#eceef2",
        line="#e2e4ea", line2="#cdd1da", txt="#14161b", txt2="#474c59", txt3="#5f6573", acc="#7656f0",
        acc2="#5b3ddc", acc_suave="#efebfd", sobre_acc="#ffffff", pri="#14161b", sobre_pri="#ffffff",
        hover="#f1f2f6", pozo="#f0f1f4", valor="#14161b", linea_mando="#a9a4c0", acc_borde="#c9bbff",
        info="#f2effd", info_borde="#d9d0fb", reja=None, sobre_blanco="#14161b"),
    ("plano", "oscuro"): dict(
        _COMUN_OSC, bg="#0a1421", barra="#0a1421", panel="#0e1b2c", card="#0f1c2e", card2="#081120",
        line="#22395a", line2="#2f4c74", txt="#eaf0f8", txt2="#a3b5cd", txt3="#8499b6", acc="#ffb547",
        acc2="#ffc673", acc_suave="#272622", sobre_acc="#0a1421", pri="#ffb547", sobre_pri="#0a1421",
        hover="#102035", pozo="#081120", valor="#63d2ff", linea_mando="#3a5578", acc_borde="#8a6a33",
        info="#0f2236", info_borde="#22395a", reja="#12223a", ok="#63d2ff", sobre_blanco="#0a1421"),
    ("plano", "claro"): dict(
        _COMUN_CLA, bg="#e9f1fa", barra="#e9f1fa", panel="#f6f9fd", card="#f5f9fe", card2="#eef4fb",
        line="#b7cbe2", line2="#8eabcf", txt="#0b1a2d", txt2="#30496a", txt3="#46607f", acc="#ffb547",
        acc2="#8f5300", acc_suave="#fff4e2", sobre_acc="#0b1a2d", pri="#ffb547", sobre_pri="#0b1a2d",
        hover="#f0f5fb", pozo="#eef4fb", valor="#00668f", linea_mando="#8ea3bd", acc_borde="#d58a12",
        info="#e8f0fa", info_borde="#b7cbe2", reja="#d5e3f2", ok="#00668f", sobre_blanco="#0b1a2d"),
}

# letra de cada tema: (normal, seminegrita, negrita)
_LETRAS = {
    "tactil": {"r": ("Segoe UI Variable Display", ""), "sb": ("Segoe UI Variable Display Semib", ""),
               "b": ("Segoe UI Variable Display", "bold")},
    "instrumento": {"r": ("Bahnschrift", ""), "sb": ("Bahnschrift SemiBold", ""), "b": ("Bahnschrift", "bold")},
    "plano": {"r": ("Bahnschrift", ""), "sb": ("Bahnschrift SemiBold", ""), "b": ("Bahnschrift", "bold")},
}
_LETRAS_SEGURAS = {"r": ("Segoe UI", ""), "sb": ("Segoe UI Semibold", ""), "b": ("Segoe UI", "bold")}

# forma de las piezas: radio (× el pedido), radio máximo, piezas en relieve…
FORMAS = {"tactil": dict(k_radio=1.0, r_max=99, relieve=True),
          "instrumento": dict(k_radio=0.55, r_max=10, relieve=False),
          "plano": dict(k_radio=0.3, r_max=4, relieve=False)}

C = {}
_PESOS = dict(_LETRAS_SEGURAS)


def poner_tema(tema="tactil", modo=None):
    """Cambia el tema activo (el diccionario C se modifica en su sitio).
    Compatibilidad: poner_tema("claro") / poner_tema("oscuro") = Táctil en ese modo."""
    if tema in ("oscuro", "claro"):
        tema, modo = C.get("tema", "tactil"), tema
    if tema not in TEMAS:
        tema = "tactil"
    if modo not in ("oscuro", "claro"):
        modo = "oscuro"
    C.clear()
    C.update(PALETAS[(tema, modo)])
    C.update(FORMAS[tema])
    C["tema"], C["nombre"] = tema, modo
    C["brillo_fondo"] = 26 if modo == "oscuro" else 14
    # línea de las gráficas (curvas) y su brillo
    C["curva"] = C["valor"] if tema == "plano" else (C["acc2"] if modo == "oscuro" else C["acc"])
    C["brillo_curva"] = (110 if tema == "plano" else 190) if modo == "oscuro" else 60
    # papeles de cada color de relleno (pinta.rr los pinta según el tema: relieve, hundido, elegido…)
    C["_roles"] = {}
    for rol, k in (("panel", "panel"), ("card", "card"), ("hundido", "card2"), ("elegido", "acc_suave")):
        C["_roles"].setdefault(C[k], rol)
    _PESOS.clear()
    _PESOS.update(_letras_validas(tema))


def _letras_validas(tema):
    """La letra del tema si Windows la tiene (si no, Segoe UI)."""
    try:
        import tkinter.font as tkfont
        fam = set(tkfont.families())
    except Exception:                    # todavía no hay ventana: se comprueba la próxima vez
        return _LETRAS[tema]
    return {p: (v if v[0] in fam else _LETRAS_SEGURAS[p]) for p, v in _LETRAS[tema].items()}


def ajustar_letras():
    """Llamar cuando ya existe la ventana de Tk (para comprobar que la letra del tema está instalada)."""
    _PESOS.clear()
    _PESOS.update(_letras_validas(C["tema"]))


poner_tema("tactil", "oscuro")


def F(tam, peso="r"):
    fam, est = _PESOS[peso]
    return (fam, -int(round(tam)), est) if est else (fam, -int(round(tam)))


def rgba(color, a=255):
    c = color.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def mezcla(c1, c2, t):
    """Color entre c1 y c2 (t = 0 → c1, 1 → c2), en «#rrggbb»."""
    a, b = rgba(c1), rgba(c2)
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * t):02x}" for i in range(3))


def contraste(c1, c2):
    """Contraste WCAG entre dos colores (1..21)."""
    def lum(c):
        v = []
        for x in rgba(c)[:3]:
            x /= 255
            v.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    l1, l2 = sorted((lum(c1), lum(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)
