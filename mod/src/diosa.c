// Claire, candidata a Diosa de la Fiesta de las Flores.
//
// En el juego, del 19 al 22 de primavera se vota en la urna de la plaza a una
// de las cinco chicas. El 23, al empezar el día, se sortea la Diosa (una de
// cada tres veces, la votada; si no, cualquiera), y en la fiesta sale con su
// traje. Con el mod, Claire también puede salir, si cumple los requisitos de
// diosa_candidata: su nombre está en la urna y entra en el mismo sorteo.
//
// Si le toca, desfila ella en el lugar de la Diosa y luego elige con quién
// baila. Si no le toca, entra con las otras cuatro chicas echando flores y
// después la fiesta sigue como en el juego. Los trozos de escena que lo hacen
// salen de herramientas/diosa_escena.py, y los dibujos los pone granjera.c. Con
// el chico, o si no es candidata, todo es como en el juego.
//
// Acabado su desfile, todos la felicitan con frases del propio juego (diosa_texto
// y textos_diosa.h).
//
// Fuera de la fiesta, gFlowerFestivalGoddess nunca dice que es ella: el juego
// no conoce ese número y, sin el mod, no entraría nadie en el desfile y la
// fiesta se quedaría parada. Guarda una de las cinco chicas, que es quien
// saldría si se quita el mod, y que sea Claire va aparte, en la marca del mod en
// la partida (eleccion.c). Mientras dura la fiesta sí vale DIOSA_ELLA: es lo que
// mira hm64-pretendientes para que también pueda bailar con sus rivales.

#include "modding.h"
#include "recomputils.h"

#include "system/dialogue.h"
#include "system/math.h"
#include "game/cutscenes.h"
#include "game/game.h"
#include "game/gameStatus.h"
#include "game/npc.h"
#include "game/time.h"
#include "assetIndices/cutscenes.h"
#include "assetIndices/texts.h"
#include "buffers/buffers.h"

#include "granjera.h"
#include "diosa_escena.h"
#include "textos_diosa.h"

// El menú de la urna (de assetIndices/dialogueMenus.h, que no se incluye: tiene
// un comentario del que se queja el compilador).
#define DIALOGUE_MENU_FLOWER_FESTIVAL_VOTE 9

// gFlowerFestivalGoddess y gVoteForFlowerFestivalGoddess: 0 a 4, las chicas
// (MARIA a KAREN); 5, ella.
#define DIOSA_ELLA 5
#define DIOSA_AMISTAD 100      // de 255

// Su sitio en la marca de la partida (ver eleccion.c).
#define DIOSA_MARCA 2

// ¿Le ha tocado a ella este año?
static u8 diosa_ella = FALSE;
// La chica que guarda gFlowerFestivalGoddess fuera de la fiesta.
static u8 diosa_del_juego = MARIA;
// Lo que hace ella en la fiesta que se está cargando.
#define DESFILE_DEL_JUEGO 0     // lo ve desde la plaza
#define DESFILE_DIOSA 1         // es la Diosa
#define DESFILE_PETALOS 2       // echa flores con las chicas
static u8 diosa_en_escena = DESFILE_DEL_JUEGO;
// Quiénes la han felicitado ya en esta fiesta (un bit cada uno, game/npc.h).
static u32 diosa_felicitada = 0;

// Puede salir elegida si no es su primera primavera en el pueblo y se lleva
// bien con quienes hacen la fiesta: el alcalde, Basil y Lillia.
static int diosa_candidata(void) {
    return granjera_es_chica && gYear >= 2 && npcAffection[MAYOR] >= DIOSA_AMISTAD &&
           npcAffection[BASIL] >= DIOSA_AMISTAD && npcAffection[LILLIA] >= DIOSA_AMISTAD;
}

// --- La urna -----------------------------------------------------------------
//
// El menú con los nombres lleva el suyo delante de «Don't vote»
// (diosa_texto). Al cerrarlo, el juego toma las cinco primeras filas por las
// chicas y las demás por «no votar»; la suya se apunta aquí.

static u8 diosa_en_urna = FALSE;
static u8 diosa_votada = FALSE;

RECOMP_HOOK("dialogueMenuCallback") void diosa_votar(void) {
    diosa_votada = diosa_en_urna && gameLoopContext.dialogueMenuIndex == DIALOGUE_MENU_FLOWER_FESTIVAL_VOTE &&
                   (dialogues[0].sessionManager.flags & DIALOGUE_COMPLETED) &&
                   getSelectedMenuRow(0) == DIOSA_URNA_FILA;
}

RECOMP_HOOK_RETURN("dialogueMenuCallback") void diosa_votar_despues(void) {
    if (diosa_votada) {
        gVoteForFlowerFestivalGoddess = DIOSA_ELLA;
        diosa_votada = FALSE;
    }
}

// --- El sorteo ---------------------------------------------------------------

// El juego ya ha hecho el suyo. Si ella es candidata, se repite igual pero con
// las seis.
RECOMP_HOOK_RETURN("setFlowerFestivalGoddess") void diosa_sortear(void) {
    u8 elegida;

    diosa_ella = FALSE;
    if (!diosa_candidata()) {
        return;
    }
    if (gVoteForFlowerFestivalGoddess <= DIOSA_ELLA && !getRandomNumberInRange(0, 2)) {
        elegida = gVoteForFlowerFestivalGoddess;
    } else {
        elegida = getRandomNumberInRange(0, DIOSA_ELLA);
    }
    if (elegida == DIOSA_ELLA) {
        diosa_ella = TRUE;
        // Se queda la que ha sacado el juego, menos Karen: el año en que es la
        // Diosa no se va del pueblo (cutscenes.c), y no lo es.
        if (gFlowerFestivalGoddess == KAREN) {
            gFlowerFestivalGoddess = MARIA;
        }
        return;
    }
    // Como en el juego.
    if (elegida == KAREN && checkLifeEventBit(KAREN_GONE)) {
        elegida = MARIA;
    }
    gFlowerFestivalGoddess = elegida;
}

// --- La fiesta ---------------------------------------------------------------

// Antes de cargar la escena, para que ya valga cuando otros mods la miran.
RECOMP_HOOK("loadCutscene") void diosa_escena_antes(void) {
    diosa_en_escena = DESFILE_DEL_JUEGO;
    if (gCutsceneIndex != CUTSCENE_FLOWER_FESTIVAL) {
        return;
    }
    diosa_felicitada = 0;
    if (granjera_es_chica && (diosa_ella || gFlowerFestivalGoddess == DIOSA_ELLA)) {
        if (gFlowerFestivalGoddess != DIOSA_ELLA) {
            diosa_del_juego = gFlowerFestivalGoddess;
            gFlowerFestivalGoddess = DIOSA_ELLA;
        }
        diosa_en_escena = DESFILE_DIOSA;
    } else if (gFlowerFestivalGoddess == DIOSA_ELLA) {
        // Con el chico no hay quien desfile: que no se quede parada.
        gFlowerFestivalGoddess = MARIA;
    } else if (diosa_candidata()) {
        diosa_en_escena = DESFILE_PETALOS;
    }
}

// Pone un trozo detrás de la escena del juego y los números que llevan a él. Si
// no es la escena de siempre, no toca nada y devuelve FALSE.
static int diosa_poner_trozo(const u8* trozo, u32 tam, const DiosaCambio* cambios, u32 cuantos) {
    u8* escena = (u8*)CUTSCENE_BYTECODE_BUFFER_2;
    u32 i;

    for (i = 0; i < cuantos; i++) {
        if (*(u16*)(escena + cambios[i].sitio) != cambios[i].antes) {
            return FALSE;
        }
    }
    for (i = 0; i < cuantos; i++) {
        *(u16*)(escena + cambios[i].sitio) = cambios[i].ahora;
    }
    for (i = 0; i < tam; i++) {
        escena[DIOSA_ESCENA_SITIO + i] = trozo[i];
    }
    return TRUE;
}

// La escena ya está en su búfer y aún no ha empezado: lo nuestro va detrás.
RECOMP_HOOK_RETURN("loadCutscene") void diosa_escena_despues(void) {
    if (diosa_en_escena == DESFILE_DIOSA) {
        if (!diosa_poner_trozo(diosa_escena, DIOSA_ESCENA_TAM, diosa_escena_cambios, DIOSA_ESCENA_CAMBIOS)) {
            // Mejor la fiesta del juego.
            gFlowerFestivalGoddess = diosa_del_juego;
        }
    } else if (diosa_en_escena == DESFILE_PETALOS) {
        diosa_poner_trozo(petalos_escena, PETALOS_ESCENA_TAM, petalos_escena_cambios, PETALOS_ESCENA_CAMBIOS);
    }
    diosa_en_escena = DESFILE_DEL_JUEGO;
}

// Acabada la fiesta, vuelve la chica que había.
static void diosa_acabar(void) {
    if (gFlowerFestivalGoddess == DIOSA_ELLA) {
        gFlowerFestivalGoddess = diosa_del_juego;
    }
}

RECOMP_HOOK("startNewDay") void diosa_dia_nuevo(void) {
    diosa_acabar();
}

// --- Los textos --------------------------------------------------------------

// Por dónde va la fiesta: la primera palabra de la escena son sus avisos.
#define FIESTA_DESFILADO 2      // ha acabado el desfile
#define FIESTA_ELIGIENDO 4      // el alcalde le ha dicho que elija pareja

// Lo que le dicen por haber sido la Diosa, en vez de este mensaje, o NULL. Desde
// que acaba el desfile hasta que habla con el alcalde, siempre que les habla. Pero
// el alcalde está a su lado al acabar, así que después aún la felicitan los vecinos
// que no lo hayan hecho (él también), una vez; luego, lo de siempre.
static const DiosaFrase* diosa_felicitacion(u16 mensaje) {
    u32 avisos = *(u32*)CUTSCENE_BYTECODE_BUFFER_2;
    u32 eligiendo = (avisos & FIESTA_ELIGIENDO) != 0;
    u32 i;

    if (!eligiendo && !(avisos & FIESTA_DESFILADO)) {
        return NULL;
    }
    for (i = 0; i < DIOSA_FRASES; i++) {
        const DiosaFrase* frase = &diosa_frases[i];
        u8 quien = frase->quien;

        if (frase->mensaje != mensaje || frase->eligiendo != eligiendo ||
            (frase->esposa && !(gWife == quien && checkLifeEventBit(MARRIED)))) {
            continue;
        }
        // Lo que le dice su novio o marido es de hm64-pretendientes, que lo cambia
        // en este mismo momento.
        if (quien >= HARRIS && quien <= KAI && gWife == quien &&
            (checkLifeEventBit(MARRIED) || checkLifeEventBit(ENGAGED))) {
            return NULL;
        }
        if (eligiendo && (diosa_felicitada & (1U << quien))) {
            return NULL;
        }
        diosa_felicitada |= 1U << quien;
        return frase;
    }
    return NULL;
}

const unsigned char* diosa_texto(u16 banco, u16 mensaje, u16* largo) {
    const DiosaFrase* frase;

    if (banco == FESTIVALS_TEXT_INDEX && mensaje == 34) {
        diosa_en_urna = diosa_candidata();
        if (diosa_en_urna) {
            *largo = sizeof(diosa_urna);
            return diosa_urna;
        }
        return NULL;
    }
    if (banco != FLOWER_FESTIVAL_TEXT_INDEX || gFlowerFestivalGoddess != DIOSA_ELLA ||
        !(gCutsceneFlags & CUTSCENE_ACTIVE) || gCutsceneIndex != CUTSCENE_FLOWER_FESTIVAL) {
        return NULL;
    }
    frase = diosa_felicitacion(mensaje);
    if (frase != NULL) {
        *largo = frase->largo;
        return frase->datos;
    }
    switch (mensaje) {
        case 0:
            *largo = sizeof(diosa_alcalde);
            return diosa_alcalde;
        case 10:
            *largo = sizeof(diosa_pastor);
            return diosa_pastor;
        case 21:
            *largo = sizeof(diosa_basil);
            return diosa_basil;
        default:
            return NULL;
    }
}

// --- La marca en la partida --------------------------------------------------

// Antes de guardar. El día de la fiesta se guarda al amanecer, ya sorteada, así
// que quien cargue ese diario se encuentra la misma Diosa. Los demás días no hay
// nada que recordar.
void diosa_guardar(u8* marca) {
    diosa_acabar();
    marca[DIOSA_MARCA] = diosa_ella && gSeason == SPRING && gDayOfMonth == 23 ? DIOSA_ELLA : 0;
}

void diosa_cargar(const u8* marca) {
    diosa_ella = marca[DIOSA_MARCA] == DIOSA_ELLA;
    diosa_en_escena = DESFILE_DEL_JUEGO;
}

void diosa_partida_nueva(void) {
    diosa_ella = FALSE;
    diosa_en_escena = DESFILE_DEL_JUEGO;
}
