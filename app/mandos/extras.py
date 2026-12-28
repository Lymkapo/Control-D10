"""Lo que un mando da y no cabe en los 14 bytes del informe Xbox 360, y el contrato que cumple todo lector."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Extras:
    botones: frozenset = frozenset()    # Touch, Mic, Captura, FnI, FnD, M1…M4
    giro: tuple | None = None           # °/s: cabeceo (morro arriba +), guiñada (a la izquierda +), alabeo (a la derecha +)
    acel: tuple | None = None           # g: x a la derecha, y hacia arriba (mando plano: (0, 1, 0)), z hacia quien juega
    dedos: tuple = ()                   # hasta 2 de (id, x 0..1, y 0..1), con (0, 0) arriba a la izquierda
    bateria: tuple | None = None        # (%, cargando); con «niveles_bateria»: 0, 33, 66, 100
    t: float = 0.0                      # cuándo llegó (time.perf_counter); no cambia mientras no llegue otro informe


class Lector:
    """Lo que PuenteXInput pide a su `x`. Un lector por familia."""
    BLOQUEA = False                     # leer() espera sola el dato nuevo: el bucle no tiene que hacer pausas
    MANDA_SIEMPRE = False               # el mando manda informes aunque no se toque: si callan, algo pasa
    extras = Extras()
    registro = None                     # función(texto) → apunta los 5 primeros informes de un mando sin probar
    apuntados = 0
    desconocido = None                  # el mando que manda informes que no se entienden: no se lee

    def apunta(self, d):
        if self.registro and self.apuntados < 5:
            self.apuntados += 1
            self.registro(d.hex(" "))

    def ranura_de(self, _):
        """Abre el mando. Devuelve por dónde se lee (cualquier cosa) o None si no está."""
        raise NotImplementedError

    def leer(self, h):
        """(n.º de informe, 14 bytes) o None si el mando se fue."""
        raise NotImplementedError

    def vibrar(self, h, grande, pequeno):
        return False

    def luz(self, h, rgb, parpadeo=None):
        return False                    # este mando no tiene luz que se pueda cambiar

    def cerrar(self):
        pass
