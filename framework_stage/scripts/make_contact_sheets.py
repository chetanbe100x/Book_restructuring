#!/usr/bin/env python3
"""Create low-resolution contact sheets from rendered PDF pages for vision triage."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("render_dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--pages-per-sheet", type=int, default=12)
    args = parser.parse_args()
    pages = sorted(args.render_dir.glob("page-*.png"))
    if not pages:
        raise ValueError(f"No page PNGs found in {args.render_dir}")
    output_dir = args.output_dir or args.render_dir.parent / "contact_sheets"
    output_dir.mkdir(parents=True, exist_ok=True)
    columns, rows = 4, 3
    if args.pages_per_sheet != columns * rows:
        raise ValueError("pages-per-sheet is fixed at 12 (4 x 3) for readable triage sheets.")
    for start in range(0, len(pages), args.pages_per_sheet):
        sheet = Image.new("RGB", (960, 1110), "#e2e2e2")
        draw = ImageDraw.Draw(sheet)
        for index, page in enumerate(pages[start:start + args.pages_per_sheet]):
            image = Image.open(page).convert("RGB")
            image.thumbnail((210, 300))
            col, row = index % columns, index // columns
            x = col * 240 + (210 - image.width) // 2 + 15
            y = row * 370 + 40
            sheet.paste(image, (x, y))
            draw.text((col * 240 + 10, row * 370 + 10), page.stem, fill="black")
        sheet.save(output_dir / f"sheet-{start // args.pages_per_sheet + 1:02}.jpg", quality=78, optimize=True)
    print(output_dir)


if __name__ == "__main__":
    main()
