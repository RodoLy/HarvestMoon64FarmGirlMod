"""Genera mod/src/granjera_data.h: los fotogramas de la granjera para cada fotograma del chico.

Fuentes:
  - GIRL_FILE.BIN (Boy & Girl, PSP): set de campo de la granjera (grupo 0x360bc).
    BTN dibuja dos vistas: de frente mirando a la izquierda y de espaldas
    mirando a la izquierda; la derecha sale en espejo.
  - ROM de HM64 + decomp: animaciones del jugador por nombre (ver
    hm64_animaciones.py). HM64 dibuja cinco vistas (S, SW, W, NW, N) y saca
    el este en espejo, así que S/SW/W usan la vista de frente de ella y NW/N
    la de espaldas.

Para cada animación se emparejan los fotogramas únicos del chico que aún no
tienen pareja, en orden de aparición, con el ciclo de la granjera de esa
categoría y vista. El primer
emparejamiento de cada fotograma del chico manda.

Colocación: HM64 centra cada fotograma en su ancla, en los dos ejes. Para que
los pies de ella queden donde estaban los del chico se rellena el lienzo:
  - si ella es más baja (gh <= bh): lienzo de alto bh, ella abajo;
  - si es más alta: lienzo de alto 2*gh - bh, ella arriba y gh - bh filas
    vacías debajo.

Uso: python3 generar_granjera.py <GIRL_FILE.BIN> <baserom.us.z64> <decomp> <animaciones.json> <salida.h>
"""
import colorsys
import json
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bg_groups import parse_group  # noqa: E402
from bg_render import decode_item  # noqa: E402
from estilo_hm64 import estilo_hm64  # noqa: E402
import vistas_herramientas  # noqa: E402
import vistas_traje  # noqa: E402
import caballo_lado  # noqa: E402

GRUPO_CAMPO = 0x360BC
# Grupos de acciones de BTN que se añaden detrás de las imágenes del grupo de
# campo (que son 246), sin las piezas pequeñas (gotas de sudor): nombre,
# dirección del grupo y cuántas imágenes quedan.
IMAGENES_CAMPO = 246
GRUPOS_EXTRA = (
    # Cansada, de frente en diagonal: estira el brazo, mano a la frente y
    # cabeza hacia atrás con los ojos cerrados.
    ("CANSADA", 0x3146104, 5),
    # Cansada, de frente: saca una toalla y se seca el sudor.
    ("TOALLA", 0x31349f0, 7),
    # Pescar: de espaldas 0 caña arriba, 4 caña a la derecha, 5 lanzando,
    # 6 caña a la izquierda; de frente 1 caña abajo, 2 caña arriba, 3 tirando
    # del pez, 7 caña abajo.
    ("PESCA", 0x3150b08, 8),
    # Cepillo: de espaldas 0 y 5 cepillando, 4 sin cepillo a la vista; de
    # frente 1, 2 y 3 cepillando de un lado a otro.
    ("CEPILLO", 0x3173b24, 6),
    # Cencerro: de espaldas 0 a la izquierda, 3 a la derecha, 4 arriba; de
    # frente 1 arriba, 2 abajo, 5 detrás de la cabeza.
    ("CENCERRO", 0x317721c, 6),
    # Semillas, de frente: 0 lanzando, 1 y 2 con la bolsa abajo.
    ("SEMILLAS", 0x3181b0c, 3),
    # Agotada de pie, de frente: 0 de pie, 1 y 2 brazos fuera, 3 encogida,
    # 4 a 6 cabeza gacha.
    ("AGOTADA", 0x313817c, 7),
    # Sentada en el suelo, de frente: 0 recta, 2 a 4 cabeza gacha, el resto
    # inclinándose.
    ("SENTADA", 0x313b9fc, 9),
    # Tropieza y cae: 0 a 3 tropezando, 4 cayendo, 5 a 8 en el suelo boca
    # abajo, 9 incorporándose, 10 de pie.
    ("CAIDA", 0x313f1e4, 11),
    # Silbar: 0 y 1 de frente con la mano en la boca, 2 y 3 de espaldas.
    ("SILBAR", 0x3157960, 4),
    # Negar con la cabeza: 1, 2 y 5 de frente; 0, 3 y 4 de espaldas.
    ("NEGAR", 0x315b1e0, 6),
    # Reverencia: 0 y 1 de frente, 2 y 3 de espaldas.
    ("REVERENCIA", 0x316cc98, 4),
    # Siesta: 0 se sienta, 1 se echa hacia atrás, 2 tumbada, 3 y 4 dormida,
    # 5 despierta, 6 se levanta, 7 de pie.
    ("SIESTA", 0x318517c, 8),
    # En el baño, en bañador: 0 a 2 de frente (2 con el brazo fuera), 3 a 5
    # de espaldas.
    ("BANO", 0x312d9a8, 6),
    # En el baño con la toalla en la cabeza: 0 a 2 de frente, 3 a 5 de espaldas.
    ("BANO_TOALLA", 0x31311a0, 6),
    # Tumbada boca arriba (dormida): 0 quieta, 1 con las piernas arriba.
    ("TUMBADA", 0x3142894, 2),
    # Bebe de la lechera: 0 la levanta, 1 y 2 bebiendo, 3 la baja, 4 con la
    # lechera en el suelo y la nariz roja.
    ("LECHERA_BEBER", 0x315e968, 5),
    # Se cae de culo: 0 y 1 sentada, 2 y 3 de espaldas con las piernas
    # arriba, 4 levantándose, 5 y 6 de pie.
    ("ATRAS", 0x3162138, 7),
    # Esquilar: de frente 1 y 7 con las tijeras fuera, 2 cortando, 3 sin
    # tijeras a la vista; de espaldas 0 y 6 con las tijeras, 4 y 5 sin ellas.
    ("TIJERAS", 0x31702bc, 8),
    # Enseña un objeto: 0 y 3 de espaldas, 1 de frente con él en las manos,
    # 2 de frente con los brazos arriba (4 son destellos).
    ("LEVANTAR", 0x317b3c4, 5),
    # Boda, con su vestido de novia y el velo (desde la 0.5.39): 0 de lado
    # (mira a la izquierda), de pie; 1 a 5 de frente en diagonal: 1 de pie
    # con las manos juntas, 2 dando un paso con las manos juntas, 3 a 5
    # andando con el brazo fuera; 6 de lado, acercándose, y 7 con los labios
    # para el beso. Es el grupo de la escena de la boda: detrás vienen el
    # novio, los invitados y el alcalde, que no se cogen (GRUPOS_PRIMERAS).
    ("BODA", 0x7a2ca54, 8),
    # Gestos con su ropa de siempre, de frente en diagonal (desde la 1.0.4):
    # 0 un brazo estirado, 1 la mano en alto, 2 la mano en alto y la otra en
    # el pecho, riendo. Son las imágenes 5 a 7 de su grupo (GRUPOS_DESDE).
    ("SALUDO", 0x7f7ca3c, 3),
    # Con el traje de flores que lleva en la Fiesta de la Diosa (desde la
    # 1.0.4), las 95 a 112 del grupo de esa escena. De frente en diagonal: 4 de
    # pie, 2, 3, 4, 0 y 5 andando (los brazos, de pegados a abiertos del todo);
    # de espaldas en diagonal: 1 de pie, 6, 7, 1, 8 y 9 andando (6, los brazos
    # abiertos). De frente con las manos juntas por delante: 10 de pie, 11
    # mirando arriba, y 13, 12, 13, 10, 14, 15, 14 y 10 andando; al acabar: 16
    # con los ojos cerrados y 17 la reverencia.
    ("BAILE", 0x7edee44, 18),
    # La 10 del grupo del saludo (desde la 1.0.6): su ropa de siempre, de
    # frente en diagonal, las dos manos juntas por delante.
    ("MANOS", 0x7f7ca3c, 1),
)
# Grupos de una escena con más personajes: de ellos solo se cogen las
# primeras imágenes (las de ella), tantas como dice GRUPOS_EXTRA.
GRUPOS_PRIMERAS = {"BODA"}
# Y de estos, las que van seguidas desde esta (la cuenta es la del grupo).
GRUPOS_DESDE = {"SALUDO": 5, "BAILE": 95, "MANOS": 10}
_n = IMAGENES_CAMPO
for _nombre, _grupo, _cuantas in GRUPOS_EXTRA:
    globals()[_nombre] = _n
    _n += _cuantas
CANSADA = globals()["CANSADA"]
TOALLA = globals()["TOALLA"]
PESCA = globals()["PESCA"]
CEPILLO = globals()["CEPILLO"]
CENCERRO = globals()["CENCERRO"]
SEMILLAS = globals()["SEMILLAS"]
AGOTADA = globals()["AGOTADA"]
SENTADA = globals()["SENTADA"]
CAIDA = globals()["CAIDA"]
SILBAR = globals()["SILBAR"]
NEGAR = globals()["NEGAR"]
REVERENCIA = globals()["REVERENCIA"]
SIESTA = globals()["SIESTA"]
BANO = globals()["BANO"]
BANO_TOALLA = globals()["BANO_TOALLA"]
TUMBADA = globals()["TUMBADA"]
LECHERA_BEBER = globals()["LECHERA_BEBER"]
ATRAS = globals()["ATRAS"]
TIJERAS = globals()["TIJERAS"]
LEVANTAR = globals()["LEVANTAR"]
BODA = globals()["BODA"]
SALUDO = globals()["SALUDO"]
BAILE = globals()["BAILE"]
MANOS = globals()["MANOS"]

# Fotogramas sueltos del chico con su imagen de ella, para acciones que no
# siguen el orden de un ciclo.
FIJOS = {}
# Se seca el sudor (FATIGUED_1_S): de pie, se gira, baja la cabeza, saca la
# toalla y se la pasa por la cara.
FIJOS.update({340: TOALLA + 0, 341: TOALLA + 1, 342: TOALLA + 2, 343: TOALLA + 3,
              344: TOALLA + 4, 345: TOALLA + 5, 346: TOALLA + 6})
# Se marea (FATIGUED_SW_4): brazo fuera, mano a la frente, cabeza hacia atrás.
FIJOS.update({610: CANSADA + 0, 611: CANSADA + 1, 612: CANSADA + 2,
              613: CANSADA + 3, 614: CANSADA + 4})


def _fijos(frente, espaldas, imagenes_frente, imagenes_espaldas):
    """Fotogramas del chico por dirección (S, SW, W de frente; NW, N de
    espaldas), cada uno con la imagen de ella en la misma posición."""
    for fotos in frente:
        FIJOS.update(zip(fotos, imagenes_frente))
    for fotos in espaldas:
        FIJOS.update(zip(fotos, imagenes_espaldas))


# Pescar: lanza (caña arriba), espera (caña abajo), recoge, saca el pez.
_fijos([(96, 97, 535, 536), (88, 89, 92, 93), (537, 538, 539, 540)],
       [(541, 542, 543, 544), (581, 588, 595, 602)],
       [PESCA + 2, PESCA + 1, PESCA + 7, PESCA + 3],
       [PESCA + 4, PESCA + 5, PESCA + 6, PESCA + 0])
# Cepillar a la vaca o al caballo: el cepillo va de un lado a otro.
_fijos([(480, 481, 482), (485, 486, 487), (490, 491, 492)],
       [(495, 496, 497), (505, 506, 507)],
       [CEPILLO + 1, CEPILLO + 2, CEPILLO + 3],
       [CEPILLO + 4, CEPILLO + 0, CEPILLO + 5])
# Cencerro: arriba, en medio, abajo.
_fijos([(502, 510, 513), (519, 520, 521), (523, 524, 525)],
       [(527, 528, 529), (531, 532, 533)],
       [CENCERRO + 1, CENCERRO + 5, CENCERRO + 2],
       [CENCERRO + 3, CENCERRO + 4, CENCERRO + 0])
# Semillas (solo de frente): bolsa abajo, preparada y lanzando.
FIJOS.update({414: SEMILLAS + 1, 418: SEMILLAS + 2, 419: SEMILLAS + 0})
# Ordeñar: el chico está agachado; ella, agachada como al recoger cosas
# (74/75 de frente, 78/79 de espaldas). Solo los fotogramas propios de
# ordeñar: los de agacharse los comparten llenar la regadera, aterrizar…
_fijos([(503, 504), (511, 512), (514, 515)], [(517, 518), (500, 501)],
       [75, 74], [79, 78])
# Agotada (FATIGUED_2_S): brazos fuera, encogida, cabeza gacha y se endereza.
FIJOS.update(zip((180, 181, 182, 183, 347, 348, 349),
                 (AGOTADA + 1, AGOTADA + 2, AGOTADA + 3, AGOTADA + 4,
                  AGOTADA + 5, AGOTADA + 6, AGOTADA + 0)))
# Se sienta en el suelo agotada (FATIGUED_3_S) y se levanta. Al levantarse
# él sigue recto de frente (363 sentado mirando arriba, 364 de rodillas, 368
# y 369 de pie inclinado con la cabeza gacha, 373 de pie): ella, con sus
# dibujos de frente de BTN (la 296 sentada con los brazos fuera y los de
# AGOTADA, encogida, con la cabeza gacha y de pie con los brazos fuera), no
# con los de levantarse en diagonal. Sentado, el chico tiene siempre las
# piernas abiertas y alterna la cabeza alta con los ojos cerrados (354) y la
# cabeza gacha (358 y 359): ella, su 294 (sentada con las piernas separadas,
# la cabeza alta y los ojos cerrados) y sus 290 y 291. Hasta la 0.5.39 la
# 354 llevaba su 288 (en cuclillas con las piernas juntas y los ojos
# abiertos) y las piernas le cambiaban a cada paso.
FIJOS.update(zip((354, 358, 359, 363, 364, 368, 369, 373),
                 (SENTADA + 6, SENTADA + 2, SENTADA + 3, SENTADA + 8,
                  AGOTADA + 6, AGOTADA + 4, AGOTADA + 3, AGOTADA + 1)))
# Tropieza y cae de bruces (FATIGUED_4_SW, TRIPPING_SW).
FIJOS.update(zip((378, 379, 383, 388, 62, 66, 69),
                 (CAIDA + 0, CAIDA + 1, CAIDA + 3, CAIDA + 4,
                  CAIDA + 5, CAIDA + 6, CAIDA + 7)))
# Silbar (solo de frente): él, recto de frente, se lleva la mano a la boca;
# ella, de frente con la mano en la boca (vistas_herramientas.silbar, con su
# 80). Los de SILBAR de BTN son en diagonal.
FIJOS.update({250: "S_silba", 251: "S_silba", 252: "S_silba", 253: "S_silba"})
# Negar con la cabeza (484 no: es también el final de comer).
_fijos([(464, None, 463), (499, 508, 488)], [(516, None, 509)],
       [NEGAR + 1, NEGAR + 2, NEGAR + 5], [NEGAR + 0, NEGAR + 3, NEGAR + 4])
FIJOS.pop(None, None)
# Reverencia.
_fijos([(451, 456), (457, 458)], [(468, 483)],
       [REVERENCIA + 0, REVERENCIA + 1], [REVERENCIA + 2, REVERENCIA + 3])
# Siesta: se sienta, se tumba, duerme, despierta y se levanta.
FIJOS.update(zip((87, 90, 95, 98, 99, 156, 157, 158),
                 (SIESTA + 0, SIESTA + 2, SIESTA + 1, SIESTA + 3,
                  SIESTA + 4, SIESTA + 5, SIESTA + 6, SIESTA + 7)))
# Al levantarse de la siesta (NAPPING_WAKE_UP), el chico, después de
# incorporarse (157), se queda agachado en diagonal apoyando las manos
# delante (158, y 428 a 438) y luego se pone de pie. Ella: agachada en
# diagonal como al coger cosas (75) en 158 y, ya de pie, frotándose un ojo
# con el puño (34, su dibujo de BTN de andar con sueño con los pies juntos)
# de 428 a 438. Esos cinco son también el final de FATIGUED_SW_5 (anda
# dando cabezadas y se espabila), donde el chico sigue encorvado como antes:
# por eso no van agachada, que ahí se habría puesto en cuclillas de golpe.
# Hasta la 0.5.45, de 428 a 438 salía de pie mirando de frente (no tenían
# imagen: la de pie por defecto) mientras él seguía agachado de lado, y en
# 158 ya iba medio levantada. De la
# 0.5.46 a la 0.5.50 llevaban su SIESTA + 7 (sentada frotándose los ojos):
# se levantaba y volvía a sentarse, y
# adormilada acababa como sentada en el aire.
FIJOS.update({158: 75, 428: 34, 429: 34, 433: 34, 434: 34, 438: 34})

# Piezas de efecto (destellos, golpes, arcos de la hoz) que pueden ser la
# pieza más grande de un fotograma: no son el chico y se dejan como están.
# Trozos de la cabeza del chico que van aparte del cuerpo (al girar la hoz y
# al golpear con la azada, el hacha y el martillo): el juego los pinta encima
# de la estela del golpe, que así pasa por detrás de su gorra. Ella ya lleva la
# cabeza en su imagen: hasta la 0.5.38 iban vacíos (para que no asomara la
# gorra) y la estela le salía encima del pelo; desde la 0.5.39 llevan su
# cabeza recortada de su cuerpo en ese fotograma, en el mismo sitio y con su
# misma paleta (ver vistas_herramientas.pieza_cabeza y main).
HACHA_GOLPES = (84, 85, 86)   # sus golpes de hacha de frente (de espaldas no se ve la hoja)
CABEZAS_CHICO = {61, 65, 77, 78, 82, 83, 86, 107, 200, 202, 203, 204, 215, 216,
                 223, 224, 225, 226, 227, 228, 229, 230, 231, 232}
EFECTOS = {191, 199, 222, 296, 315, 652, 656, 657, 658, 663, 694}
# 475: las semillas que caen al suelo al sembrar (SEEDS, paso 5). Ocupan más
# que el cuerpo del chico y se tomaban por él: hasta la 0.5.38 llevaban su
# imagen de pie entera y ella salía dos veces en ese paso.
EFECTOS.add(475)
# La hoz: la del chico entera (hoja curva y mango corto) en las manos de ella
# o detrás de su cabeza, como él, en cada fotograma (ver
# vistas_herramientas.HOZ_POSES). La herramienta de 129-139 de ella (hoja en
# cuña con punta y mango largo) es la azada de BTN y no sale nunca: hasta la
# 0.5.21 iba entera en la hoz y hasta la 0.5.37 con la hoja curva del chico
# en su mango largo.
FIJOS.update({c: vistas_herramientas.hoz_nombre(c) for c in vistas_herramientas.HOZ_FOTOGRAMAS})

# Azada como el chico: al cargar la levanta (más cuanto más carga) y al
# golpear la clava delante y se queda ahí. La azada de HM64 es una pala
# cuadrada con remache, como la de 140-150 de ella (de frente 140-141 en
# alto, 142 bajando, 143-144 clavada; de espaldas 145-147 echándola atrás y
# 148-150 golpeando). La de 129-139 (hoja en cuña con punta) es la azada de
# BTN: no se parece a la del chico y no se usa.
_fijos([(575, 576, 577), (582, 583, 584), (589, 590, 591)],
       [(596, 597, 598), (603, 604, 605)], [140, 141, 141], [145, 145, 145])
_fijos([(578, 579, 580), (585, 586, 587), (592, 593, 594)],
       [(599, 600, 601), (606, 607, 608)], [143, 143, 144], [147, 147, 147])
# De lado (W, y E en espejo): al cargar, como en diagonal (140-141): el chico
# la levanta detrás con la hoja arriba a su espalda, como ella en 140-141
# (hasta la 0.5.37 llevaba la 142, con la pala bajando por delante a su
# izquierda: la de espaldas en alto, 145, parecía que miraba arriba). Al
# golpear, clavada delante de lado (143-144), como el chico de perfil.
FIJOS.update({592: 143, 593: 143, 594: 144})
# De espaldas en diagonal (NW, y NE en espejo), sus dibujos de BTN hacen lo
# mismo que el chico: al cargar echa la azada atrás por su derecha, cada
# nivel más abajo (145 en alto, 146 más baja, 147 casi en el suelo; él 596,
# 597 y 598), y al golpear la baja por delante a su izquierda (148, 149 y
# 150; él 599, 600 y 601, con la punta del mango asomando por la derecha en
# el último). Hasta la 0.5.38 tenía la 145 en las tres cargas y, al golpear,
# la 147 en espejo los tres pasos. Del 146 al 150, la cara de atrás de la
# hoja (en BTN casi negra) en el gris lila de la del chico: ver
# vistas_herramientas.AZADA_NW.
FIJOS[596] = 145
FIJOS.update({c: vistas_herramientas.azada_nw_nombre(c) for c in vistas_herramientas.AZADA_NW})

# Al clavar la azada el mango del chico sale por el lado a media altura y
# entra en el 40 % de arriba con el que se centra: ella quedaba corrida hacia
# la azada, lejos de su sombra. En esos fotogramas se centra solo con la
# cabeza (el 20 % de arriba) y, si se encuentran, por los pies: sus botas
# rojas donde los zapatos oscuros de él (la hoja de ella baja más que los pies).
# Comer (EATING) y las imágenes de ella de pie: se colocan por las botas (ver
# lienzo), como el ciclo de estar de pie.
COMER = {280, 281, 282, 283, 484, 248, 249}
DE_PIE = (0, 1)
# Andando y corriendo en diagonal (SW, NW y, en espejo, SE, NE) y de lado (W
# y E): el chico lleva la cabeza casi quieta (sube y baja 1 o 2 píxeles) y
# mueve los pies (en perspectiva el de delante se dibuja más abajo; corriendo
# los encoge en el aire). Los dibujos de ella en BTN cambian de altura de una
# pose a otra hasta 5 píxeles: puesta por el pie más bajo, la cabeza le subía
# y bajaba eso (y distinto en cada paso, como si cojeara). Ahora la cabeza
# sube y baja como la gorra de él respecto a estar de pie, sin que los pies
# se separen del suelo más de FLOTA_MAX píxeles ni se hundan más de HUNDE_MAX
# (los de él suben y bajan hasta 3 o 4: el de delante, más cerca de la
# cámara, se dibuja más abajo, y corriendo encoge los dos en el aire).
# {ciclo de andar o correr: su ciclo de estar de pie}.
DE_PIE_DIAG = {6: 1, 7: 2, 8: 3, 11: 1, 12: 2, 13: 3}
# Igual andando y corriendo con algo en brazos en diagonal y de lado (de
# frente y de espaldas, desde la 0.5.38, van rectas y se colocan por la
# cabeza como al andar: ver _RECTA_LLEVAR).
# Ahí, de pie lleva una de las poses de andar (64 o 68, la más baja), no una
# neutra: la referencia es la media del ciclo (None), así solo se quita el
# bote, sin subirla ni bajarla en conjunto (con la de pie se hundía 3 píxeles
# en todo el ciclo).
DE_PIE_DIAG.update({c: None for c in range(40, 50) if c not in (40, 44, 45, 49)})
FLOTA_MAX, HUNDE_MAX = 3, 3
# Corriendo en diagonal y de lado con su correr de BTN (14-23, ver _CORRER),
# que va agachado en la zancada, mientras la gorra del chico apenas baja. Con
# su pose de pie como referencia se quedaba 2-3 píxeles en el aire en todo el
# ciclo de lado, y de espaldas se hundía 3 en el suelo. Ahora la referencia es
# la media del ciclo (None), como al llevar cosas, y nunca se hunde: en la
# zancada sube 1-3 píxeles, como el chico, que ahí va en el aire.
CORRER_DIAG = (11, 12, 13)
DE_PIE_DIAG.update({c: None for c in CORRER_DIAG})
HUNDE_MAX_CORRER = 0
# Fotogramas del chico de pie mirando abajo (S) y arriba (N).
DE_PIE_RECTA = {"S": 0, "N": 12}
# Y de pie con algo en brazos (sus ciclos de andar y correr llevando algo se
# miden respecto a estos).
DE_PIE_RECTA_LLEVA = {"S": 63, "N": 76}
# Sus animaciones de estar de pie mirando abajo y arriba (ciclos de RITMOS).
ANIM_DE_PIE = {"S": 0, "N": 4}
ANIM_DIAGONAL = {False: 1, True: 3}  # de frente y de espaldas
# Lo que tiene que moverse el chico (en píxeles) para que ella le siga de
# espaldas al golpear (ver herramienta_fijo).
HERR_SIGUE_SUELAS = 3
# Al cargar la hoz (la hoz en alto o de canto a un lado): en horizontal, por
# sus botas rojas sobre los pies de él (ver lienzo).
CARGA_POR_BOTAS = {192, 194, 195, 184, 186, 187, 217, 218, 219,
                   259, 264, 269, 287, 288, 290}
# Al levantarse de la siesta, ya de pie frotándose el ojo (428-438, ver
# FIJOS): el dibujo del chico se corre 4 píxeles de lado mientras se
# incorpora, y ella, que está quieta, se corría con él. Sus pies van
# encima de la sombra (el 20 % de abajo de la figura, botas_x) y luego los
# píxeles que dice el valor, para que las botas queden donde de pie: con
# tmp/medir_botas.py (centro de lo rojo) quedaban a 1,5 y en STANDING_SW
# están a -0,5. Sin eso, al acabar daba un saltito de lado.
QUIETA_DE_PIE = {428: -2, 429: -2, 433: -2, 434: -2, 438: -2}
# Negar con la cabeza, igual: el chico no mueve los pies y ella, hasta la
# 0.5.51, en diagonal los corría 1,5 píxeles de lado en cada sacudida (464 y
# 463 a -2 y el 484 a -0,5, como de pie) y de espaldas hasta 2 (516 a 1, 509
# a 4,5 y de pie, el 9, a 2,5).
QUIETA_DE_PIE.update({463: 0, 464: 0, 509: 0, 516: 0})


def modo_botas(c, g):
    """Cómo se alinea en horizontal el fotograma c del chico con la imagen g."""
    if c in CARGA_POR_BOTAS:
        return "rojas"
    return g in DE_PIE or c in COMER or c in QUIETA_DE_PIE


SOLO_CABEZA = {578, 579, 580, 585, 586, 587, 592, 593, 594,
               599, 600, 601, 606, 607, 608}
# Lo mismo al golpear con el hacha: en BTN se inclina mucho hacia delante y
# quedaba lejos de la sombra (el chico golpea sin moverse de su sitio).
SOLO_CABEZA |= {362, 334, 329, 386, 372, 5, 440, 437, 436,
                558, 557, 447, 573, 572, 571}

# Hacha: al cargar la sube más por nivel; al golpear, como el chico, el hacha
# ya está abajo (BTN 84-86 de frente, 90-92 de espaldas; antes se quedaba
# con el hacha levantada todo el golpe). El chico golpea más agachado cuanto
# más cargó (386, 372 y 5 de más a menos) y se levanta: ella igual, con 86
# (la más agachada), 85 y 84 (92, 91 y 90 de espaldas). Hasta la 0.5.38 iban
# al revés y ella se agachaba cuando él se levantaba.
_fijos([(7, 8, 323), (1, 2, 4), (390, 432, 435)],
       [(442, 445, 446), (560, 569, 570)], [81, 82, 83], [87, 88, 89])
_fijos([(362, 334, 329), (386, 372, 5), (440, 437, 436)],
       [(558, 557, 447), (573, 572, 571)], [86, 85, 84], [92, 91, 90])
# De espaldas en diagonal, esos 92, 91 y 90 con la hoja del hacha del chico
# asomando por su izquierda (ver vistas_herramientas.HACHA_NW_POSES).
FIJOS.update({c: vistas_herramientas.hacha_nw_nombre(c) for c in vistas_herramientas.HACHA_NW_POSES})
# Martillo: cuanto más carga, más arriba (93, 94 y 95; en el nivel 3 se echa
# atrás con los ojos cerrados, como el chico en 13). Hasta la 0.5.38 los
# niveles 1 y 2 tenían la misma (93).
_fijos([(303, 305, 306), (10, 11, 13), (335, 336, 337)],
       [(375, 376, 377), (391, 392, 395)], [93, 94, 95], [99, 100, 101])
# Los golpes de martillo, más abajo (MARTILLO_GOLPES).

# Rectos hacia abajo (S) y hacia arriba (N), como el chico: BTN solo la dibuja
# con herramientas en diagonal y hacia abajo salía igual que en las dos
# diagonales. Poses de vistas_herramientas.py: su cuerpo recto (de frente o de
# espaldas, de sus dibujos) y la herramienta tal cual la lleva el chico en ese
# fotograma (mango recto), con sus guantes donde las manos de él.
for _herr, _carga_s, _golpe_s, _carga_n, _golpe_n in (
        ("azada", (575, 576, 577), (578, 579, 580), (603, 604, 605), (606, 607, 608)),
        ("hacha", (7, 8, 323), (362, 334, 329), (560, 569, 570), (573, 572, 571)),
        ("martillo", (303, 305, 306), (310, 311, 313), (391, 392, 395), (396, 397, 430))):
    FIJOS.update({c: "HERR_%s_S_carga" % _herr for c in _carga_s})
    FIJOS.update({c: vistas_herramientas.golpe_s_nombre(_herr, c) for c in _golpe_s})
    FIJOS.update({c: "HERR_%s_N_carga" % _herr for c in _carga_n})
    FIJOS.update({c: "HERR_%s_N_golpe" % _herr for c in _golpe_n})
# Los niveles 2 y 3 de cargar, rectos: cada uno con la herramienta del chico
# de su fotograma (ver vistas_herramientas.CARGAS); hasta la 0.5.39 los tres
# niveles tenían la pose del 1.
for _herr, _lados in vistas_herramientas.CARGAS.items():
    for _lado, _fs in _lados.items():
        FIJOS.update({c: vistas_herramientas.carga_nombre(_herr, _lado, c) for c in _fs})
# Regadera: cada fotograma del chico con la pose de ella que riega hacia el
# mismo lado. Cuando él gira y riega hacia la derecha, ella en espejo.
# Al cargar en diagonal y de lado (623-625 y 630-632) y de frente girado
# (617 y 618), él sube la regadera poco a poco delante de él: abajo, a la
# altura del pecho y a la del hombro, inclinada. Ella, igual: 167 (abajo),
# 168 (al pecho) y 169 (al hombro). Hasta la 0.5.43, en los niveles 2 y 3,
# la 172, con la regadera junto a la cara, que parecía flotar.
FIJOS.update({
    616: 175, 617: 167, 618: 168, 619: 174, 620: 174, 621: 172,
    623: 167, 624: 168, 625: 169, 626: 168, 627: 169, 628: 172,
    630: 167, 631: 168, 632: 169, 633: 168, 634: 169, 635: 170,
    637: 179, 638: 179, 639: 179, 640: 178, 641: 186, 642: 184,
    644: 180, 645: 180, 646: 181, 647: 181, 648: 188, 649: 183,
    651: 188, 653: "ESPEJO_168", 654: 181, 655: "ESPEJO_169"})
# De espaldas a nivel 3 (WATERING_CAN_3_N) riega de derecha a izquierda: el
# chico gira al noreste (651 regando, 654 con la regadera arriba), se pone
# recto (649) y gira al noroeste (641 y 640, con 186 y 178). Al cargar el
# nivel 3 (646) ya está girado al noreste con la regadera fuera a la
# derecha. Ella, como de frente (653 y 655): sus dibujos del noroeste en
# espejo. Hasta la 0.5.39 llevaba ahí 188 y 181 (de espaldas, con la
# regadera en alto a su derecha), que no riegan hacia ese lado.
FIJOS.update({646: "ESPEJO_186", 651: "ESPEJO_178", 654: "ESPEJO_186"})
# De frente y de espaldas (desde la 0.5.39), la regadera del chico, morada, en
# las manos de ella (ver vistas_herramientas.REG_POSES): hasta la 0.5.38,
# también ahí sus dibujos de regar en diagonal.
FIJOS.update({c: vistas_herramientas.regadera_nombre(c) for c in vistas_herramientas.REG_POSES})
FIJOS[644] = "NL"
# Llenar la regadera o la botella, ordeñar, subir y bajar del caballo: el
# chico se agacha; ella también.
FIJOS.update({277: 74, 285: 75, 286: 74, 297: 75, 298: 74, 622: 75,
              629: 78, 636: 79, 643: 78, 650: 79})
# De frente y de espaldas (S y N), recta como el chico (277 y 285; 643 y
# 650), no en diagonal: ver AGACHADA_S y AGACHADA_N. Ordeñando, él sube y baja
# la cabeza (503 y 504; 500 y 501): ella pasa de una a otra. Al levantarse
# con lo que ha cogido (60 y 67, casi iguales a 63 y 76), con algo en brazos.
FIJOS.update({277: "S_ag1", 285: "S_ag2", 503: "S_ag2", 504: "S_ag3",
              643: "N_ag1", 650: "N_ag2", 500: "N_ag2", 501: "N_ag1",
              60: "SL", 67: "NL"})
# De lado (W), el chico se agacha y salta de tres cuartos de espaldas (298,
# 622; ordeñando, 514 y 515; en el aire, 164). Ella, con sus diagonales de
# cara (74/75 y 24), como en todo lo demás de lado: desde la 0.5.42, mirando
# a un lado coge y usa las herramientas en la casilla de abajo (ver
# getOffsetTileCoordinates en mod/src/granjera.c) y se agacha hacia ella. Hasta
# la 0.5.41, sus diagonales de espaldas (78/79 y 25): se agachaba mirando
# arriba.
FIJOS.update({298: 74, 622: 75, 514: 75, 515: 74, 164: 24})
# En diagonal, al levantarse con lo que ha cogido (64, 68 y 72 del chico), de
# pie con algo en brazos (sus 64 y 68), no de pie sin nada (1 y 0).
FIJOS.update({64: 64, 68: 64, 72: 68})
# Brazos en alto (vistas_rectas.brazos_arriba), de frente (S_arriba) y de
# espaldas (N_arriba): al saltar o caer (155 y 159), al enseñar algo (791 y
# 795, más abajo con la pluma azul; de frente, mirando arriba como él), al levantar lo que va a lanzar (205) y al subir algo hasta la mochila
# (161, 425, 426; 176, 177, 178). Saltando con algo en brazos (185 y 201) y
# lanzando de espaldas (213 y 214), con algo en brazos; al soltar lo que lanza
# (206) y al acabar de guardarlo (427 y 179), de pie.
FIJOS.update({155: "S_arriba", 161: "S_arriba", 425: "S_arriba", 426: "S_arriba",
              205: "S_arriba", 206: "S", 427: "S", 185: "SL",
              159: "N_arriba", 176: "N_arriba", 177: "N_arriba", 178: "N_arriba",
              179: "NL", 201: "NL", 213: "NL", 214: "NL"})
# Saltando con algo en brazos, en diagonal: con él en brazos (64 y 68), no
# con una mano arriba (24 y 25), que es saltar sin nada.
FIJOS.update({189: 64, 193: 64, 197: 68})
# Lanzar en diagonal de frente: primero la mano arriba (28) y luego el brazo
# estirado (27), como el chico; iban al revés. De espaldas ya iban bien (29 y
# 30).
FIJOS.update({207: 28, 208: 27, 209: 28, 210: 27})
# Meter algo en la mochila en diagonal: él sube lo que lleva hasta el hombro
# y ella se agachaba (74/75, 78/79). Ahora, con los brazos en alto (LEVANTAR
# + 2 de frente, + 0 de espaldas) y al acabar, de pie.
FIJOS.update({162: LEVANTAR + 2, 163: LEVANTAR + 2, 165: LEVANTAR + 2, 166: 1,
              167: LEVANTAR + 2, 169: LEVANTAR + 2, 170: LEVANTAR + 2, 171: 1,
              172: LEVANTAR + 0, 173: LEVANTAR + 0, 174: LEVANTAR + 0, 175: 0})

# --- Revisión acción por acción (tmp/comparar_acciones.py) ---------------
# Cada fotograma del chico con la pose de ella que más se le parece.
# Tropieza de bruces (TRIPPING en todas las direcciones; Back to Nature solo
# lo trae en diagonal de frente): cae, en el suelo, se incorpora, de pie.
for _fotos in ((679, 681, 682, 683, 684, 685, 687, 689),
               (698, 700, 701, 702, 703, 704, 705, 706),
               (718, 720, 721, 722, 723, 724, 725, 726),
               (708, 710, 711, 712, 713, 714, 715, 716)):
    FIJOS.update(zip(_fotos, (CAIDA + 4, CAIDA + 5, CAIDA + 6, CAIDA + 7,
                              CAIDA + 8, CAIDA + 8, CAIDA + 9, CAIDA + 10)))
# De frente y de espaldas él cae recto (de bruces hacia la cámara o hacia el
# otro lado): ella, con las poses rectas de vistas_herramientas.tropiezo
# (cayendo, en el suelo y apoyando las manos) y, al levantarse, con sus
# dibujos de frente de BTN (la 296, agachada con los brazos fuera, y la 282,
# de pie con los brazos fuera) y de espaldas agachada y de pie.
FIJOS.update({679: "S_cae", 681: "S_tumbada", 682: "S_tumbada", 683: "S_tumbada",
              684: "S_tumbada", 685: "S_cae", 687: SENTADA + 8, 689: AGOTADA + 1,
              708: "N_cae", 710: "N_tumbada", 711: "N_tumbada", 712: "N_tumbada",
              713: "N_apoya", 714: "N_apoya", 715: "N_ag1", 716: "N"})
# En diagonal hacia atrás (NW, y NE en espejo) él también cae de espaldas, y
# BTN solo tiene la caída de cara a la cámara: ella, con las de espaldas de
# arriba, y al final de pie en su diagonal hacia atrás (la 0).
FIJOS.update({718: "N_cae", 720: "N_tumbada", 721: "N_tumbada", 722: "N_tumbada",
              723: "N_apoya", 724: "N_apoya", 725: "N_ag1", 726: 0})
# Final del desmayo y del tropiezo en diagonal: en el suelo y se levanta.
FIJOS.update({691: CAIDA + 7, 692: CAIDA + 8, 693: CAIDA + 8, 695: CAIDA + 9, 696: CAIDA + 10})
# Esquilar: de frente (S, SW, W) y de espaldas (NW, N).
_fijos([(771, 772, 773, 774), (775, 776, 777, 778), (779, 780, 781, 782)],
       [(783, 784, 785, 786), (787, 788, 789, 790)],
       [TIJERAS + 1, TIJERAS + 2, TIJERAS + 7, TIJERAS + 3],
       [TIJERAS + 0, TIJERAS + 6, TIJERAS + 4, TIJERAS + 5])
# Dar de comer a las gallinas: de frente como al sembrar (bolsa abajo,
# metiendo la mano, lanzando); de espaldas, de pie y lanzando.
_fijos([(439, 443, 444, 448), (469, 470, 471, 472), (452, 453, 454, 455)],
       [(459, 460, 461, 462), (489, 493, 494, 498)],
       # Con el saco beige del chico, no con su bolsa fucsia de sembrar
       # (vistas_herramientas.pienso).
       [vistas_herramientas.pienso_nombre(SEMILLAS + k) for k in (1, 2, 2, 0)],
       [0, 0, 29, 30])
# Beber de la lechera y, con alcohol, mareada después.
FIJOS.update({747: LECHERA_BEBER + 0, 745: LECHERA_BEBER + 1, 746: LECHERA_BEBER + 2,
              748: LECHERA_BEBER + 4, 749: LECHERA_BEBER + 3, 750: LECHERA_BEBER + 4,
              751: 10, 752: 11, 753: 10, 754: 12, 755: 13})
# La ocarina (OCARINA_1, 2 y 3): la saca a la cintura (892) y la toca en la
# boca (893-895), con la ocarina del chico (vistas_herramientas.ocarina).
# Hasta la 0.5.38, sus dibujos de silbar (308 y 309), sin ocarina y con las
# manos lejos de la boca.
FIJOS.update({c: vistas_herramientas.ocarina_nombre(c) for c in vistas_herramientas.OCARINA_FOTOGRAMAS})
# Enseña la pluma azul o lo que acaba de conseguir.
# De frente y de espaldas (791 y 795), rectas: S_ensena (brazos en alto,
# mirando arriba) y N_arriba.
FIJOS.update({791: "S_ensena", 792: LEVANTAR + 2, 793: LEVANTAR + 2,
              794: LEVANTAR + 3, 795: "N_arriba", 801: LEVANTAR + 2})
# Saludar con la mano.
FIJOS.update({550: 32, 551: 33, 552: 34, 556: 36, 561: 37, 562: 38})
# Mirar arriba (de frente; de espaldas no se le ve la cara).
FIJOS.update({522: 80, 526: 80, 530: 80, 534: 80})
# Subir al árbol (al pulsar A junto al árbol de la montaña): el juego elige
# el dibujo según hacia dónde mira (setEntityDirectionalAnimation con
# TREE_CLIMBING_1_N), así que se ven los tres: de espaldas (739-741), en
# diagonal de espaldas (736-738) y de lado (733-735). Hasta la 0.5.46 no
# tenían dibujo de ella y salía de pie.
# - De espaldas, el chico abraza el tronco (no se le ven las manos) y alterna
#   los pies: ella, de espaldas sin manos, como cuando lleva algo (NL), y en
#   739 y 741 con el paso de cada pierna (N_a2L y N_b2L).
# - En diagonal de espaldas, él agarra el tronco con el brazo izquierdo
#   adelantado: ella, su 364 (el guante levantado a la izquierda) y su 25 (de
#   espaldas en el aire con la mano arriba, la de saltar al árbol), alternando.
# - De lado, él lleva las dos manos delante a la altura de la cara: ella, como
#   en sus otras poses de lado, en diagonal de frente: la 366 (el brazo
#   levantado) y la 24 (en el aire con la mano arriba), alternando.
FIJOS.update({740: "NL", 739: "N_a2L", 741: "N_b2L",
              737: LEVANTAR + 0, 736: 25, 738: 25,
              734: LEVANTAR + 2, 733: 24, 735: 24})
# Boda, con su vestido de novia de BTN. Hasta la
# 0.5.38 llevaba la falda rosa con flores de otra escena (238-241), de pie de
# lado salía en bañador (824 iba con el baño) y en el beso no se cambiaba:
# salía él. Andando hacia abajo a la izquierda él da un paso con los brazos
# pegados (767, 768) y otro con los brazos abiertos (769, 770), como en su
# andar normal, y entre uno y otro pasa por 766 (también de pie). En BTN ella
# anda balanceando los brazos: sus dibujos 3, 4 y 5 son el balanceo, con
# la mano de fuera a media altura (3), lo más afuera (4) y casi tapada (5);
# los 1 y 2 son con las manos juntas. Ella: 767-768 su 5 (brazos pegados),
# 766 su 3 (de paso) y 769-770 su 4 (abiertos): el brazo va y viene sin
# juntar las manos. Hasta la 0.5.48 el paso con los brazos pegados era su 2 y
# su 5 y el otro su 3 y su 4: dentro de un mismo paso juntaba las manos y
# sacaba el brazo de golpe; en la 0.5.49, solo las manos juntas (su 1 y su
# 2), y quedaba rígida. De lado, de pie (824) y el beso (817 de pie, 821
# acercándose, 822 el beso, 120 tics): sus dibujos de lado (el juego los da
# la vuelta, como los de él).
FIJOS.update({766: BODA + 3, 767: BODA + 5, 768: BODA + 5, 769: BODA + 4, 770: BODA + 4,
              824: BODA + 0, 817: BODA + 0, 821: BODA + 6, 822: BODA + 7})
# Los del balanceo miden distinto (el 3 y el 4, dos columnas más por el brazo
# que sale): puestos por los pies (el vestido) se movían de lado. Van con la
# cabeza donde la del 1 (ver colocar).
BODA_POR_CABEZA = (BODA + 3, BODA + 4, BODA + 5)
# Animaciones en que sus pies van siempre al suelo de toda la animación, como
# en los ciclos con ritmo propio (pies_fijos, en main). Andando vestida de
# novia: en 768 el chico encoge las piernas sin subir la cabeza, y ella,
# puesta por los pies (con el vestido no se le ven), daba un saltito.
SUELO_FIJO = ("WEDDING_WALKING_SW",)
# Bailar (la Fiesta de las Flores y la de la Cosecha) y sonrojarse, desde la
# 1.0.4. El juego solo tiene esas animaciones mirando a la derecha (los dibujos
# en espejo) y hasta la 1.0.3 mapear() se saltaba las que van en espejo: se
# quedaban sin dibujo de ella y salía el chico. Al bailar se le ve de
# espaldas: 852 de pie, 853 un saltito con un pie delante, 854 y 855 en el
# aire con un pie colgando, 856 y 857 con el otro. Ella, sus dibujos de
# espaldas en diagonal, que son los mismos pasos: 0 de pie, 7 y 6 con un pie
# delante y 8 y 9 con el otro. Luego se vuelve de frente con el brazo estirado
# (858) y la mano en alto (859): sus gestos de BTN.
FIJOS.update({852: 0, 853: 7, 854: 8, 855: 9, 856: 7, 857: 6, 858: SALUDO + 0, 859: SALUDO + 2})
# La vuelta, que el chico da con fotogramas de andar, uno por cada dirección:
# desde la 1.0.7, los mismos dibujos que con el traje (más abajo), que en BTN
# también existen con su ropa: abre los brazos al girar (4 y 5) y los cierra al
# acabar (6, 7 y 0). Hasta la 1.0.6 iba con sus zancadas de andar (3, 2, 8 y 9)
# puestas por los pies, y en la 2, que va agachada, la cabeza le bajaba 4
# píxeles de golpe; la gorra del chico no baja más de 1. Sus ciclos de andar no
# usan estos (ver RITMOS): estos fotogramas sueltos solo salen al bailar.
BAILE_VUELTA = {26: 1, 21: 4, 16: 5, 23: 5, 28: 5, 102: 6, 38: 7, 100: 0}
FIJOS.update(BAILE_VUELTA)
# En la Fiesta de las Flores, si es la Diosa, baila con su traje de flores.
# Mismos fotogramas del chico,
# otro dibujo de ella, y el mod elige según la escena (granjera_con_traje, en
# granjera.c); los que no están aquí salen con su ropa de siempre.
# - Los pasos: los mismos dibujos de antes, que en BTN también existen con el
#   traje, en el mismo orden (1 = 0, 6 a 9 = 6 a 9).
# - La vuelta, que el chico da con fotogramas de andar: abre los brazos al
#   girar y los cierra al acabar, con sus dibujos en el orden de BTN: 4, 0 y 5
#   de frente, y 6, 7 y 1 de espaldas.
# - En vez del saludo, el final de su baile en BTN: cierra los ojos (16) y hace
#   la reverencia (17). Con el traje no tiene ningún dibujo saludando.
TRAJE = {852: BAILE + 1, 853: BAILE + 7, 854: BAILE + 8, 855: BAILE + 9, 856: BAILE + 7, 857: BAILE + 6,
         26: BAILE + 4, 21: BAILE + 0, 16: BAILE + 5, 23: BAILE + 5, 28: BAILE + 5,
         102: BAILE + 6, 38: BAILE + 7, 100: BAILE + 1,
         858: BAILE + 16, 859: BAILE + 17}
# Echar pétalos en el desfile de la Fiesta de las Flores, desde la 1.0.6.
# Las chicas del juego cogen pétalos de una cesta con las dos manos, estiran el
# brazo cerrando los ojos y los sueltan, dos veces. BTN no la dibujó haciéndolo,
# pero en el saludo (el mismo grupo) tiene los mismos pasos y mirando al mismo
# lado que ellas: las manos juntas por delante, el brazo estirado y la mano en
# alto, riendo; en los tres, las botas y lo alto del pelo están donde de pie. El
# chico no tiene ese gesto: la escena (herramientas/diosa_escena.py) le pone tres
# animaciones suyas de un solo fotograma (agachado, 297 y 286, y mirando arriba,
# 522) para llevar el ritmo de las chicas, y mientras dura el mod pone estos en
# su lugar (granjera_echa_petalos, en granjera.c). Los de sembrar (SEMILLAS) no
# valen: son de frente y con la bolsa.
PETALOS = {297: MANOS, 522: SALUDO + 0, 286: SALUDO + 2}
# De pie con el traje mirando de frente y de espaldas en diagonal, para colocar
# los dibujos del baile (ver colocar_baile).
TRAJE_DE_PIE = {1: BAILE + 4, 3: BAILE + 1}
# Desde la 1.0.5 puede ser ella la Diosa de las flores, y entonces lo lleva
# desde el desfile hasta el final de la fiesta, también andando por la plaza y
# hablando con la gente: sus ciclos (TRAJE_RITMOS, más abajo, después de los de
# su ropa) y lo demás que puede hacer allí, aquí. No hay dibujos con el traje
# cogiendo, comiendo, silbando ni dormida, así que:
# - coger, dejar, tirar y guardar algo: con las manos por delante (el 10; recta y
#   de espaldas, las vistas de vistas_traje), y agachándose un poco al cogerlo;
#   de frente en diagonal, el gesto de bajar es la reverencia (17);
# - comer: se lo lleva a la boca (11, las manos al pecho mirando arriba),
#   mastica mirando abajo (10), cierra los ojos (16) y de pie (4);
# - silbar: el 11;
# - la siesta: se queda dormida de pie (16), y se despierta de golpe (11).
TRAJE_FIJOS = {
    277: "TS_ag1", 285: "TS_ag2", 60: "TSL", 205: "TSL", 206: "TS",
    286: BAILE + 10, 297: BAILE + 17, 64: BAILE + 10, 207: BAILE + 10, 208: BAILE + 4,
    298: BAILE + 10, 622: BAILE + 17, 68: BAILE + 10, 209: BAILE + 10, 210: BAILE + 4,
    629: "TB1_ag1", 636: "TB1_ag2", 72: "TB1L", 211: "TB1L", 212: BAILE + 1,
    643: "TN_ag1", 650: "TN_ag2", 67: "TNL", 213: "TNL", 214: "TN",
    161: "TSL", 425: "TSL", 426: "TSL", 427: "TS",
    162: BAILE + 10, 163: BAILE + 10, 165: BAILE + 10, 166: BAILE + 4,
    167: BAILE + 10, 169: BAILE + 10, 170: BAILE + 10, 171: BAILE + 4,
    172: "TB1L", 173: "TB1L", 174: "TB1L", 175: BAILE + 1,
    176: "TNL", 177: "TNL", 178: "TNL", 179: "TN",
    280: BAILE + 11, 281: BAILE + 10, 282: BAILE + 10, 283: BAILE + 10, 484: BAILE + 16, 248: BAILE + 4, 249: BAILE + 4,
    250: BAILE + 11, 251: BAILE + 11, 252: BAILE + 11, 253: BAILE + 11,
    87: BAILE + 16, 90: BAILE + 16, 95: BAILE + 16, 98: BAILE + 16, 99: BAILE + 16,
    156: BAILE + 11, 157: BAILE + 4, 158: BAILE + 4,
    428: BAILE + 4, 429: BAILE + 4, 433: BAILE + 4, 434: BAILE + 4, 438: BAILE + 4,
}
# Dónde van (ver colocar_baile). Los pasos de espaldas, por la cabeza: donde la
# tiene de pie, subida los píxeles que sube la del chico en ese paso
# (BAILE_SALTOS: donde más coincide su gorra con la de estar de pie). El resto,
# donde los pone BTN: la esquina de cada dibujo respecto a la del de pie
# mirando al mismo lado (de la tabla de fotogramas que va delante del grupo).
# Menos los dos de espaldas de la vuelta (6 y 7): en BTN, andando, bajan la
# cabeza 2 y 1 píxeles más que de pie; aquí no, que el chico gira sin bajarla.
BAILE_SALTOS = {852: 0, 853: 1, 854: 4, 855: 8, 856: 4, 857: 8}
TRAJE_ESQUINA = {BAILE + _k: _v for _k, _v in enumerate((
    (-2, 1), (0, 0), (-2, 2), (0, 1), (0, 0), (-4, 2), (-4, 2), (-2, 1), (0, 1), (0, 2),
    (0, 0), (-1, -1), (-2, -3), (0, -2), (0, -2), (0, -3), (0, 0), (-3, 2)))}
BAILE_ESQUINA = {SALUDO + 0: (-6, -1), SALUDO + 2: (-4, -1), MANOS: (-2, 0), **TRAJE_ESQUINA, BAILE + 6: (-4, 0), BAILE + 7: (-2, 0)}
# Los de la vuelta con su ropa, igual (en BTN, la cabeza le baja 1 y 2 en el 4 y
# el 5; en los de espaldas, lo mismo que se les quita a los del traje).
VUELTA_ESQUINA = {1: (0, 0), 4: (-3, 1), 5: (-3, 2), 6: (-3, 0), 7: (-3, 0), 0: (0, 0)}
BAILE_DIBUJOS = range(BAILE, BAILE + 18)
BAILE_ESPALDAS = {0, 6, 7, BAILE + 1, BAILE + 6, BAILE + 7, BAILE + 8, BAILE + 9}
# Las vistas de vistas_traje que salen de los de espaldas en diagonal (TB1L...),
# en el sitio del suyo: van corridas LLEVA_NW_CORRIDA a la derecha.
TRAJE_ESQUINA.update({_g: (TRAJE_ESQUINA[BAILE + int(_g[2])][0] - vistas_traje.LLEVA_NW_CORRIDA,
                           TRAJE_ESQUINA[BAILE + int(_g[2])][1])
                      for _g in ["TB%dL" % _k for _k in vistas_traje.LLEVA_NW] + ["TB1_ag1", "TB1_ag2"]})
# Todos con el mismo lienzo, el de los ciclos (de pie es uno de ellos): si
# cambiara de tamaño a cada paso, a más de 30 fps se vería el recorte a medias
# (ver el lienzo fijo de los ciclos, en main).
BAILE_LIENZO = (56, 62)
# Sonrojarse (Popuri en la montaña, Elli en la granja y los créditos): el chico,
# de pie de frente en diagonal, se echa hacia atrás 1 píxel (742) y 2 (743) sin
# mover los pies, y la cara y la oreja se le ponen rojas. BTN no tiene ningún
# dibujo de ella sonrojada: es su dibujo de pie (el 1), echada hacia atrás lo
# mismo desde la cintura y con la piel de la cara multiplicada por lo que cambia
# la de él (la mediana de los píxeles de su cara en 742 y 743 entre los de estar
# de pie; ver sonrojar).
FIJOS.update({742: "SONROJO_1", 743: "SONROJO_2"})
SONROJO = {1: (1.0, 0.77, 0.64), 2: (1.0, 0.50, 0.22)}
SONROJO_VISTAS = {"SONROJO_%d" % _k for _k in SONROJO}
# Filas de su cara en ese dibujo, y en la última, desde qué columna (antes es
# la manga).
SONROJO_CARA = (14, 22, 8)
# Fila de la cintura en ese dibujo: lo de encima se mueve entero (cabeza, pelo,
# brazos y tirantes). Es donde menos se nota el paso de un píxel, porque el
# contorno ya va en diagonal; más arriba cortaba los mechones y la mano, y en la
# 25 caía en la junta de los dos trozos en que el juego parte el dibujo.
SONROJO_CINTURA = 31
# Adormilada (FATIGUED_SW_5): se frota los ojos, se estira y anda dando
# cabezadas con los ojos cerrados.
FIJOS.update({104: 12, 105: 34, 106: 35, 108: 12, 109: 13,
              409: 12, 413: 13, 423: 12, 424: 13})
# Martillo: el golpe contra el suelo. El chico tiene el martillo en el suelo
# desde el primer paso (la estela es el golpe), más agachado cuanto más cargó
# (14, 316 y 320 en SW), y se va levantando: ella con sus golpes de BTN, 96,
# 97 y 98, de menos a más agachada (102, 103 y 104 de espaldas). Hasta la
# 0.5.38 los golpes fuertes llevaban sus dibujos de levantar el martillo (94 y
# 95; 100 y 101, con el martillo a la derecha) y lo bajaba un paso tarde.
# Rectos (S y N): las poses de vistas_herramientas (arriba).
MARTILLO_GOLPES = {14: 96, 316: 97, 320: 98,
                   338: 96, 339: 97, 352: 98, 380: 102, 381: 103, 382: 104}
FIJOS.update(MARTILLO_GOLPES)
# Meterse en la cama: de espaldas, sube, se tumba y se queda dormida (816).
# Enferma (904), tumbada también.
FIJOS.update({812: 0, 813: 25, 814: TUMBADA + 1, 815: TUMBADA + 0,
              816: TUMBADA + 0, 904: TUMBADA + 0})
# Tumbada en la cama no va puesta por los pies: la cobija tapa lo que no llega a
# donde él tiene la cabeza, y ella, más baja, quedaba de 9 a 12 píxeles por
# debajo (hasta la 1.0.2, enferma solo asomaba el pelo y dormida, nada). Dónde
# empieza su figura (x, y) respecto al centro del dibujo de él: lo alto del
# pelo, en la fila de lo alto de su gorra; de lado, donde más coincide lo que se
# ve de los dos.
EN_CAMA = {814: (-21, -23), 815: (-10, -16), 816: (-17, -14), 904: (-15, -13)}
# El lienzo del 815, más alto de lo que hace falta: así su figura sigue en la
# misma esquina (10, 22), de donde la lee claire_acostada.py (hm64-pretendientes).
EN_CAMA_ALTO = {815: 76}
# Las vistas recortadas (en el agua) y la de montar a caballo se montan en
# main() (vistas_extra); aquí, qué fotograma lleva cuál.
# El 824 no es del baño: es el chico de pie de lado con el traje de la boda
# (WEDDING_STANDING_E). El baño (580) lo usa solo si mira al sur de la
# pantalla, y ahí él también sale con el traje: va con la boda (arriba).
FIJOS.update({823: "AGUA_0", 825: "TOALLA_0", 826: "TOALLA_1",
              836: BANO + 2, 837: BANO + 1, 838: BANO + 1,
              842: BANO + 3, 843: BANO + 4, 844: BANO + 4, 851: BANO + 3,
              848: "AGUA_3", 849: "AGUA_4", 850: "AGUA_5"})
# De frente y de espaldas (desde la 0.5.39), el cencerro, el cepillo, las
# tijeras y el saco de pienso del chico en las manos de ella donde él está
# recto (ver vistas_herramientas.OBJETOS); hasta la 0.5.38, también ahí sus
# dibujos en diagonal. Va al final: pisa las tablas de arriba.
for _que, (_poses, _cajas, _color) in vistas_herramientas.OBJETOS.items():
    FIJOS.update({c: vistas_herramientas.objeto_nombre(_que, c) for c in _poses})
# Pienso en NW: en 459, la pose de 460 (ver vistas_herramientas.PIE_POSES).
FIJOS[459] = vistas_herramientas.objeto_nombre("pienso", 460)
# Pienso de frente en diagonal (SW) y de lado (W): sus dibujos de pie en
# diagonal con el saco del chico (ver vistas_herramientas.PIE_SW_POSES).
FIJOS.update({c: vistas_herramientas.pienso_sw_nombre(c) for c in vistas_herramientas.PIE_SW_POSES})
FIJOS.update({c: vistas_herramientas.pienso_sw_nombre(m) for c, m in vistas_herramientas.PIE_W.items()})
# Cepillando de espaldas, en 506 él tiene el cepillo delante, con los dos
# brazos (no se ve): ella, con algo en brazos.
FIJOS[506] = "NL"

# Espacio del búfer de texturas del jugador (0x3000) que queda para el
# fotograma: al final de cada búfer va la paleta (4 + 512 bytes, alineado a 8).
BUFFER_SIZE = 0x3000
PALETTE_SLOT = 0x208
MAX_FRAME = BUFFER_SIZE - PALETTE_SLOT

# Solo se sustituyen los trozos grandes (el cuerpo); las piezas pequeñas
# (destellos, objetos sueltos) se quedan como en el original.
MIN_LENGTH = 0x400

# Ciclos de la granjera por categoría: (de frente, de espaldas), índices de
# imagen dentro del grupo de campo. Se elige el prefijo más largo que encaje.
CICLOS = {
    "STANDING": ([1], [0]),
    # BTN: 2/3 (frente) y 8/9 (espaldas) son las zancadas de cada pierna; 4-7
    # son poses de paso. HM64 hace paso, paso largo, paso y de pie por pierna:
    # la zancada de esa pierna durante los tres primeros, así va al ritmo del
    # chico (cambiar de pose en cada tiempo la hace parecer acelerada).
    "WALKING": ([3, 3, 2, 2], [9, 9, 8, 8]),
    "RUNNING": ([3, 3, 1, 2, 2], [9, 9, 0, 8, 8]),
    "HOLDING": ([64], [68]),
    "HOLDING_WALKING": ([65, 65, 64, 64], [70, 70, 71, 71]),
    "HOLDING_RUNNING": ([65, 65, 64, 64], [70, 70, 71, 71]),
    "HOLDING_NOD": ([64], [68]),
    "IN_AIR": ([24], [25]),
    "LANDING": ([1], [0]),
    "JUMPING": ([24], [25]),
    "JUMP_LANDING": ([1], [0]),
    "SICKLE_PREP": ([139], [134]),
    "SICKLE_SWING": ([132, 133], [137, 138]),
    "HOE_PREP": ([140], [145]),
    "HOE_STRIKE": ([143], [147]),
    "AX_PREP": ([81], [87]),
    "AX_STRIKE": ([82, 83, 84, 85, 86], [88, 89, 90, 91, 92]),
    "HAMMER_PREP": ([93], [99]),
    "HAMMER_STRIKE": ([94, 95, 96, 97, 98], [100, 101, 102, 103, 104]),
    "WATERING_CAN_PREP": ([167], [177]),
    "WATERING_CAN": ([168, 169, 170, 171, 172, 173, 174], [178, 179, 180, 184, 185, 186, 187]),
    "WATERING_CAN_FILL": ([175, 176], [181, 182]),
    "THROWING": ([27, 28], [29, 30]),
    "PICKING_UP": ([74, 75], [78, 79]),
    "PUT_IN_RUCKSACK": ([74, 75], [78, 79]),
    "CROUCHING": ([74, 75], [78, 79]),
    "TOOL_ACQUISTION_POSE": ([80], [80]),
    # El chico: mordisco con la mano en la boca, baja la mano, mastica (dos
    # fotogramas que alterna) y de pie. Ella (grupo de campo): 72 mordisco con
    # la boca abierta, 73 la mano baja y mastica, 61 manos al pecho.
    "EATING": ([72, 73, 61, 73, 1, 1, 1], [72, 73, 61, 73, 0, 0, 0]),
}

DIRECCIONES = ("S", "SW", "W", "NW", "N", "NE", "E", "SE")
ESPALDAS = ("NW", "N", "NE")

# Andar y correr con ritmo propio: el mod cambia la pose de ella con su propio
# reloj en vez de seguir los fotogramas del chico (sus poses se parecen mucho
# entre sí; las de ella no, y a su ritmo parecía que corría a toda prisa).
# Animación del chico -> (poses de ella, fotogramas de juego por pose). Las
# poses son índices del grupo de campo o nombres de vistas_nuevas.
# De frente y de espaldas rectas usa su diagonal: las vistas montadas a mano
# (vistas_nuevas.py) quedaban mal al lado de sus sprites de verdad.
# Brazos al ritmo del chico. Él abre los brazos en un paso de cada dos y en
# el otro los lleva pegados, con un fotograma de pie entre medias. De frente
# los abre en el segundo paso (andar 21, 22, 21 pegados, 3 de pie, 23, 24, 23
# abiertos, 3; correr 40, 41, 40, 42, 43, 44, 43, 42). De espaldas y de lado,
# en el primero (andar de espaldas 100, 101, 100 abiertos, 9, 102, 103, 102
# pegados, 9; correr 50, 51, 50, 52, 53, 54, 53, 52).
# Hasta la 0.5.25 ella hacía su ciclo de BTN (2, 4, 3, 5, dos fotogramas
# cada uno) y abría los brazos en los dos pasos (en 4 y en 5).
# Ahora pone una pose suya por cada fotograma de él:
# - la zancada con los brazos pegados (3; de espaldas 9; de lado 3);
# - de pie (1, 0; de lado 1);
# - el paso con los brazos abiertos (5, 7; de lado 4), con las manos a la altura de
#   la cintura, como él cuando los abre (comparados en
#   tmp/vistas/espaldas_manos.png y tmp/vistas/poses_andar_diag.png).
# De cada una hay dos dibujos en BTN (2 y 3, 4 y 5, 8 y 9, 6 y 7): va el que
# tiene la cabeza más cerca de la del chico en esos fotogramas, para que
# bote_como_el_chico la suba o la baje menos. Con 2, 4, 8 y W_2 se quedaba
# hasta 3 píxeles en el aire o hundida en el suelo.
_ANDAR = {"F": [3, 3, 3, 1, 5, 5, 5, 1], "B": [7, 7, 7, 0, 9, 9, 9, 0]}
_LLEVAR = {"F": [64, 66, 65, 67], "B": [70, 68, 71, 69]}
_VISTA = {"S": "F", "SW": "F", "W": "F", "NW": "B", "N": "B"}
# Las vistas rectas (S, W y N) que BTN no trae, montadas con sus dibujos en
# vistas_rectas.py (ver tmp/vistas/ocho_*.png): nombres de pose que main()
# convierte en imágenes. Andar de frente y de espaldas: zancada, de pie, la
# otra zancada, de pie. Las diagonales SW y NW siguen con sus sprites.
# De lado (W, y E en espejo), sus dibujos originales de la diagonal de frente,
# sin montar nada. Hasta la 0.5.26 iba un perfil
# montado (vr.perfil_mitades: la cara y el cuerpo de la diagonal de frente y
# el pelo de detrás de la de espaldas), que le cambiaba el pelo y le tapaba
# las orejas. Al ritmo del chico, que adelanta el brazo en el primer paso:
# brazos abiertos (4), de pie (1), zancada con los brazos pegados (3).
_RECTA_ANDAR = {"S": ["S_a1", "S_a2", "S_a1", "S", "S_b1", "S_b2", "S_b1", "S"],
                "W": [4, 4, 4, 1, 3, 3, 3, 1],
                "N": ["N_a1", "N_a2", "N_a1", "N", "N_b1", "N_b2", "N_b1", "N"]}
_RECTA_QUIETA = {"S": "S", "W": 1, "N": "N"}
# Llevando algo en brazos, de frente y de espaldas rectas (desde la 0.5.38;
# hasta la 0.5.37, su diagonal de BTN, _LLEVAR): sus poses de andar y correr
# rectas con las manos por delante (vistas_rectas.llevar_frente) o, de
# espaldas, sin manos ni antebrazos (vistas_rectas.llevar_espaldas), como el
# chico: de frente sus 63, 110-113 y 130-134; de espaldas sus 76, 126-129 y
# 150-154. Son poses rectas armadas, no una diagonal.
# De lado sigue su diagonal, como al andar.
_RECTA_LLEVAR = {"S": ["S_a1L", "S_a2L", "S_a1L", "SL", "S_b1L", "S_b2L", "S_b1L", "SL"],
                 "N": ["N_a1L", "N_a2L", "N_a1L", "NL", "N_b1L", "N_b2L", "N_b1L", "NL"]}
_RECTA_LLEVAR_CORRER = {"S": ["S_c1L", "S_c2L", "S_c1L", "S_cmL", "S_d1L", "S_d2L", "S_d1L", "S_cmL"],
                        "N": ["N_c1L", "N_c2L", "N_c1L", "N_cmL", "N_d1L", "N_d2L", "N_d1L", "N_cmL"]}
_RECTA_QUIETA_LLEVA = {"S": "SL", "N": "NL"}
# Correr en diagonal: su correr de BTN, 14-18 de frente y 19-23 de espaldas.
# Lleva los brazos
# abajo, como el chico, y tiene su misma forma:
# - de frente: zancada con los brazos pegados (15, y la larga 14), de pie (16)
#   y zancada con los brazos abiertos (17, y la larga 18);
# - de espaldas: brazo fuera (20, y el más fuera 19), de pie (21) y zancada
#   (22, y la larga 23).
# Van como los fotogramas del chico: 40, 41, 40, 42, 43, 44, 43, 42 de frente y
# 50, 51, 50, 52, 53, 54, 53, 52 de espaldas.
# De la 0.5.22 a la 0.5.26 corría con sus dibujos de andar. Los 32-35 y 36-39
# se habían tomado por su correr, pero llevan el puño en la cara y no lo son
# (el mod usa 34 y 35 para andar adormilada, ver FIJOS). Con ellos parecía que
# levantaba las manos.
_CORRER = {"F": [15, 14, 15, 16, 17, 18, 17, 16], "B": [20, 19, 20, 21, 22, 23, 22, 21]}
# Corriendo hacia abajo y hacia arriba (S y N): completamente de frente y
# completamente de espaldas, montada con sus piezas (BTN no la dibuja
# corriendo recto), como el chico (sus fotogramas 15, 20, 15, 25, 30, 35, 30,
# 25 de frente y 55, 56, 55, 57, 58, 59, 58, 57 de espaldas): en cada paso se
# ve un solo guante, el del brazo que viene hacia la cámara, bajado y
# abierto; el otro brazo va al fondo, subido junto al hombro y en sombra; un
# pie en el suelo y el otro subido por detrás de la otra pierna; en medio
# (_cm), los dos guantes y los dos pies. La cabeza sube y baja como la gorra
# de él (CABEZA_CORRER).
# - Hasta la 0.5.27 la carrera montada casi no se distinguía de andar (los
#   dos guantes a la vista y las dos botas en el suelo).
# - En la 0.5.28 iba su correr de BTN de la diagonal, y se veía torcida.
# De lado, su correr de BTN (ver _RECTA_ANDAR): brazos abiertos (17, 18), de
# pie (16) y zancada con los brazos pegados (15, 14), como el chico (45, 46,
# 45, 47, 48, 49, 48, 47: el brazo delante en el primer paso).
_RECTA_CORRER = {"S": ["S_c1", "S_c2", "S_c1", "S_cm", "S_d1", "S_d2", "S_d1", "S_cm"],
                 "W": [17, 18, 17, 16, 15, 14, 15, 16],
                 "N": ["N_c1", "N_c2", "N_c1", "N_cm", "N_d1", "N_d2", "N_d1", "N_cm"]}
# Cuánto baja la cabeza en cada una (negativo, sube), respecto a cuando está
# de pie (las _d, como las _c):
# - De frente, lo que baja la gorra del chico al correr hacia abajo (sus
#   fotogramas 15, 20 y 25; se comprueba al colocarlas): se agacha eso mismo
#   (vistas_rectas.correr_frente) y los pies siguen en el suelo.
# - De espaldas el chico se estira (la gorra le sube de 2 a 4 píxeles y el
#   pie de atrás le baja hacia la cámara); ella, la pierna de delante 1 más
#   larga (CORRER_ALARGA_N) y la cabeza 1 y 2 más arriba: en el medio paso
#   sigue con los pies en el suelo y en la zancada va 1 píxel en el aire.
CABEZA_CORRER = {"S_c1": 3, "S_c2": 4, "S_cm": 2, "N_c1": -1, "N_c2": -2, "N_cm": 0}
# Corriendo con algo en brazos (sus 130-134 y 150-154): de frente se agacha
# más que sin nada (la gorra baja hasta 6 píxeles en la zancada); de
# espaldas, como corriendo sin nada.
CABEZA_CORRER.update({"S_c1L": 3, "S_c2L": 5, "S_cmL": 2, "N_c1L": -1, "N_c2L": -2, "N_cmL": 0})
# Y lo que bajan las manos (vistas_rectas.correr_llevando): las del chico,
# de 10 píxeles sobre los pies de pie a 9 en el medio paso y 7 en la zancada.
BAJA_BRAZOS_LLEVAR = {"S_cmL": 1, "S_c1L": 2, "S_c2L": 3}
# Andando con algo en brazos, la gorra del chico va 1 píxel más abajo que
# de pie con algo en brazos (su 63 es 1 más alto que su 0) en los cuatro
# pasos, de frente y de espaldas. Ella se encoge ese píxel (con los brazos:
# las manos de él también bajan 1); si no, colocada por la cabeza, los pies
# se le hundían. De espaldas, en la zancada (2) ya baja 1 sin nada en brazos
# (el pie de delante se alarga, ver vistas_rectas.paso): ahí no se encoge.
ENCOGE_S_LLEVAR = {1: 1, 2: 1}
ENCOGE_N_LLEVAR = {1: 1, 2: 0}
# En los pasos (1, medio paso; 2, zancada), de frente y de espaldas:
# - el pie de atrás sube CORRER_PIE y se mete CORRER_PIE_DENTRO hacia el
#   centro, por detrás de la otra pierna y en sombra (como el del chico, que
#   en la zancada queda escondido);
# - el brazo del pie de atrás va al fondo: sube y se mete (CORRER_BRAZO[k][0]
#   y [1]), entero, en sombra y por detrás del pelo y del cuerpo; el otro
#   baja y se abre ([2] y [3]).
CORRER_PIE = {1: 3, 2: 5}
CORRER_PIE_DENTRO = {1: 1, 2: 2}
CORRER_ALARGA_N = 1
# De frente, desde la 0.5.30. Medido
# fotograma a fotograma contra el chico (sus 15, 20 y 25):
# - su pie de atrás es casi negro (brillo 20 frente a 59 del de delante) y
#   en la zancada queda escondido entero; el de ella iba al 0,8 y asomaba.
#   Ahora, con sus rojos oscuros (CORRER_PIE_SOMBRA), y en la zancada sube 8
#   y se mete 4: queda entero detrás de la otra pierna.
# - de su brazo de atrás solo asoma el codo en el medio paso y nada en la
#   zancada; el de ella era un trozo gris de 33 y 23 píxeles (con la rayita
#   suelta junto al hombro de la 0.5.29). Ahora no se ve (sube None).
# - su brazo de delante viene hacia dentro y en la zancada sube; el de ella
#   se abría hacia fuera y bajaba, y parecía que aleteaba. Ahora entra 1 y 2
#   y en la zancada sube 2.
# (sube, dentro, baja, fuera) como en vistas_rectas.correr_frente.
CORRER_PIE_S = {1: 3, 2: 8}
CORRER_PIE_DENTRO_S = {1: 1, 2: 4}
CORRER_PIE_SOMBRA = 0.45
# Desde la 0.5.31, el giro del tronco del chico (vistas_rectas.girar_tronco):
# su tronco se va 1 y 2 píxeles (medio paso y zancada) hacia el lado del
# brazo que va al fondo y el lado del brazo que viene se oscurece (de 104 a 68
# de brillo). El brazo de delante va con el tronco: ya entra 1 y 2 con
# el giro (fuera 0; en la 0.5.30 entraba con fuera -1 y -2).
# Desde la 0.5.36, sin la sombra (CORRER_SOMBRA_GIRO None): en ella oscurecía
# medio peto (hasta el azul marino) y, como salta de un lado al otro en cada
# paso y en el medio paso vuelve a ser claro, en el juego parecía que se le
# movía la panza. El chico casi no tiene sombra en el tronco al
# correr: su contraste va en las piernas (la de delante clara, la de atrás
# oscura). En la 0.5.36 el giro (1 y 2 píxeles) se quedaba.
# Desde la 0.5.37 tampoco gira (CORRER_GIRA 0): a ella el pelo le tapa los
# hombros y lo único que se veía correrse de lado a lado era el peto, y
# seguía pareciendo la panza. El tronco queda quieto, como
# al andar, y el brazo de delante vuelve a entrar 1 y 2 por sí mismo (fuera
# -1 y -2, como en la 0.5.30). girar_tronco se queda en vistas_rectas.
CORRER_GIRA = {1: 0, 2: 0}
CORRER_SOMBRA_GIRO = None
CORRER_BRAZO = {1: (None, 0, 1, -1), 2: (None, 0, -2, -2)}
# De espaldas, desde la 0.5.30: las piernas como hasta ahora y los brazos de
# sus dibujos corriendo de espaldas en diagonal (vistas_rectas.
# brazos_de_carrera), el 20 en el medio paso y el 19 en la zancada, como en
# su ciclo de BTN (_CORRER["B"]); el otro paso, en espejo. Con el dibujo entero (pelo, mochila y pierna) se veía girada.
CORRER_ESPALDAS_BTN = {1: 20, 2: 19}
# De frente, cuánto sube el pie de atrás (el otro se queda en el suelo):
# andando 2 en el medio paso y 4 en la zancada, corriendo 3 y 4. Va por
# detrás de la otra pierna y del peto y en sombra (PIE_ATRAS_SOMBRA), como el
# pie de atrás del chico, que es más oscuro y queda tapado. En la 0.5.21
# subía como el de él (3 y 6, corriendo 5 y 6) pero pintado por delante del
# peto: parecía que levantaba la rodilla. Antes de eso subía 1 y 2 y parecía
# que
# arrastraba los pies. De espaldas sube 1 y 2, también por detrás y en
# sombra (de espaldas, el pie que sube es el que se aleja).
ZANCADA_S = {1: 2, 2: 4}
# Andando de frente, el pie de atrás también se corre hacia dentro (como
# corriendo, CORRER_PIE_DENTRO_S), para que quede bajo su pernera: la bota es
# más ancha que la pernera y, al subir 4 por detrás del pantalón, asomaba en
# sombra junto a la cadera, una vez a cada lado, y parecía que se le movía la
# panza. Con 3 en la zancada, la bota izquierda aún
# asomaba 1 píxel junto a la cadera (el pantalón no está centrado del todo).
ZANCADA_DENTRO_S = {1: 1, 2: 4}
# En la zancada larga (17 y 80) la gorra del chico baja 1 y sus pies no se
# mueven: se encoge 1 píxel. Ella igual (ver vistas_rectas.agachar); si no,
# al colocarla por la cabeza los pies se le hundían 1 píxel en el suelo.
ENCOGE_S = {1: 0, 2: 1}
PIE_ATRAS_SOMBRA = 0.8


def cabeza_correr(nombre):
    return CABEZA_CORRER.get(nombre[:2] + nombre[2:].replace("d", "c"))

# Ritmo: el del chico. Cada pose va con un fotograma de la animación de él
# (el mod mira cuál está dibujando el juego), así da los pasos a la vez que
# los daría él. Antes llevaba un reloj propio, pensado para 30 fotogramas
# por segundo: en el port la lógica va a 60 y el chico pasa de fotograma
# cada duración/2 (frameTickCounter suma 2), así que ella andaba al 58 % de
# su ritmo y corría a la mitad, y los pies le resbalaban.
# Píxeles que se echa hacia delante (como el chico): sus dibujos van rectos.
# De frente y de espaldas rectas no se inclina (hacia delante es hacia la
# cámara o hacia el fondo, no hacia un lado). Sus poses de correr ya van
# echadas hacia delante: un píxel más.
INCLINA_ANDAR, INCLINA_CORRER = 1, 1
RECTAS_SIN_INCLINAR = ("S", "N")
RITMOS = {}
for _base, _poses, _rectas, _inclina in ((5, _ANDAR, _RECTA_ANDAR, INCLINA_ANDAR),
                                         (10, _CORRER, _RECTA_CORRER, INCLINA_CORRER),
                                         (40, _LLEVAR, _RECTA_LLEVAR, INCLINA_ANDAR),
                                         (45, _LLEVAR, _RECTA_LLEVAR_CORRER, INCLINA_CORRER)):
    for _k, _d in enumerate(("S", "SW", "W", "NW", "N")):
        if _d in _rectas:
            _n = 0 if _d in RECTAS_SIN_INCLINAR else _inclina
            RITMOS[_base + _k] = ([("inclina", _p, _n) for _p in _rectas[_d]], 0)
        else:
            RITMOS[_base + _k] = ([("inclina", _p, _inclina) for _p in _poses[_VISTA[_d]]], 0)
# El ciclo del chico tiene 8 fotogramas: todos los ciclos pasan a 8 poses,
# una por fotograma de él (las de BTN, que son 4, duran dos cada una).
POSES_CICLO = 8
for _anim, (_lista, _ritmo) in list(RITMOS.items()):
    if len(_lista) == 4:
        RITMOS[_anim] = ([_p for _p in _lista for _ in (0, 1)], 0)
# De pie (y de pie con algo en brazos) también pasa por aquí, para que sus
# pies queden encima de la sombra como al andar: una sola pose, sin inclinar.
# Con algo en brazos, de frente y de espaldas, SL y NL (ver _RECTA_LLEVAR).
_QUIETA = {"F": 1, "B": 0}
_QUIETA_LLEVA = {"F": 64, "B": 68}
for _anim, _d in ((0, "S"), (1, "SW"), (2, "W"), (3, "NW"), (4, "N")):
    _p = _RECTA_QUIETA.get(_d, _QUIETA[_VISTA[_d]])
    RITMOS[_anim] = ([("inclina", _p, 0)] * POSES_CICLO, 0)
for _anim, _d in ((35, "S"), (36, "N"), (37, "SW"), (38, "W"), (39, "NW")):
    RITMOS[_anim] = ([("inclina", _RECTA_QUIETA_LLEVA.get(_d, _QUIETA_LLEVA[_VISTA[_d]]), 0)] * POSES_CICLO, 0)

# Los mismos ciclos con el traje de flores (ver TRAJE_FIJOS). En diagonal y de
# lado, el andar de BTN con el traje, en su orden: 2, 3, 4, 0, 5, 0, 4 y 3 (la
# zancada con los brazos pegados y el paso abriéndolos), empezando por donde
# toca para ir con el chico, que de lado y de espaldas abre los brazos en el
# primer paso (ver _ANDAR); de espaldas, 6, 7, 1, 8, 9, 8, 1 y 7. Llevando algo,
# también el suyo: 13, 12, 13, 10, 14, 15, 14 y 10. No la dibujaron corriendo
# con el traje: los mismos pasos, al ritmo de correr. Rectas (S y N), las
# vistas de vistas_traje, que se llaman como las de siempre con una T delante.
_TRAJE_ANDAR = {_d: [BAILE + _k for _k in _l] for _d, _l in (("SW", (3, 2, 3, 4, 0, 5, 0, 4)),
                                                             ("W", (0, 5, 0, 4, 3, 2, 3, 4)),
                                                             ("NW", (7, 6, 7, 1, 8, 9, 8, 1)))}
_TRAJE_LLEVAR = {_d: [BAILE + _k for _k in (13, 12, 13, 10, 14, 15, 14, 10)] for _d in ("SW", "W")}
_TRAJE_LLEVAR["NW"] = ["TB%dL" % _k for _k in (7, 6, 7, 1, 8, 9, 8, 1)]
_TRAJE_QUIETA = {"SW": [BAILE + 4], "W": [BAILE + 4], "NW": [BAILE + 1]}
_TRAJE_QUIETA_LLEVA = {"SW": [BAILE + 10], "W": [BAILE + 10], "NW": ["TB1L"]}
TRAJE_RITMOS = {}
for _base, _rectas, _poses in ((5, _RECTA_ANDAR, _TRAJE_ANDAR), (10, _RECTA_CORRER, _TRAJE_ANDAR),
                               (40, _RECTA_LLEVAR, _TRAJE_LLEVAR), (45, _RECTA_LLEVAR_CORRER, _TRAJE_LLEVAR)):
    for _k, _d in enumerate(("S", "SW", "W", "NW", "N")):
        TRAJE_RITMOS[_base + _k] = _poses[_d] if _d in _poses else ["T" + _p for _p in _rectas[_d]]
for _anim, _d in enumerate(("S", "SW", "W", "NW", "N")):
    TRAJE_RITMOS[_anim] = _TRAJE_QUIETA.get(_d, ["T" + _d]) * POSES_CICLO
for _anim, _d in ((35, "S"), (36, "N"), (37, "SW"), (38, "W"), (39, "NW")):
    TRAJE_RITMOS[_anim] = _TRAJE_QUIETA_LLEVA.get(_d, ["T%sL" % _d]) * POSES_CICLO
assert sorted(TRAJE_RITMOS) == sorted(RITMOS) and all(len(_l) == POSES_CICLO for _l in TRAJE_RITMOS.values())
# Andando en diagonal y de lado, su cabeza sube y baja como la gorra del chico
# respecto a estar de pie (ver DE_PIE_DIAG); con el traje, también llevando
# algo, que en ese ciclo hay una postura de pie. Corriendo, los dibujos son los
# mismos que andando y van a la misma altura.
TRAJE_DE_PIE_DIAG = {6: 1, 7: 2, 8: 3, 41: 37, 42: 38, 43: 39}
TRAJE_COMO_ANDANDO = {11: 6, 12: 7, 13: 8, 46: 41, 47: 42, 48: 43}


# Imagen de BTN de espaldas de la que sale el pelo de la vista de espaldas:
# la 270, cepillando a un animal (erguida, con los mechones marcados de arriba
# abajo). Hasta la 0.5.28 era la 180 (regando): con la cabeza agachada se le
# ve sobre todo la coronilla y de espaldas parecía un casco liso.
ESPALDAS_RECTA = 270

# Agachada (recoger, aterrizar, llenar la regadera o la botella, ordeñar,
# subir y bajar del caballo): de frente, sus dibujos de BTN de frente con la
# cabeza gacha (del grupo de frente: el 8, algo agachada y mirando abajo; el
# 7 y el 6, del todo), como el chico, que baja la cabeza en 285. Con los
# guantes de su vista de frente (los mismos que de pie), metidos dentro
# píxeles hacia el centro y sube más arriba (negativo: más abajo), por
# delante de las rodillas como los de él. Nivel: (imagen, dentro, sube).
AGACHADA_S = {1: (8, 1, 0), 2: (7, 2, -1), 3: (6, 2, -1)}
# De espaldas, la vista de espaldas de esos dibujos (el 7 lleva la cara
# tapada y no sirve: de él no sale la barbilla), con los guantes junto al
# cuerpo, más abajo y en sombra (vistas_rectas.sombrear_guantes).
AGACHADA_N = {1: 8, 2: 6}
AGACHADA_N_GUANTE = (-1, -2)   # sube, fuera (como en poner_guantes)


def vistas_rectas(girl, imgs):
    """Las poses con nombre de _RECTA_ANDAR/_RECTA_QUIETA."""
    import vistas_rectas as vr
    frente = imagenes_grupo(girl, vr.GRUPO_FRENTE)[vr.FRENTE]
    recta = imgs[ESPALDAS_RECTA]
    # Frente y espaldas, de pie y andando: los mismos guantes (los de su
    # diagonal) en el mismo sitio, y al andar el balanceo de brazos del chico
    # (poner_guantes con mano=). Antes, al andar seguían sus manitas del
    # dibujo de frente y de espaldas el brazo de atrás salía recto de lado.
    abierto = vr.quitar_punos(vr.abrir_brazos(frente))
    k, caja = vr.GUANTE_FRENTE
    g_frente = vr.guante_de(imgs[k], caja)
    k, caja = vr.GUANTE_ESPALDAS
    g_espaldas = vr.guante_de(imgs[k], caja)

    def de_frente(base, mano=None):
        return vr.poner_guantes(base, g_frente, False, quitar=False, mano=mano, brazo=True)

    def de_espaldas(base, mano=None):
        # El pelo y la mochila de la 270 (ESPALDAS_RECTA) y los brazos de su
        # diagonal de espaldas: piezas suyas. Hasta la 0.5.28 la
        # mochila era un óvalo
        # pintado con sus naranjas y los brazos, trazos color piel.
        return vr.poner_guantes(vr.espaldas(base, imgs[0], recta, puno=False, mochila_recta=True),
                                g_espaldas, True, quitar=False, fuera=0, sube=2, mano=mano, por_brazos=True)

    v = {"S": de_frente(vr.de_pie(abierto)), "N": de_espaldas(vr.de_pie(frente))}
    # El pie que va atrás, por detrás del cuerpo y en sombra (ver ZANCADA_S).
    pie_atras = {"detras": True, "sombra": PIE_ATRAS_SOMBRA}
    for lado, letra in ((0, "a"), (1, "b")):
        for fuerza in (1, 2):
            cuerpo = vr.agachar(abierto, ENCOGE_S[fuerza], brazos_quietos=True) if ENCOGE_S[fuerza] else abierto
            v["S_%s%d" % (letra, fuerza)] = de_frente(vr.paso(cuerpo, lado, ZANCADA_S[fuerza], con_manos=False,
                                                              baja=0, dentro=ZANCADA_DENTRO_S[fuerza],
                                                              **pie_atras), (lado, fuerza))
            v["N_%s%d" % (letra, fuerza)] = de_espaldas(vr.paso(frente, lado, fuerza, con_manos=False, **pie_atras),
                                                        (lado, fuerza))
    # Corriendo (ver _RECTA_CORRER, CABEZA_CORRER y CORRER_*): de frente,
    # agachada y con los brazos enteros movidos (vistas_rectas.correr_frente);
    # de espaldas, la pierna de delante 1 más larga y los brazos de sus
    # dibujos corriendo de espaldas (vistas_rectas.brazos_de_carrera). Con el
    # pie izquierdo de la imagen delante (lado 0) el brazo que viene hacia la
    # cámara es el derecho: el del 20 y el 19, en espejo.
    quieta = de_frente(vr.de_pie(abierto))
    sin_brazos = vr.sin_brazos(frente)
    for lado, letra in ((0, "c"), (1, "d")):
        for k in (1, 2):
            sube, dentro, baja, fuera = CORRER_BRAZO[k]
            v["S_%s%d" % (letra, k)] = vr.correr_frente(quieta, lado, CABEZA_CORRER["S_c%d" % k], CORRER_PIE_S[k],
                                                        CORRER_PIE_DENTRO_S[k], CORRER_PIE_SOMBRA,
                                                        sube, dentro, baja, fuera, vr.BRAZO_SOMBRA,
                                                        gira=CORRER_GIRA[k], sombra_giro=CORRER_SOMBRA_GIRO)
            base = vr.espaldas(vr.paso(sin_brazos, lado, CORRER_PIE[k], con_manos=False, baja=CORRER_ALARGA_N,
                                       dentro=CORRER_PIE_DENTRO[k], **pie_atras),
                               imgs[0], recta, puno=False, mochila_recta=True)
            v["N_%s%d" % (letra, k)] = vr.brazos_de_carrera(imgs[CORRER_ESPALDAS_BTN[k]], base, espejo=(lado == 0))
    v["S_cm"] = vr.correr_frente(quieta, None, CABEZA_CORRER["S_cm"])
    v["N_cm"] = de_espaldas(vr.de_pie(frente))
    # Llevando algo en brazos (ver _RECTA_LLEVAR): las mismas poses, de
    # frente con las manos por delante y de espaldas sin manos.
    def llevando_frente(base):
        return vr.llevar_frente(vr.poner_guantes(base, g_frente, False, quitar=False, brazo=True))

    def llevando_espaldas(base):
        return vr.llevar_espaldas(vr.espaldas(base, imgs[0], recta, puno=False, mochila_recta=True))

    v["SL"] = llevando_frente(vr.de_pie(abierto))
    v["NL"] = llevando_espaldas(vr.de_pie(frente))
    for lado, letra in ((0, "a"), (1, "b")):
        for fuerza in (1, 2):
            cuerpo = vr.agachar(abierto, ENCOGE_S_LLEVAR[fuerza])
            v["S_%s%dL" % (letra, fuerza)] = llevando_frente(vr.paso(cuerpo, lado, ZANCADA_S[fuerza], con_manos=False,
                                                                     baja=0, dentro=ZANCADA_DENTRO_S[fuerza],
                                                                     **pie_atras))
            v["N_%s%dL" % (letra, fuerza)] = vr.agachar(llevando_espaldas(vr.paso(frente, lado, fuerza, con_manos=False,
                                                                                  **pie_atras)),
                                                        ENCOGE_N_LLEVAR[fuerza])
    for lado, letra in ((0, "c"), (1, "d")):
        for k in (1, 2):
            nombre = "S_c%dL" % k
            v["S_%s%dL" % (letra, k)] = vr.correr_llevando(quieta, lado, CABEZA_CORRER[nombre],
                                                           BAJA_BRAZOS_LLEVAR[nombre], CORRER_PIE_S[k],
                                                           CORRER_PIE_DENTRO_S[k], CORRER_PIE_SOMBRA)
            v["N_%s%dL" % (letra, k)] = llevando_espaldas(vr.paso(frente, lado, CORRER_PIE[k], con_manos=False,
                                                                  baja=CORRER_ALARGA_N, dentro=CORRER_PIE_DENTRO[k],
                                                                  **pie_atras))
    v["S_cmL"] = vr.correr_llevando(quieta, None, CABEZA_CORRER["S_cmL"], BAJA_BRAZOS_LLEVAR["S_cmL"])
    v["N_cmL"] = llevando_espaldas(vr.de_pie(frente))
    # Agachada (ver AGACHADA_S y AGACHADA_N).
    grupo = imagenes_grupo(girl, vr.GRUPO_FRENTE)
    for nivel, (i, dentro, sube) in AGACHADA_S.items():
        v["S_ag%d" % nivel] = vr.llevar_frente(vr.poner_guantes(vr.de_pie(grupo[i]), g_frente, False,
                                                                quitar=True, brazo=True), dentro, sube)
    # Brazos en alto (ver vistas_rectas.BRAZO_ARRIBA_S y _N): de frente, sin
    # sus brazos y con el levantado de la 366 a los dos lados; de espaldas,
    # sin brazos por debajo del pelo y con el guante levantado de la 364.
    v["S_arriba"] = vr.brazos_arriba(vr.de_pie(vr.sin_brazos(frente)), imgs[vr.BRAZO_ARRIBA_S[0]], vr.BRAZO_ARRIBA_S)
    v["S_ensena"] = vr.brazos_arriba(vr.cara_arriba(vr.de_pie(vr.sin_brazos(frente)), imgs[vr.CARA_ARRIBA[0]],
                                                     vr.CARA_ARRIBA[1]),
                                     imgs[vr.BRAZO_ARRIBA_S[0]], vr.BRAZO_ARRIBA_S)
    v["N_arriba"] = vr.brazos_arriba(vr.llevar_espaldas(vr.espaldas(vr.de_pie(frente), imgs[0], recta, puno=False,
                                                                    mochila_recta=True), 0),
                                     imgs[vr.BRAZO_ARRIBA_N[0]], vr.BRAZO_ARRIBA_N)
    sube, fuera = AGACHADA_N_GUANTE
    for nivel, i in AGACHADA_N.items():
        base = vr.espaldas(vr.de_pie(grupo[i]), imgs[0], recta, puno=False, mochila_recta=True)
        v["N_ag%d" % nivel] = vr.sombrear_guantes(vr.poner_guantes(base, g_espaldas, True, quitar=False, fuera=fuera,
                                                                   sube=sube, por_brazos=True))
    for k in (1, 2, 3, 4, 5):
        v["W_%d" % k] = vr.perfil_mitades(imgs[k], imgs[0], 2)
    # Profundidad de espaldas (de pie y andando), como el chico.
    for k in [k for k in v if k in ("N", "NL") or k.startswith("N_")]:
        v[k] = vr.profundidad_espaldas(v[k], pelo=False, mochila=False)
    return v


def inclinar(img, n):
    """La imagen con el cuerpo echado n píxeles hacia delante (a la izquierda:
    en sus dibujos mira hacia la izquierda, de frente y de espaldas). Los pies
    no se mueven; cada tramo de arriba se desplaza un píxel más."""
    w, h, pix, clut = img
    clear = clut.index(0) if 0 in clut else 0
    if n <= 0:
        return img
    filas = [y for y in range(h) if any(pix[y * w + x] != clear for x in range(w))]
    arriba, abajo = filas[0], filas[-1]
    alto = abajo - arriba + 1
    # Desde los pies, el primer 45 % de la figura no se mueve; el resto se
    # reparte en n tramos iguales.
    quieto = alto * 45 // 100
    nw = w + n
    out = bytearray([clear]) * (nw * h)
    for y in range(h):
        desde_pies = abajo - y
        k = 0 if desde_pies < quieto else min(n, 1 + (desde_pies - quieto) * n // max(1, alto - quieto))
        for x in range(w):
            v = pix[y * w + x]
            if v != clear:
                out[y * nw + x + n - k] = v
    return nw, h, bytes(out), clut


def imagenes_grupo(d, group):
    """Imágenes del grupo como (ancho, alto, índices CI8, paleta BGR555)."""
    items, _ = parse_group(d, group)
    clut, out = [], []
    for it in items:
        data = decode_item(d, it)
        typ = it[1]
        if typ == 6:
            clut = [struct.unpack_from("<H", data, i)[0] for i in range(0, len(data) - 1, 2)]
            continue
        if typ in (1, 5):
            w, h = it[5] * 2, it[6]
            pix = bytes(data[:w * h])
        elif typ in (0, 4):
            w, h = it[5] * 4, it[6]
            pix = bytearray()
            for b in data[:w * h // 2]:
                pix += bytes((b & 0xF, b >> 4))
            pix = bytes(pix)
        else:
            continue
        out.append((w, h, pix, list(clut)))
    return out


# Color al estilo de N64: los sprites de BTN tienen la misma luz que los del
# chico pero menos saturación (mediana 0,56 frente a 0,83) y a su lado se ven
# apagados. Se sube la saturación, color a color de la paleta.
SATURACION_N64 = 1.35
GAMMA_N64 = 1.0
# Su peto azul marino desentonaba al lado de los personajes de HM64: los
# azules se aclaran, como el peto de Ann.
AZUL_N64 = 0.8
# Rubio: el limón de BTN (rojo = verde), con su tono y su brillo. De la 0.5.12
# a la 0.5.20 se llevaba hacia el dorado y se oscurecía (214,197,82 en vez de
# 239,239,107): al lado del chico y de Ann quedaba mostaza, apagado; HM64
# usa colores vivos (comparacion/amarillo_btn_0.5.21.png). Solo se suaviza
# el contraste de los mechones (PELO_*), alrededor de su brillo.
PELO_CONTRASTE = 0.7   # 1 = como en BTN
PELO_MEDIO = 0.86
# Qué parte de la figura asoma en el agua.
RECORTE_AGUA = 0.8
# Una pasada que solo mezcla colores casi iguales: quita el ruido fino sin
# borrar las divisiones del pelo (con tres pasadas más amplias se perdían).
PASADAS_HM64 = 1
PARECIDO_HM64 = 0.12
SUAVIZADO_HM64 = 0.6
TRANSPARENTE_HM64 = 0x6318


# Marca de color de HM64 que se deja tal cual (el caballo, el bebé y las
# herramientas del chico). No puede ser 0x8000: es el bit de opacidad que
# traen casi todos los colores de las paletas de BTN, y con esa marca (de la
# 0.5.13 a la 0.5.19) color_n64 dejaba sin tocar todos sus colores: el rubio
# limón de BTN en vez del dorado, salvo en las poses rectas con herramienta.
CRUDO = 0x10000


# Las poses de regar (BTN 167-188) traen la regadera morada de BTN. Hasta la
# 0.5.24 se pasaba a verde, como la del chico; desde la 0.5.25 se queda
# morada, y el mod pinta de ese morado lo que el juego dibuja de la regadera
# verde del chico (REGADERA_PALETAS).
REGADERA = range(167, 189)

# Paletas del juego que solo usa la regadera verde del chico: la 4 del sprite
# "tools" (el icono de la regadera de nivel 0 en el menú de pausa y en la caja
# de herramientas; las de plata y oro son otros dibujos y no se tocan) y la 32
# del "player" (la regadera suelta que sale al llenarla en el estanque, piezas
# 802-811). Ningún otro fotograma usa estas dos paletas.
REGADERA_PALETAS = (("tools", 4), ("player", 32))


def _hsv5551(v):
    return colorsys.rgb_to_hsv(((v >> 11) & 31) / 31, ((v >> 6) & 31) / 31, ((v >> 1) & 31) / 31)


def rampa_regadera(imgs):
    """Morado de la regadera de ella tal como sale en el juego (con
    color_n64): tono y saturación medios, y claridad mínima y máxima."""
    cols = set()
    for k in REGADERA:
        w, h, pix, clut = imgs[k]
        for i in set(pix):
            v = clut[i] & 0x7FFF if clut[i] else 0
            r, g, b = v & 31, (v >> 5) & 31, (v >> 10) & 31
            if v and r - g >= 4 and b - g >= 4:
                cols.add(color_n64(v))
    hsv = [colorsys.rgb_to_hsv((v & 31) / 31, ((v >> 5) & 31) / 31, ((v >> 10) & 31) / 31) for v in cols]
    return (sum(c[0] for c in hsv) / len(hsv), sum(c[1] for c in hsv) / len(hsv),
            min(c[2] for c in hsv), max(c[2] for c in hsv))


def pintar_morado(pal, rampa):
    """Una paleta del juego (cabecera de 4 bytes y colores RGBA5551) con sus
    verdes pasados al morado de la regadera de ella: cada verde guarda su
    sitio de claro a oscuro dentro de los verdes de la paleta y toma el mismo
    sitio entre los morados de ella; la saturación se escala igual. El
    contorno oscuro, el blanco y el resto de colores no se tocan, y el alfa de
    cada color tampoco (el transparente verdoso pasa a gris morado, para que
    al filtrar no deje un borde verde)."""
    h_m, s_m, v0_m, v1_m = rampa
    n = (len(pal) - 4) // 2
    ent = [struct.unpack_from(">H", pal, 4 + 2 * i)[0] for i in range(n)]
    verdes = [i for i, v in enumerate(ent) if 0.17 <= _hsv5551(v)[0] <= 0.5 and _hsv5551(v)[1] >= 0.18]
    llenos = [_hsv5551(ent[i]) for i in verdes if _hsv5551(ent[i])[1] >= 0.4]
    assert llenos, "la paleta no tiene verdes"
    s_v = sum(c[1] for c in llenos) / len(llenos)
    v0, v1 = min(c[2] for c in llenos), max(c[2] for c in llenos)
    out = bytearray(pal)
    for i in verdes:
        h, s, x = _hsv5551(ent[i])
        x = v0_m + (x - v0) * (v1_m - v0_m) / (v1 - v0)
        s = min(1.0, s * s_m / s_v)
        r, g, b = colorsys.hsv_to_rgb(h_m, s, min(1.0, max(0.0, x)))
        nuevo = (round(r * 31) << 11) | (round(g * 31) << 6) | (round(b * 31) << 1) | (ent[i] & 1)
        struct.pack_into(">H", out, 4 + 2 * i, nuevo)
    return bytes(out), verdes


def paleta_rom(data, addresses, label, k):
    """Bytes de la paleta k del sprite label tal como están en la ROM (y como
    el juego los copia a su memoria): cabecera y colores."""
    info = addresses.get_sprite_by_label(label)
    ao = addresses.get_asset_offsets(info.addr_index)
    pals = addresses.get_palette_offsets(info.addr_base, ao)
    base = info.addr_base + ao[1]
    fin = pals[k + 1] if k + 1 < len(pals) else ao[2] - ao[1]
    return data[base + pals[k]:base + fin]


def color_n64(v):
    if v == 0:
        return 0
    if v & CRUDO:
        return (v & 0x7FFF) or 1
    r, g, b = (v & 31) / 31, ((v >> 5) & 31) / 31, ((v >> 10) & 31) / 31
    h, s, val = colorsys.rgb_to_hsv(r, g, b)
    # La piel (tonos rosados y anaranjados claros, poco saturados) se deja como
    # en BTN: con la subida parecía bronceada.
    if (h < 0.12 or h > 0.95) and s < 0.6 and val > 0.35:
        return v
    if 0.12 <= h < 0.2 and s > 0.3 and val > 0.2:
        # Rubio y sus sombras: el amarillo de BTN, con menos contraste. Los
        # mechones siguen viéndose, pero sin el salto de claro a oscuro en
        # líneas de un píxel que, con el filtrado del juego, la hacía parecer
        # pixelada (la variante D).
        val = PELO_MEDIO + (val - PELO_MEDIO) * PELO_CONTRASTE
    else:
        if 0.55 <= h < 0.72:
            val = val ** AZUL_N64
        s, val = 1 - (1 - s) ** SATURACION_N64, val ** GAMMA_N64
    r, g, b = colorsys.hsv_to_rgb(h, s, min(1.0, max(0.0, val)))
    n = round(r * 31) | (round(g * 31) << 5) | (round(b * 31) << 10)
    return n or 1  # 0 es el transparente


def paleta_n64(clut):
    pal = bytearray(4)  # cabecera de 4 bytes (el juego la salta)
    for v in (clut + [0] * 256)[:256]:
        v = color_n64(v)
        if v == 0:
            # Transparente con el gris de los sprites de HM64 (0x6318), no
            # negro: al filtrar la textura el borde se mezcla con este color,
            # y con negro le salía un contorno oscuro que ellos no tienen.
            pal += struct.pack(">H", TRANSPARENTE_HM64)
            continue
        r, g, b = v & 31, (v >> 5) & 31, (v >> 10) & 31
        pal += struct.pack(">H", (r << 11) | (g << 6) | (b << 1) | 1)
    return bytes(pal)


def pies(w, h, opaco, fraccion=(2, 5)):
    """(centro x de la cabeza, última fila con algo) de una imagen.

    En horizontal se usa la cabeza (el 40 % de arriba de la figura): es lo
    que se queda quieto al andar; los pies y los brazos van y vienen.
    """
    filas = [y for y in range(h) if any(opaco(y * w + x) for x in range(w))]
    if not filas:
        return w // 2, h - 1
    arriba, abajo = filas[0], filas[-1]
    hasta = arriba + max(1, (abajo - arriba + 1) * fraccion[0] // fraccion[1])
    xs = [x for y in range(arriba, hasta) for x in range(w) if opaco(y * w + x)]
    return (min(xs) + max(xs) + 1) // 2, abajo


def botas_x(w, h, opaco):
    """Centro x de los pies (el 20 % de abajo de la figura): el punto que
    tiene que quedar encima de la sombra."""
    filas = [y for y in range(h) if any(opaco(y * w + x) for x in range(w))]
    if not filas:
        return w // 2
    arriba, abajo = filas[0], filas[-1]
    desde = abajo + 1 - max(1, (abajo - arriba + 1) // 5)
    xs = [x for y in range(desde, abajo + 1) for x in range(w) if opaco(y * w + x)]
    return (min(xs) + max(xs) + 1) // 2


def pies_color(w, h, pix, clut, es):
    """(centro x, fila de abajo) de los píxeles de la mitad de abajo de la
    figura que cumplen es(rgb): las botas de ella o los zapatos del chico."""
    op = lambda i: pix[i] < len(clut) and clut[pix[i]] != 0
    filas = [y for y in range(h) if any(op(y * w + x) for x in range(w))]
    if not filas:
        return None
    desde = (filas[0] + filas[-1]) // 2
    pts = [(x, y) for y in range(desde, h) for x in range(w)
           if op(y * w + x) and es(_rgb8(clut[pix[y * w + x]] & 0x7FFF))]
    if len(pts) < 4:
        return None
    # Solo las filas de abajo (las suelas): más arriba puede haber bordes
    # oscuros del mango o de la ropa. Una suela tiene al menos 3 píxeles en la
    # fila; los bordes oscuros del mango que cuelga (hacha hacia abajo), 1 o 2,
    cuenta = {}
    for _, y in pts:
        cuenta[y] = cuenta.get(y, 0) + 1
    # y en una fila donde la figura es más ancha que el palo del mango (4).
    anchas = [y for y, n in cuenta.items()
              if n >= 3 and sum(op(y * w + x) for x in range(w)) > 5]
    if not anchas:
        return None
    fondo = max(anchas)
    pts = [(x, y) for x, y in pts if y <= fondo]
    xs = [x for x, y in pts if y >= fondo - 3]
    return (min(xs) + max(xs) + 1) // 2, fondo


def es_bota(c):
    r, g, b = c
    return r >= 150 and g <= 90 and b <= 90


def es_zapato(c):
    return max(c) <= 80


def es_gorra(c):
    r, g, b = c
    return b >= r + 70 and b >= g + 20


def gorra_bordes(w, h, pix, clut):
    """(primera, última) columna de la gorra azul del chico (en el 40 % de
    arriba de la figura), o None."""
    op = lambda i: pix[i] < len(clut) and clut[pix[i]] != 0
    filas = [y for y in range(h) if any(op(y * w + x) for x in range(w))]
    if not filas:
        return None
    hasta = filas[0] + (filas[-1] - filas[0] + 1) * 2 // 5
    xs = [x for y in range(filas[0], hasta) for x in range(w)
          if op(y * w + x) and es_gorra(_rgb8(clut[pix[y * w + x]] & 0x7FFF))]
    return (min(xs), max(xs)) if len(xs) >= 6 else None


def gorra_x(w, h, pix, clut):
    """Centro x de la gorra azul del chico (en el 40 % de arriba): el mango
    de la azada asoma por encima y movería el centro de la cabeza."""
    b = gorra_bordes(w, h, pix, clut)
    return (b[0] + b[1] + 1) // 2 if b else None


def cabeza_y_pies(chico):
    z = pies_color(*chico, es_zapato)
    return gorra_x(*chico), (z[1] if z else None)


def alinear(img, bw, bh, boy_pix=None, pies_y=None, fraccion=(2, 5), zapatos=None, por_botas=False,
            suelo_x=None):
    """(gx, gy, bx, by): el punto de ella (columna, fila en su imagen) que va
    en el punto del chico (en su fotograma). Ver lienzo()."""
    gw, gh, pix, clut = img
    gx, gy = pies(gw, gh, lambda i: pix[i] < len(clut) and clut[pix[i]] != 0, fraccion)
    if boy_pix is not None:
        bx, by = pies(bw, bh, lambda i: boy_pix[i] != 0, fraccion)
    else:
        bx, by = bw // 2, bh - 1
    # En las animaciones con ritmo propio, sus pies van a la fila fija del
    # ciclo (no a la del chico, que bota al andar).
    if pies_y is not None:
        by = pies_y + bh // 2
    # Con la herramienta clavada en el suelo la figura baja más que los pies:
    # se ponen sus botas donde los zapatos de él.
    # zapatos = (x de la gorra de él o None, fila de sus zapatos o None).
    if zapatos is not None:
        cx, zy = zapatos
        if cx is not None:
            bx = cx
        botas = pies_color(gw, gh, pix, clut, es_bota)
        if zy is not None and botas is not None:
            by, gy = zy, botas[1]
    # De pie (y al comer, que acaba de pie): en horizontal, el centro de sus
    # botas donde el de los pies de él, como en el ciclo de estar de pie (si
    # no, al pasar de uno a otro se movía unos píxeles de lado).
    # Con "rojas", el centro de sus botas rojas (con la herramienta en alto,
    # su mano y el mango entran en el 20 % de abajo y la corrían de lado).
    if por_botas and boy_pix is not None:
        bx = botas_x(bw, bh, lambda i: boy_pix[i] != 0)
        rojas = pies_color(gw, gh, pix, clut, es_bota) if por_botas == "rojas" else None
        gx = rojas[0] if rojas else botas_x(gw, gh, lambda i: pix[i] < len(clut) and clut[pix[i]] != 0)
    # Quieta con la herramienta en alto: sus botas justo encima de la sombra
    # (suelo_x, la columna del lienzo que cae en la entidad), no donde los
    # pies de él, que abre las piernas y quedan a un lado.
    if suelo_x is not None:
        bx = suelo_x
    return gx, gy, bx, by


def lienzo(img, bw, bh, boy_pix=None, pies_y=None, fraccion=(2, 5), zapatos=None, por_botas=False, suelo_x=None,
           fijo=None, minimo=(0, 0)):
    """Fotograma de ella en un lienzo que pone sus pies donde los del chico.

    El juego centra el lienzo en el ancla del fotograma, igual que el del
    chico. Sus pies (centro de las botas y fila de abajo) van al mismo sitio
    que los de él en ese fotograma (en horizontal, por la cabeza): el chico está dibujado a veces desplazado
    (hasta 4 píxeles de lado en las diagonales, compensado con el ancla), y si
    ella no copiara ese sitio daría saltitos. El lienzo crece por igual hacia
    los dos lados para que su centro siga siendo el del chico.

    Con fijo=(gx, gy, bx, by) el punto de ella y el del chico van dados (ver
    alinear()). minimo: el tamaño que tiene que tener el lienzo por lo menos.
    """
    gw, gh, pix, clut = img
    clear = clut.index(0) if 0 in clut else 0
    if fijo is not None:
        gx, gy, bx, by = fijo
    else:
        gx, gy, bx, by = alinear(img, bw, bh, boy_pix, pies_y, fraccion, zapatos, por_botas, suelo_x)
    # Posición de ella respecto al centro del lienzo (el juego lo centra en el
    # ancla, con división entera, igual que aquí).
    izq = bx - gx - bw // 2          # x de su columna 0 respecto al centro
    arr = by - gy - bh // 2          # y de su fila 0 respecto al centro
    mitad_w = max(-izq, izq + gw, 1)
    mitad_h = max(-arr, arr + gh, (bh + 1) // 2)
    W = max((2 * mitad_w + 7) & ~7, minimo[0])
    H = max(2 * mitad_h, minimo[1])
    left = W // 2 + izq
    top = H // 2 + arr
    out = bytearray([clear]) * (W * H)
    for y in range(gh):
        out[(top + y) * W + left:(top + y) * W + left + gw] = pix[y * gw:(y + 1) * gw]
    return W, H, bytes(out)


def desplaz_cabeza(img, base, filas=18, radio=4, tolera=0, minimo=0.8):
    """(dx, dy) de la cabeza de base en img: el píxel (x, y) de las filas de
    arriba de base es el (x + dx, y + dy) de img (por los colores, para
    dibujos de la misma figura que miden distinto). tolera: cuánto puede
    cambiar cada canal del color (0 a 31); minimo: qué parte tiene que
    coincidir."""
    bw, bh, bpix, bclut = base
    w, h, pix, clut = img
    ve = lambda i: bpix[i] < len(bclut) and bclut[bpix[i]] != 0
    arriba = min(i // bw for i in range(bw * bh) if ve(i))
    cabeza = [(i % bw, i // bw, bclut[bpix[i]]) for i in range(bw * bh)
              if ve(i) and i // bw < arriba + filas]
    mejor = None
    for dx in range(-radio, radio + 1):
        for dy in range(-radio, radio + 1):
            ok = 0
            for x, y, c in cabeza:
                X, Y = x + dx, y + dy
                if 0 <= X < w and 0 <= Y < h and pix[Y * w + X] < len(clut):
                    v = clut[pix[Y * w + X]]
                    if v == c or (tolera and v and all(abs((v >> s & 31) - (c >> s & 31)) <= tolera
                                                       for s in (0, 5, 10))):
                        ok += 1
            if mejor is None or ok > mejor[0]:
                mejor = (ok, dx, dy)
    assert mejor[0] >= len(cabeza) * minimo, (mejor, len(cabeza))
    return mejor[1], mejor[2]


def sonrojar(img, nivel):
    """Su dibujo de pie de frente en diagonal (img, ya con estilo), sonrojada
    como el chico: la piel de la cara y de la oreja con el cambio de color de la
    de él (SONROJO) y el cuerpo echado hacia atrás nivel píxeles de la cintura
    para arriba (mira hacia la izquierda: atrás es la derecha). Los ojos, el
    pelo y los brazos se quedan del color que están."""
    w, h, pix, clut = img
    desde, hasta, columna = SONROJO_CARA
    colores = [clut[v] if v < len(clut) else 0 for v in pix]
    cambiados = 0
    for y in range(desde, hasta + 1):
        for x in range(columna if y == hasta else 0, w):
            final = color_n64(colores[y * w + x])
            canales = [final >> s & 31 for s in (0, 5, 10)]
            tono, sat, _ = colorsys.rgb_to_hsv(*[k / 31 for k in canales])
            if final and (0 < tono < 0.12 or tono > 0.95) and 0.25 <= sat < 0.6:
                r, g, b = [round(k * m) for k, m in zip(canales, SONROJO[nivel])]
                colores[y * w + x] = CRUDO | r | g << 5 | b << 10
                cambiados += 1
    paleta = [0] + sorted(set(colores) - {0})
    assert cambiados and len(paleta) <= 256, (cambiados, len(paleta))
    indice = {v: k for k, v in enumerate(paleta)}
    ancho = w + nivel
    out = bytearray(ancho * h)
    for y in range(h):
        atras = min(nivel, max(0, SONROJO_CINTURA + nivel - 1 - y))
        for x in range(w):
            out[y * ancho + x + atras] = indice[colores[y * w + x]]
    return ancho, h, bytes(out), paleta


def _rgb8(v):
    return ((v & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, ((v >> 10) & 31) * 255 // 31)


def recortar(img, fraccion):
    """La parte de arriba de la figura (fraccion de su alto): en el agua el
    chico solo asoma de cintura para arriba."""
    w, h, pix, clut = img
    clear = clut.index(0) if 0 in clut else 0
    filas = [y for y in range(h) if any(pix[y * w + x] != clear for x in range(w))]
    hasta = filas[0] + max(1, round((filas[-1] - filas[0] + 1) * fraccion))
    return w, hasta, pix[:w * hasta], clut


def figura(img):
    """La imagen sin las filas ni las columnas vacías de alrededor."""
    w, h, pix, clut = img
    clear = clut.index(0) if 0 in clut else 0
    filas = [y for y in range(h) if any(pix[y * w + x] != clear for x in range(w))]
    cols = [x for x in range(w) if any(pix[y * w + x] != clear for y in filas)]
    x0, x1 = cols[0], cols[-1] + 1
    return (x1 - x0, filas[-1] - filas[0] + 1,
            b"".join(bytes(pix[y * w + x0:y * w + x1]) for y in range(filas[0], filas[-1] + 1)), clut)


# Montada: BTN no tiene dibujos de ella a caballo (allí no se monta), así
# que se compone sobre el dibujo del chico, que lleva el caballo dentro.
# Del chico se queda el caballo y su silla; de él no queda nada: encima va
# ella entera de JINETE_CINTURA filas para arriba (alineada por la cabeza) y
# por debajo lo que se veía de él (el asiento del peto) con los azules de
# ella. El caballo tapa a ella solo donde tapaba al chico: entre lo que se
# ve de él a izquierda y derecha en esa fila (la cabeza del caballo de
# frente, la grupa de espaldas); por fuera (su melena, más ancha) va ella.
JINETE_CINTURA = 34  # filas desde lo alto de la gorra hasta donde se corta ella
JINETE_CABEZA = 22   # filas de la cabeza de él: ahí su pelo castaño no es caballo
JINETE_ZAPATOS_ALTO = 18  # filas bajo la barbilla donde pueden estar sus zapatos (no los cascos)
JINETE_GUANTES = 3  # de frente, filas bajo la barbilla donde acaban sus hombros y empiezan los guantes
JINETE_BRAZOS = 6  # de frente, columnas desde el centro a partir de las que la piel de él son sus brazos
JINETE_HUECO = 6  # huecos de hasta tantas columnas dentro de la figura se rellenan
JINETE_CINTURA_SENTADA = 28  # en las diagonales, hasta su cintura (sin cadera ni manos colgando)
JINETE_MOCHILA = 8  # píxeles de naranja juntos desde los que es la mochila de él (menos, brillos del caballo)


def es_caballo(c):
    r, g, b = c
    return r >= g >= b and r < 200 and r - b > 25


def es_ropa_chico(c):
    """Naranja de la gorra y la mochila, azul de la gorra y el peto, blanco de
    los guantes y rojo del pañuelo (de ff4a21 a su sombra 8c2121; el caballo
    es marrón: el rojo más oscuro de su cabeza, 7b3908, no llega)."""
    r, g, b = c
    naranja = es_naranja_chico(c)
    azul = b > r + 40 and b > g + 10
    blanco = min(r, g, b) > 150 and max(r, g, b) - min(r, g, b) < 30
    return naranja or azul or blanco or es_panuelo_chico(c)


def es_panuelo_chico(c):
    """El rojo del pañuelo de él (ver es_ropa_chico). A caballo, el arnés del
    caballo es del mismo rojo."""
    r, g, b = c
    return r >= 140 and g <= 75 and b <= 60 and r - g >= 70


def es_naranja_chico(c):
    """El naranja de la gorra y la mochila de él (ver es_ropa_chico)."""
    r, g, b = c
    return r >= 200 and b < 110 and 90 <= g < 210


def es_jinete_chico(c):
    """Lo que es el chico (no el caballo ni la silla): su ropa y su piel."""
    r, g, b = c
    piel = r > 180 and g > 130 and b > 90 and r > b + 30 and not (r >= 200 and b < 110)
    return es_ropa_chico(c) or piel


def zapatos_jinete(bw, bh, op, col, desde):
    """Los zapatos de él montado: manchas grises (los mismos grises oscuros que
    de pie, con algo de brillo) pegadas a él, de la barbilla para abajo."""
    gris = lambda c: max(c) - min(c) <= 30 and 20 <= max(c) <= 150
    jin = {(x, y) for y in range(bh) for x in range(bw)
           if op(y * bw + x) and es_jinete_chico(col(y * bw + x))}
    ropa = {(x, y) for (x, y) in jin if es_ropa_chico(col(y * bw + x))}
    # Hasta la altura de la silla: más abajo están los cascos, también grises.
    cand = {(x, y) for y in range(desde, min(bh, desde + JINETE_ZAPATOS_ALTO)) for x in range(bw)
            if op(y * bw + x) and (x, y) not in jin and gris(col(y * bw + x))}
    vistos, zap = set(), set()
    for s0 in cand:
        if s0 in vistos:
            continue
        grupo, pila = [], [s0]
        vistos.add(s0)
        while pila:
            x, y = pila.pop()
            grupo.append((x, y))
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    q = (x + a, y + b)
                    if q in cand and q not in vistos:
                        vistos.add(q)
                        pila.append(q)
        if len(grupo) >= 6 and any((x + a, y + b) in ropa for x, y in grupo
                                   for a in (-1, 0, 1) for b in (-1, 0, 1)):
            zap.update(grupo)
    return zap


def jinete(chico, ella, espaldas=False, frente=False, sentada=False):
    bw, bh, bpix, bclut = chico
    ew, eh, epix, eclut = ella
    eclear = eclut.index(0) if 0 in eclut else 0
    op = lambda i: bpix[i] < len(bclut) and bclut[bpix[i]] != 0
    col = lambda i: _rgb8(bclut[bpix[i]])
    filas = [y for y in range(bh) if any(op(y * bw + x) for x in range(bw))]
    top = filas[0]
    # La cabeza de él: lo alto de la gorra hasta la barbilla.
    barbilla = top + JINETE_CABEZA
    xs = [x for y in range(top, top + JINETE_CABEZA * 2 // 3) for x in range(bw)
          if op(y * bw + x) and es_ropa_chico(col(y * bw + x))]
    bx = (min(xs) + max(xs) + 1) // 2
    # A la derecha de la gorra nunca está la cabeza del caballo (va a la
    # izquierda o detrás): ahí se quitan también su mechón y la visera.
    # A la izquierda, de frente o en diagonal de frente, la crin va más abajo
    # que la cabeza: ahí también se quita su mechón (de espaldas la crin sube
    # por ese lado y solo se quitan 2 columnas).
    cab0, cab1 = min(xs) - (2 if espaldas else 8), max(xs) + 8
    efilas = [y for y in range(eh) if any(epix[y * ew + x] != eclear for x in range(ew))]
    etop = efilas[0]
    exs = [x for y in range(etop, etop + JINETE_CABEZA * 2 // 3) for x in range(ew)
           if epix[y * ew + x] != eclear]
    ex = (min(exs) + max(exs) + 1) // 2
    dx, dy = bx - ex, top - etop
    # Sentada (diagonales): ella solo hasta la cintura; debajo, el asiento de
    # él con las piernas abiertas a los lados (con el azul de ella) y sus
    # manos con guantes en las riendas.
    cintura = top + (JINETE_CINTURA_SENTADA if sentada else JINETE_CINTURA)
    # Por fila, de dónde a dónde se ve al chico.
    jin = [[x for x in range(bw) if op(y * bw + x) and es_jinete_chico(col(y * bw + x))]
           for y in range(bh)]
    tramo = [(min(f), max(f)) if f else None for f in jin]
    # El caballo es lo que no es él y está unido a lo de debajo de su
    # cabeza; lo que quede suelto arriba es su pelo castaño.
    caballo = set()
    pila = [(x, y) for y in range(barbilla, bh) for x in range(bw)
            if op(y * bw + x) and not es_jinete_chico(col(y * bw + x))]
    caballo.update(pila)
    while pila:
        x, y = pila.pop()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + a, y + b)
            if 0 <= q[0] < bw and 0 <= q[1] < bh and q not in caballo:
                i = q[1] * bw + q[0]
                if op(i) and not es_jinete_chico(col(i)):
                    caballo.add(q)
                    pila.append(q)
    # La cola: al galope en diagonal sube junto a la cabeza de él. Son las
    # manchas castaño oscuro de encima de la barbilla que salen por la derecha
    # de su cabeza; esas no son su pelo y se quedan.
    oscuro = lambda c: max(c) < 110 and c[0] > c[2] + 15

    def vecinos(x, y):
        """Los índices de los 8 píxeles de alrededor de (x, y) en él."""
        return [(y + b) * bw + x + a for a in (-1, 0, 1) for b in (-1, 0, 1)
                if (a or b) and 0 <= x + a < bw and 0 <= y + b < bh]

    cand = {(x, y) for y in range(top, barbilla) for x in range(bw)
            if op(y * bw + x) and not es_jinete_chico(col(y * bw + x)) and oscuro(col(y * bw + x))}
    cola, vistos = set(), set()
    for s0 in cand:
        if s0 in vistos:
            continue
        grupo, pila = [], [s0]
        vistos.add(s0)
        while pila:
            x, y = pila.pop()
            grupo.append((x, y))
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    q = (x + a, y + b)
                    if q in cand and q not in vistos:
                        vistos.add(q)
                        pila.append(q)
        if any(x > cab1 for x, _ in grupo):
            cola.update(grupo)
    clut = [0]
    de_ella, del_chico = {}, {}

    def color_ella(v):
        if v not in de_ella:
            if len(clut) >= 256:
                return None
            de_ella[v] = len(clut)
            clut.append(eclut[v])
        return de_ella[v]

    def color_chico(v):
        if v not in del_chico:
            if len(clut) < 256:
                del_chico[v] = len(clut)
                clut.append(bclut[v] | CRUDO)
            else:
                c = _rgb8(bclut[v])
                del_chico[v] = min(range(1, 256), key=lambda k: sum(
                    (p - q) ** 2 for p, q in zip(_rgb8(clut[k] & 0x7FFF), c)))
        return del_chico[v]

    # Azules de ella, de oscuro a claro, para el asiento del peto.
    usados = set(epix)
    azules = sorted((v for v in usados if v != eclear and v < len(eclut) and eclut[v]
                     and (lambda c: c[2] > c[0] + 40 and c[2] > c[1] + 10)(_rgb8(eclut[v]))),
                    key=lambda v: sum(_rgb8(eclut[v])))
    # Sus botas rojas, de oscuro a claro, donde los zapatos de él.
    rojas = sorted((v for v in usados if v != eclear and v < len(eclut) and eclut[v]
                    and (lambda c: c[0] >= 60 and c[0] > 1.8 * c[1] and c[0] > 1.8 * c[2])(_rgb8(eclut[v]))),
                   key=lambda v: sum(_rgb8(eclut[v])))
    zap = zapatos_jinete(bw, bh, op, col, top + JINETE_CABEZA + 1)
    # Los naranjas de su mochila (con poco azul: hasta la 0.5.38 entraban
    # también los beis claros de su piel, c59c7b o cd9c83, y el brillo de la
    # mochila de él salía como una mancha de piel junto a la de ella).
    naranjas = sorted((v for v in usados if v != eclear and v < len(eclut) and eclut[v]
                       and (lambda c: c[0] > 150 and 60 < c[1] < c[0] - 30 and c[2] < c[1] - 20
                            and c[2] < 60)(_rgb8(eclut[v]))),
                      key=lambda v: sum(_rgb8(eclut[v])))
    # Su mochila: las manchas grandes de su naranja. Las motas sueltas de ese
    # color son brillos del caballo (en el hocico o la silla) y se quedan.
    mochila_el = set()
    vistos = set()
    for y0 in range(bh):
        for x0 in range(bw):
            if (x0, y0) in vistos or not (op(y0 * bw + x0) and es_naranja_chico(col(y0 * bw + x0))):
                continue
            grupo, pila = [], [(x0, y0)]
            vistos.add((x0, y0))
            while pila:
                x, y = pila.pop()
                grupo.append((x, y))
                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (x + a, y + b)
                    if (0 <= q[0] < bw and 0 <= q[1] < bh and q not in vistos
                            and op(q[1] * bw + q[0]) and es_naranja_chico(col(q[1] * bw + q[0]))):
                        vistos.add(q)
                        pila.append(q)
            if len(grupo) >= JINETE_MOCHILA:
                mochila_el.update(grupo)
    out = bytearray(bw * bh)
    for Y in range(bh):
        for X in range(bw):
            i = Y * bw + X
            y, x = Y - dy, X - dx
            v = epix[y * ew + x] if 0 <= x < ew and 0 <= y < eh else eclear
            suya = v != eclear and Y < cintura
            # De frente el caballo va delante de ella: sus botas también.
            if (X, Y) in zap and rojas and (not suya or frente):
                c = col(i)
                n = len(rojas)
                q = color_ella(rojas[min(n - 1, sum(c) * n // 420)])
                if q is not None:
                    out[i] = q
                    continue
            if op(i):
                c = col(i)
                es_el = es_jinete_chico(c)
                blanco_el = min(c) > 150 and max(c) - min(c) < 30
                piel_el = not es_ropa_chico(c)
                if (frente and es_el and Y >= barbilla + JINETE_GUANTES
                        and (blanco_el or (piel_el and abs(X - bx) >= JINETE_BRAZOS))):
                    # De frente, sus brazos a las riendas: guantes blancos y
                    # antebrazos de él (ella, de pie, tiene ahí las manos
                    # colgando); en el pecho, lo de ella.
                    out[i] = color_chico(bpix[i])
                    continue
                en_cabeza = (Y < barbilla and (X, Y) not in cola
                             and ((cab0 <= X <= cab1) or (X, Y) not in caballo))
                if not es_el and not en_cabeza:
                    # Caballo o silla: delante de ella por debajo de la
                    # cintura y, de frente, la cabeza del caballo entre lo
                    # que se veía de él en esa fila.
                    # De frente las alforjas y las patas, a los lados, también
                    # van delante: al paso y al galope él encoge las piernas
                    # y ella (de pie) asomaba brazos y piernas sobre ellas.
                    delante = frente and Y >= barbilla
                    # De espaldas en diagonal, entre la barbilla y la cintura
                    # y a la derecha de la cabeza, el borde naranja oscuro de
                    # su visera o su mochila (pegado a su naranja; la cola es
                    # más oscura) no es caballo: donde ella no tiene nada, no
                    # se pinta. Hasta la 0.5.38 se quedaba, y el relleno de
                    # huecos (abajo) llevaba el pelo de ella hasta él: unas
                    # rayitas a la derecha del pelo.
                    borde = (espaldas and sentada and not suya and barbilla <= Y < cintura
                             and X >= bx and not oscuro(c)
                             and any(op(q) and es_naranja_chico(col(q))
                                     for q in vecinos(X, Y)))
                    if borde:
                        continue
                    if not suya or delante or Y >= cintura:
                        out[i] = color_chico(bpix[i])
                        continue
                elif es_el and Y >= cintura:
                    # Por debajo de la cintura, donde estaba él: ella si
                    # tiene algo ahí (la mochila, las piernas); si no, su
                    # peto con el azul de ella.
                    rojo = v != eclear and (lambda e: e[0] > 2 * e[1] and e[0] > 2 * e[2])(_rgb8(eclut[v] & 0x7FFF))
                    blanco = min(c) > 150 and max(c) - min(c) < 30
                    if sentada and es_panuelo_chico(c):
                        # En las diagonales, por debajo de la cintura ese rojo
                        # no es su pañuelo (va en el cuello): es el arnés del
                        # caballo, y se queda como es. Hasta la 0.5.38 salía
                        # pintado con los naranjas de la mochila de ella.
                        out[i] = color_chico(bpix[i])
                    elif sentada and (blanco or not es_ropa_chico(c)):
                        # Sus manos en las riendas: guantes y antebrazos.
                        out[i] = color_chico(bpix[i])
                    elif v != eclear and not rojo and not sentada:
                        q = color_ella(v)
                        if q is not None:
                            out[i] = q
                    elif c[2] > c[0] + 40 and c[2] > c[1] + 10 and azules:
                        n = len(azules)
                        k = min(n - 1, sum(c) * n // 600)
                        q = color_ella(azules[k])
                        if q is not None:
                            out[i] = q
                    elif sentada and v != eclear and not rojo:
                        # La mochila de él por detrás: lo de ella que haya ahí.
                        q = color_ella(v)
                        if q is not None:
                            out[i] = q
                    elif sentada and naranjas and (X, Y) in mochila_el:
                        # Si no, su mochila con el naranja de ella.
                        n = len(naranjas)
                        k = min(n - 1, sum(c) * n // 600)
                        q = color_ella(naranjas[k])
                        if q is not None:
                            out[i] = q
                    elif sentada:
                        # Las motas naranjas del caballo (ver mochila_el).
                        out[i] = color_chico(bpix[i])
                    continue
            elif v != eclear and Y >= cintura and not sentada and not frente:
                # Debajo de la cintura donde no había nada: lo que asome de
                # ella (el fondo de la mochila), menos las botas.
                e = _rgb8(eclut[v] & 0x7FFF)
                suya = not (e[0] > 2 * e[1] and e[0] > 2 * e[2])
            if suya:
                q = color_ella(v)
                if q is not None:
                    out[i] = q
    # De espaldas, restos sueltos de él por encima de la cintura a la derecha
    # de la cabeza (el borde naranja oscuro de su visera o su mochila, que por
    # el color pasa por caballo): fuera antes de rellenar los huecos. Hasta la
    # 0.5.38 el relleno llevaba el pelo de ella hasta ellos y salían unas
    # rayitas a la derecha del pelo en NW. A ese lado no está la cabeza del
    # caballo, y la cola es más grande.
    if espaldas:
        de_el = lambda x, y: out[y * bw + x] and clut[out[y * bw + x]] & CRUDO
        vistos = set()
        for y0 in range(min(cintura, bh)):
            for x0 in range(bx, bw):
                if (x0, y0) in vistos or not de_el(x0, y0):
                    continue
                grupo, pila = [], [(x0, y0)]
                vistos.add((x0, y0))
                while pila:
                    x, y = pila.pop()
                    grupo.append((x, y))
                    for a in (-1, 0, 1):
                        for b in (-1, 0, 1):
                            q = (x + a, y + b)
                            if (0 <= q[0] < bw and 0 <= q[1] < bh and q not in vistos
                                    and de_el(*q)):
                                vistos.add(q)
                                pila.append(q)
                if len(grupo) <= 3:
                    for x, y in grupo:
                        out[y * bw + x] = 0
    # Huecos estrechos donde él tenía algo y ya no hay nada (entre la crin y
    # su melena, o la mochila de él donde ella no llega): el color de al lado.
    for y in range(bh):
        fila = out[y * bw:(y + 1) * bw]
        for x in range(bw):
            if fila[x] or not op(y * bw + x):
                continue
            izq = next((x - k for k in range(1, JINETE_HUECO + 1) if x - k >= 0 and fila[x - k]), None)
            der = next((x + k for k in range(1, JINETE_HUECO + 1) if x + k < bw and fila[x + k]), None)
            if izq is not None and der is not None and der - izq <= JINETE_HUECO + 1:
                out[y * bw + x] = fila[izq]
    # Grupitos sueltos (restos de la correa de la mochila al cortarla): fuera.
    visto = set()
    for y0 in range(bh):
        for x0 in range(bw):
            if not out[y0 * bw + x0] or (x0, y0) in visto:
                continue
            grupo, pila = [], [(x0, y0)]
            visto.add((x0, y0))
            while pila:
                x, y = pila.pop()
                grupo.append((x, y))
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        q = (x + a, y + b)
                        if (0 <= q[0] < bw and 0 <= q[1] < bh and q not in visto
                                and out[q[1] * bw + q[0]]):
                            visto.add(q)
                            pila.append(q)
            if len(grupo) <= 3:
                for x, y in grupo:
                    out[y * bw + x] = 0
    return bw, bh, bytes(out), clut


# De lado (W y, en espejo, E) BTN sí la tiene montada: en la carrera de
# caballos (grupo CARRERA) está parada (59) y galopando (47-58), mirando a la
# izquierda. Su caballo es el mismo que el del chico (ver caballo_lado): de
# lado va el dibujo entero de BTN, encajado por el caballo.
CARRERA = 0x7f3858c
CARRERA_PARADA = 59
CARRERA_GALOPE = list(range(47, 59))
# El galope son 6 pasos, dos veces: 47-52 y 53-58, que coinciden píxel a
# píxel con los del chico (940-945). Ella sube la mano a la cara en la 49,
# la 51 y la 53: van los 6 con la mano quieta en el pecho, uno de cada paso.
# Hasta la 0.5.49 iban los pares (48-58), que son los pasos 2, 4 y 6 dos
# veces: el caballo se saltaba la mitad de la zancada, y al paso galopaba a
# cámara lenta.
CARRERA_MANO_QUIETA = [47, 54, 55, 56, 57, 58]
JINETE_LADO_LOMO = 6  # filas sobre el asiento donde empieza el lomo del caballo
JINETE_LADO_CUELLO = 4  # columnas a la izquierda de la cara de él que también se quitan (cuello suelto)


def _de_ella_btn(c):
    r, g, b = c
    if r > 40 and b < r * 0.75 and abs(r - g) < 0.2 * r + 8:
        return "pelo"
    if r > 170 and g > 115 and b > 85 and r - b > 25 and r - g < 75:
        return "piel"
    if min(c) > 150 and max(c) - min(c) < 45:
        return "blanco"
    if b > r + 40 and g >= r + 15 and b > g + 25:
        return "azul"
    if r > 140 and g < 90 and b < 90:
        return "rojo"
    if max(c) < 45:
        return "negro"
    return None


def jinete_de_carrera(img):
    """Ella sola, sin el caballo, de un dibujo de la carrera de BTN."""
    w, h, pix, clut = img
    clear = clut.index(0) if 0 in clut else 0
    vis = lambda i: pix[i] != clear and pix[i] < len(clut) and clut[pix[i]]
    cl = [_de_ella_btn(_rgb8(clut[pix[i]])) if vis(i) else None for i in range(w * h)]
    rub = [i % w for i in range(w * h) if cl[i] == "pelo" and _rgb8(clut[pix[i]])[0] > 180]
    x0, x1 = min(rub) - 3, max(rub) + 2
    filas_azul = {}
    for i in range(w * h):
        if cl[i] == "azul" and x0 <= i % w <= x1:
            filas_azul[i // w] = filas_azul.get(i // w, 0) + 1
    asiento = max(y for y, n in filas_azul.items() if n >= 3)
    out = bytearray([clear]) * (w * h)
    for i in range(w * h):
        k, x, y = cl[i], i % w, i // w
        if not k or not (x0 <= x <= x1):
            continue
        if y > asiento + (6 if k == "rojo" else 1):
            continue
        if k == "negro" and not any(
                0 <= x + a < w and 0 <= y + b < h and cl[(y + b) * w + x + a] in ("pelo", "piel", "azul", "blanco")
                for a in (-1, 0, 1) for b in (-1, 0, 1)):
            continue
        out[i] = pix[i]
    # Sin píxeles sueltos.
    for i in range(w * h):
        x, y = i % w, i // w
        if out[i] != clear and not any(
                (a or b) and 0 <= x + a < w and 0 <= y + b < h and out[(y + b) * w + x + a] != clear
                for a in (-1, 0, 1) for b in (-1, 0, 1)):
            out[i] = clear
    return w, h, bytes(out), clut


def _asiento(w, h, ok, azul, desde=0):
    """Fila de abajo y centro del peto (filas con al menos 3 píxeles azules)."""
    filas = {}
    for y in range(desde, h):
        xs = [x for x in range(w) if ok(y * w + x) and azul(y * w + x)]
        if len(xs) >= 3:
            filas[y] = xs
    y = max(filas)
    xs = filas[y] + filas.get(y - 1, []) + filas.get(y - 2, [])
    return y, (min(xs) + max(xs) + 1) // 2


def jinete_lado(chico, ella):
    """Ella de la carrera de BTN sobre el caballo del chico, de lado."""
    bw, bh, bpix, bclut = chico
    ew, eh, epix, eclut = ella
    eclear = eclut.index(0) if 0 in eclut else 0
    op = lambda i: bpix[i] < len(bclut) and bclut[bpix[i]] != 0
    col = lambda i: _rgb8(bclut[bpix[i]])
    top = next(y for y in range(bh) if any(op(y * bw + x) for x in range(bw)))
    barbilla = top + JINETE_CABEZA
    azul_b = lambda i: (lambda c: c[2] > c[0] + 40 and c[2] > c[1] + 10)(col(i))
    by, bx = _asiento(bw, bh, op, azul_b, barbilla)
    # Por encima del asiento, de su cara hacia la derecha solo está él (de
    # lado, su cara en sombra y su pelo tienen el marrón del caballo): ahí
    # nada es caballo. La cabeza, el cuello y la crin del caballo van a la
    # izquierda; la grupa y la cola, por debajo de esas filas.
    hasta = by - JINETE_LADO_LOMO
    cara = [x for y in range(top, barbilla + 6) for x in range(bw)
            if op(y * bw + x) and es_jinete_chico(col(y * bw + x)) and not es_ropa_chico(col(y * bw + x))]
    izq = (min(cara) if cara else min(x for y in range(top, barbilla) for x in range(bw)
                                      if op(y * bw + x) and es_ropa_chico(col(y * bw + x)))) - JINETE_LADO_CUELLO
    # A la altura de la gorra, también lo que asoma a la izquierda de su cara
    # (la patilla).
    gorra = min(x for y in range(top, barbilla) for x in range(bw)
                if op(y * bw + x) and es_ropa_chico(col(y * bw + x))) - 1
    suyo = lambda x, y: (y < hasta and x >= izq) or (y < top + 16 and x >= gorra)
    caballo = set()
    pila = [(x, y) for y in range(barbilla, bh) for x in range(bw)
            if op(y * bw + x) and not es_jinete_chico(col(y * bw + x)) and not suyo(x, y)]
    caballo.update(pila)
    while pila:
        x, y = pila.pop()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + a, y + b)
            if 0 <= q[0] < bw and 0 <= q[1] < bh and q not in caballo and not suyo(*q):
                i = q[1] * bw + q[0]
                if op(i) and not es_jinete_chico(col(i)):
                    caballo.add(q)
                    pila.append(q)
    azul_e = lambda i: _de_ella_btn(_rgb8(eclut[epix[i]])) == "azul"
    ey, ex = _asiento(ew, eh, lambda i: epix[i] != eclear, azul_e)
    dx, dy = bx - ex, by - ey
    clut = [0]
    de_ella, del_chico = {}, {}

    def color(v, tabla, fuente, crudo):
        if v not in tabla:
            if len(clut) >= 256:
                return None
            tabla[v] = len(clut)
            clut.append(fuente[v] | crudo)
        return tabla[v]

    out = bytearray(bw * bh)
    suya = set()
    for (x, y) in caballo:
        q = color(bpix[y * bw + x], del_chico, bclut, CRUDO)
        if q is not None:
            out[y * bw + x] = q
    # Donde estaba él, dentro del caballo (su pierna sobre el costado): el
    # color del caballo más cercano en esa fila.
    for y in range(barbilla, bh):
        for x in range(bw):
            i = y * bw + x
            if out[i] or not op(i) or (x, y) in caballo:
                continue
            izq = next((x - k for k in range(1, 9) if (x - k, y) in caballo), None)
            der = next((x + k for k in range(1, 9) if (x + k, y) in caballo), None)
            if izq is not None and der is not None:
                fuente = izq if x - izq <= der - x else der
                out[i] = out[y * bw + fuente]
    for y in range(eh):
        for x in range(ew):
            v = epix[y * ew + x]
            X, Y = x + dx, y + dy
            if v == eclear or not (0 <= X < bw and 0 <= Y < bh):
                continue
            q = color(v, de_ella, eclut, 0)
            if q is not None:
                out[Y * bw + X] = q
                suya.add((X, Y))
    # El cuello del caballo, entre la crin y el pecho de ella: donde estaban
    # la cara y el brazo de él y ella no llega, el color del caballo que
    # queda a su izquierda en esa fila.
    for y in range(barbilla - 4, hasta):
        delante = [x for x in range(bw) if (x, y) in suya]
        if not delante:
            continue
        for x in range(izq, min(delante)):
            i = y * bw + x
            if out[i] or not op(i):
                continue
            fuente = next((x - k for k in range(1, 12) if (x - k, y) in caballo), None)
            if fuente is not None:
                out[i] = out[y * bw + fuente]
    return bw, bh, bytes(out), clut


def con_bebe(chico, ella):
    """Ella con el bebé del dibujo del chico en brazos: el bebé entero
    (vistas_herramientas.bebe_de) encima de ella, y sus guantes encima del
    bebé (lo sujeta). Hasta la 0.5.38 el bebé era lo que había a la izquierda
    de la cabeza de él, menos su pelo castaño: solo la cabeza, partida.

    La paleta lleva solo los colores que se ven, los del bebé primero: si no
    caben en 256, los de ella que menos se ven pasan al más parecido de los
    que quedan (antes se metían todos los de ella y en 797 el bebé se quedaba
    sin los de su capucha)."""
    bw, bh, bpix, bclut = chico
    ew, eh, epix, eclut = ella
    eclear = eclut.index(0) if 0 in eclut else 0
    op = lambda i: bpix[i] < len(bclut) and bclut[bpix[i]] != 0
    bx, by = pies(bw, bh, op)
    ex, ey = pies(ew, eh, lambda i: epix[i] != eclear)
    dx, dy = bx - ex + BEBE_DX, by - ey
    de_ella = {(x + dx, y + dy): eclut[epix[y * ew + x]] for y in range(eh) for x in range(ew)
               if epix[y * ew + x] != eclear and 0 <= x + dx < bw and 0 <= y + dy < bh}
    capa = dict(de_ella)
    cp = {(i % bw, i // bw): _rgb8(bclut[bpix[i]]) for i in range(bw * bh) if op(i)}
    del_bebe = set()
    for x, y in vistas_herramientas.bebe_de(cp):
        capa[(x, y)] = bclut[bpix[y * bw + x]] | CRUDO
        del_bebe.add(capa[(x, y)])
    # Sus guantes, delante del bebé: lo claro y gris (no la piel clara) que
    # queda por debajo de su cara.
    cara = [p for p, c in de_ella.items() if vistas_herramientas.es_cara(_rgb8(c & 0x7FFF))]
    cara = max(vistas_herramientas._componentes(cara, diagonal=True), key=len)
    barbilla = max(y for _, y in cara)
    for p, c in de_ella.items():
        r, g, b = _rgb8(c & 0x7FFF)
        if p[1] > barbilla and min(r, g, b) > 170 and max(r, g, b) - min(r, g, b) < 40:
            capa[p] = c
    cuenta = {}
    for c in capa.values():
        cuenta[c] = cuenta.get(c, 0) + 1
    orden = sorted(cuenta, key=lambda c: (c not in del_bebe, -cuenta[c]))
    quedan = orden[:255]
    indice = {c: k + 1 for k, c in enumerate(quedan)}
    for c in orden[255:]:
        rgb = _rgb8(c & 0x7FFF)
        indice[c] = 1 + min(range(len(quedan)), key=lambda k: sum(
            (p - q) ** 2 for p, q in zip(_rgb8(quedan[k] & 0x7FFF), rgb)))
    out = bytearray(bw * bh)
    for (x, y), c in capa.items():
        out[y * bw + x] = indice[c]
    return bw, bh, bytes(out), [0] + quedan


BEBE_DX = 3      # ella un poco a la derecha, para que el bebé no la tape


def categoria(nombre):
    m = re.match(r"(.*?)_(S|SW|W|NW|N|NE|E|SE)$", nombre)
    base, dirn = (m.group(1), m.group(2)) if m else (nombre, None)
    base = re.sub(r"_\d+$", "", base)
    best = None
    for k in CICLOS:
        if base == k or base.startswith(k + "_") or base.startswith(k):
            if best is None or len(k) > len(best):
                best = k
    return best, dirn


POR_DEFECTO = set()


def listar_sin_imagen(anims, asignado):
    """Con SIN_IMAGEN=1: los fotogramas del chico que se quedan en la pose de
    pie por defecto (ni categoría, ni FIJOS, ni jinete, bebé o vacío), con las
    animaciones que los usan."""
    usos = {}
    for sc in anims["scripts"]:
        if sc["anim"] < len(anims["anims"]):
            for f in anims["anims"][sc["anim"]]["frames"]:
                for p in f["parts"]:
                    usos.setdefault(p[0], set()).add(sc["name"])
    for c in sorted(POR_DEFECTO - set(FIJOS)):
        g = asignado.get(c)
        if not (isinstance(g, str) and g.startswith(("JINETE_", "BEBE_", "VACIO"))):
            print("SIN_IMAGEN %d: %s" % (c, " ".join(sorted(usos.get(c, ())))))


def mapear(anims, nboy, boy_length):
    """Fotograma del chico -> índice de imagen de ella."""
    asignado = {}
    vista_de = {}
    # Las que van en espejo, al final: casi todas usan los fotogramas de otra
    # sin espejo, que manda. Hasta la 1.0.3 se saltaban y los fotogramas que
    # solo salen en espejo (bailar y sonrojarse) se quedaban con el chico.
    guiones = [s for s in anims["scripts"] if s["anim"] < len(anims["anims"])]
    for s in [s for s in guiones if not s["flip"]] + [s for s in guiones if s["flip"]]:
        cat, dirn = categoria(s["name"])
        vista = 1 if dirn in ESPALDAS else 0
        frames = anims["anims"][s["anim"]]["frames"]
        cuerpos = []
        for f in frames:
            partes = [p[0] for p in f["parts"] if p[0] < nboy and p[0] not in EFECTOS]
            if not partes:
                continue
            cuerpo = max(partes, key=boy_length)
            if boy_length(cuerpo) >= MIN_LENGTH and cuerpo not in cuerpos:
                cuerpos.append(cuerpo)
        # Solo cuentan los fotogramas nuevos: los ya asignados (la pose de pie
        # que se repite dentro del paso, por ejemplo) no consumen ciclo.
        k = 0
        for c in cuerpos:
            vista_de.setdefault(c, vista)
            if c in asignado or cat is None:
                continue
            ciclo = CICLOS[cat][vista]
            asignado[c] = ciclo[k % len(ciclo)]
            k += 1

    # Cuerpos sin categoría: de pie en su vista. POR_DEFECTO los apunta (con
    # SIN_IMAGEN=1, main los lista con sus animaciones si no van en FIJOS: así
    # salió que al levantarse de la siesta, 428-438, iba de pie de frente).
    POR_DEFECTO.clear()
    for c, vista in vista_de.items():
        if c not in asignado:
            POR_DEFECTO.add(c)
        asignado.setdefault(c, CICLOS["STANDING"][vista][0])

    return asignado


def main():
    girl = open(sys.argv[1], "rb").read()
    rom_path, decomp = Path(sys.argv[2]), Path(sys.argv[3])
    anims = json.loads(Path(sys.argv[4]).read_text())
    out = Path(sys.argv[5])

    sys.path.insert(0, str(decomp / "tools"))
    from libhm64.common import rom
    from libhm64.sprites import addresses
    rom.set_rom_path(rom_path)
    data = rom_path.read_bytes()
    info = addresses.get_sprite_by_label("player")
    offs = addresses.get_spritesheet_offsets(info)
    nboy = len(offs) - 1

    def boy_length(i):
        n = i + 1
        while n < len(offs) - 1 and offs[n] == offs[i]:
            n += 1
        return offs[n] - offs[i]

    def boy_size(i):
        a = info.addr_base + offs[i]
        return struct.unpack_from("<hh", data, a + 4)

    def boy_pix(i):
        """Índices de color del fotograma del chico, uno por píxel."""
        a = info.addr_base + offs[i]
        w, h = boy_size(i)
        px = data[a + 8:a + 8 + boy_length(i)]
        if data[a + 3] & 0x10:
            out = bytearray()
            for b in px[:w * h // 2]:
                out += bytes((b >> 4, b & 0xF))
            return bytes(out)
        return bytes(px[:w * h])

    # Qué píxeles del chico se ven: el transparente es el color de su paleta
    # sin alfa (el 165, 177 o 183 según el fotograma, nunca el 0). Antes se
    # tomaba el 0 como transparente y todo el lienzo contaba como chico: ella
    # iba al centro del lienzo y no a los pies de él, y donde él se inclina
    # (la hoz o la azada en alto) quedaba corrida de lado.
    _ao = addresses.get_asset_offsets(info.addr_index)
    _pal_offs = addresses.get_palette_offsets(info.addr_base, _ao)
    _pal_map = addresses.get_sprite_to_palette_map(info.addr_base, _ao, nboy)

    # De momento solo en las herramientas (en el resto ella iba bien con el
    # cálculo de antes; ver NOTAS 0.5.19 para revisarlos).
    con_opaco = set()
    for _s in anims["scripts"]:
        if _s["name"].startswith(("SICKLE_", "HOE_", "AX_", "HAMMER_", "WATERING_CAN")):
            for _f in anims["anims"][_s["anim"]]["frames"]:
                con_opaco.update(_p[0] for _p in _f["parts"])

    def boy_opaco(c):
        a = info.addr_base + _ao[1] + _pal_offs[_pal_map[c]] + 4
        alfa = [struct.unpack_from(">H", data, a + 2 * k)[0] & 1 for k in range(256)]
        return bytes(alfa[v] for v in boy_pix(c))

    head0 = bytearray(data[info.addr_base + offs[0]:info.addr_base + offs[0] + 8])
    imgs = imagenes_grupo(girl, GRUPO_CAMPO)
    assert len(imgs) == IMAGENES_CAMPO, len(imgs)
    for nombre, grupo, cuantas in GRUPOS_EXTRA:
        assert len(imgs) == globals()[nombre], nombre
        extra = imagenes_grupo(girl, grupo)
        if nombre in GRUPOS_DESDE:
            extra = extra[GRUPOS_DESDE[nombre]:GRUPOS_DESDE[nombre] + cuantas]
        else:
            extra = [i for i in extra if i[1] > 30]
        if nombre in GRUPOS_PRIMERAS:
            extra = extra[:cuantas]
        assert len(extra) == cuantas, (nombre, len(extra))
        imgs += extra
    # La hoja del hacha al golpear (84-86), gris como al cargar y como la del
    # chico (vistas_herramientas.hoja_gris).
    for k in HACHA_GOLPES:
        imgs[k] = vistas_herramientas.hoja_gris(imgs[k])

    # La regadera morada: las paletas verdes del juego (REGADERA_PALETAS)
    # tal como vienen de la ROM y pintadas con el morado de ella.
    rampa = rampa_regadera(imgs)
    recolor_de, recolor_a, recolor_prueba = [], [], []
    for label, k in REGADERA_PALETAS:
        verde = paleta_rom(data, addresses, label, k)
        morada, verdes = pintar_morado(verde, rampa)
        recolor_de.append(verde)
        recolor_a.append(morada)
        # Byte que el mod mira primero: el de un verde lleno (la cabecera se
        # repite en muchas paletas).
        recolor_prueba.append(4 + 2 * verdes[len(verdes) // 2])
        print(f"regadera: paleta {k} de {label}, {len(verdes)} verdes a morado")

    asignado = mapear(anims, nboy, boy_length)
    asignado.update(FIJOS)
    # La azada de BTN (129-139) no sale en ningún fotograma (ni en la hoz).
    _azada_btn = sorted(c for c, g in asignado.items() if isinstance(g, int) and 129 <= g <= 139)
    assert not _azada_btn, "fotogramas con la azada de BTN: %s" % _azada_btn

    # Las vistas rectas (frente, perfil y espaldas) de vistas_rectas.py.
    vistas = vistas_rectas(girl, imgs)
    # Y las del traje de flores (vistas_traje.py).
    vistas.update(vistas_traje.vistas_traje(imgs[BAILE:BAILE + 18], vistas, sys.modules[__name__]))

    # Para revisar acción por acción (tmp/comparar_acciones.py): qué imagen
    # de ella va en cada fotograma del chico y las poses de los ciclos.
    def _pose(p):
        return _pose(p[1]) if isinstance(p, tuple) else p
    Path("extraido/mapa_granjera.json").write_text(json.dumps({
        "asignado": {str(c): g for c, g in sorted(asignado.items())},
        "ciclos": {str(a): [_pose(p) for p in l] for a, (l, _) in sorted(RITMOS.items())},
        "grupos": {n: globals()[n] for n, _, _ in GRUPOS_EXTRA},
    }))

    # Fila de los pies (respecto al centro del lienzo) en los fotogramas de
    # las animaciones con ritmo propio: la mediana de todo el ciclo, la misma
    # que usa el mod al componer la pose. Si el juego llega a dibujar la
    # imagen fija de uno de esos fotogramas, ella no da un saltito.
    def pies_en_el_juego(anim):
        """(fotograma, ancla y, fila de los pies en el juego) de cada pieza del
        chico en la animación anim."""
        medidas = []
        for f in anims["anims"][anim]["frames"]:
            for part in f["parts"]:
                c = part[0]
                if c < nboy:
                    bw, bh = boy_size(c)
                    bp = boy_pix(c)
                    _, by = pies(bw, bh, lambda i: bp[i] != 0)
                    # El eje y del juego va hacia arriba: el centro del lienzo
                    # queda -ancla_y por encima de la entidad, y el suelo,
                    # pies + ancla_y por debajo del centro.
                    medidas.append((c, part[2], by - bh // 2 + part[2]))
        return medidas

    pies_fijos = {}
    for anim in sorted(RITMOS):
        medidas = pies_en_el_juego(anim)
        if medidas:
            my = sorted(m[2] for m in medidas)[len(medidas) // 2]
            for c, ay, _ in medidas:
                pies_fijos.setdefault(c, my - ay)
    # Y en las de SUELO_FIJO (la boda), el suelo de toda la animación.
    anim_de = {s["name"]: s["anim"] for s in anims["scripts"]}
    for nombre in SUELO_FIJO:
        medidas = pies_en_el_juego(anim_de[nombre])
        my = sorted(m[2] for m in medidas)[len(medidas) // 2]
        for c, ay, _ in medidas:
            pies_fijos[c] = my - ay
    # Al comer, sus pies en el mismo suelo que de pie en diagonal (SW, el
    # fotograma 3 del chico, que ya va al de su ciclo). Comer se dibuja en
    # diagonal y al acabar el juego la pone de pie mirando adonde miraba; el
    # chico acaba de comer a la altura de su STANDING_SW. El último bocado
    # (484) lleva otra ancla (se compensa con ancla_y: si no, la dejaba un
    # píxel más abajo). Hasta la 0.5.51 iba al suelo de pie mirando abajo (el
    # fotograma 0), que en ella queda un píxel más arriba que en diagonal: al
    # acabar de comer bajaba un píxel de golpe.
    ancla_y = {}
    ancla_x = {}
    for a in anims["anims"]:
        for f in a["frames"]:
            for part in f["parts"]:
                ancla_y.setdefault(part[0], part[2])
                ancla_x.setdefault(part[0], part[1])
    # Negar con la cabeza, igual: quieta en el sitio, sus pies en el suelo de
    # estar de pie en esa dirección (SW, el 3; de espaldas NW, el 9). Hasta la
    # 0.5.51, en diagonal sus dibujos de negar (464 y 463) quedaban un píxel
    # más abajo que el 484 y de espaldas el 509 dos más arriba: subía y bajaba
    # al negar, y el chico no se mueve. De lado (W) ya iban bien.
    suelo_de_pie = {c: 3 for c in COMER}
    suelo_de_pie.update({464: 3, 463: 3, 516: 9, 509: 9})
    for c, ref in suelo_de_pie.items():
        if ref in pies_fijos:
            pies_fijos[c] = pies_fijos[ref] + ancla_y[ref] - ancla_y[c]

    # Cada imagen, con el estilo de HM64 (estilo_hm64.py): tres pasadas de
    # suavizado y el contorno exterior del color de lo que rodea.
    estilo_cache = {}

    def estilizada(g):
        if g not in estilo_cache:
            im = vistas[g] if isinstance(g, str) else imgs[g]
            for _ in range(PASADAS_HM64):
                im = estilo_hm64(im, suavizado=SUAVIZADO_HM64, parecido=PARECIDO_HM64)
            estilo_cache[g] = im
        return estilo_cache[g]

    # Vistas montadas con imágenes ya estilizadas (no se vuelven a pasar por
    # estilo_hm64): recortes para el agua y la cama, y montada a caballo.
    ao = addresses.get_asset_offsets(info.addr_index)
    pal_offs = addresses.get_palette_offsets(info.addr_base, ao)
    pal_map = addresses.get_sprite_to_palette_map(info.addr_base, ao, nboy)

    def boy_frame(c):
        a = info.addr_base + ao[1] + pal_offs[pal_map[c]] + 4
        clut = []
        for k in range(256):
            v = struct.unpack_from(">H", data, a + 2 * k)[0]
            r, g, b, al = (v >> 11) & 31, (v >> 6) & 31, (v >> 1) & 31, v & 1
            clut.append(0 if not al else (r | (g << 5) | (b << 10)) or 1)
        w, h = boy_size(c)
        return w, h, boy_pix(c), clut

    # Herramientas rectas (S y N): su cuerpo y la herramienta del chico.
    import vistas_rectas as _vr
    _frente = imagenes_grupo(girl, _vr.GRUPO_FRENTE)[_vr.FRENTE]
    _herr, herr_anclas = vistas_herramientas.crear(imgs, vistas, _frente, boy_frame, crudo=CRUDO,
                                                   grupo_frente=imagenes_grupo(girl, _vr.GRUPO_FRENTE))
    vistas.update(_herr)
    # El fotograma del chico que hace de modelo de cada una (ver
    # herramienta_fijo).
    herr_modelo = {"HERR_%s_%s" % (h, pose): p["chico"]
                   for h, poses in vistas_herramientas.POSES.items() for pose, p in poses.items()}
    # Las de golpear de frente agachada: el suyo (su cabeza, donde la de él).
    herr_modelo.update({vistas_herramientas.golpe_s_nombre(h, c): c
                        for h, fs in vistas_herramientas.GOLPE_S_CUERPOS.items() for c, k in fs.items()
                        if k != 2})
    # Las cargas de los niveles 2 y 3: el suyo.
    herr_modelo.update({vistas_herramientas.carga_nombre(h, l, c): c
                        for h, ls in vistas_herramientas.CARGAS.items() for l, fs in ls.items() for c in fs})
    # La hoz, una imagen por fotograma del chico: de frente y de espaldas,
    # como las de arriba (su modelo, el mismo fotograma); en diagonal, con las
    # medidas del dibujo de ella del que salen (ver colocar).
    _hoz, _hoz_anclas, hoz_desplaz = vistas_herramientas.hoz(imgs, vistas, _frente, boy_frame, crudo=CRUDO)
    vistas.update(_hoz)
    herr_anclas.update(_hoz_anclas)
    # El hacha de espaldas en diagonal, golpeando (como la hoz en diagonal).
    _hac, _, hac_desplaz = vistas_herramientas.hacha_nw(imgs, vistas, _frente, boy_frame, crudo=CRUDO)
    vistas.update(_hac)
    hoz_desplaz.update(hac_desplaz)
    # La azada de espaldas en diagonal: sus dibujos con la cara de atrás de
    # la hoja en el gris lila de la del chico.
    _aza, aza_desplaz = vistas_herramientas.azada_nw(imgs, boy_frame, crudo=CRUDO)
    vistas.update(_aza)
    hoz_desplaz.update(aza_desplaz)
    # El pienso de frente en diagonal y de lado, con el saco del chico.
    _pie, _, pie_desplaz = vistas_herramientas.pienso_sw(imgs, vistas, _frente, boy_frame, crudo=CRUDO)
    vistas.update(_pie)
    hoz_desplaz.update(pie_desplaz)
    herr_modelo.update({vistas_herramientas.hoz_nombre(c): c for c in vistas_herramientas.HOZ_POSES
                        if vistas_herramientas.hoz_nombre(c) in _hoz_anclas})
    _reg, _reg_anclas, _ = vistas_herramientas.regadera(imgs, vistas, _frente, boy_frame, crudo=CRUDO)
    vistas.update(_reg)
    herr_anclas.update(_reg_anclas)
    herr_modelo.update({vistas_herramientas.regadera_nombre(c): c for c in vistas_herramientas.REG_POSES})
    _ani, _ani_anclas, _ani_modelo = vistas_herramientas.animales(imgs, vistas, _frente, boy_frame, crudo=CRUDO)
    vistas.update(_ani)
    herr_anclas.update(_ani_anclas)
    herr_modelo.update(_ani_modelo)
    # Tropezar de frente y de espaldas (ver FIJOS): poses montadas con piezas
    # suyas, colocadas como sus dibujos (por la cabeza y lo más bajo).
    _trop = vistas_herramientas.tropiezo(imgs, vistas, _frente)
    _trop.update(vistas_herramientas.silbar(imgs))
    _trop.update(vistas_herramientas.ocarina(imgs, boy_frame, crudo=CRUDO))
    _trop.update(vistas_herramientas.pienso(imgs, boy_frame, crudo=CRUDO))
    vistas.update(_trop)

    extra = {}
    for k in (0, 3, 4, 5):
        extra["AGUA_%d" % k] = recortar(estilizada(BANO + k), RECORTE_AGUA)
    for k in (0, 1):
        extra["TOALLA_%d" % k] = recortar(estilizada(BANO_TOALLA + k), RECORTE_AGUA)
    jinete_de = {"S": "S", "SW": 1, "W": "W_1", "NW": 0, "N": "N"}
    carrera = imagenes_grupo(girl, CARRERA)
    for k in [CARRERA_PARADA] + CARRERA_GALOPE:
        vistas["CARRERA_%d" % k] = carrera[k]
    for sc in anims["scripts"]:
        m = re.match(r"HORSE_\w+?_(S|SW|W|NW|N)$", sc["name"])
        if sc["flip"] or not m or sc["anim"] >= len(anims["anims"]):
            continue
        for n, f in enumerate(anims["anims"][sc["anim"]]["frames"]):
            for part in f["parts"]:
                c = part[0]
                if c < nboy and boy_length(c) >= MIN_LENGTH:
                    nombre = "JINETE_%d" % c
                    if nombre in extra:
                        continue
                    if m.group(1) == "W":
                        # Parada: la 59. Al paso (BTN no lo tiene), la 59 con
                        # las patas del caballo de él andando. Al galope, la de
                        # la mano quieta cuyo caballo encaja con el de él (al
                        # píxel); al saltar y al caer, la que más se parece
                        # (de esas o la 59).
                        if "WALKING" in sc["name"]:
                            img, solape, _ = caballo_lado.caballo_al_paso(
                                boy_frame(c), estilizada("CARRERA_%d" % CARRERA_PARADA))
                            k = CARRERA_PARADA
                        elif "STANDING" in sc["name"]:
                            k = CARRERA_PARADA
                            img, solape = caballo_lado.caballo_entero(boy_frame(c), estilizada("CARRERA_%d" % k))
                        else:
                            opciones = CARRERA_MANO_QUIETA + ([] if "RUNNING" in sc["name"] else [CARRERA_PARADA])
                            k, img, solape = caballo_lado.mejor_de(
                                boy_frame(c), {k: estilizada("CARRERA_%d" % k) for k in opciones})
                            assert "RUNNING" not in sc["name"] or solape > 0.97, (c, k, solape)
                        if os.environ.get("POSICIONES"):
                            print("  de lado a caballo: %d con BTN %d (solape %.2f)" % (c, k, solape))
                        extra[nombre] = img
                        asignado[c] = nombre
                    else:
                        extra[nombre] = jinete(boy_frame(c), estilizada(jinete_de[m.group(1)]),
                                               espaldas=m.group(1) in ("NW", "N"),
                                               frente=m.group(1) == "S",
                                               sentada=m.group(1) in ("SW", "NW"))
                        asignado[c] = nombre
    _espejos = {g for g in FIJOS.values() if isinstance(g, str) and g.startswith("ESPEJO_")}
    _espejos |= {k for k, _, _ in hoz_desplaz.values() if isinstance(k, str)}
    for g in sorted(_espejos):
        w, h, pix, clut = estilizada(int(g[7:]))
        extra[g] = (w, h, bytes(pix[y * w + w - 1 - x] for y in range(h) for x in range(w)), clut)
    for c in (796, 797, 798, 799, 800):
        extra["BEBE_%d" % c] = con_bebe(boy_frame(c), estilizada(LEVANTAR + 1))
        asignado[c] = "BEBE_%d" % c
    extra["VACIO"] = (8, 8, bytes(64), [0, 1])
    for k in SONROJO:
        extra["SONROJO_%d" % k] = sonrojar(estilizada(1), k)
    # La hoz, ya con estilo, también al .pkl (para tmp/comparar_acciones.py).
    for g in list(_hoz) + list(_hac) + list(_aza) + list(_pie) + list(_reg) + list(_ani) + list(_trop):
        extra[g] = estilizada(g)
    for c in CABEZAS_CHICO:
        asignado[c] = "VACIO"
    if os.environ.get("SIN_IMAGEN"):
        listar_sin_imagen(anims, asignado)
    vistas.update(extra)
    estilo_cache.update(extra)
    import pickle
    Path("extraido/vistas_extra.pkl").write_bytes(pickle.dumps(extra))
    # Cada pieza de cabeza va siempre con el mismo cuerpo, en el mismo sitio
    # respecto a él: pieza -> (cuerpo, dx, dy) entre sus anclas.
    cabeza_pieza = {}
    for _anim in anims["anims"]:
        for _f in _anim["frames"]:
            _ps = _f["parts"]
            for _p in _ps:
                if _p[0] in CABEZAS_CHICO:
                    _v = (_ps[0][0], _p[1] - _ps[0][1], _p[2] - _ps[0][2])
                    assert cabeza_pieza.setdefault(_p[0], _v) == _v, (_p[0], _v, cabeza_pieza[_p[0]])
    Path("extraido/mapa_granjera.json").write_text(json.dumps({
        "asignado": {str(c): g for c, g in sorted(asignado.items())},
        "ciclos": {str(a): [_pose(p) for p in l] for a, (l, _) in sorted(RITMOS.items())},
        "grupos": {n: globals()[n] for n, _, _ in GRUPOS_EXTRA},
        # Las piezas de cabeza (en "asignado", VACIO): su cabeza recortada
        # del cuerpo de este fotograma del chico, dx, dy más allá de su ancla.
        "cabezas": {str(c): v for c, v in sorted(cabeza_pieza.items())},
    }))

    # Datos: una entrada por combinación (imagen, alto del chico).
    entradas, por_clave = [], {}
    paletas, pal_id = [], {}
    tex_blob = bytearray()
    mapa = [0xFFFF] * nboy
    posiciones = {}
    def suelo_ciclo(anim):
        """Fila del suelo de un ciclo con ritmo propio, en el juego respecto a la
        entidad: la mediana de la de los pies del chico en sus fotogramas,
        corregida con el ancla de cada uno."""
        medidas = []
        for f in anims["anims"][anim]["frames"]:
            for part in f["parts"]:
                c = part[0]
                if c < nboy:
                    bw, bh = boy_size(c)
                    bp = boy_pix(c)
                    medidas.append(pies(bw, bh, lambda i: bp[i] != 0)[1] - bh // 2 + part[2])
        return sorted(medidas)[len(medidas) // 2]

    def colocar_baile(c, g):
        """El lienzo del fotograma c del baile (o de sonrojarse) con la imagen g
        de ella: a partir de ella de pie mirando al mismo lado (con la misma
        ropa), que es de donde viene y adonde vuelve, para que no dé un salto
        (ver BAILE_SALTOS y BAILE_ESQUINA)."""
        traje = g in BAILE_DIBUJOS
        espaldas = c in BAILE_SALTOS or g in BAILE_ESPALDAS
        anim = ANIM_DIAGONAL[espaldas]
        pie = TRAJE_DE_PIE[anim] if traje else RITMOS[anim][0][0][1]
        w, h, pix, clut = estilizada(pie)
        op = lambda i: pix[i] < len(clut) and clut[pix[i]] != 0
        # La esquina del dibujo de pie en el juego, respecto a la entidad: el
        # centro de sus botas encima de la sombra y la fila de abajo en el
        # suelo, como se colocan las poses de los ciclos (más abajo).
        x, y = -botas_x(w, h, op), suelo_ciclo(anim) - pies(w, h, op)[1]
        if c in BAILE_SALTOS:
            dx, dy = desplaz_cabeza(estilizada(g), estilizada(pie), radio=6, tolera=2, minimo=0.75)
            x, y = x - dx, y - dy - BAILE_SALTOS[c]
        elif g in BAILE_ESQUINA or g in VUELTA_ESQUINA:
            dx, dy = BAILE_ESQUINA[g] if g in BAILE_ESQUINA else VUELTA_ESQUINA[g]
            x, y = x + dx, y + dy
        bw, bh = boy_size(c)
        if os.environ.get("POSICIONES"):
            print("  baile %d con %s: esquina en (%d, %d)" % (c, g, x, y))
        return lienzo(estilizada(g), bw, bh, minimo=BAILE_LIENZO,
                      fijo=(0, 0, x - ancla_x[c] + bw // 2, y - ancla_y[c] + bh // 2))

    def colocar_traje(c, g):
        """El lienzo del fotograma c con el dibujo g del traje (TRAJE_FIJOS):
        donde en sus ciclos, para que no dé un salto al empezar ni al acabar.
        En diagonal, a partir del de pie mirando al mismo lado, donde lo pone
        BTN; rectas, las vistas de vistas_traje tienen todas los pies en el
        mismo sitio de la imagen que la de pie."""
        if g in TRAJE_ESQUINA:
            anim = ANIM_DIAGONAL[isinstance(g, str) or g in BAILE_ESPALDAS]
            pie, (dx, dy) = TRAJE_DE_PIE[anim], TRAJE_ESQUINA[g]
        else:
            anim, pie, (dx, dy) = ANIM_DE_PIE[g[1]], g[:2], (0, 0)
        w, h, pix, clut = estilizada(pie)
        op = lambda i: pix[i] < len(clut) and clut[pix[i]] != 0
        bw, bh = boy_size(c)
        x, y = dx - botas_x(w, h, op), dy + suelo_ciclo(anim) - pies(w, h, op)[1]
        return lienzo(estilizada(g), bw, bh, minimo=BAILE_LIENZO,
                      fijo=(0, 0, x - ancla_x[c] + bw // 2, y - ancla_y[c] + bh // 2))

    def colocar(c, g):
        """El lienzo del fotograma c con la imagen g de ella (ver lienzo)."""
        if c in BAILE_SALTOS or c in BAILE_VUELTA or g in SONROJO_VISTAS or g in BAILE_ESQUINA:
            return colocar_baile(c, g)
        bw, bh = boy_size(c)
        if c in EN_CAMA:
            x, y = EN_CAMA[c]
            alto = EN_CAMA_ALTO.get(c, bh)
            return lienzo(figura(estilizada(g)), bw, alto, fijo=(-x, -y, bw // 2, alto // 2))
        if g in herr_anclas:
            return lienzo(estilizada(g), bw, bh, fijo=herramienta_fijo(c, g))
        k = hoz_desplaz[g][0] if g in hoz_desplaz else g
        args = (boy_opaco(c) if c in con_opaco else boy_pix(c), pies_fijos.get(c),
                (1, 5) if c in SOLO_CABEZA else (2, 5),
                cabeza_y_pies(boy_frame(c)) if c in SOLO_CABEZA else None,
                modo_botas(c, k),
                bw // 2 - ancla_x[c] + QUIETA_DE_PIE.get(c, 0)
                if c in CARGA_POR_BOTAS or c in QUIETA_DE_PIE else None)
        if g in hoz_desplaz:
            # La hoz: donde iba su imagen con su hoja (la del chico mide
            # distinto y, puesta por lo más bajo, la movía).
            _, x0, y0 = hoz_desplaz[g]
            gx, gy, bx, by = alinear(estilizada(k), bw, bh, *args)
            return lienzo(estilizada(g), bw, bh, fijo=(gx - x0, gy - y0, bx, by))
        if g in BODA_POR_CABEZA:
            # Novia andando: donde iría su 1, con la cabeza en el mismo sitio.
            gx, gy, bx, by = alinear(estilizada(BODA + 1), bw, bh, *args)
            dx, dy = desplaz_cabeza(estilizada(g), estilizada(BODA + 1))
            return lienzo(estilizada(g), bw, bh, fijo=(gx + dx, gy + dy, bx, by))
        return lienzo(estilizada(g), bw, bh, *args)

    def de_pie_en_el_juego(lado):
        """(x del centro de su cabeza, fila de sus suelas) en el juego, respecto
        a la entidad, de pie mirando a lado: va en un ciclo con ritmo propio,
        con el centro de sus botas encima de la sombra y las suelas en el suelo
        del ciclo (ver abajo)."""
        anim = ANIM_DE_PIE[lado]
        _, nombre, n = RITMOS[anim][0][0]
        assert n == 0, (anim, n)
        w, h, pix, clut = vistas[nombre]
        cabeza = vistas_herramientas.centro_pelo(vistas_herramientas.capa(vistas[nombre]))
        return cabeza - botas_x(w, h, lambda i: pix[i] < len(clut) and clut[pix[i]] != 0), suelo_ciclo(anim)

    def cabeza_chico_en_el_juego(c, espaldas):
        """x del centro de la cabeza del chico en el juego en el fotograma c. Si
        la herramienta le tapa un lado de la gorra (el izquierdo de frente, el
        derecho de espaldas), por el otro borde y lo que mide de pie."""
        bw, _ = boy_size(c)
        a, b = gorra_bordes(*boy_frame(c))
        if b - a + 1 >= ANCHO_GORRA:
            cx = (a + b + 1) // 2
        elif espaldas:
            cx = a + ANCHO_GORRA // 2
        else:
            cx = b - ANCHO_GORRA // 2 + 1
        return cx - bw // 2 + ancla_x[c]

    # Herramientas rectas: las botas, en el suelo de cuando está de pie
    # mirando a ese lado; la cabeza, donde de pie, movida de lado lo que se
    # mueve la del chico (de pie, DE_PIE_RECTA) en el fotograma de esa pose
    # (el de vistas_herramientas.POSES). Es el mismo sitio en todos los
    # fotogramas de una pose (la imagen es la misma: si siguiera cada píxel
    # que él se mueve entre ellos, daría saltitos).
    _a, _b = gorra_bordes(*boy_frame(DE_PIE_RECTA["S"]))
    ANCHO_GORRA = _b - _a + 1
    de_pie_juego = {lado: de_pie_en_el_juego(lado) for lado in DE_PIE_RECTA}
    if os.environ.get("POSICIONES"):
        print("de pie (cabeza x, suelas y) en el juego:", de_pie_juego)
        for _g in sorted(herr_anclas):
            _l = _g.split("_")[2]
            _m = herr_modelo[_g]
            print("  %-22s cabeza %+d (chico %d)" % (_g, cabeza_chico_en_el_juego(_m, _l == "N")
                  - cabeza_chico_en_el_juego(DE_PIE_RECTA[_l], _l == "N"), _m))

    def suelas_en_el_juego(c):
        """Fila de las suelas del chico en el juego en el fotograma c, o None."""
        w, h, pix, clut = boy_frame(c)
        z = pies_color(w, h, pix, clut, es_zapato)
        return None if z is None else z[1] - h // 2 + ancla_y[c]

    def herramienta_fijo(c, g):
        lado = g.split("_")[2]
        modelo = herr_modelo[g]
        cabeza0, suelo0 = de_pie_juego[lado]
        cabeza = cabeza0 + (cabeza_chico_en_el_juego(modelo, lado == "N")
                            - cabeza_chico_en_el_juego(DE_PIE_RECTA[lado], lado == "N"))
        bw, bh = boy_size(c)
        gx, gy = herr_anclas[g][:2]
        if len(herr_anclas[g]) > 2:
            # Cargando, con las botas encima de la sombra, como de pie. El
            # chico se ladea al cargar (la gorra, hasta 10 píxeles de lado) sin
            # mover los pies; ella, derecha, seguía su cabeza y se salía entera
            # de su sombra (hasta la 0.5.41).
            cabeza = gx - herr_anclas[g][2]
        # De espaldas golpeando con el hacha y el martillo, el chico se echa
        # hacia delante con el golpe: todo él sube 13 píxeles y luego 6 (573 y
        # 572, 430 y 397) y vuelve a su sitio. Ella sube y baja con él (hasta
        # la 0.5.38 se quedaba quieta). Solo si son 3 píxeles o más: lo de
        # menos no se sigue (daría saltitos).
        sube = 0
        if g.endswith("_N_golpe"):
            a, b = suelas_en_el_juego(c), suelas_en_el_juego(modelo)
            if a is not None and b is not None and abs(a - b) >= HERR_SIGUE_SUELAS:
                sube = a - b
        return gx, gy, cabeza - ancla_x[c] + bw // 2, suelo0 + sube - ancla_y[c] + bh // 2

    def entrada_de(g, W, H, pix):
        """Número de la entrada con ese dibujo (la crea si no está), o None si
        no cabe en el búfer."""
        clave = (g, W, H, pix)
        if clave not in por_clave:
            head = bytearray(head0)
            head[4:6] = struct.pack("<h", W)
            head[6:8] = struct.pack("<h", H)
            tex = bytes(head) + pix
            if len(tex) > MAX_FRAME:
                print(f"aviso: fotograma {g} demasiado grande ({len(tex)} bytes), se omite")
                return None
            pal = paleta_n64(estilizada(g)[3])
            if pal not in pal_id:
                pal_id[pal] = len(paletas)
                paletas.append(pal)
            por_clave[clave] = len(entradas)
            entradas.append((len(tex_blob), len(tex), pal_id[pal]))
            tex_blob.extend(tex + bytes((-len(tex)) % 8))
        return por_clave[clave]

    lienzo_de = {}
    for c in sorted(asignado):
        g = asignado[c]
        bw, bh = boy_size(c)
        if c in cabeza_pieza and asignado.get(cabeza_pieza[c][0]) not in (None, "VACIO"):
            continue  # va después, recortada de su cuerpo
        if isinstance(g, str) and g.startswith(("JINETE_", "BEBE_", "VACIO")):
            # Ya va en el lienzo del chico, con el caballo en su sitio.
            W, H, pix = estilizada(g)[:3]
        else:
            W, H, pix = colocar(c, g)
        lienzo_de[c] = (W, H, pix, estilizada(g)[3])
        if W % 8:
            print(f"aviso: fotograma {g} de {W} de ancho (no múltiplo de 8)")
        if os.environ.get("POSICIONES"):
            _cl = estilizada(g)[3]
            _clr = _cl.index(0) if 0 in _cl else 0
            _pts = [(i % W, i // W) for i in range(W * H) if pix[i] != _clr]
            if _pts:
                posiciones[c] = (str(g), min(p[0] for p in _pts) - W // 2, max(p[0] for p in _pts) - W // 2,
                                 min(p[1] for p in _pts) - H // 2, max(p[1] for p in _pts) - H // 2)
        entrada = entrada_de(g, W, H, pix)
        if entrada is not None:
            mapa[c] = entrada

    # Con el traje de flores: los mismos fotogramas del chico, con otra entrada.
    # El mod la usa en vez de la de mapa mientras lo lleva puesto.
    traje = []
    for c, g in sorted({**TRAJE_FIJOS, **TRAJE}.items()):
        assert mapa[c] != 0xFFFF, c
        entrada = entrada_de(g, *(colocar_baile if c in TRAJE else colocar_traje)(c, g))
        assert entrada is not None, c
        traje.append((c, entrada))
    # Y echando pétalos en el desfile.
    petalos = [(c, entrada_de(g, *colocar_baile(c, g))) for c, g in sorted(PETALOS.items())]
    assert all(mapa[c] != 0xFFFF and e is not None for c, e in petalos), petalos

    # Las piezas de cabeza: su cabeza recortada del lienzo de su cuerpo en
    # ese fotograma (ver CABEZAS_CHICO), con la misma paleta que el cuerpo:
    # el mod copia la paleta de cada pieza suya al mismo sitio del búfer y
    # todas se dibujan con la última que se copió.
    for c, (cuerpo, dx, dy) in sorted(cabeza_pieza.items()):
        if c in lienzo_de:
            continue
        W, H, pix, clut = vistas_herramientas.pieza_cabeza(lienzo_de[cuerpo], dx, dy)
        if W % 8:
            print(f"aviso: cabeza {c} de {W} de ancho (no múltiplo de 8)")
        if os.environ.get("POSICIONES"):
            _pts = [(i % W, i // W) for i in range(W * H) if clut[pix[i]] != 0]
            posiciones[c] = ("CABEZA_%d" % cuerpo, min(p[0] for p in _pts) - W // 2, max(p[0] for p in _pts) - W // 2,
                             min(p[1] for p in _pts) - H // 2, max(p[1] for p in _pts) - H // 2)
        head = bytearray(head0)
        head[4:6] = struct.pack("<h", W)
        head[6:8] = struct.pack("<h", H)
        tex = bytes(head) + pix
        pal = paleta_n64(clut)
        assert pal == paleta_n64(estilizada(asignado[cuerpo])[3]) and pal in pal_id, (c, cuerpo)
        mapa[c] = len(entradas)
        entradas.append((len(tex_blob), len(tex), pal_id[pal]))
        tex_blob += tex + bytes((-len(tex)) % 8)

    # Ciclos con ritmo propio: poses sin lienzo (el mod las coloca en cada
    # fotograma del chico) y, por fotograma del chico, dónde van la cabeza y los
    # pies respecto al centro de su lienzo.
    def img_de(p):
        if isinstance(p, tuple):
            return inclinar(img_de(p[1]), p[2])
        return estilizada(p)

    # Andando y corriendo rectas (S y N), los pasos (S_a1… N_b2) se colocan
    # por la cabeza: donde en la pose de en medio del ciclo (de pie, los pies
    # juntos), bajada lo que baja la gorra del chico en ese fotograma de andar
    # respecto al de en medio (17 y 80 de frente, 37 y 39 de espaldas: un
    # píxel en la zancada; los demás, nada). Los pies quedan debajo como
    # estén. Colocados por los pies (la fila de abajo y el centro de las
    # botas), en cada paso subía un píxel (el pie de delante baja uno) y la
    # cabeza se iba hasta 3 píxeles de lado; la del chico no se mueve de lado.
    def gorra_arriba(c):
        w, h, pix, clut = boy_frame(c)
        ys = [i // w for i in range(w * h) if pix[i] < len(clut) and clut[pix[i]] != 0
              and es_gorra(_rgb8(clut[pix[i]] & 0x7FFF))]
        return min(ys) - h // 2 + ancla_y[c]

    baja_paso = {}
    # Corriendo (agachada), lo mismo respecto a él de pie: la cabeza baja lo
    # que baja su gorra en cada fotograma de correr.
    for anim, lado in ((5, "S"), (9, "N"), (10, "S"), (14, "N"), (40, "S"), (44, "N"), (45, "S"), (49, "N")):
        lista = RITMOS[anim][0]
        fr = [f["parts"][0][0] for f in anims["anims"][anim]["frames"]]
        medio = (DE_PIE_RECTA_LLEVA if anim >= 40 else DE_PIE_RECTA)[lado]
        for p, c in zip(lista, fr):
            b = gorra_arriba(c) - gorra_arriba(medio)
            assert baja_paso.setdefault(p[1], b) == b, (anim, p, c)
    if os.environ.get("POSICIONES"):
        print("baja la cabeza (como la gorra del chico):", sorted(baja_paso.items()))
    # Corriendo de frente, la cabeza va donde la gorra de él (CABEZA_CORRER).
    for nombre, b in baja_paso.items():
        if nombre.startswith("S_") and cabeza_correr(nombre) is not None:
            assert cabeza_correr(nombre) == b, (nombre, b, cabeza_correr(nombre))

    def por_la_cabeza(p, base, baja):
        """(gx, gy) de la pose p con su cabeza donde la de la pose base,
        baja píxeles más abajo."""
        def medidas(q):
            gw, gh, gpix, gclut = img_de(q)
            op = lambda i: gpix[i] < len(gclut) and gclut[gpix[i]] != 0
            cp = vistas_herramientas.capa(img_de(q))
            return (botas_x(gw, gh, op), pies(gw, gh, op)[1],
                    vistas_herramientas.centro_pelo(cp), min(y for _, y in cp))
        bx, by, bhx, bhy = medidas(base)
        _, _, hx, hy = medidas(p)
        return hx - bhx + bx, hy - bhy + by - baja

    poses, pose_id = [], {}
    pose_blob = bytearray()
    ciclo_anim, ciclo_poses, ciclo_ritmo, ciclo_pies = [], [], [], []
    ref_x = [0] * nboy
    ref_y = [0] * nboy
    ref_h = [0] * nboy
    def bote_como_el_chico(anim, lista, quieto, quieta):
        """{pose: píxeles que baja (negativo, sube)} en un ciclo de andar o
        correr en diagonal o de lado. quieto: el ciclo de estar de pie con el
        que se compara, y quieta, su pose; None, con la media de este (ver
        DE_PIE_DIAG)."""
        frames = anims["anims"][anim]["frames"]

        def arriba_chico(f):
            c, _, ay = f["parts"][0][:3]
            bw, bh = boy_size(c)
            bo = boy_opaco(c)  # su transparente no es el 0 (ver boy_opaco)
            return min(i // bw for i in range(bw * bh) if bo[i]) - bh // 2 + ay

        def arriba_ella(p, suelo):
            gw, gh, gpix, gclut = img_de(p)
            op = lambda i: gpix[i] < len(gclut) and gclut[gpix[i]] != 0
            _, gy = pies(gw, gh, op)
            return suelo - gy + min(i // gw for i in range(gw * gh) if op(i))

        suelo = suelo_ciclo(anim)
        if quieto is None:
            cabeza0 = sum(arriba_ella(q, suelo) for q in lista) / len(lista)
            gorra0 = sum(arriba_chico(f) for f in frames) / len(frames)
        else:
            cabeza0 = arriba_ella(quieta, suelo_ciclo(quieto))
            gorra0 = arriba_chico(anims["anims"][quieto]["frames"][0])
        out = {}
        for p in dict.fromkeys(lista):
            objetivo = [cabeza0 + arriba_chico(frames[i]) - gorra0 for i, q in enumerate(lista) if q == p]
            antes = arriba_ella(p, suelo)
            hunde = HUNDE_MAX_CORRER if anim in CORRER_DIAG else HUNDE_MAX
            d = max(-FLOTA_MAX, min(hunde, round(sum(objetivo) / len(objetivo) - antes)))
            out[p] = d
            if os.environ.get("POSICIONES"):
                print(f"  bote ciclo {anim} pose {p}: cabeza {antes} -> {antes + d} "
                      f"(como el chico: {sum(objetivo) / len(objetivo):.1f}), pies {-d:+d}")
        return out

    def pose_nueva(clave, img, gx, gy, recorta=False):
        """Añade una pose (sin lienzo) con su punto de apoyo en (gx, gy).
        recorta: sin los bordes vacíos."""
        gw, gh, gpix, gclut = img
        if recorta:
            ve = [i for i in range(gw * gh) if gpix[i] < len(gclut) and gclut[gpix[i]] != 0]
            x0, x1, y0, y1 = min(i % gw for i in ve), max(i % gw for i in ve), ve[0] // gw, ve[-1] // gw
            gpix = b"".join(bytes(gpix[y * gw + x0:y * gw + x1 + 1]) for y in range(y0, y1 + 1))
            gw, gh, gx, gy = x1 - x0 + 1, y1 - y0 + 1, gx - x0, gy - y0
        pal = paleta_n64(gclut)
        if pal not in pal_id:
            pal_id[pal] = len(paletas)
            paletas.append(pal)
        clear = gclut.index(0) if 0 in gclut else 0
        pose_id[clave] = len(poses)
        poses.append((len(pose_blob), gw, gh, gx, gy, pal_id[pal], clear))
        pose_blob.extend(gpix + bytes((-len(gpix)) % 8))

    def opaco_de(p):
        gw, gh, gpix, gclut = img_de(p)
        return lambda i: gpix[i] < len(gclut) and gclut[gpix[i]] != 0

    def apoyo_x(p):
        """Columna de la pose que va encima de la sombra: el punto medio entre
        sus pies. Con el traje, en diagonal, la falda se los tapa: la de su
        dibujo de pie, con cada uno donde lo pone BTN (TRAJE_ESQUINA)."""
        g = p[1]
        if g not in TRAJE_ESQUINA:
            return botas_x(*img_de(p)[:2], opaco_de(p))
        pie = TRAJE_DE_PIE[ANIM_DIAGONAL[isinstance(g, str) or g in BAILE_ESPALDAS]]
        return botas_x(*estilizada(pie)[:2], opaco_de(pie)) - TRAJE_ESQUINA[g][0]

    def poses_del_ciclo(anim, lista, ajuste, con_traje=""):
        """Los números de las poses de un ciclo (las crea si no están). En
        horizontal, el punto medio entre sus pies va encima de la sombra (donde
        los pies del chico); en vertical, la fila de abajo al suelo, bajada lo
        que diga ajuste (en diagonal y de lado, el bote de la cabeza del chico:
        ver DE_PIE_DIAG). con_traje: "T" en los del traje de flores."""
        ids = []
        for p in lista:
            clave = (p, "baja", ajuste[p]) if ajuste.get(p) else p
            if clave not in pose_id:
                gw, gh, gpix, gclut = img_de(p)
                _, gy = pies(gw, gh, opaco_de(p))
                gy -= ajuste.get(p, 0)
                gx = apoyo_x(p)
                # El paso, sin la T del traje: se mueve igual que con su ropa.
                paso = p[1][len(con_traje):] if isinstance(p[1], str) else None
                if paso in baja_paso and paso not in RECTAS_SIN_INCLINAR:
                    baja = baja_paso[paso]
                    lado = paso[0]
                    if cabeza_correr(paso) is not None:
                        # Respecto a ella de pie en el suelo de estar de pie
                        # (el del ciclo de correr es el de los pies del chico
                        # corriendo, de 1 a 2 píxeles más arriba o abajo).
                        baja = cabeza_correr(paso) + suelo_ciclo(ANIM_DE_PIE[lado]) - suelo_ciclo(anim)
                    gx, gy = por_la_cabeza(p, (p[0], con_traje + lado, p[2]), baja)
                    if os.environ.get("POSICIONES"):
                        print(f"  paso {p[1]:5s} por la cabeza: baja {baja} (ciclo {anim}, suelo {suelo_ciclo(anim)})")
                pose_nueva(clave, (gw, gh, gpix, gclut), gx, gy, recorta=bool(con_traje))
            ids.append(pose_id[clave])
        return ids

    for anim, (lista, ritmo) in sorted(RITMOS.items()):
        ajuste = {}
        if anim in DE_PIE_DIAG:
            quieto = DE_PIE_DIAG[anim]
            ajuste = bote_como_el_chico(anim, lista, quieto, None if quieto is None else RITMOS[quieto][0][0])
        ciclo_anim.append(anim)
        ciclo_poses += poses_del_ciclo(anim, lista, ajuste)
        ciclo_ritmo.append(ritmo)
        # Una sola posición para todo el ciclo (la mediana de los fotogramas
        # del chico, corregida con el ancla de cada uno): si siguiera cada
        # fotograma, ella temblaría con los pequeños saltos de él.
        medidas = []
        for f in anims["anims"][anim]["frames"]:
            for part in f["parts"]:
                c = part[0]
                if c < nboy:
                    bw, bh = boy_size(c)
                    bp = boy_pix(c)
                    _, by = pies(bw, bh, lambda i: bp[i] != 0)
                    bx = botas_x(bw, bh, lambda i: bp[i] != 0)
                    # Respecto a la entidad, el juego pone el centro del lienzo
                    # en (ancla x, -ancla y) con el eje y hacia arriba: el
                    # suelo queda pies + ancla y por debajo del centro. (Con
                    # el signo al revés, en los fotogramas con otra ancla,
                    # como el 56 y el 59 al correr hacia atrás, ella daba un
                    # saltito de 4 píxeles en vez de quedarse en el suelo.)
                    medidas.append((c, part[1], part[2], bx - bw // 2 + part[1], by - bh // 2 + part[2], bh))
        # La fila de los pies es del ciclo; cada fotograma solo aporta su ancla.
        my = 0
        if medidas:
            assert sorted(m[4] for m in medidas)[len(medidas) // 2] == suelo_ciclo(anim), anim
            # En horizontal, sus pies justo encima de la sombra (la posición
            # de la entidad). El chico va hasta 4 píxeles por delante (el ancla
            # de las diagonales) porque se inclina mucho; ella va casi recta y
            # con ese desfase parecía correr por delante de su sombra.
            mx = 0
            my = sorted(m[4] for m in medidas)[len(medidas) // 2]
            for c, ax, ay, _, _, bh in medidas:
                if ref_h[c] == 0:
                    ref_x[c], ref_y[c], ref_h[c] = mx - ax, -ay, (bh + 1) // 2
                assert (ref_x[c], ref_y[c]) == (mx - ax, -ay), (anim, c)
        ciclo_pies.append(my)

    # Los mismos ciclos con el traje de flores (TRAJE_RITMOS), sin inclinar: en
    # BTN tampoco se echa hacia delante al andar con él.
    ciclo_traje = []
    for anim in ciclo_anim:
        lista = [("inclina", g, 0) for g in TRAJE_RITMOS[anim]]
        ajuste = {}
        andando = TRAJE_COMO_ANDANDO.get(anim, anim)
        if andando in TRAJE_DE_PIE_DIAG:
            quieto = TRAJE_DE_PIE_DIAG[andando]
            ajuste = bote_como_el_chico(andando, [("inclina", g, 0) for g in TRAJE_RITMOS[andando]], quieto,
                                        ("inclina", TRAJE_RITMOS[quieto][0], 0))
        ciclo_traje += poses_del_ciclo(anim, lista, ajuste, "T")
    assert len(poses) <= 255, len(poses)

    # Lienzo fijo para todas las poses compuestas (de pie, andando y
    # corriendo): el que cabe en todas con cualquier fotograma de su ciclo.
    # RT64 interpola entre fotogramas el recorte de la textura de cada sprite
    # (el parche de sprites.c del port deja la interpolación de "tile"); si el
    # lienzo cambia de tamaño de una pose a otra (o pasa de uno a dos trozos),
    # a más de 30 fps se ven fotogramas intermedios con el recorte a medias.
    medio_w = medio_h = 1
    for c, anim in enumerate(ciclo_anim):
        ids = {q for l in (ciclo_poses, ciclo_traje) for q in l[c * POSES_CICLO:(c + 1) * POSES_CICLO]}
        for f in anims["anims"][anim]["frames"]:
            for part in f["parts"]:
                b = part[0]
                if b >= nboy or ref_h[b] == 0:
                    continue
                for p in ids:
                    _, gw, gh, gx, gy, _, _ = poses[p]
                    left0, top0 = ref_x[b] - gx, ciclo_pies[c] + ref_y[b] - gy
                    medio_w = max(medio_w, -left0, left0 + gw)
                    medio_h = max(medio_h, -top0, top0 + gh, ref_h[b])
    ciclo_w, ciclo_h = (2 * medio_w + 7) & ~7, 2 * medio_h
    assert 8 + ciclo_w * ciclo_h <= BUFFER_SIZE - PALETTE_SLOT, (ciclo_w, ciclo_h)
    print(f"lienzo fijo de los ciclos: {ciclo_w}x{ciclo_h}")
    assert (ciclo_w, ciclo_h) == BAILE_LIENZO, "BAILE_LIENZO tiene que ser el lienzo de los ciclos"

    # Cada fotograma, con todas sus piezas, tiene que caber en el búfer del
    # jugador antes de la paleta: el juego pone las texturas una detrás de
    # otra y, por cada pieza nuestra, getTextureLength del mod da lo que
    # ocupe más, la suya o la del chico (alineado a 8). Si la nuestra no
    # cabe, el mod deja la del chico.
    _de_ciclo = set(ciclo_anim)
    _peor = (0, None)
    for _an, _anim in enumerate(anims["anims"]):
        for _i, _f in enumerate(_anim["frames"]):
            _total = 0
            for _n, _p in enumerate(_f["parts"]):
                _c = _p[0]
                _suyo = 0
                if _n == 0 and _an in _de_ciclo:
                    _suyo = 8 + ciclo_w * ciclo_h
                elif _c < nboy and mapa[_c] != 0xFFFF:
                    _suyo = max([entradas[mapa[_c]][1]] + [entradas[_e][1] for _t, _e in traje + petalos if _t == _c])
                _total += max((_suyo + 7) & ~7, boy_length(_c) if _c < nboy else 0)
            if _total > BUFFER_SIZE - PALETTE_SLOT:
                print(f"aviso: el fotograma {_i} de la animación {_an} no cabe en el búfer ({_total} bytes)")
            _peor = max(_peor, (_total, (_an, _i)))
    print(f"lo más que ocupa un fotograma en el búfer: {_peor[0]} bytes (animación y fotograma {_peor[1]}),"
          f" de {BUFFER_SIZE - PALETTE_SLOT}")

    def arr(tipo, name, vals, per=16, fmt="0x{:02X}"):
        lines = [", ".join(fmt.format(v) for v in vals[i:i + per]) for i in range(0, len(vals), per)]
        return f"static {tipo} {name}[{len(vals)}] __attribute__((aligned(8))) = {{\n    " + ",\n    ".join(lines) + "\n};\n"

    txt = (
        "// Generado por herramientas/generar_granjera.py. No editar a mano.\n"
        f"// {len(asignado)} fotogramas del chico sustituidos con {len(entradas)} fotogramas de la granjera.\n\n"
        f"#define GRANJERA_PLAYER_TEXTURE_ROM 0x{info.addr_base:X}\n"
        f"#define GRANJERA_BOY_FRAMES {nboy}\n"
        f"#define GRANJERA_NONE 0xFFFF\n"
        f"#define GRANJERA_PALETTE_SIZE {len(paletas[0])}\n"
        f"#define GRANJERA_PALETTE_SLOT 0x{BUFFER_SIZE - PALETTE_SLOT:X}\n\n"
        + arr("u16", "granjera_map", mapa, 16, "0x{:04X}") + "\n"
        + arr("u32", "granjera_tex_offset", [e[0] for e in entradas], 8, "0x{:X}") + "\n"
        + arr("u32", "granjera_tex_size", [e[1] for e in entradas], 8, "0x{:X}") + "\n"
        + arr("u16", "granjera_tex_palette", [e[2] for e in entradas], 16, "{}") + "\n"
        + arr("u8", "granjera_tex", list(tex_blob)) + "\n"
        + arr("u8", "granjera_palettes", list(b"".join(paletas))) + "\n"
        + "// Con el traje de flores: fotograma del chico y su entrada (en vez de la de granjera_map).\n"
        + f"#define GRANJERA_TRAJE_FRAMES {len(traje)}\n"
        + arr("u16", "granjera_traje_boy", [c for c, _ in traje], 16, "{}") + "\n"
        + arr("u16", "granjera_traje_entry", [e for _, e in traje], 16, "{}") + "\n"
        + "// Echando flores en el desfile de la Fiesta de las Flores, igual.\n"
        + f"#define GRANJERA_PETALOS_FRAMES {len(petalos)}\n"
        + arr("u16", "granjera_petalos_boy", [c for c, _ in petalos], 16, "{}") + "\n"
        + arr("u16", "granjera_petalos_entry", [e for _, e in petalos], 16, "{}") + "\n"
        + f"#define GRANJERA_CYCLES {len(ciclo_anim)}\n#define GRANJERA_CYCLE_POSES {POSES_CICLO}\n#define GRANJERA_POSES {len(poses)}\n"
        + f"#define GRANJERA_CYCLE_W {ciclo_w}\n#define GRANJERA_CYCLE_H {ciclo_h}\n\n"
        + arr("u16", "granjera_cycle_anim", ciclo_anim, 16, "{}") + "\n"
        + arr("u8", "granjera_cycle_pose", ciclo_poses, 16, "{}") + "\n"
        + "// Las de cada ciclo con el traje de flores.\n"
        + arr("u8", "granjera_cycle_traje", ciclo_traje, 16, "{}") + "\n"
        + arr("s8", "granjera_cycle_foot", ciclo_pies, 16, "{}") + "\n"
        + arr("s8", "granjera_ref_x", ref_x, 16, "{}") + "\n"
        + arr("s8", "granjera_ref_y", ref_y, 16, "{}") + "\n"
        + arr("u8", "granjera_ref_h", ref_h, 16, "{}") + "\n"
        + arr("u32", "granjera_pose_offset", [p[0] for p in poses], 8, "0x{:X}") + "\n"
        + arr("u8", "granjera_pose_w", [p[1] for p in poses], 16, "{}") + "\n"
        + arr("u8", "granjera_pose_h", [p[2] for p in poses], 16, "{}") + "\n"
        + arr("u8", "granjera_pose_x", [p[3] for p in poses], 16, "{}") + "\n"
        + arr("u8", "granjera_pose_y", [p[4] for p in poses], 16, "{}") + "\n"
        + arr("u16", "granjera_pose_palette", [p[5] for p in poses], 16, "{}") + "\n"
        + arr("u8", "granjera_pose_clear", [p[6] for p in poses], 16, "{}") + "\n"
        + arr("u8", "granjera_pose_pix", list(pose_blob)) + "\n"
        + f"#define GRANJERA_RECOLORS {len(recolor_de)}\n\n"
        + arr("u32", "granjera_recolor_offset",
              [sum(len(p) for p in recolor_de[:i]) for i in range(len(recolor_de))], 8, "{}") + "\n"
        + arr("u32", "granjera_recolor_size", [len(p) for p in recolor_de], 8, "{}") + "\n"
        + arr("u16", "granjera_recolor_probe", recolor_prueba, 8, "{}") + "\n"
        + arr("u8", "granjera_recolor_from", list(b"".join(recolor_de))) + "\n"
        + arr("u8", "granjera_recolor_to", list(b"".join(recolor_a)))
    )
    out.write_text(txt)
    if os.environ.get("POSICIONES"):
        Path(os.environ["POSICIONES"]).write_text(json.dumps(
            {"fotogramas": posiciones, "ciclos": dict(zip(map(str, ciclo_anim), ciclo_pies))}, indent=0))
    print(f"{out}: {len(asignado)} fotogramas del chico, {len(entradas)} entradas, "
          f"{len(tex_blob)} bytes de textura, {len(paletas)} paletas, "
          f"{len(ciclo_anim)} ciclos con {len(poses)} poses")


if __name__ == "__main__":
    main()
