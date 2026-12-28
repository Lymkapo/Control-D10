"""EnchufeReal: la interfaz nueva conectada a los mandos de verdad.

Misma API que enchufe.MandoDeMentira, sobre:
- un puente por tarjeta de la lista, todos siempre en marcha y cada uno con el perfil activo de SU mando: PuenteXInput
  (los que hablan XInput) o PuenteHID (PS4, PS5, Switch, genéricos). El que no tiene la Ranura se queda en «modo_normal»;
- mirar_mandos(): una vez por segundo, qué mando conectado es cada tarjeta (mandos.identificar + lista_mandos.casar);
- kbm.TecladoRaton: teclado + ratón → mando;
- hidhide.py: esconde a los juegos el mando de la Ranura 1. Nunca hay dos mandos virtuales.

Ajustes en config_nueva.json (la primera vez se crea migrando config.json, que solo se lee).
Nunca se envía nada al canal del fabricante (MI_02): solo se lee.
"""
import copy
import ctypes
import ctypes.wintypes as w
import json
import os
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import d10                      # noqa: E402
import datos                    # noqa: E402
import enchufe                  # noqa: E402
import lista_mandos             # noqa: E402
import migrar                   # noqa: E402
import modelos                  # noqa: E402
import miron                    # noqa: E402
from mandos import catalogo, identificar, lectores   # noqa: E402

CONFIG = migrar.NUEVO
LOG_RECONECTAR = os.path.join(RAIZ, "reconectar.log")
MUTEX = "ControlD10_app"
VP_D10 = ("VID_11C0&PID_5506", "VID_2345&PID_E062")   # cable, receptor
AV_DEV = "Abre la app con el acceso directo Control D10 para usar la Ranura 1."
AV_SIN_HIDHIDE = "Falta HidHide. Instálalo en Drivers."
AV_SIN_VIGEM = "Falta ViGEmBus. Instálalo en Drivers."
AV_HH_REINICIAR = "Reinicia Windows para terminar de instalar HidHide."
AV_DRIVERS = (AV_SIN_HIDHIDE, AV_SIN_VIGEM, AV_HH_REINICIAR)      # la ventana lleva a la pantalla Drivers
AV_PILA = "Desconecta el mando y vuelve a conectarlo una vez para terminar de preparar HidHide."
AV_JUEGO = "Si un juego ya estaba abierto, ciérralo y ábrelo otra vez (o pulsa Reconectar)."
AV_CANAL = "El mando no manda todos los botones. Apágalo y vuelve a encenderlo."
AV_DORMIDO = "No puedes usar esta opción ahora: el canal está dormido. Desconecta y conecta el mando."
AV_HH_OCUPADO = "Cierra el programa de HidHide y pulsa Quitar otra vez."
AV_XBOX_PERMISO = ("Sin el permiso de Windows el Xbox no se puede esconder del todo (el navegador y algunos juegos lo "
                   "verían). No se aplicó.")
AV_XBOX_PUERTA = ("El navegador y algunos juegos no verán el Xbox hasta que reinicies el PC o vuelvas a abrir "
                  "Control D10.")
# sin «Reconectar»: el ciclo del puerto con el Xbox colgó xboxgip
AV_JUEGO_XBOX = "Si un juego ya estaba abierto, ciérralo y ábrelo otra vez."
# las 3 piezas del Xbox Series por cable que se esconden (conectadas o no)
PATRONES_XBOX = (r"USB\VID_045E&PID_0B12\*", r"USB\VID_045E&PID_02FF&IG_*", r"HID\VID_045E&PID_02FF&IG_*")


class _SEI(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", w.HWND), ("lpVerb", w.LPCWSTR),
                ("lpFile", w.LPCWSTR), ("lpParameters", w.LPCWSTR), ("lpDirectory", w.LPCWSTR), ("nShow", ctypes.c_int),
                ("hInstApp", w.HINSTANCE), ("lpIDList", ctypes.c_void_p), ("lpClass", w.LPCWSTR), ("hkeyClass", w.HKEY),
                ("dwHotKey", w.DWORD), ("hIcon", w.HANDLE), ("hProcess", w.HANDLE)]


def codigo_shell(error):
    """Fallo al pedir el permiso de Windows: 1223 = el usuario dijo «No» (None, como siempre); otro = -1."""
    return None if error == 1223 else -1


def ejecutar_admin(args, espera_ms=120000):
    """Lanza Python como administrador (permiso de Windows) y espera. None = permiso denegado."""
    # python.exe de la instalación de Python (también si la app va con «Control D10.exe», el lanzador con su nombre):
    # así el permiso de Windows sigue saliendo como «Python Software Foundation» (editor comprobado)
    exe = os.path.join(sys.base_exec_prefix, "python.exe")
    sei = _SEI(cbSize=ctypes.sizeof(_SEI), fMask=0x40, lpVerb="runas", lpFile=exe,
               lpParameters="-I " + " ".join(f'"{a}"' for a in args), lpDirectory=RAIZ, nShow=0)
    sh = ctypes.WinDLL("shell32", use_last_error=True)
    if not sh.ShellExecuteExW(ctypes.byref(sei)):
        return codigo_shell(ctypes.get_last_error())
    k = ctypes.windll.kernel32
    k.WaitForSingleObject(sei.hProcess, espera_ms)
    code = w.DWORD()
    k.GetExitCodeProcess(sei.hProcess, ctypes.byref(code))
    k.CloseHandle(sei.hProcess)
    return code.value


def cerrar_puerta_admin():
    """Cierra la puerta XboxGIP (xboxgip.py, UN permiso de Windows). 0 = cerrada; None = permiso denegado."""
    return ejecutar_admin([os.path.join(RAIZ, "xboxgip.py"), "cerrar"])


def abrir_puerta_admin():
    """Devuelve los permisos de fábrica a la puerta XboxGIP (UN permiso). 0 = abierta; None = denegado."""
    return ejecutar_admin([os.path.join(RAIZ, "xboxgip.py"), "abrir"])


def reconectar_admin():
    """Reconecta el puerto USB del D10. Devuelve (código, última línea del registro). None = permiso denegado."""
    res = ejecutar_admin([os.path.join(RAIZ, "reconectar.py")])
    try:
        with open(LOG_RECONECTAR, encoding="utf-8") as f:
            log = f.read().strip().splitlines()[-1]
    except (OSError, IndexError):
        log = ""
    return res, log


def otra_copia_abierta():
    """True si la app ya está abierta. Si no, se queda con el cerrojo."""
    k = ctypes.windll.kernel32
    k.CreateMutexW.restype = w.HANDLE
    h = k.CreateMutexW(None, False, MUTEX)
    if k.GetLastError() == 183:
        k.CloseHandle(h)
        return True
    otra_copia_abierta.h = h
    return False


class EnchufeReal(enchufe.PerfilesPorMando, enchufe.Enchufe):
    def __init__(self, ruta=CONFIG, arrancar=True, hh=None):
        import kbm
        import puente_xinput
        self._kbm_mod = kbm
        self.ruta = ruta
        aviso_mig = migrar.asegurar(ruta) if ruta == CONFIG else ""
        defecto = {"perfil": "Normal", "perfiles": {"Normal": datos.perfil_defecto()},
                   "ui": {"tema": "oscuro", "pagina": "botones"}}
        # la config de verdad empieza con la lista vacía (con copia); las de las pruebas conservan sus tarjetas
        self.cfg, cambiado = enchufe.leer_config(ruta, defecto, vaciar=migrar.COPIAS if ruta == CONFIG else None)
        if cambiado and os.path.exists(ruta):
            self._escribir()
        self._cargar_borrador()
        self.ocupado = ""
        self.aviso = aviso_mig
        self.fuente = self.cfg["pestana"]          # «kbm» tras quitar teclado + ratón
        self._pausado = False                      # el mando escondido, en pausa (la Ranura la soltó teclado + ratón)
        self._arrancar = arrancar
        self._cerrojo = threading.Lock()
        self._t_mirar = 0.0
        import aviso_conexion
        self.vigia = aviso_conexion.Vigia()     # aviso «conexión perdida» (solo por cable)
        self._nombre_teclado = "Teclado"
        self._vib_normal = {}                       # tarjeta → (izq, der, hasta cuándo)
        threading.Thread(target=self._buscar_teclado, daemon=True).start()
        # piezas del motor
        self.lector = d10.LectorD10()
        self.lector.start()
        tipo = self._tipo_motor()
        raton = self.cfg.get("kbm_raton", {}).get("ruta", "")
        self.kbm = kbm.TecladoRaton(tipo, self._cfg_kbm(), raton)
        self.kbm.al_elegir = self._raton_elegido
        self._al_elegir = None
        self._xinput_mod = puente_xinput
        self.puentes = {i: None for i in self.orden()}
        # qué hay conectado (mirar_mandos)
        self._conectados = identificar.conectados
        self._todos = []                            # todos los mandos conectados ahora
        self.aparatos = {}                          # tarjeta → su mando conectado
        self._nuevos, self._dudas = [], []
        self._mirando = arrancar                    # las pruebas no miran los mandos conectados
        self._cerrojo_lista = threading.RLock()
        self._mirones = {}                          # (tarjeta o clave) → miron.Miron
        self._bats = {}                             # tarjeta → última batería vista
        self._t_calla = {}                          # tarjeta → desde cuándo no manda nada
        self.hh = hh                                # HidHide (se crea al usarlo)
        self._cerrojo_hh = threading.RLock()
        self._vigilando = False
        self._cerrando = False
        self._canal_avisado = False                 # aviso de canal callado ya dado (hasta que vuelva a mandar)
        self._t_canal = 0.0
        self.ofrecer_reconectar = False             # tras esconder: «Reconectar» por si un juego ya estaba abierto
        if arrancar:
            self.mirar_mandos()
            threading.Thread(target=self._mirar_siempre, daemon=True).start()
            self._reparar_hidhide()                 # cierre de golpe o apagón con el mando escondido
            self._reparar_puerta()                  # …y la puerta XboxGIP cerrada (si no hubo reinicio)
            self._mirar_al_abrir()
            self._encender_puentes()
            if ruta == CONFIG:                      # arreglo al iniciar Windows (nunca desde las pruebas)
                threading.Thread(target=self._registrar_arreglo, daemon=True).start()

    def _registrar_arreglo(self):
        """Pone (o corrige) en el inicio de Windows el arreglo que destapa los mandos tras un apagón. Sin admin."""
        try:
            import arreglo_inicio
            arreglo_inicio.registrar()
        except Exception:
            pass

    # ================================================================ qué mando es cada tarjeta
    def mirar_mandos(self):
        """Casa los mandos conectados con las tarjetas. Rápido (~10 ms), pero no en el hilo de la ventana."""
        todos = self._conectados()
        with self._cerrojo_lista:
            antes = {i: list(t["claves"]) for i, t in self.cfg["mandos"].items()}
            casados, nuevos, dudas = lista_mandos.casar(self.cfg, todos)
            self._todos, self.aparatos, self._nuevos, self._dudas = todos, casados, nuevos, dudas
            for i, a in casados.items():
                self.vigia.usb[i] = f"VID_{a.vid:04X}&PID_{a.pid:04X}"
            cambio = antes != {i: t["claves"] for i, t in self.cfg["mandos"].items()}
        self._elegir_canal()
        if cambio:
            self._guardar()

    def _mirar_siempre(self):
        while not self._cerrando:
            time.sleep(1)
            try:
                self.mirar_mandos()
            except Exception:
                import registro_errores
                registro_errores.apuntar("mirar los mandos conectados")
                time.sleep(5)

    def _elegir_canal(self):
        """Con varios D10 conectados, los traseros se leen del que juega (o del abierto); si no se sabe cuál es su canal,
        de ninguno. Con uno solo, como siempre."""
        if len([a for a in self._todos if a.modelo == "d10"]) > 1:
            i = next((i for i in (self.cfg.get("juega"), self._m()) if i in self.aparatos and self.modelo(i) == "d10"), None)
            ruta = (identificar.canal_d10(self.aparatos[i]) if i else None) or "ninguno"
            self._canal_de = i if ruta != "ninguno" else None
        else:
            ruta, self._canal_de = None, "el único"
        if hasattr(self.lector, "poner_canal"):
            self.lector.poner_canal(ruta)

    _canal_de = "el único"
    _mirando = False                                # hasta que se arranca, no se abre ningún mando

    def _lector_de(self, i):
        """El lector de los traseros si ahora está leyendo los de ESA tarjeta; si no, None (nunca los de otro D10)."""
        return self.lector if self._canal_de in ("el único", i) else None

    def elegir_pestana(self, m):
        super().elegir_pestana(m)
        self._elegir_canal()

    def _por_cable(self, i):
        """¿Va por cable? Si no está conectado, como la última vez (sin saberlo: sí)."""
        a = self.aparatos.get(i)
        if a:
            return a.conexion == "cable"
        vias = list(self.cfg["mandos"].get(i, {}).get("vias", {}).values())
        return not vias or vias[-1] == "cable"

    def _unico(self, i):
        """¿Es el único conectado de los que XInput no sabe distinguir de él?"""
        xbox = ("xbox", "xone")
        iguales = xbox if self.modelo(i) in xbox else (self.modelo(i),)
        a = self.aparatos.get(i)
        for o in self._todos:
            if o is a or a and o.modelo == "d10" and o.clave in self.cfg["mandos"][i]["claves"]:
                continue
            # Windows llama igual (045E:02FF) a TODO mando de Xbox One o Series por cable, también a los de otras marcas
            if o.modelo in iguales and (o.conexion == "cable" or o.modelo == "d10") or \
                    self.modelo(i) in xbox and o.tipo == "xusb" and "VID_045E&PID_02FF" in o.ruta.upper():
                return False
        return True

    def _clasico(self, i):
        """El D10 y el Xbox Series por cable, si no hay otro igual: el camino de siempre (XInput, y esconder todas sus
        piezas, conectadas o no, para que cambiar de puerto o de cable a receptor no lo deje ver)."""
        m = self.modelo(i)
        otra = any(j != i and self.modelo(j) == m for j in self.orden())
        return (m == "d10" or m == "xbox" and self._por_cable(i)) and self._unico(i) and not otra

    def _por_xinput(self, i):
        return self._unico(i) and (self.modelo(i) == "d10" or self.modelo(i) in ("xbox", "xone") and self._por_cable(i))

    def _con_puerta(self, i):
        """¿Hay que cerrar la puerta XboxGIP para esconderlo del todo? Solo los Xbox One y Series por cable."""
        return self.modelo(i) in ("xbox", "xone") and self._por_cable(i)

    def _presente(self, i):
        if self._clasico(i):
            if self.modelo(i) == "d10":
                return self._xinput_mod.d10_presente()
            return bool(self._xbox_usb_presente())
        return i in self.aparatos

    def _no_encuentro(self, i):
        n = self.nombre_de(i)
        return f"No encuentro el {n} conectado." if n == modelos.nombre(self.modelo(i)) else f"No encuentro «{n}» conectado."

    # ---------- añadir, quitar y «¿Cuál es tu mando?»
    def nuevos(self):
        """Mandos conectados que no están en la lista."""
        return list(self._nuevos)

    def dudas(self):
        """[(tarjeta, [mandos que podrían ser ese])]."""
        return list(self._dudas)

    def buscar_ya(self):
        self.mirar_mandos()

    def anadir_mando(self, clave):
        with self._cerrojo_lista:
            a = next((a for a in self._nuevos if a.clave == clave), None)
            if a is None:
                return None
            i = lista_mandos.anadir(self.cfg, a)
            self.aparatos[i] = a
            self._nuevos = [n for n in self._nuevos if n is not a]
            self._dudas = [(t, m) for t, l in self._dudas if (m := [x for x in l if x is not a])]
        self._soltar_miron(clave)
        self.puentes[i] = None
        self._cambio_lista()
        if self._arrancar:
            self._encender_puente(i)
        return i

    def es_este(self, i, clave):
        with self._cerrojo_lista:
            a = next((a for a in self._todos if a.clave == clave), None)
            if a is None or i not in self.cfg["mandos"]:
                return
            lista_mandos.es_este(self.cfg, i, a)
        self._soltar_miron(clave)
        self.mirar_mandos()
        self._guardar()

    def quitar_mando(self, i):
        """Quita la tarjeta y todo lo suyo. Si juega, primero suelta la Ranura y destapa; si no se puede, no borra nada."""
        if self.ocupado or i not in self.cfg["mandos"]:
            return

        def hacer():
            if self._escondido_de() == i:
                if self.kbm.activo:
                    self.kbm.desactivar()
                self._quitar_hidhide()
                if self._escondido_de() == i:       # HidHide ocupado: el aviso ya está puesto
                    return
            self._soltar_miron(i)
            p = self.puentes.pop(i, None)
            if p:
                p.parar()
            with self._cerrojo_lista:
                lista_mandos.quitar(self.cfg, i)
                self.aparatos.pop(i, None)
            self._cambio_lista()
            if self._mirando:
                self.mirar_mandos()
        self._trabajo("Quitando…", hacer)

    # ---------- mirar un mando que no juega
    def _miron(self, quien, modelo, aparato):
        m = self._mirones.get(quien)
        if m is None or not m.is_alive():
            mapa = (lambda: self.cfg["mandos"].get(quien, {}).get("mapa"))
            m = self._mirones[quien] = miron.Miron(lectores.crear(modelo, aparato, mapa))
            m.start()
        return m

    def _soltar_miron(self, quien):
        m = self._mirones.pop(quien, None)
        if m:
            m.parar()

    def _miron_de(self, i):
        """El mirón de una tarjeta en modo normal, o None si no toca (juega, no está o hay que leerlo de otra forma)."""
        p = self.puentes.get(i)
        if not self._mirando or i not in self.aparatos or p and p.estado in ("activo", "pausado"):
            return None
        return self._miron(i, self.modelo(i), lambda: self.aparatos.get(i))

    def pulsando(self, clave):
        """¿Se está pulsando algo en ese mando nuevo? (para «Lo estás pulsando»)"""
        a = next((a for a in self._todos if a.clave == clave), None)
        if a is None:
            return False
        return self._miron(clave, a.modelo, lambda: next((x for x in self._todos if x.clave == clave), None)).pulsado()

    def bateria(self, i):
        """(%, cargando) de esa tarjeta, o None si no se sabe."""
        if i not in self.aparatos:
            self._bats.pop(i, None)
            return None
        p = self.puentes.get(i)
        m = self._mirones.get(i)
        x = getattr(p, "x", None) if p and p.estado == "activo" else m.lector if m and m.is_alive() else None
        if x is not None:
            self._bats[i] = getattr(getattr(x, "extras", None), "bateria", None) or self._bats.get(i)
        return self._bats.get(i)

    def movimiento(self):
        p = self.puentes.get(self._m())
        return p.movimiento if p and p.estado == "activo" and hasattr(p, "movimiento") else self._mov_propio()

    def via(self, i):
        a = self.aparatos.get(i)
        return a.conexion if a else super().via(i)

    def crudo(self):
        """(lo que declara, lo que da ahora) el mando genérico abierto: para el asistente. (None, None) si no está."""
        i = self._m()
        p = self.puentes.get(i)
        if i is None or i not in self.aparatos:
            return None, None
        if p and p.estado == "activo":
            x = p.x
        else:
            m = self._miron_de(i)
            if m is None:
                return None, None
            m.mirar()
            x = m.lector
        d = getattr(x, "declarado", None)
        return (d, getattr(x, "crudo", None)) if d else (None, None)

    def extras(self):
        """Lo que da ahora el mando abierto y no cabe en entrada_fisica(): giro, dedos…"""
        import mandos.extras
        i = self._m()
        p = self.puentes.get(i)
        if p and p.estado == "activo":
            return getattr(p, "extras", None) or mandos.extras.Extras()
        m = self._miron_de(i) if i and catalogo.ficha(self.modelo(i)).familia not in ("d10", "xusb") else None
        if m:
            m.mirar()
        return m.extras if m else mandos.extras.Extras()

    # el puente del mando de la pestaña (las pruebas de siempre lo cambian a mano)
    @property
    def puente(self):
        return self.puentes.get(self._m())

    @puente.setter
    def puente(self, p):
        self.puentes[self._m()] = p

    # ================================================================ piezas
    def _tipo_motor(self):
        return "ds4" if self.borrador.get("tipo") == "ps4" else "x360"

    def _cfg_kbm(self):
        return self._kbm_mod.cfg_completa(self.borrador["kbm"])

    def _perfil_motor(self, m):
        """Perfil que usa el puente del mando m: el borrador si es la pestaña; si no, su perfil activo guardado."""
        if m == self._m():
            return self.borrador
        d = self._mando(m)
        return d["perfiles"][d["perfil"]]

    def _encender_puentes(self):
        for i in self.orden():
            self._encender_puente(i)

    def _crear_puente(self, i, tipo, p):
        m = self.modelo(i)

        def aparato():
            return self.aparatos.get(i)
        if catalogo.ficha(m).familia not in ("d10", "xusb"):
            import puente_hid
            import registro_errores
            return puente_hid.PuenteHID(tipo, p, lectores.crear(m, aparato, lambda: self.cfg["mandos"].get(i, {}).get("mapa"), registro_errores.nota),
                                        lambda: self._presente(i), m)
        import xinput_d10
        from mandos.xusb import LectorX
        from puente_nuevo import _LectorFalso
        x = LectorX(lambda: lectores._ruta(aparato), lambda: self._por_xinput(i), con_bateria=lambda: not self._por_cable(i),
                    por_ruta_vibra=True, solo=lambda: len(self._todos) <= 1)
        return self._xinput_mod.PuenteXInput(tipo, p, lector=self.lector if m == "d10" else _LectorFalso(), x=x,
                                             presente=lambda: self._presente(i), modelo=m,
                                             vidpids=xinput_d10.VIDPID_D10 if m == "d10" else xinput_d10.VIDPID_XBOX)

    def _encender_puente(self, i):
        p = self._perfil_motor(i)
        pu = self._crear_puente(i, "ds4" if p.get("tipo") == "ps4" else "x360", p)
        if self._escondido_de() == i:
            pu.escondido.set()
        if self.kbm.activo or self._pausado:  # la Ranura 1 la tiene (o la soltó) el teclado + ratón
            pu.pausa.set()
        if getattr(pu, "trans", None):          # «Cambiar de perfil con el mando» (de cada mando)
            pu.trans.cambio = self.cambio_perfil(i)
        if getattr(pu, "calib", None):          # calibración + drift (de cada mando), la primera en la cadena
            pu.calib.poner(self.calibracion(i))
        self.puentes[i] = pu
        self._ajustar_puente(i)
        pu.start()

    def _ajustar_puente(self, i):
        """Lo que es de la tarjeta y no del perfil (letras del Switch)."""
        pu, letras = self.puentes.get(i), self.letras(i)
        tr = getattr(pu, "trans", None)
        if tr is not None and tr.letras != letras:
            tr.letras = letras
            pu.cambiar_perfil(self._perfil_motor(i))

    # ---------- cambiar de perfil con el mando
    def _aplicar_cambio(self):
        for m, pu in list(self.puentes.items()):
            if getattr(pu, "trans", None):
                pu.trans.cambio = self.cambio_perfil(m)

    def _aplicar_calibracion(self):
        for m, pu in list(self.puentes.items()):
            if getattr(pu, "calib", None):
                pu.calib.poner(self.calibracion(m))

    def pedidos_perfil(self):
        out = []
        for m, pu in list(self.puentes.items()):
            ev = getattr(getattr(pu, "trans", None), "eventos", None)
            while ev:
                try:
                    out.append((m, ev.popleft()))
                except IndexError:
                    break
        return out

    def _aplicar_otro(self, m):
        pu = self.puentes.get(m)
        if pu:
            pu.cambiar_perfil(self._perfil_motor(m))

    def pulso_perfil(self, m):
        pu = self.puentes.get(m)
        if pu and pu.estado == "activo":
            pu.probar(0.6, 0.6, 0.15)

    def _parar_puentes(self):
        for m, p in list(self.puentes.items()):
            if p:
                p.parar()
            self.puentes[m] = None

    def _mirar_al_abrir(self):
        """Al abrir, todos los mandos están en modo normal: nadie tiene la Ranura."""
        self.cfg["juega"] = None

    def _aplicar(self):
        """El borrador va al motor al momento (sin guardar)."""
        p = self.puentes.get(self._m())
        if p:
            self._ajustar_puente(self._m())
            p.cambiar_perfil(self.borrador)
        self.kbm.cambiar(self._cfg_kbm())
        if self.kbm.tipo != self._tipo_motor():
            self.kbm.cambiar_tipo(self._tipo_motor())

    def _buscar_teclado(self):
        try:
            self._nombre_teclado = self._kbm_mod.nombre_teclado()
        except Exception:
            pass

    # ================================================================ estado
    def _conexion(self, m):
        p = self.puentes.get(m)
        est = p.estado if p else "parado"
        if self._callado(m, p, est):
            return "sin_respuesta"
        if est in ("activo", "pausado", "error"):
            return "conectado"
        if est == "modo_normal":
            return "modo_normal"
        if est == "iniciando":
            if self._clasico(m) and self.modelo(m) == "d10":
                return "conectado" if self.lector.estado.conexion == "xinput" else "sin_mando"
            return "modo_normal" if self._presente(m) else "sin_mando"
        return "sin_mando"

    def _desconocido(self, i):
        """¿Ese mando manda datos que la app no entiende? (no se lee: nunca se inventan botones)"""
        x = getattr(self.puentes.get(i), "x", None)
        m = self._mirones.get(i)
        return i in self.aparatos and any(getattr(l, "desconocido", None) for l in (x, m and m.lector))

    def _callado(self, i, p, est):
        """Por Bluetooth o con receptor: Windows lo ve, pero no manda nada hace 3 s. (Por cable eso es el aviso de
        «conexión perdida».)"""
        a = self.aparatos.get(i)
        calla = (a is not None and a.conexion != "cable" and p is not None and
                 (est == "sin_mando" and getattr(p, "escondido", None) is not None and p.escondido.is_set()
                  or est == "activo" and getattr(p, "MANDA_SIEMPRE", False) and p.hz == 0))
        if not calla:
            self._t_calla.pop(i, None)
            return False
        return time.monotonic() - self._t_calla.setdefault(i, time.monotonic()) >= 3.0

    def _juega(self):
        """El mando que tiene la Ranura 1 (sin pausa), o None. La realidad manda: si un puente está activo, juega ese;
        si el que «juega» resulta estar en modo normal, nadie."""
        vivos = {m: p.estado for m, p in list(self.puentes.items()) if p}
        for est in ("pausado", "activo"):
            for m, v in vivos.items():
                if v == est and self.cfg.get("juega") != m and (est == "activo" or vivos.get(self.cfg.get("juega")) not in
                                                                ("activo", "pausado")):
                    self.cfg["juega"] = m
        j = self.cfg.get("juega")
        p = self.puentes.get(j) if j else None
        if j and p and p.estado == "modo_normal":
            j = None
        if self.kbm.activo or self._pausado:
            return None
        return j

    def mandos(self):
        j = self._juega()
        res = []
        for m in self.orden():
            p = self.puentes.get(m)
            res.append({"id": m, "modelo": self.modelo(m), "nombre": self.nombre_de(m), "conexion": self._conexion(m),
                        "hz": p.hz if p and p.estado == "activo" else 0, "en_juego": m == j, "bateria": self.bateria(m), "desconocido": self._desconocido(m)})
        return res

    def estado(self):
        self.kbm.mirando = time.time() - self._t_mirar < 1.5
        self._mirar_canal()
        p = self.puente
        if p and p.estado == "error" and p.detalle and not self.aviso:
            self.aviso = p.detalle[:120]
        j = self._juega()
        kbm_on = self.kbm.activo
        if self.kbm.motivo and not self.aviso:     # F8, vigilante…
            self.aviso, self.kbm.motivo = self.kbm.motivo, ""
        pj = self.puentes.get(j) if j else None
        self._mirar_conexion()
        return {"conexion": self._conexion(self._m()), "ranura": kbm_on or j is not None, "perdidas": self.vigia.perdidas(),
                "fuente": "kbm" if kbm_on else j or self.fuente,
                "hz": pj.hz if pj and pj.estado == "activo" else 0, "tipo": self.borrador.get("tipo", "x360"),
                "juega": j, "mando": self._m(), "modelo": self.modelo(), "ocupado": self.ocupado, "aviso": self.aviso}

    # ================================================================ aviso «conexión perdida»
    def eventos_conexion(self):
        """[(«perdida» | «recuperada» | «fin», mando, nombre, hora)] desde la última vez (para las pantallas)."""
        return self.vigia.sacar_eventos()

    def _mirar_conexion(self):
        try:
            self._mirar_conexion_de_verdad()
        except Exception:                   # el aviso nunca debe romper la ventana
            import registro_errores
            registro_errores.apuntar("aviso de conexión")

    def _mirar_conexion_de_verdad(self):
        for m, p in list(self.puentes.items()):
            if not p:
                continue
            ranura = (self.cfg.get("juega") == m and not self.kbm.activo and not self._pausado
                      and p.estado not in ("modo_normal", "pausado", "parado"))
            self.vigia.mirar(m, self.nombre_de(m), ranura, self._responde(p), lambda m=m: self._usb_cable(m))

    @staticmethod
    def _responde(p):
        """¿Llegan datos del mando? True / False / None (= no es cosa del mando: no se sabe)."""
        if p.estado == "activo":
            return p.hz > 0 if getattr(p, "MANDA_SIEMPRE", False) else True
        if p.estado == "error" and "mando virtual" in (p.detalle or ""):
            return None                     # ViGEmBus, no el mando
        if p.estado == "iniciando":
            return None
        return False

    def _usb_cable(self, m):
        """¿Ve Windows el USB del mando enchufado por CABLE? (el receptor del D10 no cuenta)."""
        if not self._clasico(m):
            return self._por_cable(m) and m in self.aparatos
        if self.modelo(m) == "xbox":
            return bool(self._xbox_usb_presente())
        import pnp
        return bool(pnp.ids(rf"USB\{VP_D10[0]}*", presentes=True))

    def entrada(self):
        vacio = {"botones": set(), "lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "lt": 0.0, "rt": 0.0, "origen": ""}
        if self.modelo() != "d10":
            return self._entrada_otro() or vacio
        p = self.puente
        lector = self._lector_de(self._m())
        e = lector.estado if lector else None
        if p and p.estado == "activo" and p.ultimo_r:
            import puente_nuevo
            fis, lx, ly, rx, ry, lt, rt = puente_nuevo.leer(p.ultimo_r, lector, True)
        elif e is None:                            # el canal es de otro D10: este se lee por su ruta
            d = self._entrada_ruta(self._m())
            return {**d, "origen": "d10"} if d else vacio
        elif e.conexion == "xinput":               # modo normal (o pausa): solo el canal MI_02, leído
            b = e.botones
            fis = {k for k, v in b.items() if v and k not in ("LT", "RT")}
            ej = [max(-1.0, min(1.0, (v - 128) / 127)) for v in e.sticks]
            ej = [0.0 if abs(v) < 0.06 else v for v in ej]        # MI_02 no trae zona muerta
            lx, ly, rx, ry = ej[0], -ej[1], ej[2], -ej[3]
            lt, rt = e.gatillos[0] / 255, e.gatillos[1] / 255
        else:
            return vacio
        if lt > 0.12:
            fis.add("LT")
        if rt > 0.12:
            fis.add("RT")
        return {"botones": fis, "lx": lx, "ly": ly, "rx": rx, "ry": ry, "lt": lt, "rt": rt, "origen": "d10"}

    # ================================================================ pantalla «Prueba»
    def salida_virtual(self):
        """Lo que sale de verdad al mando virtual (del puente del mando que juega o del teclado + ratón), o None."""
        import prueba_datos
        r = None
        if self.kbm.activo:
            r = getattr(self.kbm, "ultimo_out", None)
        else:
            j = self._juega()
            if j and j != self._m():               # juega otro mando: lo suyo no se enseña en la tarjeta de este
                return None
            pj = self.puente
            if pj and pj.estado == "activo":
                r = getattr(pj, "ultimo_out", None)
        return prueba_datos.decodificar(r) if r else None

    def _entrada_otro(self):
        """Cualquier mando que no es el D10, tal cual: por su puente si juega; si no, mirándolo aparte."""
        i = self._m()
        if i is None:
            return None
        if self.modelo(i) == "xbox" and self._clasico(i):
            return self._entrada_xbox()
        p = self.puentes.get(i)
        if p and p.estado == "activo" and p.ultimo_r:
            fis, *ejes, lt, rt = p._leer(p.ultimo_r, False)
        else:
            m = self._miron_de(i)
            r = m.mirar() if m else None
            if r is None:
                return None
            import puente_nuevo
            fis, *ejes, lt, rt = puente_nuevo.leer(r, None, False)
            fis = fis | m.extras.botones
        fis = set(fis) | {k for k, v in (("LT", lt), ("RT", rt)) if v > 0.12}
        return dict(zip(("lx", "ly", "rx", "ry"), ejes), botones=fis, lt=lt, rt=rt, origen="hid")

    def _entrada_ruta(self, i):
        """Un mando que habla XInput y no juega, leído por SU ruta (nunca por el número de ranura). None si aún no hay dato."""
        m = self._miron_de(i)
        r = m.mirar() if m else None
        if r is None:
            return None
        import puente_nuevo
        lector = self._lector_de(i) if self.modelo(i) == "d10" else None
        fis, *ejes, lt, rt = puente_nuevo.leer(r, lector, lector is not None)
        fis |= {k for k, v in (("LT", lt), ("RT", rt)) if v > 0.12}
        return dict(zip(("lx", "ly", "rx", "ry"), ejes), botones=fis, lt=lt, rt=rt, origen="xinput")

    def _entrada_xbox(self):
        """El Xbox tal cual: por su puente si está activo; en modo normal, por su ruta.
        None si no se puede leer."""
        i = self._m()
        p = self.puentes.get(i)
        if not (p and p.estado == "activo" and p.ultimo_r):
            return self._entrada_ruta(i) if self._conexion(i) == "modo_normal" else None
        fis, lx, ly, rx, ry, lt, rt = p._leer(p.ultimo_r, False)
        fis = set(fis) | {k for k, v in (("LT", lt), ("RT", rt)) if v > 0.12}
        return {"botones": fis, "lx": lx, "ly": ly, "rx": rx, "ry": ry, "lt": lt, "rt": rt, "origen": "gip"}

    def entrada_fisica(self):
        """El mando de la pestaña tal cual. D10 en modo virtual: MI_00 (16 bits) + L3/R3/M1/M2 de MI_02; en modo
        normal: por su ruta (16 bits) y los botones de su canal MI_02. Xbox: por su ruta. Sin zona muerta
        extra."""
        vacio = {"botones": set(), "lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "lt": 0.0, "rt": 0.0, "origen": ""}
        if self.modelo() != "d10":
            return self._entrada_otro() or vacio
        i, p = self._m(), self.puente
        lector = self._lector_de(i)
        e = lector.estado if lector else None
        if p and p.estado == "activo" and p.ultimo_r:
            import puente_nuevo
            fis, lx, ly, rx, ry, lt, rt = puente_nuevo.leer(p.ultimo_r, lector, True)
            origen = "mi00"
        elif d := self._entrada_ruta(i):
            if e is not None and e.conexion == "xinput":        # los botones, de su canal (también los traseros)
                d["botones"] |= {k for k, v in e.botones.items() if v and k not in ("LT", "RT")}
            return d
        elif e is not None and e.conexion == "xinput":          # su ruta aún no dice nada: todo de su canal (8 bits)
            fis = {k for k, v in e.botones.items() if v and k not in ("LT", "RT")}
            s = [max(-1.0, min(1.0, (v - 128) / 127)) for v in e.sticks]
            lx, ly, rx, ry = s[0], -s[1], s[2], -s[3]
            lt, rt = e.gatillos[0] / 255, e.gatillos[1] / 255
            origen = "mi02"
        else:
            return vacio
        fis = set(fis)
        if lt > 0.12:
            fis.add("LT")
        if rt > 0.12:
            fis.add("RT")
        return {"botones": fis, "lx": lx, "ly": ly, "rx": rx, "ry": ry, "lt": lt, "rt": rt, "origen": origen}

    # ================================================================ vibración
    def vibrar(self, izq, der, segundos):
        p = self.puente
        if p and p.estado == "activo":
            p.probar(izq, der, segundos)
            return
        if p and p.estado == "modo_normal":         # sin mando virtual: directamente a ESE mando
            import motor_perfil
            iz, de = motor_perfil.vibracion(izq, der, self.borrador["vibracion"])
            if max(iz, de) <= 0:
                return
            a = self.aparatos.get(self._m())
            if a is not None and a.tipo == "xusb":
                from mandos.xusb import vibrar_ruta
                bien = vibrar_ruta(a.ruta, int(iz * 255), int(de * 255), segundos)
            else:
                m = self._miron_de(self._m())
                bien = m is not None and m.vibrar(int(iz * 255), int(de * 255), segundos)
            if bien:
                self._vib_normal[self._m()] = (izq, der, time.time() + segundos)

    def vibracion(self):
        p = self.puente
        if p and p.estado == "activo":
            return p.pedido
        izq, der, hasta = self._vib_normal.get(self._m(), (0.0, 0.0, 0.0))
        return (izq, der) if time.time() < hasta else (0.0, 0.0)

    # ================================================================ teclado y ratón
    def dispositivos(self):
        self._t_mirar = time.time()
        nombre = self.kbm.nombre_raton or self.cfg.get("kbm_raton", {}).get("nombre") or "Ninguno elegido"
        return {"teclado": self._nombre_teclado, "raton": nombre, "raton_hz": self.kbm.polling()}

    def elegir_raton(self, al_terminar):
        self._t_mirar = time.time()
        self._al_elegir = al_terminar
        self.kbm.elegir_raton()

    def _raton_elegido(self, ruta, nombre):
        self.cfg["kbm_raton"] = {"ruta": ruta, "nombre": nombre}
        self._guardar()
        if self._al_elegir:
            self._al_elegir(nombre)
            self._al_elegir = None

    def stick_raton(self):
        self._t_mirar = time.time()
        k = self.kbm
        if k.activo:
            return k.salida_der if self.borrador["kbm"]["raton"].get("mover") != "LS" else k.salida_izq
        return enchufe.MandoDeMentira.stick_raton(self)   # vista previa con el cursor (sin bloquear nada)

    # ================================================================ Ranura 1
    def aplicar_ranura(self, fuente=None):
        """fuente: id de una tarjeta (sin decirla, la abierta) o «kbm»."""
        fuente = fuente or self._m()
        if self.ocupado or fuente != "kbm" and fuente not in self.cfg["mandos"]:
            return
        if not self._vigem_instalado():             # sin él no hay mando virtual (vale para todas las fuentes)
            self.aviso = AV_SIN_VIGEM
            return
        if fuente == "kbm":
            self._trabajo("Pasando…", self._a_kbm)
            return
        if self.modelo(fuente) == "d10" and self._canal_dormido():
            self.aviso = AV_DORMIDO                 # sin el canal faltarían L3/R3/M1/M2: no se deja pasar
            return
        self._soltar_miron(fuente)
        self._aplicar_hidhide(fuente)

    def quitar_ranura(self):
        if self.ocupado:
            return
        if self.kbm.activo:
            self.kbm.desactivar()
            self.fuente = "kbm"
            self._pausado = self.cfg.get("juega") is not None   # el mando sigue escondido, en pausa
            return
        self._trabajo("Quitando…", self._quitar_hidhide)

    # ================================================================ HidHide
    def _h(self):
        if self.hh is None:
            import hidhide
            self.hh = hidhide.HidHide()
        return self.hh

    def _exe_valido(self):
        """Solo el lanzador con nombre propio va a la lista blanca, nunca python.exe (lo vería cualquier script)."""
        return os.path.basename(sys.executable).lower() == "control d10.exe"

    def _exe_nt(self):
        import hidhide
        return hidhide.ruta_nt(sys.executable)

    def _vigem_instalado(self):
        import drivers
        try:
            return drivers.instalado("vigem")       # por su nombre o por su servicio de Windows
        except OSError:
            return True                             # si no se puede leer el registro, no se bloquea nada

    def _hidhide_registrado(self):
        """¿Instalado (registro o servicio) aunque su driver aún no responda? → falta reiniciar Windows."""
        import drivers
        try:
            return drivers.instalado("hidhide")
        except OSError:
            return False

    def _hidhide_instalado(self):
        import hidhide
        return hidhide.instalado()

    def _mi00_presente(self):
        import pnp
        for vp in VP_D10:
            l = pnp.ids(rf"USB\{vp}&MI_00\*", presentes=True)
            if l:
                return l[0]
        return None

    def _en_pila(self, instancia):
        import hidhide
        return hidhide.en_pila(instancia)

    def _instancias_d10(self):
        """Lo que se esconde del D10: la parte Xbox (MI_00) y sus hijos IG_xx, de cable y receptor, conectados o
        no (así cambiar de uno a otro con la Ranura puesta no deja ver el nuevo). Nunca MI_01 ni MI_02."""
        import pnp
        l = []
        for vp in VP_D10:
            for patron in (rf"USB\{vp}&MI_00\*", rf"USB\{vp}&IG_*", rf"HID\{vp}&IG_*"):
                l += pnp.ids(patron)
        return [x.upper() for x in l]

    def _instancias_xbox(self):
        """Lo que se esconde del Xbox Series: su USB y sus hijos IG_xx (XInput y HID), conectados o no."""
        import pnp
        l = []
        for patron in PATRONES_XBOX:
            l += pnp.ids(patron)
        return [x.upper() for x in l]

    def _instancias(self, m):
        """Lo que HidHide debe esconder de esa tarjeta. En el camino de siempre, también lo no conectado; en los demás,
        las piezas del mando de ahora (si reconecta con otras, el vigilante las suma)."""
        if self._clasico(m):
            ajenas = self._ajenas(m)
            return [x for x in (self._instancias_xbox() if self.modelo(m) == "xbox" else self._instancias_d10()) if x.upper() not in ajenas]
        a = self.aparatos.get(m)
        return [x.upper() for x in a.piezas] if a else []

    def _xbox_usb_presente(self):
        import pnp
        l = pnp.ids(PATRONES_XBOX[0], presentes=True)
        return l[0] if l else None

    def _escondido_de(self):
        """La tarjeta que la app dejó escondida con HidHide o None. Apunte viejo sin «mando» = D10."""
        ap = self.cfg.get("hidhide")
        return (ap.get("mando") or "d10") if ap else None

    def _guardar_apunte(self, ap):
        self.cfg["hidhide"] = ap
        self._guardar()

    def _esconder(self, m):
        """Esconde el mando de la tarjeta m. El apunte lleva el dueño («mando») y se guarda ANTES de tocar."""
        import hidhide
        with self._cerrojo_hh:
            hidhide.esconder(self._h(), self._instancias(m), self._exe_nt(), self.cfg.get("hidhide"),
                             lambda ap: self._guardar_apunte({**ap, "mando": m}))
        if not self._vigilando:
            self._vigilando = True
            threading.Thread(target=self._vigilar, daemon=True).start()

    def _ajenas(self, m):
        """Las piezas de los demás mandos conectados: nunca se esconden por esconder el de la tarjeta m."""
        claves = set(self.cfg["mandos"].get(m, {}).get("claves", ()))
        a = self.aparatos.get(m)
        suyas = {x.upper() for x in a.piezas} if a else set()
        if a is None and not claves:                # tarjeta sin mando reconocido: no se sabe cuáles son de otros
            return set()
        return {x.upper() for o in self._todos if o is not a and o.clave not in claves for x in o.piezas} - suyas

    def _soltar_ajenos(self):
        """Se conectó otro mando igual al escondido, y al esconder «todas sus piezas» también estaba en la lista: se
        destapa. Solo se esconde el que juega."""
        ap = self.cfg.get("hidhide")
        if not ap:
            return
        ajenas = self._ajenas(ap.get("mando") or "d10")
        fuera = [x for x in ap["escondidos"] if x.upper() in ajenas]
        if fuera:
            hh = self._h()
            hh.poner_negra([x for x in hh.negra() if x not in fuera])
            self._guardar_apunte({**ap, "escondidos": [x for x in ap["escondidos"] if x not in fuera]})

    def _esconder_d10(self):
        self._esconder("d10")

    def _mostrar_d10(self):
        return self._mostrar()

    def _mostrar(self):
        """Deja de esconder el mando del apunte. Devuelve False si HidHide no respondió (otro programa lo tiene abierto: solo
        admite uno a la vez): entonces el apunte se queda, para volver a intentarlo (si no, quedaría escondido)."""
        import hidhide
        with self._cerrojo_hh:
            ap = self.cfg.get("hidhide")
            if not ap:
                return True
            try:
                hidhide.mostrar(self._h(), ap)
            except OSError:
                if self._hidhide_instalado():
                    self.aviso = AV_HH_OCUPADO
                    return False
                # HidHide desinstalado: ya no esconde nada
            self.cfg.pop("hidhide", None)
            self._guardar()
            return True

    def _reparar_hidhide(self):
        self._mostrar()

    # ---------- la puerta XboxGIP (solo cerrada mientras el Xbox tiene la Ranura con HidHide)
    def _puerta_cerrada(self):
        import xboxgip
        return xboxgip.cerrada()

    def _cerrar_puerta(self):
        """UN permiso. El apunte se guarda ANTES (si la app muere en medio, al abrir sabe que hay que abrirla)."""
        self.cfg["xboxgip"] = True
        self._guardar()
        if cerrar_puerta_admin() == 0:
            return True
        if self._puerta_cerrada() is not True:     # sin permiso o falló sin dejarla cerrada: nada que deshacer
            self.cfg.pop("xboxgip", None)
            self._guardar()
        return False

    def _abrir_puerta(self):
        """True si queda abierta (o no había que abrirla). Si no se pudo, aviso y el apunte se queda (reintentar)."""
        if not self.cfg.get("xboxgip"):
            return True
        if abrir_puerta_admin() == 0 or self._puerta_cerrada() is not True:
            self.cfg.pop("xboxgip", None)
            self._guardar()
            return True
        self.aviso = AV_XBOX_PUERTA
        return False

    def _reparar_puerta(self):
        """Al abrir la app: si quedó apuntada (cierre de golpe), se abre con permiso; si ya está abierta (hubo
        reinicio: Windows la devuelve de fábrica), solo se borra el apunte."""
        if not self.cfg.get("xboxgip"):
            return
        if self._puerta_cerrada() is True:
            self._trabajo("Devolviendo el Xbox…", self._abrir_puerta)
        else:
            self.cfg.pop("xboxgip", None)
            self._guardar()

    def _vigilar(self):
        """Con la Ranura puesta: cada segundo, esconde al momento cualquier instancia nueva del mando escondido."""
        reintentar = False
        try:
            while not self._cerrando:
                time.sleep(1)
                if self._mirando:                   # recién reconectado puede tener piezas nuevas
                    self.mirar_mandos()
                try:
                    with self._cerrojo_hh:
                        self._soltar_ajenos()
                except (OSError, RuntimeError):
                    pass                            # HidHide ocupado: otra vez dentro de 1 s
                with self._cerrojo_hh:
                    ap = self.cfg.get("hidhide")
                    if not ap:
                        return
                    m = ap.get("mando") or "d10"
                    if reintentar or any(i not in ap["escondidos"] for i in self._instancias(m)):
                        try:
                            self._esconder(m)
                            reintentar = False
                            # un juego abierto pudo ver el mando nuevo antes de esconderlo
                            self.aviso, self.ofrecer_reconectar = self._aviso_juego(m)
                        except (OSError, RuntimeError):
                            reintentar = True       # HidHide ocupado un momento: otra vez dentro de 1 s
        finally:
            self._vigilando = False

    def _aviso_juego(self, i):
        """(aviso, ¿ofrecer «Reconectar»?) por si un juego ya estaba abierto. Reconectar solo existe para el D10."""
        uno = self._cuantos_d10() <= 1              # con dos D10 se reiniciaría el puerto de cualquiera
        return (AV_JUEGO, True) if self.modelo(i) == "d10" and uno else (AV_JUEGO_XBOX, False)

    def _cuantos_d10(self):
        return len({a.clave for a in self._todos if a.modelo == "d10" and a.conexion == "cable"})

    def _pieza_principal(self, i):
        """El aparato en cuya pila debe estar HidHide para esconder este mando, o None si no está conectado."""
        if self._clasico(i):
            return self._mi00_presente() if self.modelo(i) == "d10" else self._xbox_usb_presente()
        a = self.aparatos.get(i)
        return next((p for p in a.piezas if p.startswith("HID\\")), a.piezas[0]) if a and a.piezas else None

    def _aplicar_hidhide(self, fuente):
        if not self._hidhide_instalado():           # lo primero: sin HidHide nada de lo demás sirve (→ Drivers)
            self.aviso = AV_HH_REINICIAR if self._hidhide_registrado() else AV_SIN_HIDHIDE
            return
        p = self.puentes.get(fuente)
        if p and p.estado == "sin_mando":
            self.aviso = self._no_encuentro(fuente)
            return
        if p and p.escondido.is_set() and self._escondido_de() == fuente:  # ya escondido (venía de teclado + ratón)
            if self.kbm.activo:
                self.kbm.desactivar()
            self.fuente, self._pausado, self.cfg["juega"] = fuente, False, fuente
            for pu in list(self.puentes.values()):
                if pu:
                    pu.pausa.clear() if pu is p else pu.pausa.set()
            return
        if not self._exe_valido():
            self.aviso = AV_DEV
            return
        mi = self._pieza_principal(fuente)
        if mi and not self._en_pila(mi):
            self.aviso = AV_PILA
            return
        if self.kbm.activo:
            self.kbm.desactivar()
        self.fuente = fuente
        self._trabajo("Aplicando…", lambda: self._esconder_y_encender(fuente))

    def _esconder_y_encender(self, m="d10"):
        otro = self._escondido_de()
        if otro and otro != m:                      # el otro mando estaba escondido: primero vuelve el otro
            self._quitar_hidhide()                  # (con el Xbox, abre la puerta: un permiso)
            if self.cfg.get("hidhide"):             # HidHide ocupado: el otro sigue escondido → no se sigue
                return
        try:
            self._esconder(m)
        except OSError as e:
            self._mostrar()
            self.aviso = f"No se pudo esconder el mando: {e}"[:160]
            return
        if self._con_puerta(m) and not self._cerrar_puerta():
            self._mostrar()                         # sin la puerta el navegador lo vería: no se aplica a medias
            self.cfg["juega"], self._pausado = None, False
            self._guardar()
            self.aviso, self.ofrecer_reconectar = AV_XBOX_PERMISO, False
            return
        self.cfg["juega"], self._pausado = m, False
        self._elegir_canal()                        # los traseros, los del que juega, desde ya
        self._guardar()
        p = self.puentes.get(m)
        if p:
            p.pausa.clear()
            p.escondido.set()
        self.aviso, self.ofrecer_reconectar = self._aviso_juego(m)

    @staticmethod
    def _esperar_a(cond, segundos=2.0):
        fin = time.time() + segundos
        while not cond() and time.time() < fin:
            time.sleep(0.05)

    def _quitar_hidhide(self):
        p = self.puentes.get(self._escondido_de() or "d10")
        if p:
            p.escondido.clear()                    # primero se va el mando virtual…
            self._esperar_a(lambda: p.estado not in ("activo", "pausado"))
        if not self._mostrar():                     # …y luego vuelve el real (nunca dos a la vez)
            if p:
                p.escondido.set()                  # HidHide ocupado: sigue escondido → vuelve el virtual
            return
        self.cfg["juega"], self._pausado, self.ofrecer_reconectar = None, False, False
        self._guardar()
        self._abrir_puerta()                        # si era el Xbox (o quedó cerrada de antes): un permiso

    def _d10_en_xinput(self):
        import xinput_d10
        if len([a for a in self._todos if a.modelo == "d10"]) > 1:
            return False                            # el encendido puede ser el otro D10: no se saca del juego a este
        return xinput_d10.ranura_de(xinput_d10.VIDPID_D10) is not None

    def _canal_dormido(self):
        """Canal del fabricante abierto pero sin datos hace más de 1,5 s, con el mando encendido (está en XInput)."""
        e = self.lector.estado
        return (e.conexion == "xinput"
                and time.monotonic() - max(getattr(e, "ultimo", 0.0), getattr(e, "abierto", 0.0)) >= 1.5
                and self._d10_en_xinput())

    def _mirar_canal(self):
        """El canal del fabricante (L3/R3/M1/M2 y, en modo normal, los botones) manda datos todo el rato. Si el
        receptor se enchufa con el mando ya encendido, se abre pero no manda nada hasta apagar y encender el mando:
        entonces aviso y, si estaba en modo virtual, vuelta a modo normal (si no, faltarían esos botones)."""
        e = self.lector.estado
        if e.conexion != "xinput" or not any(self.modelo(i) == "d10" for i in self.orden()):
            self._canal_avisado = False
            return
        if time.monotonic() - max(getattr(e, "ultimo", 0.0), getattr(e, "abierto", 0.0)) < 1.5:
            self._canal_avisado, self._t_canal = False, 0.0
            return
        if self._canal_avisado or self.ocupado or time.monotonic() - self._t_canal < 1:
            return
        self._t_canal = time.monotonic()
        if not self._d10_en_xinput():              # mando apagado: es normal que calle
            return
        self._canal_avisado = True
        if self.cfg.get("juega") and self.modelo(self.cfg["juega"]) == "d10":
            self.quitar_ranura()
        self.aviso = AV_CANAL                       # después: empezar a quitar borra los avisos

    def reconectar(self):
        """Reconecta el puerto del D10 (permiso de Windows): los juegos abiertos lo vuelven a abrir ya escondido.
        Solo el D10: con el Xbox escondido el ciclo del puerto colgó xboxgip."""
        if self.ocupado or self._cuantos_d10() > 1 or self._escondido_de() and self.modelo(self._escondido_de()) != "d10":
            return

        def hacer():
            res, log = reconectar_admin()
            if res == 0:
                self.aviso, self.ofrecer_reconectar = "", False
            elif res is None:
                self.aviso = "Cancelado: no se dio el permiso de Windows."
            else:
                self.aviso = f"No se pudo reconectar. {log}"[:160]
        self._trabajo("Reconectando…", hacer)

    def _a_kbm(self):
        for p in list(self.puentes.values()):         # el mando suelta su mando virtual (sigue escondido de los juegos)
            if p:
                p.pausa.set()
        fin = time.time() + 2
        while any(p and p.estado == "activo" for p in list(self.puentes.values())) and time.time() < fin:
            time.sleep(0.05)
        self.kbm.tipo = self._tipo_motor()
        self.kbm.cambiar(self._cfg_kbm())
        self.kbm.activar()
        self.fuente = "kbm"
        if not self.cfg.get("kbm_raton", {}).get("ruta"):
            self.aviso = "Teclado en la Ranura 1 (sin ratón elegido). F8 suelta todo."

    def _trabajo(self, texto, hacer):
        self.ocupado, self.aviso = texto, ""

        def hilo():
            try:
                hacer()
            except Exception as e:                # que la ventana no se quede «ocupada» para siempre
                import registro_errores
                registro_errores.apuntar(f"trabajo «{texto}»")
                self.aviso = f"Algo falló: {e}"[:160]
            finally:
                self.ocupado = ""
        threading.Thread(target=hilo, daemon=True).start()

    # ================================================================ interfaz
    def ui(self):
        return dict(self.cfg["ui"])

    def guardar_ui(self, escribir=True, **cambios):
        """Cambia lo que recuerda la interfaz. escribir=False: solo en memoria (se escribe en la próxima vez)."""
        self.cfg["ui"].update(cambios)
        if not escribir:
            return
        self._guardar()

    def _guardar(self):
        self._escribir()

    def cerrar(self):
        """Apaga todo. Al salir, los mandos vuelven a modo normal."""
        self._cerrando = True
        self.kbm.cerrar()
        for quien in list(self._mirones):
            self._soltar_miron(quien)
        self._parar_puentes()
        if self.cfg.get("hidhide"):                # HidHide: dejar de esconder, sin permiso de Windows
            self._mostrar()
            self.cfg["juega"] = None
            self._guardar()
        if self.cfg.get("xboxgip") and not self._abrir_puerta():      # el Xbox jugaba: abrir la puerta (permiso)
            import avisos
            avisos.ventanita("Control D10", AV_XBOX_PUERTA, self.cfg.get("ui", {}))
