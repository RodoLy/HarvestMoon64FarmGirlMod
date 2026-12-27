"""Vistas que Back to Nature no tiene: andar mirando de frente.

BTN es isométrico y solo dibuja a la granjera en diagonal; HM64 también la
pone mirando de frente (al ir hacia abajo). Estas vistas se montan con
piezas de su propia pose de frente (imagen 113 del grupo de campo, con los
brazos en alto y la boca abierta):

- se borran los brazos levantados y se ponen las manos junto a la cadera;
- se cierra la boca;
- para andar, el pie que avanza baja un píxel y el otro sube, y las manos
  se balancean al revés que los pies.

La pose es simétrica, así que el paso con la otra pierna es su espejo.
"""

FRENTE = 113

# Coordenadas dentro de la imagen 113 (36x44).
MANO = (3, 15, 3, 5)          # x, y, ancho, alto de la mano izquierda en alto
BRAZO_IZQ = (3, 14, 4, 11)    # zona del brazo izquierdo levantado (x, y, w, h)
BRAZO_DER = (27, 14, 4, 11)
BOCA = [(16, 21), (17, 21)]   # se tapan con la piel de al lado
PIEL_BOCA = (15, 21)
PIE_IZQ = (8, 36, 9, 7)       # bota izquierda (x, y, w, h)
PIE_DER = (17, 36, 9, 7)
# Índices de la paleta: 0x73 sombra del pelo; 0x37/0x77/0xa2/0xb4 naranja del
# chaleco, de oscuro a claro.
TAPAR = {}
for _y in (21, 22, 23):
    for _x in (8, 9, 10):
        TAPAR[(_x, _y)] = 0x73
for _y in (24, 25):
    for _x, _v in zip((8, 9, 10, 11), (0x37, 0x77, 0xA2, 0xB4)):
        TAPAR[(_x, _y)] = _v
MANO_CADERA_IZQ = (7, 27)     # esquina superior izquierda de la mano baja
MANO_CADERA_DER = (24, 27)


def _clear(clut):
    return clut.index(0) if 0 in clut else 0


def _copia(w, h, pix):
    return [list(pix[y * w:(y + 1) * w]) for y in range(h)]


def _plana(filas):
    return bytes(v for fila in filas for v in fila)


def _bloque(filas, x, y, bw, bh):
    return [fila[x:x + bw] for fila in filas[y:y + bh]]


def _pega(filas, bloque, x, y, clear):
    for dy, fila in enumerate(bloque):
        for dx, v in enumerate(fila):
            if v != clear and 0 <= y + dy < len(filas) and 0 <= x + dx < len(filas[0]):
                filas[y + dy][x + dx] = v


def _borra(filas, x, y, bw, bh, clear):
    for yy in range(y, y + bh):
        for xx in range(x, x + bw):
            filas[yy][xx] = clear


def _espejo(filas):
    return [list(reversed(f)) for f in filas]


def _base(img, brazos_arriba=False):
    """Pose de frente con la boca cerrada y sus piezas; los brazos se bajan
    salvo con brazos_arriba (para llevar algo encima de la cabeza)."""
    w, h, pix, clut = img
    clear = _clear(clut)
    filas = _copia(w, h, pix)
    mano = _bloque(filas, *MANO)
    if not brazos_arriba:
        _borra(filas, *BRAZO_IZQ, clear)
        _borra(filas, *BRAZO_DER, clear)
    # Los antebrazos levantados también asoman junto a la cara: se tapan con
    # pelo (al lado de la cara) y con el chaleco (en el hombro). La pose es
    # simétrica respecto a x = 16.5.
    for (x, y), v in (TAPAR.items() if not brazos_arriba else ()):
        filas[y][x] = v
        filas[y][w - 3 - x] = v
    piel = filas[PIEL_BOCA[1]][PIEL_BOCA[0]]
    for x, y in BOCA:
        filas[y][x] = piel
    pie_izq = _bloque(filas, *PIE_IZQ)
    pie_der = _bloque(filas, *PIE_DER)
    _borra(filas, *PIE_IZQ, clear)
    _borra(filas, *PIE_DER, clear)
    return filas, mano, pie_izq, pie_der, clear


def _pose(img, paso, brazos_arriba=False):
    """paso 0: de pie; 1/2: pie izquierdo adelante (2 = zancada)."""
    w, h, pix, clut = img
    filas, mano, pie_izq, pie_der, clear = _base(img, brazos_arriba)
    # Un píxel más de alto para que el pie que avanza pueda bajar.
    filas.append([clear] * w)
    filas.insert(0, [clear] * w)
    dy = 1
    # Desplazamiento vertical de cada pie y de cada mano según el paso.
    pie_i, pie_d = {0: (0, 0), 1: (1, -1), 2: (1, -2)}[paso]
    mano_i, mano_d = {0: (0, 0), 1: (-1, 1), 2: (-1, 2)}[paso]
    _pega(filas, pie_der, PIE_DER[0], PIE_DER[1] + dy + pie_d, clear)
    _pega(filas, pie_izq, PIE_IZQ[0], PIE_IZQ[1] + dy + pie_i, clear)
    if not brazos_arriba:
        _pega(filas, mano, MANO_CADERA_IZQ[0], MANO_CADERA_IZQ[1] + dy + mano_i, clear)
        _pega(filas, _espejo(mano), MANO_CADERA_DER[0], MANO_CADERA_DER[1] + dy + mano_d, clear)
    return w, h + 2, _plana(filas), clut


# Espalda: la cara y el flequillo pasan a ser pelo, repitiendo hacia abajo
# una franja de mechones verticales de la parte media de la melena; el peto
# pasa a ser la mochila (azul -> naranja por brillo).
PELO_ESPALDA = (8, 11, 18, 17)      # x, y, ancho, alto
FRANJA_PELO = (7, 4)                # primera fila y alto de la franja
MOCHILA = (10, 28, 14, 6)
NARANJAS = (0x18, 0x37, 0x77, 0xA2, 0xB4)


def _brillo(color):
    r, g, b = color[:3]
    return r * 3 + g * 6 + b


def _espalda(img, paso, brazos_arriba=False):
    """Vista de espaldas recta a partir de la pose de frente."""
    from bg_render import bgr555
    w, h, pix, clut = _pose(img, paso, brazos_arriba)
    filas = _copia(w, h, pix)
    clear = _clear(clut)
    x0, y0, bw, bh = PELO_ESPALDA
    y0 += 1  # _pose añade una fila arriba
    f0, fh = FRANJA_PELO
    f0 += 1
    for y in range(y0, y0 + bh):
        fila_src = filas[f0 + (y - y0) % fh]
        for x in range(x0, x0 + bw):
            src = fila_src[x]
            if src != clear:
                filas[y][x] = src
    x0, y0, bw, bh = MOCHILA
    y0 += 1
    zona = [(x, y) for y in range(y0, y0 + bh) for x in range(x0, x0 + bw) if filas[y][x] != clear]
    if zona:
        brillos = sorted(_brillo(bgr555(clut[filas[y][x]])) for x, y in zona)
        lo, hi = brillos[0], brillos[-1]
        for x, y in zona:
            t = (_brillo(bgr555(clut[filas[y][x]])) - lo) / max(1, hi - lo)
            filas[y][x] = NARANJAS[min(len(NARANJAS) - 1, int(t * len(NARANJAS)))]
    return w, h, _plana(filas), clut


def crear(imgs):
    """Imágenes nuevas, por nombre, a partir de las del grupo de campo."""
    frente = imgs[FRENTE]
    nuevas = {}
    for vista, hacer in (("frente", _pose), ("espalda", _espalda)):
        for lleva, arriba in (("", False), ("_lleva", True)):
            nuevas[f"{vista}{lleva}_pie"] = hacer(frente, 0, arriba)
            for paso in (1, 2):
                w, h, pix, clut = hacer(frente, paso, arriba)
                nuevas[f"{vista}{lleva}_izq{paso}"] = (w, h, pix, clut)
                nuevas[f"{vista}{lleva}_der{paso}"] = (w, h, _plana(_espejo(_copia(w, h, pix))), clut)
    return nuevas


def _ciclo(vista, pie, izq1, izq2, der1, der2):
    return {pie: f"{vista}_pie", izq1: f"{vista}_izq1", izq2: f"{vista}_izq2",
            der1: f"{vista}_der1", der2: f"{vista}_der2"}


# Fotograma del chico -> vista nueva. Hacia abajo (S) y hacia arriba (N): de
# pie, andando y corriendo, con y sin algo en brazos. El fotograma "pie" de
# correr es el que el chico pone entre una pierna y otra.
RECTOS = {}
RECTOS.update(_ciclo("frente", 0, 16, 17, 18, 80))                 # WALKING_S
RECTOS.update(_ciclo("frente", 25, 15, 20, 30, 35))                # RUNNING_S
RECTOS.update(_ciclo("espalda", 12, 36, 37, 38, 39))               # WALKING_N
RECTOS.update(_ciclo("espalda", 57, 55, 56, 58, 59))               # RUNNING_N
RECTOS.update(_ciclo("frente_lleva", 63, 110, 111, 112, 113))      # HOLDING_WALKING_S
RECTOS.update(_ciclo("frente_lleva", 132, 130, 131, 133, 134))     # HOLDING_RUNNING_S
RECTOS.update(_ciclo("espalda_lleva", 76, 126, 127, 128, 129))     # HOLDING_WALKING_N
RECTOS.update(_ciclo("espalda_lleva", 152, 150, 151, 153, 154))    # HOLDING_RUNNING_N
