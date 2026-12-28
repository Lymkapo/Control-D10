"""Teclado + ratón físicos → mando virtual (PS4 o Xbox 360), SIN driver.

- Teclado: un gancho de bajo nivel bloquea SOLO las teclas asignadas con «Bloquear» (en todos los teclados).
  F8 nunca se asigna ni se bloquea: suelta todo.
- Ratón: se elige UN ratón («el ratón del mando»). El gancho bloquea todos los ratones y Raw Input dice de cuál
  viene cada cosa: lo asignado del ratón del mando va al mando; lo demás (y los otros ratones) se re-envía al PC.
- Vigilante: si algo se atasca, deja de bloquear solo. Si el programa se cae, Windows quita los ganchos.
- Un solo mando virtual: este motor crea su mando solo mientras está activo (la app pausa el del D10).
"""
import ctypes
import ctypes.wintypes as w
import math
import queue
import re
import threading
import time

import motor

u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
_hid = ctypes.windll.hid

F8 = 0x42                                   # código de posición de F8: tecla de emergencia
DIRS = ("arriba", "abajo", "izq", "der")
# Acciones del mando que puede hacer una tecla o un botón del ratón (clave, nombre Xbox, nombre PS4)
ACCIONES_KBM = [
    ("LS_arriba", "Stick izq ↑", "Stick izq ↑"), ("LS_abajo", "Stick izq ↓", "Stick izq ↓"),
    ("LS_izq", "Stick izq ←", "Stick izq ←"), ("LS_der", "Stick izq →", "Stick izq →"),
    ("RS_arriba", "Stick der ↑", "Stick der ↑"), ("RS_abajo", "Stick der ↓", "Stick der ↓"),
    ("RS_izq", "Stick der ←", "Stick der ←"), ("RS_der", "Stick der →", "Stick der →"),
    ("A", "A", "✕  Cruz"), ("B", "B", "○  Círculo"), ("X", "X", "□  Cuadrado"), ("Y", "Y", "△  Triángulo"),
    ("LB", "LB", "L1"), ("RB", "RB", "R1"), ("LT", "LT", "L2"), ("RT", "RT", "R2"),
    ("L3", "L3 (pulsar stick izq)", "L3 (pulsar stick izq)"), ("R3", "R3 (pulsar stick der)", "R3 (pulsar stick der)"),
    ("Arriba", "Cruceta ↑", "Cruceta ↑"), ("Abajo", "Cruceta ↓", "Cruceta ↓"),
    ("Izq", "Cruceta ←", "Cruceta ←"), ("Der", "Cruceta →", "Cruceta →"),
    ("Back", "Back", "Share"), ("Start", "Start", "Options"), ("Guide", "Guía", "PS"),
]
NOMBRES = {k: (x, p) for k, x, p in ACCIONES_KBM}
BOTONES_RATON = [("izq", "Clic izquierdo"), ("der", "Clic derecho"), ("centro", "Clic de la rueda"),
                 ("x1", "Lateral X1 (atrás)"), ("x2", "Lateral X2 (adelante)"),
                 ("rueda_arriba", "Rueda arriba"), ("rueda_abajo", "Rueda abajo")]

# Lo que hiciste en reWASD («roblo: Config 1»)
KBM_BASE = {
    "teclas": {"sc:11": "LS_arriba", "sc:1E": "LS_izq", "sc:1F": "LS_abajo", "sc:20": "LS_der", "sc:39": "A",
               "sc:2A": "Abajo", "sc:10": "Y", "sc:21": "X", "sc:1D": "L3"},
    "bloquear": {},                 # tecla → False si NO se bloquea (por defecto se bloquean)
    "raton": {"izq": "B", "mover": "RS"},
    "rampa0": 21, "rampa_t": 0.10, "opuestas": "ultima",
    "sens": 5, "anti": 7, "vuelta": 30,
    "programa": motor.TODO_EL_EQUIPO, "vigilante": True,
}


def cfg_completa(c):
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in KBM_BASE.items()}
    for k, v in (c or {}).items():
        out[k] = dict(v) if isinstance(v, dict) else v
    out["teclas"].pop(f"sc:{F8:02X}", None)
    return out


def nombre_accion(clave, tipo):
    if not clave or clave == "nada":
        return "Sin asignar"
    x, p = NOMBRES.get(clave, (clave, clave))
    return p if tipo == "ds4" else x


# ---------- estructuras de Windows ----------
class RIDEV(ctypes.Structure):
    _fields_ = [("page", w.USHORT), ("usage", w.USHORT), ("flags", w.DWORD), ("hwnd", w.HWND)]


class RIHDR(ctypes.Structure):
    _fields_ = [("tipo", w.DWORD), ("tam", w.DWORD), ("dev", w.HANDLE), ("wp", w.WPARAM)]


class RMOUSE(ctypes.Structure):
    _fields_ = [("flags", w.USHORT), ("_p", w.USHORT), ("bflags", w.USHORT), ("bdata", w.USHORT),
                ("raw", w.ULONG), ("x", w.LONG), ("y", w.LONG), ("extra", w.ULONG)]


class KLL(ctypes.Structure):
    _fields_ = [("vk", w.DWORD), ("sc", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class MLL(ctypes.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD),
                ("extra", ctypes.c_size_t)]


class RIDL(ctypes.Structure):
    _fields_ = [("dev", w.HANDLE), ("tipo", w.DWORD)]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", WNDPROC), ("cbc", ctypes.c_int), ("cbw", ctypes.c_int),
                ("inst", w.HINSTANCE), ("icon", w.HICON), ("cur", w.HANDLE), ("bg", w.HBRUSH),
                ("menu", w.LPCWSTR), ("clase", w.LPCWSTR)]


u32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u32.DefWindowProcW.restype = ctypes.c_ssize_t
u32.CallNextHookEx.argtypes = [w.HANDLE, ctypes.c_int, w.WPARAM, w.LPARAM]
u32.CallNextHookEx.restype = ctypes.c_ssize_t
u32.GetRawInputData.argtypes = [w.HANDLE, w.UINT, ctypes.c_void_p, ctypes.POINTER(w.UINT), w.UINT]
u32.GetRawInputDeviceInfoW.argtypes = [w.HANDLE, w.UINT, ctypes.c_void_p, ctypes.POINTER(w.UINT)]
u32.GetRawInputDeviceList.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.UINT), w.UINT]
u32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, w.HINSTANCE, w.DWORD]
u32.SetWindowsHookExW.restype = w.HANDLE
u32.UnhookWindowsHookEx.argtypes = [w.HANDLE]
u32.SendInput.argtypes = [w.UINT, ctypes.c_void_p, ctypes.c_int]
u32.GetForegroundWindow.restype = w.HWND
k32.GetModuleHandleW.restype = w.HMODULE
k32.CreateFileW.restype = w.HANDLE
k32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
u32.CreateWindowExW.restype = w.HWND
u32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
u32.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]

# botones Raw Input: nombre → (bit pulsar, bit soltar, MOUSEEVENTF pulsar, MOUSEEVENTF soltar, dato)
RBOT = {"izq": (0x1, 0x2, 0x2, 0x4, 0), "der": (0x4, 0x8, 0x8, 0x10, 0), "centro": (0x10, 0x20, 0x20, 0x40, 0),
        "x1": (0x40, 0x80, 0x80, 0x100, 1), "x2": (0x100, 0x200, 0x80, 0x100, 2)}


# ---------- nombres de los dispositivos ----------
def ruta_disp(dev):
    n = w.UINT(0)
    u32.GetRawInputDeviceInfoW(dev, 0x20000007, None, ctypes.byref(n))
    b = ctypes.create_unicode_buffer(n.value + 1)
    u32.GetRawInputDeviceInfoW(dev, 0x20000007, b, ctypes.byref(n))
    return b.value


def nombre_producto(ruta):
    """Nombre que el aparato dice de sí mismo (p. ej. «Dell KB216 Wired Keyboard»), o VID/PID si no lo da."""
    nombre = ""
    h = k32.CreateFileW(ruta, 0, 3, None, 3, 0, None)
    if h and h != w.HANDLE(-1).value:
        b = ctypes.create_unicode_buffer(128)
        if _hid.HidD_GetProductString(h, b, ctypes.sizeof(b)):
            nombre = b.value.strip()
        k32.CloseHandle(h)
    if not nombre:
        m = re.search(r"VID_([0-9A-F]{4}).*?PID_([0-9A-F]{4})", ruta.upper())
        nombre = f"Ratón VID {m.group(1)}" if m else "Dispositivo"
    return nombre


def vid_pid(ruta):
    m = re.search(r"VID_([0-9A-F]{4}).*?PID_([0-9A-F]{4})", (ruta or "").upper())
    return f"VID {m.group(1)} · PID {m.group(2)}" if m else ""


def nombre_teclado():
    n = w.UINT(0)
    u32.GetRawInputDeviceList(None, ctypes.byref(n), ctypes.sizeof(RIDL))
    lista = (RIDL * n.value)()
    u32.GetRawInputDeviceList(lista, ctypes.byref(n), ctypes.sizeof(RIDL))
    nombres = []
    for d in lista:
        if d.tipo == 1:
            ruta = ruta_disp(d.dev)
            if "HID#" in ruta.upper() and "VID_" in ruta.upper():
                nom = nombre_producto(ruta)
                if not nom.startswith("Ratón VID"):
                    nombres.append(nom)
    # los ratones gaming también se anuncian como «teclado» (para sus macros): preferir uno que no sea ratón
    buenos = [n for n in nombres if not any(x in n.lower() for x in ("mouse", "ratón", "raton"))]
    return (buenos or nombres or ["Teclado"])[0]


def proceso_delante():
    return motor.proceso_de(u32.GetForegroundWindow()) or ""


# ---------- motor ----------
class TecladoRaton:
    """Siempre escuchando (Raw Input, sin bloquear nada) para poder elegir el ratón y medirlo.
    Los ganchos que bloquean y el mando virtual solo existen mientras está activo."""

    def __init__(self, tipo="ds4", cfg=None, ruta_raton=""):
        self.tipo = tipo
        self.cfg = cfg_completa(cfg)
        self.ruta_raton = ruta_raton or ""
        self.nombre_raton = nombre_producto(self.ruta_raton) if self.ruta_raton else ""
        self.al_elegir = None               # la app guarda el ratón elegido
        self.activo = False
        self.motivo = ""                    # por qué se soltó solo (F8, vigilante…)
        self.eligiendo = False
        self.mirando = False                # la app enseña Teclado o Ratón: medir el ratón (polling)
        self.en_juego = True
        self.hz_raton = 0
        self.salida_izq = self.salida_der = (0.0, 0.0)
        self.pulsadas = set()               # teclas asignadas pulsadas ahora (para iluminar el dibujo)
        self.botones_raton = set()
        self._fin = threading.Event()
        self._lock = threading.Lock()
        self._obj = None                    # handle Raw Input del ratón del mando
        self._otros = set()                 # handles de ratones que no son el del mando
        self._teclas = {}                   # tecla asignada pulsada → momento
        self._rb = set()                    # botones del ratón del mando pulsados (asignados)
        self._rueda = {}                    # «rueda_arriba/abajo» → hasta cuándo se mantiene pulsado
        self._dx = self._dy = self._nrep = 0
        self._trep = 0.0
        self._t_reportes = []
        self._cola = queue.SimpleQueue()
        self._n_enc = self._n_hecho = 0
        self._t_pend = 0.0
        self._latido = 0.0
        self._n_ll = self._n_raw_obj = self._n_raw = 0
        self._recrear = False
        self._hwnd = None
        self._quiere_ganchos = False
        threading.Thread(target=self._entrada, daemon=True).start()
        threading.Thread(target=self._reinyectar, daemon=True).start()

    # ---------- desde la app ----------
    def cambiar(self, cfg):
        self.cfg = cfg_completa(cfg)

    def cambiar_tipo(self, tipo):
        self.tipo = tipo
        self._recrear = True

    @property
    def bloqueando(self):
        return self.activo and self.en_juego

    def activar(self):
        if self.activo:
            return
        self.motivo = ""
        self._latido = time.perf_counter()
        self._recrear = False
        self.activo = True
        self._quiere_ganchos = True
        self._despertar()
        threading.Thread(target=self._salida, daemon=True).start()

    def desactivar(self, motivo=""):
        if self.activo and motivo:
            self.motivo = motivo
        self.activo = False
        self._quiere_ganchos = False
        with self._lock:
            self._teclas.clear()
            self._rb.clear()
            self._rueda.clear()
            self._dx = self._dy = self._nrep = 0
        self._despertar()

    def elegir_raton(self):
        self.eligiendo = True
        self._despertar()

    def cerrar(self):
        self.desactivar()
        self._fin.set()
        self._cola.put(None)

    def _despertar(self):
        if self._hwnd:
            u32.PostMessageW(self._hwnd, 0x0400, 0, 0)

    def vigilar(self, t):
        if not self.cfg.get("vigilante", True):
            return None
        if t - self._latido > 0.5:
            return "El programa dejó de responder: lo solté todo por seguridad."
        if self._n_enc != self._n_hecho and t - self._t_pend > 0.3:
            return "El otro ratón dejó de llegar al cursor: lo solté todo por seguridad."
        return None

    # ---------- hilo de entrada: Raw Input + ganchos ----------
    def _entrada(self):
        buf = ctypes.create_string_buffer(64)
        hg = hk = None

        def encolar(ev):
            if self._n_enc == self._n_hecho:
                self._t_pend = time.perf_counter()
            self._n_enc += 1
            self._cola.put(ev)

        def raton_obj(m, t):
            """Ratón del mando: lo asignado al mando, lo demás de vuelta al PC."""
            r = self.cfg["raton"]
            fuera_bf = 0
            with self._lock:
                if m.x or m.y:
                    if r.get("mover", "nada") != "nada":
                        self._dx += m.x
                        self._dy += m.y
                        self._nrep += 1
                        self._trep = t
                    else:
                        fuera_bf |= 0x10000          # marca: re-enviar el movimiento
                for nombre, (bd, bu, _, _, _) in RBOT.items():
                    asignado = r.get(nombre, "nada") != "nada"
                    for bit, pulsado in ((bd, True), (bu, False)):
                        if m.bflags & bit:
                            if asignado:
                                (self._rb.add if pulsado else self._rb.discard)(nombre)
                            else:
                                fuera_bf |= bit
                if m.bflags & 0x400:
                    giro = ctypes.c_short(m.bdata).value
                    nombre = "rueda_arriba" if giro > 0 else "rueda_abajo"
                    if r.get(nombre, "nada") != "nada":
                        self._rueda[nombre] = t + 0.06
                    else:
                        fuera_bf |= 0x400
                if m.bflags & 0x800:
                    fuera_bf |= 0x800
            if fuera_bf:
                encolar((m.flags, fuera_bf, m.bdata, m.x if fuera_bf & 0x10000 else 0,
                         m.y if fuera_bf & 0x10000 else 0))

        def proc(hwnd, msg, wp, lp):
            if msg != 0x00FF:
                return u32.DefWindowProcW(hwnd, msg, wp, lp)
            n = w.UINT(64)
            if u32.GetRawInputData(lp, 0x10000003, buf, ctypes.byref(n), ctypes.sizeof(RIHDR)) <= 0:
                return 0
            h = RIHDR.from_buffer_copy(buf)
            if h.tipo != 0 or not h.dev:          # solo ratones físicos (lo inyectado, incluido lo nuestro, fuera)
                return 0
            m = RMOUSE.from_buffer_copy(buf, ctypes.sizeof(RIHDR))
            t = time.perf_counter()
            self._n_raw += 1
            if self.eligiendo:
                if m.bflags & 0x1:
                    self.eligiendo = False
                    self.ruta_raton = ruta_disp(h.dev)
                    self.nombre_raton = nombre_producto(self.ruta_raton)
                    self._obj = h.dev
                    self._otros.discard(h.dev)
                    if self.al_elegir:
                        self.al_elegir(self.ruta_raton, self.nombre_raton)
                return 0
            if self._obj is None and self.ruta_raton and h.dev not in self._otros:
                if ruta_disp(h.dev) == self.ruta_raton:
                    self._obj = h.dev
                else:
                    self._otros.add(h.dev)          # no volver a preguntar a Windows por este ratón
            es_obj = h.dev == self._obj
            if es_obj:
                self._n_raw_obj += 1
                if m.x or m.y:                       # polling del ratón del mando
                    self._t_reportes.append(t)
                    if len(self._t_reportes) > 64:
                        del self._t_reportes[:-64]
            if not (self.bloqueando and hg):
                return 0
            if es_obj:
                raton_obj(m, t)
            else:
                encolar((m.flags, m.bflags, m.bdata, m.x, m.y))
            return 0

        def gancho_m(code, wp, lp):
            if code == 0 and self.bloqueando and not MLL.from_address(lp).flags & 0x3:   # físico → fuera
                motivo = self.vigilar(time.perf_counter())
                if motivo:
                    self.desactivar(motivo)
                    return u32.CallNextHookEx(None, code, wp, lp)
                self._n_ll += 1
                return 1
            return u32.CallNextHookEx(None, code, wp, lp)

        def gancho_k(code, wp, lp):
            if code == 0 and self.activo:
                k = KLL.from_address(lp)
                if not k.flags & 0x10:                      # solo teclas físicas
                    ident = f"sc:{(0xE000 if k.flags & 0x1 else 0) | k.sc:02X}"
                    if k.sc == F8 and not k.flags & 0x1:
                        if not k.flags & 0x80:
                            self.desactivar("Soltado con F8.")
                    elif self.en_juego and ident in self.cfg["teclas"]:
                        t = time.perf_counter()
                        motivo = self.vigilar(t)
                        if motivo:
                            self.desactivar(motivo)
                            return u32.CallNextHookEx(None, code, wp, lp)
                        with self._lock:
                            if k.flags & 0x80:
                                self._teclas.pop(ident, None)
                            else:
                                self._teclas.setdefault(ident, t)     # la repetición no reinicia la rampa
                        if self.cfg["bloquear"].get(ident, True):
                            return 1
            return u32.CallNextHookEx(None, code, wp, lp)

        self._p = (WNDPROC(proc), HOOKPROC(gancho_m), HOOKPROC(gancho_k))
        inst = k32.GetModuleHandleW(None)
        wc = WNDCLASS(proc=self._p[0], inst=inst, clase="ControlD10_KBM")
        u32.RegisterClassW(ctypes.byref(wc))
        self._hwnd = u32.CreateWindowExW(0, "ControlD10_KBM", "kbm", 0, 0, 0, 0, 0, None, None, inst, None)
        msg = w.MSG()
        raw_on = False
        while not self._fin.is_set():
            # Raw Input solo cuando hace falta (activo, eligiendo ratón o mirando el menú): no gastar CPU de más
            quiere_raw = self.activo or self.eligiendo or self.mirando
            if quiere_raw != raw_on:
                dev = RIDEV(1, 2, 0x100, self._hwnd) if quiere_raw else RIDEV(1, 2, 0x1, None)
                u32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(RIDEV))
                raw_on = quiere_raw
            quiere = self._quiere_ganchos
            if quiere and not hk:
                hk = u32.SetWindowsHookExW(13, self._p[2], inst, 0)
            if quiere and hk and not hg and self.ruta_raton:
                hg = u32.SetWindowsHookExW(14, self._p[1], inst, 0)
            elif not quiere and hk:
                for h in (hg, hk):
                    if h:
                        u32.UnhookWindowsHookEx(h)
                hg = hk = None
            while u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                u32.TranslateMessage(ctypes.byref(msg))
                u32.DispatchMessageW(ctypes.byref(msg))
            u32.MsgWaitForMultipleObjects(0, None, False, 50, 0x04FF)
        for h in (hg, hk):
            if h:
                u32.UnhookWindowsHookEx(h)

    # ---------- hilo que devuelve al PC lo que no es del mando ----------
    def _reinyectar(self):
        while True:
            ev = self._cola.get()
            if ev is None:
                return
            fl, bf, bd, x, y = ev
            lista = []
            if x or y:
                f = 0x1
                if fl & 0x1:                                  # ratón absoluto (táctil, tableta)
                    f |= 0x8000 | (0x4000 if fl & 0x2 else 0)
                lista.append((x, y, 0, f))
            for bd_, bu_, fd, fu, dato in RBOT.values():
                if bf & bd_:
                    lista.append((0, 0, dato, fd))
                if bf & bu_:
                    lista.append((0, 0, dato, fu))
            if bf & 0x400:
                lista.append((0, 0, ctypes.c_short(bd).value & 0xFFFFFFFF, 0x800))
            if bf & 0x800:
                lista.append((0, 0, ctypes.c_short(bd).value & 0xFFFFFFFF, 0x1000))
            if lista:
                arr = (motor._INPUT * len(lista))()
                for i, (a, b_, d, f) in enumerate(lista):
                    arr[i].type = 0
                    arr[i].u.mi = motor._MOUSEINPUT(a, b_, d, f, 0, 0)
                if u32.SendInput(len(lista), arr, ctypes.sizeof(motor._INPUT)) != len(lista) and self.bloqueando:
                    self.desactivar("Windows no dejó devolver el movimiento del otro ratón: lo solté todo por seguridad.")
            self._n_hecho += 1

    # ---------- hilo del mando virtual (≈1000 veces/s) ----------
    def _crear_pad(self):
        import vgamepad as vg
        if self.tipo == "x360":
            return vg.VX360Gamepad(), motor.Puente._a_x360
        return vg.VDS4Gamepad(), motor.Puente._a_ds4

    def _eje(self, tec, neg, pos, t):
        tn, tp = tec.get(neg), tec.get(pos)
        if tn is None and tp is None:
            return 0.0
        if tn is not None and tp is not None and self.cfg.get("opuestas") == "anular":
            return 0.0
        signo, t0 = (-1, tn) if tp is None or (tn is not None and tn > tp) else (1, tp)
        r0 = max(0.0, min(1.0, self.cfg.get("rampa0", 21) / 100))
        rt = max(0.0, float(self.cfg.get("rampa_t", 0.1)))
        return signo * (r0 + (1 - r0) * (min(1.0, (t - t0) / rt) if rt > 0 else 1.0))

    def _salida(self):
        self.ultimo_out = None
        try:
            pad, conv = self._crear_pad()
        except Exception as e:
            self.desactivar(f"No se pudo crear el mando virtual: {e}")
            return
        ctypes.windll.winmm.timeBeginPeriod(1)
        vx = vy = 0.0
        t_prev = time.perf_counter()
        t_ult, intervalo = 0.0, 0.008
        prev = None
        chequeo = (t_prev, 0, 0)
        t_fore = 0.0
        try:
            while self.activo and not self._fin.is_set():
                time.sleep(0.001)
                t = time.perf_counter()
                dt, t_prev = t - t_prev, t
                self._latido = t
                if self._recrear:
                    self._recrear = False
                    pad.reset()
                    pad.update()
                    del pad
                    pad, conv = self._crear_pad()
                    prev = None
                # ¿está delante el programa elegido?
                if t - t_fore > 0.1:
                    t_fore = t
                    prog = self.cfg.get("programa", motor.TODO_EL_EQUIPO)
                    dentro = prog == motor.TODO_EL_EQUIPO or proceso_delante().lower() == prog.lower()
                    if dentro != self.en_juego:
                        self.en_juego = dentro
                        if not dentro:
                            with self._lock:
                                self._teclas.clear()
                                self._rb.clear()
                                self._rueda.clear()
                with self._lock:
                    dx, dy, n, tr = self._dx, self._dy, self._nrep, self._trep
                    self._dx = self._dy = self._nrep = 0
                    tec = dict(self._teclas)
                    rb = set(self._rb) | {k for k, hasta in self._rueda.items() if hasta > t}
                    for k in [k for k, hasta in self._rueda.items() if hasta <= t]:
                        del self._rueda[k]
                # acciones pulsadas por teclas y botones del ratón
                mapa = self.cfg["teclas"]
                acciones = {}                     # acción → momento en que empezó
                for ident, t0 in tec.items():
                    a = mapa.get(ident, "nada")
                    acciones[a] = max(acciones.get(a, 0), t0)
                rmap = self.cfg["raton"]
                for b in rb:
                    a = rmap.get(b, "nada")
                    acciones.setdefault(a, t)
                self.pulsadas = set(tec)
                self.botones_raton = rb
                # sticks por teclas (con rampa)
                sticks = {}
                for st in ("LS", "RS"):
                    x = self._eje(acciones, f"{st}_izq", f"{st}_der", t)
                    y = self._eje(acciones, f"{st}_abajo", f"{st}_arriba", t)
                    sticks[st] = [x, y]
                # ratón → stick
                vmax = 4000 / max(1, self.cfg.get("sens", 5))
                anti = max(0.0, min(0.5, self.cfg.get("anti", 7) / 100))
                tau = max(0.002, self.cfg.get("vuelta", 30) / 5000)
                if n:
                    hueco = tr - t_ult if t_ult else 1
                    if hueco < 0.03:
                        intervalo += (min(max(hueco, 0.001), 0.02) - intervalo) * 0.2
                    span = max(hueco, 0.001) if hueco < 0.03 else intervalo
                    t_ult = tr
                    vx += (dx / span - vx) * 0.5
                    vy += (dy / span - vy) * 0.5
                elif t - t_ult > 1.5 * intervalo:
                    k = math.exp(-dt / tau)
                    vx, vy = vx * k, vy * k
                    if math.hypot(vx, vy) < 0.05 * vmax:
                        vx = vy = 0.0
                mover = rmap.get("mover", "nada")
                mag = math.hypot(vx, vy)
                if mover in ("LS", "RS") and mag >= 1 and self.bloqueando:
                    r = anti + (1 - anti) * min(1.0, mag / vmax)
                    sticks[mover][0] += vx / mag * r
                    sticks[mover][1] += -vy / mag * r
                elif not self.bloqueando:
                    vx = vy = 0.0
                for st in sticks.values():
                    st[0], st[1] = max(-1.0, min(1.0, st[0])), max(-1.0, min(1.0, st[1]))
                self.salida_izq, self.salida_der = tuple(sticks["LS"]), tuple(sticks["RS"])
                # reporte estilo Xbox (el mismo que usa el puente del D10)
                r = bytearray(14)
                r[1] = 0x14
                if self.bloqueando:
                    for a in acciones:
                        if a in motor.BITS:
                            i, bit = motor.BITS[a]
                            r[i] |= bit
                    if "LT" in acciones:
                        r[4] = 255
                    if "RT" in acciones:
                        r[5] = 255
                    for off, (x, y) in ((6, sticks["LS"]), (10, sticks["RS"])):
                        r[off:off + 2] = int(round(x * 32767)).to_bytes(2, "little", signed=True)
                        r[off + 2:off + 4] = int(round(y * 32767)).to_bytes(2, "little", signed=True)
                r = bytes(r)
                self.ultimo_out = r                # lo que sale al mando virtual (para la pantalla Prueba)
                if r != prev:
                    prev = r
                    conv(pad.report, r)
                    pad.update()
                # seguridad
                if self.bloqueando:
                    motivo = self.vigilar(t)
                    if motivo:
                        self.desactivar(motivo)
                    elif t - chequeo[0] > 1.5:
                        # el gancho tapó muchos movimientos y Windows no enseñó ninguno: esta forma no sirve aquí
                        if self._n_ll - chequeo[1] >= 20 and self._n_raw == chequeo[2]:
                            self.desactivar("Windows dejó de enseñar los ratones bloqueados: lo solté todo.")
                        chequeo = (t, self._n_ll, self._n_raw)
        finally:
            try:
                pad.reset()
                pad.update()
            except Exception:
                pass
            del pad
            self.salida_izq = self.salida_der = (0.0, 0.0)
            self.pulsadas, self.botones_raton = set(), set()
            ctypes.windll.winmm.timeEndPeriod(1)

    # ---------- polling del ratón del mando ----------
    def polling(self):
        ts = list(self._t_reportes)
        if len(ts) < 8 or time.perf_counter() - ts[-1] > 2:
            return 0
        difs = sorted(b - a for a, b in zip(ts, ts[1:]) if 0 < b - a < 0.05)
        if not difs:
            return 0
        return round(1 / difs[len(difs) // 2])
