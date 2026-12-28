"""Icono de Control D10 en la bandeja de Windows (junto al reloj), sin paquetes extra: solo funciones de Windows.

- Doble clic izquierdo → «abrir».   - Clic derecho → menú «Abrir aplicación» / «Salir».
- Las órdenes se dejan en una cola (self.ordenes) que la ventana Tkinter lee: Tkinter no se toca desde este hilo.
- Si se abre la app otra vez (acceso directo), esa segunda copia llama a avisar_copia_abierta() y esta muestra la ventana.
- aviso(): notificación de Windows; con sin_sonido / icono propio (aviso de conexión). Al pulsarla → «abrir».
"""
import ctypes
import ctypes.wintypes as w
import queue
import threading

import idioma

u32 = ctypes.windll.user32
sh = ctypes.windll.shell32
k32 = ctypes.windll.kernel32

CLASE = "ControlD10BandejaPublica"
WM_BANDEJA = 0x8000 + 1      # WM_APP + 1: mensajes del icono
WM_MOSTRAR = 0x8000 + 2      # WM_APP + 2: otra copia pide mostrar la ventana
WM_CLOSE, WM_DESTROY, WM_NULL, WM_COMMAND = 0x0010, 0x0002, 0x0000, 0x0111
WM_LBUTTONDBLCLK, WM_RBUTTONUP = 0x0203, 0x0205
NIN_BALLOONUSERCLICK = 0x0400 + 5    # pulsaron la notificación
NIIF_INFO, NIIF_USER, NIIF_NOSOUND, NIIF_LARGE_ICON = 0x1, 0x4, 0x10, 0x20
CMD_ABRIR, CMD_SALIR = 1, 2

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
u32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u32.DefWindowProcW.restype = LRESULT
u32.CreateWindowExW.restype = w.HWND
u32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
u32.LoadImageW.restype = w.HANDLE
u32.LoadImageW.argtypes = [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
u32.CreatePopupMenu.restype = w.HMENU
u32.AppendMenuW.argtypes = [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]
u32.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID]
u32.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u32.FindWindowW.restype = w.HWND
u32.FindWindowW.argtypes = [w.LPCWSTR, w.LPCWSTR]
u32.DestroyMenu.argtypes = [w.HMENU]
u32.SetForegroundWindow.argtypes = [w.HWND]
u32.DestroyWindow.argtypes = [w.HWND]
k32.GetModuleHandleW.restype = w.HMODULE


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", w.HINSTANCE), ("hIcon", w.HICON), ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH),
                ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT),
                ("uCallbackMessage", w.UINT), ("hIcon", w.HICON), ("szTip", w.WCHAR * 128), ("dwState", w.DWORD),
                ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256), ("uVersion", w.UINT),
                ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD), ("guidItem", ctypes.c_byte * 16),
                ("hBalloonIcon", w.HICON)]


NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
sh.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]


def avisar_copia_abierta():
    """Desde una segunda copia de la app: pide a la primera que muestre su ventana. True si la encontró."""
    h = u32.FindWindowW(CLASE, None)
    if h:
        u32.PostMessageW(h, WM_MOSTRAR, 0, 0)
        return True
    return False


class Bandeja(threading.Thread):
    def __init__(self, ruta_icono, texto="Control D10"):
        super().__init__(daemon=True)
        self.ruta_icono = ruta_icono
        self.texto = texto
        self.ordenes = queue.Queue()      # "abrir" o "salir"
        self.hwnd = None
        self._listo = threading.Event()
        self._proc = WNDPROC(self._wndproc)   # guardar referencia: si se libera, Windows llamaría a basura
        self._msg_taskbar = u32.RegisterWindowMessageW("TaskbarCreated")

    # ---------- desde la app ----------
    def iniciar(self):
        self.start()
        self._listo.wait(3)

    def aviso(self, titulo, texto, sin_sonido=False, icono=None):
        """Notificación de Windows saliendo del icono. icono: ruta de un .ico propio (se ve grande en el aviso)."""
        if not self.hwnd:
            return False
        nid = self._nid(NIF_INFO)
        nid.szInfoTitle = idioma.t(titulo)[:63]
        nid.szInfo = idioma.t(texto)[:255]
        flags = 0
        if icono:
            h = u32.LoadImageW(None, icono, 1, 32, 32, 0x10)       # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                nid.hBalloonIcon = h
                flags |= NIIF_USER | NIIF_LARGE_ICON
        if sin_sonido:
            flags |= NIIF_NOSOUND
        nid.dwInfoFlags = flags
        return bool(sh.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))

    def quitar(self):
        if self.hwnd:
            u32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    # ---------- hilo propio ----------
    def _nid(self, flags):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = flags
        return nid

    def _añadir_icono(self):
        nid = self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP)
        nid.uCallbackMessage = WM_BANDEJA
        nid.hIcon = self.hicon
        nid.szTip = idioma.t(self.texto)
        sh.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))

    def _menu(self):
        m = u32.CreatePopupMenu()
        u32.AppendMenuW(m, 0, CMD_ABRIR, idioma.t("Abrir aplicación"))
        u32.AppendMenuW(m, 0x800, 0, None)   # separador
        u32.AppendMenuW(m, 0, CMD_SALIR, idioma.t("Salir"))
        pt = w.POINT()
        u32.GetCursorPos(ctypes.byref(pt))
        u32.SetForegroundWindow(self.hwnd)   # sin esto el menú no se cierra al hacer clic fuera
        cmd = u32.TrackPopupMenu(m, 0x0100 | 0x0080 | 0x0002, pt.x, pt.y, 0, self.hwnd, None)  # RETURNCMD|NONOTIFY|RIGHTBUTTON
        u32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        u32.DestroyMenu(m)
        if cmd == CMD_ABRIR:
            self.ordenes.put("abrir")
        elif cmd == CMD_SALIR:
            self.ordenes.put("salir")

    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == WM_BANDEJA:
            ev = lp & 0xFFFF
            if ev in (WM_LBUTTONDBLCLK, NIN_BALLOONUSERCLICK):
                self.ordenes.put("abrir")
            elif ev == WM_RBUTTONUP:
                self._menu()
            return 0
        if msg == WM_MOSTRAR:
            self.ordenes.put("abrir")
            return 0
        if msg == self._msg_taskbar:      # el Explorador se reinició: volver a poner el icono
            self._añadir_icono()
            return 0
        if msg == WM_CLOSE:
            u32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            sh.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid(0)))
            u32.PostQuitMessage(0)
            return 0
        return u32.DefWindowProcW(hwnd, msg, wp, lp)

    def run(self):
        hinst = k32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = CLASE
        u32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = u32.CreateWindowExW(0, CLASE, "Control D10", 0, 0, 0, 0, 0, None, None, hinst, None)
        tam = u32.GetSystemMetrics(49)   # tamaño de icono pequeño según la escala de pantalla
        self.hicon = u32.LoadImageW(None, self.ruta_icono, 1, tam, tam, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
        self._añadir_icono()
        self._listo.set()
        msg = w.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))
        self.hwnd = None
