# Farm Girl (Back to Nature)

[English](README.md) · **Español**

Un mod para **Harvest Moon 64: Recompiled** con el que juegas con **Claire**, la granjera de **Harvest Moon: Back to Nature** (el juego de la chica de *Harvest Moon: Boy & Girl* para PSP), en lugar del chico.

Versión 1.1.0 · por RodoLy · [Novedades](CHANGELOG.md) (en inglés)

> [!NOTE]
> **Sobre la IA.** Para hacer este mod me ayudé de la IA, pero no lo hizo todo ella. La idea y las decisiones son mías, y supervisé todo el trabajo: revisé cómo se ve y se mueve Claire, pedí cambios cuando algo no me convencía y probé el mod en el juego, en mi propia PC. Los dibujos de Claire son de Back to Nature; no los generó una IA.
>
> Sé que la IA es un tema delicado para mucha gente, y lo respeto. Por eso lo digo aquí, para que decidas tú si usarlo o no. Gracias por pasarte a verlo.

<table>
  <tr>
    <td width="33%" valign="top"><img src="images/boy_or_girl.png" alt="Al empezar una partida, eliges quién eres"><br><sub>Al empezar una partida, eliges quién eres</sub></td>
    <td width="33%" valign="top"><img src="images/farm_watering_can.png" alt="Regando el campo"><br><sub>Regando el campo</sub></td>
    <td width="33%" valign="top"><img src="images/horse.png" alt="A caballo"><br><sub>A caballo</sub></td>
  </tr>
</table>

## Qué hace

- **Sus propios dibujos en las 8 direcciones**, de Back to Nature: andar, correr, todas las herramientas, los animales, pescar, montar a caballo, nadar, comer, dormir, la boda con su vestido blanco y más. Cuando Back to Nature no tiene un dibujo para una pose, se monta con piezas de sus dibujos originales.
- **Chico o chica:** al empezar una partida nueva, el juego pregunta «Are you a boy or a girl?». Si eliges el chico, sale igual que en el juego original. Lo que elijas se guarda en la partida.
- **Textos para una chica:** 159 mensajes que trataban al protagonista como chico (Brother, he, guy, King...) la tratan como chica. En las opciones puedes volver a los originales. Los textos siguen en inglés.
- **Diosa de la Fiesta de las Flores:** desde su segunda primavera, con 100 de amistad (de 255) con el alcalde, Basil y Lillia, Claire sale en la votación con el nombre que le pusiste. Si le toca, desfila con su traje y elige con quién bailar, y todos los de la fiesta la felicitan con frases del juego. Si no, entra con las demás chicas echando flores.
- **Su bolsa de semillas:** la fucsia de Back to Nature.

Para casarte con Harris, Gray, Jeff, Cliff o Kai está mi otro mod, [Bachelors](https://github.com/RodoLy/HarvestMoon64BachelorsMod). Cada uno funciona solo, y también juntos.

## Capturas

<table>
  <tr>
    <td width="33%" valign="top"><img src="images/goddess_announcement.png" alt="El alcalde anuncia que Claire es la Diosa"><br><sub>El alcalde anuncia que Claire es la Diosa</sub></td>
    <td width="33%" valign="top"><img src="images/goddess_parade.png" alt="Claire en el desfile"><br><sub>Claire en el desfile</sub></td>
    <td width="33%" valign="top"><img src="images/goddess_choose_partner.png" alt="Le pide bailar a Kai (con Bachelors)"><br><sub>Le pide bailar a Kai (con Bachelors)</sub></td>
  </tr>
  <tr>
    <td width="33%" valign="top"><img src="images/goddess_dance_09.png" alt="El baile con su traje (con Bachelors)"><br><sub>El baile con su traje (con Bachelors)</sub></td>
    <td width="33%" valign="top"><img src="images/petals.png" alt="Cuando la Diosa es Maria, Claire echa flores con las demás chicas"><br><sub>Cuando la Diosa es Maria, Claire echa flores con las demás chicas</sub></td>
    <td width="33%" valign="top"><img src="images/cliff_8_wedding.png" alt="Su vestido de boda (se casa con Cliff, con Bachelors)"><br><sub>Su vestido de boda (se casa con Cliff, con Bachelors)</sub></td>
  </tr>
</table>

## Instalación

Necesitas Harvest Moon 64: Recompiled 1.0.0 o posterior. El mismo archivo `.nrm` vale para todos los sistemas en los que funciona el juego.

1. Consigue `hm64_granjera_btn.nrm` en [Releases](https://github.com/RodoLy/HarvestMoon64FarmGirlMod/releases) o [compílalo](#compilar).
2. En el juego, abre **Mods**, pulsa **Install Mods** y elige el archivo.
3. Comprueba que **Farm Girl (Back to Nature)** está activado.
4. Empieza una partida nueva y elige la chica. Las partidas empezadas sin el mod siguen como en el juego original, con el chico.

**Opción, en el menú de mods:** *Text*, Female (por defecto, en femenino) u Original. Vale desde el siguiente mensaje.

**Para quitarlo**, desactívalo en el menú de mods. Vuelve a salir el chico y la partida sigue funcionando. Si lo activas otra vez, en esa partida vuelve la chica.

## Compilar

Aparte de las capturas, en este repositorio no hay ninguna ROM, ningún dibujo ni ninguna escena de los juegos. Esos archivos los generas con tus propias copias de Harvest Moon 64 (USA) y Harvest Moon: Boy & Girl (PSP, USA).

Necesitas Linux o WSL con Python 3, `make`, LLVM/Clang 18 y `RecompModTool`, de [N64Recomp](https://github.com/N64Recomp/N64Recomp).

```sh
git clone --recurse-submodules https://github.com/RodoLy/HarvestMoon64FarmGirlMod
cd HarvestMoon64FarmGirlMod
cp /ruta/de/tu/rom.z64 mod/hm64-decomp/baserom.us.z64
python3 herramientas/iso9660.py /ruta/de/boy_and_girl.iso extract tmp/iso /PSP_GAME/USRDIR/GIRL_FILE.BIN
bash herramientas/generar.sh tmp/iso/PSP_GAME/USRDIR/GIRL_FILE.BIN
cd mod
make
RecompModTool mod.toml build
```

Si LLVM 18 no está en `/usr/lib/llvm-18/bin`, pon su carpeta en `LLVM`.

| Carpeta | Qué tiene |
|---|---|
| `mod/src` | El mod: `granjera.c` (dibujos y textos), `eleccion.c` (chico o chica), `diosa.c` (Fiesta de las Flores) |
| `herramientas` | Los programas que generan los dibujos y las escenas |

## Créditos y licencia

- Los dibujos de Claire son de *Harvest Moon: Back to Nature* / *Harvest Moon: Boy & Girl*.
- [HM64RecompModTemplate](https://github.com/HarvestMoon64Recomp/HM64RecompModTemplate) y [HarvestMoon64RecompSyms](https://github.com/HarvestMoon64Recomp/HarvestMoon64RecompSyms).
- [hm64-decomp](https://github.com/harvestwhisperer/hm64-decomp), la decompilación de Harvest Moon 64.

El código va con la [GPL 3.0](LICENSE), como la plantilla. La licencia cubre solo el código de este repositorio, no los juegos ni nada sacado de ellos. Harvest Moon 64 y Harvest Moon: Back to Nature pertenecen a sus respectivos dueños. Este es un mod hecho por fans y no tiene relación con ellos.
