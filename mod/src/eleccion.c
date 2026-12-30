// Pantalla de elegir chico o chica al empezar una partida.
//
// Al escoger un diario vacío, el juego prepara la partida nueva
// (initializeNewGameState) y abre la pantalla del nombre (initializeNamingScreen,
// en src/game/gameFile.c). Con el mod, antes sale esta otra pantalla: el mismo
// fondo, la misma música, la misma mano y los mismos fundidos que la del
// nombre, y en lugar del tablero de letras, dos recuadros hechos con piezas
// del tablero (herramientas/eleccion_recuadros.py), con el chico y la chica andando en
// diagonal, sin espejo. La pregunta y la confirmación son dos diálogos de la pantalla del
// nombre (el 0, un texto, y el 11, texto y menú yes/no) con otros textos
// (textos_eleccion.h). Al decir que sí, todo se
// funde a negro y se abre la pantalla del nombre de siempre.
//
// La pantalla corre dentro del bucle de la pantalla del nombre
// (namingScreenCallback). Ese bucle no hace nada mientras el fondo
// (LANDSCAPE_BACKGROUND) no tenga la marca SPRITE_RGBA_IN_PROGRESS, que en
// realidad dice que su fundido ha terminado (updateSprites la pone al acabar y
// updateSpriteRGBA la quita). El mod la mira y la quita justo antes de que
// corra el bucle del juego, que así no hace nada mientras está esta pantalla.
//
// La elección se guarda en la partida, en un hueco que el juego no usa
// (SramBuffer.padding_118, src/buffers/sramBuffer.h; a cero en las partidas
// del juego) y que entra en la suma de control. Sin la marca (partidas
// empezadas sin el mod) queda el juego original, con el chico, y no se escribe nada.

#include "modding.h"
#include "recomputils.h"

#include "system/globalSprites.h"
#include "system/message.h"
#include "system/dialogue.h"
#include "system/controller.h"
#include "system/audio.h"
#include "game/gameAudio.h"
#include "game/namingScreen.h"
#include "mainLoop.h"
#include "assetIndices/sprites.h"
#include "assetIndices/dialogues.h"
#include "assetIndices/texts.h"
#include "assetIndices/sequences.h"
#include "assetIndices/sfxs.h"
#include "buffers/buffers.h"
#include "buffers/namingScreenBuffer.h"
#include "buffers/playerSpriteBuffer.h"
#include "buffers/sramBuffer.h"

#include "granjera.h"
#include "eleccion_data.h"
#include "textos_eleccion.h"

// src/game/namingScreen.c (no está en namingScreen.h).
extern void loadNameSelectionSprites(void);

u8 granjera_es_chica = 1;
u8 eleccion_activa = 0;
int eleccion_sprite_chico = -1;

// Sprites de la pantalla: los mismos números que usa la pantalla del nombre,
// que los vuelve a cargar al abrirse.
#define ELECCION_MANO     0x80
#define ELECCION_CHICA    0x81
#define ELECCION_CHICO    0x82
#define ELECCION_TABLERO  0x8F
#define ELECCION_FONDO    LANDSCAPE_BACKGROUND

// Dónde están en la ROM (decomp/tools/libhm64, get_sprite_by_label):
// dibujos y tabla de recursos de cada uno.
#define ROM_MANO           0xD47F00
#define ROM_MANO_INDICE    0xD49B80
#define ROM_MANO_FIN       0xD49BA0
#define ROM_TABLERO        0xD1DE00
#define ROM_TABLERO_INDICE 0xD2D600
#define ROM_TABLERO_FIN    0xD2D620
#define ROM_FONDO          0xCC9390
#define ROM_FONDO_INDICE   0xCCB980
#define ROM_FONDO_FIN      0xCCB9A0
#define ROM_JUGADOR        0x159330
#define ROM_JUGADOR_INDICE 0x2D0660
#define ROM_JUGADOR_TABLA  0x2D0680   // tabla de dibujos (sprite de tipo 1)
#define ROM_JUGADOR_FIN    0x2D15E0

// El jugador, como lo carga el juego (src/game/transition.c, initializeEntity).
// En la decomp los nombres de estos dos búferes están cambiados: en
// PLAYER_SPRITESHEET_INDEX_BUFFER va la tabla de paletas de cada dibujo y en
// PLAYER_TEXTURE_TO_PALETTE_LOOKUP_BUFFER la tabla de dibujos.
#define JUGADOR_DIBUJO_A_PALETA  PLAYER_SPRITESHEET_INDEX_BUFFER
#define JUGADOR_TABLA            PLAYER_TEXTURE_TO_PALETTE_LOOKUP_BUFFER

// El chico, en la zona de las entidades (ENTITY_VRAM_START), libre en esta
// pantalla: dos búferes de dibujo de 0x3000 como los del jugador y su propia
// tabla de dibujos (0xF60 bytes), para que el mod no lo tome por el jugador.
// Las paletas y las animaciones son las mismas que las de ella.
#define CHICO_TEXTURA_1  0x8026F000
#define CHICO_TEXTURA_2  0x80272000
#define CHICO_TABLA      0x80275000

// Posiciones en la vista: (0,0) en el centro de la pantalla y la y hacia
// arriba. Las mismas que la maqueta de eleccion_recuadros.py.
#define TABLERO_Y     30.0f    // el tablero del juego va en 0: se sube para
                               // dejar sitio a la caja de texto
#define CHICO_X      -76.0f    // cada uno, centrado en el panel verde de su
#define CHICA_X       72.0f    // recuadro (con todos sus pasos)
#define PERSONA_Y    -14.0f
#define MANO_DX      -34.0f    // la mano señala a quien está elegido desde
#define MANO_DY       -6.0f    // abajo a la izquierda, como a las letras
#define APAGADO       160      // brillo de quien no está elegido (de 255)
#define ESCALA         2.0f

// Animación de andar en diagonal hacia abajo a la izquierda (WALKING_SW: la
// animación 6, sin espejo): la diagonal que ella tiene dibujada en Back to
// Nature y él en el juego, los dos sin reflejar.
#define ANIM_ANDAR_SO 6

// El sitio de la marca en la partida.
#define MARCA_SITIO   0x2F0
#define MARCA         0x47     // 'G'
#define MARCA_CHICA   1
#define MARCA_CHICO   2

enum {
    ELECCION_NADA,
    ELECCION_ENTRANDO,      // fundido de entrada
    ELECCION_PREGUNTA,      // «Are you a boy or a girl?»
    ELECCION_ELIGIENDO,     // la mano, a izquierda y derecha
    ELECCION_CONFIRMANDO,   // «You are a girl. Is that ok?» y yes/no
    ELECCION_SALIENDO,      // fundido de salida
};

static u8 eleccion_estado = ELECCION_NADA;
static u8 eleccion_pendiente = 0;
static u8 eleccion_del_mod = 0; // la partida se empezó con el mod
static u8 eleccion_elegido = 1;      // 0 el chico, 1 la chica
static u8* eleccion_nombre;

static const u16 eleccion_sprites[] = {
    ELECCION_MANO, ELECCION_CHICA, ELECCION_CHICO, ELECCION_TABLERO, ELECCION_FONDO,
};
#define ELECCION_SPRITES (sizeof(eleccion_sprites) / sizeof(eleccion_sprites[0]))

static void eleccion_copiar(u8* dst, const u8* src, u32 n) {
    u32 i;
    for (i = 0; i < n; i++) {
        dst[i] = src[i];
    }
}

// --- La pantalla del nombre, como en el juego -------------------------------

// initializeNamingScreen de src/game/namingScreen.c, tal cual, salvo que al
// venir de la pantalla de elegir no vuelve a empezar la música (ya suena).
static void eleccion_pantalla_nombre(u8* name, u8 type, int musica) {
    s32 i;

    namingScreenContext.screenType = type;
    namingScreenContext.selectedSeason = 0;
    namingScreenContext.name = name;

    for (i = 0; i < NAME_LENGTH; i++) {
        namingScreenContext.name[i] = 0xFF;
    }

    loadNameSelectionSprites();

    setMessageBoxViewSpacePosition(0, 0, -64.0f, 352.0f);
    setMessageBoxInterpolationWithFlags(0, -4, 0);
    setMessageBoxSpriteIndices(0, 1, 0, 0);

    namingScreenContext.dialogueIndex = type;

    if (musica) {
        stopCurrentAudioSequence(NAMING_SCREEN_THEME);
        setCurrentAudioSequence(NAMING_SCREEN_THEME);
        setAudioSequenceVolume(NAMING_SCREEN_THEME, SEQUENCE_VOLUME);
    }

    setMainLoopCallbackFunctionIndex(NAMING_SCREEN);
}

// --- Los dibujos -----------------------------------------------------------

// Pone los dos recuadros en lugar del tablero de letras y deja transparente el
// tronco del nombre (la animación 0 de namingScreen2 pinta los dos). Se
// escriben en el búfer donde dmaSprite acaba de copiar los dibujos de la ROM,
// después de comprobar el ancho y el alto de cada uno (8 bytes antes de sus
// píxeles). La pantalla del nombre los vuelve a copiar de la ROM.
static void eleccion_pintar_tablero(void) {
    u8* buf = (u8*)NAMING_SCREEN_TEXTURE_BUFFER;
    u8* tablero = buf + ELECCION_TABLERO_OFFSET;
    u8* tronco = buf + ELECCION_TRONCO_OFFSET;
    u32 i;

    if (tablero[-4] == (ELECCION_TABLERO_W & 0xFF) && tablero[-3] == (ELECCION_TABLERO_W >> 8) &&
        tablero[-2] == (ELECCION_TABLERO_H & 0xFF) && tablero[-1] == (ELECCION_TABLERO_H >> 8)) {
        eleccion_copiar(tablero, eleccion_tablero, sizeof(eleccion_tablero));
    }
    if (tronco[-4] == (ELECCION_TRONCO_W & 0xFF) && tronco[-3] == (ELECCION_TRONCO_W >> 8) &&
        tronco[-2] == (ELECCION_TRONCO_H & 0xFF) && tronco[-1] == (ELECCION_TRONCO_H >> 8)) {
        for (i = 0; i < ELECCION_TRONCO_BYTES; i++) {
            tronco[i] = 0;
        }
    }
}

static void eleccion_poner_mano(void) {
    setSpriteViewSpacePosition(ELECCION_MANO, (eleccion_elegido ? CHICA_X : CHICO_X) + MANO_DX,
                               PERSONA_Y + MANO_DY, 20.0f);
}

// Quien está elegido, con todo su color; el otro, más oscuro (como los nombres
// de las estaciones que no están elegidas en la pantalla del cumpleaños).
static void eleccion_marcar(void) {
    u8 chica = eleccion_elegido ? 255 : APAGADO;
    u8 chico = eleccion_elegido ? APAGADO : 255;

    updateSpriteRGBA(ELECCION_CHICA, chica, chica, chica, 255, 32);
    updateSpriteRGBA(ELECCION_CHICO, chico, chico, chico, 255, 32);
    eleccion_poner_mano();
}

static void eleccion_cargar_dibujos(void) {
    u32 i;

    dmaSprite(ELECCION_MANO, ROM_MANO, ROM_MANO_INDICE, ROM_MANO_INDICE, ROM_MANO_FIN, 0, 0,
              (u8*)DIALOGUE_ICON_TEXTURE_BUFFER, NULL, (u16*)DIALOGUE_ICON_PALETTE_BUFFER,
              (AnimationFrameMetadata*)DIALOGUE_ICON_ANIMATION_FRAME_METADATA_BUFFER,
              (u8*)DIALOGUE_ICON_TEXTURE_TO_PALETTE_LOOKUP_BUFFER, NULL, 0, FALSE);
    dmaSprite(ELECCION_TABLERO, ROM_TABLERO, ROM_TABLERO_INDICE, ROM_TABLERO_INDICE, ROM_TABLERO_FIN, 0, 0,
              (u8*)NAMING_SCREEN_TEXTURE_BUFFER, NULL, (u16*)NAMING_SCREEN_PALETTE_BUFFER,
              (AnimationFrameMetadata*)NAMING_SCREEN_ANIMATION_FRAME_METADATA_BUFFER,
              (u8*)NAMING_SCREEN_TEXTURE_TO_PALETTE_LOOKUP_BUFFER, NULL, 0, FALSE);
    eleccion_pintar_tablero();
    dmaSprite(ELECCION_FONDO, ROM_FONDO, ROM_FONDO_INDICE, ROM_FONDO_INDICE, ROM_FONDO_FIN, 0, 0,
              (u8*)NAMING_SCREEN_BACKGROUND_TEXTURE_BUFFER, NULL, (u16*)NAMING_SCREEN_BACKGROUND_PALETTE_BUFFER,
              (AnimationFrameMetadata*)NAMING_SCREEN_BACKGROUND_ANIMATION_FRAME_METADATA_BUFFER,
              (u8*)NAMING_SCREEN_BACKGROUND_TEXTURE_TO_PALETTE_LOOKUP_BUFFER, NULL, 0, FALSE);

    // Ella, en los búferes del jugador: el mod la dibuja como en el juego.
    dmaSprite(ELECCION_CHICA, ROM_JUGADOR, ROM_JUGADOR_INDICE, ROM_JUGADOR_INDICE, ROM_JUGADOR_TABLA,
              ROM_JUGADOR_TABLA, ROM_JUGADOR_FIN, (u8*)PLAYER_TEXTURE_1_BUFFER, (u8*)PLAYER_TEXTURE_2_BUFFER,
              (u16*)PLAYER_PALETTE_BUFFER, (AnimationFrameMetadata*)PLAYER_ANIMATION_FRAME_METADATA_BUFFER,
              (u8*)JUGADOR_DIBUJO_A_PALETA, (u32*)JUGADOR_TABLA, 1, FALSE);
    // Él, en los suyos.
    dmaSprite(ELECCION_CHICO, ROM_JUGADOR, ROM_JUGADOR_INDICE, ROM_JUGADOR_INDICE, ROM_JUGADOR_TABLA,
              ROM_JUGADOR_TABLA, ROM_JUGADOR_FIN, (u8*)CHICO_TEXTURA_1, (u8*)CHICO_TEXTURA_2,
              (u16*)PLAYER_PALETTE_BUFFER, (AnimationFrameMetadata*)PLAYER_ANIMATION_FRAME_METADATA_BUFFER,
              (u8*)JUGADOR_DIBUJO_A_PALETA, (u32*)CHICO_TABLA, 1, FALSE);

    setBilinearFiltering(ELECCION_TABLERO, TRUE);
    setBilinearFiltering(ELECCION_FONDO, TRUE);
    setSpriteScale(ELECCION_FONDO, 2.0f, 2.0f, 1.0f);
    setSpriteScale(ELECCION_CHICA, ESCALA, ESCALA, 1.0f);
    setSpriteScale(ELECCION_CHICO, ESCALA, ESCALA, 1.0f);

    setSpriteViewSpacePosition(ELECCION_TABLERO, 0.0f, TABLERO_Y, 1.0f);
    setSpriteViewSpacePosition(ELECCION_CHICO, CHICO_X, PERSONA_Y, 10.0f);
    setSpriteViewSpacePosition(ELECCION_CHICA, CHICA_X, PERSONA_Y, 10.0f);
    eleccion_poner_mano();

    startSpriteAnimation(ELECCION_MANO, 3, 0);
    startSpriteAnimation(ELECCION_TABLERO, 0, 0);
    startSpriteAnimation(ELECCION_FONDO, 0, 0);
    startSpriteAnimation(ELECCION_CHICA, ANIM_ANDAR_SO, 0xFE);
    startSpriteAnimation(ELECCION_CHICO, ANIM_ANDAR_SO, 0xFE);

    // Fundido de entrada, como el de la pantalla del nombre.
    for (i = 0; i < ELECCION_SPRITES; i++) {
        setSpriteColor(eleccion_sprites[i], 0, 0, 0, 0);
        updateSpriteRGBA(eleccion_sprites[i], 255, 255, 255, 255, 8);
    }
}

// --- Abrir y cerrar la pantalla --------------------------------------------

static void eleccion_abrir(u8* name) {
    eleccion_nombre = name;
    eleccion_elegido = 1;
    eleccion_activa = 1;
    eleccion_sprite_chico = ELECCION_CHICO;
    granjera_olvidar_poses();

    eleccion_cargar_dibujos();

    setMessageBoxViewSpacePosition(0, 0, -64.0f, 352.0f);
    setMessageBoxInterpolationWithFlags(0, -4, 0);
    setMessageBoxSpriteIndices(0, 1, 0, 0);

    stopCurrentAudioSequence(NAMING_SCREEN_THEME);
    setCurrentAudioSequence(NAMING_SCREEN_THEME);
    setAudioSequenceVolume(NAMING_SCREEN_THEME, SEQUENCE_VOLUME);

    eleccion_estado = ELECCION_ENTRANDO;
    setMainLoopCallbackFunctionIndex(NAMING_SCREEN);
}

static void eleccion_cerrar(void) {
    u32 i;

    for (i = 0; i < ELECCION_SPRITES; i++) {
        deactivateSprite(eleccion_sprites[i]);
    }
    granjera_es_chica = eleccion_elegido;
    eleccion_estado = ELECCION_NADA;
    eleccion_activa = 0;
    eleccion_sprite_chico = -1;
    granjera_olvidar_poses();

    eleccion_pantalla_nombre(eleccion_nombre, NAMING_SCREEN_TYPE_PLAYER, FALSE);
}

// La partida nueva: la pantalla del nombre del protagonista que viene después
// será la de elegir.
RECOMP_HOOK("initializeNewGameState") void eleccion_partida_nueva(void) {
    eleccion_pendiente = 1;
    eleccion_del_mod = 1;
    diosa_partida_nueva();
}

// Original en src/game/namingScreen.c (inline allí; gameFile.c y otros la
// llaman como función).
RECOMP_PATCH void initializeNamingScreen(u8* arg0, u8 arg1) {
    if (arg1 == NAMING_SCREEN_TYPE_PLAYER && eleccion_pendiente) {
        eleccion_pendiente = 0;
        eleccion_abrir(arg0);
        return;
    }
    eleccion_pantalla_nombre(arg0, arg1, TRUE);
}

// --- Cada frame --------------------------------------------------------------

static void eleccion_mover(void) {
    u8 antes = eleccion_elegido;

    // Izquierda y derecha en la pantalla son NORTHWEST y SOUTHEAST (como en el
    // tablero de letras); las diagonales de cada lado también valen.
    if (checkButtonRepeat(CONTROLLER_1, BUTTON_STICK_NORTHWEST | BUTTON_STICK_WEST | BUTTON_STICK_NORTH)) {
        eleccion_elegido = 0;
    } else if (checkButtonRepeat(CONTROLLER_1, BUTTON_STICK_SOUTHEAST | BUTTON_STICK_EAST | BUTTON_STICK_SOUTH)) {
        eleccion_elegido = 1;
    }
    if (eleccion_elegido != antes) {
        setSfx(INVALID_BUZZ_SFX);
        setSfxVolume(INVALID_BUZZ_SFX, SFX_VOLUME);
        eleccion_marcar();
        return;
    }

    if (checkButtonPressed(CONTROLLER_1, BUTTON_A)) {
        setSfx(CLOSE_SFX);
        setSfxVolume(CLOSE_SFX, SFX_VOLUME);
        initializeDialogueSession(0, DIALOGUE_NAMING_SCREEN, 11, 0);
        eleccion_estado = ELECCION_CONFIRMANDO;
    }
}

RECOMP_HOOK("namingScreenCallback") void eleccion_cada_frame(void) {
    u32 i;
    u32 listo;

    if (!eleccion_activa) {
        return;
    }
    listo = globalSprites[ELECCION_FONDO].stateFlags & SPRITE_RGBA_IN_PROGRESS;
    globalSprites[ELECCION_FONDO].stateFlags &= ~SPRITE_RGBA_IN_PROGRESS;
    if (!listo) {
        return;
    }

    switch (eleccion_estado) {
        case ELECCION_ENTRANDO:
            initializeDialogueSession(0, DIALOGUE_NAMING_SCREEN, 0, 0);
            eleccion_estado = ELECCION_PREGUNTA;
            break;

        case ELECCION_PREGUNTA:
            if (dialogues[0].sessionManager.flags & DIALOGUE_COMPLETED) {
                eleccion_marcar();
                eleccion_estado = ELECCION_ELIGIENDO;
            }
            break;

        case ELECCION_ELIGIENDO:
            eleccion_mover();
            break;

        case ELECCION_CONFIRMANDO:
            if (dialogues[0].sessionManager.flags & DIALOGUE_COMPLETED) {
                if (dialogues[0].sessionManager.selectedMenuRow == 0) {
                    // Sí: fundido de salida, como al confirmar el cumpleaños.
                    for (i = 0; i < ELECCION_SPRITES; i++) {
                        updateSpriteRGBA(eleccion_sprites[i], 0, 0, 0, 0, 8);
                    }
                    eleccion_estado = ELECCION_SALIENDO;
                } else {
                    eleccion_estado = ELECCION_ELIGIENDO;
                }
            }
            break;

        case ELECCION_SALIENDO:
            eleccion_cerrar();
            break;

        default:
            break;
    }
}

// --- Los textos ----------------------------------------------------------------

const unsigned char* eleccion_texto(u16 banco, u16 mensaje, u16* largo) {
    if (!eleccion_activa || banco != NAMING_SCREEN_TEXT_INDEX) {
        return NULL;
    }
    if (mensaje == 0) {
        *largo = sizeof(eleccion_pregunta);
        return eleccion_pregunta;
    }
    if (mensaje == 11) {
        if (eleccion_elegido) {
            *largo = sizeof(eleccion_chica);
            return eleccion_chica;
        }
        *largo = sizeof(eleccion_chico);
        return eleccion_chico;
    }
    return NULL;
}

// --- La marca en la partida --------------------------------------------------

// Antes de guardar: saveGameToSram rellena el búfer de la partida (sin tocar el
// hueco), calcula la suma de control con todo él y lo escribe.
RECOMP_HOOK("saveGameToSram") void eleccion_guardar(u8 saveSlot) {
    u8* partida = (u8*)SRAM_BUFFER;

    if (!eleccion_del_mod) {
        return;
    }
    partida[MARCA_SITIO] = MARCA;
    partida[MARCA_SITIO + 1] = granjera_es_chica ? MARCA_CHICA : MARCA_CHICO;
    diosa_guardar(partida + MARCA_SITIO);
}

// Después de cargar (también al mirar los diarios o copiarlos): la partida
// cargada dice quién es la protagonista. Sin marca, el chico, como en el juego.
RECOMP_HOOK_RETURN("loadGameFromSram") void eleccion_cargar(void) {
    u8* partida = (u8*)SRAM_BUFFER;

    eleccion_del_mod = partida[MARCA_SITIO] == MARCA;
    granjera_es_chica = eleccion_del_mod && partida[MARCA_SITIO + 1] != MARCA_CHICO;
    if (eleccion_del_mod) {
        diosa_cargar(partida + MARCA_SITIO);
    } else {
        diosa_partida_nueva();
    }
}
