"""Puente de los mandos que dan más de lo que cabe en un informe Xbox (PS4, PS5, Switch, genéricos): el de siempre
(PuenteXInput) más los `Extras` de su lector.

- Los botones de más se suman a los normales antes del perfil.
- Giroscopio (movimiento.py) y panel táctil (tactil.py): mueven el ratón, las palancas o hacen de botones.
- Luz (luz.py): se manda solo cuando cambia, como mucho 10 veces por segundo.
- «Al juego»: con un PS4 virtual, el giroscopio y los dedos salen tal cual en su informe largo.
"""
import motor
import luz
from mandos.extras import Extras
from movimiento import Movimiento, Restos
from puente_nuevo import _LectorFalso
from puente_xinput import PuenteXInput
from tactil import Tactil

CADA_LUZ = 0.1
CLIC = {"izq": "raton:izq", "der": "raton:der"}


class PuenteHID(PuenteXInput):
    def __init__(self, tipo, perfil, lector_familia, presente, modelo):
        self.extras = Extras()
        self.panel = False                       # clic del panel táctil del PS4 virtual
        self.movimiento, self.tactil = Movimiento(), Tactil()
        self._restos, self._t_giro = Restos(), 0.0
        self._clics, self._t_luz, self._modo_tactil = set(), 0.0, None
        self._cuenta_dedos, self._ids = 0, {}
        super().__init__(tipo, perfil, lector=_LectorFalso(), x=lector_familia, presente=presente, modelo=modelo)

    @property
    def MANDA_SIEMPRE(self):                     # noqa: N802  (mismo nombre que en los demás puentes)
        return self.x.MANDA_SIEMPRE

    # ---------------------------------------------------------------- entrada
    def convertir(self, r, ahora):
        self.extras = self.x.extras
        self.panel = False
        out = super().convertir(r, ahora)
        if self._en_ct and self._clics:          # «Mando como teclado»: el panel no hace de ratón
            self._poner_clics(set())
        self._encender_luz(ahora)
        return out

    def _leer(self, r, mi02):
        d = super()._leer(r, False)
        return (d[0] | self.extras.botones, *d[1:])

    def _directo(self):
        """El mando se puede copiar tal cual si ningún botón de los de más tiene algo que mandar (salvo el panel, que
        va aparte)."""
        fab = self.trans.plan.perfil["botones"]
        manda = {k for k in self.extras.botones if fab.get(k, {}).get("valor")}
        if not manda <= {"Touch"}:
            return False
        if self._clics:
            self._poner_clics(set())
        self._medir_giro()
        self.panel = "Touch" in manda            # solo se usa si el perfil es el de fábrica
        return True

    def _dt(self):
        """Segundos desde el informe anterior del mando (0 si no ha llegado otro)."""
        t, antes = self.extras.t, self._t_giro
        self._t_giro = t
        return t - antes if antes and t > antes else 0.0

    def _medir_giro(self):
        """Aunque no se use, el desvío del giroscopio se va midiendo: al encenderlo ya está listo."""
        dt = self._dt()
        if self.movimiento.midiendo and dt:
            self.movimiento.paso(self.extras, (0, 0, 0, 0), {}, dt)

    # ---------------------------------------------------------------- giroscopio y panel
    def _antes(self, fis, ahora):
        tac = self.trans.plan.tac
        if not tac:
            return fis
        modo = (tac["modo"], tac["zonas"])
        if modo != self._modo_tactil:            # otro modo o perfil con el dedo puesto: se suelta todo
            self._modo_tactil = modo
            self.tactil.soltar()
            self._poner_clics(set())
        if tac["modo"] == "clic":
            return fis
        zonas, mueve, rueda, clics = self.tactil.paso(self.extras, tac, ahora)
        self._poner_clics({CLIC[c] for c in clics})
        if mueve != (0.0, 0.0):
            self._mover(*mueve)
        for _ in range(abs(rueda)):
            motor._salida("rueda:arriba" if rueda > 0 else "rueda:abajo", True)
        if tac["modo"] == "juego":
            self.panel = "Touch" in fis
        return (fis - {"Touch"}) | zonas

    def _despues(self, s, fis, ahora):
        plan = self.trans.plan
        self.panel = self.panel or "Panel" in s.botones
        if plan.mov:
            (s.lx, s.ly, s.rx, s.ry), mueve = self.movimiento.paso(self.extras, (s.lx, s.ly, s.rx, s.ry), plan.mov, self._dt(), ahora, fis)
            if mueve != (0.0, 0.0):
                self._mover(*mueve)
        return s

    def _mover(self, dx, dy):
        ix, iy = self._restos(dx, dy)
        if ix or iy:
            motor._raton(ix, iy)

    def _poner_clics(self, nuevos):
        for d in nuevos ^ self._clics:
            self.emisor.poner(d, "panel", d in nuevos)
        self._clics = nuevos

    # ---------------------------------------------------------------- luz
    def _encender_luz(self, ahora):
        cfg = self.trans.plan.perfil.get("luz")
        if cfg and self.ranura is not None and ahora - self._t_luz >= CADA_LUZ:
            self._t_luz = ahora
            self.x.luz(self.ranura, *luz.color(cfg, self.extras.bateria, ahora))      # el lector no repite lo mismo

    # ---------------------------------------------------------------- salida
    @property
    def al_juego(self):
        """(¿giroscopio?, ¿dedos?) que van tal cual al PS4 virtual."""
        if self.tipo == "x360":
            return False, False
        p = self.trans.plan
        return bool(p.mov and p.mov["modo"] == "juego"), bool(p.tac and p.tac["modo"] == "juego")

    def _firma(self, out):
        return out, self.panel, self.extras.t if any(self.al_juego) else 0

    def _enviar(self, pad, conv, out):
        conv(pad.report, out)
        if self.panel and self.tipo != "x360":
            pad.report.bSpecial |= 2
        if any(self.al_juego):
            self._enviar_largo(pad)
        else:
            pad.update()

    def _enviar_largo(self, pad):
        """El informe entero de un DualShock 4: lo de siempre más giroscopio, reloj y dedos."""
        import vgamepad as vg
        giro, panel = self.al_juego
        ex = vg.VDS4Gamepad.get_default_extended_report(pad)
        r, corto = ex.Report, pad.report
        for k in ("bThumbLX", "bThumbLY", "bThumbRX", "bThumbRY", "wButtons", "bSpecial", "bTriggerL", "bTriggerR"):
            setattr(r, k, getattr(corto, k))
        e = self.extras
        r.wTimestamp = int(e.t * 1e6 / (16 / 3)) & 0xFFFF
        if giro and e.giro and e.acel:
            d = self.movimiento.desvio
            g = [a - b for a, b in zip(e.giro, d)]
            r.wGyroX, r.wGyroY, r.wGyroZ = (_i16(v * 16) for v in (g[0], g[1], -g[2]))
            r.wAccelX, r.wAccelY, r.wAccelZ = (_i16(v * 8192) for v in e.acel)
        r.bTouchPacketsN = 1
        t = r.sCurrentTouch
        dedos = e.dedos if panel else ()
        vivos = {n for n, *_ in dedos}
        self._ids = {n: i for n, i in self._ids.items() if n in vivos}
        for n in vivos - set(self._ids):                     # cada toque nuevo lleva su propio número
            self._cuenta_dedos = (self._cuenta_dedos + 1) & 0x7F
            self._ids[n] = self._cuenta_dedos
        t.bPacketCounter = int(e.t * 250) & 0xFF
        for k, donde in enumerate((("bIsUpTrackingNum1", "bTouchData1"), ("bIsUpTrackingNum2", "bTouchData2"))):
            if k < len(dedos):
                n, x, y = dedos[k]
                px, py = min(1919, int(x * 1919)), min(941, int(y * 941))
                setattr(t, donde[0], self._ids[n])
                getattr(t, donde[1])[:] = [px & 255, px >> 8 | (py & 15) << 4, py >> 4]
            else:
                setattr(t, donde[0], 0x80)
        pad.update_from_extended_report(ex)

    def _soltar_pad(self, pad, conv):
        self._poner_clics(set())
        self.tactil.soltar()
        self.panel = False
        if any(self.al_juego):                   # también los dedos y el giro
            self.extras = Extras()
            conv(pad.report, self.NEUTRO)
            self._enviar_largo(pad)
        super()._soltar_pad(pad, conv)

    def _sesion_x(self, espera):
        self.movimiento.recalibrar()             # al conectar se mide otra vez el desvío
        self._t_giro, self._t_luz = 0.0, 0.0
        super()._sesion_x(espera)


def _i16(v):
    return max(-32768, min(32767, int(round(v))))


assert motor.Puente.NEUTRO == bytes(14)
