"""Vuelca las animaciones del jugador de HM64 con su nombre de la decomp.

Cada animación: lista de fotogramas; cada fotograma, lista de trozos
(índice de spritesheet, ancla x, ancla y, campo "unused").

Uso: python3 hm64_animaciones.py <baserom.us.z64> <decomp> <salida.json>
"""
import json
import re
import struct
import sys
from pathlib import Path


def main():
    rom_path, decomp, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    sys.path.insert(0, str(decomp / "tools"))
    from libhm64.common import rom
    from libhm64.sprites import addresses
    rom.set_rom_path(rom_path)
    data = rom_path.read_bytes()
    info = addresses.get_sprite_by_label("player")
    assets = addresses.get_asset_offsets(info.addr_index)
    anim_offs = addresses.get_animation_offsets(info.addr_base, assets)
    base = info.addr_base + assets[2]

    labels = {}
    hdr = decomp / "src/data/animation/entityAnimationScripts/animationLabels/player.h"
    for m in re.finditer(r"#define PLAYER_ANIMATION_(\w+)\s+(\d+)", hdr.read_text()):
        if not m.group(1).endswith("DIRECTIONAL"):
            labels.setdefault(int(m.group(2)), m.group(1))

    # Scripts de animación del jugador (ROM 0xF4B50, 0x580 bytes, u16 BE):
    # índice de animación | tipo (0x2000 bucle, 0x4000 destruir) | 0x8000 espejo.
    scripts = []
    for k in range(0x580 // 2):
        v = struct.unpack_from(">H", data, 0xF4B50 + k * 2)[0]
        scripts.append({"label": k, "name": labels.get(k, str(k)), "anim": v & 0x1FFF,
                        "loop": bool(v & 0x2000), "destroy": bool(v & 0x4000), "flip": bool(v & 0x8000)})

    anims = []
    for i in range(len(anim_offs) - 1):
        a = base + anim_offs[i]
        n = struct.unpack_from("<H", data, a + 4)[0]
        p = a + 8
        frames = []
        for _ in range(n):
            cnt, dur, aud = struct.unpack_from("<HBB", data, p)
            p += 4
            parts = []
            for _ in range(cnt):
                idx, unused, ax, ay = struct.unpack_from("<HHhh", data, p)
                parts.append([idx, ax, ay, unused])
                p += 8
            frames.append({"dur": dur, "parts": parts})
        anims.append({"i": i, "name": labels.get(i, str(i)), "off": anim_offs[i], "frames": frames})
    out.write_text(json.dumps({"scripts": scripts, "anims": anims}, indent=0))
    print(len(anims), "animaciones")


if __name__ == "__main__":
    main()
