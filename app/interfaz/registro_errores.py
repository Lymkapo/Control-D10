"""Apunta los errores que, con pythonw (sin consola), se perderían en silencio: fallos en clics y temporizadores de
Tk, en hilos y en los trabajos del motor. Van a errores.log (ver rutas.py) con la hora y el detalle, sin datos personales.
Nunca lanza nada: si no puede escribir, se calla (lo importante es que la app siga).

    registro_errores.instalar(root)           # una vez, al crear la ventana
    registro_errores.apuntar("Cambiando de método…")   # dentro de un except: apunta la excepción en curso
"""
import os
import sys
import threading
import time
import traceback

import rutas
from informe import tapar

LOG = os.path.join(rutas.DATOS, "errores.log")
MAX_BYTES = 256 * 1024                       # si pasa de aquí, se guarda como errores.log.1 y se empieza otro
_cerrojo = threading.Lock()


def _escribir(donde, tipo, valor, tb):
    try:
        texto = "".join(traceback.format_exception(tipo, valor, tb)).rstrip()
        linea = f"===== {time.strftime('%Y-%m-%d %H:%M:%S')} · {donde}\n{texto}\n"
        with _cerrojo:
            if os.path.exists(LOG) and os.path.getsize(LOG) > MAX_BYTES:
                os.replace(LOG, LOG + ".1")
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(tapar(linea))
    except Exception:
        pass


def apuntar(donde="error"):
    """Apunta la excepción que se está tratando ahora (llamar dentro de un except)."""
    tipo, valor, tb = sys.exc_info()
    if tipo is not None:
        _escribir(donde, tipo, valor, tb)


def nota(texto):
    """Apunta una línea suelta (p. ej. los primeros informes de un mando sin probar)."""
    try:
        with _cerrojo:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(tapar(f"{time.strftime('%Y-%m-%d %H:%M:%S')} · {texto}\n"))
    except Exception:
        pass


def instalar(root):
    """Clics/temporizadores de Tk y excepciones de hilos → errores.log (y por consola si la hay, como antes)."""
    def en_tk(tipo, valor, tb):
        _escribir("Tk (clic o temporizador)", tipo, valor, tb)
        if sys.stderr:
            traceback.print_exception(tipo, valor, tb)
    root.report_callback_exception = en_tk

    anterior = threading.excepthook

    def en_hilo(a):
        if a.exc_type is not SystemExit:
            _escribir(f"hilo {getattr(a.thread, 'name', '?')}", a.exc_type, a.exc_value, a.exc_traceback)
        if sys.stderr:
            anterior(a)
    threading.excepthook = en_hilo
