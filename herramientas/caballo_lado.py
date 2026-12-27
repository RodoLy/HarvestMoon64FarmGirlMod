# -*- coding: utf-8 -*-
"""Ella a caballo de lado (W; el juego da la vuelta para E).

El caballo de la carrera de BTN (grupo 0x7f3858c) es el mismo que el del chico
en HM64, dibujado igual: con su silueta del cuerpo para abajo encajada, las
imágenes 47-52 coinciden píxel a píxel con los 6 pasos del galope del chico
(940-945), las 53-58 también (es la misma zancada otra vez, con otra mano) y
la 59 (parada) con él parado (862). Por eso aquí se encaja por el caballo y no
por el asiento: los cascos de ella pisan donde los de él.

Al paso BTN no tiene al caballo andando: va la 59 con las patas del caballo
del chico andando (910-915) de la tripa para abajo.

Las imágenes van como en generar_granjera: (ancho, alto, píxeles, paleta),
con los colores de 15 bits (r | g << 5 | b << 10; 0 es transparente).
"""


def _rgb(v):
    v &= 0x7FFF
    return (v & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, ((v >> 10) & 31) * 255 // 31


def _transparente(img):
    clut = img[3]
    return clut.index(0) if 0 in clut else 0


def opacos(img):
    """{(x, y): color} de los píxeles que se ven."""
    w, h, pix, clut = img
    clear = _transparente(img)
    out = {}
    for i in range(w * h):
        v = pix[i]
        if v != clear and v < len(clut) and clut[v]:
            out[(i % w, i // w)] = clut[v]
    return out


def encaje(base, img, filas, columnas=None, radio=(10, 8)):
    """(solape, dx, dy) que mejor pone img sobre base (el píxel (x, y) de img
    va a (x + dx, y + dy)): solape de siluetas (intersección entre unión) en
    las filas filas = (y0, y1) de base, y si se da, solo en las columnas
    columnas = (x0, x1) de base."""
    mb, mi = set(opacos(base)), set(opacos(img))
    y0, y1 = filas
    x0, x1 = columnas if columnas else (-10 ** 6, 10 ** 6)
    dentro = lambda p: y0 <= p[1] <= y1 and x0 <= p[0] <= x1
    cb = {p for p in mb if dentro(p)}
    # Punto de partida: los cascos al mismo suelo y, en esas filas, los bordes
    # izquierdos (los de toda la imagen pueden ser la cabeza en una y las
    # patas en otra).
    sy = max(y for _, y in mb) - max(y for _, y in mi)
    sx = min(x for x, _ in cb) - min(x for x, y in mi if y0 <= y + sy <= y1)
    mejor = None
    for dx in range(sx - radio[0], sx + radio[0] + 1):
        for dy in range(sy - radio[1], sy + radio[1] + 1):
            s = {(x + dx, y + dy) for x, y in mi}
            s = {p for p in s if dentro(p)}
            if not s:
                continue
            v = len(s & cb) / len(s | cb)
            if mejor is None or v > mejor[0]:
                mejor = (v, dx, dy)
    return mejor


def lienzo_con(chico, puntos):
    """El lienzo del chico con los puntos [(x, y, color)] (en sus
    coordenadas). Crece igual por los dos lados, para que su centro siga
    siendo el del chico (el juego lo pone en el ancla): de ancho a múltiplo
    de 8 (el juego carga la textura en bloques de 8 bytes; con otro ancho las
    franjas en que la dibuja salen desalineadas, con rayas) y de alto lo que
    haga falta arriba y abajo."""
    bw, bh = chico[0], chico[1]
    xs = [x for x, _, _ in puntos]
    ys = [y for _, y, _ in puntos]
    crece = max(0, -min(xs), max(xs) - (bw - 1))
    crece = (crece + 3) // 4 * 4
    crece_y = max(0, -min(ys), max(ys) - (bh - 1))
    W, H = bw + 2 * crece, bh + 2 * crece_y
    clut, tabla = [0], {}
    out = bytearray(W * H)
    for x, y, c in puntos:
        if c not in tabla:
            tabla[c] = len(clut)
            clut.append(c)
        out[(y + crece_y) * W + x + crece] = tabla[c]
    assert len(clut) <= 256, len(clut)
    return W, H, bytes(out), clut


def caballo_entero(chico, btn, alto=24):
    """El dibujo entero de BTN (ella y su caballo) encajado por la silueta
    del caballo (las alto filas de abajo) en el lienzo del chico.
    Devuelve (imagen, solape)."""
    mc = opacos(chico)
    suelo = max(y for _, y in mc)
    solape, dx, dy = encaje(chico, btn, (suelo - alto + 1, suelo))
    puntos = [(x + dx, y + dy, c) for (x, y), c in opacos(btn).items()]
    return lienzo_con(chico, puntos), solape


def _cercano(c, paleta):
    r, g, b = _rgb(c)
    return min(paleta, key=lambda p: (lambda q: (q[0] - r) ** 2 + (q[1] - g) ** 2 + (q[2] - b) ** 2)(_rgb(p)))


def caballo_al_paso(chico, btn, patas=14, cuerpo=(26, 12)):
    """Al paso: btn (ella con el caballo parado) encajado por el cuerpo del
    caballo (de cuerpo[0] a cuerpo[1] filas sobre los cascos del chico), y
    de la tripa para abajo (patas filas sobre los cascos del caballo de BTN
    ya encajado) las patas del caballo del chico, con el color más parecido
    de los de abajo de la imagen de BTN (son el mismo caballo).
    Devuelve (imagen, solape del cuerpo, fila del corte en el lienzo)."""
    mc = opacos(chico)
    suelo = max(y for _, y in mc)
    solape, dx, dy = encaje(chico, btn, (suelo - cuerpo[0], suelo - cuerpo[1]), radio=(6, 4))
    mb = {(x + dx, y + dy): c for (x, y), c in opacos(btn).items()}
    corte = max(y for _, y in mb) - patas + 1
    paleta = sorted({c for (x, y), c in mb.items() if y >= corte})
    puntos = [(x, y, c) for (x, y), c in mb.items() if y < corte]
    puntos += [(x, y, _cercano(c, paleta)) for (x, y), c in mc.items() if y >= corte]
    return lienzo_con(chico, puntos), solape, corte


def mejor_de(chico, imagenes, alto=24):
    """(n, imagen, solape) de la imagen de BTN (de {n: imagen}) cuyo caballo
    mejor encaja en el del chico (las alto filas de abajo)."""
    mejor = None
    for n, img in sorted(imagenes.items()):
        nuevo, solape = caballo_entero(chico, img, alto)
        if mejor is None or solape > mejor[2]:
            mejor = (n, nuevo, solape)
    return mejor
