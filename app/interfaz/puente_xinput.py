"""Puente del D10 escondido por HidHide: el D10 por XInput (solo lo ve la app, que está en la lista blanca) → perfil
→ mando virtual (PS4 o Xbox 360).

Hereda de PuenteNuevo: perfiles, macros, Shift, traseros por MI_02, «Mando como teclado» y el mando virtual son los
mismos. Aquí está la lectura: pregunta a XInput cada 0,25 ms con un
temporizador de alta resolución (~937 Hz, todos los datos del D10, ~15 % de un hilo).
La ranura XInput del D10 se busca por VID/PID: el mando virtual también sale en XInput y nunca se lee.

Estados como motor.Puente: 'sin_mando' (no está conectado), 'modo_normal' (conectado sin esconder: la Ranura 1 no
la tiene), 'pausado', 'activo', 'error', 'parado'. `escondido` lo pone el enchufe al aplicar la Ranura 1.
"""
import ctypes
import ctypes.wintypes as w
import os
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import pnp                        # noqa: E402
import xinput_d10                 # noqa: E402
from puente_nuevo import PuenteNuevo   # noqa: E402

ESPERA_US = 250                   # cada cuánto se pregunta a XInput
_k = ctypes.WinDLL("kernel32", use_last_error=True)
_k.CreateWaitableTimerExW.restype = w.HANDLE
_k.CreateWaitableTimerExW.argtypes = [w.LPVOID, w.LPCWSTR, w.DWORD, w.DWORD]
_k.SetWaitableTimer.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_longlong), w.LONG, w.LPVOID, w.LPVOID, w.BOOL]
_k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
_k.CloseHandle.argtypes = [w.HANDLE]


class _Espera:
    """Pausa corta y precisa (temporizador de alta resolución de Windows 10+); si no lo hay, time.sleep."""

    def __init__(self, us):
        self.t = _k.CreateWaitableTimerExW(None, None, 0x2, 0x1F0003)   # CREATE_WAITABLE_TIMER_HIGH_RESOLUTION
        self.d = ctypes.c_longlong(-us * 10)
        self.s = us / 1e6

    def __call__(self):
        if self.t and _k.SetWaitableTimer(self.t, ctypes.byref(self.d), 0, None, None, False):
            _k.WaitForSingleObject(self.t, 0xFFFFFFFF)
        else:
            time.sleep(self.s)

    def cerrar(self):
        if self.t:
            _k.CloseHandle(self.t)
            self.t = None


def _nada():
    pass


def d10_presente():
    """¿Está conectada la parte Xbox del D10 (cable o receptor)?"""
    return any(pnp.ids(rf"USB\{vp}&MI_00\*", presentes=True) for vp in ("VID_11C0&PID_5506", "VID_2345&PID_E062"))


class PuenteXInput(PuenteNuevo):
    MANDA_SIEMPRE = False        # XInput solo cambia si algo cambia
    def __init__(self, tipo, perfil, lector=None, x=xinput_d10, presente=None, vidpids=None,
                 modelo="d10"):
        super().__init__(tipo, perfil, lector=lector, modelo=modelo)
        self.x = x
        self.presente = presente or d10_presente
        self.vidpids = vidpids or xinput_d10.VIDPID_D10
        self.escondido = threading.Event()
        self.ranura = None

    def vibrar(self, grande, pequeno):
        return bool(self.x.vibrar(self.ranura, grande, pequeno)) if self.ranura is not None else False

    # lo que cambian los puentes con extras (puente_hid)
    def _firma(self, out):
        """Con qué se sabe si hay algo nuevo que mandar al mando virtual."""
        return out

    def _enviar(self, pad, conv, out):
        conv(pad.report, out)
        pad.update()

    def _soltar_pad(self, pad, conv):
        conv(pad.report, self.NEUTRO)
        pad.update()

    # ---------- bucle ----------
    def run(self):
        ctypes.windll.winmm.timeBeginPeriod(1)
        self.raton.start()
        self.mov.start()
        espera = _Espera(ESPERA_US)
        try:
            while not self._parar.is_set():
                if not self.presente():
                    self.estado, self.hz, self.ranura = "sin_mando", 0, None
                    self._esperar(1)
                    continue
                if not self.escondido.is_set():
                    self.estado, self.hz, self.ranura = "modo_normal", 0, None
                    self._esperar(0.2)
                    continue
                if self.pausa.is_set():
                    self.estado, self.hz = "pausado", 0
                    self._esperar(0.2)
                    continue
                self.ranura = self.x.ranura_de(self.vidpids)
                if self.ranura is None:            # recién escondido, apagado o cambiando de cable a receptor
                    self.estado, self.hz = "sin_mando", 0
                    self._esperar(0.2)
                    continue
                self._sesion_x(espera)
        finally:
            espera.cerrar()
            getattr(self.x, "cerrar", lambda: None)()
            self.estado = "parado"
            self.hz = 0
            self.raton.parar()
            self.mov.parar()
            ctypes.windll.winmm.timeEndPeriod(1)

    def _sesion_x(self, espera):
        try:
            pad, cb, conv = self._crear_pad()
        except Exception as e:  # ViGEmBus no disponible
            self.estado, self.detalle = "error", f"No se pudo crear el mando virtual: {e}"
            self._esperar(3)
            return
        self.estado, self.detalle = "activo", ""
        self.raton.listo = True
        prev, r, ult, tras = None, None, None, ()
        if getattr(self.x, "BLOQUEA", False):      # su leer() ya espera el dato nuevo
            espera = _nada
        cuenta, t_hz, t_conv = 0, time.perf_counter(), 0.0
        suma, nproc = 0.0, 0
        try:
            while (not self._parar.is_set() and not self._recrear.is_set() and not self.pausa.is_set()
                   and self.escondido.is_set()):
                leido = self.x.leer(self.ranura)
                if leido is None:
                    break                          # mando desconectado o cambió de ranura: buscarlo otra vez
                ahora = time.perf_counter()
                if leido[0] != ult:
                    ult, r = leido
                    cuenta += 1
                    self.ultimo_r = r
                elif (otros := self._traseros()) != tras:      # M1/M2 no siempre traen un paquete nuevo de XInput
                    tras = otros
                elif ahora - t_conv < 0.1:         # sin dato nuevo: turbo y macros siguen cada 0,1 s
                    espera()
                    continue
                if ahora - t_hz >= 1:
                    self.hz, cuenta, t_hz = round(cuenta / (ahora - t_hz)), 0, ahora
                    self.t_proceso = suma / nproc * 1e6 if nproc else 0.0
                    suma, nproc = 0.0, 0
                out = self.convertir(r, ahora)
                t_conv = ahora
                self.ultimo_out = out
                suma += time.perf_counter() - ahora
                nproc += 1
                firma = self._firma(out)
                if firma != prev:
                    prev = firma
                    self._enviar(pad, conv, out)
                espera()
        finally:
            self.ultimo_out = None
            self.hz = 0                            # ya no hay mando virtual del D10
            if self.pausa.is_set():
                self.estado, self.hz = "pausado", 0
            self.raton.listo = False
            self.raton.stick = (0.0, 0.0)
            self.mov.v = (0.0, 0.0)
            self._poner_destinos(set())
            self.trans.soltar()
            self._recrear.clear()
            self.vibrar(0, 0)
            try:                                   # que el juego no se quede con el último botón pulsado
                self._soltar_pad(pad, conv)
            except Exception:
                pass
            try:
                pad.unregister_notification()
            except Exception:
                pass
            del pad
