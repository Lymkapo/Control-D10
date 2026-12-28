"""Motor del puente: mando real → mando virtual (ViGEmBus) PS4 o Xbox 360.

- Los traseros se distinguen leyendo el canal del fabricante (MI_02). SOLO LECTURA: nunca se envía nada a MI_02.
- La vibración que mandan los juegos al virtual se reenvía al mando real por el protocolo Xbox estándar (MI_00).
- Si los dos traseros hacen L3/R3 (lo de fábrica), se copia MI_00 tal cual: latencia mínima.
  Si alguno está cambiado, L3/R3 y traseros se toman de MI_02 (hasta ~2 ms más, solo en esos 4 botones).
"""
import ctypes
import threading
import time

import d10

_k = ctypes.windll.kernel32

# Bits del reporte Xbox 360 de MI_00: byte 2 (b1) y byte 3 (b2)
BITS = {
    "Arriba": (2, 0x01), "Abajo": (2, 0x02), "Izq": (2, 0x04), "Der": (2, 0x08),
    "Start": (2, 0x10), "Back": (2, 0x20), "L3": (2, 0x40), "R3": (2, 0x80),
    "LB": (3, 0x01), "RB": (3, 0x02), "Guide": (3, 0x04),
    "A": (3, 0x10), "B": (3, 0x20), "X": (3, 0x40), "Y": (3, 0x80),
}
# Acciones que puede hacer un botón trasero (clave interna, nombre Xbox, nombre PS4)
ACCIONES = [
    ("Nada", "Nada", "Nada"),
    ("A", "A", "Cruz"), ("B", "B", "Círculo"), ("X", "X", "Cuadrado"), ("Y", "Y", "Triángulo"),
    ("LB", "LB", "L1"), ("RB", "RB", "R1"), ("LT", "LT", "L2"), ("RT", "RT", "R2"),
    ("L3", "L3", "L3"), ("R3", "R3", "R3"),
    ("Arriba", "Cruceta arriba", "Cruceta arriba"), ("Abajo", "Cruceta abajo", "Cruceta abajo"),
    ("Izq", "Cruceta izquierda", "Cruceta izquierda"), ("Der", "Cruceta derecha", "Cruceta derecha"),
    ("Back", "Back", "Share"), ("Start", "Start", "Options"), ("Guide", "Guía", "PS"),
]
DE_FABRICA = {"M1": "L3", "M2": "R3"}   # M1 = trasero izquierdo, M2 = trasero derecho

# D-pad Xbox (bits arriba,abajo,izq,der) → dirección DS4 (0=N ... 7=NO, 8=nada)
_DPAD = {0: 8, 1: 0, 2: 4, 4: 6, 8: 2, 5: 7, 9: 1, 6: 5, 10: 3}


def escalar(x, y, k):
    """Sensibilidad de un stick (x, y en -1..1): multiplica la distancia al centro por k manteniendo la dirección,
    sin pasar del tope y nunca por debajo de lo que se empuja (para no recortar las diagonales)."""
    m = (x * x + y * y) ** 0.5
    if m == 0 or k == 1.0:
        return x, y
    f = max(1.0, min(m * k, 1.0) / m)
    return max(-1.0, min(1.0, x * f)), max(-1.0, min(1.0, y * f))


# ---------- modo teclado y ratón ----------
class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.c_size_t)]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _U)]


_u32 = ctypes.windll.user32
# Configuración de fábrica para el modo teclado y ratón (= «Valores predeterminados»)
TECLAS_FAVORITAS = {
    "A": "sc:39", "B": "raton:izq", "X": "sc:21", "Y": "sc:10",
    "LB": "sc:02", "LT": "sc:03", "RT": "sc:04", "RB": "sc:05",
    "Start": "sc:01", "Back": "nada", "Guide": "nada", "L3": "nada", "R3": "nada",
    "Arriba": "nada", "Abajo": "sc:2A", "Izq": "sc:13", "Der": "sc:22",
    "M1": "nada", "M2": "nada",
}
WASD = {"W": "sc:11", "A": "sc:1E", "S": "sc:1F", "D": "sc:20"}
TODO_EL_EQUIPO = "*"        # «Aplicar a todo el equipo»: el mando es teclado y ratón en cualquier ventana
RATON_BASE = {"activo": False, "nivel": 5, "clic": True, "programa": TODO_EL_EQUIPO, "teclas": TECLAS_FAVORITAS}
PX_POR_NIVEL = 300          # nivel 5 = 1500 píxeles por segundo con el stick a fondo
_BOTON_RATON = {"raton:izq": (0x0002, 0x0004), "raton:der": (0x0008, 0x0010), "raton:centro": (0x0020, 0x0040)}


def _mandar(inp):
    _u32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def _raton(dx=0, dy=0, flags=0x0001, datos=0):   # 0x0001 mover
    _mandar(_INPUT(type=0, u=_U(mi=_MOUSEINPUT(dx, dy, datos & 0xFFFFFFFF, flags, 0, 0))))


def _salida(destino, abajo):
    """Pulsa (abajo=True) o suelta una tecla («sc:XX», por posición: lo que leen los juegos) o botón del ratón."""
    if destino.startswith("sc:"):
        sc = int(destino[3:], 16)
        fl = 0x0008 | (0x0001 if sc & 0xE000 else 0) | (0 if abajo else 0x0002)   # SCANCODE | EXTENDED | KEYUP
        _mandar(_INPUT(type=1, u=_U(ki=_KEYBDINPUT(0, sc & 0xFF, fl, 0, 0))))
    elif destino in _BOTON_RATON:
        _raton(flags=_BOTON_RATON[destino][0 if abajo else 1])
    elif destino.startswith("rueda:") and abajo:
        _raton(flags=0x0800, datos=120 if destino.endswith("arriba") else -120)


class Emisor:
    """Lleva la cuenta de quién mantiene pulsada cada tecla o botón del ratón (el mando, la cámara…): solo se suelta
    cuando ya nadie la pide. Así el clic derecho automático de la cámara y el botón B no se pisan."""

    def __init__(self):
        self._lock = threading.Lock()
        self._quien = {}

    def poner(self, destino, fuente, on):
        if not destino or destino == "nada":
            return
        with self._lock:
            q = self._quien.setdefault(destino, set())
            antes = bool(q)
            if on:
                q.add(fuente)
            else:
                q.discard(fuente)
            if bool(q) != antes:
                _salida(destino, bool(q))

    def soltar_todo(self):
        with self._lock:
            for destino, q in self._quien.items():
                if q:
                    q.clear()
                    _salida(destino, False)


def proceso_de(hwnd):
    """Nombre del .exe dueño de una ventana (o "")."""
    pid = ctypes.c_ulong()
    _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    hp = _k.OpenProcess(0x1000, False, pid.value)      # PROCESS_QUERY_LIMITED_INFORMATION
    if not hp:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        tam = ctypes.c_ulong(520)
        ok = _k.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(tam))
        return buf.value.rsplit("\\", 1)[-1] if ok else ""
    finally:
        _k.CloseHandle(hp)


_u32.GetForegroundWindow.restype = ctypes.c_void_p
_u32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
_k.OpenProcess.restype = ctypes.c_void_p
_k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)]
_k.CloseHandle.argtypes = [ctypes.c_void_p]


class Raton(threading.Thread):
    """Modo teclado y ratón, parte del ratón: mueve el ratón con el stick derecho ~1000 veces por segundo, sin tope de
    velocidad (como subir los DPI). Solo actúa con el programa elegido en primer plano (self.en_juego): fuera de él el
    mando vuelve a ser un mando normal. Con «clic»: mantiene el clic derecho mientras se mueve el stick (la cámara de
    Roblox en 3.ª persona lo pide). Al salir del juego suelta todas las teclas."""
    ZONA = 0.12               # zona muerta del stick
    SOLTAR = 0.25             # segundos quieto antes de soltar el clic derecho

    def __init__(self, emisor):
        super().__init__(daemon=True)
        self.emisor = emisor
        self.cfg = dict(RATON_BASE)
        self.stick = (0.0, 0.0)
        self.listo = False     # el puente lo pone a True mientras el mando virtual está activo
        self.en_juego = False
        self._parar = threading.Event()
        self._clic = False
        self._fg = (None, False)

    def parar(self):
        self._parar.set()
        if self.is_alive():
            self.join(1)
        self.emisor.soltar_todo()

    def _camara(self, on):
        if on != self._clic:
            self._clic = on
            self.emisor.poner("raton:der", "camara", on)

    def _en_el_juego(self):
        hwnd = _u32.GetForegroundWindow()
        prog = (self.cfg.get("programa") or "").lower()
        if prog == TODO_EL_EQUIPO:
            return True
        if (hwnd, prog) != self._fg[0]:
            self._fg = ((hwnd, prog), bool(hwnd) and proceso_de(hwnd).lower() == prog)
        return self._fg[1]

    def run(self):
        ctypes.windll.winmm.timeBeginPeriod(1)
        acx = acy = 0.0
        t = time.perf_counter()
        quieto_desde = t
        try:
            while not self._parar.is_set():
                ahora = time.perf_counter()
                dt, t = min(ahora - t, 0.02), ahora
                dentro = bool(self.cfg.get("activo") and self.listo and self._en_el_juego())
                if not dentro:
                    if self.en_juego:              # se acaba de salir del juego: soltar todo
                        self.en_juego = False
                        self._clic = False
                        self.emisor.soltar_todo()
                    acx = acy = 0.0
                    time.sleep(0.01)
                    continue
                self.en_juego = True
                x, y = self.stick
                m = (x * x + y * y) ** 0.5
                if m < self.ZONA:
                    if self._clic and ahora - quieto_desde > self.SOLTAR:
                        self._camara(False)
                    acx = acy = 0.0
                    time.sleep(0.001)
                    continue
                quieto_desde = ahora
                # el clic derecho automático solo con un juego elegido: en todo el equipo abriría menús al mover
                self._camara(bool(self.cfg.get("clic")) and self.cfg.get("programa") != TODO_EL_EQUIPO)
                mm = min(1.0, (m - self.ZONA) / (1 - self.ZONA))
                v = self.cfg.get("nivel", 5) * PX_POR_NIVEL * mm ** 1.5      # curva: preciso en poco recorrido
                acx += v * x / m * dt
                acy -= v * y / m * dt                                         # stick arriba = ratón arriba
                ix, iy = int(acx), int(acy)
                if ix or iy:
                    acx -= ix
                    acy -= iy
                    _raton(ix, iy)
                time.sleep(0.001)
        finally:
            self.emisor.soltar_todo()
            ctypes.windll.winmm.timeEndPeriod(1)


class Puente(threading.Thread):
    """Hilo que mantiene el mando virtual. Estados (self.estado):
    'iniciando', 'activo', 'sin_mando', 'modo_normal', 'pausado', 'error', 'parado'.
    'pausado' = la Ranura 1 la usa el teclado + ratón: el mando sigue escondido de los juegos pero sin
    mando virtual propio, para que nunca haya dos mandos virtuales."""

    def __init__(self, tipo="ds4", traseros=None, lector=None, sensibilidad=None, raton=None):
        super().__init__(daemon=True)
        self.tipo = tipo
        self.traseros = dict(traseros or DE_FABRICA)
        self.sens = (1.0, 1.0)   # (izquierdo, derecho): 1.0 = normal, 2.0 = el doble de rápido a medio recorrido
        self.cambiar_sensibilidad(sensibilidad or {})
        self.emisor = Emisor()
        self.raton = Raton(self.emisor)
        self._kb = set()        # teclas que el mando tiene pulsadas en el modo teclado y ratón
        self.cambiar_raton(raton or {})
        self.estado = "iniciando"
        self.detalle = ""
        self.hz = 0
        self._parar = threading.Event()
        self._recrear = threading.Event()
        self.pausa = threading.Event()
        if lector is None:              # MI_02: traseros + dibujo de la ventana
            lector = d10.LectorD10()
            lector.start()
        self.lector = lector

    # ---------- controles desde la ventana ----------
    def cambiar_tipo(self, tipo):
        if tipo != self.tipo:
            self.tipo = tipo
            self._recrear.set()

    def cambiar_traseros(self, traseros):
        self.traseros = dict(traseros)

    def cambiar_sensibilidad(self, sens):
        """sens = {"izq": 1.0..3.0, "der": 1.0..3.0}"""
        self.sens = (max(0.5, min(3.0, float(sens.get("izq", 1.0)))), max(0.5, min(3.0, float(sens.get("der", 1.0)))))

    def cambiar_raton(self, cfg):
        """cfg = {"activo", "nivel" 1..20, "clic", "programa"}"""
        c = dict(RATON_BASE)
        c.update(cfg or {})
        c["nivel"] = max(1, min(20, int(c["nivel"])))
        t = dict(TECLAS_FAVORITAS)
        t.update(c.get("teclas") or {})
        c["teclas"] = t
        self.raton.cfg = c

    NEUTRO = bytes(14)          # mando virtual sin nada pulsado y sticks al centro

    def parar(self, esperar=3.0):
        self._parar.set()
        if self.is_alive():
            self.join(esperar)

    def vibrar(self, grande, pequeno):
        """Lo pone cada puente (puente_xinput)."""
        return False

    def probar_vibracion(self, segundos=0.6):
        if not self.vibrar(200, 200):
            return False

        def _fin():
            time.sleep(segundos)
            self.vibrar(0, 0)
        threading.Thread(target=_fin, daemon=True).start()
        return True

    # ---------- conversión ----------
    @staticmethod
    def _a_x360(rep, r):
        rep.wButtons = r[2] | (r[3] << 8)
        rep.bLeftTrigger, rep.bRightTrigger = r[4], r[5]
        rep.sThumbLX, rep.sThumbLY, rep.sThumbRX, rep.sThumbRY = (
            int.from_bytes(r[i:i + 2], "little", signed=True) for i in (6, 8, 10, 12))

    @staticmethod
    def _a_ds4(rep, r):
        b1, b2 = r[2], r[3]
        bt = _DPAD.get(b1 & 0x0F, 8)
        if b2 & 0x10: bt |= 0x0020      # A → Cruz
        if b2 & 0x20: bt |= 0x0040      # B → Círculo
        if b2 & 0x40: bt |= 0x0010      # X → Cuadrado
        if b2 & 0x80: bt |= 0x0080      # Y → Triángulo
        if b2 & 0x01: bt |= 0x0100      # LB → L1
        if b2 & 0x02: bt |= 0x0200      # RB → R1
        if b1 & 0x20: bt |= 0x1000      # Back → Share
        if b1 & 0x10: bt |= 0x2000      # Start → Options
        if b1 & 0x40: bt |= 0x4000      # L3
        if b1 & 0x80: bt |= 0x8000      # R3
        if r[4] > 0: bt |= 0x0400       # L2 digital
        if r[5] > 0: bt |= 0x0800       # R2 digital
        rep.wButtons = bt
        rep.bSpecial = 1 if b2 & 0x04 else 0   # Guía → botón PS
        rep.bTriggerL, rep.bTriggerR = r[4], r[5]
        lx, ly, rx, ry = (int.from_bytes(r[i:i + 2], "little", signed=True) for i in (6, 8, 10, 12))
        rep.bThumbLX = (lx + 32768) >> 8
        rep.bThumbLY = 255 - ((ly + 32768) >> 8)
        rep.bThumbRX = (rx + 32768) >> 8
        rep.bThumbRY = 255 - ((ry + 32768) >> 8)

    def _crear_pad(self):
        import vgamepad as vg
        if self.tipo == "x360":
            pad = vg.VX360Gamepad()

            def cb(client, target, large_motor, small_motor, led_number, user_data):
                self.vibrar(large_motor, small_motor)
            conv = self._a_x360
        else:
            pad = vg.VDS4Gamepad()

            def cb(client, target, large_motor, small_motor, lightbar_color, user_data):
                self.vibrar(large_motor, small_motor)
            conv = self._a_ds4
        pad.register_notification(callback_function=cb)
        return pad, cb, conv

    # ---------- bucle: lo pone cada puente (puente_xinput) ----------
    def _esperar(self, s):
        self._parar.wait(s)
