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


    # A fabric tree skirt and dark stand ground the tree on the room floor.
    draw.ellipse(
        (760, 974, 1000, 1058),
        fill=(103, 34, 48),
        outline=(211, 151, 101),
        width=5,
    )
    draw.arc((778, 986, 982, 1047), 185, 355, fill=(237, 177, 115), width=4)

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
    sky_top = np.array((37, 58, 91), dtype=np.float32)
    sky_bottom = np.array((65, 94, 126), dtype=np.float32)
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
        shade = 68 + (index % 3) * 9
        draw.rectangle(
            (x0, y0, x1, y1),
            fill=(shade, shade + 13, shade + 29),
            outline=(142, 165, 190),
            width=4,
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
    draw.rectangle((left, 779, right, bottom), fill=(43, 62, 82))
    for _ in range(62):
        x = int(rng.integers(left + 4, right - 4))
        y = int(rng.integers(80, 755))
        radius = int(rng.integers(1, 4))
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(212, 230, 246),
        )


def _draw_room_shell(draw: ImageDraw.ImageDraw) -> None:
    """Create the warm wall, skirting board, timber floor and rug of the room."""
    # Brighter, warm rose-plaster tones produce enough glyph density to read
    # as a lit interior wall after the image is converted to ASCII characters.
    wall_top = np.array((145, 95, 98), dtype=np.float32)
    wall_bottom = np.array((175, 111, 88), dtype=np.float32)
    for y in range(928):
        blend = y / 927
        color = tuple(
            np.rint(wall_top * (1 - blend) + wall_bottom * blend).astype(np.uint8)
        )
        draw.line((0, y, 1079, y), fill=color)

    # Very restrained wall-panelling lines remain visible around the tree.
    for x in (690, 830, 970):
        draw.line((x, 65, x, 916), fill=(194, 126, 91), width=4)
    draw.line((0, 74, 1080, 74), fill=(226, 155, 103), width=6)

    # A raised wooden skirting board separates the wall from the floor.
    draw.rectangle((0, 925, 1079, 952), fill=(126, 72, 49))
    draw.line((0, 927, 1079, 927), fill=(248, 185, 116), width=7)
    draw.line((0, 950, 1079, 950), fill=(58, 32, 28), width=4)

    floor_top = np.array((160, 106, 73), dtype=np.float32)
    floor_bottom = np.array((126, 77, 53), dtype=np.float32)
    for y in range(953, 1056):
        blend = (y - 953) / 102
        color = tuple(
            np.rint(floor_top * (1 - blend) + floor_bottom * blend).astype(np.uint8)
        )
        draw.line((0, y, 1079, y), fill=color)

    # Floorboards converge gently toward the back wall.
    for y in (979, 1008, 1037):
        draw.line((0, y, 1079, y), fill=(211, 147, 94), width=4)
    for x in range(-250, 1400, 150):
        draw.line((540, 952, x, 1055), fill=(137, 82, 54), width=3)

    # The cat sits on a soft burgundy rug, visibly inside the room.
    draw.ellipse(
        (145, 958, 790, 1090),
        fill=(119, 46, 61),
        outline=(245, 180, 108),
        width=11,
    )
    draw.ellipse(
        (169, 972, 766, 1077),
        outline=(245, 192, 124),
        width=4,
    )
    draw.arc((190, 982, 742, 1066), 190, 350, fill=(174, 99, 78), width=4)


def _draw_window_trim(draw: ImageDraw.ImageDraw) -> None:
    """Give the snowy exterior a distinct, substantial wooden window frame."""
    draw.rounded_rectangle(
        (38, 47, 617, 831),
        radius=18,
        outline=(39, 24, 23),
        width=24,
    )
    draw.rounded_rectangle(
        (48, 57, 607, 820),
        radius=13,
        outline=(196, 119, 64),
        width=12,
    )
    draw.rounded_rectangle(
        (57, 66, 598, 810),
        radius=9,
        outline=(255, 190, 115),
        width=5,
    )

    # Recessed wooden muntins split the exterior into four visible panes.
    draw.line((325, 66, 325, 810), fill=(43, 27, 25), width=15)
    draw.line((320, 70, 320, 805), fill=(232, 157, 91), width=7)
    draw.line((56, 390, 600, 390), fill=(43, 27, 25), width=15)
    draw.line((60, 385, 596, 385), fill=(232, 157, 91), width=7)

    # Deep sill, with a warm highlight on its inside-facing edge.
    draw.rounded_rectangle(
        (25, 805, 634, 850),
        radius=8,
        fill=(127, 70, 43),
        outline=(49, 28, 25),
        width=7,
    )
    draw.line((39, 812, 621, 812), fill=(255, 197, 121), width=7)
    draw.line((38, 844, 622, 844), fill=(57, 31, 27), width=5)


def _draw_curtains(draw: ImageDraw.ImageDraw) -> None:
    """Frame the window with softly pleated Christmas-red curtains."""
    # Curtain rail and finials.
    draw.line((22, 43, 641, 43), fill=(75, 43, 32), width=10)
    draw.line((28, 39, 635, 39), fill=(214, 159, 98), width=3)
    for x in (22, 641):
        draw.ellipse((x - 8, 34, x + 8, 51), fill=(220, 164, 103))

    draw.polygon(
        [
            (40, 53), (119, 53), (108, 165), (124, 278),
            (107, 398), (123, 520), (112, 660), (133, 824), (42, 824),
        ],
        fill=(148, 37, 57),
        outline=(226, 112, 92),
    )
    draw.polygon(
        [
            (544, 53), (625, 53), (616, 171), (632, 288),
            (612, 410), (628, 540), (613, 680), (634, 824), (570, 824),
        ],
        fill=(148, 37, 57),
        outline=(226, 112, 92),
    )

    # Fold highlights and narrow gold tie-backs make the fabric read clearly.
    for points in (
        [(58, 65), (73, 220), (61, 400), (79, 610), (88, 810)],
        [(94, 65), (106, 250), (91, 430), (108, 650), (113, 810)],
        [(566, 65), (580, 235), (565, 420), (584, 630), (590, 810)],
        [(604, 65), (614, 245), (600, 430), (616, 650), (619, 810)],
    ):
        draw.line(points, fill=(224, 94, 91), width=8, joint="curve")
    draw.line((48, 474, 116, 491), fill=(223, 166, 105), width=7)
    draw.line((562, 491, 620, 475), fill=(223, 166, 105), width=7)
    for cx, cy in ((82, 483), (590, 483)):
        draw.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=(235, 190, 124))




def _draw_wall_sconce(
    draw: ImageDraw.ImageDraw,
    lights: list[tuple[int, int, RGBColor, int]],
) -> None:
    """Add a small warm wall lamp to make the living-room setting feel lit."""
    cx, cy = 700, 278
    lights.append((cx, cy + 10, (255, 190, 118), 54))
    draw.rounded_rectangle(
        (cx - 11, cy - 34, cx + 11, cy + 28),
        radius=6,
        fill=(111, 65, 43),
        outline=(227, 166, 100),
        width=4,
    )
    draw.polygon(
        (
            (cx - 30, cy - 12),
            (cx + 30, cy - 12),
            (cx + 19, cy - 43),
            (cx - 19, cy - 43),
        ),
        fill=(202, 126, 72),
        outline=(245, 188, 118),
    )
    draw.ellipse(
        (cx - 16, cy - 20, cx + 16, cy + 7),
        fill=(255, 225, 167),
        outline=(255, 244, 211),
        width=3,
    )
    draw.line(
        (cx - 8, cy + 27, cx + 8, cy + 27),
        fill=(246, 191, 122),
        width=4,
    )

def _draw_radiator(draw: ImageDraw.ImageDraw) -> None:
    """Add a low radiator beneath the sill to reinforce the indoor setting."""
    draw.rounded_rectangle(
        (111, 852, 500, 919),
        radius=9,
        fill=(166, 128, 99),
        outline=(238, 183, 117),
        width=6,
    )
    draw.line((123, 857, 487, 857), fill=(255, 214, 157), width=6)
    for x in range(130, 487, 26):
        draw.rounded_rectangle(
            (x, 864, x + 15, 909),
            radius=5,
            fill=(95, 67, 54),
            outline=(216, 154, 94),
            width=3,
        )
    draw.line((107, 872, 96, 872, 96, 917), fill=(186, 132, 85), width=5)


def _draw_cat(
    draw: ImageDraw.ImageDraw,
    *,
    eyes_open: bool = True,
    head_visible: bool = True,
    tail_visible: bool = True,
    ears_visible: bool = True,
    body_visible: bool = True,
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

    # A softly tapered seated torso with narrower forelegs and distinct paws.
    if body_visible:
        draw.ellipse((246, 521, 714, 1057), fill=fur_shadow)
        draw.ellipse((263, 514, 697, 1048), fill=fur, outline=(109, 124, 140), width=7)
        draw.ellipse((284, 560, 676, 1000), fill=(177, 188, 199))

        # Forelegs taper toward the wrists instead of reading as two large tubes.
        draw.polygon(
            ((326, 780), (345, 760), (411, 760), (432, 790),
             (426, 965), (410, 993), (340, 993), (324, 966)),
            fill=(222, 227, 232),
            outline=(151, 162, 174),
        )
        draw.polygon(
            ((518, 760), (584, 760), (606, 780), (608, 966),
             (592, 993), (522, 993), (506, 965)),
            fill=(222, 227, 232),
            outline=(151, 162, 174),
        )

        # Separate, softer paws with visible toe grooves.
        draw.ellipse((310, 950, 444, 1048), fill=(241, 242, 240),
                     outline=(171, 181, 190), width=3)
        draw.ellipse((500, 950, 634, 1048), fill=(241, 242, 240),
                     outline=(171, 181, 190), width=3)
        for x in (344, 375, 406, 534, 565, 596):
            draw.arc((x - 10, 972, x + 11, 1010), 205, 325,
                     fill=(148, 160, 171), width=3)

        # Irregular short fur strokes give the ASCII conversion more grey values.
        fur_strokes = (
            ((283, 627, 323, 663), 160),
            ((274, 690, 317, 723), 150),
            ((277, 756, 316, 781), 168),
            ((300, 857, 327, 883), 174),
            ((310, 900, 337, 924), 157),
            ((632, 625, 674, 660), 160),
            ((647, 690, 687, 721), 150),
            ((642, 752, 682, 780), 168),
            ((611, 856, 639, 882), 174),
            ((604, 902, 632, 926), 157),
        )
        for (x1, y1, x2, y2), shade in fur_strokes:
            draw.arc((x1, y1, x2, y2), 205, 330, fill=(shade, shade + 6, shade + 12), width=3)

        # Fine shoulder and chest shading, kept deliberately sparse for ASCII clarity.
        for points in (
            ((348, 610), (371, 633), (378, 661)),
            ((392, 595), (414, 621), (420, 646)),
            ((548, 596), (526, 621), (520, 646)),
            ((588, 612), (564, 635), (557, 660)),
            ((365, 724), (390, 742), (398, 766)),
            ((565, 724), (542, 742), (534, 766)),
        ):
            draw.line(points, fill=(202, 211, 220), width=3, joint="curve")

    if head_visible:
        # Ears can be omitted from this layer and animated as separate ASCII sprites.
        if ears_visible:
            draw.polygon([(275, 360), (305, 155), (444, 315)], fill=fur_shadow)
            draw.polygon([(490, 315), (635, 145), (660, 376)], fill=fur_shadow)
            draw.polygon([(300, 330), (319, 202), (411, 320)], fill=inner_ear)
            draw.polygon([(536, 316), (627, 198), (638, 340)], fill=inner_ear)
        # Slightly smaller head-to-body ratio and a softer, less circular cheek line.
        draw.ellipse((270, 240, 660, 640), fill=fur, outline=(105, 121, 139), width=8)
        draw.ellipse((288, 256, 642, 622), fill=fur_light)

        # Irregular forehead tufts and fine tabby-like shading, not repeated loops.
        draw.arc((382, 268, 416, 369), 198, 326, fill=fur_shadow, width=6)
        draw.arc((441, 259, 482, 371), 193, 330, fill=(145, 157, 170), width=6)
        draw.arc((511, 272, 544, 369), 205, 333, fill=fur_shadow, width=6)
        draw.line((410, 288, 422, 315, 419, 338), fill=(204, 211, 219), width=3)
        draw.line((504, 288, 494, 315, 498, 338), fill=(204, 211, 219), width=3)
        draw.ellipse((314, 481, 376, 528), fill=(222, 164, 169))
        draw.ellipse((554, 481, 616, 528), fill=(222, 164, 169))

        # Smaller almond-shaped green eyes with a clear upper lid and vertical pupil.
        if eyes_open:
            eye_white = (232, 238, 230)
            iris = (76, 151, 105)
            for cx in (392, 538):
                eye_shape = (
                    (cx - 35, 448), (cx - 27, 421), (cx - 8, 411),
                    (cx + 12, 411), (cx + 28, 422), (cx + 35, 448),
                    (cx + 24, 473), (cx, 481), (cx - 25, 473),
                )
                draw.polygon(eye_shape, fill=eye_white, outline=(72, 88, 85))
                draw.ellipse((cx - 23, 416, cx + 23, 478), fill=iris,
                             outline=(35, 86, 62), width=3)
                draw.ellipse((cx - 8, 418, cx + 8, 480), fill=dark)
                draw.ellipse((cx - 13, 423, cx - 5, 434), fill=(255, 255, 255))
                draw.ellipse((cx + 7, 454, cx + 13, 461), fill=(224, 240, 225))
                draw.line((cx - 34, 447, cx - 24, 424, cx, 413,
                           cx + 25, 424, cx + 34, 447),
                          fill=(61, 75, 75), width=4)
        else:
            for cx in (392, 538):
                draw.arc((cx - 35, 429, cx + 35, 482), 190, 350, fill=dark, width=6)
                draw.line((cx - 24, 461, cx + 24, 461), fill=fur_shadow, width=3)

        # Soft muzzle pads, a small pink nose and delicate whisker follicles.
        draw.ellipse((421, 523, 463, 561), fill=(235, 235, 229))
        draw.ellipse((465, 523, 507, 561), fill=(235, 235, 229))
        draw.ellipse((428, 530, 449, 551), fill=(245, 241, 234))
        draw.ellipse((479, 530, 500, 551), fill=(245, 241, 234))
        draw.polygon([(451, 531), (477, 531), (464, 547)], fill=(211, 121, 139))
        for x, y in ((421, 540), (433, 552), (495, 540), (507, 552)):
            draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(100, 111, 119))
        draw.line((464, 549, 464, 572), fill=(89, 85, 91), width=4)
        draw.arc((434, 554, 466, 590), 0, 110, fill=(89, 85, 91), width=3)
        draw.arc((462, 554, 494, 590), 70, 180, fill=(89, 85, 91), width=3)
        for side in (-1, 1):
            origin_x = 432 if side < 0 else 496
            for offset in (-9, 9, 26):
                draw.line(
                    (origin_x, 546 + offset, origin_x + side * 82, 534 + offset * 2),
                    fill=(126, 139, 148),
                    width=2,
                )

    if body_visible:
        # Red scarf and bow at the neck.
        draw.polygon([(287, 657), (642, 657), (610, 727), (323, 727)], fill=(173, 43, 58))
        draw.polygon([(574, 691), (652, 708), (629, 850), (570, 808)], fill=(196, 49, 61))
        draw.polygon([(450, 662), (394, 615), (390, 687), (454, 709)], fill=(208, 54, 68))
        draw.polygon([(470, 662), (529, 615), (532, 688), (467, 709)], fill=(208, 54, 68))
        draw.ellipse((442, 643, 483, 689), fill=(241, 111, 119), outline=(255, 195, 177), width=3)
        draw.ellipse((454, 654, 473, 676), fill=(255, 207, 151))

        # A narrower chest bib and layered fur at the shoulder/neck transition.
        draw.ellipse((389, 748, 551, 948), fill=(220, 225, 231))
        for x, y in ((335, 580), (365, 595), (580, 585), (605, 565)):
            draw.line((x - 12, y, x + 12, y + 13), fill=(148, 160, 173), width=4)
        for points in (
            ((318, 650), (337, 670), (344, 694)),
            ((330, 699), (349, 716), (354, 738)),
            ((612, 650), (592, 670), (586, 694)),
            ((600, 699), (581, 716), (576, 738)),
            ((372, 886), (386, 899), (389, 917)),
            ((558, 886), (544, 899), (541, 917)),
        ):
            draw.line(points, fill=(180, 191, 201), width=3, joint="curve")


def create_christmas_artwork(
    size: tuple[int, int] = BASE_SIZE,
    *,
    seed: int = 17,
    eyes_open: bool = True,
    head_visible: bool = True,
    tail_visible: bool = True,
    ears_visible: bool = True,
    body_visible: bool = True,
) -> Image.Image:
    """Create the original cat-and-tree illustration as an RGB image."""
    if len(size) != 2 or size[0] <= 0 or size[1] <= 0:
        raise ValueError("size must be a positive (width, height) pair")

    width, height = SCENE_SIZE
    image = Image.new("RGB", SCENE_SIZE, (55, 35, 38))
    draw = ImageDraw.Draw(image)

    # Establish the warm indoor room first; the snowy town is painted only
    # inside the window opening, then framed by timber and curtains.
    _draw_room_shell(draw)
    rng = np.random.default_rng(seed)
    lights: list[tuple[int, int, RGBColor, int]] = []
    _draw_window_view(draw, lights, rng)
    _draw_window_trim(draw)
    _draw_curtains(draw)
    _draw_radiator(draw)
    _draw_wall_sconce(draw, lights)

    _draw_tree(draw, lights, rng)
    image = _draw_glows(image, lights)
    draw = ImageDraw.Draw(image)

    # The cat is layered over the rug and the rest of the indoor room.
    _draw_cat(
        draw,
        eyes_open=eyes_open,
        head_visible=head_visible,
        tail_visible=tail_visible,
        ears_visible=ears_visible,
        body_visible=body_visible,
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
    scene_y = (BASE_SIZE[1] - SCENE_SIZE[1]) // 2
    portrait = Image.new("RGB", BASE_SIZE, (72, 44, 47))
    portrait_draw = ImageDraw.Draw(portrait)

    # Extend the same room beyond the central artwork: the empty upper area is
    # the warm wall, while the lower portrait area continues as timber flooring.
    # Carry enough warm midtone into the portrait margins so they remain
    # visibly part of the room once the source image is rendered as ASCII.
    wall_top = np.array((142, 92, 98), dtype=np.float32)
    wall_bottom = np.array((169, 108, 91), dtype=np.float32)
    floor_top = np.array((140, 88, 61), dtype=np.float32)
    floor_bottom = np.array((164, 103, 65), dtype=np.float32)
    scene_bottom = scene_y + SCENE_SIZE[1]
    for y in range(BASE_SIZE[1]):
        if y < scene_y:
            blend = y / max(1, scene_y)
            color = tuple(
                np.rint(wall_top * (1 - blend) + wall_bottom * blend).astype(np.uint8)
            )
        elif y >= scene_bottom:
            blend = (y - scene_bottom) / max(1, BASE_SIZE[1] - scene_bottom - 1)
            color = tuple(
                np.rint(floor_top * (1 - blend) + floor_bottom * blend).astype(np.uint8)
            )
        else:
            color = (72, 44, 45)
        portrait_draw.line((0, y, BASE_SIZE[0], y), fill=color)

    # Subtle wall panelling and a ceiling cornice make the upper negative space
    # feel like part of the same living room instead of a black letterbox.
    portrait_draw.line((0, 54, BASE_SIZE[0], 54), fill=(246, 180, 119), width=7)
    portrait_draw.line((0, 74, BASE_SIZE[0], 74), fill=(164, 99, 78), width=4)
    for x in (74, 350, 720, 1006):
        portrait_draw.line((x, 86, x, scene_y - 22), fill=(190, 119, 89), width=4)

    # Extend floorboard seams beyond the lower edge of the scene.
    for y in (1570, 1675, 1780, 1885):
        portrait_draw.line((0, y, BASE_SIZE[0], y), fill=(205, 132, 79), width=4)
    for x in (150, 390, 650, 900):
        portrait_draw.line(
            (540, scene_bottom, x, BASE_SIZE[1]),
            fill=(126, 76, 49),
            width=4,
        )
    portrait.paste(image, (0, scene_y))

    # A restrained floor reflection continues into the lower portrait area.
    portrait_draw = ImageDraw.Draw(portrait)
    portrait_draw.ellipse(
        (165, scene_y + SCENE_SIZE[1] - 4, 940, scene_y + SCENE_SIZE[1] + 74),
        fill=(42, 25, 27),
    )
    portrait_draw.line(
        (100, scene_y + SCENE_SIZE[1] + 28, 980, scene_y + SCENE_SIZE[1] + 28),
        fill=(132, 81, 57),
        width=3,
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
    ears_visible: bool = True,
    body_visible: bool = True,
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
        ears_visible=ears_visible,
        body_visible=body_visible,
    )
    return render_ascii_image(
        illustration,
        columns=columns,
        font_size=font_size,
        color=color,
        background=(2, 4, 9),
        foreground=(226, 232, 235),
    )
