"""Aviso «conexión perdida» · el motor (las pantallas, en otro sitio).

Cuándo sale:
- solo con la Ranura puesta en ese mando (sin pausa ni teclado + ratón),
- si el mando YA funcionaba desde que se puso la Ranura,
- si lleva ESPERA segundos seguidos sin responder MIENTRAS Windows sigue viendo su USB por cable.
  Desenchufado a mano → el USB no está → nada. D10 con receptor → no hay USB «de cable» → nada (se apaga solo para
  ahorrar pila). Si el USB se fue y vuelve sin que el mando responda (el corte del Xbox de las notas), se espera
  ESPERA_TRAS_VOLVER: al enchufarlo a mano tarda un poco en arrancar y no debe saltar.
Cada corte se apunta en cortes.log: hora, mando y si Windows apuntó su evento 1010 de Kernel-PnP («se quitó de forma
imprevista … no se encuentra en el bus»), para saber si fue el USB y no la app.

Uso: vigia.mirar(m, nombre, ranura, responde, usb_cable) cada poco (≈10 veces por segundo). Devuelve el evento que
toque («perdida», «recuperada», «fin») o None; también quedan en vigia.eventos para las pantallas.
"""
import calendar
import os
import re
import subprocess
import threading
import time

import rutas

ESPERA = 3.0                    # s sin responder con el USB presente → aviso
ESPERA_TRAS_VOLVER = 6.0        # … si el USB acaba de volver (enchufado a mano: deja que arranque)
MIRAR_USB_CADA = 1.0            # s entre una mirada al USB y la siguiente (solo mientras no responde)
REGISTRO = os.path.join(rutas.DATOS, "cortes.log")
MAX_BYTES = 128 * 1024

# lo que pone Windows en el evento 1010 para cada mando (su aparato USB por cable)
USB_CABLE = {"d10": "VID_11C0&PID_5506", "xbox": "VID_045E&PID_0B12"}
CANAL_PNP = "Microsoft-Windows-Kernel-PnP/Device Management"


class Vigia:
    def __init__(self, registro=REGISTRO, buscar_1010=None, reloj=time.monotonic, de_fondo=True):
        self.registro = registro
        self.buscar_1010 = buscar_1010 or eventos_1010
        self.reloj = reloj
        self.de_fondo = de_fondo           # False en pruebas: el registro se escribe al momento
        self.est = {}
        self.usb = dict(USB_CABLE)         # tarjeta → su aparato, como lo nombra Windows (lo pone el enchufe)
        self.eventos = []                  # (tipo, mando, nombre, hora) para las pantallas; las pantallas los sacan
        self._cerrojo = threading.Lock()

    # ------------------------------------------------------------------ lo que pregunta la ventana
    def perdidas(self):
        """{mando: segundos sin responder (desde que dejó de responder)} de los que tienen el aviso puesto ahora."""
        ahora = self.reloj()
        return {m: ahora - (e["t_mal"] or e["t_perdida"]) for m, e in self.est.items() if e["t_perdida"] is not None}

    def sacar_eventos(self):
        with self._cerrojo:
            ev, self.eventos = self.eventos, []
        return ev

    # ------------------------------------------------------------------ la regla
    def mirar(self, m, nombre, ranura, responde, usb_cable):
        """ranura: ¿tiene m la Ranura (puesta, sin pausa)? · responde: True / False / None (= no se sabe: no cambia
        nada) · usb_cable: función → ¿Windows ve el USB de m por cable? (solo se llama mientras no responde)."""
        ahora = self.reloj()
        e = self.est.setdefault(m, _nuevo())
        if not ranura:
            if e["t_perdida"] is not None:
                self._evento("fin", m, nombre)
                self._apuntar(f"RANURA QUITADA  {nombre} · seguía sin responder ({_dur(ahora - e['t_perdida'])})")
            self.est[m] = _nuevo()
            return "fin" if e["t_perdida"] is not None else None
        if responde is None:
            return None
        if responde:
            perdida = e["t_perdida"]
            self.est[m] = dict(_nuevo(), funciono=True)
            if perdida is not None:
                self._evento("recuperada", m, nombre)
                self._apuntar(f"VOLVIÓ          {nombre} · tras {_dur(ahora - perdida)} sin responder")
                return "recuperada"
            return None
        if not e["funciono"] or e["t_perdida"] is not None:
            return None
        if e["t_mal"] is None:
            e["t_mal"] = ahora
        if ahora - e["t_usb"] < MIRAR_USB_CADA:
            return None
        e["t_usb"] = ahora
        if not usb_cable():                # desenchufado (a mano) o con receptor: nunca aviso
            e["desde"], e["volvio"] = None, True
            return None
        if e["desde"] is None:
            e["desde"] = ahora
        if ahora - e["desde"] < (ESPERA_TRAS_VOLVER if e["volvio"] else ESPERA):
            return None
        e["t_perdida"] = ahora
        self._evento("perdida", m, nombre)
        self._apuntar_corte(m, nombre, ahora - e["t_mal"])
        return "perdida"

    # ------------------------------------------------------------------ eventos y registro
    def _evento(self, tipo, m, nombre):
        with self._cerrojo:
            self.eventos.append((tipo, m, nombre, time.time()))

    def _apuntar_corte(self, m, nombre, sin_responder):
        hora = time.time()

        def hacer():
            vid = self.usb.get(m)
            vistos = [t for t, ident in self.buscar_1010(sin_responder + 30) if vid and vid in ident.upper()]
            if vistos:
                w = "Windows SÍ apuntó un corte del USB (evento 1010) a las " + \
                    ", ".join(time.strftime("%H:%M:%S", time.localtime(t)) for t in vistos[:3]) + " → fallo del USB"
            else:
                w = "Windows no apuntó ningún corte del USB (evento 1010) → el mando dejó de mandar"
            self._apuntar(f"SE PERDIÓ       {nombre} · por cable · {_dur(sin_responder)} sin responder · {w}", hora)
        if self.de_fondo:
            threading.Thread(target=hacer, daemon=True).start()
        else:
            hacer()

    def _apuntar(self, texto, hora=None):
        if not self.registro:               # simulación: no se apunta nada
            return
        linea = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(hora or time.time())) + "  " + texto + "\n"
        try:
            if os.path.exists(self.registro) and os.path.getsize(self.registro) > MAX_BYTES:
                os.replace(self.registro, self.registro + ".1")
            with self._cerrojo, open(self.registro, "a", encoding="utf-8") as f:
                f.write(linea)
        except OSError:
            pass


def _nuevo():
    # funciono: respondió desde que se puso la Ranura · t_mal: desde cuándo no responde · desde: desde cuándo no
    # responde CON el USB presente · volvio: el USB se fue y volvió · t_perdida: aviso puesto desde · t_usb: última mirada
    return {"funciono": False, "t_mal": None, "desde": None, "volvio": False, "t_perdida": None, "t_usb": -1e9}


def _dur(s):
    s = int(round(s))
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60:02d} s"


def eventos_1010(segundos):
    """[(hora, aparato)] de los eventos 1010 de Kernel-PnP de los últimos `segundos` (con wevtutil, de Windows)."""
    q = f"*[System[(EventID=1010) and TimeCreated[timediff(@SystemTime) <= {int(segundos * 1000)}]]]"
    try:
        r = subprocess.run([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "wevtutil.exe"), "qe", CANAL_PNP, "/q:" + q, "/c:20", "/rd:true", "/f:xml"],
                           capture_output=True, text=True, timeout=8, creationflags=0x08000000)  # sin ventana
    except (OSError, subprocess.SubprocessError):
        return []
    res = []
    for ev in re.findall(r"<Event .*?</Event>", r.stdout, re.S):
        t = re.search(r"SystemTime='([^'.]+)", ev)
        ident = re.search(r"<Data Name='DeviceInstanceId'>([^<]*)", ev)
        if t and ident:
            try:
                hora = calendar.timegm(time.strptime(t.group(1), "%Y-%m-%dT%H:%M:%S"))
            except ValueError:
                continue
            res.append((hora, ident.group(1).replace("&amp;", "&")))
    return res
