"""El mando genérico sin botones de más: «Aún no hay ningún mando»."""
import dibujo_generico
from dibujo_generico import zonas  # noqa: F401


def frente(ancho_px=480, resaltar=()):
    return dibujo_generico.frente(ancho_px, resaltar, de_mas=0)
