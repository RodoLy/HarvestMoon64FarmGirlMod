"""Genera los trozos de escena de la Fiesta de las Flores con Claire: de Diosa y
echando flores con las chicas.

En el juego, la Diosa es una de las cinco chicas: las otras cuatro entran por
parejas, hacen un pasillo y echan flores, y ella lo cruza con su traje, cierra
los ojos y hace una reverencia. Luego la pantalla se pone negra, queda junto al
alcalde y ya se puede pasear por la plaza y elegir pareja.

El primer trozo hace lo mismo con Claire (gFlowerFestivalGoddess = 5; lo pone
mod/src/diosa.c), con las rutinas de la propia fiesta:
- espera fuera de la vista, ya con el traje (el aviso 4 de «flags», que el
  juego no usa y mira granjera.c), mientras entran las chicas;
- las cinco chicas hacen el pasillo. En el juego siempre son cuatro: Karen
  ocupa el sitio de la que sale de Diosa. Aquí va al quinto, el sitio desde el
  que quien juega ve el desfile, que esta vez queda libre. Si Karen se ha ido,
  son cuatro, como en el juego;
- Claire cruza por donde la Diosa, a su paso, con la reverencia del final de su
  baile, y se queda junto al alcalde;
- el alcalde le deja elegir pareja aunque sea la «King» de la fiesta, y el rey
  no se queda con el baile ni sale a bailar solo: van Basil y Lillia, como hace
  el juego cuando el rey elige a otra.

El segundo (desde la 1.0.6) es para cuando era candidata y no le ha tocado: la
Diosa es una de las cinco y ella entra con las otras cuatro, por el mismo sitio
y la primera, porque el suyo es el más lejano: el quinto, donde quien juega ve
el desfile. Va con su ropa de siempre, como ellas, y al llegar echa flores dos
veces (los dibujos los pone granjera.c mientras dura el aviso 5 de «flags», que
tampoco usa el juego). Acaba en .player_spawn_sw, lo que el juego hace con quien
juega al empezar el desfile, y desde ahí todo sigue como siempre.

La escena original no cambia: mod/src/diosa.c copia el trozo que toque detrás de
la del juego (0x6000, que el banco original acaba en 0x4680 y hm64-pretendientes
usa hasta 0x5000) y cambia los números de las ramas que llevan a él, en la
memoria del juego y solo el día de la fiesta.

Uso (desde la raíz del repositorio):
  python3 -B herramientas/diosa_escena.py [<decomp> [<salida.h>]]

Ensambla con cpp, el transpilador de escenas de la decomp y clang (el método es
el de HarvestMoon64MarryTheRivalsMod/herramientas/banco_escenas.py). Comprueba que el banco
del juego sin tocar sale idéntico al de la ROM y que lo único que cambia en él
son las ramas de CAMBIOS y CAMBIOS_PETALOS.
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
LLVM = os.environ.get("LLVM", "/usr/lib/llvm-18/bin")
ORIGEN = "src/bytecode/cutscenes/flowerFestival.cutscene"
SIMBOLOS = os.path.join(AQUI, "simbolos_flowerFestival.txt")
ROM_INI, ROM_FIN = 0x12FE90, 0x134510      # el banco de la fiesta en la ROM
VRAM = 0x802F5000                          # y en la memoria (CUTSCENE_BYTECODE_BUFFER_2)
SITIO = 0x6000                             # lo nuestro
TOPE = 0x802FF000 - VRAM                   # hasta donde llega ese búfer
CHICAS = ("maria", "popuri", "elli", "ann", "karen")

# (lo que dice el juego, lo nuestro): cada uno está una sola vez en la escena.
# Con ella de Diosa.
CAMBIOS = [
    # Quien juega no ve el desfile desde la plaza: espera para entrar.
    ("SPAWN_EXECUTOR 0, .player_spawn_sw", "SPAWN_EXECUTOR 0, .claire_espera"),
    # El desfile de María, que no toca, es ahora el suyo.
    ("BRANCH_U8_VAR_WITHIN_RANGE 0, 0, gFlowerFestivalGoddess, .after_choose_maria",
     "BRANCH_U8_VAR_WITHIN_RANGE 5, 5, gFlowerFestivalGoddess, .claire_desfile"),
    # El alcalde: antes de preguntarle si quiere bailar con la Diosa, y antes de
    # que el rey ofrezca cambiar de pareja.
    ("BRANCH_U8_VAR_WITHIN_RANGE 0, 0, gHarvestKing, .mayor_player_king_prompt",
     "BRANCH_U8_VAR_WITHIN_RANGE 5, 5, gFlowerFestivalGoddess, .claire_alcalde"),
]
# Al bailar con una chica que no es la Diosa salen el rey y la Diosa; con ella
# de Diosa, Basil y Lillia.
CAMBIOS += [(f"BRANCH_U8_VAR_WITHIN_RANGE {n}, {n}, gFlowerFestivalGoddess, .dance_{c}_goddess",
             f"BRANCH_U8_VAR_WITHIN_RANGE 5, 5, gFlowerFestivalGoddess, .dance_{c}_goddess")
            for n, c in enumerate(CHICAS)]

# Con ella echando flores: en vez de ver el desfile desde su sitio, entra.
CAMBIOS_PETALOS = [("SPAWN_EXECUTOR 0, .player_spawn_sw", "SPAWN_EXECUTOR 0, .claire_petalos")]

# Las flores de Karen: las de Ann (la misma fila) 96 más allá, que en la
# pantalla son 68 a la derecha y 48 hacia abajo. El tercer número es la
# profundidad: las de Ann van a 32, y en ese sitio de la fila se está unos 46 más
# cerca, así que van a 80 para salir por delante de ella, como las de las demás
# (hasta la 1.0.6 iban a 32 y salían por detrás).
FLORES_KAREN = "SET_COORDINATES 100, -32, 80"
# Las de Claire, en el mismo sitio, desde su guante.
FLORES_CLAIRE = "SET_COORDINATES 99, -30, 80"

DIOSA = """
; ===== Claire, la Diosa (herramientas/diosa_escena.py) =====

.claire_espera:
    SET_SPECIAL_BIT 4, flags
    EXECUTE_SUBROUTINE .setup_player
    SET_BEHAVIOR_FLAGS 0
    SET_COORDINATES -400, 0, 80
    SET_ASSET_ROTATION 6
    EXECUTE_SUBROUTINE .wait_loop

.claire_desfile:
    BRANCH_ON_SPECIAL_BIT 15, lifeEventBits[1], .claire_desfile_parejas
    SPAWN_EXECUTOR 5, .claire_karen
    SET_WAIT_FRAMES 40

.claire_desfile_parejas:
    SPAWN_EXECUTOR 3, .elli_enter
    SPAWN_EXECUTOR 4, .ann_enter
    SET_WAIT_FRAMES 40
    SPAWN_EXECUTOR 1, .maria_enter
    SPAWN_EXECUTOR 2, .popuri_enter
    SET_WAIT_FRAMES 100
    SET_OTHER_EXECUTOR_PTR 0, .claire_entra
    DEACTIVATE_SELF

.claire_karen:
    EXECUTE_SUBROUTINE .setup_karen
    SET_COORDINATES -288, 0, 64
    SET_ASSET_ROTATION 6
    ENTITY_WALK 144, DIRECTION_E, 2
    ENTITY_WALK 24, DIRECTION_NE, 2
    SET_ASSET_ROTATION 0
    SET_ENTITY_ANIMATION 76
    SET_WAIT_FRAMES 13
    SPAWN_EXECUTOR 29, .claire_flores_1
    SET_WAIT_FRAMES 19
    SPAWN_EXECUTOR 30, .claire_flores_2
    WAIT_ENTITY_ANIMATION
    SET_ENTITY_DIRECTIONAL_ANIMATION 0
    EXECUTE_SUBROUTINE .karen_wait_loop

.claire_flores_1:
@FLORES 169, KAREN@

.claire_flores_2:
@FLORES 170, KAREN@

.claire_entra:
    SET_COORDINATES -288, 0, 80
    SET_ASSET_ROTATION 6
    SET_ENTITY_DIRECTIONAL_ANIMATION PLAYER_ANIMATION_WALKING_DIRECTIONAL
    SET_FRAME_DELTA 2, 0, 0, 128
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_DANCE_6
    WAIT_ENTITY_ANIMATION
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_DANCE_7
    SET_WAIT_FRAMES 30
    UPDATE_GLOBAL_RGBA 0, 0, 0, 0, 8
    WAIT_RGBA_FINISHED
    SET_COORDINATES -176, 0, -24
    SET_ENTITY_DIRECTIONAL_ANIMATION PLAYER_ANIMATION_STANDING_DIRECTIONAL
    SET_ASSET_ROTATION 6
    EXECUTE_SUBROUTINE .player_post_intro_walk

.claire_alcalde:
    INIT_MESSAGE_BOX_TYPE1 0, FLOWER_FESTIVAL_TEXT_INDEX, 1
    EXECUTE_SUBROUTINE .mayor_talk_done
"""

# Los pasos, para acabar justo donde el juego pone a quien juega (32, 32): 145
# de 2 y 22 en diagonal. Las chicas llegan de una en una cada 8 fotogramas, y con
# los dos que espera al principio (la pantalla está negra) ella llega 8 después de
# Ann. El gesto va al ritmo del de ellas: coger las flores, 8; el brazo, 4; echar,
# 4; el brazo, 4; y otra vez 8, 4 y 12. Cada animación del chico es un fotograma,
# que los dibujos los pone granjera.c.
PETALOS = """
; ===== Claire, con las chicas (herramientas/diosa_escena.py) =====

.claire_petalos:
    EXECUTE_SUBROUTINE .setup_player
    SET_BEHAVIOR_FLAGS 0
    SET_ENTITY_NON_COLLIDABLE
    SET_COORDINATES -289, 0, 63
    SET_ASSET_ROTATION 6
    SET_WAIT_FRAMES 2
    ENTITY_WALK 146, DIRECTION_E, 2
    ENTITY_WALK 22, DIRECTION_NE, 2
    SET_COORDINATES 32, 0, 32
    SET_ASSET_ROTATION 0
    SET_SPECIAL_BIT 5, flags
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_CROUCHING_2_SW
    SET_WAIT_FRAMES 8
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_LOOKING_UP_1_SW
    SET_WAIT_FRAMES 4
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_CROUCHING_1_SW
    SPAWN_EXECUTOR 29, .claire_flores_1
    SET_WAIT_FRAMES 4
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_LOOKING_UP_1_SW
    SET_WAIT_FRAMES 4
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_CROUCHING_2_SW
    SET_WAIT_FRAMES 8
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_LOOKING_UP_1_SW
    SET_WAIT_FRAMES 4
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_CROUCHING_1_SW
    SPAWN_EXECUTOR 30, .claire_flores_2
    SET_WAIT_FRAMES 8
    SET_ENTITY_ANIMATION PLAYER_ANIMATION_LOOKING_UP_1_SW
    SET_WAIT_FRAMES 4
    SET_ENTITY_DIRECTIONAL_ANIMATION PLAYER_ANIMATION_STANDING_DIRECTIONAL
    SET_WAIT_FRAMES 2
    CLEAR_SPECIAL_BIT 5, flags
    EXECUTE_SUBROUTINE .player_spawn_sw

.claire_flores_1:
@FLORES 169, CLAIRE@

.claire_flores_2:
@FLORES 170, CLAIRE@
"""


def flores(texto, sprite, sitio):
    """Las flores de Ann (.balloon_spr_21) con otro sprite y en otro sitio."""
    m = re.search(r"^\.balloon_spr_21:\n((?:    .*\n)+)", texto, re.M)
    cuerpo = m[1].rstrip("\n")
    assert cuerpo.count("DMA_SPRITE 161,") == 1 and cuerpo.count("SET_COORDINATES 32, 16, 32") == 1
    return cuerpo.replace("DMA_SPRITE 161,", f"DMA_SPRITE {sprite},").replace("SET_COORDINATES 32, 16, 32", sitio)


def con_claire(texto, cambios, nuevo):
    """La escena del juego con los cambios y lo nuevo detrás."""
    for sprite in (169, 170):
        for quien, sitio in (("KAREN", FLORES_KAREN), ("CLAIRE", FLORES_CLAIRE)):
            nuevo = nuevo.replace(f"@FLORES {sprite}, {quien}@", flores(texto, sprite, sitio))
    assert "@" not in nuevo
    for antes, ahora in cambios:
        assert len(re.findall(rf"^    {re.escape(antes)}$", texto, re.M)) == 1, antes
        texto = re.sub(rf"^    {re.escape(antes)}$", "    " + ahora, texto, flags=re.M)
    return texto.rstrip("\n") + "\n" + nuevo


def ensamblar(decomp, texto, carpeta, sitio=None, etiqueta=None):
    """Los bytes de la escena y las reubicaciones. Con sitio, lo que va detrás
    de la etiqueta (incluida) empieza en ese sitio."""
    inc = []
    for d in ("src/buffers", "src/game", "src/assetIndices", "src/data/animation/entityAnimationScripts",
              "include", "src", os.path.dirname(ORIGEN)):
        inc += ["-I", os.path.join(decomp, d)]
    pre = subprocess.run(["cpp", "-P", "-x", "c"] + inc + ["-"], input=texto, check=True,
                         capture_output=True, text=True).stdout
    s = os.path.join(carpeta, "banco.s")
    subprocess.run([sys.executable, "-B", "-m", "libhm64.cutscenes.transpiler", "-", "-n", "flowerFestival", "-o", s],
                   input=pre, check=True, text=True, cwd=carpeta,
                   env=dict(os.environ, PYTHONPATH=os.path.join(decomp, "tools")))
    t = open(s).read()
    t = re.sub(r"^(\s*)\.half\b", r"\1.2byte", t, flags=re.M)
    if sitio is not None:
        t, n = re.subn(rf"^(\.L_{etiqueta}:)", rf".org {sitio:#x}, 0\n\1", t, flags=re.M)
        assert n == 1
    open(s, "w").write(t)
    o, b = os.path.join(carpeta, "banco.o"), os.path.join(carpeta, "banco.bin")
    subprocess.run([f"{LLVM}/clang", "--target=mips-linux-gnu", "-march=mips3", "-mno-abicalls", "-fno-pic",
                    "-c", "-x", "assembler", s, "-o", o], check=True)
    subprocess.run([f"{LLVM}/llvm-objcopy", "-O", "binary", "--only-section=.data", o, b], check=True)
    relocs, seccion = [], None
    for linea in subprocess.run([f"{LLVM}/llvm-readelf", "-r", "-W", o], check=True, capture_output=True,
                                text=True).stdout.splitlines():
        m = re.match(r"Relocation section '(\S+)'", linea)
        if m:
            seccion = m[1]
            continue
        m = re.match(r"\s*([0-9a-f]+)\s+[0-9a-f]+\s+(R_MIPS_\w+)\s+([0-9a-f]+)\s+(\S+)", linea)
        if m:
            assert seccion == ".rel.data" and m[2] == "R_MIPS_32", linea
            relocs.append((int(m[1], 16), m[4]))
    datos = bytearray(open(b, "rb").read())
    sim = {}
    for linea in open(SIMBOLOS):
        linea = linea.split("#")[0].strip()
        if linea:
            n, v = linea.split("=")
            sim[n.strip()] = int(v, 16)
    for off, nombre in relocs:
        valor = VRAM if nombre == ".data" else sim[nombre]
        struct.pack_into(">I", datos, off, (struct.unpack_from(">I", datos, off)[0] + valor) & 0xFFFFFFFF)
    return datos


def trozo(decomp, texto, igual, cambios, nuevo, etiqueta):
    """Lo nuevo (ya en su sitio) y los números de 16 bits que cambian en la
    escena del juego: (dónde, el que tenía, el nuestro)."""
    with tempfile.TemporaryDirectory() as carpeta:
        datos = ensamblar(decomp, con_claire(texto, cambios, nuevo), carpeta, SITIO, etiqueta)
    assert not any(datos[len(igual):SITIO]), "hay algo entre la escena del juego y lo nuestro"
    nuestro = bytes(datos[SITIO:])
    nuestro += bytes(-len(nuestro) % 8)
    assert SITIO + len(nuestro) <= TOPE, hex(len(nuestro))
    n16 = lambda d, i: struct.unpack_from(">H", d, i)[0]
    return nuestro, [(i, n16(igual, i), n16(datos, i)) for i in range(0, len(igual), 2) if datos[i:i + 2] != igual[i:i + 2]]


def main():
    raiz = os.path.dirname(AQUI)
    decomp = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(raiz, "mod", "hm64-decomp")
    salida = sys.argv[2] if len(sys.argv) > 2 else os.path.join(raiz, "mod", "src", "diosa_escena.h")
    with open(os.path.join(decomp, "baserom.us.z64"), "rb") as f:
        f.seek(ROM_INI)
        original = f.read(ROM_FIN - ROM_INI)
    texto = open(os.path.join(decomp, ORIGEN), encoding="utf-8").read()
    with tempfile.TemporaryDirectory() as carpeta:
        igual = ensamblar(decomp, texto, carpeta)
    assert igual == original[:len(igual)] and not any(original[len(igual):]), "la escena sin tocar no es la de la ROM"
    print(f"escena del juego idéntica a la ROM ({len(igual):#x} bytes)")

    lineas = [
        "// Generado por herramientas/diosa_escena.py. No editar a mano.",
        "//",
        "// Lo que la Fiesta de las Flores (escena 950) tiene de más con Claire: un",
        "// trozo que va detrás de la escena del juego y los números de esta que cambian",
        "// para llegar a él (con el que tenían, que se comprueba). Lo pone diosa.c, en",
        "// la memoria del juego.",
        "",
        f"#define DIOSA_ESCENA_SITIO {SITIO:#x}",
        "",
        "typedef struct { u16 sitio; u16 antes; u16 ahora; } DiosaCambio;",
    ]
    for nombre, que, cambios, nuevo, etiqueta in (
            ("diosa_escena", "Claire es la Diosa.", CAMBIOS, DIOSA, "claire_espera"),
            ("petalos_escena", "La Diosa es una de las chicas y Claire echa flores con las demás.",
             CAMBIOS_PETALOS, PETALOS, "claire_petalos")):
        nuestro, numeros = trozo(decomp, texto, igual, cambios, nuevo, etiqueta)
        may = nombre.upper()
        lineas += ["", f"// {que}", f"#define {may}_TAM {len(nuestro):#x}", f"#define {may}_CAMBIOS {len(numeros)}", "",
                   f"static const u8 {nombre}[{may}_TAM] __attribute__((aligned(8))) = {{"]
        for i in range(0, len(nuestro), 16):
            lineas.append("    " + ", ".join(f"0x{x:02X}" for x in nuestro[i:i + 16]) + ",")
        lineas += ["};", "", f"static const DiosaCambio {nombre}_cambios[{may}_CAMBIOS] = {{"]
        lineas += [f"    {{ {s:#x}, {a:#x}, {v:#x} }}," for s, a, v in numeros]
        lineas.append("};")
        print(f"{nombre}: {len(nuestro):#x} bytes nuevos en {SITIO:#x} ({VRAM + SITIO:#x} a {VRAM + SITIO + len(nuestro):#x}); "
              f"cambian en la del juego {[hex(s) for s, _, _ in numeros]}")
    with open(salida, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lineas) + "\n")
    print("escrito", salida)


if __name__ == "__main__":
    main()
