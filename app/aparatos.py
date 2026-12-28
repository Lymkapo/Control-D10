"""Las dos formas de conectar el EasySMX D10: con cable o con su receptor inalámbrico 2.4 GHz.

Windows los ve como aparatos distintos (otro VID/PID), pero la parte Xbox (MI_00) manda el mismo formato Xbox 360
a 1 ms y el canal del fabricante tiene el mismo mapa de botones (solo cambia el primer byte: 04 cable, 06 receptor).
El canal del fabricante SOLO se lee: nunca se le envía nada.
"""
import pnp

APARATOS = [
    {"nombre": "cable",    "usb": r"USB\VID_11C0&PID_5506", "canal": "vid_11c0&pid_5506&mi_02",       "cabecera": 0x04},
    {"nombre": "receptor", "usb": r"USB\VID_2345&PID_E062", "canal": "vid_2345&pid_e062&mi_01&col04", "cabecera": 0x06},
]
CABECERAS = {a["cabecera"] for a in APARATOS}


def presente():
    """El aparato conectado ahora (si están los dos, el cable). Si no hay ninguno, el cable (como antes)."""
    for a in APARATOS:
        if pnp.ids(a["usb"] + "\\*", presentes=True):
            return a
    return APARATOS[0]


def es_canal(ruta_hid):
    """¿Es esta ruta HID el canal del fabricante de alguno de los dos?"""
    r = ruta_hid.lower()
    return any(a["canal"] in r for a in APARATOS)
