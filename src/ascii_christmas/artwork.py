"""Procedurally draw the cat-and-Christmas-tree artwork used by the scene."""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ascii_christmas.renderer import render_ascii_image

BASE_SIZE = (1080, 1920)
SCENE_SIZE = (1080, 1056)
RGBColor = tuple[int, int, int]


def _star_points(
    center_x: float,
    center_y: float,
    outer_radius: float,
    inner_radius: float,
    *,
    points: int = 5,
) -> list[tuple[float, float]]:
    vertices: list[tuple[float, float]] = []
    for index in range(points * 2):
        angle = -math.pi / 2 + index * math.pi / points
        radius = outer_radius if index % 2 == 0 else inner_radius
        vertices.append((
            center_x + math.cos(angle) * radius,
            center_y + math.sin(angle) * radius,
        ))
    return vertices


def _draw_glows(
    image: Image.Image,
    lights: list[tuple[int, int, RGBColor, int]],
) -> Image.Image:
    glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow)
    for x, y, color, radius in lights:
        draw.ellipse(
            (x - radius * 2, y - radius * 2, x + radius * 2, y + radius * 2),
            fill=(*color, 125),
        )
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    return Image.alpha_composite(image.convert("RGBA"), glow).convert("RGB")


def _draw_wrapped_gift(
    draw: ImageDraw.ImageDraw,
    lights: list[tuple[int, int, RGBColor, int]],
    box: tuple[int, int, int, int],
    box_color: RGBColor,
    ribbon_color: RGBColor,
) -> None:
    """Draw a bright wrapped present with crossed ribbon and a tied bow."""
    left, top, right, bottom = box
    center_x = (left + right) // 2
    width = right - left
    height = bottom - top
    ribbon_width = max(8, width // 9)
    ribbon_height = max(7, height // 10)

    draw.rectangle(
        (left, top, right, bottom),
        fill=box_color,
        outline=(255, 213, 158),
        width=4,
    )
    draw.rectangle(
        (center_x - ribbon_width // 2, top + 2,
         center_x + ribbon_width // 2, bottom - 2),
        fill=ribbon_color,
    )
    draw.rectangle(
        (left + 2, top + height // 2 - ribbon_height // 2,
         right - 2, top + height // 2 + ribbon_height // 2),
        fill=ribbon_color,
    )

    bow_y = top - max(4, height // 12)
    bow_width = max(18, width // 4)
    bow_height = max(12, height // 5)
    draw.ellipse(
        (center_x - bow_width, bow_y - bow_height,
         center_x - 2, bow_y + bow_height // 2),
        fill=ribbon_color,
        outline=(255, 224, 179),
        width=3,
    )
    draw.ellipse(
        (center_x + 2, bow_y - bow_height,
         center_x + bow_width, bow_y + bow_height // 2),
        fill=ribbon_color,
        outline=(255, 224, 179),
        width=3,
    )
    knot_radius = max(5, ribbon_width // 2)
    draw.ellipse(
        (center_x - knot_radius, bow_y - knot_radius,
         center_x + knot_radius, bow_y + knot_radius),
        fill=(255, 226, 179),
        outline=ribbon_color,
        width=2,
    )
    lights.append(
        (center_x, top + height // 3, ribbon_color, max(12, width // 5))
    )


def _draw_tree(
    draw: ImageDraw.ImageDraw,
    lights: list[tuple[int, int, RGBColor, int]],
    rng: np.random.Generator,
) -> None:
    center_x = 875

    # Trunk and layered evergreen silhouette.
    draw.rectangle((842, 820, 910, 1020), fill=(83, 48, 31))
    tiers = [
        (95, 385, 690, (34, 164, 88)),
        (270, 570, 760, (31, 190, 100)),
        (455, 745, 840, (28, 212, 112)),
        (650, 860, 930, (25, 178, 92)),
    ]
    for top, half_width, bottom, color in tiers:
        draw.polygon(
            [
                (center_x, top),
                (center_x - half_width, bottom),
                (center_x + half_width, bottom),
            ],
            fill=color,
            outline=(76, 182, 106),
        )
        draw.line(
            (center_x - half_width + 28, bottom - 10, center_x, top + 50,
             center_x + half_width - 28, bottom - 10),
            fill=(100, 205, 132),
            width=5,
            joint="curve",
        )

    # Soft golden star.
    star_color = (255, 229, 154)
    lights.append((center_x, 104, star_color, 18))
    draw.polygon(
        _star_points(center_x, 104, 49, 21),
        fill=star_color,
        outline=(255, 246, 210),
    )

    # Curved garlands.
    garland_colors = [(255, 190, 85), (255, 92, 80), (105, 210, 158)]
    for index, y in enumerate((370, 535, 690, 835)):
        half = (y - 75) * 0.43
        points = [
            (int(center_x - half), y + 34),
            (int(center_x - half * 0.35), y - 10),
            (int(center_x + half * 0.35), y + 48),
            (int(center_x + half), y + 3),
        ]
        draw.line(
            points,
            fill=garland_colors[index % len(garland_colors)],
            width=5,
            joint="curve",
        )

    # Red baubles are a deliberate accent, like the reference tree.
    ornament_colors = [
        (226, 43, 58),
        (239, 61, 70),
        (255, 197, 91),
        (255, 197, 91),
        (88, 183, 205),
    ]
    for _ in range(42):
        y = int(rng.integers(245, 915))
        spread = max(25, int((y - 70) * 0.43))
        x = int(rng.integers(center_x - spread, center_x + spread + 1))
        color = ornament_colors[int(rng.integers(0, len(ornament_colors)))]
        radius = int(rng.integers(6, 12))
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=color,
            outline=(255, 224, 173),
            width=2,
        )
        draw.ellipse(
            (x - radius // 2, y - radius // 2,
             x - radius // 4, y - radius // 4),
            fill=(255, 244, 216),
        )
        lights.append((x, y, color, radius + 9))

    # Fixed red baubles keep the red accents visible and balanced in every render.
    red_ornaments = (
        (824, 300, 14),
        (929, 405, 15),
        (790, 540, 14),
        (982, 640, 15),
        (838, 735, 14),
        (950, 820, 14),
        (885, 575, 13),
    )
    for x, y, radius in red_ornaments:
        red = (228, 43, 57)
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=red,
            outline=(255, 213, 178),
            width=3,
        )
        draw.ellipse(
            (x - radius // 2, y - radius // 2,
             x - radius // 5, y - radius // 5),
            fill=(255, 244, 223),
        )
        lights.append((x, y, (255, 71, 77), radius + 12))

    # Small warm-white bulbs along the branches.
    for _ in range(56):
        y = int(rng.integers(210, 900))
        spread = max(24, int((y - 70) * 0.43))
        x = int(rng.integers(center_x - spread, center_x + spread + 1))
        radius = int(rng.integers(2, 5))
        color = (255, 236, 190)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
        lights.append((x, y, color, radius * 4))

    # A small cluster of brightly wrapped gifts at the foot of the tree.
    _draw_wrapped_gift(
        draw, lights, (724, 914, 812, 990),
        (170, 35, 54), (244, 190, 104),
    )
    _draw_wrapped_gift(
        draw, lights, (918, 916, 1030, 1010),
        (28, 111, 83), (238, 195, 106),
    )
    _draw_wrapped_gift(
        draw, lights, (824, 955, 900, 1024),
        (45, 93, 143), (245, 205, 124),
    )
    _draw_wrapped_gift(
        draw, lights, (930, 835, 1000, 904),
        (178, 45, 61), (239, 205, 135),
    )


def _draw_window_view(
    draw: ImageDraw.ImageDraw,
    lights: list[tuple[int, int, RGBColor, int]],
    rng: np.random.Generator,
) -> None:
    """Paint a snowy night town behind the existing window frame."""
    left, top, right, bottom = 52, 61, 603, 808
    # Lift the mid-tones so the snowy town remains legible after ASCII
    # conversion and the CRT vignette, while keeping a deep-blue night.
    sky_top = np.array((22, 38, 70), dtype=np.float32)
    sky_bottom = np.array((47, 78, 108), dtype=np.float32)
    for y in range(top, bottom):
        blend = (y - top) / max(1, bottom - top - 1)
        color = tuple(np.rint(sky_top * (1 - blend) + sky_bottom * blend).astype(np.uint8))
        draw.line((left, y, right, y), fill=color)

    moon = (492, 176)
    lights.append((moon[0], moon[1], (255, 235, 194), 40))
    draw.ellipse(
        (moon[0] - 32, moon[1] - 32, moon[0] + 32, moon[1] + 32),
        fill=(255, 246, 221),
        outline=(255, 255, 245),
        width=3,
    )
    for _ in range(92):
        x = int(rng.integers(left + 8, right - 8))
        y = int(rng.integers(top + 10, 610))
        radius = int(rng.integers(1, 4))
        shade = int(rng.integers(155, 225))
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(shade, min(238, shade + 12), min(250, shade + 27)),
        )

    buildings = (
        (58, 650, 122, 808), (126, 590, 190, 808), (196, 675, 255, 808),
        (262, 620, 340, 808), (348, 682, 407, 808), (414, 600, 482, 808),
        (489, 658, 602, 808),
    )
    for index, (x0, y0, x1, y1) in enumerate(buildings):
        shade = 48 + (index % 3) * 8
        draw.rectangle(
            (x0, y0, x1, y1),
            fill=(shade, shade + 13, shade + 29),
            outline=(104, 128, 153),
            width=3,
        )
        for wx in range(x0 + 9, x1 - 5, 16):
            for wy in range(y0 + 16, y1 - 12, 24):
                if rng.random() < 0.76:
                    warm = (
                        255,
                        int(rng.integers(194, 232)),
                        int(rng.integers(139, 190)),
                    )
                    draw.rectangle((wx, wy, wx + 8, wy + 14), fill=warm)

    draw.line(
        (left, 772, 145, 760, 205, 775, 274, 758, 345, 770, 425, 756,
         505, 770, right, 759),
        fill=(218, 235, 248),
        width=5,
        joint="curve",
    )
    draw.rectangle((left, 779, right, bottom), fill=(27, 45, 67))
    for _ in range(62):
        x = int(rng.integers(left + 4, right - 4))
        y = int(rng.integers(80, 755))
        radius = int(rng.integers(1, 4))
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(212, 230, 246),
        )


def _draw_cat(
    draw: ImageDraw.ImageDraw,
    *,
    eyes_open: bool = True,
    head_visible: bool = True,
    tail_visible: bool = True,
) -> None:
    fur = (190, 198, 207)
    fur_light = (224, 228, 233)
    fur_shadow = (130, 143, 156)
    inner_ear = (225, 145, 157)
    dark = (33, 39, 49)

    # Tail sits behind the body and can be omitted for independent animation.
    if tail_visible:
        draw.line(
            [(630, 824), (730, 805), (790, 720), (774, 638), (727, 610)],
            fill=fur_shadow,
            width=55,
            joint="curve",
        )
        draw.line(
            [(630, 824), (730, 805), (790, 720), (774, 638), (727, 610)],
            fill=fur,
            width=42,
            joint="curve",
        )

    # Body and paws.
    draw.ellipse((250, 525, 710, 1055), fill=fur_shadow)
    draw.ellipse((267, 515, 695, 1046), fill=fur, outline=(109, 124, 140), width=7)
    draw.ellipse((302, 820, 455, 1032), fill=fur_light, outline=(151, 162, 174), width=4)
    draw.ellipse((490, 820, 650, 1032), fill=fur_light, outline=(151, 162, 174), width=4)
    draw.ellipse((300, 970, 466, 1047), fill=(231, 234, 237))
    draw.ellipse((487, 970, 655, 1047), fill=(231, 234, 237))

    if head_visible:
        # Head, ears and inner-ear markings.
        draw.polygon([(275, 360), (305, 155), (444, 315)], fill=fur_shadow)
        draw.polygon([(490, 315), (635, 145), (660, 376)], fill=fur_shadow)
        draw.polygon([(300, 330), (319, 202), (411, 320)], fill=inner_ear)
        draw.polygon([(536, 316), (627, 198), (638, 340)], fill=inner_ear)
        draw.ellipse((255, 230, 675, 650), fill=fur, outline=(105, 121, 139), width=8)
        draw.ellipse((278, 248, 648, 625), fill=fur_light)

        # Soft forehead and cheek markings.
        for x in (385, 455, 525):
            draw.arc((x - 26, 270, x + 24, 390), 195, 335, fill=fur_shadow, width=7)
        draw.ellipse((295, 474, 390, 548), fill=(231, 163, 169))
        draw.ellipse((540, 474, 635, 548), fill=(231, 163, 169))

        # Large green eyes, dark pupils and catchlights.
        if eyes_open:
            eye_white = (228, 237, 224)
            iris = (72, 155, 108)
            for cx in (388, 540):
                draw.ellipse((cx - 48, 393, cx + 48, 506), fill=eye_white, outline=(82, 99, 108), width=4)
                draw.ellipse((cx - 35, 407, cx + 35, 493), fill=iris, outline=(27, 76, 62), width=3)
                draw.ellipse((cx - 17, 414, cx + 18, 491), fill=dark)
                draw.ellipse((cx - 20, 417, cx - 4, 436), fill=(255, 255, 255))
                draw.ellipse((cx + 11, 454, cx + 21, 465), fill=(218, 238, 225))
                draw.arc((cx - 49, 390, cx + 49, 509), 190, 350, fill=(72, 84, 94), width=5)
        else:
            for cx in (388, 540):
                draw.arc((cx - 49, 425, cx + 49, 493), 190, 350, fill=dark, width=8)
                draw.line((cx - 35, 464, cx + 35, 464), fill=fur_shadow, width=5)

        # Nose, mouth and whiskers.
        draw.polygon([(451, 535), (477, 535), (464, 554)], fill=(210, 111, 130))
        draw.line((464, 553, 464, 579), fill=(89, 85, 91), width=5)
        draw.arc((430, 559, 466, 594), 0, 110, fill=(89, 85, 91), width=4)
        draw.arc((463, 559, 500, 594), 70, 180, fill=(89, 85, 91), width=4)
        for side in (-1, 1):
            origin_x = 430 if side < 0 else 500
            for offset in (-17, 8, 31):
                draw.line(
                    (origin_x, 554 + offset, origin_x + side * 115, 540 + offset * 2),
                    fill=(110, 125, 137),
                    width=3,
                )

    # Red scarf and bow at the neck.
    draw.polygon([(287, 657), (642, 657), (610, 727), (323, 727)], fill=(173, 43, 58))
    draw.polygon([(574, 691), (652, 708), (629, 850), (570, 808)], fill=(196, 49, 61))
    draw.polygon([(450, 662), (394, 615), (390, 687), (454, 709)], fill=(208, 54, 68))
    draw.polygon([(470, 662), (529, 615), (532, 688), (467, 709)], fill=(208, 54, 68))
    draw.ellipse((442, 643, 483, 689), fill=(241, 111, 119), outline=(255, 195, 177), width=3)
    draw.ellipse((454, 654, 473, 676), fill=(255, 207, 151))

    # Chest patch and subtle fur tufts.
    draw.ellipse((370, 735, 570, 967), fill=(220, 225, 231))
    for x, y in ((335, 580), (365, 595), (580, 585), (605, 565)):
        draw.line((x - 12, y, x + 12, y + 13), fill=(148, 160, 173), width=4)


def create_christmas_artwork(
    size: tuple[int, int] = BASE_SIZE,
    *,
    seed: int = 17,
    eyes_open: bool = True,
    head_visible: bool = True,
    tail_visible: bool = True,
) -> Image.Image:
    """Create the original cat-and-tree illustration as an RGB image."""
    if len(size) != 2 or size[0] <= 0 or size[1] <= 0:
        raise ValueError("size must be a positive (width, height) pair")

    width, height = SCENE_SIZE
    image = Image.new("RGB", SCENE_SIZE, (5, 8, 16))
    draw = ImageDraw.Draw(image)

    # Deep blue-green night gradient.
    top = np.array((5, 8, 17), dtype=np.float32)
    bottom = np.array((13, 26, 29), dtype=np.float32)
    for y in range(height):
        blend = y / max(1, height - 1)
        color = tuple(np.rint(top * (1 - blend) + bottom * blend).astype(np.uint8))
        draw.line((0, y, width, y), fill=color)

    rng = np.random.default_rng(seed)
    lights: list[tuple[int, int, RGBColor, int]] = []

    # Snowy town view sits behind the dark window frame.
    _draw_window_view(draw, lights, rng)

    # Window frame and faint horizontal reflections behind the cat.
    draw.rounded_rectangle((45, 54, 610, 815), radius=16, outline=(64, 87, 108), width=6)
    draw.line((325, 58, 325, 806), fill=(43, 66, 88), width=4)
    draw.line((49, 390, 606, 390), fill=(43, 66, 88), width=4)
    draw.line((60, 110, 590, 110), fill=(58, 82, 103), width=2)
    draw.line((60, 760, 590, 760), fill=(58, 82, 103), width=2)

    # Distant stars and a few soft window lights.
    for _ in range(95):
        x = int(rng.integers(22, 1058))
        y = int(rng.integers(20, 900))
        radius = int(rng.integers(1, 3))
        shade = int(rng.integers(75, 156))
        color = (shade, min(210, shade + 28), min(225, shade + 48))
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

    for x, y, color in ((108, 188, (255, 205, 132)), (550, 152, (164, 202, 210)),
                        (578, 296, (255, 189, 113)), (78, 512, (138, 187, 200))):
        lights.append((x, y, color, 12))
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=color)

    _draw_tree(draw, lights, rng)
    image = _draw_glows(image, lights)
    draw = ImageDraw.Draw(image)

    # Floor reflection under the tree and cat.
    draw.rectangle((0, 1000, width, 1055), fill=(7, 13, 19))
    draw.line((0, 1000, width, 1000), fill=(40, 58, 59), width=3)
    draw.ellipse((190, 995, 770, 1030), fill=(30, 55, 55))
    _draw_cat(
        draw,
        eyes_open=eyes_open,
        head_visible=head_visible,
        tail_visible=tail_visible,
    )

    # A few festive light points in the foreground.
    foreground_lights = [
        (215, 896, (75, 194, 149), 9),
        (687, 902, (255, 194, 86), 10),
        (744, 770, (222, 76, 83), 8),
        (154, 700, (92, 178, 205), 7),
    ]
    image = _draw_glows(image, foreground_lights)
    draw = ImageDraw.Draw(image)
    for x, y, color, radius in foreground_lights:
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

    # Build a portrait canvas around the original undistorted artwork.
    # This preserves the cat and tree proportions while giving the greeting
    # and floating particles breathing room above and below the scene.
    portrait = Image.new("RGB", BASE_SIZE, (5, 8, 17))
    portrait_draw = ImageDraw.Draw(portrait)
    portrait_top = np.array((5, 8, 17), dtype=np.float32)
    portrait_bottom = np.array((13, 26, 29), dtype=np.float32)
    for y in range(BASE_SIZE[1]):
        blend = y / max(1, BASE_SIZE[1] - 1)
        color = tuple(
            np.rint(portrait_top * (1 - blend) + portrait_bottom * blend).astype(np.uint8)
        )
        portrait_draw.line((0, y, BASE_SIZE[0], y), fill=color)

    # Sparse distant stars occupy the negative space around the main scene.
    background_rng = np.random.default_rng(seed + 101)
    for _ in range(190):
        x = int(background_rng.integers(16, BASE_SIZE[0] - 16))
        if background_rng.random() < 0.58:
            y = int(background_rng.integers(24, 390))
        else:
            y = int(background_rng.integers(1510, BASE_SIZE[1] - 20))
        radius = int(background_rng.integers(1, 3))
        brightness = int(background_rng.integers(74, 145))
        star_color = (brightness, min(205, brightness + 25), min(225, brightness + 42))
        portrait_draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=star_color,
        )

    scene_y = (BASE_SIZE[1] - SCENE_SIZE[1]) // 2
    portrait.paste(image, (0, scene_y))

    # A restrained floor reflection continues into the lower portrait area.
    portrait_draw = ImageDraw.Draw(portrait)
    portrait_draw.ellipse(
        (165, scene_y + SCENE_SIZE[1] - 4, 940, scene_y + SCENE_SIZE[1] + 74),
        fill=(10, 25, 29),
    )
    portrait_draw.line(
        (100, scene_y + SCENE_SIZE[1] + 28, 980, scene_y + SCENE_SIZE[1] + 28),
        fill=(27, 47, 49),
        width=2,
    )

    if size != BASE_SIZE:
        portrait = portrait.resize(size, Image.Resampling.LANCZOS)
    return portrait


def render_ascii_christmas_artwork(
    size: tuple[int, int] = BASE_SIZE,
    *,
    columns: int = 150,
    font_size: int = 10,
    color: bool = True,
    seed: int = 17,
    eyes_open: bool = True,
    head_visible: bool = True,
    tail_visible: bool = True,
) -> Image.Image:
    """Generate the illustration and convert it into ASCII glyph artwork."""
    if columns < 1:
        raise ValueError("columns must be greater than zero")
    illustration = create_christmas_artwork(
        size,
        seed=seed,
        eyes_open=eyes_open,
        head_visible=head_visible,
        tail_visible=tail_visible,
    )
    return render_ascii_image(
        illustration,
        columns=columns,
        font_size=font_size,
        color=color,
        background=(2, 4, 9),
        foreground=(226, 232, 235),
    )
