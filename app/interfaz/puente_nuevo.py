"""Lo común de todos los puentes (mando real → mando virtual): cada paquete pasa por motor_perfil.Transformador (perfil:
botones, turbo, macros, Shift, palancas, gatillos…). La lectura del mando la pone puente_xinput.

- Perfil de fábrica → el paquete se copia tal cual, como antes (latencia mínima).
- MI_02 (canal del fabricante) SOLO se LEE (traseros y L3/R3 de verdad). Nunca se envía nada a MI_02.
- La vibración que pide el juego se escala con el perfil (nivel por motor, intensidad).
"""
import os
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import motor                      # noqa: E402
import calibracion                # noqa: E402
import motor_perfil               # noqa: E402

_ENTRADAS = [(k, i, bit) for k, (i, bit) in motor.BITS.items()]
_SALIDAS = motor.BITS
PX_RATON = 1500                   # palanca en modo «Ratón»: píxeles por segundo a fondo
_X = {"raton:x1": 1, "raton:x2": 2}


def _salida(destino, abajo):
    """Como motor._salida, más los botones laterales del ratón (X1 / X2)."""
    if destino in _X:
        motor._raton(flags=0x0080 if abajo else 0x0100, datos=_X[destino])
    else:
        motor._salida(destino, abajo)


class Emisor(motor.Emisor):
    """El de motor.py (cuenta quién pide cada tecla), con los laterales del ratón."""

    def poner(self, destino, fuente, on):
        if not destino or destino == "nada":
            return
        with self._lock:
            q = self._quien.setdefault(destino, set())
            antes = bool(q)
            (q.add if on else q.discard)(fuente)
            if bool(q) != antes:
                _salida(destino, bool(q))

    def soltar_todo(self):
        with self._lock:
            for destino, q in self._quien.items():
                if q:
                    q.clear()
                    _salida(destino, False)


class MovRaton(threading.Thread):
    """Palanca en modo «Ratón»: mueve el cursor ~1000 veces/s con la velocidad que deja el puente en self.v."""

    def __init__(self):
        super().__init__(daemon=True)
        self._v = (0.0, 0.0)
        self._mueve = threading.Event()           # quieto no gasta nada: duerme hasta que haya velocidad
        self._parar = threading.Event()

    @property
    def v(self):
        return self._v

    @v.setter
    def v(self, v):
        self._v = v
        if v[0] or v[1]:
            self._mueve.set()

    def parar(self):
        self._parar.set()
        self._mueve.set()

    def run(self):
        acx = acy = 0.0
        t = time.perf_counter()
        while not self._parar.is_set():
            x, y = self.v
            ahora = time.perf_counter()
            dt, t = min(ahora - t, 0.02), ahora
            if not (x or y):
                acx = acy = 0.0
                self._mueve.clear()
                if self._v == (x, y):             # (por si cambió justo ahora)
                    self._mueve.wait(1.0)
                t = time.perf_counter()
                continue
            acx += x * PX_RATON * dt
            acy -= y * PX_RATON * dt                 # palanca arriba = cursor arriba
            ix, iy = int(acx), int(acy)
            if ix or iy:
                acx -= ix
                acy -= iy
                motor._raton(ix, iy)
            time.sleep(0.001)


def _a_int16(v):
    return max(-32768, min(32767, int(round(v * 32767))))


def reporte(s):
    """Salida del transformador → reporte de 14 bytes estilo Xbox 360 (lo que usan los conversores de motor.py)."""
    r = bytearray(14)
    r[1] = 0x14
    for b in s.botones:
        ib = _SALIDAS.get(b)
        if ib:
            r[ib[0]] |= ib[1]
    r[4] = max(0, min(255, int(round(s.lt * 255))))
    r[5] = max(0, min(255, int(round(s.rt * 255))))
    for off, v in ((6, s.lx), (8, s.ly), (10, s.rx), (12, s.ry)):
        r[off:off + 2] = _a_int16(v).to_bytes(2, "little", signed=True)
    return bytes(r)


def leer(r, lector, mi02):
    """Reporte de MI_00 → (botones físicos, lx, ly, rx, ry, lt, rt). Con mi02, L3/R3/M1/M2 salen de MI_02."""
    fis = {k for k, i, bit in _ENTRADAS if r[i] & bit}
    if mi02 and lector is not None and lector.estado.conexion == "xinput":
        b = lector.estado.botones
        fis.discard("L3")
        fis.discard("R3")
        for k in ("L3", "R3", "M1", "M2"):
            if b.get(k):
                fis.add(k)
    i16 = int.from_bytes
    return (fis, i16(r[6:8], "little", signed=True) / 32767, i16(r[8:10], "little", signed=True) / 32767,
            i16(r[10:12], "little", signed=True) / 32767, i16(r[12:14], "little", signed=True) / 32767,
            r[4] / 255, r[5] / 255)


class _EstadoFalso:
    conexion = ""                 # nunca «xinput»: solo el D10 tiene canal del fabricante
    botones = {}


class _LectorFalso:
    """Ocupa el sitio del lector de MI_02 del D10 en los mandos que no lo tienen. No abre nada."""

    def __init__(self):
        self.estado = _EstadoFalso()

    def parar(self):
        pass


class PuenteNuevo(motor.Puente):
    MANDA_SIEMPRE = True         # el mando manda aunque no se toque (aviso de conexión)

    def __init__(self, tipo, perfil, lector=None, modelo="d10"):
        super().__init__(tipo, lector=lector)
        self.emisor = Emisor()
        self.raton.emisor = self.emisor           # el hilo «mando como teclado» de motor.py usa el mismo emisor
        self.trans = motor_perfil.Transformador(perfil, modelo)
        self.calib = calibracion.Corrector()      # calibración + drift del mando (la pone el enchufe), la primera
        self.pedido = (0.0, 0.0)                   # lo que pide el juego ahora (0..1 cada motor)
        self.ultimo_r = None                       # último paquete de MI_00 (para la interfaz)
        self.ultimo_out = None                     # último reporte enviado al mando virtual (14 bytes)
        self.t_proceso = 0.0                       # µs medios por paquete (para medir)
        self._destinos = set()
        self._en_ct = False
        self.mov = MovRaton()
        self._prueba_vib = 0.0
        self.cambiar_perfil(perfil)

    # ---------- desde el enchufe ----------
    def cambiar_perfil(self, perfil):
        self.trans.cambiar(perfil)
        p = self.trans.plan.perfil
        ct = dict(p["como_teclado"])
        ct["nivel"] = max(1, min(20, int(ct.get("nivel", 5))))
        self.cambiar_raton(ct)
        self.cambiar_tipo("ds4" if p["tipo"] == "ps4" else "x360")

    def vibrar_juego(self, grande, pequeno):
        """Lo que pide el juego (0..255 cada motor) → escalado con el perfil → mando."""
        self.pedido = (grande / 255, pequeno / 255)
        if time.time() < self._prueba_vib:
            return                                  # «Probar» manda mientras dura
        iz, de = motor_perfil.vibracion(*self.pedido, self.trans.plan.vibracion)
        self.vibrar(int(iz * 255), int(de * 255))

    def probar(self, izq, der, segundos):
        """«Probar» de la interfaz: izq/der 0..1 como si lo pidiera el juego, con los ajustes del perfil."""
        iz, de = motor_perfil.vibracion(izq, der, self.trans.plan.vibracion)
        if not self.vibrar(int(iz * 255), int(de * 255)):
            return False
        self._prueba_vib = time.time() + segundos
        self.pedido = (izq, der)

        def fin():
            time.sleep(segundos)
            if time.time() >= self._prueba_vib - 0.01:
                self.pedido = (0.0, 0.0)
                self.vibrar(0, 0)
        threading.Thread(target=fin, daemon=True).start()
        return True

    def parar(self, esperar=3.0):
        super().parar(esperar)
        self.mov.parar()
        self.emisor.soltar_todo()

    # ---------- motor.Puente ----------
    def _crear_pad(self):
        import vgamepad as vg
        if self.tipo == "x360":
            pad = vg.VX360Gamepad()

            def cb(client, target, large_motor, small_motor, led_number, user_data):
                self.vibrar_juego(large_motor, small_motor)
            conv = self._a_x360
        else:
            pad = vg.VDS4Gamepad()

            def cb(client, target, large_motor, small_motor, lightbar_color, user_data):
                self.vibrar_juego(large_motor, small_motor)
            conv = self._a_ds4
        pad.register_notification(callback_function=cb)
        return pad, cb, conv

    def _poner_destinos(self, nuevos):
        for d in nuevos - self._destinos:
            self.emisor.poner(d, "perfil", True)
        for d in self._destinos - nuevos:
            self.emisor.poner(d, "perfil", False)
        self._destinos = nuevos

    def _leer(self, r, mi02):
        """Paquete → (botones físicos, lx, ly, rx, ry, lt, rt). (El Xbox no añade Compartir: la app no lo usa.)"""
        return leer(r, self.lector, mi02)

    def _traseros(self):
        """Los traseros del D10 pulsados ahora, según su propio canal. De fábrica el mando los copia en L3 y R3, pero si
        en el mando no tienen nada asignado no llegan por ningún otro sitio."""
        e = getattr(self.lector, "estado", None)
        if self.trans.modelo != "d10" or e is None or e.conexion != "xinput":
            return ()
        return tuple(k for k in ("M1", "M2") if e.botones.get(k))

    def _directo(self):
        """Con el perfil de fábrica, ¿basta con copiar el paquete? (los mandos con botones de más: puente_hid)"""
        return not self._traseros()

    def _antes(self, fis, ahora):
        """Los botones físicos, antes del perfil (panel táctil: puente_hid)."""
        return fis

    def _despues(self, s, fis, ahora):
        """Último retoque a la salida del perfil (giroscopio y panel táctil: puente_hid)."""
        return s

    def convertir(self, r, ahora):
        """Un paquete de MI_00 → reporte para el mando virtual (y teclas / ratón). Devuelve bytes."""
        r = self.calib.aplicar(r)             # calibración + drift: lo primero de todo (también con el perfil de fábrica)
        tr = self.trans
        rc = self.raton.cfg
        if rc.get("activo") and self.raton.en_juego:           # «Mando como teclado» con su programa delante
            fis, lx, ly, rx, ry, lt, rt = self._leer(r, True)
            if lt > 0.24:
                fis.add("LT")
            if rt > 0.24:
                fis.add("RT")
            self.raton.stick = (rx, ry)
            self._poner_destinos(motor_perfil.como_teclado(fis, lx, ly, rc))
            self.mov.v = (0.0, 0.0)
            self._en_ct = True
            return self.NEUTRO
        if self._en_ct:                       # se salió del programa: el hilo del ratón ya lo soltó todo
            self._en_ct = False
            self._destinos = set()
            self.raton.stick = (0.0, 0.0)
        if tr.directo and self._directo():
            if self._destinos:
                self._poner_destinos(set())
            self.mov.v = (0.0, 0.0)
            return r[:14]
        fis, lx, ly, rx, ry, lt, rt = self._leer(r, tr.plan.necesita_mi02 or bool(self._traseros()))
        fis = self._antes(fis, ahora)
        s = self._despues(tr.procesar(fis, lx, ly, rx, ry, lt, rt, ahora), fis, ahora)
        if s.destinos or self._destinos:
            self._poner_destinos(s.destinos)
        self.mov.v = s.raton
        return reporte(s)

