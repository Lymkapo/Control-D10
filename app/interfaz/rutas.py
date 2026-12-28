"""Dónde guarda cosas la aplicación. Nunca junto al programa: instalada en «Archivos de programa» no se puede escribir.

DATOS  ajustes, perfiles, copias y registros       %APPDATA%\\Control D10
CACHE  dibujos ya hechos (se pueden borrar)        %LOCALAPPDATA%\\Control D10

Lo que se ejecuta como administrador guarda su registro en la carpeta del programa, que solo un administrador puede cambiar.
"""
import os


def _carpeta(variable, *resto):
    otra = os.environ.get("CONTROL_D10_DATOS")                       # para las pruebas: todo en esa carpeta
    if otra:
        return os.path.join(otra, *resto)
    return os.path.join(os.environ.get(variable) or os.path.expanduser("~"), "Control D10")


DATOS = _carpeta("APPDATA")
CACHE = _carpeta("LOCALAPPDATA", "cache")

for _c in (DATOS, CACHE):
    try:
        os.makedirs(_c, exist_ok=True)
    except OSError:
        pass                                                         # quien vaya a escribir ya dará su error
