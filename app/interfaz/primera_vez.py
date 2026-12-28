"""Usuario nuevo: la pantalla que sale cuando aún no hay ningún mando en la lista, con los tres pasos y cómo va cada uno.
Se pone al día sola (al instalar los drivers, al conectar un mando)."""
import time

import drivers
from tema import C, F

CADA = 1.0                                   # s entre una mirada y la siguiente
Y, ALTO, ANCHO = 300, 236, 326


def _drivers(v):
    """(texto, color, botón, qué hace) del paso 1."""
    est = v.est_drivers
    if v.instalando:
        return "Instalando…", C["acc2"], None, None
    if not est:
        return "No se pudo comprobar", C["line2"], "Ver drivers", lambda: v.ir_a("drivers")
    faltan = drivers.falta(est)
    if faltan:
        return "Falta instalarlos", C["mal"], "Instalar", lambda: v.instalar_drivers(faltan)
    if v.reiniciar or est["hidhide"]["estado"] == "reiniciar":
        return "Reinicia Windows para terminar", C["aviso"], None, None
    return "Listos", C["ok"], None, None


def _mando(v):
    hay = [a.nombre_windows if a.modelo in ("generico", "xinput") else _nombre(a.modelo) for a in v.e.nuevos()]
    if not hay:
        return "Esperando a que lo conectes…", C["line2"]
    return "Detectado: " + hay[0] if len(hay) == 1 else f"Detectados: {len(hay)} mandos", C["ok"]


def _nombre(modelo):
    import modelos
    return modelos.nombre(modelo)


def _como_va(v):
    return _drivers(v)[:3], _mando(v)


def tick(pag):
    ahora = time.monotonic()
    if ahora - getattr(pag, "_mirado", 0) < CADA:
        return
    pag._mirado = ahora
    if _como_va(pag.v) != pag._visto:
        pag.v.dibujar_pagina()


def dibujar(pag):
    v, cv, t = pag.v, pag.cv, ("pag",)
    cx = 780
    pag._visto = _como_va(v)
    cv.rr(236, 150, 1088, 490, 16, fill=C["card"], outline=C["line"], tags=t)
    cv.tx(cx, 194, "Aún no hay ningún mando", 26, C["txt"], "b", "mm", tags=t)
    partes = [("Conecta tu mando por cable o Bluetooth y pulsa ", "r", C["txt2"]), ("«+ Añadir mando»", "sb", C["txt"]), (".", "r", C["txt2"])]
    x = cx - sum(cv.ancho_texto(s, 13, p) for s, p, _ in partes) / 2
    for s, p, col in partes:
        cv.tx(x, 232, s, 13, col, p, "lm", tags=t)
        x += cv.ancho_texto(s, 13, p)
    cv.tx(cx, 252, "Ningún mando se añade solo.", 13, C["txt2"], anchor="mm", tags=t)

    txt1, col1, boton1, hacer1 = _drivers(v)
    txt2, col2 = _mando(v)
    pasos = (("Drivers", "Dos piezas que crean el mando virtual que ve el juego. Vienen incluidas: no se descarga nada.", txt1, col1, boton1, hacer1, "sec"),
             ("Tu mando", "Xbox, PlayStation, Switch Pro, EasySMX o casi cualquier otro que use Windows.", txt2, col2, None, None, None),
             ("Añádelo a la lista", "Elígelo de la lista. Después ya puedes cambiar botones, palancas y gatillos, y pulsar «Aplicar a Ranura 1».",
              None, None, "+ Añadir mando", v.anadir_mando, "acc"))
    listo = (col1 == C["ok"], col2 == C["ok"], False)
    for i, (titulo, desc, txt, col, boton, hacer, tipo) in enumerate(pasos):
        x = 265 + i * (ANCHO + 26)
        cv.rr(x, Y, ANCHO, ALTO, 14, fill=C["card2"], outline=C["line"], tags=t)
        cv.circ(x + 36, Y + 38, 16, fill=C["ok"] if listo[i] else C["acc"], tags=t)
        if listo[i]:
            cv.ln([(x + 29, Y + 38), (x + 34, Y + 43), (x + 43, Y + 33)], C["bg"], 2, tags=t)
        else:
            cv.tx(x + 36, Y + 38, str(i + 1), 14, C["sobre_acc"], "b", "mm", tags=t)
        cv.tx(x + 64, Y + 38, titulo, 16, C["txt"], "b", "lm", tags=t)
        cv.create_text(x + 20, Y + 72, text=desc, anchor="nw", width=ANCHO - 40, font=F(13), fill=C["txt2"], tags=t)
        if txt:
            cv.ficha(x + 16, Y + (150 if boton else 182), txt, col, tags=t)
        if boton:
            cv.boton(x + 20, Y + ALTO - 54, ANCHO - 40, 38, boton, tipo, 14, tags=t, al_clic=hacer)
    s = "Cambiar el idioma o el aspecto de la app"
    w = cv.ancho_texto(s, 12, "sb")
    entrar, salir = cv.capa_hover(cx - w / 2 - 12, 572, w + 24, 32, 10, (128, 128, 128), 40, t)
    cv.tx(cx, 588, s, 12, C["txt3"], "sb", "mm", tags=t)
    cv.zona(t, cx - w / 2 - 12, 572, cx + w / 2 + 12, 604, pag._aspecto_sin_mandos, entrar, salir)
