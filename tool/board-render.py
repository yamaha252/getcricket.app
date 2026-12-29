#!/usr/bin/env python3
"""Картинка платы маячка для главной страницы: img/board.webp.

    tool/board-render.py путь/к/cricket-tag.kicad_pcb

Нужны KiCad 10 (kicad-cli в PATH) и Pillow. Файл платы не меняется: скрипт
работает с копией во временной папке. У радиомодуля и пищалки в проекте нет
3D-моделей, поэтому скрипт ставит на их место простые коробки по размерам из
datasheet (ISP2454-LX 8 x 8 x 1 мм, CPT-1117-83 11 x 9 x 1,7 мм с лепестками).

Если ракурс или размер картинки изменились, поправьте метки 1-4 в index.html
(left/top в процентах у <span> внутри .pins).
"""
import math
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U = 1 / 2.54  # мм -> единицы VRML в KiCad (0,1 дюйма)
BLACK, LID, METAL = (0.075, 0.08, 0.085), (0.11, 0.115, 0.12), (0.78, 0.78, 0.76)


def material(rgb, spec, shin):
    return (f"appearance Appearance {{ material Material {{ diffuseColor {rgb[0]} {rgb[1]} {rgb[2]} "
            f"specularColor {spec} {spec} {spec} shininess {shin} }} }}")


def box(x0, y0, z0, x1, y1, z1, rgb, spec=0.15, shin=0.2):
    c = [(a + b) / 2 * U for a, b in ((x0, x1), (y0, y1), (z0, z1))]
    s = [(b - a) * U for a, b in ((x0, x1), (y0, y1), (z0, z1))]
    return (f"Transform {{ translation {c[0]:.4f} {c[1]:.4f} {c[2]:.4f} children [ Shape {{ "
            f"{material(rgb, spec, shin)} geometry Box {{ size {s[0]:.4f} {s[1]:.4f} {s[2]:.4f} }} }} ] }}\n")


def disc(x, y, z, r, rgb, n=40):
    pts = [f"{x * U:.4f} {y * U:.4f} {z * U:.4f}"]
    for i in range(n):
        a = 2 * math.pi * i / n
        pts.append(f"{(x + r * math.cos(a)) * U:.4f} {(y + r * math.sin(a)) * U:.4f} {z * U:.4f}")
    faces = ", ".join(f"0, {i + 1}, {(i + 1) % n + 1}, -1" for i in range(n))
    return (f"Shape {{ {material(rgb, 0.05, 0.1)} geometry IndexedFaceSet {{ solid FALSE "
            f"coord Coordinate {{ point [ {', '.join(pts)} ] }} coordIndex [ {faces} ] }} }}\n")


def module():
    return ("#VRML V2.0 utf8\n" + box(-4, -4, 0.02, 4, 4, 1.0, BLACK, 0.2, 0.3)
            + box(-3.9, -3.9, 1.0, 3.9, 3.9, 1.01, LID, 0.2, 0.3)
            + disc(-3.2, -3.2, 1.03, 0.25, (0.55, 0.55, 0.55)))


def buzzer():
    s = ("#VRML V2.0 utf8\n" + box(-4.5, -5.5, 0.05, 4.5, 5.5, 1.7, BLACK, 0.1, 0.15)
         + box(-4.2, -5.2, 1.7, 4.2, 5.2, 1.72, LID, 0.1, 0.15)
         + disc(0, 0, 1.74, 0.9, (0.01, 0.01, 0.01)))
    for y0, y1 in ((-7.5, -5.5), (5.5, 7.5)):
        s += box(-1.0, y0, 0.03, 1.0, y1, 0.2, METAL, 0.6, 0.6)
    return s


def model(path):
    return (f'\n\t\t(model "{path}"\n\t\t\t(offset\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t\t(scale\n'
            f'\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t)')


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in (("isp2454.wrl", module()), ("cpt1117.wrl", buzzer())):
            with open(os.path.join(tmp, name), "w") as f:
                f.write(text)
        add = {
            "cricket:ISP2454-LX_CornerAntenna": os.path.join(tmp, "isp2454.wrl"),
            "cricket:SameSky_CPT-1117-83-SMT": os.path.join(tmp, "cpt1117.wrl"),
            "cricket:Diodes_W-QFN2020-12_2x2mm_P0.4mm_EP1.0x1.0mm":
                "${KICAD10_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/UQFN-12-1EP_2x2mm_P0.4mm_EP1.1x1.1mm.step",
        }
        with open(sys.argv[1]) as f:
            parts = re.split(r'(?=\n\t\(footprint ")', f.read())
        for i, p in enumerate(parts):
            m = re.match(r'\n\t\(footprint "([^"]+)"', p)
            if m and m.group(1) in add:
                end = re.search(r"\n\t\)(?=\n|$)", p).start()  # конец блока посадочного места
                parts[i] = p[:end] + model(add.pop(m.group(1))) + p[end:]
        if add:
            sys.exit(f"на плате нет посадочных мест: {', '.join(add)}")
        pcb, png = os.path.join(tmp, "tag.kicad_pcb"), os.path.join(tmp, "board.png")
        with open(pcb, "w") as f:
            f.write("".join(parts))
        subprocess.run(["kicad-cli", "pcb", "render", "--side", "top", "--perspective",
                        "--rotate", "-48,0,58", "-w", "2800", "-h", "2000",
                        "--quality", "high", "-o", png, pcb], check=True)
        im = Image.open(png).convert("RGBA")
        l, t, r, b = im.getbbox()
        im = im.crop((max(l - 20, 0), max(t - 20, 0), min(r + 20, im.width), min(b + 20, im.height)))
        im = im.resize((1400, round(im.height * 1400 / im.width)), Image.LANCZOS)
        im.save(os.path.join(SITE, "img", "board.webp"), quality=88, method=6)
        print("img/board.webp", im.size)


if __name__ == "__main__":
    main()
