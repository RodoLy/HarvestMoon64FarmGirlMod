"""Vuelca los fotogramas del jugador de Harvest Moon 64 a PNG sin dependencias.

Usa las tablas de direcciones de la decomp (tools/libhm64), que solo necesitan
la biblioteca estándar. Escribe:
  salida/NNN.png        cada fotograma en RGBA
  salida/frames.csv     índice, ancho, alto, formato, paleta
  salida/hoja.png       todos los fotogramas en una cuadrícula

Uso: python3 hm64_dump_player.py <decomp> <baserom.us.z64> <salida> [etiqueta]
"""
import csv
import struct
import sys
import zlib
from pathlib import Path


def write_png(path, width, height, rgba_rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rgba_rows)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def rgba5551(v):
    r = (v >> 11) & 0x1F
    g = (v >> 6) & 0x1F
    b = (v >> 1) & 0x1F
    a = v & 1
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2, 255 if a else 0)


def decode_ci(data, width, height, fmt, palette):
    rows = []
    if fmt == "ci4":
        stride = (width + 1) // 2
        for y in range(height):
            row = bytearray()
            for x in range(width):
                byte = data[y * stride + x // 2] if y * stride + x // 2 < len(data) else 0
                idx = (byte >> 4) if x % 2 == 0 else (byte & 0xF)
                row += bytes(palette[idx] if idx < len(palette) else (0, 0, 0, 0))
            rows.append(row)
    else:
        for y in range(height):
            row = bytearray()
            for x in range(width):
                i = y * width + x
                idx = data[i] if i < len(data) else 0
                row += bytes(palette[idx] if idx < len(palette) else (0, 0, 0, 0))
            rows.append(row)
    return rows


def main():
    decomp, rom_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    label = sys.argv[4] if len(sys.argv) > 4 else "player"
    sys.path.insert(0, str(decomp / "tools"))
    from libhm64.common import rom
    from libhm64.sprites import addresses

    rom.set_rom_path(rom_path)
    info = addresses.get_sprite_by_label(label)
    base = info.addr_base
    sheet_offsets = addresses.get_spritesheet_offsets(info)
    asset_offsets = addresses.get_asset_offsets(info.addr_index)

    count = len(sheet_offsets) - 1
    while count > 0 and sheet_offsets[count] == 0:
        count -= 1
    s2p_size = asset_offsets[4] - asset_offsets[3]
    if s2p_size > 4:
        count = min(count, s2p_size - 4)
    s2p = addresses.get_sprite_to_palette_map(base, asset_offsets, count)

    pal_base = base + asset_offsets[1]
    pal_count = rom.read_u32_be(pal_base) // 4
    pal_offs = [rom.read_u32_be(pal_base + i * 4) for i in range(pal_count)]
    palettes = {}
    for i in range(len(pal_offs) - 1):
        start, end = pal_base + pal_offs[i] + 4, pal_base + pal_offs[i + 1] - 4
        if end > start:
            raw = rom.read_bytes(start, end)
            palettes[i] = [rgba5551(struct.unpack(">H", raw[j:j + 2])[0]) for j in range(0, len(raw) - 1, 2)]

    out.mkdir(parents=True, exist_ok=True)
    frames = []
    for idx in range(count):
        off, nxt = sheet_offsets[idx], sheet_offsets[idx + 1]
        if off == nxt:
            continue
        addr = base + off
        flags = rom.read_u8(addr + 3)
        w, h = rom.read_s16_le(addr + 4), rom.read_s16_le(addr + 6)
        if w <= 0 or h <= 0:
            continue
        fmt = "ci4" if flags == 0x10 else "ci8"
        data = rom.read_bytes(addr + 8, base + nxt)
        pal = s2p[idx] if idx < len(s2p) else 0
        rows = decode_ci(data, w, h, fmt, palettes.get(pal, []))
        write_png(out / f"{idx:03d}.png", w, h, rows)
        frames.append((idx, w, h, fmt, pal, len(data), rows))

    with open(out / "frames.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["indice", "ancho", "alto", "formato", "paleta", "bytes"])
        for fr in frames:
            wr.writerow(fr[:6])

    # Hoja de contacto
    cw = max(fr[1] for fr in frames) + 2
    ch = max(fr[2] for fr in frames) + 2
    cols = 16
    nrows = (len(frames) + cols - 1) // cols
    W, H = cols * cw, nrows * ch
    canvas = [bytearray(b"\x30\x30\x40\xff" * W) for _ in range(H)]
    for n, fr in enumerate(frames):
        ox, oy = (n % cols) * cw + 1, (n // cols) * ch + 1
        for y, row in enumerate(fr[6]):
            for x in range(fr[1]):
                px = row[x * 4:x * 4 + 4]
                if px[3]:
                    canvas[oy + y][(ox + x) * 4:(ox + x) * 4 + 4] = px
    write_png(out / "hoja.png", W, H, canvas)

    sizes = {}
    for fr in frames:
        sizes[(fr[1], fr[2], fr[3])] = sizes.get((fr[1], fr[2], fr[3]), 0) + 1
    print(f"{label}: {len(frames)} fotogramas, {len(palettes)} paletas")
    for k, v in sorted(sizes.items(), key=lambda kv: -kv[1])[:12]:
        print(f"  {k[0]}x{k[1]} {k[2]}: {v}")


if __name__ == "__main__":
    main()
