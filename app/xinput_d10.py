"""XInput para leer el D10 escondido por HidHide (solo lo ven los programas de la lista blanca, como la app).

La ranura del D10 se elige por VID/PID, nunca por número: el mando virtual Xbox 360 de ViGEm también sale en XInput
(VID 045E PID 028E) y la app no debe leerse a sí misma. Funciones sin documentar de xinput1_4 (las usan SDL y otros):
ordinal 100 = XInputGetStateEx (con el botón Guía), ordinal 108 = XInputGetCapabilitiesEx (con VID/PID).
"""
import ctypes
import ctypes.wintypes as w
import struct

VIDPID_D10 = {(0x11C0, 0x5506), (0x2345, 0xE062)}     # cable, receptor
VIDPID_XBOX = {(0x045E, 0x02FF)}                     # Xbox Series por cable (escondido con HidHide)
VIDPID_VIRTUAL = (0x045E, 0x028E)                     # mando virtual Xbox 360 de ViGEm: nunca se elige


class _GAMEPAD(ctypes.Structure):
    _fields_ = [("wButtons", w.WORD), ("bLeftTrigger", w.BYTE), ("bRightTrigger", w.BYTE),
                ("sThumbLX", ctypes.c_short), ("sThumbLY", ctypes.c_short),
                ("sThumbRX", ctypes.c_short), ("sThumbRY", ctypes.c_short)]


class _STATE(ctypes.Structure):
    _fields_ = [("dwPacketNumber", w.DWORD), ("Gamepad", _GAMEPAD)]


class _VIBRATION(ctypes.Structure):
    _fields_ = [("wLeftMotorSpeed", w.WORD), ("wRightMotorSpeed", w.WORD)]


class _CAPS(ctypes.Structure):
    _fields_ = [("Type", w.BYTE), ("SubType", w.BYTE), ("Flags", w.WORD), ("Gamepad", _GAMEPAD),
                ("Vibration", _VIBRATION)]


class _CAPS_EX(ctypes.Structure):
    _fields_ = [("Capabilities", _CAPS), ("VendorId", w.WORD), ("ProductId", w.WORD), ("ProductVersion", w.WORD),
                ("unk1", w.WORD), ("unk2", w.DWORD)]


_x = None


def _dll():
    global _x, _get_ex, _caps_ex
    if _x is None:
        _x = ctypes.WinDLL("xinput1_4")
        _get_ex = _x[100]
        _get_ex.argtypes = [w.DWORD, ctypes.POINTER(_STATE)]
        _get_ex.restype = w.DWORD
        _caps_ex = _x[108]
        _caps_ex.argtypes = [w.DWORD, w.DWORD, w.DWORD, ctypes.POINTER(_CAPS_EX)]
        _caps_ex.restype = w.DWORD
    return _x


def capacidades(i):
    """(VID, PID) del mando de la ranura i, o None si está vacía."""
    _dll()
    c = _CAPS_EX()
    if _caps_ex(1, i, 0, ctypes.byref(c)) != 0:
        return None
    return c.VendorId, c.ProductId


def ranura_de(vidpids, caps=capacidades):
    """Primera ranura (0-3) cuyo VID/PID está en `vidpids`; el mando virtual de ViGEm nunca."""
    for i in range(4):
        vp = caps(i)
        if vp and vp != VIDPID_VIRTUAL and tuple(vp) in vidpids:
            return i
    return None


def reporte14(botones, lt, rt, lx, ly, rx, ry):
    """Estado XInput → reporte Xbox 360 de 14 bytes (00 14 + botones + gatillos + sticks), el que usa el motor."""
    return b"\x00\x14" + struct.pack("<HBBhhhh", botones, lt, rt, lx, ly, rx, ry)


def leer(i):
    """(número de paquete, reporte14) de la ranura i, o None si no hay mando."""
    _dll()
    s = _STATE()
    if _get_ex(i, ctypes.byref(s)) != 0:
        return None
    g = s.Gamepad
    return s.dwPacketNumber, reporte14(g.wButtons, g.bLeftTrigger & 0xFF, g.bRightTrigger & 0xFF,
                                       g.sThumbLX, g.sThumbLY, g.sThumbRX, g.sThumbRY)


def vibrar(i, grande, pequeno):
    """Motores 0..255 (izquierdo grande, derecho pequeño)."""
    if i is None:
        return False
    v = _VIBRATION(min(255, max(0, grande)) * 257, min(255, max(0, pequeno)) * 257)
    return _dll().XInputSetState(i, ctypes.byref(v)) == 0
