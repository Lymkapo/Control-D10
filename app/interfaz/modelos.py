"""Puerta fina al catálogo de mandos (app/mandos/catalogo.py): lo que la interfaz pregunta de cada modelo."""
import datos
from datos import ficha              # noqa: F401  (las pantallas piden aquí la ficha)


def botones(m):
    """Botones físicos del modelo m (frente + atrás), en el mismo orden que datos.BOTONES[m]."""
    return list(ficha(m).botones)


def atras(m):
    return list(ficha(m).atras)


CON_ATRAS = ("d10", "edge")         # dibujos con vista de atrás (el genérico enseña sus M1–M4 en el frente)


def con_vista_atras(m):
    return ficha(m).dibujo in CON_ATRAS


def frente(m):
    f = ficha(m)
    return [k for k in f.botones if k not in f.atras or f.dibujo not in CON_ATRAS]


def fichas(m):
    """Botones pequeños de debajo del dibujo."""
    return list(ficha(m).fichas)


def fichas_teclado(m):
    """Los de «Mando como teclado»: también los traseros (allí no hay tarjeta de traseros) y sin M (es el turbo)."""
    return [k for k in fichas(m) if k != "M"] + atras(m)


def botones_shift(m):
    """Botones que pueden ser el botón Shift: primero el de fábrica."""
    f = ficha(m)
    posibles = [*reversed(f.atras), "L3", "R3", "Back", "Guide",
                *(k for k in f.fichas if k not in ("Back", "Guide", "Start", "M")), "LB", "RB"]
    return [f.shift] + [k for k in posibles if k != f.shift]


def nombre(m):
    return ficha(m).nombre


def corto(m):
    """Para frases: «El D10 no tiene…», «El mando no tiene…»."""
    return ficha(m).corto or ficha(m).nombre


def menu(m):
    """Cabecera de su grupo en el menú lateral."""
    return "Mando" if corto(m) == "mando" else f"Mando {corto(m)}"


def fisico(m, k):
    """Cómo se llama el botón físico k en el mando m («Home» en el D10, «Xbox» en el Xbox, «✕» en el PS4)."""
    return datos.nombre_fisico(k, m)


def titulo(m, k):
    """Nombre largo del botón k en el mando m («Botón Home» en el D10, «Botón Xbox» en el Xbox)."""
    r = ficha(m).rotulos.get(k)
    if r is None:
        return datos.TITULO.get(k, k)
    return {"LB": "Bumper ", "RB": "Bumper ", "LT": "Gatillo ", "RT": "Gatillo "}.get(k, "Botón ") + r


def que_no_tiene(de, a):
    """Lo que tiene el mando «de» y no «a», para la nota de «Copiar configuración» (vacío = pasa todo)."""
    faltan = [k for k in botones(de) if k not in botones(a)]
    tras = [k for k in faltan if k in atras(de)]
    partes = ["botones traseros " + "/".join(tras)] if tras else []
    partes += ["el panel táctil" if k == "Touch" else f"el botón {fisico(de, k)}" for k in faltan if k not in tras]
    return " y ".join([", ".join(partes[:-1]), partes[-1]] if len(partes) > 1 else partes)
