# -*- coding: utf-8 -*-
"""Pantalla de elegir chico o chica: los dos recuadros y una maqueta.

Los dos recuadros salen del tablero de letras de la pantalla del nombre
(namingScreen2, dibujo 0, 288x160 ci4), solo con piezas suyas:
  - el panel verde sin las casillas: sus filas de sombra de arriba (D), su
    columna de sombra de la izquierda (D) y el verde (C);
  - cada recuadro es el tablero con un trozo del medio quitado: la parte
    izquierda (poste, cabos de los troncos y el principio de los troncos) y
    la derecha (final de los troncos, poste y sombra). El corte se hace en la
    columna donde los troncos de las dos partes más se parecen.
El tronco del nombre (dibujo 8, que la animación 0 pinta junto al tablero) se
deja transparente.

Uso: python3 herramientas/eleccion_recuadros.py [maqueta.png]
Escribe mod/src/eleccion_data.h (los píxeles nuevos, ya en ci4) y la maqueta.
"""
import os
import struct
import sys

sys.path.insert(0, "herramientas")
from tablero_ci import leer
from hm64_dump_player import write_png

W, H = 288, 160
ANCHO = int(os.environ.get("ANCHO", "136"))   # ancho de cada recuadro
C, D, E = 0xC, 0xD, 0xE


def limpiar_panel(idx):
    """Quita las casillas: el panel queda con su sombra (D) y su verde (C)."""
    out = list(idx)
    for y in range(21, 131):
        for x in range(16, 271):
            out[y * W + x] = C
    return out


def mejor_corte(idx, ancho):
    """Columna a: el recuadro es tablero[0:a] + tablero[288-(ancho-a):288].
    Se busca la a en la que la columna a del tablero se parece más a la que la
    sustituye (la 288-ancho+a), en las filas de los troncos."""
    filas = list(range(8, 19)) + list(range(131, 142))
    mejor = None
    for a in range(24, ancho - 24):
        b = W - ancho + a
        dif = sum(1 for y in filas if idx[y * W + a] != idx[y * W + b])
        dif += sum(1 for y in filas if idx[y * W + a - 1] != idx[y * W + b - 1])
        if mejor is None or dif < mejor[0]:
            mejor = (dif, a)
    return mejor[1], mejor[0]


def recuadro(idx, ancho, a):
    """Un recuadro de ancho x 160 (lista de filas)."""
    b0 = W - ancho + a
    filas = []
    for y in range(H):
        fila = idx[y * W: y * W + a] + idx[y * W + b0: (y + 1) * W]
        filas.append(fila)
    return filas


def dos_recuadros(idx):
    limpio = limpiar_panel(idx)
    a, dif = mejor_corte(limpio, ANCHO)
    r = recuadro(limpio, ANCHO, a)
    hueco = W - 2 * ANCHO
    out = []
    for y in range(H):
        out += r[y] + [0] * hueco + r[y]
    assert len(out) == W * H
    return out, a, dif


def ci4(idx, w, h):
    out = bytearray()
    for y in range(h):
        for x in range(0, w, 2):
            out.append((idx[y * w + x] << 4) | idx[y * w + x + 1])
    return bytes(out)


def main():
    w, h, idx, pal, addr, flags = leer("namingScreen2", 0)
    assert (w, h, flags) == (W, H, 0x10)
    nuevo, a, dif = dos_recuadros(idx)
    print("recuadros de %d de ancho, hueco %d; corte en la columna %d (%d píxeles distintos en los troncos)"
          % (ANCHO, W - 2 * ANCHO, a, dif))
    # Dónde está cada dibujo en el búfer (NAMING_SCREEN_TEXTURE_BUFFER): la
    # textura de namingScreen2 se copia entera desde su inicio en la ROM.
    base = 0xD1DE00
    w8, h8, idx8, pal8, addr8, fl8 = leer("namingScreen2", 8)
    assert pal8[0][3] == 0 and pal[0][3] == 0
    datos = ci4(nuevo, W, H)
    lineas = [
        "// Generado por herramientas/eleccion_recuadros.py (no editar a mano): los dos",
        "// recuadros de la pantalla de elegir chico o chica, hechos con piezas del",
        "// tablero de letras (namingScreen2, dibujo 0). Van en el búfer de texturas",
        "// de la pantalla del nombre, en lugar de los píxeles del tablero; el",
        "// tronco del nombre (dibujo 8) se deja transparente.",
        "",
        "#define ELECCION_TABLERO_OFFSET 0x%X   // píxeles del dibujo 0 en el búfer" % (addr - base),
        "#define ELECCION_TABLERO_W %d" % W,
        "#define ELECCION_TABLERO_H %d" % H,
        "#define ELECCION_TRONCO_OFFSET 0x%X    // píxeles del dibujo 8 en el búfer" % (addr8 - base),
        "#define ELECCION_TRONCO_W %d" % w8,
        "#define ELECCION_TRONCO_H %d" % h8,
        "#define ELECCION_TRONCO_BYTES %d" % (w8 * h8 // 2),
        "#define ELECCION_RECUADRO_ANCHO %d" % ANCHO,
        "",
        "static const unsigned char eleccion_tablero[%d] = {" % len(datos),
    ]
    for i in range(0, len(datos), 16):
        lineas.append("    " + " ".join("0x%02X," % v for v in datos[i:i + 16]))
    lineas.append("};")
    open("mod/src/eleccion_data.h", "w", encoding="utf-8").write("\n".join(lineas) + "\n")
    print("escrito mod/src/eleccion_data.h:", len(datos), "bytes; tablero en +0x%X, tronco en +0x%X"
          % (addr - base, addr8 - base))
    # Imagen de los recuadros solos (x3).
    if len(sys.argv) > 1:
        esc = 3
        filas = []
        for y in range(H):
            fila = bytearray()
            for x in range(W):
                c = pal[nuevo[y * W + x]]
                px = bytes((c[0], c[1], c[2], 255)) if c[3] else bytes((60, 60, 80, 255))
                fila += px * esc
            for _ in range(esc):
                filas.append(fila)
        write_png(sys.argv[1], W * esc, H * esc, filas)
        print("escrita", sys.argv[1])


if __name__ == "__main__":
    main()
