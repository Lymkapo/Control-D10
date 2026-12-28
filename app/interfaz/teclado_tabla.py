"""Teclado latinoamericano (ISO): filas con el código de posición de cada tecla y su nombre.

Las teclas se guardan como «sc:39» (código de posición), igual que en kbm.py y motor.py de la app.

"""
import ctypes

_u = ctypes.windll.user32
F8 = 0x42                     # tecla de emergencia: nunca se asigna

ESPECIALES = {
    0x01: "Esc", 0x0E: "⌫ Borrar", 0x0F: "Tab", 0x1C: "Enter", 0x3A: "Bloq Mayús", 0x2A: "Shift", 0x36: "Shift der.",
    0x1D: "Ctrl", 0xE01D: "Ctrl der.", 0xE05B: "Win", 0xE05C: "Win der.", 0x38: "Alt", 0xE038: "AltGr",
    0xE05D: "Menú", 0x39: "Espacio", 0xE048: "↑", 0xE050: "↓", 0xE04B: "←", 0xE04D: "→",
}
ESPECIALES.update({0x3B + i: f"F{i + 1}" for i in range(10)})
ESPECIALES.update({0x57: "F11", 0x58: "F12"})
CORTO = {"⌫ Borrar": "⌫", "Bloq Mayús": "Mayús", "Shift der.": "Shift", "Ctrl der.": "Ctrl", "Win der.": "Win"}

# filas de (código, ancho en unidades); (None, ancho) = hueco
FILAS = [
    [(0x01, 1), (None, 1), (0x3B, 1), (0x3C, 1), (0x3D, 1), (0x3E, 1), (None, .5), (0x3F, 1), (0x40, 1), (0x41, 1),
     (0x42, 1), (None, .5), (0x43, 1), (0x44, 1), (0x57, 1), (0x58, 1)],
    [(0x29, 1)] + [(c, 1) for c in range(0x02, 0x0E)] + [(0x0E, 2)],
    [(0x0F, 1.5)] + [(c, 1) for c in range(0x10, 0x1C)] + [(0x1C, 1.5)],
    [(0x3A, 1.75)] + [(c, 1) for c in range(0x1E, 0x29)] + [(0x2B, 1), (0x1C, 1.25)],
    [(0x2A, 1.25), (0x56, 1)] + [(c, 1) for c in range(0x2C, 0x36)] + [(0x36, 2.75)],
    [(0x1D, 1.25), (0xE05B, 1.25), (0x38, 1.25), (0x39, 6.25), (0xE038, 1.25), (0xE05C, 1.25), (0xE05D, 1.25),
     (0xE01D, 1.25)],
]
FLECHAS = [0xE048, 0xE04B, 0xE050, 0xE04D]

RATON = [("raton:izq", "Clic izquierdo"), ("raton:der", "Clic derecho"), ("raton:centro", "Clic de la rueda"),
         ("rueda:arriba", "Rueda arriba"), ("rueda:abajo", "Rueda abajo")]


def caracter(sc):
    vk = _u.MapVirtualKeyW(sc, 1)
    ch = _u.MapVirtualKeyW(vk, 2) & 0xFFFF
    return chr(ch).upper() if ch else ""


def ident(sc):
    return f"sc:{sc:02X}"


def nombre_tecla(idt, corto=False):
    """«sc:39» → «Espacio»; «raton:izq» → «Clic izquierdo»; «nada» → «—»."""
    if not idt or idt == "nada":
        return "—"
    for k, n in RATON:
        if k == idt:
            return n
    try:
        sc = int(idt[3:], 16)
    except ValueError:
        return idt
    n = ESPECIALES.get(sc) or caracter(sc) or f"Tecla {sc:X}"
    return CORTO.get(n, n) if corto else n
