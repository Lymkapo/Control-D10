"""Español e inglés. La aplicación está escrita en español; en inglés, cada texto se traduce justo al enseñarlo (y al medirlo),
así que los ajustes guardados son iguales en los dos idiomas.

textos_en.txt: líneas «español ⇒ inglés». {0}, {1}… son los trozos que cambian; \\n, un salto de línea.
Un texto compuesto se traduce por partes. Lo que no está en la lista (nombres de perfiles, de juegos…) se queda igual.

poner(cual)   "es", "en" o None (el de Windows: español → español; cualquier otro → inglés)
t(texto)      el texto en el idioma puesto"""
import ctypes
import os
import re
import tkinter as tk
import tkinter.font as tkfont

NOMBRES = {"es": "Español", "en": "English"}
_ARCHIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textos_en.txt")
_actual = "es"
_exactos, _sin_caja, _moldes, _hechos = {}, {}, [], {}
faltan = set()                                  # textos enseñados que no están en la lista (para las pruebas)
_LETRAS = re.compile(r"[^\W\d_]{2}")
_COMA, _CIENTO = re.compile(r"(?<=\d),(?=\d)"), re.compile(r"(?<=[\d}]) %")
_COMILLAS = str.maketrans("«»", "“”")
_CORTES = ("\n\n", "\n", "   ", " · ", "  ·  ", ". ", ": ", " → ", " — ", " + ", ", ", "  ")


def de_windows():
    if os.environ.get("CONTROL_D10_IDIOMA") in NOMBRES:              # para probar
        return os.environ["CONTROL_D10_IDIOMA"]
    try:
        return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0A else "en"
    except Exception:
        return "en"


def actual():
    return _actual


def leer(ruta=_ARCHIVO):
    """[(español, inglés)] de la lista."""
    res = []
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            if " ⇒ " in linea and not linea.startswith("#"):
                res.append(tuple(x.replace("\\n", "\n") for x in linea.rstrip("\r\n").split(" ⇒ ", 1)))
    return res


def _cargar():
    for es, en in leer():
        partes = re.split(r"\{(\d)\}", es)
        if len(partes) == 1:
            _exactos[es] = en
            _sin_caja.setdefault(es.casefold(), en)
            if es.startswith("· "):                               # (también cuando es el último trozo de un texto)
                _exactos.setdefault(es[2:], en[2:])
            continue
        fijos = partes[::2]
        patron = "".join(re.escape(x) if i % 2 == 0 else "(.*?)" for i, x in enumerate(partes))
        _moldes.append((sum(map(len, fijos)), max(fijos, key=len), re.compile(patron, re.S), [int(n) for n in partes[1::2]], en))
    _moldes.sort(key=lambda m: -m[0])


def _buscar(s, hondo=0):
    """→ (traducido, ¿estaba entero en la lista?)"""
    if not _LETRAS.search(s):
        return s, True
    r = _exactos.get(s)
    if r is not None:
        return r, True
    limpio = s.strip()
    if limpio != s and limpio:
        r, bien = _buscar(limpio, hondo)
        i = s.index(limpio)
        return s[:i] + r + s[i + len(limpio):], bien
    r = _sin_caja.get(s.casefold())
    if r is not None:                                            # solo cambian las mayúsculas
        return (r.upper() if s.isupper() else r[:1].upper() + r[1:] if s[0].isupper() else r[:1].lower() + r[1:]), True
    if s[-1] in ".:…" and len(s) > 1:
        r = _exactos.get(s[:-1])
        if r is not None:
            return r + s[-1], True
    r = _exactos.get(s + "…")                                    # «Dibujando la pantalla» sin sus puntos
    if r is not None:
        return r.rstrip("…"), True
    if hondo > 5:
        return s, False
    for _n, clave, patron, orden, en in _moldes:
        if clave in s:
            m = patron.fullmatch(s)
            if m:
                trozos = {n: _buscar(g, hondo + 1)[0] for n, g in zip(orden, m.groups())}
                r = re.sub(r"\{(\d)\}", lambda x: trozos.get(int(x[1]), ""), en)
                return (r[:1].upper() + r[1:] if s[0].isupper() and en[0] == "{" else r), True
    for corte in _CORTES:
        if corte in s:
            partes = s.split(corte, 1 if corte == ": " else -1)          # «Mando: aviso», y el aviso puede llevar otro «: »
            hechos = [_buscar(p, hondo + 1) if p else ("", True) for p in partes]
            if any(r != p for (r, _), p in zip(hechos, partes)) or all(b for _, b in hechos):
                return corte.join(r for r, _ in hechos), all(b for _, b in hechos)
    return s, False


def t(s):
    if _actual == "es" or not isinstance(s, str) or not s:
        return s
    r = _hechos.get(s)
    if r is None:
        if len(_hechos) > 20000:
            _hechos.clear()
        r, bien = _buscar(s)
        if not bien:
            faltan.add(s)
        r = _hechos[s] = _CIENTO.sub("%", _COMA.sub(".", r)).translate(_COMILLAS)          # 0,5 → 0.5 · 5 % → 5% · «A» → “A”
        _hechos.setdefault(r, r)                                 # ya traducido (un texto recortado, p. ej.): se queda
    return r


_enganchado = False


def _enganchar():
    """Todo texto que se enseña o se mide pasa por t()."""
    global _enganchado
    if _enganchado:
        return
    _enganchado = True
    opciones, medir, titulo = tk.Misc._options, tkfont.Font.measure, tk.Wm.wm_title

    def _options(self, cnf, kw=None):
        if _actual != "es":
            cnf = tk._cnfmerge((cnf, kw)) if kw else tk._cnfmerge(cnf)
            kw = None
            if cnf and ("text" in cnf or "label" in cnf):
                cnf = {k: t(v) if k in ("text", "label") else v for k, v in cnf.items()}
        return opciones(self, cnf, kw)
    tk.Misc._options = _options
    tkfont.Font.measure = lambda self, texto, displayof=None: medir(self, t(texto), displayof)
    tk.Wm.title = tk.Wm.wm_title = lambda self, s=None: titulo(self, t(s) if s else s)


def poner(cual=None):
    global _actual
    cual = cual if cual in NOMBRES else de_windows()
    if cual == "en" and not _exactos:
        try:
            _cargar()
        except (OSError, UnicodeDecodeError):
            cual = "es"                                          # sin la lista: en español
    _actual = cual
    if cual != "es":
        _enganchar()
    return cual
