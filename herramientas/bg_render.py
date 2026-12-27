"""Saca a PNG las imágenes de los grupos gráficos de GIRL_FILE.BIN.

Cada imagen se colorea con la última paleta (tipo 6) vista antes en su grupo.
Escribe una hoja de contacto por grupo: <salida>/grupo_<offset>.png

Uso: python3 bg_render.py <GIRL_FILE.BIN> <salida> [inicio] [fin] [max_grupos]
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bg_groups import parse_group  # noqa: E402
from hm64_dump_player import write_png  # noqa: E402


def rle(s):
    out = bytearray()
    i = 0
    while i < len(s):
        n = s[i]
        i += 1
        if n < 0x80:
            out += bytes([s[i]]) * n
            i += 1
        else:
            k = 256 - n
            out += s[i:i + k]
            i += k
    return bytes(out)


def bgr555(v):
    r, g, b = v & 31, (v >> 5) & 31, (v >> 10) & 31
    a = 0 if v == 0 else 255
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2, a)


def decode_item(d, it):
    p, typ, size, x, y, w, h = it
    raw = d[p + 12:p + 12 + size]
    if typ in (0, 1):
        raw = rle(raw)
    return raw


def image_rows(pix, w_half, h, bpp, clut):
    rows = []
    if bpp == 4:
        width = w_half * 4
        for yy in range(h):
            row = bytearray()
            line = pix[yy * w_half * 2:(yy + 1) * w_half * 2]
            for b in line:
                for idx in (b & 0xF, b >> 4):
                    row += bytes(clut[idx] if idx < len(clut) else (255, 0, 255, 255))
            row += b"\0" * (width * 4 - len(row))
            rows.append(row)
    else:
        width = w_half * 2
        for yy in range(h):
            row = bytearray()
            line = pix[yy * width:(yy + 1) * width]
            for idx in line:
                row += bytes(clut[idx] if idx < len(clut) else (255, 0, 255, 255))
            row += b"\0" * (width * 4 - len(row))
            rows.append(row)
    return width, rows


def main():
    d = open(sys.argv[1], "rb").read()
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    start = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0
    end = int(sys.argv[4], 0) if len(sys.argv) > 4 else len(d)
    max_groups = int(sys.argv[5]) if len(sys.argv) > 5 else 10 ** 9
    done = 0
    pos = start
    while pos < end and done < max_groups:
        r = parse_group(d, pos) if d[pos] == 0x0D and d[pos + 1] == 0x10 else None
        if not r:
            pos += 4
            continue
        items, _ = r
        clut = []
        imgs = []
        for it in items:
            typ = it[1]
            data = decode_item(d, it)
            if typ == 6:
                clut = [bgr555(struct.unpack_from("<H", data, i)[0]) for i in range(0, len(data) - 1, 2)]
                continue
            if typ in (0, 4):
                bpp = 4
            elif typ in (1, 5):
                bpp = 8
            else:
                continue
            imgs.append(image_rows(data, it[5], it[6], bpp, clut))
        if imgs:
            cw = max(w for w, _ in imgs) + 2
            ch = max(len(rows) for _, rows in imgs) + 2
            cols = min(16, len(imgs))
            nrows = (len(imgs) + cols - 1) // cols
            W, H = cols * cw, nrows * ch
            canvas = [bytearray(b"\x30\x30\x40\xff" * W) for _ in range(H)]
            for n, (w, rows) in enumerate(imgs):
                ox, oy = (n % cols) * cw + 1, (n // cols) * ch + 1
                for yy, row in enumerate(rows):
                    for xx in range(w):
                        px = row[xx * 4:xx * 4 + 4]
                        if px[3]:
                            canvas[oy + yy][(ox + xx) * 4:(ox + xx) * 4 + 4] = px
            write_png(out / f"grupo_{pos:08x}.png", W, H, canvas)
            done += 1
        pos = r[1]
    print("grupos escritos:", done)


if __name__ == "__main__":
    main()
