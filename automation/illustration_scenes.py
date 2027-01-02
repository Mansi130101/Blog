"""Topic-specific original artwork for editorial illustrations."""

import math

from PIL import Image, ImageDraw, ImageFont


SCENES = (
    "outline", "vocabulary", "transfer", "meditation", "responsibility", "editing",
    "review", "vision", "gratitude", "routine", "accessibility", "comprehension",
    "rag", "devotion",
)


def infer_scene(title):
    title = title.lower()
    for words, scene in (
        (("vision", "detection", "apple"), "vision"),
        (("transfer", "freeze", "fine-tune"), "transfer"),
        (("rag", "support failure", "intervention"), "rag"),
        (("vocabulary", "laconic"), "vocabulary"),
        (("meditation", "wandering", "breath"), "meditation"),
        (("responsibil", "ownership"), "responsibility"),
        (("technical paragraph", "beginner-focused", "editing", "cached"), "editing"),
        (("wrong verbal", "mistake", "repair"), "review"),
        (("gratitude", "appreciation"), "gratitude"),
        (("minimum routine", "difficult week", "protects what matters"), "routine"),
        (("accessibility", "five checks", "contrast"), "accessibility"),
        (("comprehension", "library argument"), "comprehension"),
        (("devotion", "perfection", "returning without"), "devotion"),
    ):
        if any(word in title for word in words):
            return scene
    return "outline"


def render_scene(scene, colors, font):
    background, ink, paper, muted, accent = colors
    image = Image.new("RGBA", (960, 620))
    draw = ImageDraw.Draw(image)

    def line(points, color=ink, width=5):
        draw.line(points, fill=color, width=width, joint="curve")

    def box(bounds, fill=paper, radius=18, outline=ink, width=4):
        draw.rounded_rectangle(bounds, radius=radius, fill=fill, outline=outline, width=width)

    def label(text, x, y, size=25, color=ink):
        draw.text((x, y), text, font=font(size), fill=color)

    def note(x, y, width=175, height=140, text="", color=paper):
        box((x, y, x + width, y + height), color, radius=8, width=3)
        if text:
            label(text, x + 16, y + 18, 23)
        for offset in range(68, height - 15, 24):
            line((x + 17, y + offset, x + width - 20, y + offset), muted, 3)

    def book(x, y, width=300, height=220):
        box((x, y, x + width, y + height), "#fffdf5", radius=12)
        line((x + width // 2, y + 10, x + width // 2, y + height - 10), accent, 5)
        for offset in range(45, height - 20, 32):
            line((x + 22, y + offset, x + width // 2 - 20, y + offset), muted, 3)
            line((x + width // 2 + 20, y + offset, x + width - 22, y + offset), muted, 3)

    def laptop(x, y, width=240, height=160):
        box((x, y, x + width, y + height), accent, radius=12)
        box((x + 15, y + 15, x + width - 15, y + height - 22), background, radius=5, width=2)
        draw.polygon(((x - 22, y + height), (x + width + 22, y + height),
                      (x + width + 42, y + height + 28), (x - 42, y + height + 28)),
                     fill=muted, outline=ink)

    def bag(x, y, width=280, height=265):
        draw.arc((x + 65, y - 65, x + width - 65, y + 65), 180, 360, fill=ink, width=10)
        box((x, y, x + width, y + height), accent, radius=38)
        box((x + 35, y + height // 2, x + width - 35, y + height - 28), paper, radius=15)
        line((x + 45, y + height // 2 + 25, x + width - 45, y + height // 2 + 25), ink, 4)

    def key(x, y):
        draw.ellipse((x, y, x + 48, y + 48), outline=accent, width=12)
        line((x + 42, y + 35, x + 120, y + 95), accent, 12)
        line((x + 90, y + 71, x + 78, y + 90), accent, 10)
        line((x + 112, y + 89, x + 100, y + 108), accent, 10)

    def person(x, y, scale=1, color=accent):
        draw.ellipse((x - 30 * scale, y - 70 * scale, x + 30 * scale, y - 10 * scale),
                     fill=paper, outline=ink, width=4)
        box((x - 55 * scale, y, x + 55 * scale, y + 120 * scale), color, radius=25)
        line((x - 32 * scale, y + 120 * scale, x - 45 * scale, y + 205 * scale), ink, 9)
        line((x + 32 * scale, y + 120 * scale, x + 45 * scale, y + 205 * scale), ink, 9)

    def check(x, y, size=24, color=accent):
        line((x, y + size // 2, x + size // 3, y + size, x + size, y), color, 5)

    def leaf(x, y, size=45):
        draw.ellipse((x, y, x + size, y + size // 2), fill="#347f58", outline=ink, width=2)
        line((x + 5, y + size // 3, x + size - 5, y + 5), "#fffdf5", 2)

    def apple(x, y, size=58):
        draw.ellipse((x, y, x + size, y + size), fill="#cb493d", outline=ink, width=3)
        line((x + size // 2, y, x + size // 2 + 4, y - 13), ink, 4)
        leaf(x + size // 2 + 3, y - 15, 27)

    def speech(x, y, width, height, text):
        box((x, y, x + width, y + height), paper, radius=25)
        draw.polygon(((x + 35, y + height - 3), (x + 30, y + height + 35),
                      (x + 78, y + height - 3)), fill=paper, outline=ink)
        label(text, x + 24, y + 26, 30)

    draw.ellipse((105, 40, 850, 580), fill=paper)
    if scene == "outline":
        note(50, 65, text="Reader?")
        note(100, 270, text="Promise", color=background)
        note(305, 45, text="Scope", color=muted)
        bag(590, 300, 260, 245)
        laptop(580, 95, 200, 125)
        note(370, 300, 150, 195, "Outline")
        key(790, 160)
        line((235, 340, 310, 340, 310, 390, 365, 390), accent, 5)
    elif scene == "vocabulary":
        person(185, 365)
        person(745, 365, color=muted)
        speech(75, 105, 360, 115, "When is it due?")
        speech(570, 130, 255, 110, "Tuesday.")
        book(325, 310, 280, 215)
        box((335, 235, 585, 292), accent)
        label("laconic", 380, 240, 35, "#ffffff")
    elif scene == "transfer":
        note(355, 45, 250, 115, "Shared photos")
        for index, name in enumerate(("Freeze", "Fine-tune", "Start fresh")):
            x = 70 + index * 300
            line((480, 165, 480, 200, x + 115, 200, x + 115, 245), accent, 4)
            box((x, 255, x + 245, 505), background)
            label(name, x + 22, 270, 27)
            for row in range(3):
                for column in range(3):
                    nx, ny = x + 55 + column * 65, 350 + row * 55
                    if column < 2:
                        line((nx, ny, nx + 65, ny + 27), muted, 3)
                    draw.ellipse((nx - 11, ny - 11, nx + 11, ny + 11),
                                 fill=accent if index != 0 else muted, outline=ink, width=2)
            if index == 0:
                box((x + 165, 340, x + 215, 387), paper, radius=5)
                draw.arc((x + 173, 320, x + 207, 360), 180, 360, fill=ink, width=5)
        label("Alternatives, not consecutive stages", 215, 540, 27)
    elif scene == "meditation":
        draw.polygon(((50, 345), (270, 85), (430, 345)), fill=muted)
        draw.polygon(((530, 345), (740, 110), (930, 345)), fill=paper, outline=ink)
        for y in (420, 468, 516):
            draw.arc((170, y - 30, 790, y + 45), 0, 180, fill=accent, width=3)
        draw.ellipse((443, 275, 513, 345), fill=background, outline=ink, width=4)
        box((420, 355, 535, 435), accent, radius=28)
        line((400, 465, 475, 415, 560, 465), ink, 10)
        line((405, 465, 555, 465), ink, 10)
        speech(590, 180, 255, 95, "An email...")
        label("Notice. Return.", 350, 540, 33)
    elif scene == "responsibility":
        person(170, 300, .85)
        person(785, 240, 1.25, muted)
        bag(350, 285, 220, 215)
        note(355, 75, 220, 165, "Checklist")
        for y in (145, 180, 215):
            check(530, y - 10, 17)
        book(60, 520, 210, 85)
        label("Support, not a verdict", 330, 540, 28)
    elif scene == "editing":
        note(60, 130, 330, 310, "Technical draft")
        note(560, 130, 330, 310, "Reader's question")
        label("TTL / cache", 80, 390, 29)
        label("Why an old price?", 580, 390, 27)
        line((410, 260, 535, 260), accent, 7)
        draw.polygon(((520, 245), (540, 260), (520, 275)), fill=accent)
        box((355, 475, 630, 560), accent)
        label("Keep the limitation", 373, 495, 25, "#ffffff")
        draw.ellipse((405, 80, 535, 210), fill=background, outline=ink, width=5)
        line((470, 105, 470, 145, 495, 155), ink, 5)
    elif scene == "review":
        note(80, 95, 530, 315, "The committee question")
        for index, word in enumerate(("equivocal", "compelling", "irrelevant")):
            box((110, 180 + index * 65, 460, 230 + index * 65),
                accent if index == 1 else background)
            label(word, 130, 184 + index * 65, 29, "#ffffff" if index == 1 else ink)
        draw.ellipse((560, 225, 790, 455), fill=paper, outline=ink, width=12)
        line((752, 420, 875, 555), ink, 24)
        label("WHY?", 615, 295, 44)
        label("Diagnose before repairing", 130, 510, 30)
    elif scene == "vision":
        box((35, 95, 655, 485), background)
        for index in range(10):
            x, y = 75 + (index % 5) * 110, 155 + (index // 5) * 165
            apple(x, y, 60)
            if index < 6:
                draw.rectangle((x - 8, y - 25, x + 70, y + 70), outline=accent, width=5)
                label("hit", x, y + 78, 22)
            else:
                label("miss", x - 2, y + 78, 22)
        for x in (365, 505):
            leaf(x, 445, 40)
            draw.rectangle((x - 6, 433, x + 49, 477), outline=accent, width=4)
        label("2 leaf false alarms", 85, 440, 22)
        box((700, 110, 930, 280), paper)
        label("Precision 6/8", 713, 138, 25)
        label("Recall 6/10", 713, 190, 25)
        draw.rectangle((715, 345, 855, 475), fill=muted, outline=ink, width=3)
        draw.rectangle((775, 385, 915, 515), outline=accent, width=5)
        label("Illustrative overlap", 683, 550, 24)
    elif scene == "gratitude":
        box((275, 235, 645, 400), accent, radius=45)
        draw.ellipse((275, 210, 645, 285), fill=background, outline=ink, width=4)
        for x in (380, 450, 520):
            draw.arc((x, 100, x + 40, 210), 80, 260, fill=accent, width=4)
        line((80, 380, 210, 355, 295, 365), ink, 22)
        line((870, 380, 750, 355, 635, 365), ink, 22)
        box((135, 440, 340, 535), "#e9b96f", radius=40)
        for x in (185, 235, 285):
            line((x, 455, x - 15, 485), ink, 3)
        box((680, 420, 805, 570), background, radius=8)
        label("MILK", 696, 465, 28)
        label("Specific thanks. Agreed help.", 225, 55, 30)
    elif scene == "routine":
        draw.ellipse((70, 125, 320, 365), fill="#fffdf5", outline=ink, width=5)
        draw.ellipse((100, 155, 290, 335), outline=muted, width=3)
        leaf(150, 220, 90)
        note(420, 110, 190, 220, "Appt.")
        note(675, 110, 200, 220, "Bill due")
        box((405, 395, 625, 540), background)
        line((410, 400, 515, 470, 620, 400), ink, 4)
        book(60, 430, 270, 120)
        label("Can wait", 90, 555, 25)
        label("Work update", 695, 455, 29)
        check(755, 510, 30)
    elif scene == "accessibility":
        book(80, 175, 410, 320)
        label("Aa", 110, 90, 65)
        line((320, 110, 440, 110), accent, 10)
        box((610, 335, 780, 530), "#b8794d", radius=18)
        for x, y in ((645, 220), (725, 245), (680, 150)):
            leaf(x, y, 95)
            line((690, 340, x + 40, y + 30), "#347f58", 6)
        box((535, 85, 860, 175), accent)
        label("Describe the basil", 555, 109, 27, "#ffffff")
        label("Headings  Links  Alt text", 145, 555, 31)
    elif scene == "comprehension":
        for x in range(85, 415, 65):
            box((x, 145, x + 44, 345), accent if x % 2 else muted, radius=5)
        line((70, 355, 455, 355), ink, 10)
        book(80, 385, 350, 180)
        note(510, 105, 350, 170, "Interest != attendance")
        note(510, 330, 350, 185, "Try one extra evening")
        box((735, 450, 835, 540), accent)
        label("B", 765, 455, 58, "#ffffff")
        label("Keep the qualification", 120, 50, 32)
    elif scene == "rag":
        speech(65, 65, 340, 110, "Clear instructions")
        book(90, 335, 290, 205)
        label("Current policy", 110, 285, 28)
        laptop(565, 225, 270, 175)
        line((395, 410, 480, 410, 480, 330, 545, 330), accent, 6)
        line((400, 140, 470, 140, 470, 265, 545, 265), accent, 6)
        box((585, 455, 860, 565), muted)
        label("Behavior examples", 607, 484, 27)
        label("Different problems, different tools", 245, 575, 25)
    elif scene == "devotion":
        for angle in range(0, 181, 30):
            radians = math.radians(angle)
            line((480 + 170 * math.cos(radians), 330 - 170 * math.sin(radians),
                  480 + 210 * math.cos(radians), 330 - 210 * math.sin(radians)), muted, 6)
        draw.arc((300, 150, 660, 510), 180, 360, fill=accent, width=8)
        draw.ellipse((365, 385, 595, 455), fill=accent, outline=ink, width=4)
        draw.polygon(((450, 385), (480, 270), (505, 350), (495, 385)), fill="#dd913e", outline=ink)
        line((165, 475, 280, 375, 325, 420), ink, 17)
        line((795, 475, 680, 375, 635, 420), ink, 17)
        draw.arc((75, 80, 240, 245), 20, 315, fill=accent, width=6)
        label("A return, not a perfect record", 205, 540, 31)
    else:
        raise ValueError("Unknown illustration scene.")
    return image
