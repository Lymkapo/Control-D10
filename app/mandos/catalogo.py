"""Catálogo de mandos: una ficha por modelo (qué botones, extras y dibujo tiene) y reconocer(vid, pid).

Los números (VID:PID): solo entra lo que tiene una fuente.
Un mando que no está aquí no se queda fuera: si habla XInput usa la ficha «xinput» y si no, la «generico».
Solo datos: no importa nada de la app.

Nombres internos de los botones: los del Xbox (A = el de abajo). Además: Touch (clic del panel), Mic, Captura,
FnI / FnD y M1…M4 (traseros). Los números compartidos y los D10 que no lo son: ver identificar.py.
"""
from dataclasses import dataclass, field

_BASE = ("A", "B", "X", "Y", "LB", "RB", "LT", "RT", "L3", "R3", "Arriba", "Abajo", "Izq", "Der", "Back", "Start", "Guide")


@dataclass(frozen=True)
class Ficha:
    modelo: str
    nombre: str
    familia: str                                # quién lo lee: "d10" "xusb" "ds4" "dualsense" "switch" "generico"
    dibujo: str                                 # "d10" "xbox" "ps4" "ps5" "edge" "switch" "x360" "generico"
    ids: tuple = ()                             # (vid, pid) por USB y por Bluetooth
    botones: tuple = _BASE                      # todos, con los de atrás al final
    atras: tuple = ()
    fichas: tuple = ("Back", "Guide", "Start")  # botones pequeños de debajo del dibujo
    rotulos: dict = field(default_factory=dict)  # nombre impreso en el mando (si no es el de siempre)
    fabrica: dict = field(default_factory=dict)  # los que de fábrica no van a sí mismos
    extras: frozenset = frozenset()             # "giro" "tactil" "luz" "bateria" "niveles_bateria" "motores_gatillo"
    banderas: frozenset = frozenset()           # "sin_calibrar_giro" "sin_bateria" "sin_salida" "bt_simple"
    shift: str = "Guide"                        # botón Shift de fábrica
    probado: bool = False                       # con un mando real en la mano
    corto: str = ""                             # para las frases («El D10 no tiene…»); vacío = el nombre


_PS = {"A": "✕", "B": "○", "X": "□", "Y": "△", "LB": "L1", "RB": "R1", "LT": "L2", "RT": "R2", "Guide": "PS",
       "Start": "Options"}
_PS4 = {**_PS, "Back": "Share"}
_PS5 = {**_PS, "Back": "Create"}
_XBOX = {"Guide": "Xbox"}
_EXTRAS_PS = frozenset({"giro", "tactil", "luz", "bateria"})

_LISTA = [
    Ficha("d10", "EasySMX D10", "d10", "d10", ((0x11C0, 0x5506), (0x2345, 0xE062)),
          botones=_BASE + ("M", "M1", "M2"), atras=("M1", "M2"), fichas=("Back", "Guide", "Start", "M"),
          fabrica={"M1": ["L3"], "M2": ["R3"], "M": []},       # los traseros copian los sticks y M no manda nada
          shift="M2", probado=True, corto="D10"),
    Ficha("xbox", "Xbox Series", "xusb", "xbox", ((0x045E, 0x0B12), (0x045E, 0x0B13)), rotulos=_XBOX,
          extras=frozenset({"niveles_bateria", "motores_gatillo"}), probado=True),
    Ficha("xone", "Xbox One", "xusb", "xbox",
          ((0x045E, 0x02D1), (0x045E, 0x02DD), (0x045E, 0x02EA), (0x045E, 0x02E0), (0x045E, 0x02FD), (0x045E, 0x0B20)),
          rotulos=_XBOX, extras=frozenset({"niveles_bateria", "motores_gatillo"})),
    Ficha("x360", "Xbox 360", "xusb", "x360",
          ((0x045E, 0x028E), (0x045E, 0x0719), (0x045E, 0x0291), (0x045E, 0x02A9), (0x045E, 0x02A1)),
          rotulos={"Back": "Back", "Guide": "Guía", "Start": "Start"}, extras=frozenset({"niveles_bateria"})),
    Ficha("ds4", "DualShock 4", "ds4", "ps4", ((0x054C, 0x05C4), (0x054C, 0x09CC), (0x054C, 0x0BA0)),
          botones=_BASE + ("Touch",), fichas=("Back", "Guide", "Start", "Touch"), rotulos=_PS4,
          fabrica={"Touch": ["Panel"]}, extras=_EXTRAS_PS),
    Ficha("dualsense", "DualSense", "dualsense", "ps5", ((0x054C, 0x0CE6),),
          botones=_BASE + ("Touch", "Mic"), fichas=("Back", "Guide", "Start", "Touch", "Mic"), rotulos=_PS5,
          fabrica={"Touch": ["Panel"], "Mic": []}, extras=_EXTRAS_PS),
    Ficha("edge", "DualSense Edge", "dualsense", "edge", ((0x054C, 0x0DF2),),
          botones=_BASE + ("Touch", "Mic", "FnI", "FnD", "M1", "M2"), atras=("M1", "M2"),
          fichas=("Back", "Guide", "Start", "Touch", "Mic", "FnI", "FnD"), rotulos=_PS5,
          fabrica={"Touch": ["Panel"], "Mic": [], "FnI": [], "FnD": [], "M1": ["L3"], "M2": ["R3"]},
          extras=_EXTRAS_PS, shift="M2"),
    # Nintendo: A y B, X e Y están cambiados de sitio respecto al Xbox (el de abajo lleva una B)
    Ficha("switchpro", "Switch Pro", "switch", "switch", ((0x057E, 0x2009),),
          botones=_BASE + ("Captura",), fichas=("Back", "Guide", "Start", "Captura"),
          rotulos={"A": "B", "B": "A", "X": "Y", "Y": "X", "LB": "L", "RB": "R", "LT": "ZL", "RT": "ZR", "Back": "−",
                   "Start": "+"},
          fabrica={"Captura": []}, extras=frozenset({"giro", "bateria"})),
    Ficha("generico", "Mando genérico", "generico", "generico", botones=_BASE + ("M1", "M2", "M3", "M4"),
          atras=("M1", "M2", "M3", "M4"), rotulos={"Back": "Select", "Start": "Start"},
          fabrica={"M1": [], "M2": [], "M3": [], "M4": []}, banderas=frozenset({"sin_salida"}), corto="mando"),
    # desconocido que habla XInput: entra sin asistente y sin la franja «Sin probar»
    Ficha("xinput", "Mando compatible con Xbox", "xusb", "xbox", probado=True, corto="mando"),
]

# Compatibles con PS4: se leen como un DualShock 4, con sus banderas
_CAL, _BAT, _SAL, _BT = "sin_calibrar_giro", "sin_bateria", "sin_salida", "bt_simple"
_COMPATIBLES = [
    (0x044F, 0xD00E, "Thrustmaster eSwap Pro", (_CAL, _BAT)),
    (0x054C, 0x05C5, "Mando compatible con PS4", ()),           # lo comparten STRIKEPAD y CronusMax
    (0x0C12, 0x0E15, "Playmax / Game:Pad 4", (_CAL, _BAT)),
    (0x0C12, 0x0E16, "Steel Play MetalTech", ()),
    (0x0C12, 0x0E20, "Brook Mars", ()),
    (0x0C12, 0x1E1C, "SnakeByte Game:Pad 4S", (_CAL, _BAT)),
    (0x0C12, 0x57AB, "Warrior JS083", (_CAL,)),
    (0x0E8F, 0x1114, "Gamo2 Divaller", (_CAL,)),
    (0x0F0D, 0x0055, "Horipad 4 FPS", (_CAL,)),
    (0x0F0D, 0x0066, "Horipad 4 FPS Plus", (_CAL,)),
    (0x0F0D, 0x0084, "Hori Fighting Commander PS4", ()),
    (0x0F0D, 0x00C9, "Hori Taiko PS4", (_CAL,)),
    (0x0F0D, 0x00EE, "Hori Mini PS4", (_CAL, _BAT, _SAL)),
    (0x0F0D, 0x0101, "Hori Mini Hatsune Miku FT", (_CAL,)),
    (0x11C0, 0x4001, "PS4 Fun Controller", ()),
    (0x146B, 0x0D01, "Nacon Revolution Pro", (_CAL,)),
    (0x146B, 0x0D02, "Nacon Revolution Pro 2", (_CAL,)),
    (0x146B, 0x0D08, "Nacon Revolution Unlimited (receptor)", ()),
    (0x146B, 0x0D10, "Nacon Revolution Unlimited", ()),
    (0x146B, 0x0D13, "Nacon Revolution Pro 3", ()),
    (0x1532, 0x1000, "Razer Raiju", ()),
    (0x1532, 0x1004, "Razer Raiju Ultimate", ()),
    (0x1532, 0x1007, "Razer Raiju Tournament", ()),
    (0x1532, 0x1009, "Razer Raiju Ultimate (Bluetooth)", (_CAL, _BAT, _BT)),
    (0x1532, 0x100A, "Razer Raiju Tournament (Bluetooth)", (_CAL, _BAT, _BT)),
    (0x1532, 0x1100, "Razer Raion Fightpad", (_CAL,)),
    (0x20D6, 0x792A, "PowerA Fusion Fightpad", (_CAL,)),
    (0x2E95, 0x7725, "Scuf Vantage", ()),
    (0x7545, 0x0104, "Armor 3 / Level Up Cobra", ()),
    (0x7545, 0x1122, "Gioteck VX4", ()),
    (0x9886, 0x0025, "Astro C40", (_CAL,)),
]


def _compatible(vid, pid, nombre, banderas):
    quita = ({"bateria"} if _BAT in banderas else set()) | ({"luz"} if _SAL in banderas else set())
    return Ficha(f"ps4_{vid:04x}_{pid:04x}", nombre, "ds4", "ps4", ((vid, pid),), botones=_BASE + ("Touch",),
                 fichas=("Back", "Guide", "Start", "Touch"), rotulos=_PS4, fabrica={"Touch": ["Panel"]},
                 extras=_EXTRAS_PS - quita, banderas=frozenset(banderas))


FICHAS = {f.modelo: f for f in _LISTA + [_compatible(*c) for c in _COMPATIBLES]}
_POR_ID = {i: f.modelo for f in FICHAS.values() for i in f.ids}

# Xbox Elite: sin soporte
SIN_SOPORTE = frozenset({(0x045E, 0x02E3), (0x045E, 0x0B00), (0x045E, 0x0B05), (0x045E, 0x0B22)})


def ficha(modelo):
    """La ficha del modelo; si no existe, la genérica."""
    return FICHAS.get(modelo) or FICHAS["generico"]


def reconocer(vid, pid):
    """Modelo de ese número, o None si no se sabe (desconocido, número que no dice el modelo) o es un Elite."""
    return _POR_ID.get((vid, pid))


def sin_soporte(vid, pid):
    return (vid, pid) in SIN_SOPORTE
