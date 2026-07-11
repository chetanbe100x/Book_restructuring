#!/usr/bin/env python3
"""Create clean deterministic technical figures when geometry is clear."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def text_font(size: int, bold: bool = False):
    candidate = Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf")
    return ImageFont.truetype(candidate, size) if candidate.exists() else ImageFont.load_default()


def heating_curve(output: Path) -> None:
    image = Image.new("RGB", (1800, 1040), "white")
    draw = ImageDraw.Draw(image)
    blue, ink = "#173f72", "#111111"
    left, bottom, top, right = 230, 830, 130, 1630
    draw.line((left, bottom, right, bottom), fill=ink, width=7)
    draw.line((left, bottom, left, top), fill=ink, width=7)
    draw.text((1430, 875), "Heat supplied", fill=ink, font=text_font(36))
    draw.text((42, 85), "Temperature", fill=ink, font=text_font(36))
    points = [(260, 790), (550, 530), (870, 530), (1140, 250), (1460, 250), (1600, 125)]
    draw.line(points, fill=blue, width=11, joint="curve")
    for name, (x, y) in zip("ABCDEF", points):
        draw.ellipse((x - 10, y - 10, x + 10, y + 10), fill=blue)
        draw.text((x - 22, y + 24 if name in "ABCD" else y - 62), name, fill=blue, font=text_font(36, True))
    labels = [(355, 600, "Solid heating"), (603, 467, "Melting"), (923, 345, "Liquid heating"), (1202, 185, "Boiling"), (1450, 300, "Vapour heating")]
    for x, y, label in labels:
        draw.text((x, y), label, fill=ink, font=text_font(30))
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("figure", choices=["heating-curve"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.figure == "heating-curve":
        heating_curve(args.output)
    print(args.output)


if __name__ == "__main__":
    main()
