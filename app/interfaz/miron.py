"""Mirar un mando sin que juegue: en modo normal para dibujarlo en vivo, y en «Añadir un mando» para saber cuál se está
pulsando. Un hilo por mando que se apaga solo si nadie pregunta en 2 segundos.
"""
import threading
import time

from mandos.extras import Extras

SOBRA = 2.0


class Miron(threading.Thread):
    def __init__(self, lector):
        super().__init__(daemon=True)
        self.lector = lector
        self.r, self.extras = None, Extras()
        self.pedido = time.monotonic()
        self._h = None
        self._parar = threading.Event()

    def mirar(self):
        """→ los 14 bytes de ahora, o None si aún no hay."""
        self.pedido = time.monotonic()
        return self.r

    def run(self):
        try:
            while not self._parar.is_set() and time.monotonic() - self.pedido < SOBRA:
                self._h = self.lector.ranura_de(None)
                if self._h is None:
                    self.r = None
                    self._parar.wait(0.3)
                    continue
                while not self._parar.is_set() and time.monotonic() - self.pedido < SOBRA:
                    d = self.lector.leer(self._h)
                    if d is None:
                        break
                    self.r, self.extras = d[1], self.lector.extras
                    if not self.lector.BLOQUEA:
                        time.sleep(0.004)
        finally:
            self._h = None
            self.lector.cerrar()

    def vibrar(self, grande, pequeno, segundos):
        h = self._h
        if h is None or not self.lector.vibrar(h, grande, pequeno):
            return False
        self.pedido = time.monotonic() + segundos

        def fin():
            time.sleep(segundos)
            self.lector.vibrar(h, 0, 0)
        threading.Thread(target=fin, daemon=True).start()
        return True

    def pulsado(self):
        """¿Hay algo pulsado o una palanca movida a fondo?"""
        r = self.mirar()
        if r is None:
            return False
        ejes = [abs(int.from_bytes(r[i:i + 2], "little", signed=True)) for i in (6, 8, 10, 12)]
        return bool(r[2] or r[3] or r[4] > 60 or r[5] > 60 or self.extras.botones or max(ejes) > 20000
                    or getattr(self.lector, "algo_pulsado", False))

    def parar(self):
        self._parar.set()
        if self.is_alive() and threading.current_thread() is not self:
            self.join(1.0)
