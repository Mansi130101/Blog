"""Render original article diagrams from bounded, plain-text specifications."""

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def validate_illustration(spec):
    def text(value, maximum):
        return (isinstance(value, str) and bool(value.strip()) and len(value) <= maximum
                and not any(char in value for char in "\r\n<>[]")
                and "http://" not in value and "https://" not in value)

    if not isinstance(spec, dict):
        raise ValueError("Every draft needs an illustration specification.")
    for key, maximum in (("title", 70), ("alt", 180), ("caption", 220)):
        if not text(spec.get(key), maximum):
            raise ValueError(f"Illustration {key} must be bounded plain text.")
    steps = spec.get("steps")
    if not isinstance(steps, list) or not 3 <= len(steps) <= 6:
        raise ValueError("Illustrations need 3-6 steps.")
    for step in steps:
        if (not isinstance(step, dict) or not text(step.get("label"), 45)
                or not text(step.get("detail"), 130)):
            raise ValueError("Illustration steps need short labels and details.")


def render_illustration(spec, path):
    validate_illustration(spec)
    path = Path(path)
    width, height = 1400, 200 + len(spec["steps"]) * 165
    image = Image.new("RGB", (width, height), "#fbf9f4")
    draw = ImageDraw.Draw(image)

    def font(size):
        candidates = [
            str(Path(os.environ.get("WINDIR", "C:\\Windows")) / "Fonts" / "segoeui.ttf"),
            "DejaVuSans.ttf",
        ]
        for candidate in candidates:
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                pass
        return ImageFont.load_default(size=size)

    def write_wrapped(value, x, y, size, maximum_width, color, maximum_lines):
        face = font(size)
        lines, current = [], ""
        for word in value.split():
            trial = (current + " " + word).strip()
            if draw.textbbox((0, 0), trial, font=face)[2] > maximum_width:
                if not current:
                    raise ValueError("Illustration contains a word too wide to render.")
                lines.append(current)
                current = word
                if draw.textbbox((0, 0), word, font=face)[2] > maximum_width:
                    raise ValueError("Illustration contains a word too wide to render.")
            else:
                current = trial
        lines.append(current)
        if len(lines) > maximum_lines:
            raise ValueError("Illustration text does not fit; shorten its labels.")
        draw.multiline_text((x, y), "\n".join(lines), font=face, fill=color, spacing=8)

    write_wrapped(spec["title"], 70, 38, 42, 1260, "#21333d", 2)
    for index, step in enumerate(spec["steps"]):
        top = 150 + index * 165
        if index:
            draw.line((700, top - 28, 700, top - 7), fill="#267665", width=5)
            draw.polygon(((690, top - 17), (710, top - 17), (700, top - 5)), fill="#267665")
        draw.rounded_rectangle((70, top, 1330, top + 130), radius=20,
                               fill="#e9f1ee", outline="#acc8bc", width=2)
        draw.ellipse((91, top + 28, 155, top + 92), fill="#267665")
        draw.text((111, top + 39), str(index + 1), font=font(30), fill="white")
        write_wrapped(step["label"], 180, top + 12, 32, 1110, "#21333d", 1)
        write_wrapped(step["detail"], 180, top + 60, 25, 1110, "#46565d", 2)
    draw.text((70, height - 40), "AI-assisted illustration | Arrows show explanation order, not wiring or causality",
              font=font(20), fill="#697175")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)
    return path
