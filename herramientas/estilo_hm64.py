"""Acerca un sprite de Back to Nature al estilo de los de Harvest Moon 64.

Los sprites de HM64 tienen el sombreado suave, en zonas amplias, y un
contorno oscuro del color de cada zona; los de BTN, mechones y detalle de un
píxel y un contorno casi negro. Se suaviza la imagen y el contorno exterior
toma el color de lo que rodea, todo con los colores de su propia paleta.
"""


def _rgb(v):
    return ((v & 31) / 31, ((v >> 5) & 31) / 31, ((v >> 10) & 31) / 31)


def estilo_hm64(img, suavizado=0.7, contorno=0.45, oscuro=0.22, parecido=0.3):
    w, h, pix, clut = img
    n = len(clut)
    cols = [_rgb(v) for v in clut]
    opaco = [p < n and clut[p] != 0 for p in pix]
    brillo = [max(cols[p]) if o else 0 for p, o in zip(pix, opaco)]
    negro = [o and b < oscuro for o, b in zip(opaco, brillo)]
    usables = [k for k, v in enumerate(clut) if v != 0]
    cache = {}

    def cercano(c):
        key = tuple(round(x * 31) for x in c)
        if key not in cache:
            cache[key] = min(usables, key=lambda k: sum((a - b) ** 2 for a, b in zip(cols[k], c)))
        return cache[key]

    def media(x, y, radio, pesos, base=None):
        acc, tot = [0.0, 0.0, 0.0], 0.0
        for dy in range(-radio, radio + 1):
            for dx in range(-radio, radio + 1):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < h:
                    i = yy * w + xx
                    if opaco[i] and not negro[i]:
                        p = pesos(dx, dy)
                        c = cols[pix[i]]
                        if base is not None:
                            # Solo con colores parecidos: alisa los mechones
                            # y respeta los ojos y los bordes entre zonas.
                            d2 = sum((a - b) ** 2 for a, b in zip(c, base))
                            p *= max(0.0, 1 - d2 / parecido ** 2)
                        acc = [a + p * b for a, b in zip(acc, c)]
                        tot += p
        return [a / tot for a in acc] if tot else None

    def borde(x, y):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                xx, yy = x + dx, y + dy
                if not (0 <= xx < w and 0 <= yy < h) or not opaco[yy * w + xx]:
                    return True
        return False

    out = bytearray(pix)
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if not opaco[i]:
                continue
            if negro[i]:
                # El contorno exterior: el color de lo que rodea, oscurecido.
                if borde(x, y):
                    m = media(x, y, 2, lambda dx, dy: 1.0)
                    if m:
                        out[i] = cercano([c * contorno for c in m])
                continue
            c = cols[pix[i]]
            m = media(x, y, 1, lambda dx, dy: (2 - abs(dx)) * (2 - abs(dy)), c)
            if m:
                out[i] = cercano([a * (1 - suavizado) + b * suavizado for a, b in zip(c, m)])
    return (w, h, bytes(out), clut)
