"""Caché en disco del dibujo de cada mando (dibujarlo cuesta ~2 s; leerlo de la caché, milisegundos).

    python mando_cache.py precalentar 430 [200] [xbox]   # crea lo que falte (lo lanza la app en segundo plano)
    python mando_cache.py ver                      # lista lo que hay

Guarda en cache_mando/:
  - el mando de frente y de atrás sin nada resaltado (+ anclajes de cada botón en .json);
  - por cada botón, solo el trozo que cambia al resaltarlo (recorte + posición). Así, al pulsar un botón,
    basta con poner su recorte encima del mando base, sin volver a dibujar nada.
Si cambia el dibujo de un modelo, su caché se rehace sola (la versión va en el nombre de la carpeta).
Cada modelo del catálogo usa un dibujo (MODULOS); varios comparten el mismo y su carpeta. Con vista de atrás: D10 y Edge.
"""
import hashlib
import json
import os
import subprocess
import sys

from PIL import Image, ImageChops

import rutas
import zoom
from datos import FICHAS, ficha
from modelos import CON_ATRAS

AQUI = os.path.dirname(os.path.abspath(__file__))
_FORMATO = b"recortes-pieza-y-brillo-2"     # cambiar si cambia cómo se hacen los recortes → la caché se rehace
_VER = hashlib.sha1(open(os.path.join(AQUI, "dibujo_d10.py"), "rb").read() + _FORMATO).hexdigest()[:8]
CARPETA = os.path.join(rutas.CACHE, "cache_mando", _VER)             # la del D10 (la de siempre)
BOTONES_FRENTE = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "L3", "R3", "Arriba", "Abajo", "Izq", "Der",
                  "Back", "Start", "Guide", "M"]
MODULOS = {"d10": "dibujo_d10", "xbox": "dibujo_xbox", "ps4": "dibujo_ps4", "ps5": "dibujo_ps5", "edge": "dibujo_edge",
           "switch": "dibujo_switch", "x360": "dibujo_360", "generico": "dibujo_generico", "vacio": "dibujo_vacio"}
_DE = {"ps4": ("dibujo_trazos",), "ps5": ("dibujo_trazos",), "edge": ("dibujo_ps5", "dibujo_trazos"), "switch": ("dibujo_trazos",),
       "x360": ("dibujo_trazos",), "generico": ("dibujo_trazos",),
       "vacio": ("dibujo_generico", "dibujo_trazos")}       # de qué otros archivos depende cada dibujo


def dibujo(modelo):
    """Qué dibujo usa ese modelo (varios comparten uno: Xbox One y Series, los compatibles con PS4…)."""
    return modelo if modelo in MODULOS else ficha(modelo).dibujo


def _botones():
    out = {}
    for f in FICHAS.values():
        d = out.setdefault(f.dibujo, {"frente": [], "atras": []})
        de_frente = [k for k in f.botones if k not in f.atras or f.dibujo not in CON_ATRAS]
        d["frente"] += [k for k in de_frente if k not in d["frente"]]
        d["atras"] = [*f.atras, "LT", "RT"] if f.dibujo in CON_ATRAS else []
    out["d10"]["frente"] = BOTONES_FRENTE
    out["vacio"] = {"frente": [], "atras": []}
    return out


BOTONES = _botones()


def _version(d):
    partes = b"".join(open(os.path.join(AQUI, m + ".py"), "rb").read() for m in (MODULOS[d], *_DE.get(d, ()), "dibujo_d10"))
    return hashlib.sha1(partes + _FORMATO).hexdigest()[:8]


CARPETAS = {d: CARPETA if d == "d10" else os.path.join(rutas.CACHE, "cache_mando", f"{d}_{_version(d)}") for d in MODULOS}


def carpeta(modelo="d10"):
    return CARPETAS[dibujo(modelo)]


def _ruta(nombre, modelo="d10"):
    return os.path.join(CARPETAS[dibujo(modelo)], nombre)


def _modulo(modelo):
    import importlib
    return importlib.import_module(MODULOS[dibujo(modelo)])


def _dibujar(vista, ancho, resaltar=(), modelo="d10"):
    m = _modulo(modelo)          # solo se importa si hay que dibujar
    f = m.frente if vista == "frente" else m.atras
    return f(ancho, resaltar=set(resaltar))


_MEMORIA = {}               # (vista, ancho) → (imagen, anclas): leer el PNG del disco solo una vez
_FOTOS = {}                 # id(imagen) → PhotoImage de Tk (crearla cuesta ~8 ms)


def foto_tk(im):
    """PhotoImage de una imagen de base(): la misma durante toda la sesión."""
    from PIL import ImageTk
    f = _FOTOS.get(id(im))
    if f is None:
        f = _FOTOS[id(im)] = ImageTk.PhotoImage(im)
    return f


def _base(vista, ancho, modelo="d10"):
    """(imagen RGBA, anclas {botón: (x, y)}) del mando sin resaltar. No cambiar la imagen devuelta (se reutiliza)."""
    modelo = dibujo(modelo)
    if (vista, ancho, modelo) in _MEMORIA:
        im, anclas = _MEMORIA[(vista, ancho, modelo)]
        return im, dict(anclas)
    png, js = _ruta(f"{vista}_{ancho}.png", modelo), _ruta(f"{vista}_{ancho}.json", modelo)
    if os.path.exists(png) and os.path.exists(js):
        im, anclas = Image.open(png).convert("RGBA"), {k: tuple(v) for k, v in json.load(open(js)).items()}
        _MEMORIA[(vista, ancho, modelo)] = (im, anclas)
        return im, dict(anclas)
    os.makedirs(CARPETAS[dibujo(modelo)], exist_ok=True)
    im, anclas = _dibujar(vista, ancho, (), modelo)
    _guardar(im, png)
    with open(js + ".tmp", "w") as f:
        json.dump(anclas, f)
    os.replace(js + ".tmp", js)
    return im, anclas


def _resalte(vista, ancho, boton, crear=True, modelo="d10"):
    """(recorte RGBA, (x, y)) de lo que cambia al resaltar ese botón, o None si no está y crear=False."""
    png, js = _ruta(f"{vista}_{ancho}_{boton}.png", modelo), _ruta(f"{vista}_{ancho}_{boton}.json", modelo)
    if os.path.exists(png) and os.path.exists(js):
        return Image.open(png).convert("RGBA"), tuple(json.load(open(js)))
    if not crear:
        return None
    im0, _ = _base(vista, ancho, modelo)
    im1, _ = _dibujar(vista, ancho, {boton}, modelo)
    # cada canal por separado: getbbox() de una imagen RGBA solo mira la transparencia
    cajas = [b.getbbox() for b in ImageChops.difference(im1, im0).split()]
    cajas = [c for c in cajas if c]
    caja = (min(c[0] for c in cajas), min(c[1] for c in cajas), max(c[2] for c in cajas),
            max(c[3] for c in cajas)) if cajas else (0, 0, 1, 1)
    trozo = _solo_lo_suyo(im0.crop(caja), im1.crop(caja), boton,
                          [(k, m.crop(caja)) for k, m in _zonas(vista, ancho, modelo)])
    _guardar(trozo, png)
    with open(js + ".tmp", "w") as f:
        json.dump(caja[:2], f)
    os.replace(js + ".tmp", js)
    return trozo, caja[:2]


_ZONAS = {}


def _zonas(vista, ancho, modelo):
    """Las zonas del último dibujo (son las mismas con cualquier botón resaltado: se calculan una vez)."""
    clave = (dibujo(modelo), vista, ancho)
    if clave not in _ZONAS:
        _ZONAS.clear()                      # solo las de la vista que se está haciendo (son máscaras grandes)
        _ZONAS[clave] = _modulo(modelo).zonas(ancho)
    return _ZONAS[clave]


def _solo_lo_suyo(im0, im1, boton, zonas):
    """Recorte que se puede poner encima junto con los de otros botones pulsados a la vez:
    - la pieza del botón (menos lo que otra pieza tapa por delante): opaca, tal cual sale resaltada;
    - todo lo demás (su brillo morado): color de acento con la transparencia justa para que, puesto sobre el mando
      base, dé lo mismo. Así no lleva trozos de los vecinos SIN resaltar (antes, al pulsar A+B+X+Y, las esquinas
      de un recorte tapaban al vecino pulsado) y los brillos de varios botones se suman como en el dibujo real."""
    import numpy as np
    from dibujo_d10 import COL
    p0 = np.asarray(im0, dtype=np.float32) / 255
    p1 = np.asarray(im1, dtype=np.float32) / 255
    for p in (p0, p1):                                   # colores premultiplicados por su transparencia
        p[..., :3] *= p[..., 3:]
    acc = np.array([int(COL["acc"][i:i + 2], 16) / 255 for i in (1, 3, 5)] + [1.0], dtype=np.float32)
    # brillo = acento con transparencia a puesto encima: p1 − p0 = a · (acento − p0)
    alfa = np.abs(p1 - p0).sum(-1) / np.maximum(np.abs(acc - p0).sum(-1), 1e-6)
    alfa = np.clip(alfa, 0, 1)
    out = np.zeros(p1.shape, dtype=np.float32)
    out[..., :3] = acc[:3]
    out[..., 3] = alfa
    # la pieza: opaca donde cambia, salvo donde la tapa una pieza dibujada después (delante)
    orden = [k for k, _m in zonas]
    if boton in orden:
        from PIL import ImageFilter
        i = orden.index(boton)
        delante = np.zeros(p1.shape[:2], dtype=bool)        # piezas dibujadas después (por delante)
        otras = np.zeros(p1.shape[:2], dtype=bool)          # cualquier otra pieza
        for j, (k, m) in enumerate(zonas):
            if j != i:
                en = np.asarray(m) > 0
                otras |= en
                if j > i:
                    delante |= en
        zona = dict(zonas)[boton]
        propia = np.asarray(zona) > 0
        margen = (np.asarray(zona.filter(ImageFilter.MaxFilter(3))) > 0) & ~otras   # 1 px más, nunca en otra pieza
        suya = (propia | margen) & ~delante & (np.abs(p1 - p0).sum(-1) > 1e-3)
        a1 = p1[..., 3:]
        out[suya] = np.concatenate([p1[..., :3] / np.maximum(a1, 1e-6), a1], -1)[suya]
    return Image.fromarray(np.round(np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")


def _guardar(im, ruta):
    im.save(ruta + ".tmp.png")
    os.replace(ruta + ".tmp.png", ruta)


def _hay_base(vista, ancho, modelo="d10"):
    return os.path.exists(_ruta(f"{vista}_{ancho}.png", modelo)) and os.path.exists(_ruta(f"{vista}_{ancho}.json", modelo))


def falta(anchos_frente=(), anchos_atras=(), modelo="d10"):
    """Lista de (vista, ancho, botón|None) que aún no están en la caché de ese modelo."""
    out = []
    bs = BOTONES[dibujo(modelo)]
    for vista, anchos, botones in (("frente", anchos_frente, bs["frente"]), ("atras", anchos_atras, bs["atras"])):
        if not botones:
            continue                          # sin vista de atrás
        for a in map(_real, anchos):
            if not os.path.exists(_ruta(f"{vista}_{a}.png", modelo)):
                out.append((vista, a, None))
            out += [(vista, a, b) for b in botones if not os.path.exists(_ruta(f"{vista}_{a}_{b}.png", modelo))]
    return out


def detalle():
    """Cuántas veces más grande se dibuja el mando que lo que mide para la aplicación (1 o 2)."""
    return 1 if zoom.K <= 1 else 2


def _real(ancho):
    return ancho * detalle() if ancho < 700 else ancho             # (el de la lupa de Calibración ya es grande)


_REDUCIDAS = {}


def base(vista, ancho, modelo="d10"):
    """(imagen RGBA, anclas {botón: (x, y)}) del mando sin resaltar, a ese ancho. Si hace falta más detalle, va en .grande (ver
    zoom.py). No cambiar la imagen devuelta (se reutiliza)."""
    f = _real(ancho) // ancho
    if f == 1 or not _hay_base(vista, ancho * f, modelo) and _hay_base(vista, ancho, modelo):      # (o aún no está: el de siempre)
        return _base(vista, ancho, modelo)
    clave = (vista, ancho, dibujo(modelo), f)
    if clave not in _REDUCIDAS:
        grande, anclas = _base(vista, ancho * f, modelo)
        im = grande.resize((ancho, round(grande.height / f)), Image.LANCZOS)
        im.grande = grande
        _REDUCIDAS[clave] = im, {k: (x / f, y / f) for k, (x, y) in anclas.items()}
    im, anclas = _REDUCIDAS[clave]
    return im, dict(anclas)


def resalte(vista, ancho, boton, crear=True, modelo="d10"):
    """(recorte RGBA, (x, y)) de lo que cambia al resaltar ese botón, o None si no está y crear=False."""
    f = _real(ancho) // ancho
    if f > 1 and not _hay_base(vista, ancho * f, modelo):
        f = 1                                                      # como base(): los dos del mismo dibujo
    r = _resalte(vista, ancho * f, boton, crear, modelo)
    if f == 1 or not r:
        return r
    im, (x, y) = r
    x0, y0 = x // f, y // f                                        # con margen, para que caiga en una medida entera
    medida = -(-(x + im.width) // f) - x0, -(-(y + im.height) // f) - y0
    out = Image.new("RGBA", (medida[0] * f, medida[1] * f), (0, 0, 0, 0))
    out.paste(im, (x - x0 * f, y - y0 * f))
    out.medida = medida
    return out, (x0, y0)


def hay_base(vista, ancho, modelo="d10"):
    return _hay_base(vista, _real(ancho), modelo) or _hay_base(vista, ancho, modelo)


def sin_detalle(modelos, ancho):
    """{(modelo, qué)} de los que aún no tienen su dibujo grande, o les falta algún botón resaltado."""
    if detalle() == 1:
        return set()
    return {(m, "base") for m in modelos if not _hay_base("frente", _real(ancho), m)} | {(m, "botones") for m in modelos if falta([ancho], (), m)}


def precalentar_en_segundo_plano(anchos_frente, anchos_atras=(), modelo="d10"):
    """Lanza otro proceso de baja prioridad que dibuja lo que falte (no frena la ventana). Devuelve el proceso o None.
    modelo: «d10», «xbox» o varios separados por comas («d10,xbox»: uno detrás de otro, en el mismo proceso)."""
    if not any(falta(anchos_frente, anchos_atras, m) for m in modelo.split(",")):
        return None
    args = [sys.executable, os.path.join(AQUI, "mando_cache.py"), "precalentar",
            ",".join(str(_real(a)) for a in anchos_frente), ",".join(str(_real(a)) for a in anchos_atras), modelo]
    entorno = {k: v for k, v in os.environ.items() if k != "CONTROL_D10_ZOOM"}      # (las medidas ya van en píxeles)
    BAJA = 0x00004000 | 0x08000000          # BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW
    return subprocess.Popen(args, cwd=AQUI, creationflags=BAJA, env=entorno, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    if sys.stdout is None:                   # lanzado con pythonw: sin consola
        sys.stdout = open(os.devnull, "w")
    sys.stdout.reconfigure(encoding="utf-8")
    orden = sys.argv[1] if len(sys.argv) > 1 else "ver"
    if orden == "precalentar":
        af = [int(a) for a in sys.argv[2].split(",") if a] if len(sys.argv) > 2 else [430]
        aa = [int(a) for a in sys.argv[3].split(",") if a] if len(sys.argv) > 3 else []
        for mo in (sys.argv[4] if len(sys.argv) > 4 else "d10").split(","):
            for vista, a, b in falta(af, aa, mo):
                if b is None:
                    base(vista, a, mo)
                else:
                    resalte(vista, a, b, modelo=mo)
                print(mo, vista, a, b or "base", flush=True)
        print("listo")
    else:
        print(CARPETA)
        for n in sorted(os.listdir(CARPETA)) if os.path.isdir(CARPETA) else []:
            print(" ", n)
