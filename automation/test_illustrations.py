import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from illustrations import LAYOUTS, PALETTES, choose_style, render_illustration, validate_illustration
from illustration_scenes import SCENES, infer_scene


class IllustrationTests(unittest.TestCase):
    def setUp(self):
        self.spec = {
            "title": "Turn scattered notes into a reader-first outline",
            "alt": "Five numbered panels describe choosing and organizing an outline.",
            "caption": "A hypothetical example, not a guarantee of effectiveness.",
            "steps": [
                {"label": "Choose the reader's question",
                 "detail": "Assume an office-day reader asking: How can I pack what I need for tomorrow?"}
                for _ in range(6)
            ],
        }

    def test_styles_do_not_repeat_even_when_generator_requests_previous_style(self):
        previous = {}
        for _ in range(8):
            styled = choose_style({**self.spec, **{
                key: value for key, value in previous.items() if key in ("layout", "palette")
            }}, previous)
            self.assertNotEqual(styled["layout"], previous.get("layout", "flow"))
            self.assertNotEqual(styled["palette"], previous.get("palette", "sage"))
            self.assertEqual(styled["steps"], self.spec["steps"])
            previous = styled
        self.assertNotIn("layout", self.spec)

    def test_every_layout_and_palette_renders_short_and_long_articles(self):
        with tempfile.TemporaryDirectory() as work:
            palettes = list(PALETTES)
            cases = [(layout, palettes[index % len(palettes)], count)
                     for index, layout in enumerate(LAYOUTS) for count in (3, 6)]
            cases += [("flow", palette, 3) for palette in palettes]
            for layout, palette, count in cases:
                with self.subTest(layout=layout, palette=palette, count=count):
                    spec = {**self.spec, "layout": layout, "palette": palette,
                            "steps": self.spec["steps"][:count]}
                    path = render_illustration(spec, Path(work) / "visual.png")
                    with Image.open(path) as image:
                        self.assertEqual(image.format, "PNG")
                        if layout in ("flow", "path", "cards"):
                            self.assertEqual(image.getpixel((0, 0)),
                                             Image.new("RGB", (1, 1), PALETTES[palette][0]).getpixel((0, 0)))

    def test_layout_changes_geometry_not_only_color(self):
        with tempfile.TemporaryDirectory() as work:
            samples = []
            for layout in LAYOUTS:
                path = render_illustration({**self.spec, "layout": layout}, Path(work) / f"{layout}.png")
                with Image.open(path) as image:
                    samples.append(image.resize((400, 400)))
            for first, second in zip(samples, samples[1:]):
                self.assertIsNotNone(ImageChops.difference(first, second).getbbox())

    def test_legacy_specs_work_but_unknown_styles_are_rejected(self):
        validate_illustration(self.spec)
        for key in ("layout", "palette", "scene"):
            with self.assertRaises(ValueError):
                validate_illustration({**self.spec, key: "unsupported"})

    def test_subject_changes_the_artwork_without_changing_layout_or_palette(self):
        with tempfile.TemporaryDirectory() as work:
            samples = []
            for scene in SCENES:
                path = render_illustration({**self.spec, "layout": "landscape",
                                           "palette": "cobalt", "scene": scene},
                                          Path(work) / f"{scene}.png")
                with Image.open(path) as image:
                    samples.append(image.copy())
            for first, second in zip(samples, samples[1:]):
                self.assertIsNotNone(ImageChops.difference(first, second).getbbox())
        self.assertEqual(infer_scene("One apple photo, three ways to judge detections"), "vision")
        self.assertEqual(infer_scene("Returning without requiring perfection"), "devotion")
