#!/bin/bash
# Genera los .h con dibujos y escenas de los juegos, que no van en el repositorio.
# Desde la raíz del repositorio, con baserom.us.z64 en mod/hm64-decomp:
#   bash herramientas/generar.sh <GIRL_FILE.BIN>
# GIRL_FILE.BIN sale de Harvest Moon: Boy & Girl (PSP, USA):
#   python3 herramientas/iso9660.py <juego.iso> extract tmp/iso /PSP_GAME/USRDIR/GIRL_FILE.BIN
set -e
GIRL=${1:?falta GIRL_FILE.BIN}
D=mod/hm64-decomp
mkdir -p extraido
py() { python3 -B "herramientas/$1.py" "${@:2}"; }

granjera() {
    py hm64_animaciones "$D/baserom.us.z64" "$D" extraido/animaciones.json &&
    py generar_granjera "$GIRL" "$D/baserom.us.z64" "$D" extraido/animaciones.json mod/src/granjera_data.h
}
granjera & a=$!
py eleccion_recuadros & b=$!
py diosa_escena "$D" mod/src/diosa_escena.h & c=$!
mal=0
for p in $a $b $c; do wait "$p" || mal=1; done
exit $mal
