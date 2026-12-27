// Lo que comparten granjera.c (la granjera en lugar del chico), eleccion.c (la
// pantalla de elegir chico o chica y la marca en la partida) y diosa.c (Claire,
// Diosa de la Fiesta de las Flores).

#ifndef GRANJERA_H
#define GRANJERA_H

#include "common.h"

// 1: la protagonista es la granjera y el mod hace todo lo suyo (dibujos,
// regadera morada, textos en femenino y la regla de las casillas). 0: el chico
// del juego, sin ningún cambio. Lo decide la pantalla de elegir al empezar
// una partida y se guarda en la partida.
extern u8 granjera_es_chica;

// 1 mientras está la pantalla de elegir chico o chica.
extern u8 eleccion_activa;

// Sprite global del chico en la pantalla de elegir (ese no se cambia por
// ella), o -1.
extern int eleccion_sprite_chico;

// Texto de la pantalla de elegir para este mensaje (y su largo), o NULL.
const unsigned char* eleccion_texto(u16 banco, u16 mensaje, u16* largo);

// Texto de la urna o de la Fiesta de las Flores con ella de candidata o de
// Diosa (y su largo), o NULL.
const unsigned char* diosa_texto(u16 banco, u16 mensaje, u16* largo);

// Lo que diosa.c guarda en la partida, desde el principio de la marca del mod
// (eleccion.c), y lo que lee de ella.
void diosa_guardar(u8* marca);
void diosa_cargar(const u8* marca);
void diosa_partida_nueva(void);

// Olvida qué poses de ella hay escritas en los búferes del jugador (cuando
// otra cosa ha podido usarlos).
void granjera_olvidar_poses(void);

#endif
