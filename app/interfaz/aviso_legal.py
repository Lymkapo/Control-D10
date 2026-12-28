"""El aviso de la primera vez y «Acerca de» (Ajustes). Los documentos completos están en app/legal/.

primera_vez(v)   el aviso, si aún no se ha aceptado: «Entendido» lo apunta en los ajustes; «Salir» cierra la aplicación
acerca(v)        versión, autor, avisos y los documentos

Si el aviso cambia de verdad, se sube VERSION: a quien ya lo aceptó le sale una vez más."""
import os

import idioma
import logo
import marca
from dialogos import Dialogo, _pedir
from tema import C, rgba

VERSION = 1
CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "legal")

PUNTOS = (("!", "aviso", "No la uses en juegos con antitrampas",
           "Pueden tomar un mando virtual por una trampa y bloquear tu cuenta. La app no intenta ocultarse de ellos."),
          ("i", "acc", "Sin garantía",
           "Es gratis y de código abierto. La usas bajo tu responsabilidad: el autor no responde de bloqueos de cuentas, "
           "pérdidas ni daños."),
          ("i", "acc", "No es una app oficial",
           "No tiene relación con Microsoft, Sony, Nintendo ni EasySMX. Sus nombres solo dicen con qué mandos funciona."),
          ("✓", "ok", "No envía nada",
           "No se conecta a internet. Tus perfiles y ajustes se quedan en tu PC."))


def documento(cual):
    """Ruta de «licencia», «terceros» o «privacidad» (este, en el idioma puesto)."""
    return os.path.join(CARPETA, {"licencia": "LICENSE.txt", "terceros": "TERCEROS.txt",
                                  "privacidad": "PRIVACIDAD.txt" if idioma.actual() == "es" else "PRIVACY.txt"}[cual])


def abrir(v, ruta):
    """Lo abre Windows con su programa de siempre (Bloc de notas, o el navegador si es una dirección)."""
    try:
        os.startfile(ruta)
    except OSError:
        v.toast("No se pudo abrir. Está en la carpeta del programa, en app\\legal.")


class _Legal(Dialogo):
    """Base de las dos ventanitas: el alto sale de lo que ocupan los textos."""
    ANCHO = 600

    def puntos(self, y):
        cv = self.cv
        for signo, color, titulo, texto in PUNTOS:
            cv.circ(self.M + 44, self.M + y + 13, 13, fill=C[color], tags=self.T)
            cv.tx(self.M + 44, self.M + y + 13, signo, 13, C["sobre_acc"] if color == "acc" else C["bg"], "b", "mm", tags=self.T)
            self.tx(72, y + 3, titulo, 14, peso="sb")
            y += 26 + self.parrafo(72, y + 26, self.ANCHO - 100, texto) + 16
        return y

    def caja(self, alto):
        """El fondo, cuando ya se sabe el alto: debajo de todo lo dibujado."""
        cv, self.ALTO = self.cv, alto
        cv.tag_lower(cv.rr(self.M, self.M, self.ANCHO, alto, 18, fill=C["panel"], outline=C["line2"], tags=self.T), "dlg")

    def boton_final(self, texto, al_clic):
        """El principal, abajo a la derecha. → su x"""
        w = round(self.cv.ancho_texto(texto, 14, "sb")) + 40
        x = self.ANCHO - 28 - w
        self.cv.boton(self.M + x, self.M + self.ALTO - 62, w, 40, texto, "acc", 14, al_clic=al_clic, tags=self.T)
        return x


class _Primera(_Legal):
    def pintar(self):
        cv = self.cv
        cv.borrar("dlg")
        self.tx(28, 26, "Antes de empezar", 21, peso="b")
        claves = list(idioma.NOMBRES)
        cv.segmentado(self.M + self.ANCHO - 28 - 188, self.M + 20, [idioma.NOMBRES[i] for i in claves], claves.index(idioma.actual()), 90,
                      h=28, tags=self.T, tam=12, al_elegir=lambda i: self._fin(claves[i]))
        y = self.puntos(82)
        self.caja(y + 78)
        self.enlace(28, self.ALTO - 42, "Privacidad y permisos", lambda: abrir(self.v, documento("privacidad")))
        x = self.boton_final("Entendido", self.aceptar)
        self.enlace(x - 14 - cv.ancho_texto("Salir", 14, "sb"), self.ALTO - 42, "Salir", lambda: self._fin(False))

    def aceptar(self):
        self._fin(True)

    def cancelar(self):                       # Esc no cierra la aplicación: para eso está «Salir»
        pass


class _Acerca(_Legal):
    def pintar(self):
        cv = self.cv
        cv.borrar("dlg")
        col = C["acc2"]
        cv.poner(cv.foto(("logo_acerca", col), lambda: logo.marca(66, 42, rgba(col))), self.M + 28, self.M + 49, tags=self.T, anchor="w")
        self.tx(110, 26, marca.NOMBRE, 21, peso="b")
        self.tx(110, 56, " · ".join((f"Versión {marca.VERSION}", marca.DERECHOS)), 12, C["txt2"])
        y, x = self.puntos(100) + 4, 28
        for texto, cual in (("Licencia", "licencia"), ("Programas de terceros", "terceros"), ("Privacidad y permisos", "privacidad")):
            w = round(cv.ancho_texto(texto, 13, "sb")) + 32
            cv.boton(self.M + x, self.M + y, w, 36, texto, "sec", 13, tags=self.T, al_clic=lambda c=cual: abrir(self.v, documento(c)))
            x += w + 10
        self.caja(y + 36 + 76)
        if marca.DONAR:
            self.enlace(28, self.ALTO - 42, "Apoyar el proyecto", lambda: abrir(self.v, marca.DONAR))
        self.boton_final("Cerrar", self.cancelar)

    def aceptar(self):
        self._fin(None)


def primera_vez(v):
    if v.e.ui().get("aviso_legal", 0) >= VERSION:
        return
    if getattr(v.cv, "modal", None):          # hay otra ventanita abierta: después de ella
        return v.root.after(500, lambda: primera_vez(v))
    r = None
    while r is None or r in idioma.NOMBRES:
        r = _pedir(v, "legal", "Antes de empezar", "", lambda: _Primera(v))
        if r is None:                         # la aplicación se está cerrando
            return
        if r in idioma.NOMBRES:
            v.poner_idioma(r)
    if r:
        v.e.guardar_ui(aviso_legal=VERSION)
    else:
        v.root.destroy()                      # = «Salir»: aún no hay nada que guardar


def acerca(v):
    _pedir(v, "acerca", "Acerca de", "", lambda: _Acerca(v))
