# Farm Girl (Back to Nature)

**English** · [Español](README.es.md)

A mod for **Harvest Moon 64: Recompiled** that lets you play as **Claire**, the farm girl from **Harvest Moon: Back to Nature** (the girl's game in *Harvest Moon: Boy & Girl* for PSP), instead of the boy.

Version 1.0.8 · by RodoLy · [What's new](CHANGELOG.md)

> [!NOTE]
> **This mod was made with the help of AI.** I directed it and supervised every step: what to do, how it should look, testing it on my own PC and deciding what stays. If you don't like that it was made with AI's help, that's fine: just don't use it.

<table>
  <tr>
    <td width="33%" valign="top"><img src="images/boy_or_girl.png" alt="A new game asks who you are"><br><sub>A new game asks who you are</sub></td>
    <td width="33%" valign="top"><img src="images/farm_watering_can.png" alt="Watering the field"><br><sub>Watering the field</sub></td>
    <td width="33%" valign="top"><img src="images/horse.png" alt="Riding the horse"><br><sub>Riding the horse</sub></td>
  </tr>
</table>

## Features

- **Her own sprites in all 8 directions**, from Back to Nature: walking, running, every tool, the animals, fishing, riding the horse, swimming, eating, sleeping, the wedding in her white dress, and more. When Back to Nature has no drawing for a pose, it is put together from pieces of her original sprites.
- **Boy or girl:** a new game asks "Are you a boy or a girl?". If you pick the boy, he stays as in the original game. Your choice is kept in your save file.
- **Text for a girl:** 159 messages that called the player a boy (Brother, he, guy, King...) refer to a girl instead. You can switch back to the original text in the options.
- **Goddess of the Flower Festival:** from her second spring, with 100 friendship (of 255) with the Mayor, Basil and Lillia, Claire is on the ballot under the name you gave her. If she is chosen, she walks the parade in her festival costume and picks who to dance with, and everyone at the festival congratulates her with lines from the game. If not, she comes in with the other girls, throwing flowers.
- **Her seed bag:** the fuchsia one from Back to Nature.

To marry Harris, Gray, Jeff, Cliff or Kai, see my other mod, [Bachelors](https://github.com/RodoLy/HarvestMoon64BachelorsMod). Each one works alone, and they work together.

## Screenshots

<table>
  <tr>
    <td width="33%" valign="top"><img src="images/goddess_announcement.png" alt="The Mayor announces that Claire is the Goddess"><br><sub>The Mayor announces that Claire is the Goddess</sub></td>
    <td width="33%" valign="top"><img src="images/goddess_parade.png" alt="Claire in the parade"><br><sub>Claire in the parade</sub></td>
    <td width="33%" valign="top"><img src="images/goddess_choose_partner.png" alt="She asks Kai to dance (with Bachelors)"><br><sub>She asks Kai to dance (with Bachelors)</sub></td>
  </tr>
  <tr>
    <td width="33%" valign="top"><img src="images/goddess_dance_09.png" alt="The dance in her costume (with Bachelors)"><br><sub>The dance in her costume (with Bachelors)</sub></td>
    <td width="33%" valign="top"><img src="images/petals.png" alt="When Maria is the Goddess, Claire throws flowers with the other girls"><br><sub>When Maria is the Goddess, Claire throws flowers with the other girls</sub></td>
    <td width="33%" valign="top"><img src="images/cliff_8_wedding.png" alt="Her wedding dress (marrying Cliff, with Bachelors)"><br><sub>Her wedding dress (marrying Cliff, with Bachelors)</sub></td>
  </tr>
</table>

## Installation

You need Harvest Moon 64: Recompiled 1.0.0 or newer. The same `.nrm` file is for every system the game runs on.

1. Get `hm64_granjera_btn.nrm` from [Releases](https://github.com/RodoLy/HarvestMoon64FarmGirlMod/releases), or [build it](#building).
2. In the game, open **Mods**, click **Install Mods** and choose the file.
3. Make sure **Farm Girl (Back to Nature)** is enabled.
4. Start a new game and choose the girl, or load one of your saves. Saves made before installing the mod load with the girl.

**Option, in the Mods menu:** *Text*, Female (default) or Original. It takes effect from the next message.

**To remove it**, disable it in the Mods menu. The game shows the boy again and your save keeps working.

## Building

Apart from the screenshots, no ROM, sprite or scene from the games is in this repository. You make those files from your own copies of Harvest Moon 64 (USA) and Harvest Moon: Boy & Girl (PSP, USA).

You need Linux or WSL with Python 3, `make`, LLVM/Clang 18 and `RecompModTool` from [N64Recomp](https://github.com/N64Recomp/N64Recomp).

```sh
git clone --recurse-submodules https://github.com/RodoLy/HarvestMoon64FarmGirlMod
cd HarvestMoon64FarmGirlMod
cp /path/to/your/rom.z64 mod/hm64-decomp/baserom.us.z64
python3 herramientas/iso9660.py /path/to/boy_and_girl.iso extract tmp/iso /PSP_GAME/USRDIR/GIRL_FILE.BIN
bash herramientas/generar.sh tmp/iso/PSP_GAME/USRDIR/GIRL_FILE.BIN
cd mod
make
RecompModTool mod.toml build
```

If LLVM 18 is not in `/usr/lib/llvm-18/bin`, set `LLVM` to its folder. The code comments are in Spanish.

| Folder | What it has |
|---|---|
| `mod/src` | The mod: `granjera.c` (sprites and text), `eleccion.c` (boy or girl), `diosa.c` (Flower Festival) |
| `herramientas` | The programs that make the sprite and scene files |

## Credits and license

- Claire's sprites come from *Harvest Moon: Back to Nature* / *Harvest Moon: Boy & Girl*.
- [HM64RecompModTemplate](https://github.com/HarvestMoon64Recomp/HM64RecompModTemplate) and [HarvestMoon64RecompSyms](https://github.com/HarvestMoon64Recomp/HarvestMoon64RecompSyms).
- [hm64-decomp](https://github.com/harvestwhisperer/hm64-decomp), the Harvest Moon 64 decompilation.

The code is under the [GPL 3.0](LICENSE), like the template. The license covers this repository's code only, not the games or anything taken from them. Harvest Moon 64 and Harvest Moon: Back to Nature belong to their respective owners. This is a fan-made mod and is not affiliated with them.
