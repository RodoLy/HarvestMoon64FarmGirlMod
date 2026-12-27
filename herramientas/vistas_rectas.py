"""Vistas de Claire que BTN no trae: de frente andando, de espaldas y de perfil.

BTN solo la dibuja en diagonal (salvo unas poses de frente en las reacciones).
Aquí se montan las vistas rectas con trozos de sus dibujos reales:
  - frente: la pose de frente del grupo de reacciones 0x313817c (imagen 2);
    para andar se mueven las botas y las manos;
  - espaldas: el pelo y la mochila de su diagonal de espaldas, hechos
    simétricos, sobre las piernas de la pose de frente;
  - perfil: ver perfil().
Cada imagen es (ancho, alto, índices, paleta BGR555) como en generar_granjera.
"""
from bg_render import bgr555

GRUPO_FRENTE = 0x313817C
FRENTE = 2


def rgb(clut, v):
    return tuple(bytes(bgr555(clut[v]))[:3]) if v < len(clut) and clut[v] else None


def transparente(clut):
    return clut.index(0) if 0 in clut else 0


def a_filas(img):
    w, h, pix, clut = img
    return [list(pix[y * w:(y + 1) * w]) for y in range(h)]


def de_filas(filas, clut):
    h, w = len(filas), len(filas[0])
    return w, h, bytes(v for f in filas for v in f), clut


def cercano(clut, color, cache):
    """Índice de la paleta con el color más parecido (sin el transparente)."""
    if color in cache:
        return cache[color]
    mejor, md = 0, 1 << 30
    for i in range(len(clut)):
        c = rgb(clut, i)
        if c is None:
            continue
        dd = sum((a - b) ** 2 for a, b in zip(c, color))
        if dd < md:
            mejor, md = i, dd
    cache[color] = mejor
    return mejor


def es_bota(c):
    return c is not None and c[0] > 120 and c[1] < 90 and c[2] < 90


def es_guante(c):
    return c is not None and min(c) > 170


def es_pelo(c):
    return c is not None and c[0] > 120 and c[1] > 110 and c[2] < 110 and c[0] - c[2] > 60


def es_naranja(c):
    return c is not None and c[0] > 150 and 60 < c[1] < 160 and c[2] < 60


def piezas(filas, clut, prueba, zona):
    """Píxeles (x, y) que cumplen prueba dentro de zona (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = zona
    return [(x, y) for y in range(y0, y1) for x in range(x0, x1)
            if prueba(rgb(clut, filas[y][x]))]


def cercano_tono(clut, color, original, cache):
    """Como cercano, pero un color con tono (rojo, azul...) se queda con uno
    de su tono: al oscurecer mucho la bota de atrás, su suela roja oscura
    daba negro (8, 8, 8) y salía una raya negra debajo del pie."""
    if max(original) - min(original) < 40:
        return cercano(clut, color, cache)
    dom = original.index(max(original))
    clave = (color, dom)
    if clave not in cache:
        mejor, md = None, 1 << 30
        for i in range(len(clut)):
            c = rgb(clut, i)
            if c is None or max(c) - min(c) < 25 or c.index(max(c)) != dom:
                continue
            dd = sum((a - b) ** 2 for a, b in zip(c, color))
            if dd < md:
                mejor, md = i, dd
        cache[clave] = mejor if mejor is not None else cercano(clut, color, {})
    return cache[clave]


def mover(filas, clut, pix, dy, dx=0, rellenar_arriba=True, detras=False, sombra=None, tono=False):
    """Mueve un grupo de píxeles; lo que deja al bajar se rellena con el
    color que tenía encima (la pierna), lo demás queda transparente. Con
    detras, solo se pinta donde no hay nada (va por detrás del cuerpo); con
    sombra, sus colores se oscurecen (el color más parecido de la paleta; con
    tono, de su mismo tono: cercano_tono)."""
    t = transparente(clut)
    h, w = len(filas), len(filas[0])
    vals = {(x, y): filas[y][x] for x, y in pix}
    if sombra is not None:
        cache = {}
        for k, v in vals.items():
            c = rgb(clut, v)
            if c is not None:
                oscuro = tuple(int(n * sombra) for n in c)
                vals[k] = cercano_tono(clut, oscuro, c, cache) if tono else cercano(clut, oscuro, cache)
    for x, y in pix:
        filas[y][x] = t
    if dy > 0 and rellenar_arriba:
        cols = {}
        for x, y in pix:
            cols.setdefault(x, []).append(y)
        for x, ys in cols.items():
            top = min(ys)
            arriba = filas[top - 1][x] if top > 0 else t
            if arriba != t:
                for k in range(dy):
                    if 0 <= top + k < h:
                        filas[top + k][x] = arriba
    for (x, y), v in vals.items():
        if 0 <= y + dy < h and 0 <= x + dx < w and (not detras or filas[y + dy][x + dx] == t):
            filas[y + dy][x + dx] = v


def margen(img, arriba=1, abajo=2, lados=0):
    w, h, pix, clut = img
    t = transparente(clut)
    filas = a_filas(img)
    filas = [[t] * lados + f + [t] * lados for f in filas]
    nw = w + 2 * lados
    filas = [[t] * nw for _ in range(arriba)] + filas + [[t] * nw for _ in range(abajo)]
    return filas


def es_azul(c):
    return c is not None and c[2] > c[0] + 30


def botas(filas, clut):
    """(izquierda, derecha): todo lo opaco desde donde empiezan las botas
    (con su contorno), partido por el centro."""
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    y0 = min(y for y in range(H * 3 // 4, H) for x in range(W) if es_bota(rgb(clut, filas[y][x])))
    y0 -= 1
    cx = W // 2
    izq = [(x, y) for y in range(y0, H) for x in range(cx) if filas[y][x] != t]
    der = [(x, y) for y in range(y0, H) for x in range(cx, W) if filas[y][x] != t]
    return izq, der


def manos(filas, clut):
    """(izquierda, derecha): el guante blanco (el de más abajo de cada lado)
    y su contorno oscuro."""
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    out = []
    for xa, xb in ((0, 7), (W - 7, W)):
        blanco = [(x, y) for y in range(H // 2, H * 5 // 6) for x in range(xa, xb)
                  if es_guante(rgb(clut, filas[y][x]))]
        if not blanco:
            out.append([])
            continue
        abajo = max(y for _, y in blanco)
        g = {(x, y) for x, y in blanco if y >= abajo - 5}
        # El sombreado gris del guante también es guante: si no, al mover
        # la mano se quedaba atrás y salía una raya gris en zigzag.
        def gris(q):
            c = rgb(clut, filas[q[1]][q[0]])
            return c is not None and (es_guante(c) or sum(c) > 200 and abs(c[0] - c[1]) < 20
                    and abs(c[1] - c[2]) < 30)
        # Solo en su lado del cuerpo: pegado al guante está el dobladillo
        # gris del pantalón, que no se mueve con la mano.
        for _ in range(3):
            g |= {(x + dx, y + dy) for x, y in g for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                  if xa <= x + dx < xb and 0 <= y + dy <= abajo + 1 and gris((x + dx, y + dy))}
        borde = set()
        for x, y in g:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if q in g or not (0 <= q[0] < W and 0 <= q[1] < H):
                        continue
                    v = filas[q[1]][q[0]]
                    c = rgb(clut, v)
                    if v != t and c is not None and sum(c) < 300:
                        borde.add(q)
        out.append(sorted(g | borde))
    return out


# Por fuerza del paso: cuánto sube la mano del brazo que va al fondo y cuánto
# baja y se abre la del brazo que viene hacia la cámara.
MANO_SUBE = {1: 4, 2: 7}
MANO_ABRE = {1: 0, 2: 1}
MANO_BAJA = {1: 1, 2: 2}
MANO_FUERA = {1: 1, 2: 2}
# Lo oscura que queda la mano del fondo (en sombra, como la del chico).
MANO_SOMBRA = 0.66


def sombrear(filas, clut, pix, factor=MANO_SOMBRA):
    """Oscurece los píxeles pix (la mano que queda al fondo)."""
    cache = {}
    t = transparente(clut)
    for x, y in pix:
        if 0 <= y < len(filas) and 0 <= x < len(filas[0]) and filas[y][x] != t:
            c = rgb(clut, filas[y][x])
            if c is not None:
                filas[y][x] = cercano(clut, tuple(int(v * factor) for v in c), cache)


def paso(img, lado, fuerza=2, con_manos=True, baja=1, detras=False, sombra=None, dentro=0, tono=False):
    """Pose de paso de frente/espaldas: lado 0 = pie izquierdo (de la imagen)
    delante, 1 = derecho. El pie de delante baja (baja píxeles; la pierna se
    alarga, ver mover), el de detrás sube; la mano de ese lado sube al fondo
    y la otra viene hacia la cámara. Con dentro, el pie de detrás se corre
    también ese número de píxeles hacia el centro (corriendo, se esconde
    detrás de la otra pierna, como el del chico)."""
    w, h, pix, clut = img
    filas = margen(img, lados=1)  # sitio para la mano que se abre
    t = transparente(clut)
    mano_i, mano_d = manos(filas, clut) if con_manos else ([], [])
    # Las manos se guardan y se quitan antes de mover las botas (al bajar, la
    # de delante llega a la altura de las botas y se iba con ellas) y se
    # vuelven a pintar al final, encima.
    valores = {(x, y): filas[y][x] for x, y in mano_i + mano_d}
    for x, y in valores:
        filas[y][x] = t
    bota_i, bota_d = botas(filas, clut)
    # Sin con_manos, los puños del dibujo de frente se quedan donde están:
    # con la bota de atrás subiendo 3 o más, la parte de abajo del puño
    # caía en lo que se movía con ella y se llevaba media mano (luego
    # espaldas() tomaba la camisa por la mano y le ponía el brazo a la
    # altura del hombro).
    if not con_manos:
        quietos = {q for lado_m in manos(filas, clut) for q in lado_m}
        bota_i = [q for q in bota_i if q not in quietos]
        bota_d = [q for q in bota_d if q not in quietos]
    delante, bota_atras = (bota_i, bota_d) if lado == 0 else (bota_d, bota_i)
    mover(filas, clut, bota_atras, -fuerza, dx=-dentro if lado == 0 else dentro, detras=detras, sombra=sombra,
          tono=tono)
    mover(filas, clut, delante, baja)
    if con_manos:
        # Balanceo de brazos como el chico, con profundidad: en el lado del
        # pie que baja (el que viene hacia la cámara de frente; de espaldas,
        # el que se queda atrás) el brazo va al fondo: la mano sube hasta el
        # hombro y queda en sombra. La otra mano viene hacia la cámara: baja
        # y se abre hacia fuera, clara.
        sube, abre = MANO_SUBE[fuerza], MANO_ABRE[fuerza]
        baja, fuera = MANO_BAJA[fuerza], MANO_FUERA[fuerza]
        fondo, cerca, signo = (mano_i, mano_d, 1) if lado == 0 else (mano_d, mano_i, -1)
        H, W = len(filas), len(filas[0])
        cache = {}
        for grupo, dx, dy, sombra in ((fondo, -signo * abre, -sube, True),
                                      (cerca, signo * fuera, baja, False)):
            for x, y in grupo:
                X, Y = x + dx, y + dy
                if not (0 <= X < W and 0 <= Y < H):
                    continue
                v = valores[(x, y)]
                if sombra:
                    c = rgb(clut, v)
                    if c is not None:
                        v = cercano(clut, tuple(int(k * MANO_SOMBRA) for k in c), cache)
                filas[Y][X] = v
    return de_filas(filas, clut)


# Brazos abiertos como el chico: de frente él lleva las manos separadas del
# cuerpo; el dibujo de frente de BTN las trae pegadas al peto. Cada brazo se
# separa hacia fuera, poco en el hombro y BRAZO_ABRE píxeles en la mano.
BRAZO_ABRE = 2


def tiene_punos(filas, clut):
    """¿Lleva los puños blancos del dibujo de frente (a los lados, abajo)?"""
    return any(lado for lado in manos(filas, clut)
               if any(es_guante(rgb(clut, filas[y][x])) and y > len(filas) * 2 // 3 for x, y in lado))


def abrir_brazos(img, abre=BRAZO_ABRE):
    filas = margen(img, arriba=0, abajo=0, lados=abre)
    clut = img[3]
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    def es_brazo(c):
        return c is not None and not es_pelo(c) and not es_bota(c) and not es_naranja(c)

    for lado in (0, 1):
        def fuera_del_peto(y):
            azul = [x for x in range(W) if es_azul(rgb(clut, filas[y][x]))]
            if not azul:
                return None
            return range(0, min(azul)) if lado == 0 else range(max(azul) + 1, W)
        # La mano: el último bloque de filas con guante blanco de ese lado.
        con_guante = [y for y in range(H // 2, H) if (r := fuera_del_peto(y)) is not None
                      and any(es_guante(rgb(clut, filas[y][x])) for x in r)]
        if not con_guante:
            continue
        mano_abajo = max(con_guante)
        mano_arriba = mano_abajo
        while mano_arriba - 1 in con_guante:
            mano_arriba -= 1
        # El brazo, de debajo del pelo (el pelo que cae por los hombros no se
        # mueve) a la mano.
        con_pelo = [y for y in range(H // 2, mano_abajo) if (r := fuera_del_peto(y)) is not None
                    and any(es_pelo(rgb(clut, filas[y][x])) for x in r)]
        y0 = max(con_pelo) + 1 if con_pelo else mano_arriba
        for y in range(y0, min(H, mano_abajo + 2)):
            r = fuera_del_peto(y)
            if r is None:
                continue
            borde = r[-1] + 1 if lado == 0 else r[0] - 1
            if y >= mano_arriba:
                k = abre
            else:
                k = max(1, round(abre * (y - y0 + 1) / max(1, mano_arriba - y0 + 1)))
            xs = range(0, borde) if lado == 0 else range(borde + 1, W)
            brazo = [x for x in xs if filas[y][x] != t and es_brazo(rgb(clut, filas[y][x]))]
            if not brazo:
                continue
            vals = {x: filas[y][x] for x in brazo}
            for x in brazo:
                filas[y][x] = t
            for x, v in vals.items():
                X = x - k if lado == 0 else x + k
                if 0 <= X < W and filas[y][X] == t:
                    filas[y][X] = v
    return de_filas(filas, clut)


# Guantes de pie: los de su propio dibujo en diagonal (el tamaño que tienen
# ahí), pegados al final de cada brazo y un poco hacia fuera, como el chico,
# que de frente y de espaldas lleva las manos separadas del cuerpo.
GUANTE_FRENTE = (1, (17, 33, 22, 37))     # imagen, caja x0, y0, x1, y1 (mano derecha)
GUANTE_ESPALDAS = (0, (1, 32, 6, 37))     # mano izquierda, vista por detrás
GUANTE_FUERA = 1


def guante_de(img, caja):
    """Los píxeles del guante dentro de caja: [(dx, dy, valor)] desde su
    esquina de arriba a la izquierda. Solo blanco y grises (sin la piel, el
    peto ni las botas)."""
    w, h, pix, clut = img
    x0, y0, x1, y1 = caja
    out = []
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            c = rgb(clut, pix[y * w + x])
            if c is None or max(c) - min(c) >= 40 or sum(c) < 120:
                continue
            out.append((x - x0, y - y0, c))
    return out


def espejo_guante(g):
    ancho = max(dx for dx, _, _ in g)
    return [(ancho - dx, dy, c) for dx, dy, c in g]


# Balanceo de brazos al andar de frente y de espaldas: la mano del brazo que
# va al fondo sube un poco, detrás del cuerpo y en sombra; la otra viene
# hacia la cámara junto a la cadera. Por fuerza del paso (1 = medio paso,
# 2 = zancada, 3 = zancada corriendo). El chico (fotogramas 16/17 de frente,
# 36/37 de espaldas) sube la de atrás hasta el hombro, pero en ella se veía
# como si levantara la mano (ver BALANCEO_ASOMA), y la de delante, al bajar
# 2 o 3, le llegaba a las botas: es más baja de cintura que él.
BALANCEO_SUBE = {1: 1, 2: 2, 3: 3}
BALANCEO_DENTRO = {1: 0, 2: 1, 3: 1}
BALANCEO_BAJA = {1: 1, 2: 1, 3: 1}
BALANCEO_FUERA = {1: 0, 2: 1, 3: 2}
# Columnas de la mano del fondo que pueden quedar detrás del pelo o el cuerpo.
BALANCEO_TAPADA = 2
# Antes la mano del fondo subía 4 y 8 píxeles (como la del chico) y se corría
# hacia fuera hasta asomar entera: al chico se le ve al lado del hombro, pero
# ella tiene la melena ancha y la mano le quedaba fuera, a la altura de la
# barbilla, como si la levantara. Ahora sube poco y se queda detrás del
# cuerpo y del pelo.
BALANCEO_ASOMA = False


# El brazo sigue al guante al bracear (de frente): en la 0.5.22 solo se movía
# el guante y la manga se quedaba quieta. Al chico, el brazo que va atrás se
# le oscurece entero (manga incluida) y sube con la mano. Ahora el brazo gira
# desde el hombro: su final va adonde va la mano (el de atrás se acorta y
# queda en sombra; el de delante se abre y se alarga), y el codo, a medio
# camino.
BRAZO_SOMBRA = MANO_SOMBRA


def es_de_brazo(c):
    """Manga (cuadros rojos, rosas y blancos, con su contorno) o piel del
    brazo: lo que no es peto, pelo, tirante ni mochila."""
    return (c is not None and not es_azul(c) and not es_pelo(c) and not es_rubio(c)
            and not es_marron_naranja(c))


def mover_brazo(filas, clut, lado, final, dx, dy, sombra=None):
    """Gira el brazo de un lado (0 = izquierda de la imagen) desde el hombro:
    su final (x, y) se mueve (dx, dy) y cada fila, en proporción a lo lejos
    que está del hombro. Con sombra, el brazo entero se oscurece (va al
    fondo). Se pinta solo donde no hay nada (por detrás del pelo y del
    peto)."""
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    fx, fy = final
    # El tronco empieza en los hombros: la primera fila con tirante de la
    # mochila (con el azul del peto no: los ojos también son azules).
    tronco = next((y for y in range(H) if any(es_marron_naranja(rgb(clut, v)) for v in filas[y])), None)
    if tronco is None or fy <= tronco:
        return
    brazo = {}
    for y in range(tronco, fy + 1):
        cuerpo = [x for x in range(W) if es_azul(rgb(clut, filas[y][x])) or es_marron_naranja(rgb(clut, filas[y][x]))]
        if lado == 0:
            xs = range(0, min(cuerpo) if cuerpo else W // 2)
        else:
            xs = range(max(cuerpo) + 1 if cuerpo else W // 2, W)
        for x in xs:
            v = filas[y][x]
            if v != t and es_de_brazo(rgb(clut, v)):
                brazo[(x, y)] = v
    if not brazo:
        return
    hombro = min(y for _, y in brazo)
    largo = fy - hombro
    if largo <= 0:
        return
    cache = {}
    if sombra is not None:
        for q, v in brazo.items():
            c = rgb(clut, v)
            brazo[q] = cercano(clut, tuple(int(n * sombra) for n in c), cache)
    for (x, y) in brazo:
        filas[y][x] = t
    por_fila = {}
    for (x, y), v in brazo.items():
        por_fila.setdefault(y, {})[x] = v
    # Cada fila de destino toma la fila del brazo que le toca (así, al
    # alargarse, no quedan huecos; al acortarse, las de abajo tapan).
    for Y in range(hombro, fy + dy + 1):
        k = (Y - hombro) / max(1, largo + dy)
        y = hombro + round(k * largo)
        desp = round(dx * k)
        for x, v in por_fila.get(y, {}).items():
            X = x + desp
            if 0 <= X < W and 0 <= Y < H and filas[Y][X] == t:
                filas[Y][X] = v


def piezas_brazos(img):
    """{0: {(x, y): valor}, 1: {...}}: los brazos enteros (manga, piel y
    guante, con su contorno) de una vista de frente de pie con guantes, a
    cada lado: desde los hombros (la primera fila con tirante) hasta encima
    de las botas, lo que queda fuera de las columnas del peto (las de todo
    el tronco: fila a fila, a la altura de los hombros el peto aún no llega
    al centro y se llevaba el cuello) y no es pelo ni tirante; desde donde
    empieza el guante, todo (algún píxel claro del guante parece rubio)."""
    w, h, pix, clut = img
    filas = a_filas(img)
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    izq, der = botas(filas, clut)
    hasta = min(y for _, y in izq + der)
    tronco = next(y for y in range(H) if any(es_marron_naranja(rgb(clut, v)) for v in filas[y]))
    x0, x1 = peto_columnas(img)
    out = {0: {}, 1: {}}
    for lado, xs in ((0, range(0, x0)), (1, range(x1 + 1, W))):
        blancos = [y for y in range(tronco, hasta) for x in xs if es_guante(rgb(clut, filas[y][x]))]
        guante = min(blancos) if blancos else hasta
        for y in range(tronco, hasta):
            for x in xs:
                c = rgb(clut, filas[y][x])
                if filas[y][x] == t or c is None:
                    continue
                if y >= guante or not (es_pelo(c) or es_rubio(c) or es_marron_naranja(c) or es_naranja(c)):
                    out[lado][(x, y)] = filas[y][x]
    return out


def peto_columnas(img):
    """(primera, última) columna del peto (el azul) entre los hombros y las
    botas."""
    w, h, pix, clut = img
    filas = a_filas(img)
    izq, der = botas(filas, clut)
    hasta = min(y for _, y in izq + der)
    tronco = next(y for y in range(len(filas)) if any(es_marron_naranja(rgb(clut, v)) for v in filas[y]))
    xs = [x for y in range(tronco, hasta) for x in range(len(filas[0])) if es_azul(rgb(clut, filas[y][x]))]
    return min(xs), max(xs)


def girar_tronco(filas, clut, hacia, gira, sombra=None):
    """El tronco movido gira píxeles hacia hacia (-1 izquierda de la imagen, 1
    derecha), como el del chico al correr de frente (sus 15 y 20 frente al
    25: 1 y 2 píxeles), de debajo de la barbilla a encima de las botas. Las
    dos filas de los tirantes que van junto a la barbilla no se mueven (si
    no, se partía la barbilla); las dos siguientes y las dos de las caderas
    se mueven la mitad y las dos de encima de las botas nada: el cuello y las
    piernas no se parten. El pelo queda encima, y lo movido no pasa del
    mechón de fuera de ese lado (asomaba una columna de peto por fuera del
    pelo). Por el otro lado asoma el costado del peto (su azul del borde,
    repetido; no los tirantes ni lo demás, que salían dobles) y, con sombra,
    se oscurece (la mitad del tronco de ese lado, más hacia el borde; el del
    chico baja de 104 a 68 de brillo).
    Antes se quitan los restos de la camisa que quedan a los lados del peto
    al quitar los brazos (rojos y rosas sueltos), en las filas en que el peto
    pasa por el centro: más arriba está el cuello de la camisa."""
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    def vacio(v):
        # Su paleta tiene otro transparente además de t (el fondo de su
        # dibujo): movido como un color más, abría huecos en el peto.
        return v == t or rgb(clut, v) is None
    def es_de_pelo(v):
        c = rgb(clut, v)
        return c is not None and (es_pelo(c) or es_rubio(c))
    tronco = next(y for y in range(H) if any(es_marron_naranja(rgb(clut, v)) for v in filas[y]))
    cuello = tronco + 2
    izq, der = botas(filas, clut)
    lados = [b for b in (izq, der) if b]
    pisa = max(lados, key=lambda b: max(y for _, y in b))
    hasta = min(y for x, y in pisa if es_bota(rgb(clut, filas[y][x])))
    azul = [x for y in range(cuello, hasta - 2) for x in range(W) if es_azul(rgb(clut, filas[y][x]))]
    if not azul:
        return filas
    centro = (min(azul) + max(azul)) / 2
    filas = [f[:] for f in filas]
    for y in range(cuello, hasta - 2):
        xs = [x for x in range(W) if es_azul(rgb(clut, filas[y][x]))]
        if not xs or not min(xs) < centro < max(xs):
            continue
        for x in list(range(0, min(xs))) + list(range(max(xs) + 1, W)):
            v = filas[y][x]
            c = rgb(clut, v)
            if vacio(v) or es_de_pelo(v):
                continue
            # Los tirantes, de la cintura para abajo (su punta café): al
            # girar se metían en el peto o se salían de él.
            tirante = es_marron_naranja(c) or es_naranja(c)
            if (tirante and y >= tronco + 5) or (not tirante and (es_rojo(c) or es_piel(c)
                                                                  or (c[0] > c[2] + 40 and sum(c) > 300))):
                filas[y][x] = t
    mitad = (gira + 1) // 2
    def mueve(y):
        if y < cuello or y >= hasta - 2:
            return 0
        if y <= cuello + 1 or y >= hasta - 4:
            return hacia * mitad
        return hacia * gira
    nuevas = [f[:] for f in filas]
    for y in range(cuello, hasta):
        d = mueve(y)
        if not d:
            continue
        movidos = [x for x in range(W) if not vacio(filas[y][x]) and not es_de_pelo(filas[y][x])]
        if not movidos:
            continue
        pelo = [x for x in range(W) if es_de_pelo(filas[y][x]) and (x < centro if d < 0 else x > centro)]
        limite = (min(pelo) if d < 0 else max(pelo)) if pelo else None
        for x in movidos:
            X = x + d
            if not 0 <= X < W or es_de_pelo(nuevas[y][X]):
                continue
            if limite is not None and (X < limite if d < 0 else X > limite):
                continue
            nuevas[y][X] = filas[y][x]
        atras = range(max(movidos) + d + 1, max(movidos) + 1) if d < 0 else range(min(movidos), min(movidos) + d)
        for x in atras:
            v = nuevas[y][x]
            if not vacio(v) and not es_de_pelo(v) and not es_azul(rgb(clut, v)):
                nuevas[y][x] = t
    if sombra is not None:
        cache = {}
        azul = [x for y in range(cuello, hasta - 2) for x in range(W) if es_azul(rgb(clut, nuevas[y][x]))]
        if azul:
            centro = (min(azul) + max(azul)) / 2
            borde = max(azul) if hacia < 0 else min(azul)
            for y in range(cuello, hasta - 2):
                for x in range(W):
                    v = nuevas[y][x]
                    c = rgb(clut, v)
                    if vacio(v) or es_de_pelo(v) or es_piel(c):
                        continue
                    # Del lado contrario al giro, más oscuro hacia el borde
                    # (k: 0 en el centro del peto, 1 en su borde).
                    k = (x - centro) / (borde - centro) if abs(borde - centro) >= 1 else 0
                    if k <= 0.15:
                        continue
                    f = 1 - (1 - sombra) * min(1.0, (k - 0.15) / 0.55)
                    nuevas[y][x] = cercano_tono(clut, tuple(int(n * f) for n in c), c, cache)
    return nuevas


def correr_frente(quieta, lado, agacha, pie=0, dentro_pie=0, sombra_pie=None, sube=0, dentro=0, baja=0,
                  fuera=0, sombra=None, gira=0, sombra_giro=None):
    """Corriendo de frente, como el chico (sus fotogramas 15, 20, 25...),
    desde quieta (de pie, con sus guantes): agachada agacha píxeles; con
    lado (0 = pie izquierdo de la imagen delante), el pie de atrás sube pie
    píxeles por detrás de la otra pierna (y dentro_pie hacia el centro); el
    brazo de ese lado va al fondo (sube y se mete dentro: entero, en sombra
    y por detrás del cuerpo y del pelo) y el otro viene hacia la cámara
    (baja y se abre fuera: la manga se estira desde el hombro y el guante va
    pegado a su final, por delante del peto y por detrás del pelo). Los
    brazos se mueven enteros: al estirarlos píxel a píxel, con ella agachada
    el pelo le tapaba la manga y el guante quedaba suelto."""
    w, h, pix, clut = quieta
    t = transparente(clut)
    brazos = piezas_brazos(quieta)
    x0, x1 = peto_columnas(quieta)
    filas = a_filas(quieta)
    for pieza in brazos.values():
        for x, y in pieza:
            filas[y][x] = t
    cuerpo = agachar(de_filas(filas, clut), agacha)
    if lado is None:
        cuerpo = de_filas(margen(cuerpo, arriba=1, abajo=2, lados=1), clut)
    else:
        cuerpo = paso(cuerpo, lado, pie, con_manos=False, baja=0, detras=True, sombra=sombra_pie,
                      dentro=dentro_pie, tono=True)
    # paso (y el margen de arriba) dejan una fila arriba y una columna a cada
    # lado: los brazos van una más abajo y una más a la derecha.
    filas = a_filas(cuerpo)
    H, W = len(filas), len(filas[0])
    cache = {}
    def vacio(v):
        return v == t or rgb(clut, v) is None
    # Las filas de la cabeza: hasta las dos de los tirantes que van junto a la
    # barbilla. Agachada, la cabeza baja y los brazos no, y en esas filas el
    # brazo va por detrás de ella: se pintaba encima de la barbilla y, en la
    # zancada (sube 2), del ojo.
    cuello = next(y for y in range(H) if any(es_marron_naranja(rgb(clut, v)) for v in filas[y])) + 2
    # Giro del tronco (con gira): como el chico, el tronco se va gira
    # píxeles hacia el lado del brazo que va al fondo y el del brazo que
    # viene se oscurece (sombra_giro); la cabeza y los pies no se mueven y
    # los brazos van con el tronco.
    hacia = 0
    if lado is not None and gira:
        hacia = -1 if lado == 0 else 1
        filas = girar_tronco(filas, clut, hacia, gira, sombra_giro)
    for lado_b, pieza in brazos.items():
        if not pieza:
            continue
        hacia_fuera = -1 if lado_b == 0 else 1
        al_fondo = lado is not None and lado_b == lado
        if al_fondo:
            # Con sube None no se ve (en la zancada larga del chico, 20 y 35,
            # el brazo de atrás queda entero detrás del cuerpo).
            if sube is None:
                continue
            # Entero, más arriba y hacia dentro, en sombra y por detrás.
            for (x, y), v in pieza.items():
                X, Y = x + 1 - hacia_fuera * dentro + hacia * gira, y + 1 - sube
                # Solo fuera del tronco: dentro hay huecos entre los mechones
                # y en el cuello, y se veía la manga en la barbilla.
                if 0 <= X < W and 0 <= Y < H and filas[Y][X] == t and not x0 + 1 <= X <= x1 + 1:
                    c = rgb(clut, v)
                    if sombra is not None and c is not None:
                        v = cercano(clut, tuple(int(n * sombra) for n in c), cache)
                    filas[Y][X] = v
            continue
        dx, dy = (hacia_fuera * fuera, baja) if lado is not None else (0, 0)
        hombro = min(y for _, y in pieza)
        blancos = [y for (x, y), v in pieza.items() if es_guante(rgb(clut, v))]
        guante = min(blancos) if blancos else max(y for _, y in pieza) + 1
        por_fila = {}
        for (x, y), v in pieza.items():
            por_fila.setdefault(y, {})[x] = v
        destino = {}
        # La manga, estirada desde el hombro (cada fila de destino toma la
        # suya en proporción) y abriéndose poco a poco hacia fuera.
        largo = guante - hombro
        for Y in range(hombro, guante + dy):
            k = (Y - hombro) / max(1, largo + dy)
            y = hombro + min(largo - 1, round(k * largo))
            for x, v in por_fila.get(y, {}).items():
                destino[(x + round(dx * k), Y)] = v
        # El guante, entero, al final de la manga.
        for y in range(guante, max(por_fila) + 1):
            for x, v in por_fila.get(y, {}).items():
                destino[(x + dx, y + dy)] = v
        for (x, y), v in destino.items():
            X, Y = x + 1 + hacia * gira, y + 1
            if 0 <= X < W and 0 <= Y < H:
                c = rgb(clut, filas[Y][X])
                if vacio(filas[Y][X]) or (Y >= cuello and not (es_pelo(c) or es_rubio(c))):
                    filas[Y][X] = v
    # Píxeles sueltos (sin nada alrededor): fuera.
    sueltos = [(x, y) for y in range(H) for x in range(W) if not vacio(filas[y][x])
               and not any(0 <= x + a < W and 0 <= y + b < H and not vacio(filas[y + b][x + a])
                           for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)]
    for x, y in sueltos:
        filas[y][x] = t
    return de_filas(filas, clut)


def sin_brazos(img):
    """La vista de frente sin los brazos (manga, piel y guante de cada lado,
    piezas_brazos): para ponerle de espaldas los de su dibujo corriendo.
    También el borde gris de los puños que queda en las columnas del borde
    del peto, de la cintura para abajo (el puño izquierdo del dibujo de
    frente se mete en ella): de espaldas quedaba una raya gris en la cadera."""
    filas = a_filas(img)
    clut = img[3]
    t = transparente(clut)
    for pieza in piezas_brazos(img).values():
        for x, y in pieza:
            filas[y][x] = t
    x0, x1 = peto_columnas(img)
    tronco = next(y for y in range(len(filas)) if any(es_marron_naranja(rgb(clut, v)) for v in filas[y]))
    izq, der = botas(filas, clut)
    hasta = min(y for _, y in izq + der)
    for x in (x0, x1):
        for y in range(tronco + 5, hasta):
            c = rgb(clut, filas[y][x])
            if c is not None and max(c) - min(c) < 25 and sum(c) > 300:
                filas[y][x] = t
    return de_filas(filas, clut)


def brazos_de_carrera(carrera, base, espejo=False):
    """base (de espaldas, sin brazos) con los brazos de carrera, su dibujo
    corriendo de espaldas en diagonal (en espejo, el otro paso): lo que en
    ese dibujo queda fuera del pelo a cada lado, colocado respecto al pelo de
    base (su centro y su fila de abajo; a cada lado, lo que va del borde del
    pelo de uno al del otro en sus 13 filas de abajo, que el de base es más
    estrecho). Solo los brazos: los trozos con guante o piel (o el guante gris
    claro del brazo del fondo) y de cada uno hasta 2 filas por debajo; lo
    demás que asoma por los lados es ropa y contorno de la diagonal. Van por
    delante de todo salvo del pelo, que les cae encima.
    Así de espaldas bracea como en el juego original: el antebrazo y el
    guante del brazo que viene hacia la cámara, a la altura de la cadera y en
    la zancada arriba, y del otro apenas el guante asomando por el pelo."""
    w, h, pix, cclut = carrera
    f = a_filas(carrera)
    if espejo:
        f = [fila[::-1] for fila in f]
    ct = transparente(cclut)
    def col(x, y):
        return rgb(cclut, f[y][x]) if f[y][x] != ct else None
    pelo = [(x, y) for y in range(h) for x in range(w) if es_pelo(col(x, y))]
    fondo = max(y for _, y in pelo)
    cx = (min(x for x, _ in pelo) + max(x for x, _ in pelo) + 1) // 2
    borde = {}
    for x, y in pelo:
        a, b = borde.get(y, (x, x))
        borde[y] = (min(a, x), max(b, x))
    abajo_c = [x for x, y in pelo if fondo - 12 <= y <= fondo]
    bw, bh, bpix, clut = base
    bf = a_filas(base)
    t = transparente(clut)
    bpelo = [(x, y) for y in range(bh) for x in range(bw) if es_pelo(rgb(clut, bf[y][x]))]
    bfondo = max(y for _, y in bpelo)
    bcx = (min(x for x, _ in bpelo) + max(x for x, _ in bpelo) + 1) // 2
    abajo_b = [x for x, y in bpelo if bfondo - 12 <= y <= bfondo]
    mueve_izq = (min(abajo_b) - bcx) - (min(abajo_c) - cx)
    mueve_der = (max(abajo_b) - bcx) - (max(abajo_c) - cx)
    # Por debajo del pelo, lo de fuera del ancho de sus últimas filas (la
    # pierna queda dentro).
    ancho_abajo = (min(abajo_c), max(abajo_c))
    fuera = {}
    for y in range(h):
        for x in range(w):
            c = col(x, y)
            if c is None or es_pelo(c) or es_rubio(c) or es_naranja(c) or es_marron_naranja(c) or es_azul(c):
                continue
            a, b = borde.get(y, ancho_abajo) if y <= fondo else ancho_abajo
            if x < a or x > b:
                fuera[(x, y)] = c
    def claro_gris(c):
        return sum(c) >= 330 and abs(c[0] - c[1]) < 30 and abs(c[1] - c[2]) < 30
    vistos = set()
    piezas = {}
    for q in fuera:
        if q in vistos:
            continue
        # Trozos unidos por los lados (en diagonal se pegaban la ropa y el
        # contorno de la diagonal).
        trozo, pendientes = [], [q]
        vistos.add(q)
        while pendientes:
            x, y = pendientes.pop()
            trozo.append((x, y))
            for r in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if r in fuera and r not in vistos:
                    vistos.add(r)
                    pendientes.append(r)
        marca = [y for x, y in trozo if es_guante(fuera[(x, y)]) or es_piel(fuera[(x, y)])]
        grises = [y for x, y in trozo if claro_gris(fuera[(x, y)])]
        if not marca and len(grises) < 4:
            continue
        hasta = max(marca or grises) + 2
        for x, y in trozo:
            if y <= hasta:
                mueve = mueve_izq if x < cx else mueve_der
                piezas[(x - cx + mueve, y - fondo)] = fuera[(x, y)]
    cache = {}
    piezas = {p: cercano(clut, c, cache) for p, c in piezas.items()}
    if not piezas:
        return base
    xs = [x + bcx for x, _ in piezas]
    ys = [y + bfondo for _, y in piezas]
    izq, der = max(0, 1 - min(xs)), max(0, max(xs) - bw + 2)
    arr, aba = max(0, 1 - min(ys)), max(0, max(ys) - bh + 2)
    ancho = izq + bw + der
    filas = [[t] * ancho for _ in range(arr)] + [[t] * izq + fila + [t] * der for fila in bf] + \
            [[t] * ancho for _ in range(aba)]
    for (x, y), v in piezas.items():
        X, Y = x + bcx + izq, y + bfondo + arr
        c = rgb(clut, filas[Y][X])
        if filas[Y][X] == t or not (es_pelo(c) or es_rubio(c)):
            filas[Y][X] = v
    return de_filas(filas, clut)


def poner_guantes(img, guante, guante_es_izquierdo, quitar=True, fuera=GUANTE_FUERA, sube=0, mano=None,
                  brazo=False, por_brazos=False):
    """Quita las manos de ella y pone guante (y su espejo en la otra mano) al
    final de cada brazo, GUANTE_FUERA píxeles hacia fuera. mano = (lado,
    fuerza) del paso al andar: la mano de ese lado (0 = izquierda de la
    imagen) va al fondo, arriba y en sombra; la otra baja (BALANCEO_*). Con
    brazo, el brazo entero sigue a la mano (mover_brazo)."""
    if quitar:
        img = quitar_punos(img)
    ancho = max(dx for dx, _, _ in guante) + 1
    filas = margen(img, arriba=0, abajo=0, lados=ancho // 2 + max(0, fuera))
    clut = img[3]
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    cache = {}
    izq = guante if guante_es_izquierdo else espejo_guante(guante)
    der = espejo_guante(guante) if guante_es_izquierdo else guante
    cx_img = W // 2
    # El final de cada brazo: la piel más baja de ese lado.
    finales = []
    for lado in (0, 1):
        piel = [(x, y) for y in range(H // 2, H) for x in range(W)
                if es_piel(rgb(clut, filas[y][x])) and ((x < cx_img) == (lado == 0))]
        if not piel:
            return de_filas(filas, clut)
        fondo = max(y for _, y in piel)
        xs = [x for x, y in piel if y >= fondo - 1]
        finales.append((min(xs) if lado == 0 else max(xs), fondo))
    # Los dos guantes a la misma altura y a la misma distancia del centro,
    # con la misma figura (uno es el espejo del otro).
    fondo = max(f for _, f in finales) - sube
    # Simétricos respecto al centro del cuerpo: de frente, el del peto a la
    # altura de las manos; de espaldas, el de la melena justo encima (los
    # brazos salen de debajo de ella; con el centro de las botas, que de
    # espaldas no está debajo del pelo, se veía chueco).
    def centro(filas_y, es):
        xs = [x for y in filas_y for x in range(W) if es(rgb(clut, filas[y][x]))]
        return (min(xs) + max(xs)) / 2 if xs else None
    # Con por_brazos (de espaldas, con la mochila de la 270, que tapa el
    # peto más por un lado), entre los finales de los dos brazos.
    medio = centro(range(fondo, min(H, fondo + 4)), es_azul) if not por_brazos else None
    if medio is None and not por_brazos:
        medio = centro(range(max(0, fondo - 6), fondo), es_pelo)
    if medio is None:
        medio = (finales[0][0] + finales[1][0]) / 2
    media = (finales[1][0] - finales[0][0]) / 2 + fuera
    silueta = {}
    for dx, dy, c in izq:
        silueta.setdefault(dy, []).append(dx)
    alto = max(silueta) + 1
    def es_cuerpo(c):
        # De espaldas (por_brazos), el contorno café de la mochila de la 270
        # también: la mano que sube al hombro lo borraba y quedaba un hueco
        # entre el guante y el pelo.
        return es_azul(c) or es_pelo(c) or es_naranja(c) or es_rojo(c) or por_brazos and es_marron_naranja(c)
    # La fila de abajo del pelo en cada columna: la mano del fondo, al subir
    # mucho (corriendo), no borra nada de ahí para arriba (las rayas oscuras
    # de los mechones no cuentan como pelo y quedaban agujeros).
    pelo_abajo = {}
    for y in range(H):
        for x in range(W):
            c = rgb(clut, filas[y][x])
            if c is not None and (es_pelo(c) or es_rubio(c)):
                pelo_abajo[x] = y
    def bajo_pelo(x, y):
        return y > pelo_abajo.get(x, -1)
    for lado, g in ((0, izq), (1, der)):
        # El derecho, espejo exacto del izquierdo respecto al centro.
        gx0_izq = int(medio - media - (ancho - 1) / 2 + 0.5)
        gx0 = gx0_izq if lado == 0 else int(2 * medio + 0.5) - (gx0_izq + ancho - 1)
        y0 = fondo
        hacia_fuera = -1 if lado == 0 else 1
        al_fondo = mano is not None and lado == mano[0]
        brazo_x, brazo_y = finales[lado]
        if al_fondo:
            dy = -BALANCEO_SUBE[mano[1]]
            dx = -hacia_fuera * BALANCEO_DENTRO[mano[1]]
            # El brazo va por detrás: de donde estaba la mano hasta donde
            # queda ahora no se ve nada del antebrazo.
            xa = min(gx0, brazo_x) - 1
            xb = max(gx0 + ancho - 1, brazo_x) + 1
            for y in range(max(0, y0 + dy + alto), min(H, y0 + alto)):
                for x in range(max(0, xa), min(W, xb + 1)):
                    if not es_cuerpo(rgb(clut, filas[y][x])) and bajo_pelo(x, y):
                        filas[y][x] = t
        elif mano is not None and brazo:
            dy = BALANCEO_BAJA[mano[1]]
            dx = hacia_fuera * BALANCEO_FUERA[mano[1]]
        elif mano is not None:
            dy = BALANCEO_BAJA[mano[1]]
            dx = hacia_fuera * BALANCEO_FUERA[mano[1]]
            # El antebrazo se alarga hasta la mano (la última fila de piel,
            # repetida y desplazada hacia fuera).
            fila = {x: filas[brazo_y][x] for x in range(max(0, brazo_x - 3), min(W, brazo_x + 4))
                    if not es_cuerpo(rgb(clut, filas[brazo_y][x])) and filas[brazo_y][x] != t}
            hueco = y0 + dy - brazo_y
            for k in range(1, hueco + 1):
                desp = round(dx * k / max(1, hueco))
                for x, v in fila.items():
                    X, Y = x + desp, brazo_y + k
                    if 0 <= X < W and 0 <= Y < H and filas[Y][X] == t:
                        filas[Y][X] = v
        else:
            dy = dx = 0
        if mano is not None and brazo:
            mover_brazo(filas, clut, lado, (brazo_x, brazo_y), dx, dy,
                        BRAZO_SOMBRA if al_fondo else None)
        gx0 += dx
        y0 += dy
        if al_fondo and BALANCEO_ASOMA:
            # Va por detrás del pelo y del cuerpo: se corre hacia fuera hasta
            # que asome entera la mano (como la del chico, que se ve al lado
            # del hombro), sin brazo de por medio.
            for _ in range(ancho):
                tapadas = {dx_ for dx_, dy_, _c in g
                           if 0 <= y0 + dy_ < H and 0 <= gx0 + dx_ < W
                           and es_cuerpo(rgb(clut, filas[y0 + dy_][gx0 + dx_]))}
                if len(tapadas) <= BALANCEO_TAPADA:
                    break
                gx0 += hacia_fuera
        # Debajo del guante no queda nada de lo de antes (si no, asomaban
        # restos del brazo o del contorno y cada mano se veía distinta).
        # Toda la caja del guante, menos el cuerpo (peto o pelo): igual en
        # las dos manos.
        # La mano del fondo va por detrás del cuerpo: ni lo borra ni se pinta
        # encima de él.
        for y in range(max(0, y0), min(H, y0 + alto)):
            for x in range(max(0, gx0), min(W, gx0 + ancho)):
                c = rgb(clut, filas[y][x])
                if not (es_cuerpo(c) or not bajo_pelo(x, y) if al_fondo else (es_azul(c) or es_pelo(c))):
                    filas[y][x] = t
        for dx_, dy_, c in g:
            x, y = gx0 + dx_, y0 + dy_
            if 0 <= x < W and 0 <= y < H:
                if al_fondo:
                    if es_cuerpo(rgb(clut, filas[y][x])):
                        continue
                    c = tuple(int(v * MANO_SOMBRA) for v in c)
                filas[y][x] = cercano(clut, c, cache)
    # Píxeles sueltos (restos del contorno del brazo al subir la mano): fuera.
    if mano is not None:
        sueltos = [(x, y) for y in range(H) for x in range(W) if filas[y][x] != t
                   and not any(0 <= x + a < W and 0 <= y + b < H and filas[y + b][x + a] != t
                               for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)]
        for x, y in sueltos:
            filas[y][x] = t
    return de_filas(filas, clut)


# Profundidad de espaldas, como el chico: su gorra es más oscura hacia los
# bordes y la luz viene de arriba a la izquierda; su mochila se oscurece
# abajo y las piernas quedan en sombra debajo de ella.
SOMBRA_PELO_BORDE = 0.30    # lo que se oscurece el pelo en el borde
SOMBRA_PELO_LADO = 0.06     # el lado derecho, algo más oscuro (luz a la izquierda)
SOMBRA_PELO_ABAJO = 0.18    # lo que se oscurece la mitad de abajo de la melena
SOMBRA_MOCHILA = 0.30       # la mochila, abajo
SOMBRA_PIERNAS = 0.80       # botas debajo de la mochila
SOMBRA_PIERNAS_AZUL = 0.78  # lo azul y gris de las piernas, debajo de la mochila


# Mochila de espaldas (ver profundidad_espaldas).
MOCHILA_BASE = (214, 132, 30)      # el naranja de la mochila de la original
MOCHILA_CLARO = 1.08               # el centro, algo más claro que la base
MOCHILA_BORDE = 0.26               # lo que se oscurece hacia el borde
MOCHILA_LUZ = (0.12, 0.10)         # el claro, algo arriba a la izquierda
MOCHILA_CENTRO = 0.30              # la bola asoma por abajo del pelo: su centro, alto
MOCHILA_RADIO_Y = 0.85
MOCHILA_SOMBRA_PELO = (0.66, 0.82)
MOCHILA_CONTORNO = (140, 86, 16)   # el café del contorno de la original


def es_marron_naranja(c):
    """Naranjas y cafés de la mochila (del claro al contorno), sin rojos ni piel."""
    return (c is not None and c[0] >= 90 and c[0] * 0.42 <= c[1] <= c[0] * 0.75
            and c[2] < c[1] * 0.6)


def es_rubio(c):
    return c is not None and c[0] > 60 and abs(c[0] - c[1]) < 25 and c[2] < c[0] * 0.65


def es_rojo(c):
    return c is not None and c[0] > 60 and c[0] > 2 * c[1] and c[0] > 2 * c[2]


def _tono(clut, indices, color, cache):
    """El índice de indices con el color más parecido a color."""
    k = (tuple(indices[:1]), color)
    if k not in cache:
        cache[k] = min(indices, key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb(clut, i), color)))
    return cache[k]


def profundidad_espaldas(img, pelo=True, mochila=True):
    """Sombras de espaldas como el chico. Con pelo=False la melena se queda
    con los tonos de su dibujo de BTN (sin el degradado calculado), y con
    mochila=False la mochila (sin la bola calculada)."""
    w, h, pix, clut = img
    filas = a_filas(img)
    cache = {}
    usados = [i for i in range(len(clut)) if rgb(clut, i) is not None]  # toda la paleta: más tonos
    rubios = [i for i in usados if es_rubio(rgb(clut, i))]
    naranjas = [i for i in usados if es_naranja(rgb(clut, i))]
    rojos = [i for i in usados if es_rojo(rgb(clut, i))]
    azules = [i for i in usados if es_azul(rgb(clut, i))]
    if not rubios:
        return img
    def oscurecer(c, f):
        return tuple(max(0, min(255, int(v * f))) for v in c)
    # Melena: por filas, más oscura hacia los bordes y abajo.
    filas_pelo = [y for y in range(h) if any(es_rubio(rgb(clut, v)) for v in filas[y])]
    yt, yb = filas_pelo[0], filas_pelo[-1]
    x0s = [min(x for x in range(w) if es_rubio(rgb(clut, filas[y][x]))) for y in filas_pelo]
    x1s = [max(x for x in range(w) if es_rubio(rgb(clut, filas[y][x]))) for y in filas_pelo]
    # El centro y el ancho de la melena entera (no fila a fila: abajo es más
    # estrecha y se oscurecería de más).
    cx = (min(x0s) + max(x1s)) / 2
    mitad = max(1, (max(x1s) - min(x0s)) / 2)
    for y in filas_pelo if pelo else []:
        t = (y - yt) / max(1, yb - yt)
        fv = 1 - SOMBRA_PELO_ABAJO * max(0.0, t - 0.5) / 0.5
        for x in range(w):
            c = rgb(clut, filas[y][x])
            if not es_rubio(c):
                continue
            d = (x - cx) / mitad
            f = (1 - SOMBRA_PELO_BORDE * d * d - SOMBRA_PELO_LADO * d) * fv
            filas[y][x] = _tono(clut, rubios, oscurecer(c, f), cache)
    # Mochila como la del chico en N64: una bola con el centro claro (un poco
    # arriba a la izquierda), los bordes más oscuros, y una franja de sombra
    # justo debajo de las puntas del pelo (como la que le hace al chico el
    # ala de la gorra).
    filas_m = [y for y in range(h) if any(es_naranja(rgb(clut, v)) for v in filas[y])]
    marrones = [i for i in usados if es_marron_naranja(rgb(clut, i))]
    if filas_m and marrones and mochila:
        mt, mb = filas_m[0], filas_m[-1]
        xs_m = [x for y in filas_m for x in range(w) if es_naranja(rgb(clut, filas[y][x]))]
        mx0, mx1 = min(xs_m), max(xs_m)
        cxm = (mx0 + mx1) / 2
        rxm = max(1, (mx1 - mx0 + 1) / 2)
        cym = mt + (mb - mt) * MOCHILA_CENTRO
        rym = max(1, (mb - mt + 1) * MOCHILA_RADIO_Y)
        original = [f[:] for f in filas]
        for y in filas_m:
            for x in range(w):
                c = rgb(clut, original[y][x])
                if not es_naranja(c):
                    continue
                nx = (x + 0.5 - cxm) / rxm + MOCHILA_LUZ[0]
                ny = (y + 0.5 - cym) / rym + MOCHILA_LUZ[1]
                f = MOCHILA_CLARO - MOCHILA_BORDE * min(1.0, (nx * nx + ny * ny) ** 0.5)
                # Sombra de las puntas del pelo.
                if y >= 1 and es_rubio(rgb(clut, original[y - 1][x])):
                    f *= MOCHILA_SOMBRA_PELO[0]
                elif y >= 2 and es_rubio(rgb(clut, original[y - 2][x])):
                    f *= MOCHILA_SOMBRA_PELO[1]
                # Tono medio de la mochila como base (los de la original
                # están ya degradados: se parte de uno solo para que la bola
                # quede redonda y no a franjas).
                filas[y][x] = _tono(clut, marrones, oscurecer(MOCHILA_BASE, f), cache)
        # Contorno café abajo y a los lados (donde la bola acaba en vacío o
        # en otra cosa que no es pelo), como el de la mochila del chico.
        def de_mochila(x, y):
            return 0 <= x < w and 0 <= y < h and es_naranja(rgb(clut, original[y][x]))
        borde = []
        for y in filas_m:
            for x in range(w):
                if not de_mochila(x, y):
                    continue
                for qx, qy in ((x, y + 1), (x - 1, y), (x + 1, y)):
                    if not de_mochila(qx, qy) and not (0 <= qx < w and 0 <= qy < h
                                                       and es_rubio(rgb(clut, original[qy][qx]))):
                        borde.append((x, y))
                        break
        contorno_m = _tono(clut, marrones, MOCHILA_CONTORNO, cache)
        for x, y in borde:
            filas[y][x] = contorno_m
    # Piernas y botas (lo de debajo de la melena y la mochila): en sombra,
    # como las del chico, que de espaldas quedan casi negras. Las botas
    # siguen rojas (oscuras); lo azul y gris de las piernas, más oscuro.
    abajo = max([yb] + filas_m)
    for y in range(abajo, h):
        for x in range(w):
            c = rgb(clut, filas[y][x])
            if c is None or es_guante(c) or es_piel(c) or es_marron_naranja(c):
                continue
            if es_rojo(c) and rojos:
                filas[y][x] = _tono(clut, rojos, oscurecer(c, SOMBRA_PIERNAS), cache)
            else:
                filas[y][x] = cercano(clut, oscurecer(c, SOMBRA_PIERNAS_AZUL), cache)
    return de_filas(filas, clut)


def quitar_punos(img):
    """Quita los guantes blancos que quedan fuera del cuerpo (los puños que
    pinta espaldas()), con su contorno."""
    w, h, pix, clut = img
    t = transparente(clut)
    filas = a_filas(img)
    quitados = [q for lado in manos(filas, clut) for q in lado]
    for x, y in quitados:
        filas[y][x] = t
    # Restos del contorno del guante: rayitas de un píxel sueltas (con hueco a
    # los dos lados) junto a donde estaba.
    if quitados:
        y0 = min(y for _, y in quitados) - 1
        y1 = max(y for _, y in quitados) + 2
        for _ in range(2):
            for y in range(max(0, y0), min(h, y1 + 1)):
                for x in range(1, w - 1):
                    if filas[y][x] != t and filas[y][x - 1] == t and filas[y][x + 1] == t:
                        filas[y][x] = t
    return de_filas(filas, clut)


def de_pie(img):
    return de_filas(margen(img), img[3])


def agachar(img, n, brazos_quietos=False):
    """Agachada n píxeles, como el chico al correr de frente: todo lo que hay
    por encima de las rodillas baja n filas y se pierden las n filas de
    pierna que hay justo encima de las botas (se doblan las rodillas). Las
    botas no se mueven.

    Con brazos_quietos, los brazos (lo que hay a los lados del peto por
    debajo del pelo) se quedan donde estaban y el pelo y el cuerpo bajan
    por delante de ellos: corriendo los lleva doblados, con las manos a la
    altura de cuando está de pie (si bajaran con el cuerpo, al agacharse 4
    píxeles le llegaban a las botas)."""
    if n <= 0:
        return img
    w, h, pix, clut = img
    filas = a_filas(img)
    t = transparente(clut)
    izq, der = botas(filas, clut)
    corte = min(y for _, y in izq + der)
    brazos = brazos_de(filas, clut, corte) if brazos_quietos else {}
    for x, y in brazos:
        filas[y][x] = t
    nuevas = [list(f) if y >= corte else [t] * w for y, f in enumerate(filas)]
    for y in range(corte - n):
        nuevas[y + n] = list(filas[y])
    for (x, y), v in brazos.items():
        if nuevas[y][x] == t:
            nuevas[y][x] = v
    return de_filas(nuevas, clut)


def brazos_de(filas, clut, hasta):
    """{(x, y): valor} de los brazos de una vista de frente: en cada fila
    por encima de hasta, lo que queda fuera del peto (el azul) y no es pelo,
    bota ni mochila, de debajo del pelo de ese lado hacia abajo (como
    abrir_brazos)."""
    t = transparente(clut)
    W = len(filas[0])
    out = {}
    for lado in (0, 1):
        def fuera(y):
            azul = [x for x in range(W) if es_azul(rgb(clut, filas[y][x]))]
            if not azul:
                return None
            return range(0, min(azul)) if lado == 0 else range(max(azul) + 1, W)
        con_pelo = [y for y in range(len(filas) // 2, hasta) if (r := fuera(y)) is not None
                    and any(es_pelo(rgb(clut, filas[y][x])) for x in r)]
        desde = max(con_pelo) + 1 if con_pelo else len(filas) // 2
        for y in range(desde, hasta):
            r = fuera(y)
            if r is None:
                continue
            for x in r:
                c = rgb(clut, filas[y][x])
                if filas[y][x] != t and c is not None and not es_pelo(c) \
                        and not es_bota(c) and not es_naranja(c):
                    out[(x, y)] = filas[y][x]
    return out


def centro_cabeza(filas, clut):
    """Columna del centro de la cabeza (el 40 % de arriba de la figura)."""
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    ys = [y for y in range(H) if any(v != t for v in filas[y])]
    hasta = ys[0] + max(1, (ys[-1] - ys[0] + 1) * 2 // 5)
    xs = [x for y in range(ys[0], hasta) for x in range(W) if filas[y][x] != t]
    return (min(xs) + max(xs) + 1) // 2


def rellenar_con_mechones(filas, y, x, fila, es_h):
    """Rellena (y, x) siguiendo el dibujo de los mechones de al lado: el
    píxel a dos columnas mantiene la alternancia claro/oscuro de las tiras
    (copiar el vecino de al lado dejaba una mancha de un solo color)."""
    w = len(fila)
    for k in (x - 2, x + 2, x - 4, x + 4, x - 1, x + 1):
        if 0 <= k < w and es_h[k]:
            filas[y][x] = fila[k]
            return


PUNO = [".o112o.",
        "o11122o",
        "o11223o",
        "o12233o",
        ".o333o.",
        "..ooo.."]


# Mochila de la vista de espaldas: radios y cuánto sube sobre el final del pelo.
ESP_RX, ESP_RY, ESP_SUBE, ESP_BRILLO = 6, 7, 3, 0.1
# Manos de espaldas: cuántas columnas asoman fuera del pelo y a qué altura
# (filas bajo la barbilla del dibujo de frente) va la del brazo del fondo.
ESP_FUERA, ESP_FUERA_FONDO, ESP_HOMBRO, ESP_LADOS = 5, 9, 1, 7
# De pie (sin paso), las manos más separadas del pelo, como el chico.
ESP_FUERA_QUIETA = 7
PIEL_BRAZO = ((247, 189, 165), (222, 148, 132), (165, 99, 90))
CONTORNO_MOCHILA = (140, 86, 16)


# Su brazo visto por detrás en la diagonal de espaldas (imagen 0): la manga
# de cuadros y la muñeca, encima del guante (GUANTE_ESPALDAS). De espaldas va
# entre el pelo y el guante, en vez de un trazo de color piel.
BRAZO_ESPALDAS = (0, (3, 27, 8, 32))


def brazo_de(img, caja):
    """[(dx, dy, color)] del brazo dentro de caja: todo menos el pelo, la
    mochila, el peto y lo transparente."""
    w, h, pix, clut = img
    x0, y0, x1, y1 = caja
    out = []
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            c = rgb(clut, pix[y * w + x])
            if c is None or es_pelo(c) or es_rubio(c) or es_naranja(c) or es_marron_naranja(c) or es_azul(c):
                continue
            out.append((x - x0, y - y0, c))
    return out


def espaldas(frente, diag_espaldas, recta=None, mano=None, puno=True, mochila_recta=False):
    """Vista de espaldas: piernas, botas y brazos de la pose de frente; una
    mochila redonda con los naranjas de la diagonal; y encima el pelo de la
    diagonal de espaldas hecho simétrico, que cae sobre la mochila. Por
    encima de la barbilla solo queda pelo (si no, asoman trozos de la cara)."""
    # Sitio a los lados para las manos, que de espaldas van fuera del pelo.
    t0 = transparente(frente[3])
    sin_lados = a_filas(frente)
    frente = de_filas([[t0] * ESP_LADOS + f + [t0] * ESP_LADOS for f in a_filas(frente)], frente[3])
    fw, fh, fpix, fclut = frente
    dw, dh, dpix, dclut = diag_espaldas
    t = transparente(fclut)
    filas = a_filas(frente)
    cache = {}
    dfil = a_filas(diag_espaldas)
    pelo = [(x, y) for y in range(dh) for x in range(dw) if es_pelo(rgb(dclut, dfil[y][x]))]
    px0 = min(x for x, _ in pelo); px1 = max(x for x, _ in pelo)
    py0 = min(y for _, y in pelo); py1 = max(y for _, y in pelo)
    mitad = (px1 - px0 + 1) // 2
    top_f = next(y for y in range(fh) if any(v != t for v in filas[y]))
    cxf = fw // 2
    alto_pelo = py1 - py0 + 1
    pelo_recto = pelo_de_espaldas(recta, mochila=mochila_recta) if recta is not None else None
    if pelo_recto is not None:
        alto_pelo = pelo_recto[1]
    # Barbilla: última fila con piel en el centro de la cara.
    barbilla = max(y for y in range(fh // 2) for x in range(cxf - 3, cxf + 3)
                   if es_piel(rgb(fclut, filas[y][x])))
    for y in range(top_f, barbilla + 2):
        filas[y] = [t] * fw
    # Mochila: óvalo con cuatro naranjas de la diagonal (claro arriba).
    naranjas = sorted({rgb(dclut, dfil[y][x]) for x, y in
                       ((x, y) for y in range(dh) for x in range(dw))
                       if es_naranja(rgb(dclut, dfil[y][x]))}, key=sum)
    tonos = [cercano(fclut, naranjas[int(i * (len(naranjas) - 1) / 3)], cache) for i in range(4)]
    # Contorno café como el de la original (140, 86, 16), no negro.
    contorno = cercano(fclut, CONTORNO_MOCHILA, cache)
    fondo_pelo = top_f + alto_pelo - 1
    # Guantes (con su contorno) guardados para ponerlos encima de la mochila.
    guantes = [(x + ESP_LADOS, y, filas[y][x + ESP_LADOS])
               for lado in manos(sin_lados, fclut) for x, y in lado]
    # Redonda como en la diagonal: más ancha que el cuerpo y con media
    # mochila asomando bajo el pelo; luz arriba (lo que asoma es la parte de
    # abajo, así que el claro empieza justo en el borde del pelo).
    rx, ry = ESP_RX, ESP_RY
    my = fondo_pelo - ESP_SUBE
    # Con mochila_recta la mochila es la de la imagen recta (va con el pelo).
    for y in range(my - ry, my + ry + 1) if not mochila_recta else []:
        for x in range(cxf - rx, cxf + rx):
            dx = (x + 0.5 - cxf) / rx
            dy = (y - my) / ry
            r = dx * dx + dy * dy
            if r <= 1 and 0 <= y < fh:
                # Como la original: degradado de claro (arriba a la izquierda)
                # a oscuro (abajo a la derecha), y el contorno café solo en
                # el borde de abajo y de la derecha; el de arriba/izquierda
                # es el naranja más oscuro.
                # Solo se ve la mitad de abajo: el degradado va sobre esa mitad.
                g = dx + (dy * 2 - 1) * 1.3
                if r > 0.80:
                    filas[y][x] = contorno if g > -0.3 else tonos[1]
                else:
                    filas[y][x] = tonos[min(3, max(0, round(2.4 - (g + 0.6) * 1.3)))]
    # Lo que tapan el pelo y la mochila de la 270: al quitar las manos del
    # dibujo de frente no se toca (se borraba algún píxel de la mochila y
    # por el hueco asomaba el brazo, que va por detrás: un malva suelto).
    tapado = set()
    if pelo_recto is not None:
        # Pelo de una pose de espaldas recta de BTN (regando), tal cual: los
        # mechones, las puntas y sus sombras como en sus otras poses. El
        # hecho simétrico desde la diagonal quedaba plano.
        pix, _, rclut = pelo_recto
        for (k, yy), v in pix.items():
            x, y = cxf + k, top_f + yy
            if 0 <= x < fw and 0 <= y < fh:
                filas[y][x] = cercano(fclut, rgb(rclut, v), cache)
                tapado.add((x, y))
    # Pelo, simétrico, encima de todo.
    for yy in range(0 if pelo_recto is None else alto_pelo, alto_pelo):
        y = top_f + yy
        if y >= fh:
            break
        for k in range(mitad):
            c = rgb(dclut, dfil[py0 + yy][px0 + k])
            if c is None:
                continue
            # Abajo, solo el pelo y su contorno: el resto de esas filas son
            # el brazo y el guante de la diagonal, que aquí no van.
            if yy >= alto_pelo * 3 // 5 and not es_pelo(c) and not any(
                    es_pelo(rgb(dclut, dfil[py0 + yy + dy][px0 + k + dx]))
                    for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    if 0 <= py0 + yy + dy < dh and 0 <= px0 + k + dx < dw):
                continue
            idx = cercano(fclut, c, cache)
            for x in (cxf - mitad + k, cxf + mitad - 1 - k):
                if 0 <= x < fw:
                    filas[y][x] = idx
    # Huecos entre mechones (en la diagonal asoma la oreja por ahí): al
    # hacerlo simétrico salían a los dos lados y parecían ojos. De la mitad
    # del pelo hacia abajo, lo que no es pelo y tiene pelo a los dos lados
    # se rellena con el mechón más cercano.
    for yy in range(alto_pelo * 2 // 5 if pelo_recto is None else alto_pelo, alto_pelo):
        y = top_f + yy
        if y >= fh:
            break
        fila = filas[y][:]
        es_h = [es_pelo(rgb(fclut, v)) for v in fila]
        for x in range(fw):
            if es_h[x] or fila[x] == t:
                continue
            izq = next((k for k in range(x - 1, max(-1, x - 4), -1) if es_h[k]), None)
            der = next((k for k in range(x + 1, min(fw, x + 4)) if es_h[k]), None)
            if izq is None or der is None:
                continue
            rellenar_con_mechones(filas, y, x, fila, es_h)
    # Al final, encima del pelo (sus últimas filas traen los brazos de la
    # diagonal). Guantes redondos: de espaldas se ve la mano cerrada, no el puño ancho
    # de la pose de frente. Se quita el guante y en su lado de fuera se
    # dibuja una bolita de 4x4 con contorno y la luz arriba a la izquierda.
    blancos = sorted({rgb(fclut, v) for _, _, v in guantes
                      if es_guante(rgb(fclut, v))}, key=sum)
    # Sin guantes (la pose sin brazos, para ponerle los de su dibujo
    # corriendo de espaldas): no hay manos que dibujar.
    claro, medio, oscuro = (cercano(fclut, blancos[i], cache)
                            for i in (-1, len(blancos) // 2, 0)) if blancos else (None, None, None)
    linea = cercano(fclut, (57, 66, 74), cache)
    lados = ([(x, y) for x, y, _ in guantes if x < cxf], [(x, y) for x, y, _ in guantes if x >= cxf])
    valor = {(x, y): v for x, y, v in guantes}
    # Con el pelo y la mochila de la imagen recta (que está un poco girada),
    # las dos manos a la misma distancia del centro del pelo: la que queda
    # más fuera manda.
    simetricas = {}
    if mochila_recta and pelo_recto is not None and all(lados) and mano is None:
        xs_pelo = [cxf + k for k, _ in pelo_recto[0]]
        centro_pelo = (min(xs_pelo) + max(xs_pelo)) / 2
        def centro_mano(k, lado):
            blanco = [(x, y) for x, y in lado if es_guante(rgb(fclut, valor[(x, y)]))]
            x0 = min(x for x, _ in blanco); x1 = max(x for x, _ in blanco)
            y0 = min(y for _, y in blanco)
            bx = x0 - 2 if k == 0 else x1 - 4
            bordes = [[x for x in range(fw) if es_pelo(rgb(fclut, filas[y][x]))] for y in range(y0, min(fh, y0 + 5))]
            bordes = [b for b in bordes if b]
            if bordes:
                bx = min(bx, min(b[0] for b in bordes) - ESP_FUERA_QUIETA) if k == 0 else \
                    max(bx, max(b[-1] for b in bordes) - 6 + ESP_FUERA_QUIETA)
            return bx + 3
        d = max(centro_pelo - centro_mano(0, lados[0]), centro_mano(1, lados[1]) - centro_pelo)
        simetricas = {0: int(round(centro_pelo - d)) - 3, 1: int(round(centro_pelo + d)) - 3}
    for k, lado in enumerate(lados):
        if not lado:
            continue
        blanco = [(x, y) for x, y in lado if es_guante(rgb(fclut, valor[(x, y)]))]
        x0 = min(x for x, _ in blanco); x1 = max(x for x, _ in blanco)
        y0 = min(y for _, y in blanco)
        bx = x0 - 2 if k == 0 else x1 - 4
        # Como el chico de espaldas: las manos fuera de la silueta (aquí, del
        # pelo, que tapa los hombros) y la del brazo que va al fondo, arriba
        # a la altura del hombro.
        # mano = (lado, fuerza) del paso: el brazo del lado del pie que baja va
        # al fondo (como en paso()); el otro viene hacia la cámara.
        al_fondo = mano is not None and k == mano[0]
        if al_fondo:
            # En el medio paso, a medio camino (como el chico).
            y0 = barbilla + ESP_HOMBRO + (4 if mano[1] == 1 else 0)
        elif mano is not None:
            y0 += MANO_BAJA[mano[1]]
        filas_mano = [y for y in range(y0, min(fh, y0 + 5))]
        bordes = [[x for x in range(fw) if es_pelo(rgb(fclut, filas[y][x]))] for y in filas_mano]
        bordes = [b for b in bordes if b]
        fuera = ESP_FUERA_FONDO - (2 if al_fondo and mano[1] == 1 else 0) if al_fondo else (ESP_FUERA + MANO_FUERA[mano[1]] - 1 if mano else ESP_FUERA_QUIETA)
        if bordes:
            if k == 0:
                bx = min(bx, min(b[0] for b in bordes) - fuera)
            else:
                bx = max(bx, max(b[-1] for b in bordes) - 6 + fuera)
        bx = simetricas.get(k, bx)
        # El sombreado gris del puño también es guante.
        def gris(c):
            return c is not None and sum(c) > 200 and abs(c[0] - c[1]) < 20 and abs(c[1] - c[2]) < 30
        lx0 = min(x for x, _ in lado) - 1; lx1 = max(x for x, _ in lado) + 1
        ly0 = min(y for _, y in lado) - 1; ly1 = max(y for _, y in lado) + 1
        lado = sorted(set(lado) | {(x, y) for y in range(max(0, ly0), min(fh, ly1 + 1))
                                   for x in range(max(0, lx0), min(fw, lx1 + 1))
                                   if gris(rgb(fclut, filas[y][x]))})
        dentro = (lambda x: x > bx + 6) if k == 0 else (lambda x: x < bx)
        for x, y in lado:
            if (x, y) in tapado:
                continue
            if al_fondo:
                # La mano se ha ido al hombro: donde estaba no queda nada
                # (rellenar con lo de al lado dejaba una mancha naranja y azul),
                # salvo lo que ya tapa el pelo.
                if not es_pelo(rgb(fclut, filas[y][x])):
                    filas[y][x] = t
                continue
            if dentro(x):
                # Hacia el cuerpo: lo que haya al lado (peto o mochila).
                paso_x = 1 if k == 0 else -1
                xx = x
                while 0 <= xx < fw and (xx, y) in set(lado):
                    xx += paso_x
                filas[y][x] = filas[y][xx] if 0 <= xx < fw else t
            else:
                filas[y][x] = t
        # Plantilla del puño cerrado visto por detrás (o = contorno,
        # 1-3 = de claro a oscuro, la luz siempre arriba a la izquierda).
        tonos = {"o": linea, "1": claro, "2": medio, "3": oscuro}
        # La mano que va arriba es la del brazo que va al fondo: en sombra.
        if al_fondo:
            tonos = {c: (i if c == "o" else cercano(fclut, tuple(int(v * MANO_SOMBRA) for v in rgb(fclut, i)), cache))
                     for c, i in tonos.items()}
        for j, f in enumerate(PUNO if puno else []):
            for i, c in enumerate(f):
                if c == ".":
                    continue
                x, y = bx + i, y0 + j
                if 0 <= x < fw and 0 <= y < fh:
                    filas[y][x] = tonos[c]
        # El brazo, de debajo del pelo a la mano (solo donde no hay nada:
        # va por detrás del pelo). El del fondo sale del hombro en horizontal
        # y en sombra; el otro baja pegado al pelo hasta la mano.
        if bordes:
            # Tonos de piel de sus brazos en el dibujo de frente (oscurecer
            # a mano caía en un verde del pelo); el del fondo, los oscuros.
            pieles = sorted({rgb(fclut, v) for f in sin_lados for v in f if es_piel(rgb(fclut, v))}, key=sum)
            n = len(pieles)
            if al_fondo:
                claro_p, medio_p = (cercano(fclut, pieles[i], cache) for i in (n // 3, 0))
            else:
                claro_p, medio_p = (cercano(fclut, pieles[i], cache) for i in (n - 2, n // 2))
            borde_p = cercano(fclut, PIEL_BRAZO[2], cache)
            pelo_x = min(b[0] for b in bordes) if k == 0 else max(b[-1] for b in bordes)
            if al_fondo:
                xs = range(bx + 6, pelo_x + 1) if k == 0 else range(pelo_x, bx + 1)
                trazo = [(x, y0 + 1, borde_p) for x in xs] + [(x, y0 + 2, claro_p) for x in xs] + \
                        [(x, y0 + 3, medio_p) for x in xs] + [(x, y0 + 4, borde_p) for x in xs]
            elif mochila_recta:
                # Su brazo de la diagonal de espaldas (BRAZO_ESPALDAS), con
                # la muñeca en la fila de la mano; el derecho, en espejo.
                pieza = brazo_de(diag_espaldas, BRAZO_ESPALDAS[1])
                ancho_b = max(dx for dx, _, _ in pieza) + 1
                alto_b = max(dy for _, dy, _ in pieza) + 1
                cx = bx + 3
                trazo = []
                for dx, dy, c in pieza:
                    if k == 1:
                        dx = ancho_b - 1 - dx
                    x = cx - 1 + dx if k == 0 else cx + 1 - (ancho_b - 1) + dx
                    trazo.append((x, y0 - (alto_b - 1) + dy, cercano(fclut, c, cache)))
            else:
                cx = bx + (3 if k == 0 else 3)
                trazo = []
                for y in range(y0 - 5, y0 + 1):
                    trazo += [(cx - 2, y, borde_p), (cx - 1, y, claro_p), (cx, y, medio_p),
                              (cx + 1, y, medio_p), (cx + 2, y, borde_p)]
            for x, y, v in trazo:
                if 0 <= x < fw and 0 <= y < fh and rgb(fclut, filas[y][x]) is None:
                    filas[y][x] = v
    # Alrededor de la mochila solo va su contorno café, como en la original:
    # lo oscuro que la toca (el borde del guante, el azul marino del cuerpo,
    # algún hueco) se cambia por ese café. El pelo y las botas se quedan.
    def oscuro_ajeno(v):
        if v == t:
            return True
        c = rgb(fclut, v)
        if c is None or sum(c) >= 230 or v == contorno:
            return False
        oliva = abs(c[0] - c[1]) < 15 and c[0] > c[2]     # borde del pelo
        rojo = c[0] > 2 * c[1] and c[0] > 2 * c[2]         # botas
        return not oliva and not rojo
    naranja = [(x, y) for y in range(fh) for x in range(fw)
               if es_naranja(rgb(fclut, filas[y][x]))] if not mochila_recta else []
    for x, y in naranja:
        for ex, ey in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q, r = x + ex, y + ey
            if 0 <= q < fw and 0 <= r < fh and oscuro_ajeno(filas[r][q]):
                # Un hueco transparente solo se rellena si está encerrado
                # (no en el borde de fuera del dibujo).
                if filas[r][q] == t and not all(
                        0 <= q + a < fw and 0 <= r + b < fh and filas[r + b][q + a] != t
                        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    continue
                filas[r][q] = contorno
    return de_filas(filas, fclut)


# El pelo de espaldas, simétrico (ver pelo_de_espaldas). PELO_ESPALDAS_EJE: 0,
# el eje en el píxel del centro de la coronilla; -1, medio píxel a la izquierda.
PELO_ESPALDAS_SIMETRICO = True
PELO_ESPALDAS_EJE = -1


def pelo_de_espaldas(img, mochila=False, simetrico=None):
    """Pelo de una imagen de espaldas recta: {(x respecto al centro, y desde
    arriba): índice}, alto y paleta. El pelo y el contorno oscuro que lo
    toca; nada de la regadera, la mochila ni los brazos. Con mochila, también
    la mochila que asoma bajo el pelo, con su contorno, tal cual."""
    w, h, pix, clut = img
    f = a_filas(img)
    pelo = {(x, y) for y in range(h) for x in range(w) if es_pelo(rgb(clut, f[y][x]))}
    # El brillo de la coronilla (amarillo casi blanco) también es pelo: todo lo
    # que hay entre el pelo de cada fila, salvo la regadera y la mochila.
    def ajeno(c):
        return c is None or es_naranja(c) or (c[2] > c[1] + 20 and c[0] > c[1] + 20)
    for y in range(h):
        xs = [x for x, yy in pelo if yy == y]
        if len(xs) >= 2:
            for x in range(min(xs), max(xs) + 1):
                if not ajeno(rgb(clut, f[y][x])):
                    pelo.add((x, y))
    # Fuera lo que no es pelo, su contorno oscuro ni la mochila (en la 270, la
    # sombra de la oreja asoma por el borde izquierdo).
    def otro(c):
        return c is not None and not (es_pelo(c) or es_rubio(c) or es_naranja(c) or es_marron_naranja(c)) \
            and sum(c) >= 200
    quitados = {(x, y) for x, y in pelo if otro(rgb(clut, f[y][x]))}
    pelo -= quitados
    # Quitar trocitos sueltos (la boca de la regadera asoma entre mechones).
    def oscuro(c):
        return c is not None and sum(c) < 330 and not es_naranja(c) and abs(c[0] - c[1]) < 40 and c[2] < c[0]
    # La sombra de la oreja (café rosado, como (115, 90, 74)) no es contorno
    # del pelo; los cafés de la mochila casi no llevan azul.
    def piel_oscura(c):
        return c is not None and c[0] >= c[1] + 15 and c[1] > c[2] >= 50
    cerca = {(x + dx, y + dy) for x, y in pelo for dx in (-1, 0, 1) for dy in (-1, 0, 1)
             if 0 <= x + dx < w and 0 <= y + dy < h and (x + dx, y + dy) not in pelo}
    borde = {(x, y) for x, y in cerca if oscuro(rgb(clut, f[y][x])) and not piel_oscura(rgb(clut, f[y][x]))}
    todo = pelo | borde
    # En la 270 la oreja izquierda asoma por el borde del pelo (filas 18 y 19):
    # quitada, quedaba un hueco y su sombra, un mechón suelto con una mancha
    # . Cada hueco que queda entre
    # pelo (a los lados, o arriba y abajo) se tapa con el pelo de su dibujo de
    # encima o de debajo (el mismo mechón que sigue), mejor uno sin tapar.
    relleno = {}
    huecos = quitados | {(x, y) for x, y in cerca if piel_oscura(rgb(clut, f[y][x]))}
    for x, y in sorted(huecos, key=lambda p: (p[1], p[0])):
        if not ((x - 1, y) in todo and (x + 1, y) in todo or (x, y - 1) in todo and (x, y + 1) in todo):
            continue
        de = [p for p in ((x, y - 1), (x, y + 1)) if p in todo]
        de = sorted(de, key=lambda p: p in relleno)
        if de:
            qx, qy = de[0]
            relleno[(x, y)] = relleno.get((qx, qy), f[qy][qx])
            pelo.add((x, y))
            todo.add((x, y))
    x0 = min(x for x, _ in pelo); x1 = max(x for x, _ in pelo)
    y0 = min(y for _, y in todo); y1 = max(y for _, y in pelo)
    cx = (x0 + x1 + 1) // 2
    hasta = y1 + 1
    if mochila:
        # Los naranjas y cafés unidos al pelo (la mochila, debajo), y lo
        # oscuro que los toca (su contorno), sin el peto ni las botas.
        def de_mochila(c):
            return es_naranja(c) or es_marron_naranja(c)
        mo = set()
        pendientes = [(x + dx, y + dy) for x, y in pelo for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        while pendientes:
            x, y = pendientes.pop()
            if (x, y) in mo or (x, y) in pelo or not (0 <= x < w and 0 <= y < h) \
                    or not de_mochila(rgb(clut, f[y][x])):
                continue
            mo.add((x, y))
            pendientes += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        def contorno(c):
            return c is not None and sum(c) < 200 and not es_azul(c) and not es_rojo(c)
        mo |= {(x + dx, y + dy) for x, y in mo for dx in (-1, 0, 1) for dy in (-1, 0, 1)
               if 0 <= x + dx < w and 0 <= y + dy < h and contorno(rgb(clut, f[y + dy][x + dx]))}
        todo |= mo
        hasta = max([hasta] + [y for _, y in mo])
    res = {(x - cx, y - y0): relleno.get((x, y), f[y][x]) for x, y in todo if y <= hasta}
    # Simétrico, como su pelo de frente. En la
    # 270 la cabeza va un poco girada: a media altura (filas 6-16) el lado
    # izquierdo sale 1 o 2 píxeles más que el derecho y abajo, al revés. Se
    # queda el lado derecho de su dibujo y se pone en espejo a la izquierda
    # (mochila incluida), con el eje en el centro de la coronilla (la primera
    # fila con pelo). Los dos lados tienen el mismo brillo (457 y 459).
    if PELO_ESPALDAS_SIMETRICO if simetrico is None else simetrico:
        arriba = min(y for _, y in pelo)
        xs = [x - cx for x, y in pelo if y == arriba]
        eje2 = min(xs) + max(xs) + PELO_ESPALDAS_EJE
        res = {**{(x, y): v for (x, y), v in res.items() if 2 * x >= eje2},
               **{(eje2 - x, y): v for (x, y), v in res.items() if 2 * x > eje2}}
    return res, y1 - y0 + 1, clut


def es_piel(c):
    return c is not None and c[0] > 190 and 130 < c[1] < 215 and 100 < c[2] < 190 and c[0] - c[2] > 30


def perfil(diag_espaldas, diag_frente, ancho=4, desplaza=0):
    """Perfil mirando a la izquierda: la diagonal de espaldas (pelo y mochila
    hacia atrás) con una franja de la cara de la diagonal de frente asomando
    por delante, como en el perfil del chico."""
    bw, bh, bpix, bclut = diag_espaldas
    fw, fh, fpix, fclut = diag_frente
    t = transparente(bclut)
    tf = transparente(fclut)
    filas = margen(diag_espaldas, 0, 0, 3)
    W = len(filas[0])
    ff = a_filas(diag_frente)
    cache = {}
    # Cabeza alineada por arriba: primera fila opaca de cada una.
    top_b = next(y for y in range(bh) if any(v != t for v in filas[y]))
    top_f = next(y for y in range(fh) if any(v != tf for v in ff[y]))
    # Piel de la cara (mitad de arriba de la diagonal de frente).
    piel = [(x, y) for y in range(fh // 2) for x in range(fw) if es_piel(rgb(fclut, ff[y][x]))]
    px0 = min(x for x, _ in piel)
    py0 = min(y for _, y in piel); py1 = max(y for _, y in piel)
    # Borde delantero del pelo de la de espaldas en esas filas.
    for y in range(py0 - 1, py1 + 2):
        yb = y - top_f + top_b
        if not (0 <= yb < len(filas)):
            continue
        izq = next((x for x in range(W) if filas[yb][x] != t), None)
        if izq is None:
            continue
        # La franja (contorno incluido) queda pegada delante del pelo.
        for k in range(ancho + 1):
            xs = px0 - 1 + k
            v = ff[y][xs]
            c = rgb(fclut, v)
            if c is None:
                continue
            xd = izq + k + desplaza
            if 0 <= xd < W:
                filas[yb][xd] = cercano(bclut, c, cache)
    return de_filas(filas, bclut)


# Altura (filas bajo la cabeza) y cuántas columnas se mete bajo el pelo.
MOCHILA_ARRIBA, MOCHILA_DENTRO = 6, 6
MOCHILA_LADO = ["..xxxxx..",
                ".x11122x.",
                "x1112223x",
                "x1122334x",
                "x1223344x",
                ".x23344x.",
                "..xxxxx.."]


def perfil_mitades(diag_frente, diag_espaldas, corte=2, piernas_desde=0.78):
    """Perfil mirando a la izquierda a medio camino entre las dos diagonales:
    lo de delante (x < corte columnas por delante del centro de la cabeza:
    media cara, peto, mano) de la diagonal de frente y lo de detrás (pelo
    cayendo, mochila) de la de espaldas; las piernas, enteras de la de
    frente. En la cabeza la parte de la diagonal de frente llega hasta
    detrás de la oreja: el mechón de la cara, la raya que lo separa del
    pelo y la oreja quedan como en el original. La de espaldas se alinea
    por lo alto de la cabeza y, junto al corte, se toma la silueta de las
    dos para que no quede una muesca."""
    fw, fh, fpix, fclut = diag_frente
    bw, bh, bpix, bclut = diag_espaldas
    t = transparente(fclut)
    tb = transparente(bclut)
    ff, bb = a_filas(diag_frente), a_filas(diag_espaldas)
    # Margen a la derecha para la mochila, que de lado asoma por detrás.
    W, H = max(fw, bw) + 6, fh
    top_f = next(y for y in range(fh) if any(v != t for v in ff[y]))
    top_b = next(y for y in range(bh) if any(v != tb for v in bb[y]))
    dyb = top_f - top_b
    hf = centro_cabeza(ff, fclut)
    dxb = centro_cabeza(bb, bclut) - hf
    corte = hf + corte
    filas = [[t] * W for _ in range(H)]
    cache = {}
    piernas = int(H * piernas_desde)
    # La oreja de la diagonal de frente (piel por detrás del corte en la
    # cabeza). Hasta su borde de atrás, más su contorno, todo es de frente.
    cabeza = top_f + (H - top_f) * 9 // 20
    oreja = [(x, y) for y in range(top_f, cabeza) for x in range(corte, fw)
             if es_piel(rgb(fclut, ff[y][x]))]
    corte_cabeza = max(x for x, _ in oreja) + 2 if oreja else corte
    # Sin oreja a la vista (corriendo, el pelo la tapa), la cabeza acaba donde
    # se buscaba la oreja: con lo alto de la cabeza, la mochila de lado (que
    # va debajo) se ponía en el pelo y salían puntos naranjas en sus brillos.
    fin_cabeza = max(y for _, y in oreja) + 2 if oreja else cabeza + 1

    # El pelo de la diagonal de espaldas, con los colores de pelo de la de
    # frente: con todos, algún dorado oscuro que en esa paleta no está caía en
    # el naranja de la mochila y salían puntos naranjas en el pelo.
    paleta_pelo = [0 if c is None or not (es_pelo(c) or es_rubio(c)) else fclut[i]
                   for i, c in enumerate(rgb(fclut, i) for i in range(len(fclut)))]
    cache_pelo = {}

    def de_espaldas(x, y):
        yb, xb = y - dyb, x + dxb
        vb = bb[yb][xb] if 0 <= yb < bh and 0 <= xb < bw else tb
        c = rgb(bclut, vb)
        if c is None:
            return t
        if (es_pelo(c) or es_rubio(c)) and any(paleta_pelo):
            return cercano(paleta_pelo, c, cache_pelo)
        return cercano(fclut, c, cache)

    def pelo_original(x, y):
        """El pelo de la diagonal de frente, y la franja oscura que separa el
        mechón de la cara del pelo de detrás (oscuro con pelo a los dos
        lados): se queda como en el original."""
        if x >= fw:
            return False
        c = rgb(fclut, ff[y][x])
        if es_pelo(c) or es_rubio(c):
            return True
        # El marrón de la mochila y el rojo de la manga del brazo de atrás que
        # asoman entre los mechones no: de lado detrás va el pelo de la
        # diagonal de espaldas.
        if (c is None or sum(c) >= 300 or y > fin_cabeza + 5 or es_marron_naranja(c)
                or es_naranja(c) or es_rojo(c)):
            return False
        izq = any(es_pelo(rgb(fclut, ff[y][k])) for k in range(max(0, x - 3), x))
        der = any(es_pelo(rgb(fclut, ff[y][k])) for k in range(x + 1, min(fw, x + 5)))
        return izq and der

    # La mochila de la diagonal de espaldas (el naranja y su contorno), en
    # coordenadas de esa imagen: se dibuja entera, también por debajo de
    # donde empiezan las piernas, para que no salga cortada en recto (y tapa
    # la mano de atrás, que de lado no se ve).
    naranja_b = {(x, y) for y in range(bh) for x in range(bw)
                 if es_naranja(rgb(bclut, bb[y][x]))}
    mochila_b = set(naranja_b)
    for x, y in naranja_b:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (x + dx, y + dy)
                if 0 <= q[0] < bw and 0 <= q[1] < bh:
                    c = rgb(bclut, bb[q[1]][q[0]])
                    if c is not None and sum(c) < 300 and not (es_pelo(c) or es_rubio(c)):
                        mochila_b.add(q)

    # En la diagonal de espaldas la mochila cuelga a la altura de la cadera
    # de ese dibujo; puesta tal cual sobre el cuerpo de la diagonal de
    # frente caía sobre los muslos. Se sube para que empiece a la altura de
    # los hombros (justo debajo de la cabeza): va en la espalda, detrás del
    # pelo, y las piernas quedan libres.
    mochila_p = {}

    def pelo_espaldas(x, y):
        """El pelo de la diagonal de espaldas y su contorno oscuro (no el
        brazo, la mochila ni las piernas de ese dibujo)."""
        yb, xb = y - dyb, x + dxb
        if not (0 <= yb < bh and 0 <= xb < bw) or (xb, yb) in mochila_b:
            return False
        c = rgb(bclut, bb[yb][xb])
        if es_pelo(c) or es_rubio(c):
            return True
        if c is None or sum(c) >= 250:
            return False
        return any(0 <= yb + dy < bh and 0 <= xb + dx < bw and es_pelo(rgb(bclut, bb[yb + dy][xb + dx]))
                   for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))

    for y in range(H):
        cy = corte_cabeza if y <= fin_cabeza else corte
        for x in range(W):
            vf = ff[y][x] if x < fw else t
            if x < cy or y >= piernas:
                v = vf
                if x < cy and v == t and x >= cy - 3 and y < piernas and pelo_espaldas(x, y):
                    v = de_espaldas(x, y)
                # Detrás de la oreja, el marrón de la mochila que asoma entre
                # los mechones tampoco (ver pelo_original): pelo de espaldas.
                elif (corte <= x < cy and y < piernas and pelo_espaldas(x, y)
                      and (es_marron_naranja(rgb(fclut, v)) or es_naranja(rgb(fclut, v)))):
                    v = de_espaldas(x, y)
            elif pelo_original(x, y):
                v = vf
            elif pelo_espaldas(x, y):
                v = de_espaldas(x, y)
            elif (x, y) in mochila_p:
                v = mochila_p[(x, y)]
            else:
                v = vf
            # Por debajo de la cadera solo la mochila puede tapar el cuerpo.
            if y >= piernas and x >= corte and (x, y) in mochila_p and not pelo_espaldas(x, y):
                v = mochila_p[(x, y)]
            filas[y][x] = v
    # Mochila vista de lado, redonda como la original, dibujada a propósito (la de la diagonal de
    # espaldas, de lado, solo dejaba ver un borde curvo): pegada a la espalda
    # a la altura de la cintura, por detrás del cuerpo y con el pelo cayendo
    # por encima (solo ocupa lo que está vacío). Naranjas de su mochila, luz
    # arriba a la izquierda.
    naranjas = sorted({rgb(bclut, bb[y][x]) for x, y in naranja_b}, key=sum)
    if naranjas:
        tono = {str(i + 1): cercano(fclut, naranjas[round(i * (len(naranjas) - 1) / 3)], cache)
                for i in range(4)}
        tono = {"1": tono["4"], "2": tono["3"], "3": tono["2"], "4": tono["1"]}
        tono["x"] = cercano(fclut, CONTORNO_MOCHILA, cache)
        arriba = fin_cabeza + MOCHILA_ARRIBA
        # Se coloca respecto al borde de atrás del pelo (el mismo dibujo en
        # todas las poses, así no salta), metida 3 píxeles debajo de él; el
        # borde del cuerpo no sirve porque a esa altura a veces está la mano
        # que se balancea hacia atrás.
        fila_ref = min(H - 1, arriba + 1)
        espalda = max((x for x in range(W) if pelo_espaldas(x, fila_ref)), default=None)
        if espalda is not None:
            x0 = espalda - MOCHILA_DENTRO
            for j, f in enumerate(MOCHILA_LADO):
                for i, ch in enumerate(f):
                    x, y = x0 + i, arriba + j
                    if ch == "." or not (0 <= x < W and 0 <= y < H):
                        continue
                    c = rgb(fclut, filas[y][x])
                    # Tampoco la línea oscura entre mechones (oscuro pegado
                    # a pelo): si no, el naranja se cuela entre el pelo.
                    linea = c is not None and sum(c) < 250 and any(
                        0 <= x + ex < W and 0 <= y + ey < H
                        and es_pelo(rgb(fclut, filas[y + ey][x + ex]))
                        for ex, ey in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                    if not linea and (c is None or not (es_pelo(c) or es_rubio(c) or es_azul(c) or es_guante(c))):
                        filas[y][x] = tono[ch]
    # La mano de atrás de la diagonal de frente (guante con su contorno gris,
    # por detrás del cuerpo y a la altura de las piernas): de lado queda
    # tapada por el cuerpo y la mochila.
    def gris_o_guante(c):
        return c is not None and (es_guante(c) or (sum(c) > 250 and abs(c[0] - c[1]) < 20 and abs(c[1] - c[2]) < 30))
    visto_g = set()
    for y0 in range(piernas - 4, H):
        for x0 in range(W):
            if (x0, y0) in visto_g or x0 >= fw or not es_guante(rgb(fclut, ff[y0][x0])):
                continue
            grupo, pila = [], [(x0, y0)]
            visto_g.add((x0, y0))
            while pila:
                x, y = pila.pop()
                grupo.append((x, y))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (x + dx, y + dy)
                    if 0 <= q[0] < fw and 0 <= q[1] < fh and q not in visto_g and es_guante(rgb(fclut, ff[q[1]][q[0]])):
                        visto_g.add(q)
                        pila.append(q)
            cx = sum(x for x, _ in grupo) / len(grupo)
            # Es la de atrás si está por detrás del cuerpo o si la mochila ya
            # tapa parte del guante.
            tapado = any(filas[y][x] != ff[y][x] for x, y in grupo)
            if cx >= corte + 5 or tapado:
                # El guante y el borde gris u oscuro que lo toca.
                borde = {(x + dx, y + dy) for x, y in grupo for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
                for x, y in borde:
                    if not (0 <= x < fw and 0 <= y < fh) or filas[y][x] != ff[y][x]:
                        continue
                    c = rgb(fclut, ff[y][x])
                    if (x, y) in grupo or gris_o_guante(c) or (c is not None and sum(c) < 250):
                        filas[y][x] = t
                # Lo que quede del contorno gris pegado a lo borrado (la línea
                # de abajo del guante); el rojo del zapato no es gris.
                for _ in range(2):
                    for x, y in list({(x + dx, y + dy) for x, y in borde for dx in (-1, 0, 1) for dy in (-1, 0, 1)}):
                        if not (0 <= x < fw and 0 <= y < fh) or filas[y][x] != ff[y][x] or filas[y][x] == t:
                            continue
                        c = rgb(fclut, ff[y][x])
                        gris = c is not None and abs(c[0] - c[1]) < 20 and abs(c[1] - c[2]) < 30
                        junto = any(0 <= x + dx < W and 0 <= y + dy < H and filas[y + dy][x + dx] == t
                                    and (x + dx, y + dy) in borde
                                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                        if gris and junto:
                            filas[y][x] = t
                            borde.add((x, y))
    # Trocitos sueltos que deja la mezcla (3 píxeles o menos sin tocar la
    # figura): fuera.
    visto = set()
    for y0 in range(H):
        for x0 in range(W):
            if filas[y0][x0] == t or (x0, y0) in visto:
                continue
            grupo, pila = [], [(x0, y0)]
            visto.add((x0, y0))
            while pila:
                x, y = pila.pop()
                grupo.append((x, y))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (x + dx, y + dy)
                    if 0 <= q[0] < W and 0 <= q[1] < H and q not in visto and filas[q[1]][q[0]] != t:
                        visto.add(q)
                        pila.append(q)
            if len(grupo) <= 3:
                for x, y in grupo:
                    filas[y][x] = t
    usado = max((x for f in filas for x, v in enumerate(f) if v != t), default=fw - 1)
    ancho = max(fw, usado + 1)
    filas = [f[:ancho] for f in filas]
    return de_filas(filas, fclut)



# Llevando algo en brazos, de frente y de espaldas rectas (desde la 0.5.38;
# hasta entonces iba en diagonal). Como el chico: de frente (su 63 frente a
# su 0) las manos van hacia delante, a los lados del peto y un poco más
# arriba; de espaldas (su 76 frente a su 12) no se le ven las manos, solo
# los brazos hasta el codo.

def es_oliva(c):
    """Mechones que caen por delante del hombro (amarillo verdoso)."""
    return c is not None and abs(c[0] - c[1]) < 20 and c[0] - c[2] > 50


def es_manga(c):
    """Cuadros de la manga: rosas (con más azul que verde) y rojos. La piel
    tiene más verde que azul."""
    return c is not None and ((c[0] > c[1] + 20 and c[2] >= c[1] - 10) or c[0] > 1.8 * max(1, c[1]))


def piezas_brazos_pie(img):
    """Como piezas_brazos, pero hasta la bota que pisa y sin el pelo: al dar
    el paso el pie de atrás sube y cortaba el guante (su fila de abajo se
    quedaba suelta al mover la mano), y botas() cuenta también el borde gris
    de debajo del guante. Las botas: los rojos de las 8 filas de abajo (más
    arriba hay rojos de la manga y del peto). Los rojos de más abajo de los
    hombros no son brazo (el pie que sube por detrás)."""
    w, h, pix, clut = img
    filas = a_filas(img)
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    fondo = max(y for y in range(H) for x in range(W) if filas[y][x] != t and rgb(clut, filas[y][x]) is not None)
    rojos = [(x, y) for y in range(fondo - 8, fondo + 1) for x in range(W)
             if es_bota(rgb(clut, filas[y][x])) or es_rojo(rgb(clut, filas[y][x]))]
    cx = (min(x for x, _ in rojos) + max(x for x, _ in rojos)) / 2
    hasta = max(min(y for x, y in rojos if (x < cx) == lado) for lado in (True, False)
                if any((x < cx) == lado for x, _ in rojos))
    tronco = next(y for y in range(H) if any(es_marron_naranja(rgb(clut, v)) for v in filas[y]))
    x0, x1 = peto_columnas(img)
    out = {0: {}, 1: {}}
    for lado, xs in ((0, range(0, x0)), (1, range(x1 + 1, W))):
        for y in range(tronco, hasta):
            for x in xs:
                c = rgb(clut, filas[y][x])
                if filas[y][x] == t or c is None or (es_bota(c) or es_rojo(c)) and y >= tronco + 8:
                    continue
                if not (es_pelo(c) or es_rubio(c) or es_oliva(c) or es_marron_naranja(c) or es_naranja(c)):
                    out[lado][(x, y)] = filas[y][x]
    return out


# Cuánto se meten hacia el centro y suben las manos al llevar algo de frente.
# Las del chico se meten 4 o 5 píxeles y tapan 2 del borde de su tronco, que
# mide 12; el peto de ella mide 10: 2 píxeles tapan lo mismo.
LLEVAR_DENTRO = 2
LLEVAR_SUBE = 1


def brazos_llevando(img, dentro=LLEVAR_DENTRO, sube=LLEVAR_SUBE):
    """Los brazos de llevar algo de frente: (filas sin los brazos,
    [(k, x, y, valor)]). La manga se queda (k 0); el guante (desde la primera
    fila con 3 blancos: la manga tiene algún cuadro blanco suelto) se mete
    dentro píxeles hacia el centro y sube sube (k 1, va por delante de todo);
    la piel del antebrazo (hasta 3 filas encima), la mitad (k 0,5)."""
    w, h, pix, clut = img
    t = transparente(clut)
    filas = a_filas(img)
    puestos = []
    for lado, pieza in piezas_brazos_pie(img).items():
        cuenta = {}
        for (x, y), v in pieza.items():
            if es_guante(rgb(clut, v)):
                cuenta[y] = cuenta.get(y, 0) + 1
        gy = [y for y, n in cuenta.items() if n >= 3]
        guante = min(gy) if gy else h
        hacia = 1 if lado == 0 else -1
        for (x, y), v in pieza.items():
            filas[y][x] = t
            c = rgb(clut, v)
            k = 1.0 if y >= guante else (0.5 if y >= guante - 3 and not es_manga(c) else 0.0)
            puestos.append((k, x + round(hacia * dentro * k), y - round(sube * k), v))
    puestos.sort(key=lambda p: (p[0], p[2]))
    return filas, puestos


def pegar_brazos(filas, clut, puestos, baja=0):
    """Pinta los brazos de brazos_llevando, baja filas más abajo: la manga y
    el antebrazo, por detrás del pelo; el guante, por delante de todo."""
    H, W = len(filas), len(filas[0])
    for k, x, y, v in puestos:
        y += baja
        if 0 <= x < W and 0 <= y < H:
            c = rgb(clut, filas[y][x])
            if k == 1.0 or c is None or not (es_pelo(c) or es_rubio(c) or es_oliva(c)):
                filas[y][x] = v


def llevar_frente(img, dentro=LLEVAR_DENTRO, sube=LLEVAR_SUBE):
    """De frente con los guantes a los lados: las manos hacia delante, como
    el chico al llevar algo (brazos_llevando)."""
    filas, puestos = brazos_llevando(img, dentro, sube)
    pegar_brazos(filas, img[3], puestos)
    return de_filas(filas, img[3])


def correr_llevando(quieta, lado, agacha, baja_brazos, pie=0, dentro_pie=0, sombra_pie=None):
    """Corriendo de frente con algo en brazos, como el chico (sus 130-134):
    agachada agacha píxeles; los brazos, por delante (brazos_llevando), bajan
    solo baja_brazos (las manos de él bajan de 10 a 7 píxeles sobre los pies
    mientras la gorra baja hasta 6; si bajaran con todo el cuerpo, a ella le
    llegaban a las botas). Con lado, el pie de atrás sube pie píxeles por
    detrás de la otra pierna, en sombra, como en correr_frente. quieta: de
    pie, con los brazos a los lados."""
    clut = quieta[3]
    filas, puestos = brazos_llevando(quieta)
    cuerpo = a_filas(agachar(de_filas(filas, clut), agacha))
    pegar_brazos(cuerpo, clut, puestos, baja_brazos)
    img = de_filas(cuerpo, clut)
    if lado is None:
        return de_filas(margen(img, arriba=1, abajo=2, lados=1), clut)
    return paso(img, lado, pie, con_manos=False, baja=0, detras=True, sombra=sombra_pie,
                dentro=dentro_pie, tono=True)


def es_cuerpo_espaldas(c):
    """De espaldas: mochila, tirantes, pantalón y botas."""
    return c is not None and (es_naranja(c) or es_marron_naranja(c) or es_azul(c) or es_bota(c) or es_rojo(c))


# De espaldas, filas de cada brazo que quedan debajo del pelo al llevar algo
# (el codo: las del chico se le ven hasta la altura del codo).
LLEVAR_CODO = 2


def llevar_espaldas(img, codo=LLEVAR_CODO):
    """De espaldas (sin guantes): sin manos ni antebrazos, que van por
    delante. De cada brazo (lo que queda fuera del pelo y del cuerpo, fila a
    fila) solo quedan sus codo primeras filas."""
    w, h, pix, clut = img
    t = transparente(clut)
    filas = a_filas(img)
    def de_pelo(c):
        return c is not None and (es_pelo(c) or es_rubio(c) or es_oliva(c))
    brazo = {0: [], 1: []}
    for y in range(h):
        cuerpo = [x for x in range(w) if es_cuerpo_espaldas(rgb(clut, filas[y][x])) or de_pelo(rgb(clut, filas[y][x]))]
        if not cuerpo:
            continue
        x0, x1 = min(cuerpo), max(cuerpo)
        for x in range(w):
            if x0 <= x <= x1 or filas[y][x] == t or rgb(clut, filas[y][x]) is None:
                continue
            brazo[0 if x < x0 else 1].append((x, y))
    for q in brazo.values():
        if not q:
            continue
        arriba = min(y for _, y in q)
        for x, y in q:
            if y >= arriba + codo:
                filas[y][x] = t
    return de_filas(filas, clut)


# Agachada de espaldas: los guantes van por delante del cuerpo y quedan en
# sombra (los del chico, grises en sus 643 y 650).
AGACHADA_SOMBRA = 0.7


def sombrear_guantes(img, factor=AGACHADA_SOMBRA):
    """La misma vista con los guantes (lo blanco) oscurecidos."""
    filas = a_filas(img)
    clut = img[3]
    pix = [(x, y) for y, f in enumerate(filas) for x, v in enumerate(f) if es_guante(rgb(clut, v))]
    sombrear(filas, clut, pix, factor)
    return de_filas(filas, clut)


# Brazos en alto, como el chico al saltar (155 y 159), al enseñar algo (791 y
# 795), al lanzar (205) y al meter algo en la mochila (161 y 176): su brazo
# levantado de BTN a los dos lados (el otro, en espejo) sobre su vista sin
# brazos. De frente, el de la 366 (LEVANTAR + 2: la mano junto a la cara);
# de espaldas, el de la 364 (LEVANTAR + 0). (imagen, primera y última fila,
# [(hasta la fila, última columna del brazo)], columnas del guante que quedan
# por delante del borde del pelo, filas del guante a los pies).
BRAZO_ARRIBA_S = (366, 12, 23, ((19, 7), (21, 8), (23, 9)), 2, 26)
BRAZO_ARRIBA_N = (364, 14, 23, ((23, 6),), 0, 30)


def pieza_brazo(img, y0, y1, limites):
    """{(x, y): color} del brazo de img entre las filas y0 e y1, hasta la
    columna que marca limites en cada fila: todo menos el pelo, el peto, los
    tirantes y lo transparente."""
    w, h, px, clut = img
    out = {}
    for y in range(y0, y1 + 1):
        lim = next(x for hasta, x in limites if y <= hasta)
        for x in range(0, lim + 1):
            c = rgb(clut, px[y * w + x])
            if c is None or es_pelo(c) or es_rubio(c) or es_oliva(c) or es_azul(c) \
                    or es_naranja(c) or es_marron_naranja(c):
                continue
            out[(x, y)] = c
    return out


def brazos_arriba(base, img_brazo, brazo, lados=6):
    """base (sin brazos) con el brazo en alto de img_brazo a cada lado, por
    delante de todo, simétricos respecto al centro del cuerpo (las botas). El
    guante queda solape columnas por delante del borde del pelo y su fila de
    arriba, alto filas por encima de los pies (ver BRAZO_ARRIBA_S)."""
    _, y0, y1, limites, solape, alto = brazo
    pieza = pieza_brazo(img_brazo, y0, y1, limites)
    guante = [(x, y) for (x, y), c in pieza.items() if es_guante(c)]
    gx1, gy0, gy1 = max(x for x, _ in guante), min(y for _, y in guante), max(y for _, y in guante)
    filas = margen(base, arriba=0, abajo=0, lados=lados)
    clut = base[3]
    t = transparente(clut)
    H, W = len(filas), len(filas[0])
    pies = max(y for y in range(H) if any(v != t for v in filas[y]))
    arriba = pies - alto
    abajo = arriba + gy1 - gy0
    pelo = [x for y in range(arriba, abajo + 1) for x in range(W) if es_pelo(rgb(clut, filas[y][x]))
            or es_rubio(rgb(clut, filas[y][x]))]
    dx = min(pelo) + solape - 1 - gx1
    dy = arriba - gy0
    izq, der = botas(filas, clut)
    eje = min(x for x, _ in izq) + max(x for x, _ in der)
    cache = {}
    for (x, y), c in pieza.items():
        X, Y = x + dx, y + dy
        v = cercano(clut, c, cache)
        for XX in (X, eje - X):
            if 0 <= XX < W and 0 <= Y < H:
                filas[Y][XX] = v
    return de_filas(filas, clut)


# Mirando hacia arriba (como el chico al enseñar algo, 791, que levanta la
# cabeza): la cara y el flequillo de su dibujo 80 de BTN (mira arriba con la
# boca abierta), dentro de su pelo de frente (que sigue simétrico). Imagen y
# caja (x0, y0, x1, y1) de la cara, hasta la barbilla.
CARA_ARRIBA = (80, (9, 11, 22, 21))


def barbilla(filas, clut):
    """(fila de la barbilla, centro de la cara): la última fila con piel de la
    mitad de arriba y el centro de la piel de sus 5 últimas filas."""
    H, W = len(filas), len(filas[0])
    piel = [(x, y) for y in range(H // 2) for x in range(W) if es_piel(rgb(clut, filas[y][x]))]
    yb = max(y for _, y in piel)
    xs = [x for x, y in piel if y >= yb - 4]
    return yb, (min(xs) + max(xs)) / 2


def cara_arriba(base, img_cara, caja):
    """base (de frente) con la cara de img_cara dentro de caja, con su
    barbilla y el centro de su cara donde los de base."""
    fb = a_filas(base)
    clut = base[3]
    fc = a_filas(img_cara)
    yb, xb = barbilla(fb, clut)
    yc, xc = barbilla(fc, img_cara[3])
    dx, dy = round(xb - xc), yb - yc
    x0, y0, x1, y1 = caja
    cache = {}
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            c = rgb(img_cara[3], fc[y][x])
            if c is not None and 0 <= y + dy < len(fb) and 0 <= x + dx < len(fb[0]):
                fb[y + dy][x + dx] = cercano(clut, c, cache)
    return de_filas(fb, clut)
