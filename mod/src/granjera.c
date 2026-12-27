// Granjera: pone a la protagonista de Back to Nature en lugar del chico.
//
// Al empezar una partida se elige chico o chica (eleccion.c); con el chico,
// nada de este archivo cambia el juego (granjera_es_chica a 0).
//
// granjera_data.h (herramientas/generar_granjera.py) dice, para cada
// fotograma del chico, qué fotograma de la granjera va en su lugar.
//
// Cómo pide el juego cada trozo de sprite (setBitmapFromSpriteObject):
//   1. setSpriteDMAInfo: trae el fotograma de la ROM al búfer de texturas,
//      solo cuando cambia;
//   2. getTextureLength: tamaño del trozo, en cada frame dibujado; el juego
//      lo usa también para colocar el trozo siguiente;
//   3. getPalettePtrType2: paleta, en cada frame dibujado.
// El mod sirve su fotograma en (1), reserva su tamaño en (2) y devuelve su
// paleta en (3).
//
// La paleta tiene que estar en la memoria del juego (desde la del mod el
// chip gráfico no la ve): se copia al final del búfer de texturas en el que
// va el fotograma. Hay dos búferes y el juego dibuja uno mientras rellena el
// otro, así que cada uno lleva la paleta de su propio fotograma.

#include "modding.h"
#include "recomputils.h"
#include "recompconfig.h"

#include "system/globalSprites.h"
#include "system/message.h"
#include "system/entity.h"
#include "system/graphic.h"
#include "system/mapController.h"
#include "assetIndices/entities.h"
#include "assetIndices/cutscenes.h"
#include "buffers/buffers.h"
#include "game/cutscenes.h"
#include "mainproc.h"

#include "granjera.h"
#include "granjera_data.h"
#include "textos_granjera.h"

extern void setSpriteAssetDescriptors(u8* romAddr, u8* vaddr, u32 length);

// Sprite del jugador entre getTextureLength y getPalettePtrType2 de un trozo
// sustituido, o -1.
static int granjera_palette_sprite = -1;

static u32 granjera_boy_length(u16 index, u32* spritesheetIndex) {
    u16 next = index + 1;

    // Fotogramas repetidos con otra paleta comparten dirección.
    while (spritesheetIndex[next] == spritesheetIndex[index]) {
        next++;
    }
    return spritesheetIndex[next] - spritesheetIndex[index];
}

// Sprite global del jugador que usa esta tabla de fotogramas, o -1.
// La tabla vive en un búfer que otros sprites también usan (el perro del
// título, por ejemplo), así que hay que mirar de qué ROM sale la textura.
// Si en la partida se eligió al chico, ninguno (el mod no cambia nada); en la
// pantalla de elegir, ella sí y el chico de su recuadro no (eleccion.c).
static int granjera_player_sprite(u32* spritesheetIndex) {
    int i;

    if (!granjera_es_chica && !eleccion_activa) {
        return -1;
    }
    for (i = 0; i < MAX_SPRITES; i++) {
        if (i == eleccion_sprite_chico) {
            continue;
        }
        if ((globalSprites[i].stateFlags & SPRITE_ACTIVE) &&
            globalSprites[i].spritesheetIndexPtr == spritesheetIndex &&
            (u32)globalSprites[i].romTexturePtr == GRANJERA_PLAYER_TEXTURE_ROM) {
            return i;
        }
    }
    return -1;
}

// --- El traje de flores ----------------------------------------------------
//
// En la Fiesta de las Flores, el de la Diosa: el suyo de Back to Nature. Como las
// chicas del juego, solo lo lleva si es la Diosa de este año (diosa.c), desde que
// la pantalla se pone negra antes del desfile y hasta el final de la fiesta. Si no
// le toca, va toda la fiesta con su ropa de siempre, también al bailar: los mismos
// pasos que en la Fiesta de la Cosecha.
//
// La escena guarda sus avisos al principio de su búfer. Estos dos no los usa el
// juego: los encienden nuestros trozos de escena (herramientas/diosa_escena.py).
// El primero, con la pantalla negra, el año en que la Diosa es ella; el otro, el
// año en que echa flores con las chicas, mientras dura el gesto.
#define GRANJERA_FIESTA_AVISOS (*(volatile u32*)CUTSCENE_BYTECODE_BUFFER_2)
#define GRANJERA_FIESTA_DIOSA 0x10
#define GRANJERA_FIESTA_PETALOS 0x20

static int granjera_fiesta_aviso(u32 aviso) {
    return (gCutsceneFlags & CUTSCENE_ACTIVE) && gCutsceneIndex == CUTSCENE_FLOWER_FESTIVAL &&
           (GRANJERA_FIESTA_AVISOS & aviso);
}

// ¿Va con el traje?
static int granjera_con_traje(void) {
    return granjera_fiesta_aviso(GRANJERA_FIESTA_DIOSA);
}

// ¿Está echando flores en el desfile? El chico no tiene ese gesto: la escena le
// pone otras posturas, y aquí van en su lugar los dibujos de ella.
static int granjera_echa_petalos(void) {
    return granjera_fiesta_aviso(GRANJERA_FIESTA_PETALOS);
}

// Entrada de la granjera para este fotograma, o GRANJERA_NONE.
static u16 granjera_entry(u16 index, u32* spritesheetIndex) {
    int i;

    if (index >= GRANJERA_BOY_FRAMES || granjera_player_sprite(spritesheetIndex) < 0) {
        return GRANJERA_NONE;
    }
    if (granjera_con_traje()) {
        for (i = 0; i < GRANJERA_TRAJE_FRAMES; i++) {
            if (granjera_traje_boy[i] == index) {
                return granjera_traje_entry[i];
            }
        }
    } else if (granjera_echa_petalos()) {
        for (i = 0; i < GRANJERA_PETALOS_FRAMES; i++) {
            if (granjera_petalos_boy[i] == index) {
                return granjera_petalos_entry[i];
            }
        }
    }
    return granjera_map[index];
}

// Inicio del búfer de texturas del jugador que contiene timg, o NULL.
static u8* granjera_buffer_of(u8* timg, u32* spritesheetIndex) {
    int sprite = granjera_player_sprite(spritesheetIndex);
    int b;

    if (sprite < 0) {
        return NULL;
    }
    for (b = 0; b < 2; b++) {
        u8* base = globalSprites[sprite].texturePtr[b];
        if (timg >= base && timg < base + GRANJERA_PALETTE_SLOT) {
            return base;
        }
    }
    return NULL;
}

static void granjera_copy(u8* dst, const u8* src, u32 size) {
    u32 i;
    for (i = 0; i < size; i++) {
        dst[i] = src[i];
    }
}

// --- De pie, andando y corriendo -------------------------------------------
//
// Mientras el chico reproduce una animación de estar de pie, andar o correr,
// el mod compone en el búfer de texturas la pose de ella que va con el
// fotograma de esa animación que el juego está dibujando (así da los pasos
// al ritmo de él), colocada para que su cabeza y sus pies queden donde los
// del chico en ese fotograma.
//
// El lienzo es siempre del mismo tamaño (GRANJERA_CYCLE_W x _H): a más de
// 30 fps RT64 interpola el recorte de la textura entre un fotograma y el
// siguiente, y con un lienzo distinto en cada pose se veían fotogramas
// intermedios con el recorte a medias (parpadeo al cambiar de pose).

// Lo que hay escrito en cada búfer del jugador: pose << 16 | fotograma del
// chico, o GRANJERA_WRITTEN_NONE si lo último que llegó fue otra cosa.
#define GRANJERA_WRITTEN_NONE 0xFFFFFFFF
static u32 granjera_written[2] = { GRANJERA_WRITTEN_NONE, GRANJERA_WRITTEN_NONE };
static u32 granjera_written_size[2];

void granjera_olvidar_poses(void) {
    granjera_written[0] = GRANJERA_WRITTEN_NONE;
    granjera_written[1] = GRANJERA_WRITTEN_NONE;
}

// Ciclo que corresponde a la animación que reproduce el jugador, o -1.
static int granjera_cycle_of(int sprite) {
    u32* table = globalSprites[sprite].animationIndexPtr;
    u8* data = (u8*)globalSprites[sprite].animationDataPtr;
    int c;

    for (c = 0; c < GRANJERA_CYCLES; c++) {
        if ((u8*)table + table[granjera_cycle_anim[c]] == data) {
            return c;
        }
    }
    return -1;
}

// Compone la pose en el búfer como un fotograma del chico: cabecera, ancho y
// alto, y los índices de color, con la cabeza y los pies en su sitio.
static u32 granjera_compose(u8* dst, u16 pose, u16 boy, int cycle) {
    const u8* src = granjera_pose_pix + granjera_pose_offset[pose];
    int gw = granjera_pose_w[pose];
    int gh = granjera_pose_h[pose];
    int left0 = granjera_ref_x[boy] - granjera_pose_x[pose];
    int top0 = granjera_cycle_foot[cycle] + granjera_ref_y[boy] - granjera_pose_y[pose];
    int w = GRANJERA_CYCLE_W;
    int h = GRANJERA_CYCLE_H;
    int left = w / 2 + left0;
    int top = h / 2 + top0;
    int x, y;
    u8 clear = granjera_pose_clear[pose];
    u8* pix;

    // Cabecera: la de cualquier fotograma de la granjera, con su tamaño.
    granjera_copy(dst, granjera_tex, 8);
    dst[4] = w & 0xFF;
    dst[5] = (w >> 8) & 0xFF;
    dst[6] = h & 0xFF;
    dst[7] = (h >> 8) & 0xFF;
    pix = dst + 8;
    for (y = 0; y < h; y++) {
        for (x = 0; x < w; x++) {
            int sx = x - left;
            int sy = y - top;
            pix[y * w + x] = (sx >= 0 && sx < gw && sy >= 0 && sy < gh) ? src[sy * gw + sx] : clear;
        }
    }
    return 8 + w * h;
}

// Pose que toca si el jugador está en una animación de pie, andando o
// corriendo, o -1 (y en *cycle_out, su ciclo): la del fotograma de la
// animación del chico que el juego está dibujando (updateSprites dibuja el
// fotograma actual antes de avanzar al siguiente).
static int granjera_pose_now(int sprite, u16 boy, int* cycle_out) {
    const u8* poses;
    int cycle;

    if (boy >= GRANJERA_BOY_FRAMES || granjera_ref_h[boy] == 0) {
        return -1;
    }
    cycle = granjera_cycle_of(sprite);
    if (cycle < 0) {
        return -1;
    }
    *cycle_out = cycle;
    poses = granjera_con_traje() ? granjera_cycle_traje : granjera_cycle_pose;
    return poses[cycle * GRANJERA_CYCLE_POSES +
                 globalSprites[sprite].currentAnimationFrame % GRANJERA_CYCLE_POSES];
}

// Si el jugador está de pie, andando o corriendo, deja en el búfer que se
// dibuja la pose que toca y devuelve su tamaño; si no, 0.
static u32 granjera_cycle_frame(int sprite, u16 boy) {
    int buf = gGraphicsBufferIndex;
    int cycle = -1;
    int pose;
    u32 key, size;
    u8* base;

    pose = granjera_pose_now(sprite, boy, &cycle);
    if (pose < 0) {
        return 0;
    }
    key = ((u32)cycle << 24) | ((u32)pose << 16) | boy;
    base = globalSprites[sprite].texturePtr[buf];
    if (granjera_written[buf] != key) {
        size = granjera_compose(base, pose, boy, cycle);
        if (size == 0) {
            return 0;
        }
        granjera_copy(base + GRANJERA_PALETTE_SLOT,
                      granjera_palettes + granjera_pose_palette[pose] * GRANJERA_PALETTE_SIZE,
                      GRANJERA_PALETTE_SIZE);
        granjera_written[buf] = key;
        granjera_written_size[buf] = size;
    }
    return granjera_written_size[buf];
}

// Original en src/system/sprite.c de la decomp.
RECOMP_PATCH u8* setSpriteDMAInfo(u16 index, u32* spritesheetIndex, u8* timg, u8* romAddr) {
    u16 entry;
    u8* buffer;
    int sprite;

    // Lo que llegue por aquí al búfer del jugador pisa la pose compuesta.
    if ((u32)romAddr == GRANJERA_PLAYER_TEXTURE_ROM) {
        sprite = granjera_player_sprite(spritesheetIndex);
        if (sprite >= 0) {
            granjera_written[timg >= globalSprites[sprite].texturePtr[1] &&
                             timg < globalSprites[sprite].texturePtr[1] + GRANJERA_PALETTE_SLOT] = GRANJERA_WRITTEN_NONE;
        }
    }

    entry = (u32)romAddr == GRANJERA_PLAYER_TEXTURE_ROM ? granjera_entry(index, spritesheetIndex) : GRANJERA_NONE;
    if (entry != GRANJERA_NONE) {
        buffer = granjera_buffer_of(timg, spritesheetIndex);

        // Andando o corriendo, aquí también va la pose compuesta: la imagen
        // fija de este fotograma pone los pies donde el chico, que bota al
        // andar, y si el juego la llegaba a dibujar ella daba un saltito.
        sprite = granjera_player_sprite(spritesheetIndex);
        if (buffer != NULL && timg == buffer && sprite >= 0) {
            int cycle = -1;
            int pose = granjera_pose_now(sprite, index, &cycle);
            int b = buffer == globalSprites[sprite].texturePtr[1];
            u32 size = pose >= 0 ? granjera_compose(buffer, pose, index, cycle) : 0;
            if (size != 0) {
                granjera_copy(buffer + GRANJERA_PALETTE_SLOT,
                              granjera_palettes + granjera_pose_palette[pose] * GRANJERA_PALETTE_SIZE,
                              GRANJERA_PALETTE_SIZE);
                granjera_written[b] = ((u32)cycle << 24) | ((u32)pose << 16) | index;
                granjera_written_size[b] = size;
                return timg;
            }
        }

        if (buffer != NULL && timg + granjera_tex_size[entry] <= buffer + GRANJERA_PALETTE_SLOT) {
            granjera_copy(timg, granjera_tex + granjera_tex_offset[entry], granjera_tex_size[entry]);
            granjera_copy(buffer + GRANJERA_PALETTE_SLOT,
                          granjera_palettes + granjera_tex_palette[entry] * GRANJERA_PALETTE_SIZE,
                          GRANJERA_PALETTE_SIZE);
            return timg;
        }
    }

    setSpriteAssetDescriptors(romAddr + spritesheetIndex[index], timg, granjera_boy_length(index, spritesheetIndex));
    return timg;
}

// Original en src/system/sprite.c de la decomp.
RECOMP_PATCH u32 getTextureLength(u16 spriteIndex, u32 spritesheetIndex[]) {
    u32 length = granjera_boy_length(spriteIndex, spritesheetIndex);
    u16 entry = granjera_entry(spriteIndex, spritesheetIndex);
    u32 ours;

    granjera_palette_sprite = entry != GRANJERA_NONE ? granjera_player_sprite(spritesheetIndex) : -1;
    if (granjera_palette_sprite >= 0) {
        // Andando o corriendo: la pose del reloj del mod, ya en el búfer.
        ours = granjera_cycle_frame(granjera_palette_sprite, spriteIndex);
        if (ours != 0) {
            ours = (ours + 7) & ~7;
            return ours > length ? ours : length;
        }
        // El trozo siguiente va detrás del nuestro, que puede ser más grande.
        ours = (granjera_tex_size[entry] + 7) & ~7;
        if (ours > length) {
            length = ours;
        }
    }
    return length;
}

// --- La regadera morada ----------------------------------------------------
//
// La regadera de ella es la de Back to Nature, morada. El juego tiene dos
// paletas que solo usa la regadera verde del chico: la del icono del menú de
// pausa y de la caja de herramientas (sprite de herramientas) y la de la
// regadera suelta que sale al llenarla en el estanque (piezas del jugador).
// Cuando el juego va a dibujar con una de ellas tal como viene de la ROM, el
// mod la pinta de morado ahí mismo, en la memoria del juego (desde la del mod
// el chip gráfico no la ve). Si el juego la vuelve a cargar de la ROM (al
// abrir el menú, por ejemplo), se vuelve a pintar en el primer dibujo.
static void granjera_recolor(u8* pal) {
    int r;
    u32 i;

    for (r = 0; r < GRANJERA_RECOLORS; r++) {
        const u8* from = granjera_recolor_from + granjera_recolor_offset[r];
        u32 size = granjera_recolor_size[r];
        u32 probe = granjera_recolor_probe[r];

        // Primero un color verde de la paleta; luego la paleta entera.
        if (pal[probe] != from[probe] || pal[probe + 1] != from[probe + 1]) {
            continue;
        }
        for (i = 0; i < size && pal[i] == from[i]; i++) {
        }
        if (i == size) {
            granjera_copy(pal, granjera_recolor_to + granjera_recolor_offset[r], size);
        }
    }
}

// Original en src/system/graphic.c de la decomp.
RECOMP_PATCH u8* getPalettePtrType2(u16 spriteIndex, u32* paletteIndex, u8* spriteToPaletteIndex) {
    u8* arr;
    u8* pal;
    u16 i;
    int sprite = granjera_palette_sprite;

    if (sprite >= 0) {
        granjera_palette_sprite = -1;
        return globalSprites[sprite].texturePtr[gGraphicsBufferIndex] + GRANJERA_PALETTE_SLOT;
    }

    arr = spriteToPaletteIndex + 4;
    i = arr[spriteIndex];
    pal = (u8*)paletteIndex + paletteIndex[i];
    if (granjera_es_chica) {
        granjera_recolor(pal);
    }
    return pal;
}

// --- Los textos en femenino ------------------------------------------------
//
// Los mensajes que tratan a la protagonista como chico («Brother», «he»,
// «guy», «King»...) se cambian por los de textos_granjera.h, que van en el formato
// del juego y llevan delante de cada uno su banco y su número.
// Todos los textos del juego pasan por initializeMessageBox (src/system/
// message.c): copia el mensaje de la ROM al búfer de la caja, cuenta sus
// líneas y deja la lectura al principio. Al volver de ella, si el mensaje es
// uno de la tabla, el mod pone el suyo en el búfer, vuelve a contar las
// líneas y deja otra vez la lectura al principio. El juego no vuelve a leer
// la ROM: todo sale del búfer.
//
// Opción «textos» del mod (menú de mods del juego): se mira en cada mensaje,
// así que un cambio se nota en el mensaje siguiente, sin reiniciar.

#define GRANJERA_TEXTO_MAX 0x400      // búfer de texto de cada caja (src/buffers)
#define GRANJERA_BANCO_BEBE 68        // baby
#define GRANJERA_BANCO_BEBE_NPC 71    // npcBaby: la misma ROM que baby
#define GRANJERA_PROTAGONISTA 0       // PLAYER (src/assetIndices/sprites.h)

// src/system/message.c (no está en message.h) y src/game/game.c.
extern u8 countTextLines(u16 index, u16 textIndex);
extern u8 gHarvestKing;
extern u8 gHarvestCoinFinder;

static u16 granjera_texto_caja = 0xFFFF;
static u16 granjera_texto_banco;
static u16 granjera_texto_mensaje;

// Texto de ella para este mensaje, o NULL. Algunos solo valen si la «King»
// de la cosecha es ella (el mismo mensaje sale cuando gana un chico).
static const TextoGranjera* granjera_texto(u16 banco, u16 mensaje) {
    int i;

    if (banco == GRANJERA_BANCO_BEBE_NPC) {
        banco = GRANJERA_BANCO_BEBE;
    }
    for (i = 0; i < TEXTOS_GRANJERA; i++) {
        const TextoGranjera* t = &textosGranjera[i];
        if (t->banco != banco || t->mensaje != mensaje) {
            continue;
        }
        if (t->condicion == 1 && gHarvestKing != GRANJERA_PROTAGONISTA) {
            return NULL;
        }
        if (t->condicion == 2 && gHarvestCoinFinder != GRANJERA_PROTAGONISTA) {
            return NULL;
        }
        return t;
    }
    return NULL;
}

RECOMP_HOOK("initializeMessageBox")
void granjera_texto_antes(u16 messageBoxIndex, u16 textAddressesIndex, u16 textIndex, u32 mode) {
    granjera_texto_caja = messageBoxIndex;
    granjera_texto_banco = textAddressesIndex;
    granjera_texto_mensaje = textIndex;
}

RECOMP_HOOK_RETURN("initializeMessageBox")
void granjera_texto_despues(void) {
    u16 c = granjera_texto_caja;
    MessageBox* caja;
    const TextoGranjera* texto;
    const unsigned char* datos;
    u16 largo = 0;

    granjera_texto_caja = 0xFFFF;
    if (c >= MAX_MESSAGE_BOXES) {
        return;
    }
    // Si la caja no estaba activa, la función no hizo nada.
    caja = &messageBoxes[c];
    if (!(caja->flags & MESSAGE_BOX_ACTIVE) || caja->textAddressesIndex != granjera_texto_banco ||
        caja->textIndex != granjera_texto_mensaje) {
        return;
    }
    // Primero, la pregunta y la confirmación de la pantalla de elegir chico o
    // chica (eleccion.c) y los de la Fiesta de las Flores con ella de Diosa
    // (diosa.c); luego, los textos en femenino, si la protagonista es ella y la
    // opción está en «En femenino» (0, la primera; mod.toml).
    datos = eleccion_texto(granjera_texto_banco, granjera_texto_mensaje, &largo);
    if (datos == NULL) {
        datos = diosa_texto(granjera_texto_banco, granjera_texto_mensaje, &largo);
    }
    if (datos == NULL) {
        if (!granjera_es_chica || recomp_get_config_u32("textos") != 0) {
            return;
        }
        texto = granjera_texto(granjera_texto_banco, granjera_texto_mensaje);
        if (texto == NULL) {
            return;
        }
        datos = texto->datos;
        largo = texto->largo;
    }
    if (largo > GRANJERA_TEXTO_MAX) {
        return;
    }
    granjera_copy(caja->textBufferBase, datos, largo);
    // countTextLines recorre el texto nuevo (también recalcula el ancho y el
    // número de líneas, que usan los menús) y deja la lectura al final.
    caja->totalLinesToPrint = countTextLines(c, granjera_texto_mensaje);
    caja->currentCompressionControlByte = 0;
    caja->compressionBitIndex = 0;
    caja->currentCharPtr = caja->textBufferBase;
}

// Casilla delante de la granjera (herramientas, coger y soltar cosas).
//
// En los mapas girados 45 grados (la granja, el invernadero...) las casillas
// se ven como rombos. Mirando recto en la pantalla (arriba, abajo, izquierda
// o derecha) el juego tomaba la casilla de la diagonal del mundo: la que
// queda recta en la pantalla y solo toca la suya por la esquina. Ahora toma
// una de las dos que tocan la suya por un lado en esa dirección:
//   - a la izquierda o a la derecha, la de abajo: sus dibujos de BTN de lado
//     (de pie, cargando y golpeando) son los de la diagonal de frente, y la
//     herramienta cae en esa casilla. Hasta la 0.5.41, la más cercana a donde
//     estaba ella, que según el sitio era la de arriba;
//   - arriba o abajo (de espaldas o de frente, rectas), la más cercana a
//     donde está ella dentro de su casilla.
// En diagonal de la pantalla todo sigue igual, y también en los mapas sin
// girar. Con el chico (elegido al empezar la partida), la regla del juego tal
// cual: siempre la casilla de la dirección en el mundo.
//
// Es getOffsetTileCoordinates (game/player.c) con solo ese cambio: la usan
// getGroundObjectIndexFromPlayerPosition y las herramientas, con range = cuántas
// casillas hacia delante y directionalOffset (si no es 8) = otra casilla más,
// girada respecto a la dirección.
static const s8 granjera_dir_x[8] = { 0, -1, -1, -1, 0, 1, 1, 1 };
static const s8 granjera_dir_z[8] = { 1, 1, 0, -1, -1, -1, 0, 1 };

static f32 granjera_dentro(f32 v) {
    s32 i = (s32)v;

    if ((f32)i > v) {
        i--;
    }
    return v - (f32)i - 0.5f;
}

RECOMP_PATCH Vec3f getOffsetTileCoordinates(f32 range, u8 directionalOffset) {
    Vec3f tile = getEntityTileCoordinates(ENTITY_PLAYER);
    u8 pantalla = entities[ENTITY_PLAYER].direction % 8;
    u8 dir = (pantalla + getCurrentMapRotation(gMainMapIndex)) % 8;

    if (tile.y != 65535.0f) {
        if (!granjera_es_chica) {
            // La del juego (dir ya es la dirección en el mundo).
        } else if ((dir & 1) && (pantalla == DIRECTION_E || pantalla == DIRECTION_W)) {
            dir = ((pantalla == DIRECTION_E ? DIRECTION_SE : DIRECTION_SW) +
                   getCurrentMapRotation(gMainMapIndex)) % 8;
        } else if ((dir & 1) && !(pantalla & 1)) {
            u8 a = (dir + 7) % 8;
            u8 b = (dir + 1) % 8;
            f32 ox = granjera_dentro(tile.x);
            f32 oz = granjera_dentro(tile.z);
            f32 pa = ox * granjera_dir_x[a] + oz * granjera_dir_z[a];
            f32 pb = ox * granjera_dir_x[b] + oz * granjera_dir_z[b];

            dir = pa > pb ? a : b;
        }
        tile.x += granjera_dir_x[dir] * range;
        tile.z += granjera_dir_z[dir] * range;
        if (directionalOffset != 8) {
            tile.x += granjera_dir_x[(dir + directionalOffset) % 8];
            tile.z += granjera_dir_z[(dir + directionalOffset) % 8];
        }
    }
    return tile;
}
