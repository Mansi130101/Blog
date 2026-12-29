"""Render original article diagrams from bounded, plain-text specifications."""

import hashlib
import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


LAYOUTS = ("flow", "path", "cards")
PALETTES = {
    "sage": ("#fbf9f4", "#21333d", "#e9f1ee", "#acc8bc", "#267665"),
    "indigo": ("#f4f5fc", "#23294c", "#e5e8fb", "#adb5e1", "#4c56a6"),
    "terracotta": ("#fff8ef", "#49302a", "#f7e4d7", "#d9ad93", "#a24f36"),
    "ocean": ("#f0f9fc", "#173b4a", "#daf0f5", "#95c9d4", "#14768b"),
}


def choose_style(spec, previous=None):
    """Keep old specifications readable while varying newly generated articles."""
    validate_illustration(spec)
    previous = previous or {}
    seed = int.from_bytes(hashlib.sha256(spec["title"].encode()).digest()[:4], "big")
    layouts = [value for value in LAYOUTS if value != previous.get("layout", "flow")]
    palettes = [value for value in PALETTES if value != previous.get("palette", "sage")]
    layout = spec.get("layout")
    palette = spec.get("palette")
    return {**spec, "layout": layout if layout in layouts else layouts[seed % len(layouts)],
            "palette": palette if palette in palettes else palettes[seed % len(palettes)]}


def validate_illustration(spec):
    def text(value, maximum):
        return (isinstance(value, str) and bool(value.strip()) and len(value) <= maximum
                and not any(char in value for char in "\r\n<>[]")
                and "http://" not in value and "https://" not in value)

    if not isinstance(spec, dict):
        raise ValueError("Every draft needs an illustration specification.")
    if "layout" in spec and spec["layout"] not in LAYOUTS:
        raise ValueError("Unknown illustration layout.")
    if "palette" in spec and spec["palette"] not in PALETTES:
        raise ValueError("Unknown illustration palette.")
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
    layout = spec.get("layout", "flow")
    background, ink, panel, border, accent = PALETTES[spec.get("palette", "sage")]
    count = len(spec["steps"])
    width = 1600 if layout == "cards" else 1400
    height = (240 + math.ceil(count / 2) * 270 if layout == "cards"
              else 240 + count * 210 if layout == "path" else 200 + count * 165)
    image = Image.new("RGB", (width, height), background)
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

    write_wrapped(spec["title"], 70, 38, 42, width - 140, ink, 2)
    if layout == "path":
        draw.line((700, 160, 700, 160 + (count - 1) * 210), fill=accent, width=5)
    for index, step in enumerate(spec["steps"]):
        if layout == "cards":
            left, top = 70 + (index % 2) * 750, 155 + (index // 2) * 270
            draw.rectangle((left, top, left + 710, top + 235), fill=panel)
            draw.rectangle((left, top, left + 8, top + 235), fill=accent)
            draw.text((left + 30, top + 15), f"{index + 1:02d}", font=font(26), fill=accent)
            write_wrapped(step["label"], left + 30, top + 55, 30, 650, ink, 2)
            write_wrapped(step["detail"], left + 30, top + 140, 24, 650, ink, 3)
            continue
        if layout == "path":
            top = 150 + index * 210
            left = 70 if index % 2 == 0 else 770
            draw.line((left + 560 if left == 70 else 700, top + 35,
                       700 if left == 70 else left, top + 35), fill=accent, width=3)
            draw.ellipse((674, top + 9, 726, top + 61), fill=accent)
            draw.text((691, top + 16), str(index + 1), font=font(26), fill="white")
            draw.rounded_rectangle((left, top, left + 560, top + 190),
                                   radius=12, fill=panel, outline=border, width=2)
            write_wrapped(step["label"], left + 24, top + 16, 28, 512, ink, 2)
            write_wrapped(step["detail"], left + 24, top + 94, 23, 512, ink, 3)
            continue
        top = 150 + index * 165
        if index:
            draw.line((700, top - 28, 700, top - 7), fill=accent, width=5)
            draw.polygon(((690, top - 17), (710, top - 17), (700, top - 5)), fill=accent)
        draw.rounded_rectangle((70, top, 1330, top + 130), radius=20,
                               fill=panel, outline=border, width=2)
        draw.ellipse((91, top + 28, 155, top + 92), fill=accent)
        draw.text((111, top + 39), str(index + 1), font=font(30), fill="white")
        write_wrapped(step["label"], 180, top + 12, 32, 1110, ink, 1)
        write_wrapped(step["detail"], 180, top + 60, 25, 1110, ink, 2)
    draw.text((70, height - 40),
              "AI-assisted illustration | Numbers show explanation order, not time or causality",
              font=font(20), fill=ink)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)
    return path
