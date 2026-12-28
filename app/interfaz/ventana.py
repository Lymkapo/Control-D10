"""Interfaz nueva de Control D10 (estilo GameSir) — fases 1 (base) y 2 (Botones y Palancas).

    pythonw ventana.py                          # abrir (simulación: mando de mentira, no toca nada)
    pythonw ventana.py --real                   # abrir con el mando de verdad
    python ventana.py --captura salida.png [--pagina palancas] [--tema claro] [--estado activo|normal|sin_mando|kbm]

Ventana, barra superior, menú lateral con navegación, perfiles, tema y el dibujo del D10 sacado de la caché.
Botones y Palancas ya funcionan; el resto de pantallas llega en la fase 3. Teclas de prueba: F9 = enchufar/desenchufar el D10 de mentira.
"""
import ctypes
import os
import sys
import threading
import time
import tkinter as tk

import carga

if __name__ == "__main__":          # la tarjeta de carga sale ya, antes de cargar PIL y todas las pantallas
    carga.empezar(sys.argv[1:])

from PIL import ImageTk  # noqa: E402

import avisos
from avisos import _corto as corto
import aviso_pantalla
import dialogos
import idioma
import juegos
import mando_cache
import menu_largo
import modelos
import tema
import zoom
from enchufe import MandoDeMentira
import drivers
import pag_ajustes
from pag_ajustes import PaginaAjustes
from pag_calibracion import PaginaCalibracion
from pag_asistente import PaginaAsistente
from pag_botones import PaginaBotones
import pag_drivers
from pag_drivers import PaginaDrivers
from pag_como_teclado import PaginaComoTeclado
from pag_gatillos import PaginaGatillos
from pag_macros import PaginaMacros
from pag_palancas import PaginaPalancas
from pag_prueba import PaginaPrueba
from pag_raton import PaginaRaton
from pag_shift import PaginaShift
from pag_teclado import PaginaTeclado
from pag_movimiento import PaginaMovimiento
from pag_tactil import PaginaTactil
import pag_luz
import pag_vibracion
import pagina_base
import pinta
from pinta import Lienzo, muelle, suave
from tema import C, F, H, LAT, PANEL_W, PANEL_X, PESTANAS_H, PESTANAS_Y, TOP, W, Y_CONTENIDO, mezcla

AQUI = os.path.dirname(os.path.abspath(__file__))
ANCHO_MANDO = 430
ANCHOS_ATRAS = [180, 430]
PAGINAS_HECHAS = {"botones": PaginaBotones, "palancas": PaginaPalancas, "gatillos": PaginaGatillos,
                  "vibracion": pag_vibracion.pagina, "movimiento": PaginaMovimiento, "tactil": PaginaTactil, "macros": PaginaMacros,
                  "shift": PaginaShift, "como_teclado": PaginaComoTeclado,
                  "prueba": PaginaPrueba, "teclado": PaginaTeclado,
                  "raton": PaginaRaton, "ajustes": PaginaAjustes, "drivers": PaginaDrivers,
                  "calibracion": PaginaCalibracion, "asistente": PaginaAsistente}

GRUPOS = [(None, ["drivers", "ajustes", "calibracion"]),   # primera fila, bien a la vista
          ("mando", ["botones", "palancas", "gatillos", "vibracion", "macros", "shift", "como_teclado", "prueba"]),
          ("Teclado y ratón como mando", ["teclado", "raton"])]
PASO_MENU, PASO_CORTO = 32, 28       # alto de cada fila del menú (el corto, con más de 8 apartados del mando)


def apartados_mando(modelo):
    """Apartados del menú de ese mando: «Movimiento» y «Panel táctil» solo si los tiene."""
    ex = modelos.ficha(modelo).extras
    base = list(GRUPOS[1][1])
    i = base.index("vibracion") + 1
    return base[:i] + ["movimiento"] * ("giro" in ex) + ["tactil"] * ("tactil" in ex) + base[i:]


# clave: (menú, título, subtítulo, título del panel, fase en la que se hace)
PAGINAS = {
    "botones": ("Botones", "Botones", "Toca un botón del dibujo, o púlsalo en el mando, para cambiar lo que hace.",
                "Ajustes del botón", 2),
    "palancas": ("Palancas", "Palancas", "Zona muerta, curva de respuesta y lo que hace cada palanca.",
                 "Palanca izquierda", 2),
    "gatillos": ("Gatillos", "Gatillos", "Dónde empieza y acaba el recorrido, la curva y el disparo rápido.",
                 "Gatillo izquierdo (LT)", 3),
    "vibracion": ("Vibración", "Vibración", "Cuánto vibra cada motor del mando cuando el juego lo pide.",
                  "Vibración", 3),
    "macros": ("Macros", "Macros", "Una serie de pulsaciones que el mando hace solo al pulsar un botón.",
               "Ajustes de la macro", 3),
    "shift": ("Capa Shift", "Capa Shift", "Mientras mantienes el botón Shift, los botones hacen otra cosa.",
              "Capa Shift", 3),
    "como_teclado": ("Mando como teclado", "Mando como teclado",
                     "En el programa elegido, el mando entero hace de teclado y ratón.", "Ratón y teclas", 3),
    "prueba": ("Prueba", "Prueba de botones", "Pulsa cualquier botón: se ilumina aquí y ves lo que recibe el juego.",
               "Lo que pasa ahora", 3),
    "teclado": ("Teclado", "Teclado → mando",
                "Las teclas que elijas hacen de botones del mando virtual. F8 suelta todo.", "Stick con teclas", 3),
    "raton": ("Ratón", "Ratón → mando", "Solo el ratón elegido hace de mando; otro ratón sigue moviendo el cursor.",
              "Movimiento → stick", 3),
    "drivers": ("Drivers", "Drivers", pag_drivers.SUB, "Qué es cada uno", 3),
    "ajustes": ("Ajustes", "Ajustes", "El aspecto de la app y los valores de fábrica del perfil activo.", "Valores de fábrica",
                3),
}
PAGINAS["calibracion"] = ("Calibración", "Calibración", "Corrige el drift, el alcance y los gatillos del mando.", "",
                          3)
PAGINAS["asistente"] = ("Botones", "Conocer tu mando", "", "", 3)       # sin entrada en el menú: cuelga de Botones
PAGINAS["movimiento"] = ("Movimiento", "Movimiento", "Usa el giroscopio del mando: muévelo para apuntar, mirar o conducir.", "", 3)
PAGINAS["tactil"] = ("Panel táctil", "Panel táctil", "El panel grande del centro del mando: úsalo como ratón o divídelo en botones.", "", 3)
NUEVOS = {"calibracion", "movimiento", "tactil"}             # llevan el chip «NUEVO» en el menú
PAGINAS_KBM = ("teclado", "raton")
FUNDIDO_MS = 170      # al cambiar de apartado
PAGINAS_MANDO = ("calibracion", "movimiento", "tactil", *GRUPOS[1][1])       # sin ningún mando en la lista: en gris
SIN_MANDOS = "Primero añade un mando con «+ Añadir mando»."
AV_DRIVERS = ("Falta HidHide. Instálalo en Drivers.", "Falta ViGEmBus. Instálalo en Drivers.",       # = enchufe_real
              "Reinicia Windows para terminar de instalar HidHide.")
TEXTO_INSTALAR = {0: "Listo: drivers instalados.", 10: "Instalado. Reinicia Windows para terminar.",
                  None: "No se instaló: hace falta el permiso de Windows.",
                  2: "Falta un instalador o no es el oficial. No se instaló nada.",
                  3: "Ya hay una instalación en marcha. Espera a que termine.",
                  1: f"Algo falló al instalar. Detalles: {drivers.LOG}"}
TEXTO_NO_APARECE = f"El driver no aparece tras instalar. Detalles: {drivers.LOG}"
AVISO_NORMAL = "Para usar esta función el mando debe estar en modo virtual. Pulsa «Aplicar a Ranura 1» para activarlo."


TEXTO_SIN_PROBAR = ("Este modelo se hizo con su ficha técnica, pero aún nadie lo ha probado con uno de verdad.\n\nDebería ir bien. Si algo "
                    "falla (un botón cambiado, el giroscopio al revés…), dilo y se arregla.")


TEXTO_DESCONOCIDO = ("Este mando manda datos que no conozco.\n\nPara no inventarme botones, no lo leo. Los primeros datos quedan apuntados en "
                     "el registro de errores de la app: con ellos se puede añadir su soporte.")


def C_ONDA():
    """Color de la onda al hacer clic en el menú y los perfiles (el morado claro del tema)."""
    return tema.rgba(C["acc2"])[:3]


def leer_tema(ui):
    """(tema, modo) guardados en ui. Antes ui["tema"] era «oscuro»/«claro» (= Táctil en ese modo)."""
    t, m = ui.get("tema", "tactil"), ui.get("modo")
    if t in ("oscuro", "claro"):
        t, m = "tactil", t
    if t not in tema.TEMAS:
        t = "tactil"
    return t, (m if m in ("oscuro", "claro") else "oscuro")


def hz_nominal(hz):
    for n in (1000, 500, 250, 125):
        if hz >= n * 0.85:
            return n
    return hz


class Ventana:
    def __init__(self, root, enchufe):
        self.root, self.e = root, enchufe
        ui = enchufe.ui()
        idioma.poner(ui.get("idioma"))
        tema.poner_tema(*leer_tema(ui))
        tema.ajustar_letras()
        self.pagina = ui.get("pagina", "botones") if ui.get("pagina") in PAGINAS else "botones"
        self.instalando = []                # drivers que se están instalando ahora (un solo proceso a la vez)
        self.reiniciar = set()              # drivers instalados que piden reiniciar Windows
        self._res_instalar = None
        self.leer_drivers()
        if self.est_drivers and drivers.falta(self.est_drivers):
            self.pagina = "drivers"         # falta algo: se abre en Drivers
        elif not self.hay_mandos and self.pagina in PAGINAS_MANDO:
            self.pagina = "ajustes"
        if self.pagina == "asistente":
            self.pagina = "botones"
        self.scroll_perfiles = 0
        self._clave_top = None
        self._clave_pest = None
        self.desde_pest = 0                 # primera tarjeta que se ve en la barra (la rueda la mueve)
        self._pest_vista = None
        self._dudas_vistas = set()          # «¿Cuál es tu mando?» ya contestado con «Ahora no»
        self.cajas_pestanas = {}            # pestaña → (x0, y0, x1, y1) (y «otro»: el botón «+ Otro mando»)
        self._toast_id = None
        self._aviso_con = None              # aviso de conexión en pantalla: (tipo, mando, nombre)
        self._aviso_con_id = None
        self._perdidas = {}                 # {mando: s sin responder} (aviso «conexión perdida»)
        self._mando_pendiente = False
        self._fotos_pagina = []
        self.pagina_obj = None
        self._bloq_antes = None

        root.title("Control D10")
        root.configure(bg=C["bg"])          # nunca blanco: lo que aún no tape el dibujo es del color del tema
        root.resizable(True, True)          # el botón de maximizar de Windows funciona (más pequeña no: minsize)
        k = min(0.75, zoom.BASE)            # se puede hacer pequeña: todo se encoge con ella
        root.real_minsize(round(W * k), round(H * k))
        self._tamano_normal()
        root.pack_propagate(False)          # el lienzo no cambia el tamaño de la ventana (al restaurar vuelve a W×H)
        self._id_tamano = None
        if self.MAXIMIZAR:                  # se abre SIEMPRE maximizada
            if self.ENTRADA_INVISIBLE:      # tras la tarjeta de carga: se abre invisible y se enseña ya dibujada
                root.attributes("-alpha", 0.0)
                root.deiconify()
            root.state("zoomed")
            root.after(80, self._maximizar)  # (por si Windows aún no la había creado)
        ico = os.path.join(os.path.dirname(AQUI), "icono.ico")
        if os.path.exists(ico):
            root.iconbitmap(ico)
        self.cv = Lienzo(root, W, H, bg=C["bg"])
        self.root.after(1, self.cv.preparar_copias)
        self.cv.que_vive = lambda: getattr(getattr(self, "pagina_obj", None), "VIVAS", None)     # (ver plano.py)
        self.cv.pack()
        self.cv.bind("<MouseWheel>", self._rueda)
        root.bind("<F9>", lambda e: getattr(self.e, "simular_desconexion", lambda: None)())
        root.bind("<Shift-F9>", lambda e: (getattr(self.e, "simular_cuelgue", lambda: None)(), "break")[1])
        root.bind("<F11>", lambda e: self.poner_pantalla(not self.completa))
        root.bind("<Configure>", self._al_cambiar_tamano, add="+")
        self.completa = ui.get("pantalla") == "completa" and self.PANTALLA_COMPLETA
        if self.completa:
            self._aplicar_pantalla()
        elif self.MAXIMIZAR:
            # el primer dibujo ya del tamaño maximizado: así no sale primero pequeño con bordes y luego se rehace
            root.update_idletasks()
            self._otro_zoom(root.real_winfo_width(), root.real_winfo_height())
            self._encajar(root.winfo_width(), root.winfo_height())
        root.protocol("WM_DELETE_WINDOW", self.cerrar)
        root.after(30, self._colorear_barra)        # cuando Windows ya ha creado la ventana

        self.proceso_cache = None
        self.preparar_dibujos()
        self._ult_actividad = 0.0           # último cambio de pantalla (el calentado espera a que esté quieta)
        self._id_calentar = None
        self._cv_oculto = None
        self._piezas = []                    # piezas apuntadas por el calentado, para fabricarlas de una en una
        self._ult_mando = 0.0                # última vez que se movió el mando con la app delante
        self._tapa = None                    # la foto de la pantalla anterior, mientras se desvanece
        self.construir()
        self._tick()
        self._tick_vivo()
        self.root.after(600, self._precalentar)

    @property
    def hay_mandos(self):
        return self.e.pestana() is not None

    def preparar_dibujos(self, *mas):
        """Dibuja en otro proceso (uno solo a la vez) lo que falte de los mandos de la lista y del genérico."""
        if self.proceso_cache and self.proceso_cache.poll() is None:
            self.root.after(1000, lambda: self.preparar_dibujos(*mas))
            return
        cuales = dict.fromkeys(mando_cache.dibujo(m) for m in (*[self.e.modelo(i) for i in self.e.orden()], *mas, "generico", "vacio"))
        self.proceso_cache = mando_cache.precalentar_en_segundo_plano([ANCHO_MANDO, 360], ANCHOS_ATRAS, ",".join(cuales))

    def _precalentar(self, quedan=None):
        """Con la ventana ya quieta, deja listas (de una en una) las imágenes del mando que usan las otras pantallas:
        así la primera visita a cada una no espera a leerlas del disco."""
        if quedan is None:
            quedan = [(vista, a, m) for m in dict.fromkeys(self.e.modelo(i) for i in self.e.orden())
                      for vista, a in [("frente", ANCHO_MANDO), ("frente", 360)] + [("atras", a) for a in ANCHOS_ATRAS]]
        if self._no_molestar():
            self.root.after(500, lambda: self._precalentar(quedan))
            return
        while quedan:
            vista, ancho, m = quedan.pop(0)
            if mando_cache.hay_base(vista, ancho, modelo=m):
                mando_cache.foto_tk(mando_cache.base(vista, ancho, modelo=m)[0])
                self.root.after(50, lambda: self._precalentar(quedan))
                return

    # ---------------------------------------------------------------- idioma
    def poner_idioma(self, cual):
        if cual == idioma.actual():
            return
        self.e.guardar_ui(idioma=idioma.poner(cual))
        pinta._ANCHOS.clear()                    # (los textos ya no miden lo mismo)
        self.construir()

    # ---------------------------------------------------------------- pantalla completa / ventana
    PANTALLA_COMPLETA = True              # las capturas de prueba la apagan (salvo --completa)

    def poner_pantalla(self, completa):
        """Ajustes, F11 o el botón de arriba: pantalla completa (la app centrada, el fondo hasta los bordes) o
        ventana normal. Se guarda y se recuerda al abrir."""
        completa = bool(completa)
        if completa == self.completa or (completa and not self.PANTALLA_COMPLETA):
            return
        self.completa = completa
        self.e.guardar_ui(pantalla="completa" if completa else "ventana")
        self._aplicar_pantalla()
        self.construir()

    def _aplicar_pantalla(self):
        r = self.root
        r.attributes("-fullscreen", self.completa)
        r.update_idletasks()
        if self.completa:
            self._otro_zoom(max(r.real_winfo_width(), r.real_winfo_screenwidth()), max(r.real_winfo_height(), r.real_winfo_screenheight()))
            self._encajar(max(r.winfo_width(), r.winfo_screenwidth()), max(r.winfo_height(), r.winfo_screenheight()))
        else:
            self._otro_zoom(r.real_winfo_width(), r.real_winfo_height())
            self._encajar(r.winfo_width(), r.winfo_height())

    def _encajar(self, ancho, alto):
        """La app centrada en la ventana. Con su zoom la llena a lo ancho o a lo alto; lo que sobre es fondo."""
        ancho, alto = max(ancho, W), max(alto, H)
        self.cv.ver_desde((ancho - W) // 2, (alto - H) // 2, ancho, alto)

    def _tamano_normal(self):
        """Sin maximizar: centrada arriba y del tamaño que pide el zoom de Windows."""
        r, w, h = self.root, zoom.px_base(W), zoom.px_base(H)
        r.real_geometry(f"{w}x{h}+{max(0, (r.real_winfo_screenwidth() - w - 16) // 2)}+0")

    def _otro_zoom(self, ancho, alto):
        """La ventana mide ahora ancho×alto píxeles: si pide otro zoom, se tira lo dibujado (hay que construir()). → ¿cambió?"""
        if not zoom.cambiar(zoom.para(ancho, alto)):
            return False
        self._tirar_dibujado()
        if getattr(self, "pagina_obj", None) is not None:           # (al abrir, ya lo pide __init__)
            self.preparar_dibujos()              # los mandos, con el detalle que pide este tamaño (en otro proceso)
        self._mejorar_mandos()
        return True

    def _tirar_dibujado(self):
        self.cv.deshelar("zoom")
        self.cv.vaciar_cache()
        self.cv._fuentes.clear()
        self._piezas = []
        oculto, self._cv_oculto = getattr(self, "_cv_oculto", None), None
        if oculto is not None:
            oculto.destroy()
        import pag_botones, pag_calibracion, pag_raton, plano      # noqa: E401  (lo que cada una guarda ya dibujado)
        for guardado in (pinta._ANCHOS, plano._BORDES, mando_cache._FOTOS, pag_botones._RECORTES, pag_raton._IMGS, pagina_base._REJILLAS,
                         pag_calibracion._GRIS, pag_calibracion._IMG, pag_calibracion._POS_TROZO, pag_ajustes._CACHE):
            guardado.clear()

    def _mejorar_mandos(self, faltaban=None):
        """Mientras se dibujan los mandos con más detalle se ven los de siempre, ampliados. Cuando están, se cambian."""
        if getattr(self, "_id_mejorar", None):
            self.root.after_cancel(self._id_mejorar)
        self._id_mejorar = None
        faltan = mando_cache.sin_detalle([self.e.modelo(i) for i in self.e.orden()], ANCHO_MANDO)
        if faltaban and faltan != faltaban and not (avisos.abierto or self._no_molestar()):
            self._tirar_dibujado()
            self.construir()
        elif faltaban:
            faltan = faltaban                    # todavía igual, o no es momento
        if faltan:
            self._id_mejorar = self.root.after(1500, lambda: self._mejorar_mandos(faltan))

    def _al_cambiar_tamano(self, e):
        """Maximizar, restaurar, estirar el borde o pantalla completa: se ajusta (una vez, cuando para de cambiar)."""
        if e.widget is not self.root:
            return
        if self._id_tamano:
            self.root.after_cancel(self._id_tamano)
        self._id_tamano = self.root.after(60, self._ajustar_tamano)

    def _ajustar_tamano(self):
        self._id_tamano = None
        r = self.root
        try:
            estado = r.state()
            if estado not in ("normal", "zoomed"):              # escondida o minimizada: nada que dibujar
                return
            antes, self._estado_antes = getattr(self, "_estado_antes", estado), estado
            if antes == "zoomed" and estado == "normal" and not self.completa:
                # el cuadrado «restaurar»: como se abrió ya maximizada, Windows no sabe su tamaño normal → el justo
                self._tamano_normal()
                self._id_tamano = r.after(60, self._ajustar_tamano)      # (si ya medía eso, Windows no avisa)
                return                                          # (llega otro cambio de tamaño y se ajusta)
            if avisos.abierto:                                  # con un aviso delante no se toca nada: al cerrarlo
                self._id_tamano = r.after(300, self._ajustar_tamano)
                return
            otro = self._otro_zoom(r.real_winfo_width(), r.real_winfo_height())
            ancho, alto = max(r.winfo_width(), W), max(r.winfo_height(), H)
        except tk.TclError:
            return
        if otro or (ancho, alto) != self.cv.tam:
            self._encajar(ancho, alto)
            self.construir()

    MAXIMIZAR = True                      # las capturas de prueba la dejan del tamaño justo
    ENTRADA_INVISIBLE = False             # True con la tarjeta de carga (main): se abre con alfa 0 hasta aparecer()

    def aparecer(self):
        """Tras la tarjeta de carga: la ventana ya está maximizada y dibujada entera (invisible) → se enseña de golpe,
        con la barra de Windows del color del tema. Sin ningún fotograma blanco ni pequeño."""
        r = self.root
        try:
            r.update_idletasks()
            if self._id_tamano:                       # un cambio de tamaño pendiente: se ajusta ya, aún invisible
                r.after_cancel(self._id_tamano)
                self._ajustar_tamano()
            self._colorear_barra()
            r.update()                                # que Windows lo pinte todo mientras sigue invisible
            r.attributes("-alpha", 1.0)
            r.lift()
            r.attributes("-topmost", True)            # encima aunque Windows no le dé el foco (como mostrar())
            r.after(100, lambda: r.attributes("-topmost", False))
            r.focus_force()
        except tk.TclError:
            pass
        carga.cerrar()
        carga.preparar_luego(r)                       # piezas de la tarjeta para la próxima vez (si faltan)

    def _maximizar(self):
        """Al abrir y al volver de la bandeja: maximizada (en pantalla completa se queda en pantalla completa)."""
        if self.MAXIMIZAR and not self.completa:
            try:
                self.root.state("zoomed")
            except tk.TclError:
                pass

    def _colorear_barra(self):
        """Barra de título y borde de Windows del color del tema (Windows 11): sin el marco claro alrededor."""
        if sys.platform != "win32":
            return
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            dwm = ctypes.windll.dwmapi

            def poner(attr, valor):
                v = ctypes.c_int(valor)
                dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))

            def cref(color):
                r, g, b = pinta.rgba(color)[:3]
                return r | (g << 8) | (b << 16)

            poner(20, 1 if C["nombre"] == "oscuro" else 0)     # modo oscuro de la barra (botones claros u oscuros)
            poner(35, cref(C["bg"]))                            # color de la barra de título
            poner(34, cref(C["bg"]))                            # color del borde
            poner(36, cref(C["txt"]))                           # color del título
        except Exception:
            pass                                                # Windows antiguo: se queda la barra de siempre

    def origen(self):
        """Dónde está en la pantalla el (0, 0) del dibujo (para los menús emergentes)."""
        return self.cv.winfo_rootx() + self.cv.margen[0], self.cv.winfo_rooty() + self.cv.margen[1]

    # ---------------------------------------------------------------- calentar pantallas
    CALENTAR = True

    def _programar_calentado(self, espera=1500):
        """Tras abrir (o cambiar de tema), deja preparadas en segundo plano las piezas de todas las pantallas."""
        if not self.CALENTAR:
            return
        if self._id_calentar:
            self.root.after_cancel(self._id_calentar)
        self._piezas = []                    # (de otro tema: ya no valen)
        quedan = [p for p in PAGINAS_HECHAS if p not in (self.pagina, "asistente") and (self.hay_mandos or p not in PAGINAS_MANDO)]
        self._id_calentar = self.root.after(espera, lambda: self._calentar(quedan))

    def _calentar(self, quedan):
        """Dibuja UNA pantalla en un lienzo escondido que comparte la caché de piezas, y sigue con la siguiente.
        Así la primera visita de verdad ya no crea las piezas (eso tardaba 0,2–0,5 s). Si el usuario está
        cambiando de pantalla o hay un aviso abierto, espera."""
        self._id_calentar = None
        if not quedan:
            return
        if avisos.abierto or self.cv.modal or self._no_molestar() or \
                time.monotonic() - max(self._ult_actividad, self._ult_mando) < 0.6:
            self._id_calentar = self.root.after(500, lambda: self._calentar(quedan))
            return
        self._calentar_una(quedan.pop(0))
        self._calentar_piezas(quedan)

    def _calentar_piezas(self, quedan):
        """Fabrica poco a poco las piezas apuntadas al colocar la pantalla escondida: unos ms por hueco, y solo si no estás
        haciendo nada (fabricarlas todas seguidas congelaba la ventana 0,1–0,5 s por pantalla)."""
        self._id_calentar = None
        if self._piezas and not (avisos.abierto or self.cv.modal or self._no_molestar() or
                                 time.monotonic() - max(self._ult_actividad, self._ult_mando) < 0.6):
            fin = time.perf_counter() + 0.008            # las pequeñas, varias por hueco
            while self._piezas and time.perf_counter() < fin:
                clave, crear = self._piezas.pop(0)
                if clave not in self.cv._fotos:
                    try:
                        self.cv.foto(clave, crear)
                    except Exception:
                        pass
            self._id_calentar = self.root.after(12, lambda: self._calentar_piezas(quedan))
        elif self._piezas:
            self._id_calentar = self.root.after(300, lambda: self._calentar_piezas(quedan))
        elif quedan:
            self._id_calentar = self.root.after(60, lambda: self._calentar(quedan))

    def _no_molestar(self):
        """La pantalla abierta pide que no se haga trabajo de fondo (p. ej. calibrando: cada pantalla calentada
        congelaba 0,2–0,5 s y se notaba como tirón)."""
        return bool(getattr(self.pagina_obj, "ocupada", False))

    def _calentar_una(self, clave):
        oculto = self._cv_oculto
        if oculto is None:                   # nunca se empaqueta: no se ve ni recibe clics
            oculto = self._cv_oculto = Lienzo(self.root, W, H, bg=C["bg"])
        oculto._fotos, oculto._fuentes = self.cv._fotos, self.cv._fuentes
        antes = dict(self.__dict__)
        listas = {k: list(val) for k, val in antes.items() if isinstance(val, list)}
        apartado = getattr(self.e, "apartado", None)
        oculto._diferir = piezas = []        # no se fabrica nada todavía: se apunta lo que falta (ver _calentar_piezas)
        try:
            self.cv, self.pagina = oculto, clave
            obj = PAGINAS_HECHAS[clave](self)
            obj.dibujar()
            obj.salir()
        except Exception:
            pass                             # calentar es solo una ayuda: si falla, la visita normal lo hará
        finally:
            self.__dict__.clear()
            self.__dict__.update(antes)
            for k, val in listas.items():
                antes[k][:] = val
            self.e.apartado = apartado
            for ida in list(oculto._anims.values()):
                try:
                    oculto.after_cancel(ida)
                except Exception:
                    pass
            oculto._anims.clear()
            oculto._diferir = None
            oculto.delete("all")
            oculto.zonas.clear()
            oculto.memoria.clear()
        self._piezas = list(piezas)

    # ================================================================================ dibujo general
    def construir(self):
        """Redibuja toda la ventana (al abrir y al cambiar de tema)."""
        self.root.configure(bg=C["bg"])
        self.cv.configure(bg=C["bg"])
        self.cv.delete("all")
        self.cv.zonas.clear()
        x0, y0, x1, y1 = self.cv.extension()             # en pantalla completa, el fondo llega a los bordes
        self.cv.fondo(x0, y0, x1 - x0, y1 - y0, 600, 340, tags="fondo")
        self._clave_top = None
        self._clave_pest = None
        self.barra_superior(self.e.estado())
        self.pestanas()
        self.barra_lateral()
        self.dibujar_pagina()
        self._pintar_aviso_con()
        self._programar_calentado()
        self._colorear_barra()                       # (al cambiar de tema, la barra de Windows también)

    @property
    def bloqueado(self):
        st = self.e.estado()
        return st["conexion"] == "modo_normal" and not st["ranura"]

    # ================================================================================ barra superior
    def barra_superior(self, st):
        cv, t = self.cv, "top"
        cv.borrar(t)
        if C["tema"] != "tactil":
            x0, _, x1, _ = cv.extension()
            cv.ln([(x0, TOP), (x1, TOP)], C["line"], tags=t)
        # logo + nombre (cada tema a su manera)
        if C["tema"] == "tactil":
            cv.pieza(22, 14, 36, 36, 12, (C["alto1"], C["alto2"]), sombra=True, brillo_sup=True, tags=t)
            cv.brillo(27, 23, 26, 19, 8, C["acc"], 120, 5, tags=t)
            col_logo = C["acc2"]
        elif C["tema"] == "instrumento":
            cv.brillo(22, 14, 36, 36, 10, C["acc"], 90, 7, tags=t)
            cv.pieza(22, 14, 36, 36, 10, C["bg"], outline=C["acc"], ancho=1.5, tags=t)
            col_logo = C["acc2"]
        else:
            cv.pieza(22, 14, 36, 36, 4, C["acc"], tags=t)
            col_logo = C["sobre_acc"]
        cv.poner(cv.foto(("logo", col_logo), lambda: _logo(col_logo)), 27, 23, tags=t)
        cv.tx(70, 24, "Control D10", 17, C["txt"], "b", "lm", tags=t)
        juega = st.get("juega")
        quien = juega or self.e.pestana()
        cv.tx(70, 44, corto(cv, self.e.nombre_de(quien), 240, 11) if quien else "Sin mando", 11, C["txt2"], anchor="lm", tags=t)

        # perfil (desplegable)
        cv.rr(330, 15, 200, 34, 12, fill=C["card"], outline=C["line2"], tags=t)
        cv.tx(348, 32, "Perfil", 12, C["txt2"], anchor="lm", tags=t)
        nombre = self.e.perfil()
        while cv.ancho_texto(nombre, 13, "sb") > 100 and len(nombre) > 2:
            nombre = nombre[:-2] + "…"
        cv.tx(392, 32, nombre, 13, C["txt"], "sb", "lm", tags=t)
        cv.icono("flecha_abajo", 513, 32, C["txt2"], tags=t)
        cv.zona(t, 330, 15, 530, 49, self.menu_perfiles)

        # qué mando ve el juego
        cv.tx(600, 32, "El juego ve", 12, C["txt2"], anchor="lm", tags=t)
        tipos = ("ps4", "x360")
        cv.segmentado(672, 13, ["PS4", "Xbox 360"], tipos.index(st["tipo"]) if st["tipo"] in tipos else None, 80,
                      h=30, tags=t, tam=12, al_elegir=lambda i: self.poner_tipo(tipos[i]))

        # estado
        x = 860
        con = st["conexion"]
        perdida = self._perdidas.get(self.e.pestana())
        if perdida is not None:             # aviso de conexión: «Sin respuesta · 6 s» en rojo
            cv.ficha(x, 18, f"Sin respuesta · {int(perdida)} s", C["mal"], tags=t)
        elif not self.hay_mandos:
            x += cv.ficha(x, 18, "Sin mando", C["txt3"], tags=t) + 8
        elif con == "sin_respuesta":
            x += cv.ficha(x, 18, "Sin respuesta", C["aviso"], tags=t) + 8
        elif con == "sin_mando":
            x += cv.ficha(x, 18, "Desconectado", C["mal"], tags=t) + 8
        elif con == "modo_normal" and not st["ranura"]:
            x += cv.ficha(x, 18, "Modo normal", C["aviso"], tags=t) + 8
        else:
            x += cv.ficha(x, 18, "Conectado" if con == "conectado" else "Modo normal",
                          C["ok"] if con == "conectado" else C["aviso"], tags=t) + 8
        if perdida is not None:
            pass
        elif st["ranura"] and st["fuente"] == "kbm":
            cv.ficha(x, 18, "Teclado y ratón", tags=t)
        elif self.hay_mandos and con in ("conectado", "modo_normal") and self.e.bateria(self.e.pestana()):
            self._pila_arriba(x + 4, self.e.bateria(self.e.pestana()))
        elif st["hz"]:
            cv.ficha(x, 18, f"{hz_nominal(st['hz'])} Hz", tags=t)

        # tema (siempre en el mismo sitio: a la izquierda del botón de la Ranura más ancho posible)
        tx_ = self.x_luna
        hund = cv._tag_hundir()
        cv.rr(tx_ - 18, 14, 36, 36, 12, fill=C["card"], outline=C["line2"], tags=(t, hund))
        cv.icono("luna" if C["nombre"] == "oscuro" else "sol", tx_, 32, C["txt2"], tags=(t, hund))
        cv.zona((t, hund), tx_ - 18, 14, tx_ + 18, 50, self.cambiar_tema, hundir=hund)

        self.boton_ranura(st)

    def _pila_arriba(self, x, bat):
        """La batería junto a «Conectado» (en lugar de los Hz, que ya salen en la tarjeta)."""
        cv, t = self.cv, "top"
        pag_luz.pila(cv, x, 26, 22, 11, bat, t)
        niveles = "niveles_bateria" in modelos.ficha(self.e.modelo()).extras
        txt = {0: "Baja", 33: "Media", 66: "Alta", 100: "Llena"}.get(bat[0], f"{bat[0]} %") if niveles else f"{bat[0]} %"
        cv.tx(x + 31, 32, txt, 12, C["txt2"], anchor="lm", tags=t)

    def _ranura(self, st):
        """(fuente de esta pantalla, ¿la Ranura 1 es suya?, texto cuando es suya)"""
        kbm = self.pagina in PAGINAS_KBM
        kbm_on = st["ranura"] and st["fuente"] == "kbm"
        if kbm:
            return "kbm", kbm_on, "Ranura 1 · Activa"
        m = self.e.pestana()
        juega = st.get("juega", st["fuente"] if st["ranura"] else None)
        return m, m is not None and not kbm_on and juega == m, self._texto_ranura(m)

    def _texto_ranura(self, m):
        return "Ranura 1 · " + corto(self.cv, self.e.nombre_de(m), 118) if m else "Ranura 1"

    @property
    def x_luna(self):
        """Centro del botón del tema (la luna)."""
        mas = max((round(self.cv.ancho_texto(self._texto_ranura(m), 13, "sb")) + 56 for m in self.e.orden()), default=0)
        return W - 22 - max(168, mas) - 30

    def _ancho_ranura(self, st):
        _, aqui, txt = self._ranura(st)
        if st["ocupado"] or not aqui:
            return 168
        return max(168, round(self.cv.ancho_texto(txt, 13, "sb")) + 56)

    def boton_ranura(self, st):
        cv, t = self.cv, "top"
        w, h = self._ancho_ranura(st), 34
        x, y = W - 22 - w, 15
        fuente, activa_aqui, txt_activa = self._ranura(st)
        kbm = fuente == "kbm"
        if st["ocupado"]:
            cv.boton(x, y, w, h, st["ocupado"], "sec", tags=t)
            return
        if activa_aqui and fuente in self._perdidas:
            self._boton_perdida(x, y, w, h)
            return
        if activa_aqui:
            r = cv.radio(w, h, 14)
            halo = cv.brillo(x, y + 4, w, h, r, C["acc"], 150, 10, tags=(t, "suelto"))
            self._respirar(halo, x, y + 4, w, h, r)          # el halo «respira» mientras el mando virtual está activo
            hund = cv._tag_hundir()
            tt = (t, hund)
            if C["tema"] == "tactil":
                cv.pieza(x, y, w, h, r, (mezcla(C["acc"], "#ffffff", 0.22), C["acc"]), canto=(C["canto_acc"], 4),
                         brillo_sup=True, tags=tt)
                col = C["sobre_acc"]
            elif C["tema"] == "instrumento":
                cv.pieza(x, y, w, h, r, C["acc"], tags=tt)
                col = C["sobre_acc"]
            else:
                cv.pieza(x, y, w, h, r, C["acc_suave"], outline=C["acc"], tags=tt)
                col = C["acc2"]
            cv.circ(x + 20, y + h / 2, 3.5, fill=col, tags=tt)
            a = cv.tx(x + w / 2 + 6, y + h / 2, txt_activa, 13, col, "sb", "mm", tt)
            b = cv.tx(x + w / 2 + 6, y + h / 2, "Quitar de Ranura 1", 13, col, "sb", "mm", tt)
            cv.itemconfigure(b, state="hidden")

            def entrar():
                cv.itemconfigure(a, state="hidden")
                cv.itemconfigure(b, state="normal")

            def salir():
                cv.itemconfigure(a, state="normal")
                cv.itemconfigure(b, state="hidden")
            cv.zona(tt, x, y, x + w, y + h, self.pulsar_quitar, entrar, salir, onda=(r, (255, 255, 255), 70),
                    hundir=hund)
            return
        if kbm:
            txt = "Pasar Ranura 1 aquí" if st["ranura"] else "Aplicar a Ranura 1"
            cv.boton(x, y, w, h, txt, "pri", al_clic=lambda: self.pulsar_aplicar("kbm"), tags=t)
        elif not self.hay_mandos:
            cv.boton(x, y, w, h, "Ranura 1", "sec", apagado=True, tags=t, al_clic=lambda: self.toast(SIN_MANDOS))
        elif st["conexion"] == "sin_mando":
            como = {"d10": " (cable o receptor)", "xbox": " (cable o Bluetooth)"}.get(self.e.modelo(fuente), "")
            cv.boton(x, y, w, h, "Aplicar a Ranura 1", "sec", apagado=True, tags=t,
                     al_clic=lambda: self.toast(f"Conecta «{self.e.nombre_de(fuente)}»{como} para usar la Ranura 1."))
        else:
            txt = "Pasar Ranura 1 aquí" if st["ranura"] else "Aplicar a Ranura 1"
            cv.boton(x, y, w, h, txt, "pri", al_clic=lambda: self.pulsar_aplicar(fuente), tags=t)

    def _boton_perdida(self, x, y, w, h):
        """Ranura 1 en rojo «Conexión perdida» (C1); al pasar el ratón, «Quitar de Ranura 1» como siempre."""
        cv, t = self.cv, "top"
        r = cv.radio(w, h, 14)
        cv.brillo(x, y + 4, w, h, r, C["mal"], 120, 10, tags=t)
        hund = cv._tag_hundir()
        tt = (t, hund)
        if C["tema"] == "plano":
            cv.pieza(x, y, w, h, r, mezcla(C["mal"], C["bg"], 0.8), outline=C["mal"], tags=tt)
            col = C["mal"]
        else:
            cv.pieza(x, y, w, h, r, (mezcla(C["mal"], "#ffffff", 0.18), C["mal"]), brillo_sup=C["tema"] == "tactil",
                     tags=tt)
            col = "#ffffff"
        cv.circ(x + 20, y + h / 2, 3.5, fill=col, tags=tt)
        a = cv.tx(x + w / 2 + 6, y + h / 2, "Conexión perdida", 13, col, "sb", "mm", tt)
        b = cv.tx(x + w / 2 + 6, y + h / 2, "Quitar de Ranura 1", 13, col, "sb", "mm", tt)
        cv.itemconfigure(b, state="hidden")

        def entrar():
            cv.itemconfigure(a, state="hidden")
            cv.itemconfigure(b, state="normal")

        def salir():
            cv.itemconfigure(a, state="normal")
            cv.itemconfigure(b, state="hidden")
        cv.zona(tt, x, y, x + w, y + h, self.pulsar_quitar, entrar, salir, onda=(r, (255, 255, 255), 70), hundir=hund)

    # La app no tiene sonidos. Los de Windows no se tocan.
    def pulsar_aplicar(self, fuente):
        self.e.aplicar_ranura(fuente)

    def pulsar_quitar(self):
        self.e.quitar_ranura()

    def _respirar(self, halo, x, y, w, h, r):
        """Halo que sube y baja despacio (ciclo de ~2,4 s) mientras exista. Se para solo al borrarse; escondida la
        ventana no gasta nada (solo comprueba cada 0,5 s)."""
        cv = self.cv
        niveles = (110, 125, 140, 155, 170, 185, 170, 155, 140, 125)

        def foto(a):
            cv.brillo(x, y, w, h, r, C["acc"], a, 10, tags="tmp_resp")   # crea y guarda en caché
            cv.delete("tmp_resp")
            return cv._fotos[("brillo", w, h, r, C["acc"], a, 10)]

        if not pinta.ANIMAR:
            return
        fotos = [foto(a) for a in niveles]
        paso = [0]

        def tick():
            if not cv.existe(halo):
                return
            if not self.escondida:
                paso[0] = (paso[0] + 1) % len(fotos)
                cv.itemconfigure(halo, image=fotos[paso[0]])
            self.root.after(500 if self.escondida else 240, tick)

        self.root.after(240, tick)

    # ================================================================================ tarjetas (una por mando)
    ANCHO_PEST, ANCHO_CORTA, ANCHO_MAS, HUECO_PEST, CABEN_PEST = 230, 138, 51, 8, 4

    def pestanas(self, forzar=False):
        """Fila bajo la barra: la tarjeta elegida, grande; las demás, pequeñas; «+» para
        añadir. Se ven 4; con más, la rueda las desliza. Solo se rehace si algo cambia."""
        mandos = self.e.mandos()
        actual = self.e.pestana()
        clave = (tuple((d["id"], d["nombre"], d["conexion"], hz_nominal(d["hz"]) if d["hz"] else 0, d["en_juego"],
                        d["id"] in self._perdidas, d.get("desconocido"), mando_cache.hay_base("frente", 360, modelo=d["modelo"])) for d in mandos),
                 actual, self.desde_pest, C["nombre"], C["tema"])
        if clave == self._clave_pest and not forzar:
            return
        cv, t = self.cv, "pest"
        cv.borrar(t)
        self.cajas_pestanas = {}
        x, y, h = 236, PESTANAS_Y, PESTANAS_H
        sobran = max(0, len(mandos) - self.CABEN_PEST)
        if actual != self._pest_vista:                  # otra tarjeta elegida: que se vea
            self._pest_vista = actual
            i = next((i for i, d in enumerate(mandos) if d["id"] == actual), 0)
            self.desde_pest = min(max(self.desde_pest, i - self.CABEN_PEST + 1), i)
        self.desde_pest = max(0, min(self.desde_pest, sobran))
        self._clave_pest = clave[:2] + (self.desde_pest,) + clave[3:]
        for d in mandos[self.desde_pest:self.desde_pest + self.CABEN_PEST]:
            w = self.ANCHO_PEST if d["id"] == actual else self.ANCHO_CORTA
            self.cajas_pestanas[d["id"]] = (x, y, x + w, y + h)
            self._tarjeta(d, x, y, w, h, d["id"] == actual)
            x += w + self.HUECO_PEST
        if self.desde_pest:
            self._mas_tarjetas(f"‹ +{self.desde_pest}", 236, y, h, -1)
        if sobran > self.desde_pest:
            self._mas_tarjetas(f"+{sobran - self.desde_pest} ›", x - self.HUECO_PEST, y, h, 1)
        # «+ Añadir mando»
        w = 300 if not mandos else self.ANCHO_MAS
        self.cajas_pestanas["otro"] = (x, y, x + w, y + h)
        r = 12 if C["tema"] != "plano" else 4
        entrar, salir = cv.capa_hover(x, y, w, h, r, C["hover"], 90, t)
        cv.rr(x, y, w, h, r, fill=None, outline=C["line2"], tags=t)
        if mandos:
            cv.tx(x + w / 2, y + h / 2, "+", 18, C["txt2"], "r", "mm", tags=t)
        else:
            cv.tx(x + w / 2, y + h / 2, "+  Añadir mando", 13, C["txt2"], anchor="mm", tags=t)
        cv.zona(t, x, y, x + w, y + h, self.anadir_mando, entrar, salir, onda=(r, C_ONDA(), 45))
        if C["tema"] != "tactil":
            cv.ln([(236, Y_CONTENIDO - 10), (PANEL_X - 16, Y_CONTENIDO - 10)], C["line"], tags=t)

    def _estado_tarjeta(self, d):
        """(texto, color del punto) de una tarjeta: rojo desconectado, amarillo modo normal, verde en juego."""
        hz = f" · {hz_nominal(d['hz'])} Hz" if d["hz"] else ""
        if d["id"] in self._perdidas:
            return "Sin respuesta", C["mal"]
        if d.get("desconocido"):
            return "Datos que no conozco", C["aviso"]
        if d["conexion"] == "sin_respuesta":
            return "Sin respuesta", C["aviso"]
        if d["conexion"] == "sin_mando":
            return "Desconectado", C["mal"]
        if d["en_juego"]:
            return "En juego" + hz, C["ok"]
        if d["conexion"] == "conectado":
            return "Conectado" + hz, C["ok"]
        return "Modo normal", C["aviso"]

    def _tarjeta(self, d, x, y, w, h, on):
        cv, t, m = self.cv, "pest", d["id"]
        r = 12 if C["tema"] != "plano" else 4
        if on:
            if C["tema"] != "plano":
                cv.brillo(x, y, w, h, r, C["acc"], 70, 8, tags=t)
            cv.rr(x, y, w, h, r, fill=C["card"] if C["tema"] != "plano" else C["acc_suave"], outline=C["acc"], ancho=1.5, tags=t)
        else:
            cv.rr(x, y, w, h, r, fill=C["card2"] if C["tema"] == "tactil" else C["bg"], outline=C["line"], tags=t)
        est, col = self._estado_tarjeta(d)
        ico = self._icono_mando(d["modelo"], 60 if on else 38)
        menu = lambda px, py: self.menu_tarjeta(m, px, py)      # noqa: E731
        if on:
            if ico:
                cv.poner(ico, x + 8, y + h / 2, anchor="w", tags=t)
            cv.tx(x + 74, y + 15, corto(cv, d["nombre"], w - 84), 13, C["txt"], "sb", "lm", tags=t)
            cv.circ(x + 77, y + 32, 3, fill=col, tags=t)
            cv.tx(x + 85, y + 32, est, 11, C["acc2"] if d["en_juego"] and m not in self._perdidas else C["txt2"], anchor="lm",
                  tags=t)
            cv.zona(t, x, y, x + w, y + h, None, al_clic_der=menu)
            return
        if ico:
            cv.poner(ico, x + 6, y + h / 2, anchor="w", tags=t)
        cv.circ(x + 53, y + h / 2, 3.5, fill=col, tags=t)
        lineas = _dos_lineas(cv, d["nombre"], w - 70)
        if d["en_juego"]:                              # quién juega se ve también en pequeño
            cv.tx(x + 63, y + 15, corto(cv, d["nombre"], w - 70, 11), 11, C["txt"], "sb", "lm", tags=t)
            cv.tx(x + 63, y + 31, "En juego", 11, C["acc2"], "sb", "lm", tags=t)
        elif len(lineas) == 1:
            cv.tx(x + 63, y + h / 2, lineas[0], 12, C["txt2"], "sb", "lm", tags=t)
        else:
            cv.tx(x + 63, y + 16, lineas[0], 12, C["txt2"], "sb", "lm", tags=t)
            cv.tx(x + 63, y + 30, lineas[1], 12, C["txt2"], "sb", "lm", tags=t)
        entrar, salir = cv.capa_hover(x, y, w, h, r, C["hover"], 90, t)
        cv.zona(t, x, y, x + w, y + h, lambda: self.elegir_pestana(m), entrar, salir, onda=(r, C_ONDA(), 45), al_clic_der=menu)

    def _mas_tarjetas(self, texto, borde, y, h, lado):
        """«+2 ›» / «‹ +2» sobre el borde de la barra: cuántas tarjetas no se ven a ese lado."""
        cv, t = self.cv, "pest"
        w = cv.ancho_texto(texto, 11, "sb") + 14
        x = borde + 4 if lado < 0 else borde - 4 - w
        cv.poner(cv.foto(("velo_pest", lado, h, C["bg"]), lambda: _velo_borde(50, h, lado)), borde if lado < 0 else borde - 50, y,
                 tags=t)
        cv.rr(x, y + h / 2 - 11, w, 22, 8, fill=C["card2"], outline=C["line2"], tags=t)
        cv.tx(x + w / 2, y + h / 2, texto, 11, C["txt"], "sb", "mm", tags=t)
        cv.zona(t, x - 4, y, x + w + 4, y + h, lambda: self._mover_pestanas(lado))

    def _mover_pestanas(self, paso):
        self.desde_pest = max(0, min(self.desde_pest + paso, max(0, len(self.e.orden()) - self.CABEN_PEST)))
        self.pestanas()

    def _icono_mando(self, m, ancho=60):
        """Dibujo pequeño del modelo m, sacado de su caché (el genérico mientras se prepara); None si aún no hay."""
        return dialogos.icono(self.cv, m, ancho)

    # ---------------------------------------------------------------- añadir, nombre y quitar
    def menu_tarjeta(self, m, x, y):
        """Clic derecho en una tarjeta."""
        ops = [("Cambiar nombre", lambda: self.renombrar_mando(m))]
        if self.e.modelo(m) == "generico" and "asistente" in PAGINAS_HECHAS:
            ops.append(("Decir qué botón es cada uno…", lambda: self.abrir_asistente(m)))
        self.menu(ops + [None, ("Quitar mando", lambda: self.quitar_mando(m), C["mal"])], x, y)

    def anadir_mando(self):
        if getattr(self.e, "ocupado", None) or not self.preguntar_guardar():
            return
        self.preparar_dibujos(*(a.modelo for a in self.e.nuevos()))
        clave = dialogos.anadir(self)
        i = self.e.anadir_mando(clave) if clave else None
        if i is None:
            return
        self.preparar_dibujos()
        self.lista_cambio("botones" if self.pagina == "ajustes" and len(self.e.orden()) == 1 else None)
        self.toast(f"«{self.e.nombre_de(i)}» añadido a tu lista.")
        if self.e.modelo(i) == "generico" and "asistente" in PAGINAS_HECHAS:
            self.ofrecer_asistente(i)

    def ofrecer_asistente(self, i):
        """Mando que no se conoce: con los botones que ya se dijeron de otro igual, o con el asistente."""
        otro = next((o for o in self.e.orden() if o != i and self.e.mapa(o) and self.e.cfg["mandos"][o]["vidpid"] ==
                     self.e.cfg["mandos"][i]["vidpid"]), None)
        if otro and avisos.confirmar(self, "Conocer tu mando", f"Es igual que «{self.e.nombre_de(otro)}».\n\n¿Usar los botones que ya "
                                                               "me dijiste de ese mando? Con «No» se los dices otra vez."):
            self.e.poner_mapa(i, dict(self.e.mapa(otro)))
            return self.dibujar_pagina()
        if dialogos.ofrecer_asistente(self, self.e.nombre_de(i)):
            self.abrir_asistente(i)

    def abrir_asistente(self, i):
        if i != self.e.pestana():
            self.elegir_pestana(i)
        if i == self.e.pestana():
            self.ir_a("asistente")

    def renombrar_mando(self, m):
        nuevo = dialogos.cambiar_nombre(self, self.e.nombre_de(m), self.e.de_fabrica(m))
        if nuevo is None:
            return
        self.e.renombrar(m, nuevo)
        self.lista_cambio()

    def quitar_mando(self, m):
        if getattr(self.e, "ocupado", None):
            return
        nombre, n = self.e.nombre_de(m), len(self.e.cfg["mandos"][m]["perfiles"])
        if not dialogos.quitar_mando(self, nombre, n):
            return
        if m == self.e.pestana():
            self.e.descartar()                          # sus cambios sin guardar se van con él
        self.e.quitar_mando(m)
        self._quitando = m, nombre                      # termina en otro hilo: lo recoge _tick

    def _mirar_quitado(self):
        """El mando que se estaba quitando ya no está (o no se pudo y sale el aviso de siempre)."""
        if getattr(self, "_quitando", None) and not self.e.estado()["ocupado"]:
            m, nombre = self._quitando
            self._quitando = None
            if m not in self.e.orden():
                self.lista_cambio(None if self.hay_mandos or self.pagina not in PAGINAS_MANDO else "ajustes")
                self.toast(f"«{nombre}» quitado de la lista.")

    def _mirar_dudas(self):
        """Un mando sin número de serie que puede ser una de las tarjetas: se pregunta una vez."""
        if avisos.abierto is not None or self.cv.modal or self.escondida or self._no_molestar() or self.e.estado()["ocupado"]:
            return
        for i, lista in self.e.dudas():
            vista = (i, tuple(sorted(a.clave for a in lista)))
            if vista in self._dudas_vistas:
                continue
            self._dudas_vistas.add(vista)
            self.root.after(1, lambda: self._preguntar_duda(i, lista))      # aparte: esperar la respuesta no para el refresco
            return

    def _preguntar_duda(self, i, lista):
        clave = dialogos.cual_es(self, i, lista)
        if clave and i in self.e.orden():
            self.e.es_este(i, clave)

    def lista_cambio(self, pagina=None):
        """La lista de mandos o un nombre cambió: se redibuja todo lo que lo enseña."""
        self.scroll_perfiles = 0
        for k in [k for k in self.cv.memoria if k not in ("menu_y",)]:
            del self.cv.memoria[k]
        self._clave_top = None
        self.barra_superior(self.e.estado())
        self.pestanas(forzar=True)
        if pagina and pagina != self.pagina:
            return self.ir_a(pagina)
        self.barra_lateral()
        self.dibujar_pagina()

    def elegir_pestana(self, m):
        """Clic en una pestaña: se configura ese mando (si hay cambios sin guardar, se pregunta antes)."""
        if m == self.e.pestana() or not self.preguntar_guardar():
            return
        if self.pagina == "asistente":              # el asistente es de ESE mando: se sale (lo hecho queda guardado)
            self.pagina_obj.salir()
            self.pagina = "botones"
        if self.pagina in ("movimiento", "tactil") and self.pagina not in apartados_mando(self.e.modelo(m)):
            self.pagina = "botones"                 # ese mando no lo tiene
        self.quitar_toast()
        self.e.elegir_pestana(m)
        self.scroll_perfiles = 0
        for k in [k for k in self.cv.memoria if k not in ("menu_y",)]:
            del self.cv.memoria[k]
        self._clave_top = None
        self.barra_superior(self.e.estado())
        self.pestanas(forzar=True)
        self.barra_lateral()
        self.dibujar_pagina()

    # ================================================================================ menú lateral
    def barra_lateral(self):
        cv, t = self.cv, "lat"
        cv.borrar(t)
        linea = cv.ln([(LAT, TOP + 1), (LAT, cv.extension()[3])], C["line"], tags=(t, "lat_fondo"))
        if C["tema"] == "tactil":
            cv.itemconfigure(linea, state="hidden")
        y = 72                               # (2 px más arriba y huecos de 2: caben 3 perfiles con Drivers arriba)
        y_activo = None
        del_mando = apartados_mando(self.e.modelo())
        self.paso_menu = PASO_CORTO if len(del_mando) > 8 else PASO_MENU
        for cab, claves in GRUPOS:
            if cab:
                if cab == "mando":
                    claves = del_mando
                    cab = "Mando · " + corto(cv, self.e.nombre_de(self.e.pestana()), 130, 12) if self.hay_mandos else "Mando"
                cv.tx(24, y + 6, cab, 12, C["txt3"], "sb", "lm", tags=t)
                y += 18
            for clave in claves:
                if clave == ("botones" if self.pagina == "asistente" else self.pagina):
                    y_activo = y
                self._item_menu(clave, y)
                y += self.paso_menu
            y += 2
        # la marca del menú se desliza desde la pantalla anterior hasta la nueva
        antes = cv.memoria.get("menu_y")
        cv.memoria["menu_y"] = y_activo
        cv.tag_raise("menu_act", "lat_fondo")      # la marca va por debajo de los textos e iconos (al deslizarse no los tapa)
        if antes is not None and y_activo is not None and antes != y_activo:
            cv.move("menu_act", 0, antes - y_activo)
            cv.mover_animado("menu_act", 0, y_activo - antes, 260, suave, clave="menu_act")
        # perfiles
        cv.ln([(20, y), (LAT - 20, y)], C["line"], tags=t)
        y += 12
        de = corto(cv, self.e.nombre_de(self.e.pestana()), 115, 12) if self.hay_mandos else "tu mando"
        cv.tx(24, y, f"Perfiles de {de}", 12, C["txt3"], "sb", "lm", tags=t)
        self.y_perfiles = y + 12
        self.lista_perfiles()
        cv.boton(12, H - 44, 94, 30, "+ Nuevo", "sec", 12, al_clic=self.nuevo_perfil, tags=t)
        cv.boton(114, H - 44, 94, 30, "Exportar", "sec", 12, tags=t, al_clic=lambda: pag_ajustes.exportar_activo(self) if self.hay_mandos
                 else self.toast(SIN_MANDOS))

    def _item_menu(self, clave, y):
        cv, t = self.cv, "lat"
        on = clave == ("botones" if self.pagina == "asistente" else self.pagina)
        if clave in PAGINAS_MANDO and not self.hay_mandos:      # sin mandos: en gris
            gris = mezcla(C["txt3"], C["bg"], 0.55)
            cv.icono(clave, 40, y + self.paso_menu / 2 - 1, gris, tags=t)
            cv.tx(62, y + self.paso_menu / 2 - 1, PAGINAS[clave][0], 14, gris, anchor="lm", tags=t)
            cv.zona(t, 12, y, 208, y + self.paso_menu - 2, lambda: self.toast(SIN_MANDOS))
            return
        h = self.paso_menu - 2
        if on:
            ta = (t, "menu_act")
            if C["tema"] == "tactil":                     # pieza en relieve
                cv.rr(12, y, 196, h, 12, fill=C["card"], tags=ta)
            elif C["tema"] == "instrumento":              # luz morada que se apaga hacia la derecha + raya a la izquierda
                cv.poner(cv.foto(("menu_luz", C["acc"], C["nombre"], h), lambda: _luz_menu(196, h)), 12, y, tags=ta)
                cv.brillo(0, y + 6, 3, h - 12, 1.5, C["acc"], 200, 4, tags=ta)
                cv.rr(0, y + 6, 3, h - 12, 1.5, fill=C["acc"], tags=ta)
            else:                                         # recuadro ámbar
                cv.rr(12, y, 196, h, 4, fill=C["acc_suave"], outline=C["acc"], tags=ta)
        else:
            entrar, salir = cv.capa_hover(12, y, 196, h, 11, C["hover"], 255, t)
        col_ico = C["acc2"] if on else C["txt2"]
        if on and C["tema"] != "plano":
            cv.brillo(32, y + h / 2 - 8, 16, 16, 8, C["acc"], 90, 4, tags=(t, "menu_act"))
        cv.icono(clave if clave != "ajustes" else "ajustes", 40, y + h / 2, col_ico, tags=t)
        col_txt = (C["acc2"] if C["tema"] == "plano" else C["txt"]) if on else C["txt2"]
        nombre = "Vibración y luz" if clave == "vibracion" and "luz" in modelos.ficha(self.e.modelo()).extras else PAGINAS[clave][0]
        cv.tx(62, y + h / 2, nombre, 14, col_txt, "sb" if on else "r", "lm", tags=t)
        if clave in NUEVOS:
            cv.rr(150, y + h / 2 - 9, 46, 18, 9, fill=C["card2"], outline=C["acc"] if on else C["line2"], tags=t)
            cv.tx(173, y + h / 2, "NUEVO", 9, C["acc2"], "b", "mm", tags=t)
        if clave == "drivers" and self.est_drivers and drivers.hay_aviso(self.est_drivers):
            cv.circ(190, y + h / 2, 4.5, fill=C["mal"], tags=(t, "punto_drivers"))
        if not on:
            hund = cv._tag_hundir()
            cv.addtag_enclosed(hund, 10, y - 2, 210, y + h + 2)
            cv.zona((t, hund), 12, y, 208, y + h, lambda: self.ir_a(clave), entrar, salir,
                    onda=(11, C_ONDA(), 45), hundir=hund)

    def lista_perfiles(self):
        cv, t = self.cv, "perf"
        cv.borrar(t)
        y0, y1 = self.y_perfiles, H - 54
        nombres = self.e.perfiles() if self.hay_mandos else []
        caben = max(1, (y1 - y0) // 37)
        self.scroll_perfiles = max(0, min(self.scroll_perfiles, len(nombres) - caben))
        actual = self.e.perfil()
        y = y0
        for nombre in nombres[self.scroll_perfiles:self.scroll_perfiles + caben]:
            on = nombre == actual
            if on:
                cv.rr(12, y, 196, 34, 10, fill=C["acc_suave"] if C["tema"] != "tactil" else C["hundido"],
                      outline=C["line2"], tags=t)
            else:
                entrar, salir = cv.capa_hover(12, y, 196, 34, 10, C["hover"], 255, t)
            if on and C["tema"] != "plano":
                cv.brillo(26, y + 13, 8, 8, 4, C["acc"], 200, 4, tags=t)
            if C["tema"] == "plano":
                cv.rr(26, y + 13, 8, 8, 1, fill=C["acc"] if on else None, outline=C["acc_borde"] if on else C["line2"],
                      ancho=1.5, tags=t)
            else:
                cv.circ(30, y + 17, 4, fill=C["acc"] if on else C["line2"], tags=t)
            juego = (self.e.juegos() if hasattr(self.e, "juegos") else {}).get(nombre)
            if juego:                       # perfil automático: debajo, con qué juego se abre
                cv.tx(44, y + 11, nombre, 13, C["txt"] if on else C["txt2"], "sb" if on else "r", "lm", tags=t)
                cv.tx(44, y + 26, "⚡ " + juego.get("nombre", juego["exe"]), 10, C["acc2"], "sb", "lm", tags=t)
            else:
                cv.tx(44, y + 17, nombre, 13, C["txt"] if on else C["txt2"], "sb" if on else "r", "lm", tags=t)
            der = None if nombre == "Normal" else (lambda px, py, n=nombre: self.menu_quitar_perfil(n, px, py))
            if not on:
                cv.zona(t, 12, y, 208, y + 34, lambda n=nombre: self.elegir_perfil(n), entrar, salir,
                        onda=(10, C_ONDA(), 45), al_clic_der=der)
            elif der:                       # el activo no se elige otra vez, pero sí se puede quitar
                cv.zona(t, 12, y, 208, y + 34, None, al_clic_der=der)
            y += 37
        if len(nombres) > caben:            # indicador de que hay más (con la rueda se mueve)
            total = y1 - y0 - 4
            alto = max(16, total * caben / len(nombres))
            pos = (total - alto) * self.scroll_perfiles / max(1, len(nombres) - caben)
            cv.rr(212, y0 + pos, 3, alto, 1.5, fill=C["line2"], tags=t)

    def _rueda(self, e):
        if self.cv.modal:
            return
        if getattr(self, "_menu_largo", None):     # con un menú largo abierto, la rueda fuera de él no hace nada
            return "break"
        ex, ey = self.cv._xy(e)
        if LAT <= ex < PANEL_X and PESTANAS_Y <= ey <= PESTANAS_Y + PESTANAS_H:
            self._mover_pestanas(-1 if e.delta > 0 else 1)
        elif ex < LAT and ey >= self.y_perfiles:
            self.scroll_perfiles += -1 if e.delta > 0 else 1
            self.lista_perfiles()
        elif ex >= LAT and self.pagina_obj:
            self.pagina_obj.rueda(ex, ey, e.delta > 0)

    # ================================================================================ drivers
    def leer_drivers(self):
        """Estado de HidHide / ViGEmBus (drivers.estado); None si no se pudo leer (no se molesta al usuario)."""
        antes = getattr(self, "est_drivers", None)
        try:
            self.est_drivers = drivers.estado()
        except Exception:
            self.est_drivers = None
        aviso = lambda est: bool(est) and drivers.hay_aviso(est)      # noqa: E731
        if hasattr(self, "y_perfiles") and aviso(antes) != aviso(self.est_drivers):
            self.barra_lateral()                     # el punto rojo del menú, al día
        return self.est_drivers

    def instalar_drivers(self, claves):
        """Instala en segundo plano (un permiso de Windows). Mientras tanto, otro clic no hace nada."""
        if self.instalando or not claves:
            return
        self.instalando, self._res_instalar = list(claves), None

        def hilo():
            try:
                r = drivers.instalar(list(claves))
            except Exception:
                r = 1
            self._res_instalar = ("hecho", r)
        threading.Thread(target=hilo, daemon=True).start()
        self._redibujar_drivers()
        self.root.after(200, self._mirar_instalacion)

    def _mirar_instalacion(self):
        if not self._res_instalar:
            self.root.after(200, self._mirar_instalacion)
            return
        r, claves = self._res_instalar[1], self.instalando
        self.instalando, self._res_instalar = [], None
        if r == 10:                                  # (código antiguo: sin decir cuál)
            self.reiniciar.update(claves)
        elif r in (11, 12, 13):                      # 10 + 1 HidHide + 2 ViGEmBus
            self.reiniciar.update(c for c, b in (("hidhide", 1), ("vigem", 2)) if (r - 10) & b)
        est = self.leer_drivers()
        self._redibujar_drivers()
        if r in (10, 11, 12, 13):
            self.toast(TEXTO_INSTALAR[10])
        elif r == 0 and est and set(drivers.falta(est)) & set(claves):
            self.toast(TEXTO_NO_APARECE)             # el instalador dijo «bien» pero el driver no está
        else:
            self.toast(TEXTO_INSTALAR.get(r, TEXTO_INSTALAR[1]))
            if r == 0 and not self.hay_mandos and self.pagina == "drivers":
                self.ir_a("ajustes")                 # la primera vez: el paso siguiente es el mando

    def _redibujar_drivers(self):
        self.barra_lateral()
        if self.pagina == "drivers":
            self.dibujar_pagina()

    # ================================================================================ página
    def dibujar_pagina(self):
        cv, t = self.cv, "pag"
        cv.borrar(t)
        self._fotos_pagina.clear()
        if self.pagina_obj:
            self.pagina_obj.salir()
            self.pagina_obj = None
        self._bloq_antes = self.bloqueado
        if self.pagina in ("movimiento", "tactil") and self.pagina not in apartados_mando(self.e.modelo()):
            self.pagina = "botones"
        if self.pagina in PAGINAS_HECHAS:
            self.pagina_obj = PAGINAS_HECHAS[self.pagina](self)
            self.pagina_obj.dibujar()
            self._franja_sin_probar()
            cv.tag_raise("toast")
            cv.tag_raise("aviso_con")
            cv.aplanar_luego()
            return
        _, titulo, sub, titulo_panel, fase = PAGINAS[self.pagina]
        pagina_base.titulo(cv, titulo, sub)

        # centro: el mando (sacado de la caché)
        self.dibujar_mando()

        # aviso de fase
        cx = (LAT + PANEL_X) / 2
        msg = f"Esta pantalla se hace en la fase {fase}."
        w = cv.ancho_texto(msg, 13, "sb") + 40
        cv.rr(cx - w / 2, H - 92, w, 36, 18, fill=C["card"], outline=C["line"], tags=t)
        cv.tx(cx, H - 74, msg, 13, C["txt2"], "sb", "mm", tags=t)

        # panel derecho
        X0, pw, ph = PANEL_X, PANEL_W, H - 80 - 16
        cv.rr(X0, 80, pw, ph, 18, fill=C["panel"], outline=C["line"], tags=t)
        cv.tx(X0 + 20, 98, titulo_panel, 18, C["txt"], "b", tags=t)
        cv.tx(X0 + 20, 126, "Los ajustes aparecerán aquí.", 12, C["txt2"], tags=t)
        cv.ln([(X0 + 20, 154), (X0 + pw - 20, 154)], C["line"], tags=t)
        for i in range(4):                                  # huecos de ejemplo
            cv.rr(X0 + 20, 172 + i * 62, pw - 40, 46, 12, fill=C["card"], outline=C["line"], tags=t)
        cv.boton(X0 + 20, 80 + ph - 56, 140, 40, "Restablecer", "sec", tags=t,
                 al_clic=lambda: self.toast(f"Llega en la fase {fase}."))
        cv.boton(X0 + 172, 80 + ph - 56, 152, 40, "Guardar", "pri", tags=t,
                 al_clic=lambda: self.toast(f"Llega en la fase {fase}."))

    def _franja_sin_probar(self):
        """«Sin probar con mando real» junto al título. Si no cabe entera, en corto."""
        f = modelos.ficha(self.e.modelo())
        if f.probado or f.modelo == "generico" or not self.hay_mandos or self.pagina not in PAGINAS_MANDO:
            return
        cv = self.cv
        titulo = next((i for i in cv.find_withtag("pag") if cv.type(i) == "text" and cv.coords(i)[:2] == [250, Y_CONTENIDO - 4]), None)
        if titulo is None:
            return
        x = cv.bbox(titulo)[2] + 22
        y = Y_CONTENIDO - 1
        otros = [cv.bbox(i)[0] for i in cv.find_overlapping(x, y + 2, PANEL_X - 20, y + 24) if "pag" in cv.gettags(i) and cv.bbox(i)]
        hueco = min([PANEL_X - 16] + [o for o in otros if o > x - 10]) - 10 - x
        raro = next((d.get("desconocido") for d in self.e.mandos() if d["id"] == self.e.pestana()), False)
        partes = [("⚠ Sin probar con mando real · ", "sb"), ("debería ir bien", "r"), ("   ", "r"), ("¿Qué es?", "sb")]
        if raro:
            partes = [("⚠ Este mando manda datos que no conozco", "sb"), ("   ", "r"), ("¿Qué es?", "sb")]
        if sum(cv.ancho_texto(s, 12, p) for s, p in partes) + 28 > hueco:
            partes = [("⚠ Sin probar", "sb"), ("   ", "r"), ("¿Qué es?", "sb")]
        w = sum(cv.ancho_texto(s, 12, p) for s, p in partes) + 28
        t = ("pag", "franja")
        cv.rr(x, y, w, 28, 10, fill=mezcla(C["aviso"], C["bg"], 0.8), tags=t)
        px = x + 14
        for s, p in partes:
            cv.tx(px, y + 14, s, 12, C["aviso"], p, "lm", tags=t)
            px += cv.ancho_texto(s, 12, p)
        cv.ln([(px - cv.ancho_texto("¿Qué es?", 12, "sb"), y + 21), (px, y + 21)], C["aviso"], 1, tags=t)
        cv.zona(t, x, y, x + w, y + 28, lambda: avisos.informar(
            self, "Datos que no conozco" if raro else "Sin probar con mando real", TEXTO_DESCONOCIDO if raro else TEXTO_SIN_PROBAR))

    def dibujar_mando(self):
        cv, t = self.cv, "pag"
        cv.delete("mando")
        cx = (LAT + PANEL_X) / 2
        if not mando_cache.hay_base("frente", ANCHO_MANDO):
            cv.tx(cx, 330, "Preparando el dibujo del mando…", 13, C["txt3"], anchor="mm", tags=(t, "mando"))
            if not self._mando_pendiente:
                self._mando_pendiente = True
                self.root.after(400, self._reintentar_mando)
            return
        im, self.anclas = mando_cache.base("frente", ANCHO_MANDO)
        foto = mando_cache.foto_tk(im)
        self._fotos_pagina.append(foto)
        self.mando_xy = (cx - im.width / 2, 190)
        cv.poner(foto, *self.mando_xy, tags=(t, "mando"))

    def _reintentar_mando(self):
        self._mando_pendiente = False
        self.dibujar_mando()

    # ================================================================================ acciones
    def ir_a(self, clave):
        self.quitar_toast()                  # el aviso corto es de la pantalla anterior
        self._ult_actividad = time.monotonic()
        cambia, self.pagina = clave != self.pagina, clave
        self.e.guardar_ui(escribir=False, pagina=clave)      # al disco un poco después (no frena el cambio)
        if getattr(self, "_id_guardar_ui", None):
            self.root.after_cancel(self._id_guardar_ui)
        self._id_guardar_ui = self.root.after(800, self.e.guardar_ui)
        for k in [k for k in self.cv.memoria if k not in ("menu_y", "tipo_juego") and not
                  (isinstance(k, tuple) and k[:3] == ("seg", 672, 13))]:
            del self.cv.memoria[k]           # otra pantalla: sus interruptores no vienen «de» los de la anterior
        # fundido: una foto de la pantalla vieja se desvanece encima de la nueva, que ya está debajo entera (la
        # transparencia la pone Windows: no obliga a redibujar). La marca del menú se desliza a la vez
        # (si vas saltando de una a otra más rápido que el fundido, la siguiente sale al instante)
        deprisa = bool(self._tapa and self._tapa.t)
        if deprisa:
            self._tapa.quitar()
        tapa = pinta.Tapa(self.cv, (LAT + 2, TOP + 1, W, H)) if cambia and not deprisa and not self.escondida else None
        self._tapa = tapa
        self.barra_lateral()
        self.dibujar_pagina()
        if tapa and tapa.t:
            self.root.update_idletasks()
            tapa.desvanecer(FUNDIDO_MS)
            self.cv.aplanar_luego(FUNDIDO_MS + 80)      # al acabar el fundido, el fondo quieto en una imagen
        # (el botón de la Ranura cambia entre mando y teclado/ratón: lo ve _tick, que lo lleva en su clave)

    def cambiar_tema(self):
        """La luna: oscuro ↔ claro, dentro del tema elegido."""
        self.poner_tema(C["tema"], "claro" if C["nombre"] == "oscuro" else "oscuro")

    def poner_tema(self, nombre, modo):
        tapa = pinta.Tapa(self.cv) if not self.escondida else None    # foto del tema viejo encima
        tema.poner_tema(nombre, modo)
        tema.ajustar_letras()
        self.e.guardar_ui(tema=nombre, modo=modo)
        self.cv.memoria.clear()
        self.construir()
        if tapa:
            tapa.desvanecer(300)                     # el tema nuevo aparece debajo con un fundido suave
        carga.preparar_luego(self.root)              # la tarjeta de carga del tema nuevo, para la próxima vez

    def poner_tipo(self, tipo):
        # también en modo normal: se guarda y vale al aplicar la Ranura
        self.e.poner_tipo(tipo)
        self._clave_top = None

    def preguntar_guardar(self):
        """Si hay cambios sin guardar, pregunta. Devuelve False si el usuario cancela."""
        if not self.e.sin_guardar():
            return True
        r = avisos.si_no_cancelar(self, "Cambios sin guardar",
                                  f"Hay cambios sin guardar en el perfil «{self.e.perfil()}».\n\n"
                                  "¿Guardarlos antes de seguir?")
        if r is None:
            return False
        if r:
            self.e.guardar()
        else:
            self.e.descartar()
        return True

    def elegir_perfil(self, nombre):
        if self.bloqueado:
            return self.toast(AVISO_NORMAL)
        if nombre == self.e.perfil() or not self.preguntar_guardar():
            return
        self.e.elegir_perfil(nombre)
        self.lista_perfiles()
        self._clave_top = None
        self.dibujar_pagina()

    def nuevo_perfil(self):
        if not self.hay_mandos:
            return self.toast(SIN_MANDOS)
        if self.bloqueado:
            return self.toast(AVISO_NORMAL)
        if len(self.e.perfiles()) >= 8:
            return self.toast("Máximo 8 perfiles.")
        if not self.preguntar_guardar():
            return
        self.e.nuevo_perfil()
        self.scroll_perfiles = len(self.e.perfiles())
        self.lista_perfiles()
        self._clave_top = None
        self.dibujar_pagina()

    def menu_quitar_perfil(self, nombre, x, y):
        """Clic derecho en un perfil creado por el usuario → «Abrir con un juego…» y «Quitar perfil». «Normal» no lleva
        menú (es al que se vuelve al cerrar el juego)."""
        if nombre == "Normal":
            return
        ops = [("Abrir con un juego…", lambda: self.elegir_juego(nombre))]
        juego = self.e.juegos().get(nombre) if hasattr(self.e, "juegos") else None
        if juego:
            ops.append((f"Quitar el juego ({juego.get('nombre', juego['exe'])})", lambda: self.quitar_juego(nombre)))
        ops += [None, ("Quitar perfil", lambda: self.quitar_perfil(nombre))]
        self.menu(ops, x, y)

    # ----------------------------------------------------------------- perfil automático por juego
    def elegir_juego(self, nombre):
        """Elegir el juego (un programa abierto o un .exe del PC) que activa el perfil «nombre»."""
        programas = juegos.programas_con_ventana()
        actual = (self.e.juegos().get(nombre) or {}).get("exe")
        opciones = [(exe, titulo or exe, f"{exe} · abierto") for exe, titulo in programas]
        if actual and all(o[0].lower() != actual.lower() for o in opciones):
            j = self.e.juegos()[nombre]
            opciones.insert(0, (actual, j.get("nombre", actual), f"{actual} · el de ahora"))
        elegido = avisos.elegir_de_lista(
            self, "Perfil automático", f"¿Con qué juego se activa «{nombre}»?\n\nAl abrir ese juego, la app cambia "
            f"sola a este perfil. Al cerrarlo, vuelve a «Normal».", opciones, inicial=actual)
        if not elegido:
            return
        titulo = next((o[1] for o in opciones if o[0] == elegido), "")
        juego = {"exe": elegido, "nombre": juegos.nombre_bonito(elegido, titulo if titulo != elegido else "")}
        if self.e.poner_juego(nombre, juego):
            self._t_juegos = 0                       # que lo mire ya
            self.lista_perfiles()
            self.toast(f"«{nombre}» se activará al abrir {juego['nombre']}.")

    def quitar_juego(self, nombre):
        if self.e.poner_juego(nombre, None):
            autos = self.__dict__.get("_auto_juego", {})
            if autos.get(self.e.pestana(), ("",))[0] == nombre:
                del autos[self.e.pestana()]
            self.lista_perfiles()
            self.toast(f"«{nombre}» ya no se activa solo con un juego.")

    JUEGOS_CADA = 1.5                    # cada cuánto se mira si se abrió o cerró un juego (s)

    def _vigilar_juegos(self):
        """Perfil automático, cada mando por su cuenta: al abrirse un juego con perfil, ese mando cambia a él; al cerrarse,
        vuelve a «Normal» (si sigue en ese perfil). Solo en los cambios: si eliges otro a mano mientras juegas, se respeta."""
        ahora = time.monotonic()
        if ahora - getattr(self, "_t_juegos", 0) < self.JUEGOS_CADA or not hasattr(self.e, "juegos"):
            return
        self._t_juegos = ahora
        autos = self.__dict__.setdefault("_auto_juego", {})   # {mando: (perfil, juego)} que puso la app
        de = {m: self.e.juegos(m) for m in self.e.orden()}
        for m in [m for m in autos if m not in de]:           # se quitó ese mando
            del autos[m]
        if not any(de.values()) and not autos:
            return
        if getattr(self.cv, "modal", None):                   # hay un aviso abierto: luego
            return
        abiertos = juegos.procesos_abiertos()
        for m, js in de.items():
            activo = self.e._mando(m)["perfil"]
            if m in autos:
                perfil, j = autos[m]
                if j["exe"].lower() in abiertos:
                    continue                                  # sigue jugando
                del autos[m]
                if activo == perfil and "Normal" in self.e._mando(m)["perfiles"]:
                    self._cambiar_solo(m, "Normal", f"Se cerró {j.get('nombre', j['exe'])}: vuelve el perfil «Normal».")
                continue
            for perfil, j in js.items():
                if j["exe"].lower() not in abiertos:
                    continue
                if activo == perfil or self._cambiar_solo(m, perfil, f"{j.get('nombre', j['exe'])} abierto: perfil «{perfil}»."):
                    autos[m] = (perfil, j)
                break
            else:
                if m == self.e.pestana():
                    self._aviso_juego = None

    def _cambiar_solo(self, m, perfil, texto):
        if m != self.e.pestana():                             # un mando que no está abierto: solo cambia el suyo
            self.e.poner_perfil_de(m, perfil)
            self.toast(f"{self.e.nombre_de(m)}: {texto}")
            return True
        if self.e.sin_guardar():
            if getattr(self, "_aviso_juego", None) != perfil:
                self._aviso_juego = perfil
                self.toast(f"Hay cambios sin guardar: guárdalos o restablécelos y cambio al perfil «{perfil}».")
            return False
        self._aviso_juego = None
        self.e.elegir_perfil(perfil)
        self.lista_perfiles()
        self._clave_top = None
        self.dibujar_pagina()
        self.toast(texto)
        return True

    def quitar_perfil(self, nombre):
        if self.bloqueado:
            return self.toast(AVISO_NORMAL)
        if nombre == "Normal" or nombre not in self.e.perfiles():
            return
        if not avisos.confirmar(self, "Borrar perfil", f"¿Quitar el perfil «{nombre}»?\n\n"
                                                        "Se borra con todos sus ajustes y no se puede deshacer."):
            return
        if self.e.borrar_perfil(nombre):
            self.lista_perfiles()
            self._clave_top = None
            self.dibujar_pagina()
            self.toast(f"Perfil «{nombre}» quitado.")

    def cerrar(self):
        if self.preguntar_guardar():
            self.e.guardar_ui()                 # la pantalla en la que estaba (se escribe con retraso)
            self.root.destroy()

    # ================================================================================ bandeja (icono junto al reloj)
    def usar_bandeja(self, bandeja):
        """La X esconde la ventana (el mando sigue funcionando); doble clic en el icono la
        abre; clic derecho → «Abrir aplicación» / «Salir». Salir apaga todo (y el mando vuelve a modo normal)."""
        self.bandeja = bandeja
        self.root.protocol("WM_DELETE_WINDOW", self.esconder)
        self._leer_bandeja()

    def mostrar(self):
        self.root.deiconify()
        self._maximizar()                    # vuelve de la bandeja siempre maximizada
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.focus_force()
        self._al_frente()
        self._subir_aviso()
        self.root.after(100, self._fin_topmost)

    def _fin_topmost(self):
        """Quita el «siempre encima» de un momento y vuelve a subir el aviso abierto: si no, la ventana de la app
        quedaba ENCIMA de su propia pregunta (p. ej. «Cambios sin guardar» de Salir) y parecía colgada."""
        try:
            self.root.attributes("-topmost", False)
        except tk.TclError:
            return
        self._subir_aviso()

    def _subir_aviso(self):
        a = avisos.abierto                   # un aviso esperando respuesta: el velo y el aviso, por encima de la app
        if a is None:
            return
        try:
            if a.velo:
                a.velo.t.lift()
            a.top.lift()
            a.top.focus_force()
        except (tk.TclError, AttributeError):
            pass

    def _al_frente(self):
        """Pone la ventana DELANTE de verdad. Windows no deja que un programa en segundo plano se ponga delante solo
        (con «Salir» del icono, la pregunta de cambios sin guardar se quedaba detrás de otras ventanas y parecía que
        la app no respondía); unirse un momento a la entrada de la ventana de delante sí lo permite."""
        if sys.platform != "win32":
            return
        try:
            import ctypes.wintypes as wt
            u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
            u32.GetParent.argtypes = [wt.HWND]
            u32.GetParent.restype = wt.HWND
            u32.GetForegroundWindow.restype = wt.HWND
            u32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.c_void_p]
            self.root.update_idletasks()
            h = u32.GetParent(self.root.winfo_id())
            fg = u32.GetForegroundWindow()
            if not h or fg == h:
                return
            t_fg = u32.GetWindowThreadProcessId(fg, None) if fg else 0
            t_yo = k32.GetCurrentThreadId()
            unido = bool(t_fg and t_fg != t_yo and u32.AttachThreadInput(t_yo, t_fg, True))
            try:
                u32.BringWindowToTop(h)
                u32.SetForegroundWindow(h)
            finally:
                if unido:
                    u32.AttachThreadInput(t_yo, t_fg, False)
        except Exception:
            pass

    def salir(self):
        """«Salir» del icono: si hay cambios sin guardar, enseña la ventana y pregunta. Si ya hay un aviso abierto
        (p. ej. esa misma pregunta, con la ventana escondida), solo enseña la ventana para poder contestarlo."""
        if avisos.abierto is not None:
            return self.mostrar()
        if self.e.sin_guardar():
            self.mostrar()
        if not self.preguntar_guardar():
            return
        self.e.guardar_ui()
        self.root.destroy()

    def esconder(self):
        if avisos.abierto is not None:       # con un aviso abierto no se esconde (se quedaría esperando sin verse)
            return
        self.root.withdraw()

    def _leer_bandeja(self):
        # se vuelve a programar ANTES de atender las órdenes: «Salir» puede quedarse esperando una respuesta y, mientras,
        # el icono tiene que seguir respondiendo (si no, «Abrir» y «Salir» dejaban de hacer nada)
        try:
            self.root.after(100, self._leer_bandeja)
        except tk.TclError:                  # ya se cerró («Salir»)
            return
        try:
            while True:
                orden = self.bandeja.ordenes.get_nowait()
                if orden == "abrir":
                    self.mostrar()
                elif orden == "salir":
                    self.salir()
        except Exception:
            pass

    @property
    def escondida(self):
        return self.root.state() == "withdrawn"

    def menu_perfiles(self):
        if not self.hay_mandos:
            return self.toast(SIN_MANDOS)
        if self.bloqueado:
            return self.toast(AVISO_NORMAL)
        actual = self.e.perfil()
        ops = [(("●  " if n == actual else "     ") + n, lambda n=n: self.elegir_perfil(n)) for n in self.e.perfiles()]
        self.menu(ops + [None, ("＋  Nuevo perfil", self.nuevo_perfil)], 330, 52)

    def menu(self, opciones, x, y):
        """Menú emergente en (x, y) de la ventana: opciones = [(texto, función)] (None = separador).
        Un clic lo abre y otro clic en el mismo desplegable lo cierra: el menú de Windows se cierra con ese clic y el
        clic llega después al desplegable; si llega justo al cerrarse (y es el mismo menú), no se vuelve a abrir."""
        clave = (int(x), int(y))
        cerrado = getattr(self, "_menu_cerrado", None)
        self._menu_cerrado = None
        if cerrado and cerrado[0] == clave and time.perf_counter() - cerrado[1] < 0.35:
            return
        if menu_largo.es_largo(opciones):            # lista larga: cuadro recortado con rueda (menu_largo.py)
            self.ultimo_menu = opciones
            if not getattr(self, "sin_menus", False):
                ox, oy = self.origen()
                self._menu_largo = menu_largo.MenuLargo(self.root, opciones)
                try:
                    self._menu_largo.abrir(ox + int(x), oy + int(y))   # espera aquí hasta que se cierra
                finally:
                    self._menu_largo = None
            return
        m = tk.Menu(self.root, tearoff=0, bg=C["card"], fg=C["txt"], activebackground=C["acc"],
                    activeforeground=C["blanco"], font=F(13), bd=0, relief="flat")
        for o in opciones:
            if o is None:
                m.add_separator()
            else:
                m.add_command(label=o[0], command=o[1], **({"foreground": o[2]} if len(o) > 2 else {}))
        self.ultimo_menu = opciones                  # para las pruebas
        if not getattr(self, "sin_menus", False):
            ox, oy = self.origen()
            try:
                m.tk_popup(ox + int(x), oy + int(y))     # en Windows espera aquí hasta que el menú se cierra
            finally:
                m.grab_release()
            self._menu_cerrado = (clave, time.perf_counter())

    def toast(self, texto, accion=None, boton=""):
        """Aviso breve abajo en el centro; se va solo a los ~2 s (y al cambiar de pantalla).
        Con `accion`, lleva un botón `boton` a la derecha y dura 10 s (da tiempo a pulsarlo)."""
        cv, t = self.cv, "toast"
        cv.borrar(t)
        if self._toast_id:
            self.root.after_cancel(self._toast_id)
        wb = cv.ancho_texto(boton, 12, "sb") + 28 if accion else 0
        w = min(cv.ancho_texto(texto, 13, "sb") + 44 + (wb + 10 if accion else 0), PANEL_X - LAT - 40)
        cx = (LAT + PANEL_X) / 2
        y = H - 150
        cv.brillo(cx - w / 2, y, w, 40, 20, "#000000", 120, 10, tags=t)
        cv.rr(cx - w / 2, y, w, 40, 20, fill=C["panel"], outline=C["acc"], ancho=1.2, tags=t)
        tx = cx - (wb + 10) / 2 if accion else cx
        cv.create_text(tx, y + 20, text=texto, font=F(13, "sb"), fill=C["txt"], width=w - 30 - (wb + 10 if accion else 0),
                       tags=t)
        if accion:
            def pulsar():
                self.quitar_toast()
                accion()
            cv.boton(cx + w / 2 - wb - 8, y + 6, wb, 28, boton, "pri", tam=12, al_clic=pulsar, tags=t)
        cv.tag_raise(t)
        # entra desde abajo con un pequeño rebote; se va bajando un poco (más rápido que al entrar)
        cv.move(t, 0, 18)
        cv.mover_animado(t, 0, -18, 280, muelle, clave="toast")

        def irse():
            self._toast_id = None
            cv.mover_animado(t, 0, 14, 160, lambda s: s * s, clave="toast", fin=lambda: cv.borrar(t))
        self._toast_id = self.root.after(10000 if accion else 2000, irse)

    def quitar_toast(self):
        if self._toast_id:
            self.root.after_cancel(self._toast_id)
            self._toast_id = None
        anim = self.cv._anims.pop("toast", None)
        if anim:
            self.cv.after_cancel(anim)       # el mismo que la pidió: con root, luego la ventana no se cierra
        self.cv.borrar("toast")

    # ================================================================================ refresco
    def _tick(self):
        st = self.e.estado()
        self._perdidas = st.get("perdidas") or {}
        clave = (st["conexion"], st["ranura"], st["fuente"], hz_nominal(st["hz"]) if st["hz"] else 0, st["tipo"],
                 st["ocupado"], self.e.perfil(), self.pagina in PAGINAS_KBM, C["nombre"], st.get("juega"),
                 self.e.pestana(), self.e.nombre_de(self.e.pestana()), self.e.bateria(self.e.pestana()), tuple(sorted((m, int(s)) for m, s in self._perdidas.items())))
        for tipo, m, nombre, _hora in getattr(self.e, "eventos_conexion", lambda: [])():
            self.aviso_conexion(tipo, m, nombre)
        if clave != self._clave_top:
            self._clave_top = clave
            self.barra_superior(st)
        self.pestanas()
        self._mirar_quitado()
        self._mirar_dudas()
        if st["aviso"]:
            if getattr(self.e, "ofrecer_reconectar", False) and st["aviso"].startswith("Si un juego ya estaba abierto"):
                self.toast(st["aviso"], self.e.reconectar, "Reconectar")
            elif st["aviso"] in getattr(self.e, "AV_DRIVERS", AV_DRIVERS):
                self.leer_drivers()
                self.ir_a("drivers")                # falta un driver: a su pantalla, con el aviso
                self.toast(st["aviso"])
            else:
                self.toast(st["aviso"])
            self.e.aviso = ""
        bloq = st["conexion"] == "modo_normal" and not st["ranura"]
        if bloq != self._bloq_antes and not st["ocupado"]:      # entra o sale del modo normal: todo en gris o no
            self.dibujar_pagina()
        try:
            self._vigilar_juegos()
        except OSError:
            pass
        self._pedidos_perfil()
        self.root.after(500 if self.root.state() == "withdrawn" else 100, self._tick)

    def _pedidos_perfil(self):
        """«Cambiar de perfil con el mando»: el mando pidió el perfil anterior / siguiente (Home + LB / RB)."""
        if not hasattr(self.e, "pedidos_perfil"):
            return
        for m, paso in self.e.pedidos_perfil():
            pestana = m == self.e.pestana()
            if pestana and self.e.sin_guardar():
                self._aviso_cambio("Hay cambios sin guardar: guárdalos o restablécelos para cambiar de perfil.")
                continue
            nombre = self.e.perfil_vecino(m, paso)
            if nombre == self.e._mando(m)["perfil"]:
                self._aviso_cambio("Solo hay un perfil: crea otro para poder cambiar.")
                continue
            self.e.poner_perfil_de(m, nombre)
            if self.e.cambio_perfil(m).get("vibrar"):
                self.e.pulso_perfil(m)
            nombres = list(self.e._mando(m)["perfiles"])
            texto = f"Perfil: {nombre}  ({nombres.index(nombre) + 1} de {len(nombres)})"
            if pestana:
                self.lista_perfiles()
                self._clave_top = None
                self.dibujar_pagina()
            self._aviso_cambio(texto)

    # ================================================================================ aviso «conexión perdida»
    def aviso_conexion(self, tipo, m, nombre):
        """El motor (aviso_conexion.Vigia) dice que el mando m se perdió / volvió / ya no tiene la Ranura."""
        if self._aviso_con_id:
            self.root.after_cancel(self._aviso_con_id)
            self._aviso_con_id = None
        if tipo == "fin":
            if self._aviso_con and self._aviso_con[1] == m:
                self._quitar_aviso_con()
            return
        self._aviso_con = (tipo, m, nombre)
        self._pintar_aviso_con(animar=True)
        if tipo == "recuperada":
            self._aviso_con_id = self.root.after(int(aviso_pantalla.DURA_RECUPERADO * 1000), self._quitar_aviso_con)
        if not self._delante():             # estás jugando: notificación de Windows, sin sonido (W1)
            self.notificar_windows(tipo, nombre)

    def notificar_windows(self, tipo, nombre):
        b = getattr(self, "bandeja", None)
        if not b:
            return False
        titulo, texto = aviso_pantalla.textos_windows(tipo, nombre)
        try:
            return b.aviso(titulo, texto, sin_sonido=True, icono=aviso_pantalla.ico_windows(tipo))
        except (OSError, TypeError):
            return False

    def _pintar_aviso_con(self, animar=False):
        if not self._aviso_con:
            return
        tipo, _m, nombre = self._aviso_con
        aviso_pantalla.pintar(self.cv, tipo, nombre)
        if animar:                          # entra desde abajo con un pequeño rebote, como el aviso corto
            self.cv.move("aviso_con", 0, 18)
            self.cv.mover_animado("aviso_con", 0, -18, 280, muelle, clave="aviso_con")

    def _quitar_aviso_con(self):
        self._aviso_con_id = None
        self._aviso_con = None
        cv = self.cv
        cv.mover_animado("aviso_con", 0, 14, 160, lambda s: s * s, clave="aviso_con",
                         fin=lambda: None if self._aviso_con else cv.borrar("aviso_con"))

    def _delante(self):
        """¿La ventana de la app está delante (no la estás tapando con un juego)?"""
        try:
            fg = ctypes.windll.user32.GetForegroundWindow()
            return self.root.state() != "withdrawn" and fg in (self.root.winfo_id(),
                                                                ctypes.windll.user32.GetParent(self.root.winfo_id()))
        except Exception:
            return False

    def _aviso_cambio(self, texto):
        """Con la app delante, el aviso de siempre; si no (estás jugando), uno pequeño que no quita el foco."""
        delante = self._delante()
        if delante or getattr(self, "sin_menus", False):
            self.toast(texto)
        else:
            avisos.flotante(self.root, "Control D10", texto)

    def _tick_vivo(self):
        """Lo que hace el mando, ~40 veces por segundo, para la pantalla abierta (la página puede pedir más: la
        calibración pinta a ~60). La espera descuenta lo que tardó el dibujo, para ir a ritmo fijo."""
        t0 = time.perf_counter()
        escondida = self.root.state() == "withdrawn"
        if self.pagina_obj and not escondida:
            ent = self.e.entrada()
            if ent["botones"] or max(abs(ent[k]) for k in ("lx", "ly", "rx", "ry")) > 0.25:
                self._ult_mando = time.monotonic()
            self.pagina_obj.tick(ent)
            self.cv.tag_raise("toast")            # lo que se pinta en vivo no tapa el aviso corto
            self.cv.tag_raise("aviso_con")
            if self.cv.modal:
                self.cv.tag_raise("aviso")
        paso = getattr(self.pagina_obj, "intervalo", 25) if self.pagina_obj else 25
        # las pantallas que se mueven, a ~60 por segundo solo con la app delante (si estás jugando, como siempre: 40)
        vivo = not escondida and getattr(self.pagina_obj, "VIVAS", None) is not None and self._delante()
        if not vivo and paso == 16 and getattr(self.pagina_obj, "VIVAS", None) is not None:
            paso = 25
        if vivo != self.cv.vivo:
            self.cv.vivo = vivo
            if vivo:
                pinta._reloj_fino(self.cv)
        # ritmo fijo: el siguiente fotograma va a la hora que le toca (si uno se retrasa, el siguiente lo recupera;
        # si se retrasa mucho, se vuelve a contar desde ahora en vez de correr para ponerse al día)
        prox = getattr(self, "_prox_vivo", None)
        prox = t0 + paso / 1000 if prox is None or t0 - prox > paso / 1000 else prox + paso / 1000
        self._prox_vivo = prox
        espera = max(1, int((prox - time.perf_counter()) * 1000))
        self.root.after(250 if escondida else espera, self._tick_vivo)   # escondida: casi sin gastar


def _dos_lineas(cv, s, ancho):
    """El nombre en una o dos líneas (se parte por un espacio); lo que no cabe, con «…»."""
    s = idioma.t(s)
    if cv.ancho_texto(s, 12, "sb") <= ancho:
        return [s]
    palabras, a = s.split(" "), ""
    while palabras and cv.ancho_texto(f"{a} {palabras[0]}".strip(), 12, "sb") <= ancho:
        a = f"{a} {palabras.pop(0)}".strip()
    if not a:                                            # una palabra larguísima
        return [corto(cv, s, ancho, 12)]
    return [a, corto(cv, " ".join(palabras), ancho, 12)]


def _velo_borde(w, h, lado):
    """Del fondo de la app a transparente: tapa el borde de la tarjeta donde va «+2 ›»."""
    from PIL import Image
    g = Image.linear_gradient("L").rotate(-90 if lado < 0 else 90, expand=True).resize((w, h))
    capa = Image.new("RGBA", (w, h), tema.rgba(C["bg"])[:3] + (0,))
    capa.putalpha(g.point(lambda p: min(255, int((255 - p if lado > 0 else 255 - p) * 1.6))))
    return capa


def _luz_menu(w, h):
    """Fondo del elemento elegido del menú (Instrumento): morado suave que se apaga hacia la derecha."""
    from PIL import Image
    g = Image.linear_gradient("L").rotate(90, expand=True).resize((w, h))
    a = 46 if C["nombre"] == "oscuro" else 30
    capa = Image.new("RGBA", (w, h), tema.rgba(C["acc"])[:3] + (0,))
    capa.putalpha(g.point(lambda p: int(p * a / 255)))
    return capa


def _logo(color="#ffffff"):
    """El logo de la app en un color (26×19)."""
    import logo
    return logo.marca(26, 19, color, trazo=10)


def ui_guardada():
    """Tema guardado en config_nueva.json (para los avisos sueltos, cuando aún no hay ventana)."""
    try:
        import json
        import migrar
        with open(migrar.NUEVO, encoding="utf-8") as f:
            t, m = leer_tema(json.load(f).get("ui", {}))
        return {"tema": t, "modo": m}
    except Exception:
        return {}


def aviso_de_prueba(v, cual):
    """Capturas: enseña uno de los avisos (los textos de verdad de la app)."""
    if cual == "restablecer":
        avisos.confirmar(v, "Restablecer", "¿Volver a lo último guardado en Botones?\n\nSe quitan los cambios sin guardar "
                                           "de este apartado. Los demás apartados no se tocan.")
    elif cual == "guardar":
        avisos.si_no_cancelar(v, "Cambios sin guardar", f"Hay cambios sin guardar en el perfil «{v.e.perfil()}».\n\n"
                                                        "¿Guardarlos antes de seguir?")
    elif cual == "borrar":
        avisos.confirmar(v, "Borrar macro", "¿Borrar la macro «Combo 1»? Los botones que la lanzan se quedan como "
                                            "venían de fábrica.")
    elif cual == "texto":
        avisos.pedir_texto(v, "Nombre de la macro", "Escribe el nombre:", "Combo 1")
    elif cual == "numero":
        avisos.pedir_numero(v, "Tiempo", "Milisegundos (cuánto se mantiene pulsado):", 120, 10, 5000)
    elif cual == "numero_mal":
        a = avisos._Aviso(v, "numero", "Tiempo", "Milisegundos (cuánto se mantiene pulsado):", inicial=99999,
                          lo=10, hi=5000)
        a.aceptar()
    else:
        avisos.informar(v, "Control D10", "Control D10 ya está abierto.\n\nCiérralo antes: "
                                          "icono junto al reloj → Salir.")


def main():
    if sys.stdout:                       # con pythonw no hay consola (sys.stdout es None)
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    zoom.activar()
    zoom.enganchar_imagenes()
    args = sys.argv[1:]

    def opcion(nombre, defecto=None):
        return args[args.index(nombre) + 1] if nombre in args else defecto

    captura = opcion("--captura")
    if captura:                      # capturas de prueba: ajustes en un archivo aparte, sin tocar los de verdad
        import tempfile
        ruta = os.path.join(tempfile.gettempdir(), "d10_captura.json")
        if os.path.exists(ruta):
            os.remove(ruta)
        lista = opcion("--mandos")                  # --mandos ds4,edge  (o vacío: --mandos "")
        e = MandoDeMentira(ruta, leer_xinput=False, mandos=None if lista is None else [m for m in lista.split(",") if m])
        tm = opcion("--tema", "tactil")             # --tema tactil|instrumento|plano (o claro/oscuro = Táctil)
        e.cfg["ui"] = {"tema": tm, "modo": opcion("--modo", "claro" if tm == "claro" else "oscuro"),
                       "pagina": opcion("--pagina", "botones")}
        if "--completa" in args:                    # captura en pantalla completa
            e.cfg["ui"]["pantalla"] = "completa"
        for par in (opcion("--ui", "") or "").split(";"):        # --ui "botones_sel=X;palancas_lado=der"
            if "=" in par:
                k, val = par.split("=", 1)
                e.cfg["ui"][k] = val
        # --pulsar A,RB  --stick 0.4,0.6   (entrada fija del mando de mentira)
        forz = {"botones": set(filter(None, (opcion("--pulsar", "") or "").split(",")))}
        if opcion("--stick"):
            sx, sy = map(float, opcion("--stick").split(","))
            forz.update(lx=sx, ly=sy, rx=sx, ry=sy)
        if opcion("--gatillo"):                                    # --gatillo 0.6,0.2  (LT, RT)
            gl, gr = map(float, opcion("--gatillo").split(","))
            forz.update(lt=gl, rt=gr)
        e.forzar = forz
        if opcion("--vibrar"):                                     # --vibrar 0.45,0.2  (lo que «pide el juego»)
            vi, vd = map(float, opcion("--vibrar").split(","))
            e.vibrar(vi, vd, 999)
        import json
        if opcion("--poner-json"):                                 # archivo {"macros": [...], "botones.M1": {...}}
            with open(opcion("--poner-json"), encoding="utf-8-sig") as f:
                for k, val in json.load(f).items():
                    e.poner(tuple(int(x) if x.isdigit() else x for x in k.split(".")), val)
        for par in (opcion("--poner", "") or "").split(";"):     # --poner "gatillos.izq.disparo=\"fijo\""
            if "=" in par:
                k, val = par.split("=", 1)
                try:
                    val = json.loads(val)
                except ValueError:                                 # texto sin comillas (PowerShell las quita)
                    pass
                e.poner(tuple(int(x) if x.isdigit() else x for x in k.split(".")), val)
        if opcion("--pestana"):                                    # --pestana xbox  (qué mando se configura)
            e.elegir_pestana(opcion("--pestana"))
        est = opcion("--estado", "activo")
        if est == "activo":
            e.conexion, e.ranura = "conectado", True
        elif est == "sin_mando":
            e.conexion = "sin_mando"
        elif est == "kbm":
            e.ranura, e.fuente = True, "kbm"
        elif est == "normal":                 # modo normal: el mando se ve, pero sin mando virtual
            e.conexion, e.ranura = "modo_normal", False
    elif "--real" in args:               # fase 4: el mando de verdad (motor + kbm)
        from enchufe_real import EnchufeReal, otra_copia_abierta
        sys.path.insert(0, os.path.dirname(AQUI))
        import icono_bandeja as bandeja_mod
        if otra_copia_abierta():
            if bandeja_mod.avisar_copia_abierta():       # ya abierta (quizá escondida): enseñar esa ventana
                return
            avisos.ventanita("Control D10", "Control D10 ya está abierto.\n\nCiérralo antes: "
                                            "icono junto al reloj → Salir.", ui_guardada())
            return
        carga.paso(1)                                    # tarjeta: ajustes leídos → conectando con el mando
        e = EnchufeReal()
    else:
        carga.paso(1)
        lista = opcion("--mandos")
        e = MandoDeMentira(mandos=None if lista is None else [m for m in lista.split(",") if m])
    carga.paso(2)                                        # tarjeta: dibujando la pantalla
    root = carga.ROOT or tk.Tk()
    if not captura:                          # con pythonw los fallos de los clics se perdían en silencio
        import registro_errores
        registro_errores.instalar(root)
    if captura:
        Ventana.CALENTAR = False             # las capturas no esperan: nada en segundo plano
        Ventana.MAXIMIZAR = False            # y salen del tamaño justo de la app
    Ventana.ENTRADA_INVISIBLE = carga.activa() and Ventana.MAXIMIZAR
    v = Ventana(root, e)
    icono_bandeja = None
    if "--real" in args and not captura:
        icono_bandeja = bandeja_mod.Bandeja(os.path.join(os.path.dirname(AQUI), "icono.ico"))
        icono_bandeja.iniciar()
        v.usar_bandeja(icono_bandeja)
    if carga.activa():
        v.aparecer()                         # se quita la tarjeta y sale la app ya maximizada y dibujada
    if "--real" in args and not captura:
        import aviso_legal
        root.after(300, lambda: aviso_legal.primera_vez(v))
    if captura:
        root.attributes("-topmost", True)

        def foto():
            from PIL import ImageGrab
            root.update_idletasks()          # (update() se puede quedar dando vueltas si hay un aviso esperando)
            x, y = v.cv.real_winfo_rootx(), v.cv.real_winfo_rooty()
            ImageGrab.grab(bbox=(x, y, x + zoom.px(v.cv.tam[0]), y + zoom.px(v.cv.tam[1])), all_screens=True).save(captura)
            root.destroy()
        if "--toast" in args:
            root.after(500, lambda: v.toast(AVISO_NORMAL))
        if "--circularidad" in args:                # Prueba: test de circularidad con una vuelta ya hecha
            def vuelta():
                import math
                p = v.pagina_obj
                p.test = True
                for i in range(720):
                    a = i * math.pi / 360
                    m = 1.0 + 0.05 * math.cos(4 * a) - (0.09 if 2.2 < a < 2.9 else 0)
                    p.circ["izq"].anadir(m * math.cos(a), m * math.sin(a))
                    if a < 4.2:
                        p.circ["der"].anadir(min(1.0, 1.25 * abs(math.cos(a))) * math.copysign(1, math.cos(a)),
                                             min(1.0, 1.25 * abs(math.sin(a))) * math.copysign(1, math.sin(a)))
                v.dibujar_pagina()
            root.after(250, vuelta)
        if opcion("--aviso"):                       # --aviso restablecer|guardar|borrar|texto|numero|info
            root.after(300, lambda: aviso_de_prueba(v, opcion("--aviso")))
        root.after(int(opcion("--espera", "900")), foto)
    root.mainloop()
    if icono_bandeja:
        icono_bandeja.quitar()
    e.cerrar()                                      # apaga el motor: el mando vuelve a modo normal (los dos métodos)


if __name__ == "__main__":
    main()
