"""Render original article diagrams from bounded, plain-text specifications."""

import hashlib
import math
import os
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from illustration_scenes import SCENES, infer_scene, render_scene

CREATIVE_LAYOUTS = ("editorial", "orbit", "notebook", "landscape", "workbench", "poster", "storyboard")
LAYOUTS = ("flow", "path", "cards") + CREATIVE_LAYOUTS
PALETTES = {
    "sage": ("#fbf9f4", "#21333d", "#e9f1ee", "#acc8bc", "#267665"),
    "indigo": ("#f4f5fc", "#23294c", "#e5e8fb", "#adb5e1", "#4c56a6"),
    "terracotta": ("#fff8ef", "#49302a", "#f7e4d7", "#d9ad93", "#a24f36"),
    "ocean": ("#f0f9fc", "#173b4a", "#daf0f5", "#95c9d4", "#14768b"),
    "saffron": ("#fff6da", "#382917", "#ffedb8", "#ddb453", "#805114"),
    "plum": ("#fceff8", "#39223b", "#efd4ea", "#bd78a4", "#843665"),
    "cobalt": ("#edf3ff", "#182e51", "#d4e4ff", "#83a5db", "#2456a0"),
    "forest": ("#edf7eb", "#213e2b", "#d6ebca", "#91b578", "#2b6440"),
    "coral": ("#fff0e9", "#4b2a33", "#ffd4c4", "#e99881", "#974044"),
    "teal": ("#e9faf4", "#173e3b", "#c8eee1", "#70bfb0", "#176b61"),
    "violet": ("#f5efff", "#342452", "#e3d4fa", "#b194db", "#64418d"),
    "ochre": ("#faf1dd", "#44351e", "#ebdcb2", "#bea16c", "#795524"),
    "berry": ("#fff0f3", "#492638", "#f7ccda", "#d885a4", "#913557"),
    "midnight": ("#eaf0f8", "#182b43", "#d3dfef", "#89a1bf", "#2c4a73"),
}


def choose_style(spec, previous=None):
    """Keep old specifications readable while varying newly generated articles."""
    validate_illustration(spec)
    previous = previous or {}
    seed = int.from_bytes(hashlib.sha256(spec["title"].encode()).digest()[:4], "big")
    layouts = [value for value in CREATIVE_LAYOUTS if value != previous.get("layout", "flow")]
    palettes = [value for value in PALETTES if value != previous.get("palette", "sage")]
    layout = spec.get("layout")
    palette = spec.get("palette")
    return {**spec, "scene": spec.get("scene", infer_scene(spec["title"])),
            "layout": layout if layout in layouts else layouts[seed % len(layouts)],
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
    if "scene" in spec and spec["scene"] not in SCENES:
        raise ValueError("Unknown illustration scene.")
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
    if layout in CREATIVE_LAYOUTS:
        return render_editorial(spec, path)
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


@lru_cache(maxsize=32)
def editorial_font(size):
    for candidate in (str(Path(os.environ.get("WINDIR", "C:\\Windows")) / "Fonts" / "segoeui.ttf"),
                      "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def render_editorial(spec, path):
    layout = spec["layout"]
    colors = PALETTES[spec.get("palette", "sage")]
    background, ink, panel, border, accent = colors
    count = len(spec["steps"])
    sizes = {
        "editorial": (1700, 1500), "orbit": (1800, 1370),
        "notebook": (1700, max(1250, 250 + count * 190)),
        "landscape": (1800, 1450), "workbench": (1800, max(1280, 230 + count * 190)),
        "poster": (1200, 950 + count * 165), "storyboard": (1800, 1450),
    }
    width, height = sizes[layout]
    image = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(image)
    scene = render_scene(spec.get("scene", infer_scene(spec["title"])), colors, editorial_font)

    def text(value, x, y, size, available, maximum_lines=6, color=ink):
        face = editorial_font(size)
        lines, current = [], ""
        for word in value.split():
            trial = (current + " " + word).strip()
            if draw.textlength(trial, font=face) > available:
                if not current or draw.textlength(word, font=face) > available:
                    raise ValueError("Illustration contains a word too wide to render.")
                lines.append(current)
                current = word
            else:
                current = trial
        lines.append(current)
        if len(lines) > maximum_lines:
            raise ValueError("Illustration text does not fit; shorten its labels.")
        draw.multiline_text((x, y), "\n".join(lines), font=face, fill=color, spacing=7)
        return len(lines) * (size + 7)

    def artwork(bounds):
        left, top, right, bottom = bounds
        fitted = ImageOps.contain(scene, (right - left, bottom - top), Image.Resampling.LANCZOS)
        image.paste(fitted, (left + (right - left - fitted.width) // 2,
                             top + (bottom - top - fitted.height) // 2), fitted)

    def annotation(step, x, y, available, label_size=29, detail_size=24):
        label = re.sub(r"^\d+[.)]\s*", "", step["label"])
        used = text(label, x, y, label_size, available, 2, accent)
        return used + 13 + text(step["detail"], x, y + used + 13, detail_size, available, 5)

    if layout == "poster":
        draw.rectangle((0, 0, width, 185), fill=accent)
        text(spec["title"], 65, 32, 43, width - 130, 3, "#ffffff")
        artwork((45, 205, width - 45, 810))
        draw.line((65, 845, width - 65, 845), fill=accent, width=5)
        for index, step in enumerate(spec["steps"]):
            annotation(step, 85, 875 + index * 165, width - 170, 30, 25)
    elif layout == "orbit":
        text(spec["title"], 80, 40, 46, width - 160, 2)
        artwork((535, 330, 1265, 965))
        for index, step in enumerate(spec["steps"]):
            x = 70 if index % 2 == 0 else 1280
            y = 220 + (index // 2) * 340
            draw.line((520 if index % 2 == 0 else 1260, y + 80,
                       680 if index % 2 == 0 else 1120, 650), fill=border, width=3)
            draw.rounded_rectangle((x - 15, y - 15, x + 440, y + 280), radius=30, fill=panel)
            annotation(step, x, y, 415, 29, 24)
    elif layout in ("notebook", "workbench"):
        if layout == "notebook":
            draw.rounded_rectangle((45, 25, width - 45, height - 60), radius=20, fill="#fffdf5")
            for y in range(180, height - 80, 48):
                draw.line((80, y, width - 80, y), fill=panel, width=2)
            draw.line((890, 155, 890, height - 85), fill=border, width=3)
            for y in range(95, height - 90, 120):
                draw.ellipse((60, y, 79, y + 19), fill=border)
        else:
            draw.rounded_rectangle((65, 190, 985, height - 125), radius=35, fill=panel)
            draw.rectangle((105, 160, 280, 205), fill=border)
            draw.rectangle((780, height - 145, 955, height - 100), fill=border)
        text(spec["title"], 105, 45, 44, width - 210, 2)
        artwork((80, 235, 865 if layout == "notebook" else 970, height - 140))
        for index, step in enumerate(spec["steps"]):
            x = 960 if layout == "notebook" else 1045
            annotation(step, x, 190 + index * 190, width - x - 100, 29, 24)
    elif layout in ("landscape", "storyboard"):
        text(spec["title"], 80, 40, 46, width - 160, 2)
        if layout == "landscape":
            draw.rounded_rectangle((65, 170, width - 65, 810), radius=65, fill=panel)
            artwork((95, 180, width - 95, 800))
        else:
            draw.ellipse((790, 160, 1750, 825), fill=panel)
            artwork((70, 175, 1320, 800))
            text("THE\nWORKED\nEXAMPLE", 1370, 340, 48, 340, 3, accent)
        for index, step in enumerate(spec["steps"]):
            x, y = 90 + (index % 3) * 570, 860 + (index // 3) * 245
            draw.line((x, y - 20, x + 490, y - 20), fill=accent, width=4)
            annotation(step, x, y, 490, 29, 24)
    else:
        draw.rectangle((0, 0, 22, height), fill=accent)
        text(spec["title"], 80, 45, 49, 770, 3)
        artwork((870, 110, 1650, 730))
        text("A closer look", 85, 260, 29, 720, 1, accent)
        for index, step in enumerate(spec["steps"]):
            x = 85 if index < 3 else 890
            y = 340 + index * 240 if index < 3 else 800 + (index - 3) * 200
            annotation(step, x, y, 720, 31, 25)
    text("AI-assisted illustration | A worked example, not a measured result",
         70, height - 48, 20, width - 140, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)
    return path
