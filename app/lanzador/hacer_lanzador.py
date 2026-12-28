"""Crea «Control D10.exe»: una copia de pythonw.exe con nombre, descripción e icono de la app.

Así el Administrador de tareas enseña «Control D10» con el logo, en vez de «Python».
No instala nada ni toca la carpeta de Python: todo queda en esta carpeta (app/lanzador/).
- Control D10.exe          → pythonw.exe con otro icono y otra descripción (API de Windows UpdateResource).
- python312.dll, python3.dll, vcruntime140*.dll → copias (el .exe las busca a su lado).
- pyvenv.cfg               → le dice dónde está Python (biblioteca, DLLs y paquetes instalados).
Rehacer (si se actualiza Python): python hacer_lanzador.py
"""
import ctypes
import ctypes.wintypes as w
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import marca  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(sys.executable)                 # carpeta de Python
ICONO = os.path.join(os.path.dirname(AQUI), "icono.ico")
EXE = os.path.join(AQUI, "Control D10.exe")
NOMBRE = marca.NOMBRE
VERSION = marca.VERSION + ".0"
V = [int(x) for x in VERSION.split(".")]
LANG = 1033
RT_ICON, RT_GROUP_ICON, RT_VERSION = 3, 14, 16

k = ctypes.WinDLL("kernel32", use_last_error=True)
k.BeginUpdateResourceW.restype = ctypes.c_void_p
k.BeginUpdateResourceW.argtypes = [w.LPCWSTR, w.BOOL]
k.UpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, w.WORD, ctypes.c_void_p, w.DWORD]
k.EndUpdateResourceW.argtypes = [ctypes.c_void_p, w.BOOL]


def _bloque(clave, valor=b"", tipo=1, hijos=b"", largo_valor=None):
    """Un bloque de VS_VERSIONINFO (todo alineado a 4 bytes)."""
    cab = (clave + "\0").encode("utf-16-le")
    cuerpo = cab + b"\0" * ((-(6 + len(cab))) % 4)
    if valor:
        cuerpo += valor + b"\0" * ((-len(valor)) % 4)
    cuerpo += hijos
    if largo_valor is None:
        largo_valor = len(valor) // 2 if tipo == 1 else len(valor)
    return struct.pack("<HHH", 6 + len(cuerpo), largo_valor, tipo) + cuerpo


def version():
    textos = {"CompanyName": marca.AUTOR, "FileDescription": NOMBRE, "FileVersion": VERSION,
              "InternalName": NOMBRE, "OriginalFilename": "Control D10.exe", "ProductName": NOMBRE,
              "ProductVersion": VERSION, "LegalCopyright": marca.DERECHOS}
    cadenas = b"".join(_bloque(c, (v + "\0").encode("utf-16-le")) for c, v in textos.items())
    tabla = _bloque("040904B0", hijos=cadenas)
    sfi = _bloque("StringFileInfo", hijos=tabla)
    var = _bloque("Translation", struct.pack("<HH", 0x0409, 0x04B0), tipo=0)
    vfi = _bloque("VarFileInfo", hijos=var)
    fijo = struct.pack("<13I", 0xFEEF04BD, 0x00010000, *(V[0] << 16 | V[1], V[2] << 16 | V[3]) * 2, 0x3F, 0,
                       0x00040004, 0x1, 0, 0, 0)                 # VOS_NT_WINDOWS32, VFT_APP
    return _bloque("VS_VERSION_INFO", fijo, tipo=0, hijos=sfi + vfi)


def iconos():
    """.ico → [(id, imagen)] y el grupo (GRPICONDIR) que las une."""
    d = open(ICONO, "rb").read()
    _, _, n = struct.unpack_from("<HHH", d, 0)
    imagenes, grupo = [], struct.pack("<HHH", 0, 1, n)
    for i in range(n):
        bw, bh, colores, res, planos, bits, tam, off = struct.unpack_from("<BBBBHHII", d, 6 + 16 * i)
        imagenes.append((i + 1, d[off:off + tam]))
        grupo += struct.pack("<BBBBHHIH", bw, bh, colores, res, planos, bits, tam, i + 1)
    return imagenes, grupo


def poner(h, tipo, nombre, datos):
    buf = ctypes.create_string_buffer(datos, len(datos)) if datos is not None else None
    if not k.UpdateResourceW(h, tipo, nombre, LANG, buf, len(datos) if datos else 0):
        raise OSError(ctypes.get_last_error(), f"UpdateResource {tipo}/{nombre}")


def main():
    shutil.copy2(os.path.join(BASE, "pythonw.exe"), EXE)
    for dll in ("python312.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        shutil.copy2(os.path.join(BASE, dll), os.path.join(AQUI, dll))
    with open(os.path.join(AQUI, "pyvenv.cfg"), "w", encoding="utf-8") as f:
        f.write(f"home = {BASE}\ninclude-system-site-packages = true\nversion = {sys.version.split()[0]}\n")

    imagenes, grupo = iconos()
    h = k.BeginUpdateResourceW(EXE, False)
    if not h:
        raise OSError(ctypes.get_last_error(), "BeginUpdateResource")
    for i in range(1, 13):                 # los 12 iconos de Python fuera
        poner(h, RT_ICON, i, None)
    for i, im in imagenes:
        poner(h, RT_ICON, i, im)
    poner(h, RT_GROUP_ICON, 1, grupo)
    poner(h, RT_VERSION, 1, version())
    if not k.EndUpdateResourceW(h, False):
        raise OSError(ctypes.get_last_error(), "EndUpdateResource")
    print("Hecho:", EXE)


if __name__ == "__main__":
    main()
