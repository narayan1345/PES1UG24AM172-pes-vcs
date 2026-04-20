#!/usr/bin/env python3

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: render_text_png.py <input.txt> <output.png> <title>", file=sys.stderr)
        return 1

    input_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])
    title = sys.argv[3]
    text = input_path.read_text(encoding="utf-8")

    try:
        font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 20)
        title_font = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
        title_font = ImageFont.load_default()

    lines = [title, ""] + text.splitlines()
    dummy = Image.new("RGB", (10, 10))
    draw = ImageDraw.Draw(dummy)

    line_height = 30
    max_width = 0
    for idx, line in enumerate(lines):
        current_font = title_font if idx == 0 else font
        bbox = draw.textbbox((0, 0), line or " ", font=current_font)
        max_width = max(max_width, bbox[2] - bbox[0])

    padding = 28
    width = max(1200, max_width + padding * 2)
    height = padding * 2 + line_height * len(lines)
    image = Image.new("RGB", (width, height), "#111827")
    draw = ImageDraw.Draw(image)

    y = padding
    for idx, line in enumerate(lines):
        current_font = title_font if idx == 0 else font
        color = "#f9fafb" if idx == 0 else "#d1d5db"
        draw.text((padding, y), line, fill=color, font=current_font)
        y += 38 if idx == 0 else line_height

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
