"""Ventanita «Elige una tecla»: el teclado latinoamericano dibujado (y el ratón). Solo con clics, como pidió el usuario.

    elegir_tecla.abrir(ventana, "Título", al_elegir, raton=True, nada=True, marcadas={"sc:39"})
al_elegir(ident) recibe «sc:39», «raton:izq» o «nada».
"""
import tkinter as tk

from pinta import Lienzo
from tema import C
from teclado_tabla import F8, FILAS, RATON, ident, nombre_tecla

U, G, KH = 46, 4, 40          # unidad de tecla, hueco, alto de tecla


def abrir(v, titulo, al_elegir, raton=True, nada=True, marcadas=(), prohibir_f8=True):
    top = tk.Toplevel(v.root)
    top.title(titulo)
    top.resizable(False, False)
    top.transient(v.root)
    ancho = int(16 * U + 40)
    alto = 70 + 6 * (KH + G) + (70 if raton or nada else 20) + 10
    x = v.root.winfo_rootx() + (v.root.winfo_width() - ancho) // 2
    y = v.root.winfo_rooty() + getattr(v.cv, "margen", (0, 0))[1] + 90     # (en pantalla completa, bajo la barra)
    top.geometry(f"{ancho}x{alto}+{x}+{y}")
    cv = Lienzo(top, ancho, alto, bg=C["panel"])
    cv.pack()
    v.dialogo = top                        # para las pruebas

    def elegir(idt):
        top.destroy()
        al_elegir(idt)

    cv.tx(20, 26, titulo, 17, C["txt"], "b", "lm")
    cv.tx(ancho - 20, 26, "Haz clic en una tecla", 12, C["txt2"], anchor="rm")
    y0 = 56
    for r, fila in enumerate(FILAS):
        x = 20
        y = y0 + r * (KH + G)
        for sc, w in fila:
            aw = U * w - G
            if sc is not None:
                idt = ident(sc)
                txt = nombre_tecla(idt, True)
                bloq = prohibir_f8 and sc == F8
                on = idt in marcadas
                cv.rr(x, y, aw, KH, 8, fill=C["acc_suave"] if on else (C["card"] if bloq else C["card2"]),
                      outline=C["acc"] if on else C["line"], tags="t")
                cv.tx(x + aw / 2, y + KH / 2, txt, 13 if len(txt) < 3 else 11,
                      C["txt3"] if bloq else (C["sobre_acc"] if on else C["txt"]), "sb" if on else "r", "mm", tags="t")
                if bloq:
                    cv.zona("t", x, y, x + aw, y + KH,
                            lambda: v.toast("F8 es la tecla de emergencia: siempre suelta todo."))
                else:
                    tope = cv.rr(x, y, aw, KH, 8, fill=(255, 255, 255, 26) if C["nombre"] == "oscuro" else (0, 0, 0, 16),
                                 tags="t")
                    cv.itemconfigure(tope, state="hidden")
                    cv.zona("t", x, y, x + aw, y + KH, lambda i=idt: elegir(i),
                            lambda t=tope: cv.itemconfigure(t, state="normal"),
                            lambda t=tope: cv.itemconfigure(t, state="hidden"))
            x += U * w
    y = y0 + 6 * (KH + G) + 14
    x = 20
    if raton:
        for idt, nombre in RATON:
            w = cv.ancho_texto(nombre, 12, "sb") + 28
            on = idt in marcadas
            cv.rr(x, y, w, 34, 17, fill=C["acc"] if on else C["card2"], outline=C["acc2"] if on else C["line2"],
                  tags="t")
            cv.tx(x + w / 2, y + 17, nombre, 12, C["sobre_acc"] if on else C["txt"], "sb", "mm", tags="t")
            cv.zona("t", x, y, x + w, y + 34, lambda i=idt: elegir(i))
            x += w + 8
    if nada:
        cv.boton(x, y, 120, 34, "Sin función", "sec", 12, al_clic=lambda: elegir("nada"), tags="t")
    cv.boton(ancho - 140, y, 120, 34, "Cancelar", "sec", 12, al_clic=top.destroy, tags="t")
    top.bind("<Escape>", lambda e: top.destroy())
    top.grab_set()
    return top
