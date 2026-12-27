"""Recorre los grupos gráficos de GIRL_FILE.BIN (Harvest Moon: Boy & Girl, PSP).

Formato visto hasta ahora (datos heredados de PS1, VRAM de 1024x512 en 16 bits):
  grupo:   u8 0x0d, u8 0x10, u16 número de elementos
  elemento: u32 (tamaño:24 | tipo:8), rect VRAM (x, y, w, h en u16; w en
            unidades de 16 bits), y luego `tamaño` bytes de datos (alineado a 4)
    tipo 6: datos crudos (paletas CLUT)
    tipo 1: RLE: n < 0x80 repite el siguiente byte n veces;
            n >= 0x80 copia 256 - n bytes literales
    tipo 0: compresión aún desconocida

Uso: python3 bg_groups.py <GIRL_FILE.BIN> [inicio] [fin]
"""
import collections
import struct
import sys


def parse_group(d, pos):
    if d[pos] != 0x0D or d[pos + 1] != 0x10:
        return None
    count = struct.unpack_from("<H", d, pos + 2)[0]
    p = pos + 4
    items = []
    for _ in range(count):
        if p + 12 > len(d):
            return None
        word = struct.unpack_from("<I", d, p)[0]
        size, typ = word & 0xFFFFFF, word >> 24
        x, y, w, h = struct.unpack_from("<4H", d, p + 4)
        if size > 0x100000 or x >= 1024 or y >= 512 or w == 0 or h == 0:
            return None
        items.append((p, typ, size, x, y, w, h))
        p += 12 + size
        p = (p + 3) & ~3
    return items, p


def main():
    d = open(sys.argv[1], "rb").read()
    start = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0
    end = int(sys.argv[3], 0) if len(sys.argv) > 3 else len(d)
    types = collections.Counter()
    groups = 0
    bad = 0
    pos = start
    while pos < end:
        if d[pos] == 0x0D and d[pos + 1] == 0x10:
            r = parse_group(d, pos)
            if r:
                groups += 1
                for it in r[0]:
                    types[it[1]] += 1
                if groups <= 5:
                    print(f"grupo {pos:#x}: {len(r[0])} elementos, fin {r[1]:#x}")
                    for it in r[0][:6]:
                        print("   ", f"off={it[0]:#x} tipo={it[1]} tam={it[2]:#x} rect=({it[3]},{it[4]},{it[5]},{it[6]})")
            else:
                bad += 1
        pos += 0x800
    print("grupos:", groups, "fallidos:", bad, "tipos:", dict(types))


if __name__ == "__main__":
    main()
