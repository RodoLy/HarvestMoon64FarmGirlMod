"""Claire con el traje de flores, de frente y de espaldas.

Back to Nature solo la dibuja con ese traje en diagonal (BAILE, 18 dibujos:
ver generar_granjera). En la Fiesta de las Flores, si es la Diosa, lo lleva
puesto todo el rato y anda por la plaza hacia todos los lados. Aquí se montan
las vistas rectas con trozos de esos dibujos, sin dibujar nada, como las de su
ropa de siempre (vistas_rectas.py):
- de frente: la cabeza de su vista de frente de siempre, las flores del pelo,
  el pecho, la falda, los brazos y las sandalias de sus dibujos con el traje;
- de espaldas: la melena de su vista de espaldas de siempre, y las flores, la
  falda, los brazos y las sandalias de los del traje de espaldas.
Lo que en sus dibujos se ve de un solo lado (están en diagonal) va en espejo
al otro.
También, llevando algo, de espaldas en diagonal (de frente en diagonal sí la
dibujaron: BAILE + 10 y 12 a 15).

Las posturas son las mismas que con su ropa (los nombres también, con una T
delante) y se mueven lo mismo: ver ZANCADA_S, CORRER_* y las demás tablas de
generar_granjera.py. Con la falda no se ven las piernas: el pie que va atrás
queda detrás de ella.

Cada imagen es (ancho, alto, índices, paleta BGR555) como en generar_granjera.
"""
from bg_render import bgr555

ANCHO, ALTO = 40, 50
EJE = 39            # el espejo: x pasa a EJE - x


def rgb(v):
    return tuple(bytes(bgr555(v))[:3])


def a15(c):
    r, g, b = (min(31, max(0, round(v * 31 / 255))) for v in c)
    return (r | g << 5 | b << 10) or 1


def pieza(img, filas):
    """{(x, y): color} de los píxeles de filas: {y: [(x0, x1), ...]}, los dos
    incluidos."""
    w, h, pix, clut = img
    out = {}
    for y, tramos in filas.items():
        for x0, x1 in tramos:
            for x in range(x0, x1 + 1):
                v = pix[y * w + x]
                if v < len(clut) and clut[v]:
                    out[(x, y)] = clut[v]
    return out


def mueve(p, dx=0, dy=0):
    return {(x + dx, y + dy): v for (x, y), v in p.items()}


def espejo(p):
    return {(EJE - x, y): v for (x, y), v in p.items()}


def sombra(p, factor):
    return {q: a15([c * factor for c in rgb(v)]) for q, v in p.items()}


def junta(*capas):
    """Las capas, una encima de otra (la última, delante de todas)."""
    out = {}
    for c in capas:
        out.update(c)
    return out


def a_imagen(p):
    """La imagen de una figura, con su paleta: los colores que lleva (si son más
    de 255, los más parecidos entre sí se juntan)."""
    colores = {}
    for v in p.values():
        colores[v] = colores.get(v, 0) + 1
    pasa = {v: v for v in colores}
    while len(colores) > 255:
        orden = sorted(colores)
        _, _, a, b = min((sum((i - j) ** 2 for i, j in zip(rgb(a), rgb(b))), colores[a] + colores[b], a, b)
                         for k, a in enumerate(orden) for b in orden[k + 1:])
        if colores[a] < colores[b]:
            a, b = b, a
        colores[a] += colores.pop(b)
        pasa = {k: a if v == b else v for k, v in pasa.items()}
    clut = [0] + sorted(colores)
    clut += [0] * (256 - len(clut))
    indice = {v: i for i, v in enumerate(clut) if v}
    pix = bytes(indice[pasa[p[(x, y)]]] if (x, y) in p else 0 for y in range(ALTO) for x in range(ANCHO))
    return ANCHO, ALTO, pix, clut


# --- Los trozos --------------------------------------------------------------
#
# (dibujo de BAILE, de 0 a 17; {fila: [(x0, x1), ...]} en ese dibujo; cuánto se
# mueve (x, y) hasta su sitio en la figura montada). De los que van a los dos
# lados, el de la derecha de la imagen de frente y el de la izquierda de
# espaldas, que son los que se ven enteros en sus dibujos: el otro, en espejo.

# De frente. La cabeza (cara, flequillo y mechones) es la de su vista de frente
# de siempre: todo hasta la barbilla, y de ahí para abajo solo los mechones y el
# cuello.
CABEZA_S = {**{y: [(8, 27)] for y in range(0, 23)},
            23: [(8, 11), (14, 21), (24, 27)], 24: [(8, 10), (15, 20), (25, 27)],
            25: [(9, 10), (15, 19), (25, 26)], 26: [(10, 10), (25, 25)]}
CABEZA_S_MUEVE = (2, 0)
# La falda: entera, del 5 (los brazos abiertos no la tapan). Por abajo asoman
# los pies a un lado: ese trozo del borde es el del otro lado, en espejo.
FALDA_S = (5, {30: [(9, 11)], 31: [(9, 14), (19, 22)], 32: [(9, 22)], 33: [(8, 23)], 34: [(8, 23)], 35: [(8, 23)],
               36: [(8, 23)], 37: [(8, 23)], 38: [(8, 23)], 39: [(10, 21)]}, (4, -1))
FALDA_S_BORDE = (5, {40: [(16, 21)], 41: [(17, 18)]}, (4, -1))
# El pecho: media corona de flores y hojas (la del lado que no tapa el brazo), y
# la otra media en espejo.
PECHO_S = (4, {25: [(6, 12)], 26: [(6, 12)], 27: [(6, 12)], 28: [(7, 12)], 29: [(6, 12)], 30: [(5, 12)],
               31: [(5, 12)]}, (7, -1))
# Las flores rojas del collar, que caen por delante del hombro.
COLLAR_S = (5, {25: [(21, 21)], 26: [(21, 23)], 27: [(20, 22)], 28: [(20, 23)]}, (4, -1))
# El brazo que cae al lado, con la pulsera y la mano.
BRAZO_S = (4, {30: [(16, 18)], 31: [(15, 17)], 32: [(15, 18)], 33: [(15, 19)], 34: [(15, 19)], 35: [(15, 19)],
               36: [(15, 20)], 37: [(15, 20)], 38: [(15, 20)], 39: [(17, 19)]}, (10, -3))
# Y con la mano por delante, llevando algo (del 10: las dos manos juntas).
BRAZO_S_LLEVA = (10, {28: [(17, 19)], 29: [(17, 18)], 30: [(17, 19)], 31: [(15, 19)], 32: [(15, 19)], 33: [(13, 19)],
                      34: [(12, 19)], 35: [(12, 17)], 36: [(12, 17)], 37: [(13, 17)], 38: [(14, 15)]}, (8, -2))
# La sandalia que se ve de frente.
PIE_S = (4, {41: [(11, 12)], 42: [(9, 14)], 43: [(9, 14)], 44: [(9, 13)]}, (12, -1))
# Las flores de la oreja: la roja, por delante del mechón; la blanca, que va
# detrás de la oreja, asoma por fuera del pelo; y las hojas, encima.
FLOR_ROJA_S = (4, {14: [(16, 16)], 15: [(16, 18)], 16: [(14, 18)], 17: [(14, 18)], 18: [(14, 18)], 19: [(12, 16)],
                   20: [(13, 16)], 21: [(13, 16)]}, (13, -1))
FLOR_BLANCA_S = (4, {16: [(19, 20)], 17: [(19, 22)], 18: [(19, 23)], 19: [(17, 23)], 20: [(17, 22)], 21: [(18, 21)],
                     22: [(17, 20)]}, (9, -1))
HOJAS_S = (4, {9: [(22, 22)], 10: [(21, 22)], 11: [(21, 22)], 12: [(19, 22)], 13: [(19, 20)], 14: [(20, 20)],
               15: [(20, 20)]}, (8, 1))

# De espaldas. La melena es la de su vista de espaldas de siempre (solo lo que
# es pelo: con el traje no lleva la mochila).
MELENA_N = {y: [(9, 34)] for y in range(0, 31)}
MELENA_N_MUEVE = (-2, 0)
# Media falda, del 1 (la del lado que no tapa el brazo), y la otra en espejo.
FALDA_N = (1, {31: [(13, 18)], 32: [(13, 19)], 33: [(13, 19)], 34: [(13, 19)], 35: [(13, 19)], 36: [(13, 19)],
               37: [(13, 17)], 38: [(13, 17)], 39: [(13, 14)]}, (7, 0))
# Lo que se ve de ella entre las puntas de la melena: su primera fila entera,
# hacia arriba y en sombra (las filas, ya en su sitio).
FALDA_N_ARRIBA, FALDA_N_ARRIBA_SOMBRA = range(26, 31), 0.8
BRAZO_N = (1, {28: [(5, 6)], 29: [(4, 7)], 30: [(4, 7)], 31: [(3, 7)], 32: [(2, 7)], 33: [(1, 5)], 34: [(1, 6)],
               35: [(1, 6)], 36: [(2, 5)]}, (6, 0))
# Los dos brazos corriendo, como en su carrera de siempre: el que viene hacia la
# cámara, entero, y del otro la mano, que asoma por el pelo. En el medio paso,
# los del 7, y en la zancada, los del 6, más abiertos.
BRAZOS_N_CORRE = {
    1: ((7, {28: [(5, 8)], 29: [(5, 8)], 30: [(3, 7)], 31: [(2, 8)], 32: [(2, 7)], 33: [(2, 6)], 34: [(2, 6)],
             35: [(3, 5)]}, (3, 0)),
        (7, {27: [(24, 25)], 28: [(24, 25)], 29: [(22, 25)], 30: [(22, 24)]}, (4, 0))),
    2: ((6, {26: [(6, 8)], 27: [(2, 8)], 28: [(1, 8)], 29: [(1, 8)], 30: [(1, 7)], 31: [(2, 5)], 32: [(4, 4)]}, (4, 1)),
        (6, {25: [(27, 30)], 26: [(27, 30)], 27: [(27, 30)], 28: [(27, 30)], 29: [(26, 29)]}, (1, 1))),
}
# Llevando algo, de los brazos solo asoman los codos, como con su ropa.
CODO_N = (1, {28: [(5, 6)], 29: [(5, 7)]}, (6, 0))
# La sandalia, por detrás, y el tobillo (la fila de piel de encima).
PIE_N = (6, {40: [(12, 16)], 41: [(12, 16)]}, (2, 0))
TOBILLO_N = (6, {40: [(14, 16)]}, (2, -1))
FLOR_N = (1, {9: [(2, 2)], 10: [(2, 3)], 11: [(1, 3)], 12: [(2, 3)], 13: [(1, 3)], 14: [(1, 3)], 15: [(2, 3)],
              16: [(2, 3)], 17: [(2, 5)], 18: [(2, 6)], 19: [(3, 5)], 20: [(3, 5)]}, (6, 0))
HOJAS_N = (1, {10: [(7, 7)], 11: [(7, 7)], 12: [(6, 6)], 13: [(6, 6)], 15: [(5, 5)]}, (6, 0))

# Al agacharse (corriendo de frente), la falda pierde las filas de en medio que
# haga falta, desde esta (son todas iguales de anchas), y su borde baja la mitad
# de lo que baja la cintura: tapa parte del pie, como la falda de verdad.
FALDA_CORTE = 33

# Llevando algo, de espaldas en diagonal: sus dibujos de pie y de andar (1 y 6 a
# 9) con el brazo que adelanta en el 6, que es como el de llevar algo con su
# ropa. {dibujo: (lo que se quita: su antebrazo, y la mano del otro lado si
# asoma; cuánto se mueve de lado el brazo del 6; si lleva debajo la falda del 6,
# donde su brazo la tapaba)}.
BRAZO_NW = {26: [(6, 8)], 27: [(2, 8)], 28: [(1, 10)], 29: [(1, 7)], 30: [(1, 6)], 31: [(2, 5)], 32: [(4, 4)]}
FALDA_NW = {30: [(9, 14)], 31: [(8, 14)], 32: [(8, 15)], 33: [(8, 16)], 34: [(8, 16)], 35: [(8, 16)], 36: [(8, 16)],
            37: [(10, 16)], 38: [(10, 16)]}
FALDA_NW_MUEVE = -4
LLEVA_NW = {
    1: ({29: [(4, 4)], 30: [(4, 7)], 31: [(3, 7)], 32: [(2, 7)], 33: [(1, 6)], 34: [(1, 6)], 35: [(1, 6)],
         36: [(2, 5)]}, -4, False),
    6: ({25: [(27, 31)], 26: [(27, 31)], 27: [(27, 31)], 28: [(27, 31)], 29: [(26, 31)]}, 0, False),
    7: ({28: [(5, 5)], 29: [(5, 6)], 30: [(3, 8)], 31: [(2, 7)], 32: [(2, 7)], 33: [(2, 6)], 34: [(2, 6)],
         35: [(3, 5)]}, -2, False),
    8: ({30: [(6, 7)], 31: [(6, 9)], 32: [(6, 9)], 33: [(5, 9)], 34: [(5, 9)], 35: [(5, 9)], 36: [(5, 9)],
         37: [(6, 9)], 38: [(6, 8)]}, -3, True),
    9: ({30: [(8, 11)], 31: [(7, 11)], 32: [(7, 11)], 33: [(7, 11)], 34: [(7, 12)], 35: [(7, 12)], 36: [(7, 12)],
         37: [(8, 10)], 38: [(8, 8)]}, -1, True),
}
LLEVA_NW_MANO = {7: {27: [(24, 27)], 28: [(23, 27)], 29: [(22, 27)], 30: [(22, 27)]}}
# Estas van corridas a la derecha para que quepa el brazo.
LLEVA_NW_CORRIDA = 4

# Al coger o dejar algo, lo que se agacha (medio y del todo).
AGACHADA = {1: 2, 2: 4}


def trozo(baile, que):
    n, filas, (dx, dy) = que
    return mueve(pieza(baile[n], filas), dx, dy)


def dos(p):
    """El trozo y su espejo."""
    return junta(espejo(p), p)


def es_pelo(v):
    r, g, b = rgb(v)
    return g > b + 25 and r > b + 25 and g > r * 0.85


def quita(p, filas):
    fuera = {(x, y) for y, tramos in filas.items() for a, b in tramos for x in range(a, b + 1)}
    return {q: v for q, v in p.items() if q not in fuera}


def entera(img):
    return pieza(img, {y: [(0, img[0] - 1)] for y in range(img[1])})


def agachada(p, baja):
    """La figura con lo de encima de FALDA_CORTE bajado, y la falda sin las
    filas que sobran: los pies no se mueven."""
    out = {(x, y): v for (x, y), v in p.items() if y >= FALDA_CORTE + baja}
    out.update({(x, y + baja): v for (x, y), v in p.items() if y < FALDA_CORTE})
    return out


def llevando_nw(baile, n, baja=0):
    """El dibujo n de espaldas en diagonal, llevando algo (ver LLEVA_NW)."""
    fuera, dx, con_falda = LLEVA_NW[n]
    cuerpo = quita(quita(entera(baile[n]), fuera), LLEVA_NW_MANO.get(n, {}))
    falda = mueve(pieza(baile[6], FALDA_NW), FALDA_NW_MUEVE) if con_falda else {}
    p = junta(agachada(junta(falda, cuerpo), baja), mueve(pieza(baile[6], BRAZO_NW), dx, baja))
    return mueve(p, LLEVA_NW_CORRIDA)


def falda_agachada(falda, baja):
    borde = baja // 2
    quita = baja - borde
    out = {(x, y + baja): v for (x, y), v in falda.items() if y < FALDA_CORTE}
    out.update({(x, y + borde): v for (x, y), v in falda.items() if y >= FALDA_CORTE + quita})
    return out


class Figura:
    """Sus trozos en una vista, ya en su sitio, y cómo se juntan en cada
    postura. Lados: 0, la izquierda de la imagen; 1, la derecha."""

    def pies(self, atras=None, sube=0, dentro=0, oscuro=None, delante=0):
        """Los dos pies: el del lado atras sube, se mete hacia el centro y se
        oscurece; el otro baja delante píxeles."""
        out = {}
        for lado in (0, 1):
            p = self.pie[lado]
            if atras is None:
                q = p
            elif lado == atras:
                q = mueve(sombra(p, oscuro), dentro if lado == 0 else -dentro, -sube)
            else:
                # La pierna se alarga: su primera fila, repetida.
                q = mueve(p, 0, delante)
                alto = min(y for _, y in p)
                q.update({(x, y + k): v for (x, y), v in p.items() if y == alto for k in range(delante)})
            out = junta(q, out) if lado == atras else junta(out, q)
        return out

    def brazos_al_andar(self, lado, sube, dentro, baja, fuera, oscuro):
        """(por detrás del cuerpo, por delante): el del lado del pie de delante
        va al fondo, y el otro viene hacia la cámara, estirado desde el hombro."""
        fondo = mueve(sombra(self.brazo[lado], oscuro), dentro if lado == 0 else -dentro, -sube)
        quieto = self.brazo[1 - lado]
        movido = mueve(quieto, -fuera if lado == 1 else fuera, baja)
        hombro = min(y for _, y in movido)
        return fondo, junta({q: v for q, v in quieto.items() if q[1] < hombro}, movido)


class Frente(Figura):
    def __init__(self, baile, vista):
        t = lambda que: trozo(baile, que)
        cabeza = mueve(pieza(vista, CABEZA_S), *CABEZA_S_MUEVE)
        self.cabeza = junta(dos(t(FLOR_BLANCA_S)), cabeza, dos(t(HOJAS_S)), dos(t(FLOR_ROJA_S)))
        self.falda = junta(t(FALDA_S), dos(t(FALDA_S_BORDE)))
        self.pecho = junta(dos(t(PECHO_S)), dos(t(COLLAR_S)))
        self.brazo = (espejo(t(BRAZO_S)), t(BRAZO_S))
        self.lleva = dos(t(BRAZO_S_LLEVA))
        self.pie = (espejo(t(PIE_S)), t(PIE_S))

    def monta(self, pies, fondo, cerca, baja=0):
        """baja: lo que se agacha. Los brazos van en su sitio."""
        return junta(pies, fondo, falda_agachada(self.falda, baja), mueve(self.pecho, 0, baja), cerca,
                     mueve(self.cabeza, 0, baja))


class Espaldas(Figura):
    def __init__(self, baile, vista):
        t = lambda que: trozo(baile, que)
        self.melena = {q: v for q, v in mueve(pieza(vista, MELENA_N), *MELENA_N_MUEVE).items() if es_pelo(v)}
        self.flores, self.hojas = dos(t(FLOR_N)), dos(t(HOJAS_N))
        falda = dos(t(FALDA_N))
        primera = min(y for _, y in falda)
        arriba = {(x, y): v for (x, yy), v in falda.items() if yy == primera for y in FALDA_N_ARRIBA}
        self.falda = junta(sombra(arriba, FALDA_N_ARRIBA_SOMBRA), falda)
        self.brazo = (t(BRAZO_N), espejo(t(BRAZO_N)))
        self.codos = dos(t(CODO_N))
        self.corre = {k: (t(a), t(b)) for k, (a, b) in BRAZOS_N_CORRE.items()}
        pie = junta(t(TOBILLO_N), t(PIE_N))
        self.pie = (pie, espejo(pie))

    def monta(self, pies, fondo, cerca, baja=0):
        return junta(pies, fondo, falda_agachada(self.falda, baja), cerca,
                     mueve(junta(self.flores, self.melena, self.hojas), 0, baja))


def vistas_traje(baile, vistas, m):
    """{nombre: imagen}. baile: sus 18 dibujos con el traje; vistas: las rectas
    con su ropa de siempre (vistas_rectas de generar_granjera); m: las tablas de
    generar_granjera, que dicen cuánto se mueve en cada paso."""
    import vistas_rectas as vr
    s, n = Frente(baile, vistas["S"]), Espaldas(baile, vistas["N"])
    quietos = junta(*s.brazo)
    v = {"TS": s.monta(s.pies(), {}, quietos), "TSL": s.monta(s.pies(), {}, s.lleva),
         "TN": n.monta(n.pies(), {}, junta(*n.brazo)), "TNL": n.monta(n.pies(), {}, n.codos)}
    # Agachándose un poco a coger o a dejar algo.
    for k, baja in AGACHADA.items():
        v["TS_ag%d" % k] = s.monta(s.pies(), {}, mueve(s.lleva, 0, baja), baja=baja)
        v["TN_ag%d" % k] = n.monta(n.pies(), {}, mueve(n.codos, 0, baja), baja=baja)
        v["TB1_ag%d" % k] = llevando_nw(baile, 1, baja)
    for k in LLEVA_NW:
        v["TB%dL" % k] = llevando_nw(baile, k)
    for lado, letra in ((0, "a"), (1, "b")):
        for k in (1, 2):
            pies = s.pies(1 - lado, m.ZANCADA_S[k], m.ZANCADA_DENTRO_S[k], m.PIE_ATRAS_SOMBRA)
            brazos = (lado, vr.BALANCEO_SUBE[k], vr.BALANCEO_DENTRO[k], vr.BALANCEO_BAJA[k], vr.BALANCEO_FUERA[k],
                      vr.BRAZO_SOMBRA)
            v["TS_%s%d" % (letra, k)] = s.monta(pies, *s.brazos_al_andar(*brazos), baja=m.ENCOGE_S[k])
            e = m.ENCOGE_S_LLEVAR[k]
            v["TS_%s%dL" % (letra, k)] = s.monta(pies, {}, mueve(s.lleva, 0, e), baja=e)
            pies = n.pies(1 - lado, k, 0, m.PIE_ATRAS_SOMBRA, delante=1)
            v["TN_%s%d" % (letra, k)] = n.monta(pies, *n.brazos_al_andar(*brazos))
            e = m.ENCOGE_N_LLEVAR[k]
            v["TN_%s%dL" % (letra, k)] = n.monta(pies, {}, mueve(n.codos, 0, e), baja=e)
    for lado, letra in ((0, "c"), (1, "d")):
        for k in (1, 2):
            pies = s.pies(1 - lado, m.CORRER_PIE_S[k], m.CORRER_PIE_DENTRO_S[k], m.CORRER_PIE_SOMBRA)
            _, _, baja, fuera = m.CORRER_BRAZO[k]
            cerca = mueve(s.brazo[1 - lado], fuera if lado == 0 else -fuera, baja)
            v["TS_%s%d" % (letra, k)] = s.monta(pies, {}, cerca, baja=m.CABEZA_CORRER["S_c%d" % k])
            v["TS_%s%dL" % (letra, k)] = s.monta(pies, {}, mueve(s.lleva, 0, m.BAJA_BRAZOS_LLEVAR["S_c%dL" % k]),
                                                 baja=m.CABEZA_CORRER["S_c%dL" % k])
            pies = n.pies(1 - lado, m.CORRER_PIE[k], m.CORRER_PIE_DENTRO[k], m.PIE_ATRAS_SOMBRA,
                          delante=m.CORRER_ALARGA_N)
            brazos = junta(*n.corre[k])
            v["TN_%s%d" % (letra, k)] = n.monta(pies, {}, espejo(brazos) if lado == 0 else brazos)
            v["TN_%s%dL" % (letra, k)] = n.monta(pies, {}, n.codos)
    v["TS_cm"] = s.monta(s.pies(), {}, quietos, baja=m.CABEZA_CORRER["S_cm"])
    v["TS_cmL"] = s.monta(s.pies(), {}, mueve(s.lleva, 0, m.BAJA_BRAZOS_LLEVAR["S_cmL"]),
                          baja=m.CABEZA_CORRER["S_cmL"])
    v["TN_cm"], v["TN_cmL"] = v["TN"], v["TNL"]
    return {k: a_imagen(p) for k, p in v.items()}
