"""Lector mínimo de ISO9660 (UMD de PSP) con la biblioteca estándar.

Uso:
  python3 iso9660.py <iso> list
  python3 iso9660.py <iso> extract <destino> [prefijo]
"""
import struct
import sys
from pathlib import Path

SECTOR = 2048


def read_dir(f, lba, size, path, out):
    f.seek(lba * SECTOR)
    data = f.read(size)
    pos = 0
    while pos < len(data):
        rec_len = data[pos]
        if rec_len == 0:
            pos = (pos // SECTOR + 1) * SECTOR
            continue
        rec = data[pos:pos + rec_len]
        ext_lba = struct.unpack_from("<I", rec, 2)[0]
        ext_size = struct.unpack_from("<I", rec, 10)[0]
        flags = rec[25]
        name_len = rec[32]
        name = rec[33:33 + name_len]
        pos += rec_len
        if name in (b"\x00", b"\x01"):
            continue
        name = name.decode("ascii", "replace").split(";")[0]
        full = f"{path}/{name}"
        if flags & 2:
            read_dir(f, ext_lba, ext_size, full, out)
        else:
            out.append((full, ext_lba, ext_size))


def walk(iso):
    with open(iso, "rb") as f:
        f.seek(16 * SECTOR)
        pvd = f.read(SECTOR)
        root = pvd[156:156 + 34]
        lba = struct.unpack_from("<I", root, 2)[0]
        size = struct.unpack_from("<I", root, 10)[0]
        out = []
        read_dir(f, lba, size, "", out)
        return out


def main():
    iso, cmd = sys.argv[1], sys.argv[2]
    files = walk(iso)
    if cmd == "list":
        for name, lba, size in sorted(files, key=lambda t: -t[2]):
            print(f"{size:>11} {lba:>8} {name}")
    elif cmd == "extract":
        dest = Path(sys.argv[3])
        prefix = sys.argv[4] if len(sys.argv) > 4 else ""
        with open(iso, "rb") as f:
            for name, lba, size in files:
                if not name.startswith(prefix):
                    continue
                target = dest / name.lstrip("/")
                target.parent.mkdir(parents=True, exist_ok=True)
                f.seek(lba * SECTOR)
                target.write_bytes(f.read(size))
        print("extraído")


if __name__ == "__main__":
    main()
