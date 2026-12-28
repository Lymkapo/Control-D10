"""El «enchufe» de datos: todo lo que la interfaz pide o manda al mando pasa por aquí.

La interfaz solo conoce esta clase. Ahora se usa MandoDeMentira (simulación, no toca el mando ni config.json);
enchufe_real.EnchufeReal tiene los mismos métodos, conectado a los mandos de verdad.

Perfiles: la interfaz edita un BORRADOR del perfil activo (los cambios se aplican al momento al mando virtual) y
«Guardar» lo deja en el perfil; «descartar» vuelve a lo guardado.
"""
import copy
import ctypes
import ctypes.wintypes
import json
import math
import os
import random
import shutil
import threading
import time

import apartados
import aviso_conexion
import calibracion
import config_mandos
import perfil_seguro
import datos
import lista_mandos
import luz
import movimiento
import modelos

AV_AL_JUEGO = "«Al juego» se ha apagado: necesita «El juego ve: PS4»."
_CERROJO_ARCHIVO = threading.RLock()     # una sola escritura de los ajustes a la vez

AQUI = os.path.dirname(os.path.abspath(__file__))
AJUSTES = os.path.join(AQUI, "ajustes_simulacion.json")


class Enchufe:
    """Lo que la interfaz necesita. Todas las llamadas son rápidas (no bloquean la ventana)."""

    # --- estado en vivo (la interfaz lo lee varias veces por segundo)
    def estado(self):
        """dict: conexion («conectado» | «sin_mando» | «modo_normal»), ranura (bool: el PC ve el mando virtual),
        fuente («d10» | «kbm»), hz (paquetes/s del mando, 0 si no se lee), tipo («ps4» | «x360»),
        ocupado (texto mientras se cambia algo, o «»), aviso (último error para enseñar, o «»)."""
        raise NotImplementedError

    def entrada(self):
        """Lo que hace ahora el D10 (sin procesar): dict con botones (set de claves de datos.TODOS),
        lx, ly, rx, ry (-1..1, y hacia arriba), lt, rt (0..1) y origen («d10» | «demo» | «»)."""
        raise NotImplementedError

    # --- pantalla «Prueba»
    def salida_virtual(self):
        """Lo que sale ahora al mando virtual (con todos los cambios de la app), decodificado:
        dict como prueba_datos.decodificar, o None si no hay mando virtual."""
        return None

    def entrada_fisica(self):
        """El D10 tal cual, sin cambios de la app ni zona muerta extra: como entrada(), con M1/M2 y ejes a
        16 bits cuando se puede. Funciona también en modo normal. origen: «mi00», «xinput», «mi02», «demo» o «»."""
        return self.entrada()

    # --- perfiles
    def perfiles(self): raise NotImplementedError
    def perfil(self): raise NotImplementedError
    def elegir_perfil(self, nombre): raise NotImplementedError
    def nuevo_perfil(self): raise NotImplementedError

    # --- borrador del perfil activo
    def config(self):
        """El borrador del perfil activo (solo leer; para cambiar, poner())."""
        raise NotImplementedError

    def poner(self, ruta, valor):
        """Cambia un valor del borrador: ruta = («botones», «A», «turbo»)… Se aplica al momento."""
        raise NotImplementedError

    # ap = apartado («palancas», «botones»…, ver apartados.py); sin ap = todo el perfil
    def sin_guardar(self, ap=None): raise NotImplementedError
    def guardar(self, ap=None): raise NotImplementedError
    def descartar(self, ap=None): raise NotImplementedError

    def macros(self):
        """Nombres de las macros del perfil (las crea la sección Macros)."""
        return [m["nombre"] for m in self.config().get("macros", [])]

    # --- vibración
    def vibrar(self, izq, der, segundos):
        """Hace vibrar el mando (0..1 cada motor), para «Probar»."""
        raise NotImplementedError

    def vibracion(self):
        """(izq, der) 0..1: lo que pide el juego (o la prueba) ahora mismo."""
        raise NotImplementedError

    # --- teclado y ratón → mando
    def dispositivos(self):
        """dict: teclado (nombre), raton (nombre del ratón elegido), raton_hz."""
        raise NotImplementedError

    def elegir_raton(self, al_terminar):
        """Espera un clic del ratón que será el mando y llama a al_terminar(nombre)."""
        raise NotImplementedError

    def stick_raton(self):
        """(x, y) -1..1 del stick que hace el ratón elegido ahora (para la vista en vivo)."""
        raise NotImplementedError

    # --- qué mando ve el juego (se guarda al momento)
    def poner_tipo(self, tipo): raise NotImplementedError

    # --- ranura (mando virtual) ; fuente: «d10» o «kbm»
    def aplicar_ranura(self, fuente="d10"): raise NotImplementedError
    def quitar_ranura(self): raise NotImplementedError
    def reconectar(self): raise NotImplementedError     # D10: reconectar el puerto (pide permiso de Windows)

    # --- ajustes de la propia interfaz (tema, página abierta)
    def ui(self): raise NotImplementedError
    def guardar_ui(self, escribir=True, **cambios): raise NotImplementedError

    def cerrar(self): pass


# ------------------------------------------------------------------------------------------------ XInput (solo leer)
class _XGamepad(ctypes.Structure):
    _fields_ = [("wButtons", ctypes.c_ushort), ("bLeftTrigger", ctypes.c_ubyte), ("bRightTrigger", ctypes.c_ubyte),
                ("sThumbLX", ctypes.c_short), ("sThumbLY", ctypes.c_short), ("sThumbRX", ctypes.c_short),
                ("sThumbRY", ctypes.c_short)]


class _XState(ctypes.Structure):
    _fields_ = [("dwPacketNumber", ctypes.c_ulong), ("Gamepad", _XGamepad)]


_BITS = {0x0001: "Arriba", 0x0002: "Abajo", 0x0004: "Izq", 0x0008: "Der", 0x0010: "Start", 0x0020: "Back",
         0x0040: "L3", 0x0080: "R3", 0x0100: "LB", 0x0200: "RB", 0x0400: "Guide", 0x1000: "A", 0x2000: "B",
         0x4000: "X", 0x8000: "Y"}


class _LectorXInput:
    """Lee el primer mando XInput que haya (solo lectura: no cambia nada del mando)."""

    def __init__(self):
        try:
            dll = ctypes.windll.xinput1_4
            self.leer = dll[100]                     # XInputGetStateEx: también da el botón Home
        except (OSError, AttributeError):
            self.leer = None
        self.ranura = 0
        self.proximo_busco = 0

    def estado(self):
        if not self.leer:
            return None
        st = _XState()
        if self.leer(self.ranura, ctypes.byref(st)) == 0:
            return st.Gamepad
        if time.time() < self.proximo_busco:        # buscar en las otras ranuras como mucho 1 vez/s
            return None
        self.proximo_busco = time.time() + 1
        for i in range(4):
            if self.leer(i, ctypes.byref(st)) == 0:
                self.ranura = i
                return st.Gamepad
        return None


def _eje(v):
    return max(-1.0, min(1.0, v / 32767))


def leer_xinput_todas(leer):
    """[(ranura, gamepad)] de los mandos XInput enchufados (solo lectura)."""
    out = []
    if not leer:
        return out
    for i in range(4):
        st = _XState()
        if leer(i, ctypes.byref(st)) == 0:
            out.append((i, st.Gamepad))
    return out


def ejes_xinput(g):
    return _eje(g.sThumbLX), _eje(g.sThumbLY), _eje(g.sThumbRX), _eje(g.sThumbRY)


# ------------------------------------------------------------------------------------------------ perfiles por mando
def leer_config(ruta, defecto, vaciar=None):
    """Lee el archivo de ajustes (o el defecto si no hay) y lo pasa a la forma con varios mandos.
    → (cfg, cambiado: hay que escribirlo).
    vaciar: carpeta de copias. Con ella, una config de antes de la lista de mandos se copia ahí y la lista empieza vacía."""
    cfg = copy.deepcopy(defecto)
    if os.path.exists(ruta):
        try:
            with open(ruta, encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            pass
    vieja = cfg.get("formato") != 2
    cfg, cambiado = config_mandos.asegurar(cfg)
    if vaciar and vieja:
        if os.path.exists(ruta):
            os.makedirs(vaciar, exist_ok=True)
            shutil.copy2(ruta, os.path.join(vaciar, time.strftime("%Y-%m-%d_%H%M%S") + "_config_antes_lista.json"))
        cfg, cambiado = lista_mandos.empezar_vacia(cfg), True
    cfg.setdefault("ui", {"tema": "oscuro", "pagina": "botones"})
    return cfg, cambiado


class PerfilesPorMando:
    """Perfiles del mando de la pestaña (cada mando tiene los suyos) y teclado + ratón → mando, común.
    Usa self.cfg (forma de config_mandos), self.borrador y self._guardar(); self._aplicar() lleva el borrador al motor.
    En memoria, el perfil guardado activo lleva enganchado el kbm común (el mismo objeto que cfg["kbm"]), así las
    pantallas Teclado y Ratón siguen leyendo config()["kbm"]; al escribir el archivo se quita (para_guardar)."""

    def _aplicar(self):
        pass

    def _m(self):
        return self.cfg["pestana"]

    def _mando(self, m=None):
        m = m or self._m()
        return self.cfg["mandos"][m] if m else self._ninguno()

    def _ninguno(self):
        """Sin mandos en la lista: un perfil de mentira para que Teclado, Ratón y Ajustes funcionen igual. Solo se
        guarda el tipo de mando virtual."""
        if not hasattr(self, "_nada"):
            p = config_mandos._limpio(datos.perfil_defecto(self.cfg["ui"].get("tipo_sin_mandos", "x360"), "generico"), "generico")
            self._nada = {"modelo": "generico", "nombre": "", "perfil": "Normal", "perfiles": {"Normal": p}, "calibracion": {}}
        return self._nada

    def _guardado(self):
        d = self._mando()
        p = d["perfiles"][d["perfil"]]
        p["kbm"] = self.cfg["kbm"]
        return p

    def _cargar_borrador(self):
        self.borrador = copy.deepcopy(self._guardado())
        self._extra_ap().clear()

    def _extra_ap(self):
        if not hasattr(self, "_extra"):
            self._extra = {}
        return self._extra

    def _escribir(self):
        """Escribe los ajustes. Varios hilos pueden pedirlo a la vez (ventana, trabajos, vigilante de HidHide):
        de uno en uno, y con un par de reintentos si Windows tiene el archivo un momento ocupado."""
        with _CERROJO_ARCHIVO:
            for intento in range(4):
                try:
                    datos = json.dumps(config_mandos.para_guardar(self.cfg), ensure_ascii=False, indent=1)
                    tmp = self.ruta + ".tmp"
                    with open(tmp, "w", encoding="utf-8") as f:
                        f.write(datos)
                    os.replace(tmp, self.ruta)
                    return
                except (RuntimeError, PermissionError):      # dict cambiando en otro hilo / archivo ocupado
                    if intento == 3:
                        raise
                    time.sleep(0.05)

    # --- la lista: cada tarjeta es un mando físico con su id (lista_mandos)
    def orden(self):
        return list(self.cfg["orden"])

    def modelo(self, i=None):
        """Modelo de la tarjeta i (o de la abierta): la clave de catalogo.FICHAS."""
        i = i or self._m()
        return config_mandos.modelo(self.cfg, i) if i in self.cfg["mandos"] else "generico"

    def nombre_de(self, i):
        """El nombre que se enseña de ese mando: el que eligió el usuario o el de fábrica."""
        d = self.cfg["mandos"].get(i)
        return (d.get("nombre") if d else "") or modelos.nombre(self.modelo(i))

    def de_fabrica(self, i):
        return self.cfg["mandos"][i].get("de_fabrica") or modelos.nombre(self.modelo(i))

    def renombrar(self, i, texto):
        lista_mandos.renombrar(self.cfg, i, texto)
        self._guardar()

    # --- giroscopio, batería y conexión de cada mando
    def _mov_propio(self):
        """El giroscopio del mando abierto cuando no juega: solo para enseñarlo y para «Recalibrar»."""
        i, ex = self._m(), self.extras()
        if getattr(self, "_mov_de", None) != i:
            self._mov_de, self._mov, self._mov_t = i, movimiento.Movimiento(), 0.0
        dt = ex.t - self._mov_t if self._mov_t and ex.t > self._mov_t else 0.0
        self._mov_t = ex.t
        c = self.borrador.get("movimiento") or {}
        self._mov.paso(ex, (0.0, 0.0, 0.0, 0.0), {**c, "cuando": "siempre", "flick": {}}, dt)
        return self._mov

    def movimiento(self):
        """movimiento.Movimiento del mando abierto (desvío, ángulo, eje del volante…)."""
        return self._mov_propio()

    def girar_vuelta(self, px):
        """«Medir una vuelta»: en 3 s mueve el ratón `px` píxeles a la derecha en 1 s, para mirar cuánto gira el juego."""
        def hilo():
            import motor
            time.sleep(3)
            dado, t0 = 0, time.perf_counter()
            while dado < px:
                n = min(px, int(px * (time.perf_counter() - t0)))
                if n > dado:
                    motor._raton(n - dado, 0)
                    dado = n
                time.sleep(0.004)
        threading.Thread(target=hilo, daemon=True).start()

    def horas_bateria(self, i):
        """Horas que quedan, o None si aún no se ha visto bajar."""
        d = self.__dict__.setdefault("_duraciones", {}).setdefault(i, luz.Duracion())
        return d.horas(self.bateria(i), time.monotonic())

    def via(self, i):
        """«cable», «bluetooth» o «receptor» (como está conectado, o la última vez)."""
        return list((self.cfg["mandos"].get(i) or {}).get("vias", {}).values() or ["cable"])[-1]

    # --- mandos genéricos: qué es cada botón (lo dice el usuario con el asistente)
    def mapa(self, i=None):
        i = i or self._m()
        return self.cfg["mandos"][i].get("mapa") if i in self.cfg["mandos"] else None

    def poner_mapa(self, i, mapa):
        if i in self.cfg["mandos"] and self.cfg["mandos"][i].get("mapa") != mapa:
            self.cfg["mandos"][i]["mapa"] = mapa
            self._guardar()

    # --- Switch Pro: qué recibe el juego con A, B, X e Y
    def letras(self, i=None):
        i = i or self._m()
        return self.cfg["mandos"][i].get("letras", "sitio") if i and self.modelo(i) == "switchpro" else "sitio"

    def poner_letras(self, valor):
        self.cfg["mandos"][self._m()]["letras"] = valor
        self._trans = None
        self._aplicar()
        self._guardar()

    def _cambio_lista(self):
        """La lista cambió (mando añadido o quitado): la pestaña abierta puede ser otra."""
        self._cargar_borrador()
        self._aplicar()
        self._guardar()

    # --- pestañas (qué mando se configura)
    def pestana(self):
        """id de la tarjeta abierta, o None si no hay mandos."""
        return self._m()

    def elegir_pestana(self, m):
        if m in self.cfg["mandos"] and m != self._m():
            self.cfg["pestana"] = m
            self._cargar_borrador()
            self._aplicar()
            self._guardar()

    # --- perfiles del mando de la pestaña
    def perfiles(self):
        return list(self._mando()["perfiles"])

    def perfil(self):
        return self._mando()["perfil"]

    def elegir_perfil(self, nombre):
        if nombre in self._mando()["perfiles"]:
            self._mando()["perfil"] = nombre
            self._cargar_borrador()
            self._aplicar()
            self._guardar()

    def nuevo_perfil(self):
        ps = self._mando()["perfiles"]
        n = 2
        while f"Perfil {n}" in ps:
            n += 1
        nombre = f"Perfil {n}"
        ps[nombre] = copy.deepcopy(self._guardado())
        ps[nombre].pop("kbm", None)
        for pal in ps[nombre].get("palancas", {}).values():
            pal["filtros"] = False          # «Filtros del stick» no se contagia: cada perfil lo enciende aparte
        ps[nombre]["juego"] = None          # el perfil automático es de un solo perfil
        self.elegir_perfil(nombre)
        return nombre

    def borrar_perfil(self, nombre):
        """Quita un perfil creado por el usuario. «Normal» (el de por defecto) nunca se borra.
        Si era el activo, se pasa a «Normal» (lo que tuviera sin guardar se pierde con él). Devuelve True si lo quitó."""
        ps = self._mando()["perfiles"]
        if nombre == "Normal" or nombre not in ps or len(ps) <= 1:
            return False
        era_activo = self._mando()["perfil"] == nombre
        del ps[nombre]
        if era_activo:
            self._mando()["perfil"] = "Normal" if "Normal" in ps else next(iter(ps))
            self._cargar_borrador()
            self._aplicar()
        self._guardar()
        return True

    # --- borrador
    def config(self):
        return self.borrador

    def poner(self, ruta, valor):
        d = self.borrador
        for k in ruta[:-1]:
            d = d[k]
        d[ruta[-1]] = copy.deepcopy(valor)
        apartados.apuntar(self._extra_ap(), getattr(self, "apartado", None), ruta)
        self._aplicar()

    # Guardar / Restablecer van por apartado (ap = «palancas», «botones»…; ver apartados.py). Sin ap = todo el perfil
    # (lo usa la ventana al cambiar de perfil, de pestaña o al cerrar).
    def sin_guardar(self, ap=None):
        guardado = self._guardado()
        if ap is None:
            return self.borrador != guardado
        return apartados.distinto(self.borrador, guardado, ap, self._extra_ap())

    def guardar(self, ap=None):
        if ap is None:
            nuevo = copy.deepcopy(self.borrador)
            k = nuevo.pop("kbm", None)
            if k is not None:                     # el kbm común se cambia en su sitio (lo comparten todos)
                self.cfg["kbm"].clear()
                self.cfg["kbm"].update(k)
            d = self._mando()
            d["perfiles"][d["perfil"]] = nuevo
            self._extra_ap().clear()
        else:
            apartados.copiar(self.borrador, self._guardado(), ap, self._extra_ap())
        self._guardar()

    def retocar_y_guardar(self, f):
        """Aplica f(perfil) al borrador Y al perfil guardado, y escribe al momento. Solo cambia lo que toque f: el
        resto de cambios sin guardar siguen sin guardar (lo usa «Borrar medición»)."""
        f(self.borrador)
        f(self._guardado())
        self._guardar()
        self._aplicar()

    def descartar(self, ap=None):
        if ap is None:
            self._cargar_borrador()
        else:
            apartados.copiar(self._guardado(), self.borrador, ap, self._extra_ap())
        self._aplicar()

    def poner_tipo(self, tipo):
        self.borrador["tipo"] = tipo
        self._guardado()["tipo"] = tipo
        if tipo != "ps4":                        # «Al juego» solo existe con el PS4 virtual (y al volver no se enciende solo)
            for k, otro in (("movimiento", "apagado"), ("tactil", "clic")):
                if (self.borrador.get(k) or {}).get("modo") == "juego":
                    self.borrador[k]["modo"] = self._guardado()[k]["modo"] = otro
                    self.aviso = AV_AL_JUEGO
        if not self._m():
            self.cfg["ui"]["tipo_sin_mandos"] = tipo
        self._aplicar()
        self._guardar()

    # --- cambiar de perfil con el mando (de cada mando, no de cada perfil; se guarda al momento)
    def cambio_perfil(self, m=None):
        cp = {**datos.cambio_perfil_defecto(), **(self._mando(m).get("cambio_perfil") or {})}
        validos = datos.BOTONES_CAMBIO[self.modelo(m)]
        if cp["boton"] not in validos:          # p. ej. Compartir del Xbox, guardado antes de quitarlo
            cp["boton"] = validos[0]
        if not datos.CAMBIO_PERFIL_DISPONIBLE:  # desactivada: siempre apagada (aunque se guardara encendida)
            cp["activo"] = False
        return cp

    def poner_cambio_perfil(self, **cambios):
        """Cambia «Cambiar de perfil con el mando» del mando de la pestaña."""
        d = self._mando()
        d["cambio_perfil"] = {**self.cambio_perfil(), **cambios}
        self._guardar()
        self._aplicar_cambio()

    def _aplicar_cambio(self):
        """Lleva la configuración de «Cambiar de perfil con el mando» a los puentes (el enchufe de verdad)."""

    # --- calibración + drift (de cada mando, no de cada perfil; se guarda al momento) → calibracion.py
    def calibracion(self, m=None):
        """Calibración guardada del mando m (dict; vacío = sin calibrar)."""
        return self._mando(m).get("calibracion") or {}

    def guardar_calibracion(self, pieza, cal, m=None):
        """Guarda la calibración de una pieza ("izq", "der", "lt", "rt"). cal=None la quita."""
        calibracion.guardar(self._mando(m), pieza, cal)
        self._guardar()
        self._aplicar_calibracion()

    def borrar_calibraciones(self, piezas, m=None):
        """«Borrar calibraciones»: quita las de esas piezas del mando m. → cuántas se borraron."""
        n = calibracion.borrar(self._mando(m), piezas)
        if n:
            self._guardar()
            self._aplicar_calibracion()
        return n

    def poner_drift(self, pieza, si, m=None):
        """«Corregir drift» sí/no de una palanca ya calibrada."""
        if calibracion.poner_drift(self._mando(m), pieza, si):
            self._guardar()
            self._aplicar_calibracion()

    def _aplicar_calibracion(self):
        """Lleva la calibración de cada mando a su puente (el enchufe de verdad)."""

    def pedidos_perfil(self):
        """[(mando, -1 / +1)] que pidió el mando desde la última vez (perfil anterior / siguiente)."""
        return []

    def perfil_vecino(self, m, paso):
        """Nombre del perfil anterior (paso -1) o siguiente (+1) del mando m, en el orden de la lista (da la vuelta)."""
        d = self._mando(m)
        nombres = list(d["perfiles"])
        i = nombres.index(d["perfil"]) if d["perfil"] in nombres else 0
        return nombres[(i + paso) % len(nombres)]

    def poner_perfil_de(self, m, nombre):
        """Elige el perfil de un mando aunque no sea el de la pestaña."""
        if m == self._m():
            return self.elegir_perfil(nombre)
        d = self._mando(m)
        if nombre in d["perfiles"] and d["perfil"] != nombre:
            d["perfil"] = nombre
            self._guardar()
            self._aplicar_otro(m)

    def _aplicar_otro(self, m):
        """El perfil activo del mando m (que no es la pestaña) va a su puente."""

    def pulso_perfil(self, m):
        """Vibración corta al cambiar de perfil con el mando."""
        self.vibrar(0.6, 0.6, 0.15)

    # --- perfil automático por juego (se guarda al momento, como el tipo de mando)
    def poner_juego(self, nombre, juego):
        """juego = {"exe": "Halo.exe", "nombre": "Halo Infinite"} o None. Un mismo juego solo abre un perfil: si otro
        perfil de este mando lo tenía, se le quita."""
        ps = self._mando()["perfiles"]
        if nombre not in ps or nombre == "Normal":
            return False
        if juego:
            exe = juego["exe"].lower()
            for n, p in ps.items():
                if n != nombre and (p.get("juego") or {}).get("exe", "").lower() == exe:
                    p["juego"] = None
        ps[nombre]["juego"] = copy.deepcopy(juego)
        if nombre == self.perfil():
            self.borrador["juego"] = copy.deepcopy(juego)
        self._guardar()
        return True

    def juegos(self, m=None):
        """{perfil: juego} de los perfiles de ese mando (o del abierto) que se abren solos con un juego."""
        return {n: p["juego"] for n, p in self._mando(m)["perfiles"].items() if p.get("juego")}

    # --- copiar entre mandos, exportar e importar (Ajustes)
    def copiar_perfil(self, de, nombre, a, nombre_nuevo):
        n = config_mandos.copiar(self.cfg, de, nombre, a, nombre_nuevo)
        self._guardar()
        return n

    def exportar_perfil(self, mando, nombre, ruta):
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(config_mandos.exportar(self.cfg, mando, nombre), f, ensure_ascii=False, indent=1)

    def importar_perfil(self, mando, ruta):
        try:
            with open(ruta, encoding="utf-8") as f:
                texto = f.read(perfil_seguro.MAX_ARCHIVO + 1)
            dic = json.loads(texto) if len(texto) <= perfil_seguro.MAX_ARCHIVO else None
        except (OSError, ValueError, RecursionError):
            raise ValueError(config_mandos.NO_VALE)
        n = config_mandos.importar(self.cfg, mando, dic)
        self._guardar()
        return n


# ------------------------------------------------------------------------------------------------ simulación
class MandoDeMentira(PerfilesPorMando, Enchufe):
    """Simulación: responde como el mando real pero sin tocar nada. Guarda en ajustes_simulacion.json.
    Los mandos de mentira que se pidan (de fábrica, D10 y Xbox), cada uno con su conexión; la Ranura 1 la tiene uno
    solo (o teclado + ratón).
    Botones y palancas: si hay un mando XInput enchufado se lee tal cual (solo lectura); si no, las palancas se
    mueven solas (demostración)."""

    HZ = {"d10": 937, "xbox": 125, "ds4": 250, "dualsense": 250, "edge": 1000, "switchpro": 66}

    reconexiones = 0                 # veces que se pulsó «Reconectar» (para las pruebas)
    pedidos_sim = None               # pruebas: [(mando, ±1)] como si el mando pidiera cambiar de perfil
    pulsos = 0                       # pruebas: vibraciones cortas al cambiar de perfil

    def pedidos_perfil(self):
        p, self.pedidos_sim = list(self.pedidos_sim or []), []
        return p

    def pulso_perfil(self, m):
        self.pulsos += 1
        super().pulso_perfil(m)
    ofrecer_reconectar = False

    def reconectar(self):
        self.reconexiones += 1
        self.ofrecer_reconectar = False

    def __init__(self, ruta=AJUSTES, leer_xinput=True, mandos=None):
        """mandos: lista de modelos («ds4», «edge»…): la lista de tarjetas es esa. None: D10 y Xbox."""
        self.ruta = ruta
        defecto = {"perfil": "Normal", "perfiles": {"Normal": datos.perfil_defecto(),
                                                    "Shooter": datos.perfil_defecto("ps4")},
                   "ui": {"tema": "oscuro", "pagina": "botones"}}
        self.cfg, cambiado = leer_config(ruta, defecto)
        if mandos is not None:
            self._solo_estos(mandos)
        self._cargar_borrador()
        # al abrir, como la app de verdad: todos los mandos en modo normal y nadie en la Ranura 1
        self.conex = {m: "modo_normal" for m in self.orden()}
        self.colgado = {m: False for m in self.orden()}    # enchufado pero sin responder (prueba del aviso)
        self.sim_baterias = {}               # pruebas: {id: (%, cargando)}
        self.sim_desconocidos = set()        # pruebas: mandos que mandan datos que no se entienden
        self.sim_extras = None               # pruebas: mandos.extras.Extras fijos
        self.sim_nuevos = []                 # pruebas: aparatos conectados que no están en la lista
        self.sim_dudas = []                  # pruebas: [(id, [aparatos])] para «¿Cuál es tu mando?»
        self.sim_pulsando = set()            # pruebas: claves de los nuevos con un botón pulsado
        self.vigia = aviso_conexion.Vigia(registro=None, buscar_1010=lambda s: [], de_fondo=False)
        self.con_ranura = None                   # el que tiene la Ranura 1, aunque esté en pausa
        self.kbm_on = False
        self.pausado = False                 # ese mando, en pausa (la Ranura la soltó teclado + ratón)
        self._fuente_libre = None            # «kbm» tras quitar teclado + ratón
        self.ocupado = ""
        self.aviso = ""
        self.forzar = None                  # pruebas: dict de entrada fija
        self._x = _LectorXInput() if leer_xinput else None
        self._cerrojo = threading.Lock()
        if cambiado and os.path.exists(ruta):
            self._guardar()

    def _solo_estos(self, mandos):
        """La lista de mandos de la simulación = estos modelos (el que ya estaba guardado conserva sus perfiles)."""
        antes, vistos = self.cfg["mandos"], {}
        self.cfg = lista_mandos.empezar_vacia(self.cfg)
        for m in mandos:
            vistos[m] = vistos.get(m, 0) + 1
            i = m if vistos[m] == 1 else f"{m}_{vistos[m]}"
            self.cfg["mandos"][i] = antes.get(i) or lista_mandos.tarjeta(m, lista_mandos._libre(self.cfg, modelos.nombre(m)))
            self.cfg["orden"].append(i)
        self.cfg["pestana"] = self.cfg["orden"][0] if mandos else None

    # --- la lista (como en el enchufe de verdad)
    def nuevos(self):
        return list(self.sim_nuevos)

    def dudas(self):
        return list(self.sim_dudas)

    def buscar_ya(self):
        pass

    def pulsando(self, clave):
        return clave in self.sim_pulsando

    def anadir_mando(self, clave):
        a = next(a for a in self.sim_nuevos if a.clave == clave)
        self.sim_nuevos.remove(a)
        i = lista_mandos.anadir(self.cfg, a)
        self.conex[i], self.colgado[i] = "modo_normal", False
        self._cambio_lista()
        return i

    def es_este(self, i, clave):
        for _, l in self.sim_dudas:
            for a in l:
                if a.clave == clave:
                    lista_mandos.es_este(self.cfg, i, a)
                    self.conex[i] = "modo_normal"
        self.sim_dudas = [d for d in self.sim_dudas if d[0] != i]
        self._guardar()

    def quitar_mando(self, i):
        def hacer():
            if self.con_ranura == i:
                self._todo_normal()
            lista_mandos.quitar(self.cfg, i)
            self.conex.pop(i, None)
            self.colgado.pop(i, None)
            self._cambio_lista()
        if self.con_ranura == i:
            self._en_un_rato("Quitando…", 0.3, hacer)
        else:
            hacer()

    def bateria(self, i):
        return self.sim_baterias.get(i)

    sim_crudo = None                         # pruebas: (declarado, crudo) del mando genérico abierto

    def crudo(self):
        """(lo que declara, lo que da ahora) el mando genérico abierto: para el asistente. (None, None) si no está."""
        return self.sim_crudo or (None, None)

    def extras(self):
        """Lo que da ahora el mando abierto y no cabe en entrada_fisica(): giro, dedos…"""
        import mandos.extras
        return self.sim_extras or mandos.extras.Extras()

    # --- compatibilidad con las pruebas de siempre (e.conexion / e.ranura / e.fuente del mando de la pestaña)
    @property
    def conexion(self):
        return self.conex.get(self._m(), "sin_mando")

    @conexion.setter
    def conexion(self, v):
        self.conex[self._m()] = v
        if v != "conectado" and self.con_ranura == self._m():
            self.con_ranura = None

    @property
    def ranura(self):
        return self.kbm_on or self._juega() is not None

    @ranura.setter
    def ranura(self, v):
        if v:
            if not self.kbm_on and self._juega() is None:
                self.con_ranura, self.pausado = self._m(), False
                self.conex[self._m()] = "conectado"
        else:
            if self.con_ranura:
                self.conex[self.con_ranura] = "modo_normal"
            self.con_ranura, self.kbm_on, self.pausado = None, False, False

    @property
    def fuente(self):
        return "kbm" if self.kbm_on else self._juega() or self._fuente_libre or self._m()

    @fuente.setter
    def fuente(self, v):
        self.kbm_on = v == "kbm"
        if v != "kbm":
            self._fuente_libre = None

    def _juega(self):
        return self.con_ranura if self.con_ranura and not self.kbm_on and not self.pausado else None

    # ----------------------------------------------------------------- estado
    def mandos(self):
        with self._cerrojo:
            j = self._juega()
            return [{"id": m, "modelo": self.modelo(m), "nombre": self.nombre_de(m), "conexion": self.conex[m],
                     "hz": self._hz(m) + random.randint(-4, 3) if m == j and self.conex[m] == "conectado" and not self.colgado[m] else 0,
                     "en_juego": m == j, "bateria": self.bateria(m),
                     "desconocido": m in self.sim_desconocidos} for m in self.orden()]

    def _hz(self, m):
        return self.HZ.get(self.modelo(m), 125)

    def estado(self):
        with self._cerrojo:
            j = self._juega()
            leyendo = j is not None and self.conex[j] == "conectado" and not self.colgado[j]
            for m in self.orden():
                self.vigia.mirar(m, self.nombre_de(m), j == m, self.conex[m] == "conectado" and not self.colgado[m],
                                 lambda m=m: self.conex[m] != "sin_mando")
            return {"conexion": self.conexion, "ranura": self.kbm_on or j is not None,
                    "perdidas": self.vigia.perdidas(),
                    "fuente": "kbm" if self.kbm_on else j or self._fuente_libre or self._m(),
                    "hz": self._hz(j) + random.randint(-6, 4) if leyendo else 0,
                    "tipo": self.borrador.get("tipo", "x360"), "juega": j, "mando": self._m(), "modelo": self.modelo(),
                    "ocupado": self.ocupado, "aviso": self.aviso}

    def _leyendo(self):
        """¿Se lee el mando de la pestaña? (es el que juega y está conectado)"""
        return self._m() is not None and self._juega() == self._m() and self.conexion == "conectado"

    def entrada(self):
        vacio = {"botones": set(), "lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "lt": 0.0, "rt": 0.0, "origen": ""}
        if not self._leyendo():
            return vacio
        if self.forzar is not None:
            return dict(vacio, **self.forzar, origen="demo")
        g = self._x.estado() if self._x else None
        if g is not None:
            b = {n for bit, n in _BITS.items() if g.wButtons & bit}
            lt, rt = g.bLeftTrigger / 255, g.bRightTrigger / 255
            if lt > 0.12:
                b.add("LT")
            if rt > 0.12:
                b.add("RT")
            return {"botones": b, "lx": _eje(g.sThumbLX), "ly": _eje(g.sThumbLY), "rx": _eje(g.sThumbRX),
                    "ry": _eje(g.sThumbRY), "lt": lt, "rt": rt, "origen": "d10"}
        t = time.time()
        r = 0.55 + 0.4 * math.sin(t * 0.7)
        return dict(vacio, lx=r * math.cos(t * 1.6), ly=r * math.sin(t * 1.6), rx=0.8 * math.sin(t * 0.9),
                    ry=0.3 * math.sin(t * 2.1), origen="demo")

    # ----------------------------------------------------------------- pantalla «Prueba»
    def entrada_fisica(self):
        vacio = {"botones": set(), "lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "lt": 0.0, "rt": 0.0, "origen": ""}
        if self.conexion == "sin_mando":
            return vacio
        if self.forzar is not None:
            return dict(vacio, **self.forzar, origen="demo")
        g = self._x.estado() if self._x else None
        if g is not None:
            b = {n for bit, n in _BITS.items() if g.wButtons & bit}
            lx, ly, rx, ry = ejes_xinput(g)
            return {"botones": b, "lx": lx, "ly": ly, "rx": rx, "ry": ry, "lt": g.bLeftTrigger / 255,
                    "rt": g.bRightTrigger / 255, "origen": "xinput"}
        t = time.time()
        r = 0.55 + 0.4 * math.sin(t * 0.7)
        return dict(vacio, lx=r * math.cos(t * 1.6), ly=r * math.sin(t * 1.6), rx=0.8 * math.sin(t * 0.9),
                    ry=0.3 * math.sin(t * 2.1), origen="demo")

    def salida_virtual(self):
        """Simulación: la entrada pasa por el mismo transformador que usa el puente de verdad."""
        if not self.ranura or (self._juega() and self.conex[self._juega()] != "conectado"):
            return None
        if self._juega() and self._juega() != self._m():      # juega otro mando: lo suyo no se enseña aquí
            return None
        import motor_perfil
        import prueba_datos
        ahora = time.perf_counter()
        tr = getattr(self, "_trans", None)
        if tr is None or tr.modelo != self.modelo():
            tr = self._trans = motor_perfil.Transformador(self.borrador, self.modelo(), self.letras())
            self._t_trans = ahora
        elif ahora - self._t_trans > 0.25:             # el perfil pudo cambiar en la interfaz
            tr.cambiar(self.borrador)
            self._t_trans = ahora
        if self.kbm_on or self._juega() != self._m():
            return prueba_datos.decodificar(prueba_datos.codificar(set(), 0, 0, 0, 0, 0, 0))
        e = self.entrada()
        if tr.identidad:
            r = prueba_datos.codificar(e["botones"], e["lt"], e["rt"], e["lx"], e["ly"], e["rx"], e["ry"])
        else:
            s = tr.procesar(set(e["botones"]), e["lx"], e["ly"], e["rx"], e["ry"], e["lt"], e["rt"], ahora)
            r = prueba_datos.codificar(s.botones, s.lt, s.rt, s.lx, s.ly, s.rx, s.ry)
        return prueba_datos.decodificar(r)

    # ----------------------------------------------------------------- vibración (simulada)
    def vibrar(self, izq, der, segundos):
        self._vib = (izq, der, time.time() + segundos)

    def vibracion(self):
        izq, der, hasta = getattr(self, "_vib", (0, 0, 0))
        if time.time() < hasta:
            return izq, der
        return 0.0, 0.0

    # ----------------------------------------------------------------- teclado y ratón (simulado)
    def dispositivos(self):
        return {"teclado": "Teclado del PC", "raton": getattr(self, "_raton", "Ratón USB"), "raton_hz": 1000}

    def elegir_raton(self, al_terminar):
        def hilo():
            time.sleep(1.2)
            self._raton = "Ratón gaming (simulado)"
            al_terminar(self._raton)
        threading.Thread(target=hilo, daemon=True).start()

    def stick_raton(self):
        """Simulación: el movimiento del cursor de Windows hace de ratón elegido (sin bloquear nada)."""
        pt = ctypes.wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        ahora = time.perf_counter()
        x0, y0, t0, sx, sy = getattr(self, "_cursor", (pt.x, pt.y, ahora, 0.0, 0.0))
        dt = max(1e-3, ahora - t0)
        k = self.borrador["kbm"]
        vmax = 4000 / max(1, k.get("sens", 5))
        vx, vy = (pt.x - x0) / dt / vmax, -(pt.y - y0) / dt / vmax
        tau = max(0.002, k.get("vuelta", 30) / 1000)
        a = 1 - math.exp(-dt / tau)
        sx, sy = sx + (max(-1, min(1, vx)) - sx) * a, sy + (max(-1, min(1, vy)) - sy) * a
        anti = k.get("anti", 7) / 100
        r = math.hypot(sx, sy)
        out = (0.0, 0.0) if r < 0.01 else (sx / r * min(1, anti + (1 - anti) * r), sy / r * min(1, anti + (1 - anti) * r))
        self._cursor = (pt.x, pt.y, ahora, sx, sy)
        return out

    # ----------------------------------------------------------------- ranura
    def aplicar_ranura(self, fuente="d10"):
        if fuente == "kbm":
            self._en_un_rato("Pasando…", 0.15, self._a_kbm)
            return
        if self.conex.get(fuente, "sin_mando") == "sin_mando":
            self.aviso = f"No encuentro «{self.nombre_de(fuente)}» conectado." if fuente else "Añade un mando a la lista."
            return
        if self.con_ranura == fuente and self.conex[fuente] == "conectado":      # ya lo tiene: sin permiso
            self._en_un_rato("Aplicando…", 0.15, lambda: self._poner(kbm_on=False, pausado=False))
            return
        self._en_un_rato("Aplicando…", 0.6, lambda: self._pasar_a(fuente))

    def _a_kbm(self):
        self.kbm_on, self._fuente_libre = True, None

    def _pasar_a(self, m):
        """Primero vuelve a normal el que la tenía, luego entra el nuevo."""
        if self.con_ranura and self.con_ranura != m:
            self.conex[self.con_ranura] = "modo_normal"
        self.con_ranura, self.kbm_on, self.pausado, self._fuente_libre = m, False, False, None
        self.conex[m] = "conectado"

    def quitar_ranura(self):
        if self.kbm_on:
            self._en_un_rato("Quitando…", 0.15, lambda: self._poner(kbm_on=False, pausado=self.con_ranura is not None,
                                                                     _fuente_libre="kbm"))
            return
        self._en_un_rato("Quitando…", 0.7, self._todo_normal)

    def _todo_normal(self):
        if self.con_ranura:
            self.conex[self.con_ranura] = "modo_normal"
        self.con_ranura, self.pausado = None, False

    def _poner(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

    def _en_un_rato(self, texto, segundos, hacer):
        if self.ocupado:
            return
        self.ocupado, self.aviso = texto, ""

        def hilo():
            time.sleep(segundos)
            with self._cerrojo:
                hacer()
                self.ocupado = ""
        threading.Thread(target=hilo, daemon=True).start()

    def eventos_conexion(self):
        return self.vigia.sacar_eventos()

    # ----------------------------------------------------------------- solo simulación (teclas de prueba)
    def simular_cuelgue(self):
        """Mayús+F9: el mando de la pestaña sigue enchufado pero deja de responder (o vuelve a responder)."""
        with self._cerrojo:
            m = self._m()
            if m is None:
                return
            self.colgado[m] = not self.colgado[m]

    def simular_desconexion(self):
        """F9 en la ventana: enchufa / desenchufa el mando de mentira de la pestaña."""
        with self._cerrojo:
            m = self._m()
            if m is None:
                return
            if self.conex[m] == "sin_mando":
                self.conex[m] = "conectado" if self.con_ranura == m else "modo_normal"
            else:
                self.conex[m] = "sin_mando"      # si jugaba, sigue «en juego» y vuelve solo al enchufarlo

    # ----------------------------------------------------------------- ajustes de la interfaz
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
