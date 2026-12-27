# Lee de la ROM un dibujo de un sprite de tipo 2 (índices de color y paleta).
# Uso como módulo: leer(etiqueta, n) -> (ancho, alto, indices, paleta_rgba)
import struct, sys
sys.path.insert(0, "herramientas")
sys.path.insert(0, "mod/hm64-decomp/tools")
from hm64_dump_player import rgba5551
from libhm64.common import rom
from libhm64.sprites import addresses

rom.set_rom_path("mod/hm64-decomp/baserom.us.z64")

def leer(etiqueta, n):
    info = addresses.get_sprite_by_label(etiqueta)
    base = info.addr_base
    hojas = addresses.get_spritesheet_offsets(info)
    recursos = addresses.get_asset_offsets(info.addr_index)
    s2p = addresses.get_sprite_to_palette_map(base, recursos, len(hojas) - 1)
    pal_base = base + recursos[1]
    npal = rom.read_u32_be(pal_base) // 4
    offs = [rom.read_u32_be(pal_base + i * 4) for i in range(npal)]
    p = s2p[n]
    ini, fin = pal_base + offs[p] + 4, pal_base + offs[p + 1] - 4
    raw = rom.read_bytes(ini, fin)
    paleta = [rgba5551(struct.unpack(">H", raw[j:j + 2])[0]) for j in range(0, len(raw) - 1, 2)]
    addr = base + hojas[n]
    flags = rom.read_u8(addr + 3)
    w, h = rom.read_s16_le(addr + 4), rom.read_s16_le(addr + 6)
    datos = rom.read_bytes(addr + 8, base + hojas[n + 1])
    idx = []
    if flags == 0x10:
        for y in range(h):
            for x in range(w):
                b = datos[(y * w + x) // 2]
                idx.append(b >> 4 if x % 2 == 0 else b & 0xF)
    else:
        idx = list(datos[:w * h])
    return w, h, idx, paleta, addr + 8, flags

if __name__ == "__main__":
    w, h, idx, pal, addr, flags = leer(sys.argv[1], int(sys.argv[2]))
    print("%dx%d flags %#x datos en ROM %#x" % (w, h, flags, addr))
    for i, c in enumerate(pal):
        print(" %X: %02X%02X%02X a%d" % (i, c[0], c[1], c[2], c[3]), end="")
    print()
    paso = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    for y in range(0, h, paso):
        print("%3d " % y + "".join("%X" % idx[y * w + x] for x in range(0, w, paso)))
