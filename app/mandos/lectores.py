"""Qué lector usa cada familia de mandos. Los módulos se cargan solo cuando hace falta."""
from mandos import catalogo


def crear(modelo, aparato, mapa=None, registro=None):
    """El lector de ese modelo. registro: función(texto) para apuntar sus primeros informes si nadie lo ha probado."""
    x = _crear(modelo, aparato, mapa)
    if registro and not catalogo.ficha(modelo).probado:
        x.registro = lambda texto: registro(f"{catalogo.ficha(modelo).nombre} ({modelo}): {texto}")
    return x


def _crear(modelo, aparato, mapa):
    """aparato: función → el mandos.identificar.Aparato de ahora (puede cambiar al reconectar) o None.
    mapa: función → el mapa del asistente (solo mandos genéricos)."""
    familia = catalogo.ficha(modelo).familia
    if familia in ("xusb", "d10"):
        from mandos.xusb import LectorXUSB
        return LectorXUSB(lambda: _ruta(aparato), con_bateria=lambda: (a := aparato()) is not None and a.conexion == "bluetooth")
    if familia == "ds4":
        from mandos.ds4 import LectorDS4
        return LectorDS4(aparato)
    if familia == "dualsense":
        from mandos.dualsense import LectorDualSense
        return LectorDualSense(aparato)
    if familia == "switch":
        from mandos.switch import LectorSwitch
        return LectorSwitch(aparato)
    from mandos.generico import LectorGenerico
    return LectorGenerico(aparato, mapa or (lambda: None))


def _ruta(aparato):
    a = aparato()
    return a.ruta if a is not None and a.tipo == "xusb" else None
