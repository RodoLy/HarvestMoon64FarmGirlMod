"""Herramientas de frente (abajo) y de espaldas (arriba) de la granjera.

BTN solo dibuja a la chica con herramientas en diagonal; el chico de HM64
las usa también recto hacia abajo y hacia arriba. Esas poses se montan sin
dibujar nada, con piezas que ya existen:

- el cuerpo, de sus propios dibujos de BTN: de frente con la mano derecha
  junto a la cara (80) y la izquierda en el pecho (la de la 176); de frente
  de pie con los brazos pegados (su dibujo de frente sin los puños); de
  espaldas de pie (la vista N) y de espaldas inclinada hacia delante (161,
  pescando: sin la caña, y lo que tapaba, con su pelo del otro lado);
- la herramienta, la del chico en el mismo momento: recortada de su
  fotograma (hoja o cabeza y mango, rectos) y puesta respecto a las manos de
  ella igual que respecto a las de él;
- los guantes, los suyos, movidos a donde el chico tiene las manos.

Cada pose sigue la del chico:
- abajo cargando: la herramienta en alto a un lado de la cabeza, con el mango
  en la mano levantada y la otra mano en el pecho. Lo de arriba (hoja,
  cabeza del martillo) va detrás del pelo, como cuando el chico carga más.
- abajo golpeando: las manos juntas delante de la tripa y la herramienta
  recta hacia abajo, tapándole las piernas.
- arriba cargando: de pie, sin brazos a la vista; la herramienta le tapa el
  lado derecho.
- arriba golpeando: inclinada hacia delante, los guantes a los lados de la
  cintura y lo que asoma de la herramienta por encima del hombro derecho.

crear() devuelve las imágenes {"HERR_<herramienta>_<S|N>_<carga|golpe>"} y,
de cada una, su ancla: (columna del centro de su cabeza, fila de abajo de
sus botas). Con ella el generador la pone en su sitio aunque la herramienta
le tape los pies o le salga por encima de la cabeza: las botas en el suelo
de cuando está de pie y la cabeza movida de lado lo mismo que la del chico
en esa pose.
"""
import os
import vistas_rectas as vr


# --- Piezas: {(x, y): (r, g, b)} --------------------------------------------

def capa(img):
    """Lo que se ve de img: {(x, y): (r, g, b)} (sin los transparentes)."""
    w, h, pix, clut = img
    out = {}
    for y in range(h):
        for x in range(w):
            c = vr.rgb(clut, pix[y * w + x])
            if c is not None:
                out[(x, y)] = c
    return out


def zona(cp, caja, prueba=lambda c: True):
    """Lo de cp dentro de caja (x0, y0, x1, y1 incluidos) que cumple prueba."""
    x0, y0, x1, y1 = caja
    return {p: c for p, c in cp.items() if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and prueba(c)}


def sin(cp, *quitar):
    out = dict(cp)
    for q in quitar:
        for p in q:
            out.pop(p, None)
    return out


def mover(cp, dx, dy):
    return {(x + dx, y + dy): c for (x, y), c in cp.items()}


def centro(cp):
    xs = [x for x, _ in cp]
    ys = [y for _, y in cp]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def a_punto(cp, punto):
    """cp movido para que su centro caiga en punto."""
    cx, cy = centro(cp)
    return mover(cp, round(punto[0] - cx), round(punto[1] - cy))


def montar(*capas):
    """Las capas una encima de otra (la última, delante)."""
    out = {}
    for c in capas:
        out.update(c)
    return out


def _componentes(puntos, diagonal=False):
    """Las manchas de puntos (en cruz; con diagonal, también en diagonal), de
    la más grande a la más pequeña."""
    puntos = set(puntos)
    vecinos = [(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)
               if (i or j) and (diagonal or not (i and j))]
    out = []
    while puntos:
        p = puntos.pop()
        pila, comp = [p], {p}
        while pila:
            x, y = pila.pop()
            for q in ((x + i, y + j) for i, j in vecinos):
                if q in puntos:
                    puntos.remove(q)
                    comp.add(q)
                    pila.append(q)
        out.append(comp)
    return sorted(out, key=len, reverse=True)


def _gris(c):
    return max(c) - min(c) < 32 and 45 < max(c)


def _marron(c):
    r, g, b = c
    return 40 < r < 200 and g < r * 0.75 and g - b > 12


def guante(cp, punto, radio=6):
    """El guante blanco de cp más cerca de punto, con su borde oscuro."""
    blancos = [p for p, c in cp.items() if vr.es_guante(c)
               and abs(p[0] - punto[0]) <= radio and abs(p[1] - punto[1]) <= radio]
    comp = min(_componentes(blancos)[:3],
               key=lambda k: min(abs(x - punto[0]) + abs(y - punto[1]) for x, y in k))
    todo = set(comp)
    for x, y in comp:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (x + dx, y + dy)
                c = cp.get(q)
                if c is not None and q not in todo and (sum(c) < 260 or _gris(c)) \
                        and not vr.es_pelo(c) and not vr.es_bota(c):
                    todo.add(q)
    return {p: cp[p] for p in todo}


def es_gorra(c):
    """Azul de la gorra del chico."""
    r, g, b = c
    return b >= r + 70 and b >= g + 20


def es_herramienta_chico(c, solo_gris=False):
    """Gris de la hoja o la cabeza y (si no solo_gris) marrón del mango; no el
    blanco de los guantes."""
    r, g, b = c
    gris = max(c) - min(c) < 45 and 60 <= max(c) < 236
    if solo_gris:
        return gris
    return gris or (r > g > b and r - b > 40 and r < 170)


def herramienta(chico, cajas):
    """La herramienta del fotograma del chico: lo de las cajas (x0, y0, x1, y1,
    "g" solo el gris o "gm" también el marrón del mango; con "x", también el
    casi negro, la cara en sombra de la cabeza del martillo o del hacha), con
    su borde oscuro pegado. En coordenadas del fotograma de él."""
    ch = capa(chico)
    out = {}
    for x0, y0, x1, y1, tipo in cajas:
        caja = zona(ch, (x0, y0, x1, y1))
        piezas = {p: c for p, c in caja.items()
                  if es_herramienta_chico(c, tipo.startswith("g") and "m" not in tipo)
                  or ("x" in tipo and max(c) < 70)}
        for (x, y) in list(piezas):
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in caja and q not in piezas and max(caja[q]) < 70:
                    piezas[q] = caja[q]
        out.update(piezas)
    # Los huecos que deja dentro también son suyos: la marca naranja de la
    # cabeza del martillo y del hacha, el remache de la azada (su naranja más
    # vivo no pasa por es_herramienta_chico). Sin esto se veía el suelo por el
    # agujero (el martillo hacia arriba, cargando). Un hueco es un trozo
    # pequeño de él rodeado de herramienta (al menos 3/4 de su borde; el resto
    # es aire, como la marca del hacha, en el canto); el cuerpo de él toca
    # sobre todo aire. Menos el blanco de los guantes y el azul de la ropa.
    for comp in _componentes(p for p in ch if p not in out):
        if len(comp) > 16:
            continue
        borde = {q for x, y in comp
                 for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))} - comp
        if 4 * len(borde & out.keys()) >= 3 * len(borde) \
                and all(_de_la_herramienta(ch[p]) for p in comp):
            out.update({p: ch[p] for p in comp})
    return out


def _de_la_herramienta(c):
    """Color que puede ser de un hueco de la herramienta: oscuro (sus bordes)
    o cálido (sus marcas), sin el blanco de los guantes."""
    return max(c) < 70 or (c[0] >= c[2] and not vr.es_guante(c))


def a_imagen(lienzo, crudo=0):
    """Imagen indexada (w, h, pix, clut) con paleta propia (la herramienta del
    chico trae colores que no están en las de ella) y su esquina (x0, y0).
    Los colores con un cuarto valor (los del chico) llevan la marca crudo."""
    x0 = min(x for x, _ in lienzo)
    y0 = min(y for _, y in lienzo)
    w = max(x for x, _ in lienzo) - x0 + 1
    h = max(y for _, y in lienzo) - y0 + 1
    colores = sorted({tuple(c) for c in lienzo.values()})
    if len(colores) > 255:
        raise ValueError("pose con %d colores (caben 255)" % len(colores))
    indice = {c: k + 1 for k, c in enumerate(colores)}
    clut = [0] + [(((c[0] >> 3) | ((c[1] >> 3) << 5) | ((c[2] >> 3) << 10)) or 1)
                  | (crudo if len(c) > 3 else 0) for c in colores]
    pix = bytearray(w * h)
    for (x, y), c in lienzo.items():
        pix[(y - y0) * w + x - x0] = indice[tuple(c)]
    return (w, h, bytes(pix), clut), (x0, y0)


FILAS_CORONILLA = 12


def centro_pelo(cp):
    """Columna del centro de su cabeza: el centro del pelo en sus
    FILAS_CORONILLA filas de arriba (la coronilla, igual a los dos lados de
    frente y de espaldas; más abajo caen mechones o asoma una mano)."""
    pelo = [(x, y) for (x, y), c in cp.items() if vr.es_pelo(c)]
    arriba = min(y for _, y in pelo)
    xs = [x for x, y in pelo if y < arriba + FILAS_CORONILLA]
    return (min(xs) + max(xs) + 1) // 2


def ancla(cuerpo):
    """(centro x de la cabeza, fila de las suelas) del cuerpo, sin la
    herramienta."""
    return centro_pelo(cuerpo), max(y for _, y in cuerpo)


def botas(cuerpo):
    """Centro x de sus botas: el de lo que tiene en la quinta parte de abajo
    de la figura (sin la herramienta)."""
    arriba, abajo = min(y for _, y in cuerpo), max(y for _, y in cuerpo)
    desde = abajo + 1 - max(1, (abajo - arriba + 1) // 5)
    xs = [x for x, y in cuerpo if y >= desde]
    return (min(xs) + max(xs) + 1) // 2


def borde_derecho(cp, y0, y1):
    return max(x for (x, y) in cp if y0 <= y <= y1)


# --- Los cuerpos de ella ------------------------------------------------------

def espalda_inclinada(img):
    """Su 161 (de espaldas, inclinada pescando) sin la caña. Lo que la caña
    tapaba de su lado derecho (el pelo, el codo que asoma) se rellena con su
    lado izquierdo en espejo: el pelo cae igual a los dos lados."""
    cp = capa(img)

    def es_cana(p, c):
        x, y = p
        if x >= 24 and 16 <= y <= 29:
            return True  # la caña, fuera del pelo
        if 13 <= x <= 20 and 22 <= y <= 27:
            # el mango, que cruza la melena por abajo, encima de la mochila:
            # todo lo que no es rubio (ni sus sombras) ni naranja de la mochila
            return not (vr.es_rubio(c) or vr.es_naranja(c))
        if x >= 18 and 18 <= y <= 28:
            # el carrete y el arranque, encima del pelo: negro, gris o blanco
            return max(c) < 60 or not (vr.es_pelo(c) or _marron(c) or vr.es_naranja(c))
        return False

    cana = {p for p, c in cp.items() if es_cana(p, c)}
    eje = 27  # el pelo va de la columna 2 a la 25 (el codo, de la 0 a la 27)
    out = sin(cp, cana)
    for (x, y) in cana:
        q = (eje - x, y)
        if q in cp and q not in cana:
            out[(x, y)] = cp[q]
    for (x, y), c in cp.items():
        if 18 <= y <= 28 and x <= 5 and (eje - x, y) not in out:
            out[(eje - x, y)] = c
    return out


# --- Las poses ----------------------------------------------------------------

# De cada herramienta, el fotograma del chico de donde sale en cada pose y las
# cajas que se recortan (x0, y0, x1, y1, "g" o "gm"; ver herramienta()).
#   S_carga: "agarre", el punto del mango de él que va en el centro del
#     guante levantado de ella; "detras_hasta", la última fila (de él) de lo
#     que va detrás de su pelo (la hoja, la cabeza del martillo).
#   S_golpe: "agarre", el punto de él que va entre sus dos manos. Las cajas,
#     justas a la herramienta: hasta la 0.5.39 se colaban la bota del chico
#     junto a la hoja de la azada (columnas 18-19) y junto al mango del hacha
#     (columnas 7 y 12), y su pelo y su pañuelo encima del martillo (filas
#     26-28), y en ella salían como rayas negras y marrones.
POSES = {
    "azada": {
        "S_carga": {"chico": 575, "cajas": [(0, 0, 14, 14, "g"), (6, 9, 9, 35, "gm")],
                    "agarre": (7, 25), "detras_hasta": 14},
        "S_golpe": {"chico": 580, "cajas": [(3, 30, 17, 49, "gm")], "agarre": (16, 28)},
        "N_carga": {"chico": 603, "cajas": [(16, 9, 31, 34, "gm")]},
        "N_golpe": {"chico": 606, "cajas": [(26, 3, 29, 23, "g"), (20, 0, 26, 7, "gm")]},
    },
    "hacha": {
        "S_carga": {"chico": 7, "cajas": [(3, 0, 7, 32, "gm")], "agarre": (5, 35), "detras_hasta": -1},
        "S_golpe": {"chico": 329, "cajas": [(8, 33, 11, 57, "gm")], "agarre": (10, 30)},
        "N_carga": {"chico": 560, "cajas": [(25, 0, 30, 30, "gm"), (22, 6, 24, 30, "gm")]},
        "N_golpe": {"chico": 571, "cajas": []},
    },
    "martillo": {
        "S_carga": {"chico": 303, "cajas": [(2, 2, 21, 27, "g"), (10, 24, 13, 28, "gm")],
                    "agarre": (12, 31), "detras_hasta": 27},
        "S_golpe": {"chico": 310, "cajas": [(2, 29, 20, 58, "gm")], "agarre": (19, 29)},
        "N_carga": {"chico": 391, "cajas": [(18, 5, 38, 29, "gm")]},
        "N_golpe": {"chico": 396, "cajas": [(13, 2, 29, 24, "g"), (19, 2, 24, 8, "gm")]},
    },
}

# Dónde van sus guantes (centro) en cada cuerpo:
# - de frente golpeando, juntos delante de la tripa, al final de las mangas
#   (en su dibujo de frente de pie, 24 de ancho; el pelo de la 2 a la 21);
GUANTES_S_GOLPE = ((8, 33), (15, 33))
# - de espaldas golpeando, a los lados de la cintura, donde asoman los codos
#   bajo el pelo en la 161.
GUANTES_N_GOLPE = ((3, 26), (24, 26))

# De frente golpeando, el chico se inclina hacia delante (se le ve la
# coronilla de la gorra) y se va levantando: lo alto de su gorra baja respecto
# a cuando está de pie 8, 6 y 5 píxeles con el hacha (362, 334, 329) y el
# martillo (313, 311, 310) y 5, 3 y 1 con la azada (578, 579, 580; medido con
# tmp/medir_golpes.py). Ella, con sus dibujos de frente de BTN agachada y
# mirando abajo, sin los puños (del grupo de frente: el 7, el más agachado,
# baja 6 píxeles; el 6, 4; el 8, 3; el 2, de pie): cada fotograma, el que baja
# más parecido. Los guantes, juntos delante de la tripa a la misma altura
# respecto al bajo del peto que en la de pie, y la herramienta, la del
# fotograma modelo (POSES), en sus manos. Hasta la 0.5.38 tenía una sola pose,
# de pie, mientras él se agachaba y se levantaba. {herramienta: {fotograma:
# dibujo}}; el 2 es la pose de pie (HERR_<herramienta>_S_golpe).
GOLPE_S_CUERPOS = {
    "azada": {578: 6, 579: 8, 580: 2},
    "hacha": {362: 7, 334: 7, 329: 6},
    "martillo": {313: 7, 311: 7, 310: 6},
}


def golpe_s_nombre(herr, c):
    """El nombre de la pose de ella en el fotograma c del chico golpeando de
    frente con herr (ver GOLPE_S_CUERPOS)."""
    if GOLPE_S_CUERPOS[herr][c] == 2:
        return "HERR_%s_S_golpe" % herr
    return "HERR_%s_S_golpe_%d" % (herr, c)


# Las cargas de los niveles 2 y 3, de frente (S) y de espaldas (N): el chico
# hace tres poses distintas (de frente la herramienta se le va inclinando
# hacia su derecha y se echa a un lado; de espaldas la va bajando por su
# izquierda, la nuestra derecha, cada vez más), y ella tenía la misma en los
# tres niveles (la del nivel 1, en POSES). Ahora, en cada nivel su mismo
# cuerpo con la herramienta del chico de ese fotograma, puesta igual que la
# del nivel 1:
# - de frente, por el guante de él que la coge (agarre) en su mano
#   levantada; lo que queda por encima de detras_hasta, detrás de su pelo.
#   En los niveles 2 y 3 de la azada y del martillo (por_cabeza) el mango
#   queda detrás de la cabeza de él y solo asoma la hoja (o la cabeza del
#   martillo), pegada a su cabeza: en ella, toda detrás, a la misma altura
#   respecto a lo alto de su pelo que en él respecto a lo alto de la gorra,
#   y con lo que toca la cabeza de él en el borde izquierdo de su pelo (por
#   su guante quedaba suelta, lejos de la cabeza). Las cajas no cogen el
#   gris de la sombra de los guantes de él;
# - de espaldas, por los pies y el borde derecho de la cabeza, con su
#   guante derecho donde el de él coge el mango (guante; en el nivel 1 no
#   se le ve).
CARGAS = {
    "azada": {
        "S": {576: {"cajas": [(0, 1, 14, 14, "g"), (0, 15, 10, 22, "g")], "por_cabeza": True,
                    "mango": (575, (6, 9, 9, 35, "gm"), (7, 25))},
              577: {"cajas": [(6, 0, 20, 20, "g"), (6, 21, 15, 24, "g")], "por_cabeza": True,
                    "mango": (575, (6, 9, 9, 35, "gm"), (7, 25))}},
        "N": {604: {"cajas": [(22, 10, 26, 17, "gm"), (23, 18, 31, 23, "gm"), (17, 24, 31, 43, "gm")],
                    "guante": (25, 20)},
              605: {"cajas": [(24, 10, 28, 25, "gm"), (25, 26, 28, 34, "gm"), (19, 35, 34, 48, "gm")],
                    "guante": (26, 21.5)}},
    },
    "hacha": {
        "S": {8: {"cajas": [(3, 0, 7, 23, "gm")], "agarre": (4, 26), "detras_hasta": -1},
              323: {"cajas": [(4, 2, 8, 14, "gm")], "agarre": (3, 17), "detras_hasta": -1}},
        "N": {569: {"cajas": [(23, 11, 32, 41, "gmx")], "guante": None},
              570: {"cajas": [(23, 13, 31, 20, "gmx"), (24, 21, 31, 52, "gm")], "guante": (26, 22), "pomo": False}},
    },
    "martillo": {
        "S": {305: {"cajas": [(2, 0, 21, 23, "g"), (2, 24, 9, 29, "g")], "por_cabeza": True},
              306: {"cajas": [(2, 2, 21, 23, "g"), (2, 24, 11, 27, "g")], "por_cabeza": True}},
        "N": {392: {"cajas": [(18, 12, 39, 42, "gm")], "guante": None},
              395: {"cajas": [(25, 10, 33, 18, "gm"), (21, 19, 39, 48, "gmx")], "guante": (28, 18), "pomo": False}},
    },
}


# La cara al cargar de frente: el chico frunce el ceño en el nivel 2 y
# aprieta los ojos en el 3 (576, 8 y 305; 577, 323 y 306). Ella, con los
# ojos de sus dibujos de frente de BTN que miran recto, simétricos respecto
# a su boca (x 15-16): en el 2, los párpados a media asta de la 282, y en el
# 3, los ojos cerrados de la 294 (sentada). Su cara de cargar es la de la 80,
# con los ojos abiertos en x 11-14 y 18-21, y 14-17. Cada fila de los ojos
# sale de una fila de esos dibujos ({nivel: [(dibujo, fila en él, fila en la
# 80)]}, en x 11-21): lo que es ojo (negro, azul, blanco o gris) se pega
# siempre, y su piel solo donde la 80 tenía ojo (el resto de su cara se
# queda como está). Encima de los párpados, la piel de encima de los de la
# 282. Hasta la 0.5.41, con los párpados de la 284, que miran de lado y
# tienen la punta del derecho levantada: la cara salía torcida.
CARA_CARGA = {2: [(282, 16, 14), (282, 16, 15), (282, 17, 16), (282, 18, 17)],
              3: [(282, 16, 14), (282, 16, 15), (294, 18, 16), (282, 19, 17)]}


def es_ojo(c):
    """Lo de los ojos y no de la piel: el negro, el azul, el blanco y el gris."""
    return max(c) < 120 or c[2] >= c[0] or (min(c) > 150 and max(c) - min(c) < 40)


def cara_carga(imgs, cuerpo, nivel):
    """cuerpo (el de cargar de frente) con los ojos de CARA_CARGA[nivel]."""
    out = dict(cuerpo)
    for k, fila, y in CARA_CARGA[nivel]:
        de = capa(imgs[k])
        for x in range(11, 22):
            c = de.get((x, fila))
            if c is not None and (es_ojo(c) or ((x, y) in cuerpo and es_ojo(cuerpo[(x, y)]))):
                out[(x, y)] = c
    return out


# Al cargar de frente con el hacha y el martillo, el chico da un paso con el
# pie de la izquierda de la imagen en el nivel 2 (8 y 305) y sube esa
# rodilla en el 3 (323 y 306), con la otra pierna de pie; con la azada no.
# Ella, con esa pierna de sus dibujos de BTN en lugar de la suya de la 80 (x
# 6-13, y 38-45): en el 2, la del paso de la 300 (la bota 4 px en alto, con
# la punta afuera), y en el 3, la de la 298 (saltando: la bota a la altura
# de la cadera, de lado). {nivel: (dibujo, caja, lo que no es de la pierna,
# (dx, dy) hasta la 80)}; de la 298 no se cogen la sombra de la manga ni el
# tirante de la mochila, que asoman encima de la bota.
# Con la azada también, aunque el chico no lo haga (0.5.53). Solo de frente:
# en diagonal y de lado la azada sigue con sus dibujos de BTN (140-141).
PIE_ARRIBA = ("hacha", "martillo", "azada")
PIERNA_80 = (6, 38, 13, 45)
# Al cargar de espaldas, la herramienta del chico va más hacia el centro de
# ella que respecto a él (px a la izquierda): él se inclina y la lleva
# pegada a la gorra y a la espalda; ella está derecha y, con el pelo, es más
# estrecha abajo: por el borde de la cabeza, la herramienta quedaba fuera de
# ella, como un objeto a su lado. Así le tapa el lado derecho como a él.
MAS_N = {"azada": -4, "hacha": -4, "martillo": -6}
PIERNA_CARGA = {2: (300, (3, 34, 15, 41), (), (-3, 0)),
                3: (298, (2, 26, 11, 36), ((8, 26), (9, 26), (10, 26), (11, 26), (10, 27), (11, 27)), (-3, 2))}


def pierna_carga(imgs, cuerpo, nivel):
    """cuerpo (el de cargar de frente) con la pierna de PIERNA_CARGA[nivel]."""
    k, caja, fuera, (dx, dy) = PIERNA_CARGA[nivel]
    pierna = sin(zona(capa(imgs[k]), caja, lambda c: not vr.es_pelo(c)), {p: 1 for p in fuera})
    return montar(sin(cuerpo, zona(cuerpo, PIERNA_80)), mover(pierna, dx, dy))


# El nivel de cada fotograma de cargar de frente (las claves de CARGAS no
# van en orden: el hacha del nivel 3 es la 323 y la del 2, la 8).
NIVEL_S = {576: 2, 577: 3, 8: 2, 323: 3, 305: 2, 306: 3}


def carga_nombre(herr, lado, c):
    """El nombre de la pose de ella en el fotograma c del chico cargando
    hacia lado ("S" o "N") con herr en el nivel 2 o 3 (ver CARGAS)."""
    return "HERR_%s_%s_carga_%d" % (herr, lado, c)


def _bajo_del_peto(cp):
    """La última fila del azul de su peto (en el centro: sin las mangas)."""
    return max(y for (x, y), c in cp.items() if vr.es_azul(c) and 6 <= x <= 17)


def cuerpos(imgs, rectas, frente):
    """Sus cuerpos rectos para las herramientas (ver arriba): {"carga_s",
    "mano_alta", "golpe_s", "guantes_s", "carga_n", "guantes_n", "golpe_n"}.

    imgs: las imágenes de campo de BTN; rectas: las vistas de vistas_rectas
    ("S" de frente y "N" de espaldas, de pie); frente: su dibujo de frente de
    pie (vr.GRUPO_FRENTE).
    """
    # De frente con la mano derecha junto a la cara (80): sin el brazo
    # izquierdo, que cuelga; en su lugar la mano en el pecho de la 176.
    c80 = capa(imgs[80])
    mano_alta = guante(c80, (5, 20))
    carga_s = sin(c80, zona(c80, (19, 26, 29, 37), lambda c: not vr.es_pelo(c)))
    carga_s = montar(carga_s, mover(zona(capa(imgs[176]), (11, 23, 19, 28)), 3, 3))
    # De frente de pie con los brazos pegados, sin los puños; los guantes, los
    # de su vista de frente.
    golpe_s = capa(vr.de_pie(vr.quitar_punos(frente)))
    S = capa(rectas["S"])
    guantes_s = (guante(S, (9, 34)), guante(S, (26, 34)))
    # De espaldas de pie, sin brazos (ni mangas ni guantes).
    N = capa(rectas["N"])
    guantes_n = (guante(N, (12, 33)), guante(N, (31, 33)))
    mangas_n = [zona(N, caja, lambda c: not vr.es_pelo(c)) for caja in ((9, 27, 15, 31), (28, 27, 35, 31))]
    carga_n = sin(N, *guantes_n, *mangas_n)
    # Lo que quedaba suelto de los brazos: un píxel de piel bajo el pelo (su
    # color pasa por pelo) y la sombra de debajo de los guantes.
    carga_n = sin(carga_n, *[c for c in _componentes(carga_n)[1:] if len(c) <= 2])
    # Sus brazos de espaldas enteros (manga, piel y guante), lo que se quita.
    medio = centro(N)[0]
    brazos_n = tuple({p: c for p, c in N.items() if p not in carga_n and (p[0] < medio) == izq}
                     for izq in (True, False))
    # De espaldas inclinada.
    golpe_n = espalda_inclinada(imgs[161])
    return {"carga_s": carga_s, "mano_alta": mano_alta, "golpe_s": golpe_s,
            "guantes_s": guantes_s, "carga_n": carga_n, "guantes_n": guantes_n,
            "brazos_n": brazos_n, "golpe_n": golpe_n}


def crear(imgs, rectas, frente, chico, crudo=0, grupo_frente=None):
    """Las poses rectas con herramienta y sus anclas.

    imgs, rectas, frente: ver cuerpos(); chico(c): el fotograma c del chico;
    crudo: la marca de color que el generador deja sin su estilo (la
    herramienta del chico sale con sus colores, como en él).
    Devuelve ({nombre: imagen}, {nombre: (x de la cabeza, fila de las botas)}).
    """
    def herramienta_de(c, cajas):
        t = herramienta(chico(c), cajas)
        return {q: tuple(v) + (1,) for q, v in t.items()} if crudo else t

    cu = cuerpos(imgs, rectas, frente)
    carga_s, mano_alta, golpe_s = cu["carga_s"], cu["mano_alta"], cu["golpe_s"]
    guantes_s, carga_n, guantes_n, golpe_n = cu["guantes_s"], cu["carga_n"], cu["guantes_n"], cu["golpe_n"]

    imagenes, anclas = {}, {}

    def guardar(nombre, cuerpo, lienzo, pies=None):
        img, (x0, y0) = a_imagen(lienzo, crudo)
        ax, ay = ancla(cuerpo)
        imagenes[nombre] = img
        anclas[nombre] = (ax - x0, ay - y0)
        if "_carga" in nombre:
            # Al cargar, el generador la pone con las botas encima de su
            # sombra (ver botas()); con un pie en alto, donde estarían las
            # dos en el suelo (pies: el cuerpo con las dos), para que el
            # cuerpo no se mueva de lado al levantarlo.
            anclas[nombre] += (botas(pies or cuerpo) - x0,)

    for herr, poses in POSES.items():
        # Abajo cargando: el mango en la mano levantada; lo de arriba, detrás
        # del pelo; el guante, encima del mango.
        p = poses["S_carga"]
        t = herramienta_de(p["chico"], p["cajas"])
        gx, gy = centro(mano_alta)
        dx, dy = round(gx - p["agarre"][0]), round(gy - p["agarre"][1])
        t = mover(t, dx, dy)
        detras = {q: c for q, c in t.items() if q[1] <= p["detras_hasta"] + dy}
        delante = sin(t, detras)
        guardar("HERR_%s_S_carga" % herr, carga_s, montar(detras, carga_s, delante, mano_alta))
        for nivel, (c, q) in enumerate(sorted(CARGAS[herr]["S"].items(), key=lambda e: NIVEL_S[e[0]]), 2):
            cuerpo_k, mano_k = cara_carga(imgs, carga_s, nivel), mano_alta
            pies_k = None
            if herr in PIE_ARRIBA:
                cuerpo_k, pies_k = pierna_carga(imgs, cuerpo_k, nivel), cuerpo_k
            gx, gy = centro(mano_k)
            t = herramienta_de(c, q["cajas"])
            if q.get("por_cabeza"):
                de_el = sin(capa(chico(c)), t)
                gorra = [k for k, v in de_el.items() if es_gorra(v)]
                pelo = [k for k, v in cuerpo_k.items() if vr.es_pelo(v)]
                dy = min(y for _, y in pelo) - min(y for _, y in gorra)
                puntas = [k for k in t if any((k[0] + i, k[1] + j) in de_el for i, j in CRUZ)]
                assert puntas, c
                # Ni una fila con hueco: cada punta, en el borde izquierdo de
                # su silueta en esa fila o más adentro (queda detrás); la
                # silueta, con las dos piernas en el suelo (la levantada no
                # cuenta: la herramienta va por la cabeza).
                # (Probado en la 0.5.47 con el martillo del nivel 2: con cada
                # punta en el borde o fuera, el martillo quedaba flotando y
                # con huecos donde al chico se lo tapan el guante y el pelo.
                # A él también le queda medio detrás de la cabeza.)
                silueta = pies_k or cuerpo_k
                dx = max(min(x for (x, y) in silueta if y == py + dy) - 1 - px
                         for px, py in puntas if any(y == py + dy for _, y in silueta))
                t = mover(t, dx, dy)
                mango = {}
                if q.get("mango"):
                    # Con la azada, la hoja queda alta, como en él, y su mano
                    # (más baja que la de él, que la tiene junto a la hoja),
                    # lejos: la hoja flotaba. Entre las dos, el mango del
                    # chico en el nivel 1 (mango: el fotograma, la caja y el
                    # agarre), en su mano como en el nivel 1 y de la hoja
                    # para abajo, delante de ella.
                    k1, caja1, (ax1, ay1) = q["mango"]
                    m = mover(herramienta_de(k1, [caja1]), round(gx - ax1), round(gy - ay1))
                    fondo = {}
                    for x, y in t:
                        fondo[x] = max(fondo.get(x, y), y)
                    # Lo de debajo de la hoja (de lo más bajo de esta en
                    # esa columna y las 3 de cada lado: el mango va por
                    # fuera de su esquina).
                    def bajo(x):
                        ys = [fondo[i] for i in range(x - 3, x + 4) if i in fondo]
                        return max(ys) if ys else None
                    mango = {k: v for k, v in m.items() if bajo(k[0]) is not None and k[1] > bajo(k[0])}
                guardar(carga_nombre(herr, "S", c), cuerpo_k, montar(t, cuerpo_k, mango, mano_k), pies_k)
                continue
            dx, dy = round(gx - q["agarre"][0]), round(gy - q["agarre"][1])
            t = mover(t, dx, dy)
            detras = {k: v for k, v in t.items() if k[1] <= q["detras_hasta"] + dy}
            guardar(carga_nombre(herr, "S", c), cuerpo_k,
                    montar(detras, cuerpo_k, sin(t, detras), mano_k), pies_k)

        # Abajo golpeando: las manos juntas y la herramienta recta debajo.
        p = poses["S_golpe"]
        manos = [a_punto(g, q) for g, q in zip(guantes_s, GUANTES_S_GOLPE)]
        mx = (centro(manos[0])[0] + centro(manos[1])[0]) / 2
        my = centro(manos[0])[1]
        t = mover(herramienta_de(p["chico"], p["cajas"]),
                  round(mx - p["agarre"][0]), round(my - p["agarre"][1]))
        guardar("HERR_%s_S_golpe" % herr, golpe_s, montar(golpe_s, t, *manos))
        # Agachada mirando abajo (ver GOLPE_S_CUERPOS): lo mismo, más abajo.
        sobre_peto = GUANTES_S_GOLPE[0][1] - _bajo_del_peto(golpe_s)
        for c, k in sorted(GOLPE_S_CUERPOS[herr].items()):
            if k == 2 or grupo_frente is None:
                continue
            cuerpo = capa(vr.de_pie(vr.quitar_punos(grupo_frente[k])))
            fila = _bajo_del_peto(cuerpo) + sobre_peto
            manos_k = [a_punto(g, (q[0], fila)) for g, q in zip(guantes_s, GUANTES_S_GOLPE)]
            mx = (centro(manos_k[0])[0] + centro(manos_k[1])[0]) / 2
            my = centro(manos_k[0])[1]
            t = mover(herramienta_de(p["chico"], p["cajas"]),
                      round(mx - p["agarre"][0]), round(my - p["agarre"][1]))
            guardar(golpe_s_nombre(herr, c), cuerpo, montar(cuerpo, t, *manos_k))

        # Arriba cargando y golpeando: la herramienta, a la misma altura
        # respecto a los pies que en él y por la derecha:
        # - cargando, le tapa el lado derecho: sale por fuera de lo alto de su
        #   pelo lo mismo que por fuera de lo alto de la cabeza de él (la
        #   gorra de él, más abajo, queda tapada por la herramienta);
        # - golpeando, va detrás: asoma por fuera de lo más ancho de su pelo
        #   lo mismo que por fuera de lo más ancho de la gorra de él.
        n_cargas = [("N_carga", carga_n, poses["N_carga"])]
        # Con las dos botas: sin la de la derecha de la imagen (el pie que el
        # chico sube delante en 569 y 570) parecía que le faltaba un pie; con
        # el martillo, la cabeza de este se la tapa, como a él.
        n_cargas += [(c, carga_n, dict(q, chico=c)) for c, q in sorted(CARGAS[herr]["N"].items())]
        for pose, cuerpo, p in n_cargas + [("N_golpe", golpe_n, poses["N_golpe"])]:
            ch = chico(p["chico"])
            t = herramienta_de(p["chico"], p["cajas"])
            dx = dy = 0
            if t:
                de_el = sin(capa(ch), t)
                dy = max(y for _, y in cuerpo) - max(y for _, y in de_el)
                if pose != "N_golpe":
                    dx = borde_derecho(cuerpo, 4, 11) - borde_derecho(de_el, 4, 11) + MAS_N[herr]
                else:
                    filas = {y + dy for _, y in t}
                    dx = (max(x for (x, y) in cuerpo if y in filas)
                          - max(x for (x, y), c in de_el.items() if es_gorra(c)))
                t = mover(t, dx, dy)
            if pose == "N_carga":
                lienzo = montar(cuerpo, t)
            elif pose != "N_golpe":
                # Nivel 2 o 3: su guante derecho donde el de él coge el mango.
                g = p.get("guante")
                extra = [a_punto(guantes_n[1], (g[0] + dx, g[1] + dy))] if g else []
                if extra and not p.get("pomo", True):
                    # Sin la punta oscura del mango que asoma por encima del
                    # puño: en ella, con el guante al borde del pelo, parecía
                    # un sombrero.
                    arriba = min(y for _, y in extra[0])
                    t = {q: v for q, v in t.items() if q[1] >= arriba}
                lienzo = montar(cuerpo, t, *extra)
            else:
                manos = [a_punto(g, q) for g, q in zip(guantes_n, GUANTES_N_GOLPE)]
                lienzo = montar(t, cuerpo, *manos)
            nombre = carga_nombre(herr, "N", pose) if isinstance(pose, int) else "HERR_%s_%s" % (herr, pose)
            guardar(nombre, cuerpo, lienzo, carga_n)
    return imagenes, anclas


# --- La hoz --------------------------------------------------------------------

# La hoz es la del chico entera: la hoja curva y el mango corto, recortados de
# cada fotograma de él y puestos en las manos de ella, o detrás de su cabeza
# cuando él la lleva así al cargar. La herramienta de los dibujos 129-139 de
# ella (hoja estrecha en cuña, con punta, y mango largo) es la azada de BTN, no
# una hoz: así es el icono de la azada en BTN. La hoz de BTN no está entre sus dibujos de campo: de
# ellos solo salen los cuerpos, sin esa azada.

# Dónde está la hoz en cada fotograma del chico: cajas (x0, y0, x1, y1,
# incluidas). De cada caja se toma todo menos el azul (gorra y peto), el gris
# cálido de las suelas de sus botas, su piel (_piel_chico) y, con "sb", sus
# guantes con su sombra gris (la hoja también tiene brillos blancos: "sb"
# solo donde la caja toca sus manos). Las cajas no tocan su pelo, su cara ni su mochila, que son del mismo
# marrón y naranja que el mango: al cargar, el mango se corta donde entra
# detrás de su gorra (en ella queda detrás de su pelo, que es más grande). En
# la 195, lo naranja de la fila 18 a la izquierda de la hoja es su pelo, que
# asoma por encima de la gorra (el mango sale de la hoja por la derecha).
HOZ_CAJAS = {
    # De frente (S), cargando: en alto, detrás de la cabeza.
    192: [(0, 0, 33, 14)],
    194: [(0, 0, 35, 16), (19, 17, 31, 18)],
    195: [(20, 0, 46, 17), (29, 18, 46, 18), (31, 19, 46, 20)],
    # De frente, segando: abajo a su derecha; luego tumbada a su derecha con
    # la hoja hacia arriba.
    196: [(13, 34, 16, 36, "sb"), (14, 37, 17, 38), (24, 34, 39, 38), (14, 39, 39, 50)],
    198: [(30, 13, 47, 28), (23, 29, 47, 32), (38, 33, 47, 33)],
    # De espaldas (N), cargando: de canto a la altura de la cintura, por
    # detrás, en las manos a su derecha.
    287: [(19, 26, 27, 27, "sb"), (15, 28, 37, 29), (18, 30, 34, 30, "sb")],
    288: [(20, 26, 27, 27, "sb"), (5, 28, 34, 30, "sb"), (24, 31, 34, 31, "sb")],
    290: [(4, 21, 8, 21), (4, 22, 9, 22), (4, 23, 9, 23), (6, 24, 13, 24),
          (8, 25, 14, 25), (11, 26, 16, 26), (14, 27, 17, 27), (17, 28, 25, 28, "sb"),
          (19, 29, 26, 29, "sb"), (21, 30, 26, 30, "sb"), (22, 31, 26, 31, "sb")],
    # De espaldas, segando: la hoja asoma por su izquierda.
    291: [(0, 13, 15, 17), (0, 18, 14, 24)],
    295: [(0, 22, 21, 35)],
    # En diagonal de frente (SW), cargando: en alto, detrás de la cabeza.
    184: [(24, 0, 47, 16), (29, 17, 47, 18)],
    186: [(39, 0, 55, 19), (38, 20, 55, 23)],
    187: [(42, 0, 55, 17), (38, 18, 55, 21)],
    # En diagonal de frente, segando: abajo a su derecha y a su izquierda.
    188: [(0, 34, 13, 40, "sb"), (0, 41, 17, 41), (0, 42, 31, 48)],
    190: [(14, 32, 18, 34, "sb"), (15, 35, 20, 35), (35, 25, 39, 26), (24, 27, 39, 35),
          (16, 36, 39, 36), (18, 37, 39, 37), (19, 38, 39, 38), (20, 39, 39, 39),
          (22, 40, 39, 40), (23, 41, 39, 41), (25, 42, 39, 44)],
    # De lado (W), segando.
    220: [(0, 26, 25, 35, "sb"), (0, 36, 27, 42)],
    221: [(6, 31, 13, 35, "sb"), (30, 34, 33, 34), (27, 35, 33, 35), (0, 36, 33, 45)],
    # En diagonal de espaldas (NW), cargando: en la mano, de canto.
    259: [(35, 13, 55, 25, "sb"), (32, 23, 35, 25, "sb"), (29, 26, 35, 28, "sb")],
    264: [(33, 20, 47, 27, "sb"), (26, 28, 34, 29, "sb")],
    269: [(21, 25, 38, 25, "sb"), (18, 26, 38, 26, "sb"), (17, 27, 38, 27, "sb"),
          (14, 28, 33, 29, "sb"), (16, 30, 33, 30, "sb")],
    # En diagonal de espaldas, segando: a su derecha, con la hoja colgando, y
    # abajo.
    274: [(0, 20, 26, 23), (0, 24, 27, 27), (0, 28, 25, 40)],
    275: [(0, 25, 25, 30, "sb"), (0, 31, 31, 37)],
    # El giro con la hoz cargada (el chico tiene fotogramas propios mirando a
    # la derecha): de espaldas con la hoz tumbada, de frente con la hoz abajo
    # y de espaldas con la hoz en alto.
    292: [(33, 16, 55, 16), (32, 17, 55, 25), (31, 26, 55, 31, "sb")],
    293: [(38, 21, 53, 31), (27, 32, 53, 35, "sb"), (31, 36, 53, 41)],
    278: [(30, 11, 32, 11), (34, 11, 39, 11), (30, 12, 39, 13), (28, 14, 36, 16),
          (30, 17, 36, 19), (29, 20, 36, 20), (27, 21, 33, 22, "sb")],
}

# Cómo va cada fotograma: (cuerpo, colocación, la hoz "delante" o "detras").
# Cuerpos: los rectos de cuerpos() ("carga_s", "golpe_s", "carga_n",
# "golpe_n") o sus dibujos de BTN (el número; con "E" delante, en espejo):
# - 139: de frente en diagonal con las manos junto a la barbilla, sin la
#   hoja de la azada de BTN que lleva en alto (la hoz del chico va igual:
#   detrás de la cabeza; la punta del mango de BTN asoma bajo sus manos);
# - 134: de espaldas en diagonal con la mano derecha a un lado, sin la azada
#   de BTN, que lleva en ella de canto (135 y 136 la llevan cruzada sobre el
#   pelo y no se puede quitar);
# - 106-108: agachada de frente en diagonal con las manos juntas, vacías;
#   110 y 111, de espaldas con la mano adelantada, vacía.
# Colocación:
# - ("cabeza",): respecto a su cabeza como respecto a la de él (el centro y
#   lo alto de su pelo; el centro y lo alto de la gorra de él);
# - ("cabeza", "borde"): de alto, igual; de lado, la punta del mango que él
#   mete detrás de la cabeza, en el borde de su pelo a esa altura (su cabeza
#   es más estrecha que la de él, con la gorra: por el centro, la hoz se
#   quedaba flotando a un lado, sin que el mango le llegara al pelo);
# - ("mano", (x, y)): el punto (x, y) de él (su mano en el mango) en el
#   centro de sus guantes;
# - ("cabeza_pies", (x, y)): de lado, como la cabeza; de alto, como los pies;
#   su guante derecho, en el punto (x, y) de él;
# - ("izquierda", "cabeza" | "pies"): de lado, por el borde izquierdo de la
#   cabeza; de alto, por lo alto de la cabeza o por los pies.
# De frente al cargar (192, 194 y 195) el chico se gira de tres cuartos a su
# derecha (la izquierda de la imagen), con las manos delante y la hoz por
# encima de la cabeza, y en cada nivel se agacha más y baja más la cabeza.
# Ella, girada igual: en el nivel 1 su 139 (con las manos junto a la
# barbilla y la punta del mango de BTN bajo ellas), en el 2 su 129 (echada
# hacia delante, con la cabeza baja) y en el 3 su 131 (más agachada todavía),
# sin la azada de BTN (AZADA_ALTA_BTN); y la hoz de él de ese fotograma
# detrás de la cabeza, con el mango en el borde de su pelo: la hoja le queda
# encima de la cabeza, como a él. En diagonal (184, 186 y 187), lo mismo con
# 139, 130 y 131. Hasta la 0.5.45 llevaba la 139 en los tres niveles y solo
# se movía la hoz. De frente y
# derecha con la mano en alto no había forma: por la cabeza (hasta la
# 0.5.42) flotaba, y cogida con esa mano (0.5.43 y 0.5.44) la llevaba de
# lado junto a la cara.
HOZ_POSES = {
    192: ("139", ("cabeza", "borde"), "detras"),
    194: ("129", ("cabeza", "borde"), "detras"),
    195: ("131", ("cabeza", "borde"), "detras"),
    196: ("golpe_s", ("mano", (13, 33)), "delante"),
    198: ("golpe_s", ("mano", (20, 30)), "delante"),
    287: ("carga_n", ("cabeza_pies", (29.5, 28)), "delante"),
    288: ("carga_n", ("cabeza_pies", (30, 29)), "delante"),
    290: ("carga_n", ("cabeza_pies", (29, 29.5)), "delante"),
    291: ("golpe_n", ("izquierda", "cabeza"), "detras"),
    295: ("golpe_n", ("izquierda", "pies"), "detras"),
    184: ("139", ("cabeza", "borde"), "detras"),
    186: ("130", ("cabeza", "borde"), "detras"),
    187: ("131", ("cabeza", "borde"), "detras"),
    188: ("106", ("mano", (13, 32)), "delante"),
    190: ("107", ("mano", (13, 32)), "delante"),
    220: ("108", ("mano", (27, 26)), "delante"),
    221: ("108", ("mano", (12.5, 29)), "delante"),
    259: ("134", ("mano", (34, 22)), "delante"),
    264: ("135", ("mano", (29.5, 25.5)), "delante"),
    269: ("136", ("mano", (28.5, 27.5)), "delante"),
    274: ("110", ("mano", (26.5, 26)), "delante"),
    275: ("111", ("mano", (26.5, 26.5)), "delante"),
    292: ("E110", ("mano", (28.5, 29)), "delante"),
    293: ("E107", ("mano", (25, 31.5)), "delante"),
    278: ("E111", ("mano", (26, 25)), "delante"),
}
# De lado (W), cargando, como en diagonal: ella lleva ahí su dibujo de frente
# en diagonal (139), y la hoz del chico de lado no le cuadra (en 219 la lleva
# en la mano, por fuera del cuerpo, donde ella no tiene mano).
HOZ_IGUAL = {217: 184, 218: 186, 219: 187}
HOZ_FOTOGRAMAS = sorted(set(HOZ_POSES) | set(HOZ_IGUAL))


def hoz_nombre(c):
    """El nombre de la imagen de ella en el fotograma c del chico con la hoz:
    "HERR_hoz_<S|N>_<c>" de frente y de espaldas (se colocan como las de
    crear()), "HOZ_<c>" en diagonal (como el dibujo de BTN del que salen)."""
    c = HOZ_IGUAL.get(c, c)
    cuerpo = HOZ_POSES[c][0]
    if cuerpo in ("carga_s", "golpe_s"):
        return "HERR_hoz_S_%d" % c
    if cuerpo in ("carga_n", "golpe_n"):
        return "HERR_hoz_N_%d" % c
    return "HOZ_%d" % c


CRUZ = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _es_piel(c):
    """Tono cálido apagado: su piel (manos, brazos, cara) y sus sombras. El
    mango es marrón y naranja vivos (azul por debajo de 0x38)."""
    r, g, b = c
    return r > b + 20 and b >= 0x38 and not vr.es_guante(c)


def _piel_chico(ch):
    """Su piel en el fotograma: las manchas de _es_piel (en cruz y en
    diagonal) con algún tono claro (rojo desde 0x9c); las oscuras sueltas
    pueden ser la mezcla del mango con la hoja."""
    out = set()
    for comp in _componentes((p for p, c in ch.items() if _es_piel(c)), diagonal=True):
        if any(ch[p][0] >= 0x9c for p in comp):
            out.update(comp)
    return out


def _guantes_chico(ch):
    """Sus guantes: lo blanco y su sombra, los grises no azulados (gris
    neutro o cálido desde 0x70) que se llega a ellos desde lo blanco (en cruz
    y en diagonal). La hoja de la hoz es gris azulado."""
    out = {p for p, c in ch.items() if vr.es_guante(c)}
    pila = list(out)
    while pila:
        x, y = pila.pop()
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                q = (x + i, y + j)
                c = ch.get(q)
                if c is not None and q not in out and c[0] >= c[2] \
                        and max(c) - min(c) <= 16 and max(c) >= 0x70:
                    out.add(q)
                    pila.append(q)
    return out


def _recorte_hoz(chico_img, cajas):
    """La hoz del fotograma del chico (ver HOZ_CAJAS), en sus coordenadas."""
    ch = capa(chico_img)
    piel = _piel_chico(ch)
    guantes = _guantes_chico(ch)
    out = {}
    for caja in cajas:
        sin_blanco = len(caja) > 4
        for p, c in zona(ch, caja[:4]).items():
            r, g, b = c
            if b > r + 40:
                continue  # azul: gorra y peto
            if p in piel:
                continue  # su piel
            if sin_blanco and p in guantes:
                continue  # sus guantes
            if max(c) - min(c) < 45 and 60 <= max(c) < 120 and r > b and g >= b:
                continue  # gris cálido: las suelas (la hoja es gris azulado)
            out[p] = c
    return out


def clase_chico(c):
    """Clase de un color del chico: O oro (el cencerro), D oro oscuro, B
    blanco (guantes), A azul, P piel, C castaño, N naranja (mochila, pañuelo),
    Z negro, G gris, x otro."""
    import colorsys
    r, g, b = c[:3]
    h, s, x = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if x < 0.18:
        return "Z"
    if s < 0.18:
        return "B" if x > 0.7 else "G"
    if 0.5 < h < 0.72:
        return "A"
    if 0.11 <= h < 0.19 and s > 0.5:
        return "O" if x > 0.55 else "D"
    if h < 0.11 and s > 0.75 and x > 0.7:
        return "N"
    if h < 0.11 and s < 0.5 and x > 0.6:
        return "P"
    if h < 0.11:
        return "C"
    return "x"


def _recorte_clases(chico_img, cajas):
    """Lo de las cajas (x0, y0, x1, y1, clases) del fotograma del chico cuyo
    color es de alguna de esas clases (ver clase_chico), en sus coordenadas."""
    ch = capa(chico_img)
    out = {}
    for x0, y0, x1, y1, clases in cajas:
        out.update(zona(ch, (x0, y0, x1, y1), lambda c: clase_chico(c) in clases))
    return out


def _guante_mayor(cp):
    """Su guante más grande (en 105-111, las manos juntas o la adelantada)."""
    blancos = _componentes(p for p, c in cp.items() if vr.es_guante(c))
    return guante(cp, centro(blancos[0]))


def _sin_hoja_139(cp):
    """Su 139 sin la hoja de la azada de BTN: lo que asoma por encima del pelo
    (de la fila 17 para arriba, todo; hasta la 24, lo que no es pelo a la
    derecha). La punta del mango que asoma a la izquierda de sus manos se
    queda: con la hoz del chico detrás de la cabeza, es el mango que sale de
    sus manos, como el de él asoma junto a la gorra (sin ella, la hoz
    flotaba)."""
    def de_la_azada(p, c):
        x, y = p
        if y <= 17:
            return True
        return y <= 24 and x >= 20 and not vr.es_pelo(c)
    return {p: c for p, c in cp.items() if not de_la_azada(p, c)}


# Sus dibujos agachada de frente en diagonal (105-108) llevan una herramienta
# de BTN que asoma a la izquierda de su cara, a la altura de los ojos: un
# gancho gris (505050, 586068, 686868, 707068, 505860) que no sale en sus
# otras poses. Con la hoz del chico en las manos se quita: los grises
# neutros o azulados oscuros de x 0-6 en las filas 14-21 (ahí el borde de su
# pelo es oliva oscuro y el de su cara, marrón).
AGACHADA_BTN = (105, 106, 107, 108)


def _sin_gancho(cp):
    def del_gancho(p, c):
        x, y = p
        r, g, b = c
        return x <= 6 and 14 <= y <= 21 and b >= r - 8 and max(c) - min(c) <= 24 and max(c) < 0x80
    return {p: c for p, c in cp.items() if not del_gancho(p, c)}


def _sin_azada_134(cp):
    """Su 134 sin la azada de BTN: todo lo que no es pelo a la derecha de su
    pelo, de la cintura para arriba (la hoja de canto y el mango que asoma
    por debajo del guante). El guante se pone luego encima."""
    return {p: c for p, c in cp.items()
            if not (p[0] >= 25 and p[1] <= 24 and not vr.es_pelo(c))}


# Sus dibujos de BTN cargando de espaldas en diagonal (134, 135 y 136): la
# herramienta de BTN cada vez más baja (en la 134 arriba a la derecha, en la
# 135 a media altura y en la 136 de canto a la cintura) y en la 136 las
# piernas abiertas, como el chico al cargar la hoz de espaldas en diagonal
# (259, 264 y 269), que la baja y abre las piernas en cada nivel. Hasta la
# 0.5.46 llevaba la 134 en los tres y solo se movía la hoz. Sin la
# herramienta de BTN (la 134, con _sin_azada_134): en las 135 y 136, lo
# que es de la herramienta (_de_herramienta_btn) desde la columna x0 hacia
# la derecha, desde la fila y0 hacia abajo; sus guantes (centros), con su
# borde salvo lo de la herramienta. El oliva oscuro que queda debajo es su
# mechón derecho en sombra (el de la 134 en x 23-25), no la herramienta.
HOZ_NW_BTN = {135: (20, 21, 25, ((26.2, 19.4),)),
              136: (18, 19, 25, ((26.3, 20.0), (27.5, 22.0)))}


def _de_herramienta_btn(c):
    """La herramienta de BTN de sus dibujos de cargar: el gris neutro y el
    negro de la hoja y su borde, y el marrón muy oscuro del mango (no el
    oliva de su pelo en sombra ni el marrón del tirante de la mochila)."""
    if vr.es_guante(c) or vr.es_pelo(c):
        return False
    r, g, b = c[:3]
    if max(r, g, b) - min(r, g, b) <= 24:
        return True
    return r < 0x60 and g < 0x50 and r > b and g <= b + 0x20


def _sin_herramienta_nw(cp, k):
    """cp (su 135 o 136) sin la herramienta de BTN y sus guantes (HOZ_NW_BTN):
    hasta la fila y0, desde la columna x_arriba; de y0 para abajo, desde x0."""
    x0, y0, x_arriba, centros = HOZ_NW_BTN[k]

    def quitar(p, c):
        x, y = p
        return x >= (x0 if y >= y0 else x_arriba) and y <= 30 and _de_herramienta_btn(c)
    guantes = [{p: v for p, v in guante(cp, q).items() if vr.es_guante(v) or not _de_herramienta_btn(v)}
               for q in centros]
    return {p: c for p, c in cp.items() if not quitar(p, c)}, guantes


# Sus dibujos de BTN levantando la azada de BTN de frente (129, 130 y 131):
# girada de tres cuartos a su derecha (la izquierda de la imagen) y cada uno
# más agachada y con la cabeza más baja, como el chico al cargar la hoz de
# frente (192, 194 y 195), que se agacha más en cada nivel. Sin la azada de
# BTN: la hoja (gris, con el filo blanco) y el mango, todo lo que hay por
# encima de su pelo y lo que no es pelo a su derecha, de la fila 20 para
# arriba y desde la columna de cada uno (en la 20, el borde oscuro del mango
# donde entra en el pelo, que sobresalía). La punta del mango que asoma
# junto a sus manos se queda, como en la 139; en la 130, la que asoma más
# abajo, a la izquierda de las piernas (x 11-14, filas 41-46), se quita: con
# la hoz corta del chico parecía una mancha en la rodilla.
AZADA_ALTA_BTN = {129: (20, None), 130: (22, (11, 41, 14, 46)), 131: (24, None)}


def _sin_azada_alta(cp, k):
    x0, caja = AZADA_ALTA_BTN[k]
    arriba = min(y for (x, y), c in cp.items() if vr.es_pelo(c))

    def de_la_azada(p, c):
        x, y = p
        if y < arriba or (y <= 20 and x >= x0 and not vr.es_pelo(c)):
            return True
        return bool(caja) and caja[0] <= x <= caja[2] and caja[1] <= y <= caja[3]
    return {p: c for p, c in cp.items() if not de_la_azada(p, c)}


def _botas_rojas(cuerpo):
    """Centro x de sus botas rojas en las seis filas de abajo."""
    abajo = max(y for _, y in cuerpo)
    xs = [x for (x, y), c in cuerpo.items() if y >= abajo - 6 and c[0] > 150 and c[1] < 90 and c[2] < 90]
    return (min(xs) + max(xs) + 1) // 2


def hoz(imgs, rectas, frente, chico, crudo=0):
    """Sus poses de la hoz, una por fotograma del chico (HOZ_POSES).

    imgs, rectas, frente: ver cuerpos(); chico(c): el fotograma c del chico;
    crudo: ver crear(). Devuelve (imagenes, anclas, desplaz):
    - imagenes: {nombre: imagen} (nombres de hoz_nombre());
    - anclas: {nombre: (x de la cabeza, fila de las botas)} de las de frente
      y de espaldas, como las de crear();
    - desplaz: {nombre: (k, x0, y0)} de las diagonales: k, el dibujo de ella
      del que sale el cuerpo (o "ESPEJO_<k>"), y (x0, y0), la esquina de la
      nueva en sus coordenadas (el generador la coloca con las medidas de k).
    """
    return objetos(imgs, rectas, frente, chico, crudo, HOZ_POSES, HOZ_CAJAS, hoz_nombre,
                   _recorte_hoz, "hoz")


# --- El hacha de espaldas en diagonal (NW), golpeando --------------------------

# Al golpear de espaldas en diagonal (558, 557 y 447, de más a menos
# agachado), el chico lleva el hacha abajo a su izquierda: la hoja, gris y
# grande, se ve entera junto a su cuerpo. Ella, en sus dibujos de BTN (92, 91
# y 90), la lleva delante, de canto y casi negra: apenas una raya oscura a la
# izquierda del pelo (hasta la 0.5.38 no se veía el hacha). Ahora, la hoja del
# chico recortada de su fotograma (su gris azulado: sus botas son de gris
# cálido) y la punta del mango que asoma por detrás, detrás de ella (su pelo
# le tapa la espalda) y asomando por la izquierda de su pelo lo mismo que por
# la izquierda de la gorra de él. Cajas: (x0, y0, x1, y1, "h" la hoja o "m"
# el marrón de la punta del mango).
HACHA_NW_CAJAS = {
    558: [(0, 10, 19, 33, "h"), (0, 13, 5, 19, "m")],
    557: [(0, 6, 21, 33, "h"), (0, 10, 6, 15, "m")],
    447: [(0, 2, 22, 29, "h"), (0, 2, 9, 10, "m")],
}
HACHA_NW_POSES = {
    558: ("92", ("izquierda", "pies"), "detras"),
    557: ("91", ("izquierda", "pies"), "detras"),
    447: ("90", ("izquierda", "pies"), "detras"),
}
HACHA_BTN = (90, 91, 92)


def hacha_nw_nombre(c):
    return "HACHA_%d" % c


def _es_hoja_hacha(c):
    """Gris azulado de la hoja del hacha del chico."""
    r, g, b = c
    return max(c) - min(c) < 45 and max(c) < 0xc0 and b > r and b >= g


def _recorte_hacha(chico_img, cajas):
    """La hoja (y la punta del mango) del fotograma del chico (ver
    HACHA_NW_CAJAS), con su borde oscuro pegado, en sus coordenadas: solo el
    trozo más grande y lo que lo toca (sin motas sueltas de sus botas)."""
    ch = capa(chico_img)
    out = {}
    for x0, y0, x1, y1, tipo in cajas:
        caja = zona(ch, (x0, y0, x1, y1))
        out.update({p: c for p, c in caja.items()
                    if (_es_hoja_hacha(c) if tipo == "h" else _marron(c))})
        for (x, y) in [p for p in out if p in caja]:
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in caja and q not in out and max(caja[q]) < 70:
                    out[q] = caja[q]
    mayor = _componentes(out)[0]
    return {p: out[p] for p in mayor}


def _sin_hacha_btn(cp):
    """Su 90, 91 o 92 sin el hacha de BTN: lo oscuro o gris (no su pelo ni sus
    botas) a la izquierda (x hasta 11) de la cintura para arriba, y en lo alto
    (fila 11 o menos), el marrón de la punta del mango."""
    def de_la_hacha(p, c):
        x, y = p
        if x > 11 or y > 31 or vr.es_pelo(c) or vr.es_bota(c):
            return False
        r, g, b = c
        if max(c) < 0x48:
            return True
        if max(c) - min(c) < 0x20 and max(c) < 0x80 and b + 8 >= r:
            return True
        return y <= 11 and _marron(c) and max(c) < 0x80
    return {p: c for p, c in cp.items() if not de_la_hacha(p, c)}


def hacha_nw(imgs, rectas, frente, chico, crudo=0):
    """Sus poses golpeando con el hacha de espaldas en diagonal (ver
    HACHA_NW_POSES): lo mismo que hoz()."""
    return objetos(imgs, rectas, frente, chico, crudo, HACHA_NW_POSES, HACHA_NW_CAJAS,
                   hacha_nw_nombre, _recorte_hacha, "hacha")


# De frente con los brazos abiertos a la altura de la cintura, como el chico
# al esquilar (771 y 772): su 282 (AGOTADA de BTN, «brazos fuera»), que tiene
# los ojos entrecerrados de cansada, con los ojos abiertos de la 281 (la de
# pie de la misma animación, de la que sale su vista de frente): las filas 16
# a 19, columnas 7 a 16, que en la 282 caen 4 columnas más a la derecha (los
# iris, en el mismo sitio). Su guante derecho (izquierda de la imagen), aparte.
BRAZOS_FUERA = 282
OJOS_ABIERTOS = (281, (7, 16, 16, 19), 4)
GUANTE_BRAZOS_FUERA = (4, 31.5)


def brazos_fuera(imgs):
    """(cuerpo, [guante derecho]) de BRAZOS_FUERA con OJOS_ABIERTOS."""
    k, caja, dx = OJOS_ABIERTOS
    cp = capa(imgs[BRAZOS_FUERA])
    ojos = zona(capa(imgs[k]), (caja[0], caja[1], caja[2], caja[3]))
    cp = montar(cp, mover(ojos, dx, 0))
    g = guante(cp, GUANTE_BRAZOS_FUERA)
    return sin(cp, g), [g]


def objetos(imgs, rectas, frente, chico, crudo, poses, cajas, nombre_de, recorte, que, color=None):
    """Las poses de un objeto del chico (la hoz, la regadera...) en las manos
    de ella, una por fotograma de él: poses {c: (cuerpo, colocación, "delante"
    o "detras")} (ver HOZ_POSES), cajas {c: cajas} (dónde está el objeto en el
    fotograma c de él), nombre_de(c), el nombre de la imagen, recorte(img,
    cajas), el objeto recortado, y color(rgb), si se repinta con colores de
    ella (la regadera, de verde a su morado de BTN): entonces el objeto no
    lleva la marca crudo y pasa por el color de HM64 como sus dibujos.
    Devuelve lo mismo que hoz()."""
    cu = cuerpos(imgs, rectas, frente)
    # {cuerpo: (sus píxeles, sus guantes ya en su sitio)}
    prep = {
        "carga_s": (cu["carga_s"], [cu["mano_alta"]]),
        "golpe_s": (cu["golpe_s"], [a_punto(g, q) for g, q in zip(cu["guantes_s"], GUANTES_S_GOLPE)]),
        "carga_n": (cu["carga_n"], []),
        "golpe_n": (cu["golpe_n"], [a_punto(g, q) for g, q in zip(cu["guantes_n"], GUANTES_N_GOLPE)]),
        # De frente de pie, con las manos a los lados (encima del objeto).
        "S": (sin(capa(rectas["S"]), *cu["guantes_s"]), list(cu["guantes_s"])),
        # De frente con la mano derecha junto a la cara y la izquierda
        # colgando (su 80 tal cual), la de arriba encima del objeto.
        "80": (sin(capa(imgs[80]), cu["mano_alta"]), [cu["mano_alta"]]),
        # De frente con los brazos abiertos a la cintura (su 282 con los ojos
        # de la 281: ver brazos_fuera), el guante derecho encima del objeto.
        "S_brazos": brazos_fuera(imgs),
        # De espaldas de pie con los brazos colgando.
        "N": (sin(capa(rectas["N"]), *cu["guantes_n"]), list(cu["guantes_n"])),
        # De espaldas inclinada hacia delante (golpe_n), sin guantes: los
        # brazos van delante; el que se vea lo pone la colocación.
        "inclinada_n": (cu["golpe_n"], []),
        # De espaldas con el brazo izquierdo colgando y el derecho delante
        # (no se le ve: ni la manga ni el guante).
        "N_izq": (sin(capa(rectas["N"]), cu["guantes_n"][1],
                      zona(capa(rectas["N"]), (28, 27, 35, 31), lambda c: not vr.es_pelo(c))), []),
    }

    def dibujo(clave):
        k = int(clave.lstrip("E"))
        cp = capa(imgs[k])
        if k in AGACHADA_BTN:
            cp = _sin_gancho(cp)
        if k in AZADA_ALTA_BTN:
            cp = _sin_azada_alta(cp, k)
        if clave.startswith("E"):
            w = imgs[k][0]
            cp = {(w - 1 - x, y): c for (x, y), c in cp.items()}
        if k == 139:
            guantes = [guante(cp, (8.6, 39.8)), guante(cp, (12.6, 35.2))]
            return _sin_hoja_139(cp), guantes
        if k in HACHA_BTN:
            # De espaldas golpeando con el hacha: sin la de BTN y sin manos a
            # la vista (las tiene delante).
            return _sin_hacha_btn(cp), []
        if k in PIE_SW_DIBUJOS:
            # De pie con el saco del pienso: sus dos guantes encima del saco,
            # primero el izquierdo (el de más a la derecha), que lo coge.
            blancos = [b for b in _componentes(p for p, c in cp.items() if vr.es_guante(c)) if len(b) >= 4]
            return cp, [guante(cp, centro(b)) for b in sorted(blancos, key=lambda b: -centro(b)[0])]
        if k in HOZ_NW_BTN:
            limpio, guantes = _sin_herramienta_nw(cp, k)
            return montar(limpio, *guantes), guantes
        if k == 134:
            # El guante sin el borde de la derecha (x 27 en adelante), que es
            # la azada de BTN: el mango en el puño (oscuro) y la línea gris.
            g = {p: v for p, v in guante(cp, (26.8, 18.7)).items() if vr.es_guante(v) or p[0] < 27}
            return montar(_sin_azada_134(cp), g), [g]
        return cp, [_guante_mayor(cp)]

    imagenes, anclas, desplaz = {}, {}, {}
    for c, (clave, coloca, capa_hoz) in sorted(poses.items()):
        cuerpo, guantes = prep[clave] if clave in prep else dibujo(clave)
        el = capa(chico(c))
        t = recorte(chico(c), cajas[c])
        assert t or not cajas[c], c
        if color:
            t = {q: color(v) for q, v in t.items()}
        de_el = sin(el, t)
        gorra = [p for p, v in de_el.items() if es_gorra(v)]
        pelo = [p for p, v in cuerpo.items() if vr.es_pelo(v)]
        modo = coloca[0]
        if modo == "cabeza":
            dy = min(y for _, y in pelo) - min(y for _, y in gorra)
            if len(coloca) > 1:  # "borde"
                # Las puntas del mango que tocan su cabeza (a la derecha).
                puntas = [p for p in t if any((p[0] + i, p[1] + j) in de_el for i, j in CRUZ)]
                assert puntas and min(x for x, _ in puntas) > min(x for x, _ in gorra), c
                # Cada una, en el borde derecho de su pelo en su fila (detrás
                # de ese píxel del borde): ni una fila con hueco.
                dx = max(max(x for (x, y) in cuerpo if y == py + dy) - px
                         for px, py in puntas if any(y == py + dy for _, y in cuerpo))
            else:
                gx = (min(x for x, _ in gorra) + max(x for x, _ in gorra) + 1) // 2
                dx = centro_pelo(cuerpo) - gx
                # Si no le llega al pelo (arriba su cabeza es más redonda que
                # la gorra de él), la baja hasta tocarlo: el mango entra
                # detrás de su cabeza, como en él.
                for _ in range(6):
                    if any((x + dx + i, y + dy + j) in cuerpo for x, y in t for i, j in CRUZ):
                        break
                    dy += 1
        elif modo == "mano":
            mx, my = centro(montar(*guantes))
            dx, dy = round(mx - coloca[1][0]), round(my - coloca[1][1])
        elif modo == "mano1":
            mx, my = centro(guantes[0])
            dx, dy = round(mx - coloca[1][0]), round(my - coloca[1][1])
        elif modo == "pecho":
            # El punto de él en el centro del guante del pecho (el del cuerpo
            # de cargar, de la 176), que va también encima del objeto.
            pecho = guante(cuerpo, GUANTE_PECHO)
            mx, my = centro(pecho)
            dx, dy = round(mx - coloca[1][0]), round(my - coloca[1][1])
            guantes = guantes + [pecho]
        elif modo == "cabeza_pies":
            gx = (min(x for x, _ in gorra) + max(x for x, _ in gorra) + 1) // 2
            dx = centro_pelo(cuerpo) - gx
            dy = max(y for _, y in cuerpo) - max(y for _, y in de_el)
            if len(coloca) > 2 and coloca[2]:  # un ajuste a mano (ver REG_POSES)
                dx, dy = dx + coloca[2][0], dy + coloca[2][1]
            if len(coloca) > 1 and coloca[1]:
                bx, by = coloca[1]
                cual = coloca[3] if len(coloca) > 3 else 1
                guantes = guantes + [a_punto(cu["guantes_n"][cual], (bx + dx, by + dy))]
        else:  # izquierda
            dx = min(x for x, _ in pelo) - min(x for x, _ in gorra)
            if coloca[1] == "cabeza":
                dy = min(y for _, y in pelo) - min(y for _, y in gorra)
            else:
                dy = max(y for _, y in cuerpo) - max(y for _, y in de_el)
        if os.environ.get("POSICIONES"):
            print("  %s %d (%s, %s): mueve %+d %+d" % (que, c, clave, " ".join(map(str, coloca)), dx, dy)
                  + (" (guante en %.1f %.1f)" % centro(montar(*guantes)) if modo == "mano" else "")
                  + (" (guante en %.1f %.1f)" % centro(guantes[0]) if modo == "mano1" else "")
                  + (" (guante en %.1f %.1f)" % centro(guantes[-1]) if modo == "pecho" else ""))
        t = mover(t, dx, dy)
        if crudo and not color:
            t = {q: tuple(v) + (1,) for q, v in t.items()}
        if capa_hoz == "detras":
            lienzo = montar(t, cuerpo, *guantes)
        else:
            lienzo = montar(cuerpo, t, *guantes)
        nombre = nombre_de(c)
        img, (x0, y0) = a_imagen(lienzo, crudo)
        imagenes[nombre] = img
        if nombre.startswith("HERR_"):
            ax, ay = ancla(cuerpo)
            anclas[nombre] = (ax - x0, ay - y0)
            if clave.isdigit() and int(clave) in AZADA_ALTA_BTN:
                # Agachada y ladeada: con las botas donde las tiene de pie
                # (encima de la sombra), no la cabeza donde la de él.
                anclas[nombre] += (_botas_rojas(cuerpo) - x0,)
        else:
            k = int(clave.lstrip("E"))
            desplaz[nombre] = ("ESPEJO_%d" % k if clave.startswith("E") else k, x0, y0)
    return imagenes, anclas, desplaz


# --- La azada de espaldas en diagonal -------------------------------------------

# De espaldas en diagonal (NW, y NE en espejo) sus dibujos de BTN de la azada
# hacen lo mismo que el chico en cada fotograma: al cargar la echa atrás por
# su derecha, cada nivel más abajo (145, 146 y 147; él 596, 597 y 598), y al
# golpear la baja por delante a su izquierda (148, 149 y 150; él 599, 600 y
# 601). Los grises de su hoja son los mismos que los de la del chico, salvo
# la cara de atrás, que en BTN es casi negra (un tramado de 212929 y 392929)
# y en la tierra labrada apenas se vería: ese casi negro pasa al gris lila
# más típico (el mediano, de más oscuro a más claro) de la hoja del chico en
# ese fotograma. Lo demás (la forma, los bordes claros, el remache y el
# mango), suyo tal cual. En el 145 la hoja ya es clara y no se toca.
AZADA_NW = {597: 146, 598: 147, 599: 148, 600: 149, 601: 150}
# Lo casi negro de su hoja: menos de esta luz (de 0 a 255) y no marrón (el
# remache).
AZADA_LUZ_OSCURO = 50


def azada_nw_nombre(c):
    return "AZADA_%d" % c


def _luz(c):
    """Lo claro que es el color c, de 0 a 255."""
    return (299 * c[0] + 587 * c[1] + 114 * c[2]) / 1000


def _es_gris_lila(c):
    """El gris lila de la hoja de la azada del chico (de claro a casi negro)."""
    r, g, b = c[:3]
    return max(c[:3]) - min(c[:3]) <= 0x20 and b >= r and b >= g


def _hoja_azada_btn(cp):
    """La hoja de su azada en su dibujo cp: la mancha más grande de gris u
    oscuro, sin su pelo ni sus botas (sus guantes y el gris de sus piernas
    quedan en manchas más pequeñas)."""
    return _componentes([p for p, c in cp.items()
                         if not vr.es_pelo(c) and not vr.es_bota(c)
                         and (max(c) < 0x48 or max(c) - min(c) < 0x30)])[0]


def azada_nw(imgs, chico, crudo=0):
    """({azada_nw_nombre(c): imagen}, {nombre: (dibujo, x0, y0)}) para
    AZADA_NW: su dibujo con lo casi negro de la hoja en el gris lila de la
    del chico, en el mismo sitio que el dibujo (lo mismo que los
    desplazamientos de hoz())."""
    imagenes, desplaz = {}, {}
    for c, k in sorted(AZADA_NW.items()):
        cp = capa(imgs[k])
        hoja = _hoja_azada_btn(cp)
        el = capa(chico(c))
        lila = sorted((el[p] for p in _componentes([p for p, v in el.items() if _es_gris_lila(v)])[0]),
                      key=_luz)
        mediano = tuple(lila[len(lila) // 2][:3])
        oscuro = [p for p in hoja if _luz(cp[p]) < AZADA_LUZ_OSCURO and not _marron(cp[p])]
        for p in hoja:
            cp[p] = (mediano if p in oscuro else tuple(cp[p][:3])) + ((1,) if crudo else ())
        if os.environ.get("POSICIONES"):
            print("  azada %d (%d): %d de %d píxeles de su hoja, a %02x%02x%02x"
                  % (c, k, len(oscuro), len(hoja), *mediano))
        img, (x0, y0) = a_imagen(cp, crudo)
        imagenes[azada_nw_nombre(c)] = img
        desplaz[azada_nw_nombre(c)] = (k, x0, y0)
    return imagenes, desplaz


# --- La regadera ---------------------------------------------------------------

# De frente y de espaldas, la regadera del chico (la verde, recortada de cada
# fotograma de él) en las manos de ella, pintada del morado de la de ella
# (como en el juego: ver generar_granjera.REGADERA_PALETAS y pintar_morado).
# Solo en los fotogramas en que él está recto de frente o de espaldas. Donde
# se gira de tres cuartos (617 y 618 de frente, al cargar la regadera hacia
# su derecha; 646 de espaldas; 653 y 655, 651 y 654 al regar en abanico),
# ella sigue con sus dibujos de regar en diagonal, como en 626, 627, 640 y
# 641, que son de él en diagonal. En 644 (de espaldas, con la regadera
# delante) no se le ve: ella, de espaldas con algo en brazos (NL, en el
# generador).
# Cuerpos: con la regadera colgando a un lado (616), de pie con las manos a
# los lados (S), la regadera a la misma altura que él (el fondo a ras de
# suelo) y su mano encima; 4 píxeles más afuera que en él, porque ella tiene
# las piernas más separadas y si no le tapaba la bota entera; en alto junto a la cara (619-621), el de
# cargar (carga_s: una mano junto a la cara y la otra en el pecho, como él);
# de espaldas, sin brazos (carga_n) con su guante derecho donde él tiene la
# mano, y la regadera detrás de ella (él la lleva por delante: su gorra la
# tapa y asoma a la derecha de la cabeza o por encima).
REG_CAJAS = {
    616: [(3, 28, 15, 45)],
    619: [(4, 20, 16, 41)],
    620: [(3, 14, 15, 38)],
    621: [(4, 12, 14, 25)],
    645: [(25, 8, 37, 28)],
    647: [(20, 8, 27, 20)],
    648: [(17, 2, 28, 15)],
    649: [(17, 2, 27, 29)],
}
REG_POSES = {
    616: ("S", ("cabeza_pies", None, (-4, 0)), "delante"),
    619: ("carga_s", ("pecho", (17, 30.5)), "delante"),
    620: ("carga_s", ("pecho", (17, 29)), "delante"),
    621: ("carga_s", ("pecho", (17, 27.5)), "delante"),
    645: ("carga_n", ("cabeza_pies", (25.5, 28)), "detras"),
    647: ("carga_n", ("cabeza_pies", (24, 28.5)), "detras"),
    648: ("carga_n", ("cabeza_pies", (24.5, 13.5)), "detras"),
    649: ("carga_n", ("cabeza_pies", (25, 26)), "detras"),
}
# El guante de su pecho en el cuerpo de cargar (la mano de la 176).
GUANTE_PECHO = (18, 28.5)


def regadera_nombre(c):
    return "HERR_regadera_%s_%d" % ("N" if REG_POSES[c][0].endswith("_n") else "S", c)


def es_verde(c):
    r, g, b = c[:3]
    return g > r + 25 and g > b + 15


def _recorte_verde(chico_img, cajas):
    """Lo verde de las cajas: la regadera del chico (el borde gris de un lado
    es la sombra de su guante y no se toma)."""
    ch = capa(chico_img)
    out = {}
    for caja in cajas:
        out.update(zona(ch, caja[:4], es_verde))
    return out


# Su regadera en BTN (los dibujos de regar, 167-188), de donde salen sus
# morados.
REGADERA_BTN = range(167, 189)


def morados_btn(imgs):
    """Los colores morados de su regadera de BTN."""
    import colorsys
    out = set()
    for k in REGADERA_BTN:
        for v in capa(imgs[k]).values():
            h, s, x = colorsys.rgb_to_hsv(*(c / 255 for c in v[:3]))
            if 0.75 <= h <= 0.95 and s > 0.3 and x > 0.2:
                out.add(tuple(v[:3]))
    return sorted(out)


def a_morado(verdes, morados):
    """color(rgb) que pasa cada verde de la regadera del chico (verdes: todos
    los de ella en sus fotogramas) a uno de los morados de la de ella en BTN
    (morados): al que ocupa el mismo sitio de claro a oscuro y de vivo a
    apagado (la claridad y la saturación de él, llevadas a las de ella)."""
    import colorsys
    hsv_v = [colorsys.rgb_to_hsv(*(x / 255 for x in c[:3])) for c in verdes]
    hsv_m = [colorsys.rgb_to_hsv(*(x / 255 for x in c)) for c in morados]
    v0, v1 = min(v[2] for v in hsv_v), max(v[2] for v in hsv_v)
    m0, m1 = min(v[2] for v in hsv_m), max(v[2] for v in hsv_m)
    s_v = sum(v[1] for v in hsv_v) / len(hsv_v)
    s_m = sum(v[1] for v in hsv_m) / len(hsv_m)

    def color(c):
        _, s, x = colorsys.rgb_to_hsv(*(v / 255 for v in c[:3]))
        x = m0 + (x - v0) * (m1 - m0) / (v1 - v0)
        s = s * s_m / s_v
        k = min(range(len(morados)), key=lambda i: (hsv_m[i][2] - x) ** 2 + 0.5 * (hsv_m[i][1] - s) ** 2)
        return morados[k]
    return color


def regadera(imgs, rectas, frente, chico, crudo=0):
    """Sus poses de la regadera de frente y de espaldas (REG_POSES), como
    hoz(), con su morado de BTN."""
    verdes = [v for c in REG_POSES for v in _recorte_verde(chico(c), REG_CAJAS[c]).values()]
    return objetos(imgs, rectas, frente, chico, crudo, REG_POSES, REG_CAJAS, regadera_nombre,
                   _recorte_verde, "regadera", color=a_morado(verdes, morados_btn(imgs)))


# --- El cencerro ---------------------------------------------------------------

# El cencerro del chico (el de oro, recortado por colores: ver clase_chico) en
# la mano de ella, de frente y de espaldas, donde él está recto (todos sus
# fotogramas de COW_BELL en S y N: lo sube, lo baja y lo vuelve a subir).
# De frente: arriba (502) y a un lado de la cabeza (510), con su 80 (la mano
# derecha junto a la cara, la izquierda colgando y la boca abierta, como
# llamando); abajo, casi en el suelo (513), de pie con las manos a los lados
# (S) y el cencerro colgando de la derecha. De espaldas: sin brazos (carga_n)
# y su guante donde él tiene la mano (531 y 532); en 533 él lo tiene delante
# (no se le ve la mano) y asoma el borde oscuro a la derecha: ella, con el
# brazo izquierdo colgando y el derecho delante (N_izq).
CEN_CAJAS = {
    502: [(4, 1, 17, 14, "ODZ"), (8, 14, 11, 16, "CD")],
    510: [(3, 9, 15, 22, "ODZC"), (16, 9, 17, 22, "OD"), (10, 22, 13, 25, "CDO")],
    513: [(2, 36, 13, 49, "ODZ"), (14, 39, 16, 49, "ODZ"), (6, 35, 8, 35, "C")],
    531: [(21, 19, 35, 33, "ODZ"), (26, 19, 35, 31, "CP")],
    532: [(22, 4, 36, 18, "ODZ"), (23, 7, 36, 18, "C")],
    533: [(23, 13, 29, 26, "ODZC")],
}
CEN_POSES = {
    502: ("80", ("mano1", (8, 19)), "delante"),
    510: ("80", ("mano1", (13, 28)), "delante"),
    513: ("S", ("mano1", (7, 32.5)), "delante"),
    531: ("carga_n", ("cabeza_pies", (31, 18)), "delante"),
    532: ("carga_n", ("cabeza_pies", (26.5, 20.5)), "detras"),
    533: ("N_izq", ("cabeza_pies",), "detras"),
}


# --- El cepillo ------------------------------------------------------------------

# El cepillo del chico (cerdas gris oscuro y madera marrón; las botas, casi
# negras, y el pelo, castaño, quedan fuera de las cajas) a la misma altura
# que él (cabeza_pies: así los destellos del juego, 478 y 479, que salen
# donde él tiene el cepillo, caen encima del de ella). De frente: a un lado
# (480, 482), de pie con las manos a los lados (S), su mano encima; delante
# (481), con las manos juntas (golpe_s). De espaldas: junto a la cabeza (505),
# sin brazos y su guante debajo; en 506 y 507 él lo tiene delante y no se le
# ve: ella con algo en brazos (NL, en el generador) y con el brazo izquierdo
# colgando (N_izq), como él.
BRU_CAJAS = {
    480: [(2, 27, 9, 28, "C"), (2, 29, 10, 40, "GZC")],
    481: [(10, 28, 17, 30, "C"), (10, 31, 11, 38, "CZ"), (12, 31, 18, 40, "GZ"), (12, 41, 17, 41, "GZ")],
    482: [(19, 29, 23, 39, "C"), (23, 31, 26, 31, "GZ"), (22, 32, 29, 42, "GZ")],
    505: [(25, 11, 29, 18, "ZGC"), (28, 19, 29, 23, "ZGC")],
    507: [],
}
BRU_POSES = {
    480: ("S", ("cabeza_pies",), "delante"),
    481: ("golpe_s", ("cabeza_pies",), "delante"),
    482: ("S", ("cabeza_pies",), "delante"),
    505: ("carga_n", ("cabeza_pies", (27, 22.5)), "delante"),
    507: ("N_izq", ("cabeza_pies",), "detras"),
}


# --- Las tijeras ---------------------------------------------------------------

# Las tijeras del chico (gris y el remache dorado; su guante, blanco, no: va
# el de ella encima). Solo donde él está recto: de frente 771 y 772 (las abre
# y las cierra con el brazo estirado a su derecha) y de espaldas 787 y 788
# (en alto a la derecha); en 773, 774, 789 y 790 se gira de tres cuartos y
# ella sigue con sus dibujos de BTN. De frente, él tiene los brazos abiertos a
# la altura de la cintura: ella también (S_brazos: ver brazos_fuera), con las
# tijeras en la mano derecha (con la 80, la mano junto a la cara, parecía
# cortarse el pelo; de pie con la mano colgando, le llegaban a las rodillas);
# de espaldas, sin brazos y su guante donde él tiene la mano.
# De frente: las hojas, a la izquierda del guante; el remache dorado, debajo;
# los mangos, más abajo (abiertas, 771) o colgando con las hojas cerradas
# (772). Sin lo gris de encima del guante (está igual en los dos fotogramas:
# es su brazo, no las tijeras) ni el contorno de su guante, más grande que el
# de ella, que asomaba alrededor del suyo.
TIJ_CAJAS = {
    771: [(2, 25, 6, 31, "GB"), (7, 30, 10, 31, "GODC"), (9, 32, 15, 34, "G")],
    772: [(4, 26, 6, 29, "GB"), (4, 30, 10, 36, "GODC")],
    787: [(27, 8, 37, 16, "GOCP")],
    788: [(29, 9, 35, 16, "GOC")],
}
TIJ_POSES = {
    771: ("S_brazos", ("mano1", (9.5, 27)), "delante"),
    772: ("S_brazos", ("mano1", (9.5, 28.5)), "delante"),
    787: ("carga_n", ("cabeza_pies", (31.5, 19)), "detras"),
    788: ("carga_n", ("cabeza_pies", (32, 19.5)), "detras"),
}


# --- El saco de pienso -------------------------------------------------------

# De espaldas (de frente va su dibujo de BTN de sembrar, con la bolsa en los
# colores del saco: ver pienso()), el saco del chico a su izquierda, con sus
# colores de HM64, y su guante izquierdo en el cuello del saco, donde él
# tiene la mano; la otra, la que lanza, delante (no se ve). Desde debajo de
# su guante: encima, el antebrazo de él, en sombra, de los mismos marrones
# oscuros que el borde del saco.
# De espaldas en diagonal (NW, 459-462) él lleva el saco abajo a la
# izquierda, delante del cuerpo, cogido por el cuello. Hasta la 0.5.38 ella
# salía sin saco (sus dibujos 0, 29 y 30). Desde la 0.5.39, su dibujo de pie
# de espaldas en diagonal (0; 29, con el cuerpo un poco adelantado, al meter
# la mano y lanzar), con el saco de él donde lo lleva él respecto a la
# cabeza y los pies, y su guante (abajo a la izquierda en esos dibujos)
# encima, agarrándolo por el cuello. En 459 él lleva el saco más arriba y
# a la izquierda que en 460: con su 0 el guante le quedaba en la panza del
# saco y por el hueco del cuello asomaba el brazo; va la pose de 460
# (generar_granjera, FIJOS[459]).
PIE_CAJAS = {
    489: [(1, 24, 12, 35, "ODx")],
    493: [(6, 25, 19, 37, "ODx")],
    494: [(5, 27, 16, 38, "ODx")],
    498: [(5, 25, 18, 38, "ODx")],
    460: [(0, 22, 13, 43, "ODx")],
    461: [(1, 24, 14, 44, "ODx")],
    462: [(2, 24, 14, 44, "ODx")],
}
PIE_POSES = {
    489: ("carga_n", ("cabeza_pies", (9, 26), None, 0), "delante"),
    493: ("carga_n", ("cabeza_pies", (15.5, 26.5), None, 0), "delante"),
    494: ("carga_n", ("cabeza_pies", (15, 26.5), None, 0), "delante"),
    498: ("carga_n", ("cabeza_pies", (15, 27), None, 0), "delante"),
    460: ("0", ("cabeza_pies",), "delante"),
    461: ("29", ("cabeza_pies",), "delante"),
    462: ("29", ("cabeza_pies",), "delante"),
}
# De frente en diagonal (SW, 469-472; SE en espejo) el chico lleva el saco a
# su izquierda, cogido por la boca con la mano izquierda delante de la
# tripa: con la derecha mete la mano (469 y 470) y lanza (471 y 472, casi
# iguales). Hasta la 0.5.38 ella miraba a la cámara (sus dibujos de sembrar
# de frente, 278-280, con la bolsa en los colores del saco). Desde la 0.5.39,
# sus dibujos de pie en diagonal de frente (1; y 27, lanzando con el brazo
# derecho estirado, como él), con el saco de él colgando de su mano
# izquierda: el centro de la mano de él que coge el saco (PIE_SW_POSES),
# donde el de su guante izquierdo, y sus dos guantes encima. Puesto por la
# cabeza y los pies, como en NW, quedaba lejos de su mano (ella es más
# estrecha que él).
# De lado (W, 452-455; E en espejo) él mira a la izquierda con el saco
# delante: ella, las mismas (como en las otras acciones de lado, su
# diagonal).
PIE_SW_CAJAS = {
    469: [(17, 26, 26, 34, "ODx"), (21, 33, 34, 45, "ODxC")],
    470: [(19, 24, 24, 31, "ODx"), (24, 29, 36, 39, "ODxC")],
    471: [(19, 27, 25, 34, "ODx"), (27, 30, 38, 40, "ODxC")],
    472: [(20, 27, 26, 34, "ODx"), (28, 29, 39, 40, "ODxC")],
}
PIE_SW_POSES = {
    469: ("1", ("mano1", (25, 33.5)), "delante"),
    470: ("1", ("mano1", (27, 30)), "delante"),
    471: ("27", ("mano1", (28, 31.5)), "delante"),
    472: ("27", ("mano1", (29, 31)), "delante"),
}
PIE_W = {452: 469, 453: 470, 454: 471, 455: 472}
# Esos dibujos suyos: con los dos guantes encima del saco (ver objetos()).
PIE_SW_DIBUJOS = (1, 27)


def pienso_sw_nombre(c):
    return "PIENSO_SW_%d" % c


def pienso_sw(imgs, rectas, frente, chico, crudo=0):
    """Sus poses con el saco del pienso de frente en diagonal (ver
    PIE_SW_POSES): lo mismo que hoz()."""
    return objetos(imgs, rectas, frente, chico, crudo, PIE_SW_POSES, PIE_SW_CAJAS,
                   pienso_sw_nombre, _recorte_clases, "pienso SW")


# Su bolsa de BTN (los dibujos de sembrar, de frente). Es fucsia: en BTN es
# un relleno sobre el que el juego pone la bolsa del color de cada semilla.
# En HM64 el chico lleva siempre la misma bolsa (blanca al sembrar, con
# cualquier semilla; beige con el pienso) y los colores solo salen en los
# iconos de la tienda y del menú. La de ella es fucsia al sembrar (0.5.39): se queda como en sus
# dibujos. Con el pienso, el saco beige del chico (ver pienso()).
BOLSA_BTN = (278, 279, 280)


def fucsias_btn(imgs):
    """Los colores fucsia de su bolsa de BTN."""
    import colorsys
    out = set()
    for k in BOLSA_BTN:
        for v in capa(imgs[k]).values():
            h, s, x = colorsys.rgb_to_hsv(*(c / 255 for c in v[:3]))
            if 0.83 <= h <= 0.98 and s > 0.4 and x > 0.2:
                out.add(tuple(v[:3]))
    return sorted(out)


# --- El saco del pienso -----------------------------------------------------------
#
# Con el pienso (CHICKEN_FEED) el chico no lleva la bolsa blanca de sembrar
# sino un saco beige. Ella usa sus dibujos de sembrar (BOLSA_BTN) y hasta la
# 0.5.38 lo llevaba fucsia; desde la 0.5.39, con los colores del saco de él
# tal cual: cada
# fucsia pasa al color del saco que ocupa su mismo sitio de claro a oscuro
# (a_morado), con la marca crudo (sin el color de HM64 que llevan sus
# dibujos). De espaldas lleva el saco de él (OBJETOS["pienso"], sin repintar).


def pienso_nombre(k):
    return "PIENSO_%d" % k


def saco_chico(chico):
    """Los colores del saco del pienso del chico (en sus poses de espaldas)."""
    return [v for c in PIE_POSES for v in _recorte_clases(chico(c), PIE_CAJAS[c]).values()]


def pienso(imgs, chico, crudo=0):
    """{pienso_nombre(k): su dibujo k de BOLSA_BTN con la bolsa en los colores
    del saco del chico} (ver arriba)."""
    fucsias = set(fucsias_btn(imgs))
    color = a_morado(sorted(fucsias), saco_chico(chico))
    out = {}
    for k in BOLSA_BTN:
        w, h, pix, clut = imgs[k]
        nueva = list(clut)
        for i in range(len(clut)):
            c = vr.rgb(clut, i)
            if c is not None and tuple(c[:3]) in fucsias:
                r, g, b = color(c)[:3]
                nueva[i] = ((r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10) or 1) | crudo
        out[pienso_nombre(k)] = (w, h, pix, nueva)
    return out


# --- Sus colores de BTN para los objetos del chico ------------------------------

# Dónde están en sus dibujos de BTN el cencerro (abajo a la izquierda, en la
# 274) y el cepillo (delante, en la 268, y arriba, en la 266): cajas
# (x0, y0, x1, y1).
CENCERRO_BTN = {274: [(0, 28, 10, 41)]}
CEPILLO_BTN = {268: [(1, 21, 7, 32), (8, 22, 8, 31)], 266: [(2, 14, 8, 20)]}


def colores_btn(imgs, cajas, vale=lambda h, s, v: True):
    """Los colores de sus dibujos de BTN dentro de las cajas ({imagen:
    [cajas]}) que cumplen vale(h, s, v)."""
    import colorsys
    out = set()
    for k, lista in cajas.items():
        for (x, y), c in capa(imgs[k]).items():
            if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in lista) and \
                    vale(*colorsys.rgb_to_hsv(*(v / 255 for v in c[:3]))):
                out.add(tuple(c[:3]))
    return sorted(out)


def _a_btn(poses, cajas, paleta, partes=None):
    """color(imgs, chico): los colores del objeto del chico (todos sus
    fotogramas de poses) llevados a los de ella (paleta(imgs)), como la
    regadera (a_morado). partes: [(clases del chico (clase_chico), vale(h, s,
    v) de los colores de ella)], cada parte a la suya (la madera a su madera
    y las cerdas a sus cerdas), cada una con su escala de claro a oscuro."""
    def color(imgs, chico):
        suyos = [v for c in poses for v in _recorte_clases(chico(c), cajas[c]).values()]
        if not partes:
            return a_morado(suyos, paleta(imgs))
        por_parte = [(clases, a_morado([v for v in suyos if clase_chico(v) in clases], paleta(imgs, vale)))
                     for clases, vale in partes]

        def f(c):
            k = clase_chico(c)
            return next(g for clases, g in por_parte if k in clases)(c)
        return f
    return color


# El cencerro del chico es amarillo y brillante, y el de ella, de latón; el
# cepillo de él, gris con la madera clara, y el de ella, marrón rojizo con las
# cerdas casi negras: llevan los colores de ella, como la regadera, para que no
# cambien al girarse de recta a la diagonal (sus dibujos de BTN). Las tijeras
# son grises en los dos: van con los colores de él, como la hoz.
CEN_COLOR = _a_btn(CEN_POSES, CEN_CAJAS, lambda imgs: colores_btn(
    imgs, CENCERRO_BTN, lambda h, s, v: 0.07 <= h <= 0.125 and s >= 0.5))
BRU_COLOR = _a_btn(BRU_POSES, BRU_CAJAS, lambda imgs, vale: colores_btn(
    imgs, CEPILLO_BTN, lambda h, s, v: s >= 0.6 and v <= 0.55 and (h <= 0.12 or h >= 0.95) and vale(h, s, v)),
    # La madera (castaña) a su madera, rojiza; las cerdas (grises y negras), a
    # las suyas, casi negras.
    partes=[("C", lambda h, s, v: v >= 0.2), ("GZ", lambda h, s, v: v < 0.2)])


# --- Los objetos de los animales, juntos (para el generador) -------------------

# nombre: (poses, cajas, color(imgs, chico), o None para los colores de él).
# --- La caña de pescar ---------------------------------------------------------

# Al pescar, de frente (96, 97, 535, 536) y de espaldas (581, 588, 595, 602) el
# chico está recto: lanza con la caña al hombro (96; de espaldas, 581, con el
# mango a su derecha), espera con ella abajo entre las manos (97; de
# espaldas, 588, la punta asoma por encima de la gorra), el sedal sale (535;
# de espaldas, 595, no se le ve la caña) y saca el pez con la caña en alto
# (536 junto a la cara; 602 por encima de la gorra). En SW, W y NW él va en
# diagonal y ella sigue con sus dibujos de pescar de BTN.
# Ella, con sus cuerpos rectos y la caña de él: sus colores son casi los de la
# de BTN (el mismo castaño rojizo oscuro), así que no se repinta.
# Cuerpos: al hombro y sacando el pez de frente, el de cargar (carga_s: una
# mano junto a la cara, con la caña, y la otra en el pecho, como él);
# esperando, de pie con las manos juntas delante (golpe_s); de espaldas
# lanzando, inclinada hacia delante como él (inclinada_n) con la mano derecha
# donde la tiene él; esperando y sacando el pez, de pie con las manos a los
# lados (N), y con el sedal fuera, sin brazos (carga_n: los lleva delante).
PES_CAJAS = {
    # la caña, del puño hacia arriba (sin el pelo de él, de la x 8 en las
    # filas 16 a 21), y el extremo del mango, bajo el guante
    96: [(5, 1, 8, 15, "C"), (5, 16, 7, 21, "C"), (4, 29, 6, 31, "C")],
    # el mango, de entre las manos hasta el suelo entre las botas
    97: [(12, 32, 15, 39, "CD")],
    535: [(11, 33, 16, 50, "CD")],
    # el mango negro junto a la barbilla y su extremo, bajo el guante
    536: [(10, 20, 11, 20, "C"), (9, 21, 11, 26, "ZC"), (8, 32, 11, 34, "CZG")],
    # el mango, del guante hacia abajo, por fuera de la mochila
    581: [(25, 21, 26, 23, "CZ"), (24, 24, 26, 27, "CZ"), (24, 28, 24, 30, "C"), (23, 31, 23, 33, "C")],
    # la punta, por encima de la gorra (sin el mechón de él, a la derecha)
    588: [(17, 1, 18, 9, "CG")],
    595: [],
    602: [(18, 1, 20, 10, "C"), (19, 11, 19, 12, "C")],
}
PES_POSES = {
    96: ("carga_s", ("mano1", (5, 25.5)), "delante"),
    97: ("golpe_s", ("mano", (15.5, 33)), "delante"),
    535: ("golpe_s", ("mano", (16, 32.5)), "delante"),
    536: ("carga_s", ("mano1", (7.5, 27.5)), "delante"),
    581: ("inclinada_n", ("cabeza_pies", (26.5, 20)), "delante"),
    588: ("N", ("cabeza",), "detras"),
    595: ("carga_n", ("cabeza_pies",), "detras"),
    602: ("N", ("cabeza",), "detras"),
}


OBJETOS = {
    "cencerro": (CEN_POSES, CEN_CAJAS, CEN_COLOR),
    "cepillo": (BRU_POSES, BRU_CAJAS, BRU_COLOR),
    "tijeras": (TIJ_POSES, TIJ_CAJAS, None),
    "pienso": (PIE_POSES, PIE_CAJAS, None),
    "pesca": (PES_POSES, PES_CAJAS, None),
}


def objeto_nombre(que, c):
    """El nombre de la imagen de ella con el objeto que (de OBJETOS) en el
    fotograma c del chico: "HERR_<que>_<S|N>_<c>"."""
    cuerpo = OBJETOS[que][0][c][0]
    return "HERR_%s_%s_%d" % (que, "N" if cuerpo.startswith("N") or cuerpo.endswith("_n") else "S", c)


def animales(imgs, rectas, frente, chico, crudo=0):
    """Sus poses rectas con los objetos de OBJETOS, como hoz(): ({nombre:
    imagen}, {nombre: ancla}, {nombre: fotograma del chico que hace de
    modelo})."""
    imagenes, anclas, modelo = {}, {}, {}
    for que, (poses, cajas, color) in OBJETOS.items():
        res, anc, _ = objetos(imgs, rectas, frente, chico, crudo, poses, cajas,
                              lambda c, q=que: objeto_nombre(q, c), _recorte_clases, que,
                              color=color(imgs, chico) if color else None)
        imagenes.update(res)
        anclas.update(anc)
        modelo.update({objeto_nombre(que, c): c for c in poses})
    return imagenes, anclas, modelo


# --- Tropezar -------------------------------------------------------------------

# Al tropezar (TRIPPING) de frente y de espaldas el chico cae recto. De frente,
# de bruces hacia la cámara: 679 cayendo, con la cara asomando bajo la gorra y
# las manos a los lados de la cara; 681 a 684 en el suelo, solo se le ve lo
# alto de la gorra, con las manos a los lados; 685 levanta la cabeza. De
# espaldas, hacia el otro lado: 708 cayendo con los brazos arriba, a los lados
# de los hombros; 710 a 712 en el suelo con los brazos abiertos (más bajo que
# de pie: la cabeza, 4 filas más abajo); 713 y 714 apoyando las manos para
# levantarse. Back to Nature solo trae la caída en diagonal: estas se montan
# con piezas suyas.
# - De frente: su cabeza gacha de BTN sin el cuerpo (cae hacia la cámara: la
#   cabeza lo tapa), cayendo la de la 286 (agotada: se le ven los ojos bajo el
#   flequillo) y en el suelo la de la 292 (sentada, más gacha: el flequillo le
#   tapa la cara y se le ve lo alto de la cabeza, como a él la gorra), con sus
#   guantes de la vista de frente a los lados de la cara, como él.
# - De espaldas: su vista de espaldas sin brazos (carga_n: los brazos los tapa
#   el pelo) con sus guantes donde él tiene las manos; en el suelo, lo de
#   arriba (pelo y mochila) baja sobre las piernas, que quedan tapadas, y los
#   zapatos siguen delante.
# Las distancias, como en él: x desde el centro de la cabeza (su gorra mide de
# ancho casi lo que el pelo de ella) y filas desde la barbilla o las suelas.
# Las manos nunca quedan sueltas: él tiene los brazos a la vista y ella no
# (de frente no hay brazos; de espaldas los tapa el pelo), así que cada mano
# se arrima en horizontal hasta tocar la cabeza o el cuerpo (pegar). De
# espaldas va con su brazo entero de la vista N (manga, piel y guante),
# metido TROPIEZO_METER columnas por debajo del pelo: sale de debajo de él.
TROPIEZO_METER = 2
TROPIEZO_S = {
    # nombre: (dibujo, última fila de la cabeza, x de cada guante desde el
    # centro de la cabeza, filas del centro de los guantes sobre la barbilla)
    "S_cae": (286, 20, (-12, 11), 1.5),
    # (hasta la fila 19, el flequillo: la cara, debajo, no se le ve)
    "S_tumbada": (292, 19, (-12.5, 11.5), 2),
}
TROPIEZO_N = {
    # nombre: (filas que baja lo de arriba, x de cada guante desde el centro
    # de la cabeza, filas del centro de los guantes sobre las suelas)
    "N_cae": (0, (-12, 11.5), 20),
    "N_tumbada": (4, (-12.5, 12), 17),
    "N_apoya": (0, (-13, 12), 13),
}
# De espaldas, hasta qué fila es lo de arriba (pelo y mochila); de ahí a
# TROPIEZO_ZAPATOS, las piernas (se tapan al bajar lo de arriba); desde ahí,
# los zapatos.
TROPIEZO_ARRIBA = 35
TROPIEZO_ZAPATOS = 39


def tocan(a, b):
    """¿Algún píxel de a está encima de uno de b o pegado a él?"""
    return any((x + dx, y + dy) in b for x, y in a for dx in (-1, 0, 1) for dy in (-1, 0, 1))


def pegar(pieza, cuerpo, paso, meter=0):
    """pieza movida en horizontal hasta tocar el cuerpo sin pisarlo y luego
    meter columnas más hacia dentro (por debajo de él): paso, +1 o -1, es el
    sentido hacia el cuerpo."""
    while any(p in cuerpo for p in pieza):
        pieza = mover(pieza, -paso, 0)
    while not tocan(pieza, cuerpo):
        pieza = mover(pieza, paso, 0)
    return mover(pieza, paso * meter, 0)


def tropiezo(imgs, rectas, frente):
    """Sus poses rectas al tropezar (ver arriba): {nombre: imagen}."""
    cu = cuerpos(imgs, rectas, frente)
    out = {}
    for nombre, (k, fila, (gi, gd), sube) in TROPIEZO_S.items():
        cabeza = {p: c for p, c in capa(imgs[k]).items() if p[1] <= fila}
        cx, gy = centro_pelo(cabeza), fila - sube
        izq, der = cu["guantes_s"]
        izq = pegar(a_punto(izq, (cx + gi, gy)), cabeza, 1)
        der = pegar(a_punto(der, (cx + gd, gy)), cabeza, -1)
        out[nombre] = a_imagen(montar(cabeza, izq, der))[0]
    for nombre, (baja, (gi, gd), sube) in TROPIEZO_N.items():
        cuerpo = cu["carga_n"]
        if baja:
            arriba = {p: c for p, c in cuerpo.items() if p[1] <= TROPIEZO_ARRIBA}
            zapatos = {p: c for p, c in cuerpo.items() if p[1] >= TROPIEZO_ZAPATOS}
            cuerpo = montar(mover(arriba, 0, baja), zapatos)
        cx, suelas = centro_pelo(cuerpo), max(y for _, y in cuerpo)
        brazos = []
        for guante_n, brazo, g, paso in zip(cu["guantes_n"], cu["brazos_n"], (gi, gd), (1, -1)):
            gx, gy = centro(guante_n)
            brazo = mover(brazo, round(cx + g - gx), round(suelas - sube - gy))
            brazos.append(pegar(brazo, cuerpo, paso, TROPIEZO_METER))
        # Los brazos, detrás: el pelo los tapa.
        out[nombre] = a_imagen(montar(*brazos, cuerpo))[0]
    return out


# --- Silbar ----------------------------------------------------------------------

# Al silbar (WHISTLE, para llamar al perro o al caballo) el chico se pone de
# frente y se lleva la mano a la boca. Sus dibujos de BTN de ese grupo van en
# diagonal y sin la mano en la boca; de frente, el que más se parece es la 80
# (la mano derecha levantada junto a la cara y la boca abierta). Se monta con
# esa: su guante, delante de la boca (tapándole la boca y la barbilla, como al
# chico); el antebrazo que asomaba debajo del guante se quita y el hueco que
# dejan en el pelo de ese lado se rellena con el pelo del otro lado en espejo
# (el centro de su cara está en la columna SILBA_CENTRO). Le queda a la vista
# la manga en el hombro, con el codo hacia fuera.
SILBA_CENTRO = 15.5
SILBA_BOCA = (15.5, 21)
SILBA_ANTEBRAZO = (4, 22, 8, 24)
SILBA_HUECO = (2, 17, 8, 24)


def silbar(imgs):
    """{"S_silba": imagen}: ver arriba."""
    c80 = capa(imgs[80])
    mano = guante(c80, (5, 20))
    ante = {p: c for p, c in zona(c80, SILBA_ANTEBRAZO).items() if not vr.es_pelo(c)}
    cuerpo = sin(c80, mano, ante)
    x0, y0, x1, y1 = SILBA_HUECO
    relleno = {(x, y): cuerpo[(round(2 * SILBA_CENTRO) - x, y)]
               for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
               if (x, y) not in cuerpo and (round(2 * SILBA_CENTRO) - x, y) in cuerpo}
    return {"S_silba": a_imagen(montar(cuerpo, relleno, a_punto(mano, SILBA_BOCA)))[0]}


# --- Su cabeza encima de las estelas --------------------------------------------
#
# Al golpear con la azada, el hacha y el martillo, y al girar la hoz, el chico
# lleva la cabeza en una pieza aparte (generar_granjera.CABEZAS_CHICO), que el
# juego pinta encima de la estela del golpe: la estela pasa por detrás de su
# gorra. Hasta la 0.5.38 esa pieza iba vacía para ella (su cabeza ya va en su
# dibujo) y la estela le salía pintada encima del pelo. Desde la 0.5.39 la
# pieza lleva su cabeza recortada de su propio dibujo de ese fotograma, con su
# misma paleta, en el mismo sitio: tapa la estela igual que la gorra de él.

def es_cara(c):
    """Su piel (cara y cuello) y sus sombras: cálida, más roja que verde y
    más verde que azul."""
    r, g, b = c
    return r >= 150 and g >= 100 and b >= 60 and r > g > b and r - b > 30


def cabeza_de(cp):
    """Su cabeza en cp ({(x, y): color}): el pelo (su mancha más grande y las
    que la tocan, con las rayas entre mechones), la piel que lo toca (la cara
    y el cuello) y los huecos que quedan dentro (ojos, boca, brillos)."""
    pelo = {p for p, c in cp.items() if vr.es_pelo(c)}
    comps = _componentes(pelo, diagonal=True)
    out = set(comps[0])
    for comp in comps[1:]:
        if tocan(comp, out):
            out |= comp
    # Las rayas oscuras entre mechones y los brillos (no son del color del
    # pelo): lo que tiene cabeza a los dos lados, a dos píxeles o menos, en su
    # fila o en su columna. Si no, por esas rayas se ve la estela.
    for _ in range(3):
        nuevos = {(x, y) for x, y in cp if (x, y) not in out and (
            (any((x - k, y) in out for k in (1, 2)) and any((x + k, y) in out for k in (1, 2)))
            or (any((x, y - k) in out for k in (1, 2)) and any((x, y + k) in out for k in (1, 2))))}
        if not nuevos:
            break
        out |= nuevos
    pila = list(out)
    while pila:
        x, y = pila.pop()
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if q not in out and q in cp and es_cara(cp[q]):
                out.add(q)
                pila.append(q)
    # Los huecos: lo que no se alcanza desde fuera de su caja sin pasar por
    # la cabeza.
    xs = [x for x, _ in out]
    ys = [y for _, y in out]
    x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    fuera, pila = {(x0, y0)}, [(x0, y0)]
    while pila:
        x, y = pila.pop()
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and q not in out and q not in fuera:
                fuera.add(q)
                pila.append(q)
    return out | {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
                  if (x, y) not in fuera and (x, y) in cp}


def pieza_cabeza(img, dx, dy):
    """La pieza de cabeza para el cuerpo img (su lienzo en el juego, que este
    centra en el ancla del cuerpo): su cabeza en un lienzo centrado en el ancla
    de la pieza, que está dx, dy más allá, con la misma paleta. El lienzo crece
    por igual a los dos lados del ancla, como los del cuerpo (ver
    generar_granjera.lienzo), y su ancho es múltiplo de 8."""
    w0, h0, pix0, clut = img
    rel = {(x - w0 // 2 - dx, y - h0 // 2 - dy): pix0[y * w0 + x] for x, y in cabeza_de(capa(img))}
    mw = max(max(-x for x, _ in rel), max(x + 1 for x, _ in rel), 1)
    mh = max(max(-y for _, y in rel), max(y + 1 for _, y in rel), 1)
    w, h = (2 * mw + 7) & ~7, 2 * mh
    pix = bytearray([vr.transparente(clut)]) * (w * h)
    for (x, y), v in rel.items():
        pix[(y + h // 2) * w + x + w // 2] = v
    return w, h, bytes(pix), clut


# --- El bebé en brazos ------------------------------------------------------------
#
# Al darle de comer (FEED_BABY), ella lleva en brazos al bebé del dibujo del
# chico (796-800). Hasta la 0.5.38 se cortaba por columnas (lo que había a la
# izquierda de la cabeza de él) y solo salía la cabeza, partida, con píxeles
# sueltos debajo. Desde la 0.5.39 se coge el bebé entero por sus colores.

def _es_traje_bebe(c):
    """El traje de ratón del bebé: azul claro y apagado (el de la gorra y el
    peto del chico es vivo y oscuro, con poco rojo). Con margen: su gris
    azulado (115, 131, 139) se queda a un punto del límite según se pasen los
    colores de 5 a 8 bits, y sin él el ojo de la capucha se quedaba fuera."""
    r, g, b = c
    return b >= r + 20 and r >= 0x30


def _es_rosa_bebe(c):
    """El rosa de las orejas de la capucha."""
    r, g, b = c
    return r >= 0x80 and r > g + 40 and b > g


def _es_amarillo_bebe(c):
    """El amarillo de los patucos y el biberón (el naranja de la mochila del
    chico tiene menos verde)."""
    r, g, b = c
    return r >= 0x60 and g >= 0.7 * r and b < 0x40


def _es_piel_bebe(c):
    r, g, b = c
    return r > g > b and r - b > 40 and g - b > 15 and r >= 0x80


def bebe_de(cp):
    """Los puntos del bebé en cp (el dibujo del chico, {(x, y): color}): la
    capucha (la mancha más grande de su traje), lo de su traje, rosa o
    amarillo que la toca o toca lo ya cogido (sin lo que toca la gorra del
    chico), la piel que toca todo eso a la izquierda de la cara del chico (la
    cara del bebé) y los huecos que quedan dentro (ojos, boca)."""
    gorra = max(_componentes([p for p, c in cp.items() if es_gorra(c)], diagonal=True), key=len)
    gx = [x for x, _ in gorra]
    limite = (min(gx) + max(gx)) // 2 - 8
    color = {p for p, c in cp.items() if _es_traje_bebe(c) or _es_rosa_bebe(c) or _es_amarillo_bebe(c)}
    piel = {p for p, c in cp.items() if _es_piel_bebe(c) and p[0] < limite}
    comps = _componentes(color, diagonal=True)
    out = set(comps[0])
    resto = [c for c in comps[1:] if not tocan(c, gorra)] + _componentes(piel, diagonal=True)
    cambia = True
    while cambia:
        cambia = False
        for comp in list(resto):
            if tocan(comp, out):
                out |= comp
                resto.remove(comp)
                cambia = True
    xs = [x for x, _ in out]
    ys = [y for _, y in out]
    x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    fuera, pila = {(x0, y0)}, [(x0, y0)]
    while pila:
        x, y = pila.pop()
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and q not in out and q not in fuera:
                fuera.add(q)
                pila.append(q)
    out |= {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
            if (x, y) not in fuera and (x, y) in cp}
    # Arriba asoma el contorno de la otra oreja (hilos de un píxel): su relleno
    # lo tapa el pelo del chico. Se quita, punta a punta, y esa oreja queda
    # detrás de la cabeza de ella.
    arriba = min(y for _, y in out) + BEBE_FILAS_OREJA
    for _ in range(5):
        puntas = {(x, y) for x, y in out if y <= arriba and sum(
            (x + i, y + j) in out for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))) <= 1}
        if not puntas:
            break
        out -= puntas
    # Y lo que queda de esos hilos (dos píxeles de ancho): en esas filas, los
    # tramos de dos píxeles o menos.
    cambia = True
    while cambia:
        cambia = False
        for x, y in sorted(out, key=lambda p: p[1]):
            if y > arriba or (x, y) not in out:
                continue
            tramo = 1 + sum(1 for k in (1, 2) if (x - k, y) in out and all((x - i, y) in out for i in range(1, k + 1))) \
                + sum(1 for k in (1, 2) if (x + k, y) in out and all((x + i, y) in out for i in range(1, k + 1)))
            if tramo <= 2:
                out.discard((x, y))
                cambia = True
    return out


BEBE_FILAS_OREJA = 7   # filas de arriba del bebé donde se buscan esos hilos


# --- La hoja del hacha al golpear -------------------------------------------------
#
# En sus dibujos de golpe de BTN (84-86) la cara de la hoja del hacha es casi
# negra (414141) con rayas rojizas (392929); al cargar (81-83) es gris (5a5a62
# y 6a6a73), y la del chico no cambia de color al golpear. Desde la 0.5.39,
# dentro de la hoja, esos dos colores pasan a los grises de la carga (los dos
# están en su misma paleta). Se comparan en 5 bits por canal, como vienen.
HOJA_GOLPE = {(8, 8, 8): (13, 13, 14),    # 414141 -> 6a6a73
              (7, 5, 5): (11, 11, 12)}    # 392929 -> 5a5a62


def _cinco(v):
    return v & 31, (v >> 5) & 31, (v >> 10) & 31


def _es_metal(c):
    return max(c) - min(c) <= 24 and 50 <= sum(c) // 3 <= 235


def hoja_gris(img):
    """img con la cara de la hoja del hacha en los grises de la carga: dentro
    de la caja de la hoja (la mancha de grises más grande), los colores de
    HOJA_GOLPE pasan a su gris."""
    w, h, pix, clut = img
    hoja = max(_componentes([p for p, c in capa(img).items() if _es_metal(c)], diagonal=True), key=len)
    xs = [x for x, _ in hoja]
    ys = [y for _, y in hoja]
    indice = {_cinco(v): k for k, v in enumerate(clut) if v}
    cambio = {}
    for k, v in enumerate(clut):
        if v and _cinco(v) in HOJA_GOLPE:
            cambio[k] = indice[HOJA_GOLPE[_cinco(v)]]
    out = bytearray(pix)
    for y in range(min(ys), max(ys) + 1):
        for x in range(min(xs), max(xs) + 1):
            if pix[y * w + x] in cambio:
                out[y * w + x] = cambio[pix[y * w + x]]
    return w, h, bytes(out), clut


# --- La ocarina -------------------------------------------------------------------
#
# El chico saca la ocarina (892: a la cintura, con las dos manos) y la toca
# (893-895: en la boca, con los ojos cerrados), en diagonal (SW). Ella no
# tiene ocarina en BTN: hasta la 0.5.38 salía con sus dibujos de silbar (308 y
# 309), sin ocarina y con las manos lejos de la boca. Desde la 0.5.39 lleva la
# ocarina del chico tal cual, con sus colores, en sus dibujos en diagonal y
# sin mover sus guantes:
# - al tocarla (893-895), su 72 (la mano en la boca, como al comer): la punta
#   de la ocarina en su boca, donde la tiene él, y su guante encima,
#   sujetándola. La otra mano no se ve, como en el 72. Con los ojos cerrados,
#   como él: el
#   de delante, la raya de su 141 (cargando la azada, con los ojos cerrados y
#   la cabeza como en el 72, 5 filas más abajo); el de detrás, que apenas
#   asoma en el borde de la cara, el de su 297 (OCARINA_OJOS).
# - al sacarla (892), su 61 (las dos manos delante): la ocarina con su punta
#   izquierda en su guante izquierdo, donde la tiene él, y sus dos guantes
#   encima.
# (De frente, con su 80, salía mirando a la cámara donde él va en diagonal.)
OCARINA_FOTOGRAMAS = (892, 893, 894, 895)
OCARINA_TOCAR, OCARINA_SACAR = 72, 61
OCARINA_BOCA = (5, 18)         # su boca en el 72
OCARINA_GUANTES = {OCARINA_TOCAR: [(5, 22)], OCARINA_SACAR: [(3, 26), (11, 31)]}
# Sus ojos cerrados para el 72: (imagen, desplazamiento, caja en el 72).
OCARINA_OJOS = [(141, (0, 5), (8, 14, 11, 17)), (297, (8, 0), (4, 12, 5, 15))]


def ojos_cerrados(imgs, cp):
    """cp (su 72) con los ojos de OCARINA_OJOS."""
    out = dict(cp)
    for k, (dx, dy), (x0, y0, x1, y1) in OCARINA_OJOS:
        ck = capa(imgs[k])
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                c = ck.get((x + dx, y + dy))
                if c is not None:
                    out[(x, y)] = c
    return out


def ocarina_nombre(c):
    return "OCARINA_%d" % c


def _es_acero(c):
    """El azul acero de la ocarina (no el azul vivo del peto ni de la gorra)."""
    r, g, b = c[:3]
    return b >= r + 15 and g >= r + 5 and b - g <= 45 and r >= 0x28


def ocarina_de(cp):
    """La ocarina del chico en cp: la mancha de azul acero más grande y su
    borde (lo oscuro azulado que la toca: no el negro del pantalón del chico
    ni sus guantes)."""
    nucleo = max(_componentes([p for p, c in cp.items() if _es_acero(c)], diagonal=True), key=len)
    borde = set()
    for x, y in nucleo:
        for q in ((x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
            c = cp.get(q)
            if c is not None and q not in nucleo and not vr.es_guante(c) \
                    and c[2] >= c[0] + 8 and c[1] >= c[0] + 4 and (max(c) < 0x60 or c[2] > c[0] + 20):
                borde.add(q)
    return {p: cp[p] for p in nucleo | borde}, nucleo


def _guantes_chico(cp):
    """Los guantes (y la manga) blancos del chico, de izquierda a derecha."""
    comps = [k for k in _componentes([p for p, c in cp.items() if vr.es_guante(c)]) if len(k) >= 6]
    return sorted(comps, key=lambda k: centro(k)[0])


def ocarina(imgs, chico, crudo=0):
    """{ocarina_nombre(c): imagen} para OCARINA_FOTOGRAMAS (ver arriba)."""
    out = {}
    for c in OCARINA_FOTOGRAMAS:
        cp = capa(chico(c))
        oc, nucleo = ocarina_de(cp)
        if crudo:
            oc = {p: tuple(v) + (1,) for p, v in oc.items()}
        base = OCARINA_SACAR if c == 892 else OCARINA_TOCAR
        suyo = capa(imgs[base])
        if base == OCARINA_TOCAR:
            suyo = ojos_cerrados(imgs, suyo)
        guantes = [guante(suyo, p) for p in OCARINA_GUANTES[base]]
        if c == 892:
            # Su guante izquierdo donde él tiene el suyo.
            izq, ella = centro(_guantes_chico(cp)[0]), centro(guantes[0])
            dx, dy = round(ella[0] - izq[0]), round(ella[1] - izq[1])
        else:
            # La punta de la ocarina (lo de arriba a la derecha) en su boca.
            punta = min(nucleo, key=lambda p: (p[1], -p[0]))
            dx, dy = OCARINA_BOCA[0] - punta[0], OCARINA_BOCA[1] - punta[1]
        out[ocarina_nombre(c)] = a_imagen(montar(sin(suyo, *guantes), mover(oc, dx, dy), *guantes), crudo)[0]
    return out
