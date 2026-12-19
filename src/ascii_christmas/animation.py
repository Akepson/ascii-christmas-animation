"""Deterministic frame generator for the Christmas ASCII animation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterator

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from ascii_christmas.artwork import (
    create_christmas_artwork,
    render_ascii_christmas_artwork,
)
from ascii_christmas.effects import CRTConfig, CRTProcessor
from ascii_christmas.particle_engine import (
    create_particle_state,
    sample_image_targets,
    step_particles,
)
from ascii_christmas.renderer import render_ascii_image

RGBColor = tuple[int, int, int]
GREETING_TEXT = "Merry Christmas Erica"
GREETING_LETTER_INTERVAL = 0.105
GREETING_INITIAL_DELAY = 0.12

# (x, starting_y, ending_y, sprite_index, opacity, stagger_seconds)
# Keep hearts around the cat and tree, away from the top-line greeting.
GREETING_HEART_LAYOUT = (
    (0.12, 0.82, 0.42, 2, 0.72, 0.00),
    (0.21, 0.76, 0.35, 0, 0.96, 0.38),
    (0.30, 0.86, 0.54, 1, 0.66, 0.76),
    (0.70, 0.80, 0.38, 0, 0.92, 0.19),
    (0.80, 0.92, 0.55, 1, 0.66, 0.95),
    (0.89, 0.84, 0.45, 2, 0.76, 0.57),
    (0.64, 0.88, 0.51, 2, 0.58, 1.33),
)


@dataclass(frozen=True, slots=True)
class AnimationConfig:
    """Rendering parameters for the portrait animation."""

    canvas_size: tuple[int, int] = (1080, 1920)
    fps: int = 60
    duration_seconds: float = 18.0
    particle_count: int = 2600
    ascii_columns: int = 150
    ascii_font_size: int = 10
    reveal_seconds: float = 3.2
    greeting_start_seconds: float = 10.0
    fade_start_seconds: float = 16.4
    seed: int = 17

    def __post_init__(self) -> None:
        if len(self.canvas_size) != 2 or any(value <= 0 for value in self.canvas_size):
            raise ValueError("canvas_size must contain positive width and height")
        if self.fps < 1:
            raise ValueError("fps must be greater than zero")
        if not math.isfinite(self.duration_seconds) or self.duration_seconds <= 0:
            raise ValueError("duration_seconds must be finite and greater than zero")
        if self.particle_count < 0:
            raise ValueError("particle_count cannot be negative")
        if self.ascii_columns < 1 or self.ascii_font_size < 1:
            raise ValueError("ASCII columns and font size must be greater than zero")
        if not math.isfinite(self.reveal_seconds) or self.reveal_seconds <= 0:
            raise ValueError("reveal_seconds must be finite and greater than zero")
        if not 0 <= self.greeting_start_seconds < self.duration_seconds:
            raise ValueError("greeting_start_seconds must be within the animation")
        if not 0 <= self.fade_start_seconds < self.duration_seconds:
            raise ValueError("fade_start_seconds must be within the animation")

    @property
    def frame_count(self) -> int:
        """Total number of frames in the animation."""
        return int(round(self.fps * self.duration_seconds))


def _smoothstep(value: float) -> float:
    value = min(1.0, max(0.0, value))
    return value * value * (3.0 - 2.0 * value)


def _cubic_bezier_points(
    start: tuple[float, float],
    control_1: tuple[float, float],
    control_2: tuple[float, float],
    end: tuple[float, float],
    *,
    steps: int = 18,
) -> list[tuple[float, float]]:
    """Sample a cubic Bézier curve into evenly spaced points."""
    if steps < 1:
        raise ValueError("steps must be greater than zero")

    points: list[tuple[float, float]] = []
    for index in range(steps + 1):
        progress = index / steps
        inverse = 1.0 - progress
        x = (
            inverse**3 * start[0]
            + 3 * inverse**2 * progress * control_1[0]
            + 3 * inverse * progress**2 * control_2[0]
            + progress**3 * end[0]
        )
        y = (
            inverse**3 * start[1]
            + 3 * inverse**2 * progress * control_1[1]
            + 3 * inverse * progress**2 * control_2[1]
            + progress**3 * end[1]
        )
        points.append((x, y))
    return points


def _particle_overlay(
    state,
    size: tuple[int, int],
    *,
    opacity: float,
) -> Image.Image:
    width, height = size
    glow_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    core_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)
    core_draw = ImageDraw.Draw(core_layer)
    alpha = int(150 * min(1.0, max(0.0, opacity)))

    for position, color, is_alive in zip(state.positions, state.colors, state.alive):
        if not is_alive:
            continue
        x, y = float(position[0]), float(position[1])
        if x < -4 or y < -4 or x >= width + 4 or y >= height + 4:
            continue
        px, py = round(x), round(y)
        rgb = tuple(int(channel) for channel in color)
        glow_radius = 4
        core_radius = 1
        glow_draw.ellipse(
            (px - glow_radius, py - glow_radius, px + glow_radius, py + glow_radius),
            fill=(*rgb, alpha // 2),
        )
        core_draw.ellipse(
            (px - core_radius, py - core_radius, px + core_radius, py + core_radius),
            fill=(*rgb, min(255, alpha + 65)),
        )

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(4))
    return Image.alpha_composite(glow_layer, core_layer)


def _draw_heart(
    draw: ImageDraw.ImageDraw,
    center: tuple[int, int],
    size: int,
    color: tuple[int, int, int, int],
) -> None:
    x, y = center
    radius = size // 3
    draw.ellipse((x - radius * 2, y - radius, x, y + radius), fill=color)
    draw.ellipse((x, y - radius, x + radius * 2, y + radius), fill=color)
    draw.polygon(
        ((x - radius * 2, y), (x + radius * 2, y), (x, y + size)),
        fill=color,
    )


def _load_greeting_font(font_size: int) -> ImageFont.ImageFont:
    """Load a scalable greeting font on macOS, Linux and Windows."""
    font_candidates = (
        "DejaVuSans-Bold.ttf",
        "LiberationSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    )
    for name in font_candidates:
        try:
            return ImageFont.truetype(name, font_size)
        except OSError:
            continue

    # Pillow 10.1+ bundles a scalable Aileron fallback. Calling the
    # zero-argument form would use a tiny bitmap font on some machines.
    try:
        return ImageFont.load_default(size=font_size)
    except TypeError as error:
        raise RuntimeError(
            "A scalable greeting font requires Pillow 10.1 or newer."
        ) from error


def _fit_greeting_font(
    text: str,
    canvas_width: int,
    preferred_size: int,
) -> ImageFont.ImageFont:
    """Scale the greeting font down until the complete message fits the canvas."""
    max_width = canvas_width * 0.92
    font_size = max(8, preferred_size)

    while True:
        font = _load_greeting_font(font_size)
        measured_width = font.getlength(text) + 4  # Allow for the text outline.
        if measured_width <= max_width or font_size == 8:
            return font

        scaled_size = int(font_size * max_width / measured_width)
        font_size = max(8, min(font_size - 1, scaled_size))



def _render_ascii_mask(
    mask: Image.Image,
    *,
    color: RGBColor,
    columns: int,
    font_size: int,
) -> Image.Image:
    """Turn a white-on-black silhouette into transparent coloured ASCII glyphs."""
    source = Image.new("RGB", mask.size, (0, 0, 0))
    source.paste(mask.convert("RGB"))
    rendered = render_ascii_image(
        source,
        columns=columns,
        font_size=font_size,
        color=True,
        background=(0, 0, 0),
    )
    rendered = ImageOps.fit(
        rendered, mask.size, method=Image.Resampling.LANCZOS
    )

    luminance = np.asarray(rendered.convert("L"), dtype=np.uint8)
    alpha = np.clip(
        (luminance.astype(np.float32) - 2.0) * (255.0 / 245.0),
        0,
        255,
    ).astype(np.uint8)
    layer = Image.new("RGBA", mask.size, (*color, 0))
    layer.putalpha(Image.fromarray(alpha, mode="L"))
    return layer


def _prepare_ascii_greeting(
    config: AnimationConfig,
) -> tuple[Image.Image, Image.Image, tuple[int, int, int, int], tuple[int, ...]]:
    """Build the personalized greeting and per-character reveal boundaries."""
    width, height = config.canvas_size
    mask = Image.new("L", config.canvas_size, 0)
    draw = ImageDraw.Draw(mask)
    font = _fit_greeting_font(
        GREETING_TEXT,
        canvas_width=width,
        preferred_size=max(12, round(width * 0.10)),
    )
    bounds = draw.textbbox((0, 0), GREETING_TEXT, font=font, stroke_width=2)
    text_width = bounds[2] - bounds[0]
    x = (width - text_width) // 2 - bounds[0]
    y = max(12, round(height * 0.055))
    draw.text(
        (x, y),
        GREETING_TEXT,
        font=font,
        fill=255,
        stroke_width=2,
        stroke_fill=255,
    )

    # Give the message a little more vertical resolution so each letter
    # remains recognisable when it is built from ASCII glyphs.
    original_bounds = mask.getbbox()
    if original_bounds is None:
        raise RuntimeError("The greeting text mask is empty")
    text_shape = mask.crop(original_bounds)
    text_shape = text_shape.resize(
        (
            text_shape.width,
            max(text_shape.height, round(text_shape.height * 1.4)),
        ),
        Image.Resampling.LANCZOS,
    )
    ascii_mask = Image.new("L", config.canvas_size, 0)
    ascii_mask.paste(text_shape, (original_bounds[0], y))

    # Use a finer ASCII grid for the title than for the illustration, keeping
    # the complete phrase easy to read on a phone without switching back to
    # a conventional vector-font overlay.
    greeting_columns = max(
        config.ascii_columns,
        min(width // 3, config.ascii_columns * 2),
    )
    ascii_text = _render_ascii_mask(
        ascii_mask,
        color=(255, 242, 220),
        columns=greeting_columns,
        font_size=config.ascii_font_size,
    )
    alpha = ascii_text.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None:
        raise RuntimeError("The ASCII greeting renderer produced an empty layer")

    glow_alpha = alpha.filter(
        ImageFilter.GaussianBlur(max(3, round(width * 0.0045)))
    )
    glow = Image.new("RGBA", config.canvas_size, (255, 185, 112, 0))
    glow.putalpha(glow_alpha.point(lambda value: round(value * 0.68)))

    # Map each source-font character edge onto the rendered ASCII glyph layer.
    # This reveals whole characters in sequence instead of wiping across pixels.
    letter_boundaries: list[int] = []
    previous_edge = bounds[0]
    for character_index in range(1, len(GREETING_TEXT) + 1):
        source_edge = x + round(font.getlength(GREETING_TEXT[:character_index]))
        fraction = min(1.0, max(0.0, (source_edge - x) / max(1, text_width)))
        target_edge = bounds[0] + round(fraction * (bounds[2] - bounds[0]))
        target_edge = min(bounds[2], max(previous_edge + 1, target_edge))
        letter_boundaries.append(target_edge)
        previous_edge = target_edge
    letter_boundaries[-1] = bounds[2]
    return ascii_text, glow, bounds, tuple(letter_boundaries)


def _prepare_ascii_heart_sprite(
    size: int,
    *,
    color: RGBColor,
    font_size: int,
) -> Image.Image:
    """Render a heart silhouette as a compact cluster of ASCII glyphs."""
    mask_size = (160, 140)
    mask = Image.new("L", mask_size, 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((15, 8, 79, 70), fill=255)
    draw.ellipse((81, 8, 145, 70), fill=255)
    draw.polygon(((15, 39), (145, 39), (80, 137)), fill=255)

    heart = _render_ascii_mask(
        mask,
        color=color,
        columns=14,
        font_size=font_size,
    )
    bounds = heart.getchannel("A").getbbox()
    if bounds is None:
        raise RuntimeError("The ASCII heart renderer produced an empty layer")
    heart = heart.crop(bounds)
    target_height = max(20, round(size * 0.88))
    return heart.resize(
        (size, target_height),
        Image.Resampling.LANCZOS,
    )


def _prepare_ascii_heart_sprites(
    config: AnimationConfig,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    width = config.canvas_size[0]
    return (
        _prepare_ascii_heart_sprite(
            max(44, round(width * 0.066)),
            color=(255, 126, 171),
            font_size=config.ascii_font_size,
        ),
        _prepare_ascii_heart_sprite(
            max(40, round(width * 0.060)),
            color=(255, 158, 187),
            font_size=config.ascii_font_size,
        ),
        _prepare_ascii_heart_sprite(
            max(36, round(width * 0.052)),
            color=(249, 112, 158),
            font_size=config.ascii_font_size,
        ),
    )



def _cat_eyes_open(time_seconds: float) -> bool:
    """Keep the cat sleepy during the reveal, then blink naturally."""
    if time_seconds < 6.8:
        return False
    blink_windows = ((8.95, 0.18), (11.85, 0.16), (14.55, 0.19), (15.75, 0.15))
    return not any(start <= time_seconds < start + duration for start, duration in blink_windows)


def _prepare_head_layers(
    config: AnimationConfig,
) -> tuple[Image.Image, Image.Image, Image.Image, tuple[int, int, int, int]]:
    """Render a headless ASCII base and transparent open/closed head sprites."""
    size = config.canvas_size
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2

    base = render_ascii_christmas_artwork(
        size, columns=config.ascii_columns, font_size=config.ascii_font_size,
        color=True, seed=config.seed, eyes_open=False, head_visible=False,
        tail_visible=False, body_visible=False,
    )
    opened = render_ascii_christmas_artwork(
        size, columns=config.ascii_columns, font_size=config.ascii_font_size,
        color=True, seed=config.seed, eyes_open=True, head_visible=True,
        tail_visible=False, ears_visible=False, body_visible=False,
    )
    closed = render_ascii_christmas_artwork(
        size, columns=config.ascii_columns, font_size=config.ascii_font_size,
        color=True, seed=config.seed, eyes_open=False, head_visible=True,
        tail_visible=False, ears_visible=False, body_visible=False,
    )
    base = ImageOps.fit(base, size, method=Image.Resampling.LANCZOS)
    opened = ImageOps.fit(opened, size, method=Image.Resampling.LANCZOS)
    closed = ImageOps.fit(closed, size, method=Image.Resampling.LANCZOS)

    box = (
        round(235 * sx), round((scene_y + 125) * sy),
        round(700 * sx), round((scene_y + 680) * sy),
    )
    mask = Image.new("L", size, 0)
    mask_draw = ImageDraw.Draw(mask)

    def point(x: float, y: float) -> tuple[int, int]:
        return round(x * sx), round((scene_y + y) * sy)

    ellipse = (
        round(270 * sx), round((scene_y + 240) * sy),
        round(660 * sx), round((scene_y + 640) * sy),
    )
    mask_draw.ellipse(ellipse, fill=255)
    head_mask = mask.crop(box)

    open_sprite = opened.crop(box).convert("RGBA")
    open_sprite.putalpha(head_mask)
    closed_sprite = closed.crop(box).convert("RGBA")
    closed_sprite.putalpha(head_mask)
    return base, open_sprite, closed_sprite, box




def _prepare_ascii_ear_sprites(
    config: AnimationConfig,
) -> tuple[
    tuple[Image.Image, tuple[int, int], tuple[int, int]],
    tuple[Image.Image, tuple[int, int], tuple[int, int]],
]:
    """Prepare separate left/right ASCII ear sprites with a small hidden overlap."""
    width, height = config.canvas_size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2

    def point(x: float, y: float) -> tuple[int, int]:
        return round(x * sx), round((scene_y + y) * sy)

    # Inset the head cutout slightly to leave a narrow overlap at the ear roots.
    face_cutout = Image.new("L", config.canvas_size, 0)
    ImageDraw.Draw(face_cutout).ellipse(
        (
            round(267 * sx), round((scene_y + 242) * sy),
            round(663 * sx), round((scene_y + 638) * sy),
        ),
        fill=255,
    )

    specs = (
        (
            ((278, 360), (313, 177), (444, 315)),
            ((302, 330), (322, 220), (411, 320)),
            (384, 260),
        ),
        (
            ((490, 315), (628, 167), (660, 376)),
            ((536, 316), (619, 214), (638, 340)),
            (548, 260),
        ),
    )
    prepared = []
    for outer_points, inner_points, root in specs:
        outer_mask = Image.new("L", config.canvas_size, 0)
        ImageDraw.Draw(outer_mask).polygon([point(x, y) for x, y in outer_points], fill=255)
        outer_mask = ImageChops.subtract(outer_mask, face_cutout)

        inner_mask = Image.new("L", config.canvas_size, 0)
        ImageDraw.Draw(inner_mask).polygon([point(x, y) for x, y in inner_points], fill=255)
        inner_mask = ImageChops.subtract(inner_mask, face_cutout)

        outer = _render_ascii_mask(
            outer_mask, color=(190, 198, 207),
            columns=config.ascii_columns, font_size=config.ascii_font_size,
        )
        inner = _render_ascii_mask(
            inner_mask, color=(225, 145, 157),
            columns=config.ascii_columns, font_size=config.ascii_font_size,
        )
        ear = Image.alpha_composite(outer, inner)
        bbox = ear.getchannel("A").getbbox()
        if bbox is None:
            raise RuntimeError("The ASCII ear renderer produced an empty sprite")

        root_canvas = point(*root)
        padding = max(3, round(34 * sx))
        left = max(0, min(bbox[0] - padding, root_canvas[0] - padding))
        top = max(0, min(bbox[1] - padding, root_canvas[1] - padding))
        right = min(width, max(bbox[2] + padding, root_canvas[0] + padding))
        bottom = min(height, max(bbox[3] + padding, root_canvas[1] + padding))
        sprite = ear.crop((left, top, right, bottom))
        pivot = (root_canvas[0] - left, root_canvas[1] - top)
        prepared.append((sprite, (left, top), pivot))

    return prepared[0], prepared[1]


def _ear_flick_angle(time_seconds: float, ear_index: int) -> float:
    """Return a gentle ear sway plus occasional independent alert flicks."""
    if ear_index not in (0, 1):
        raise ValueError("ear_index must be 0 (left) or 1 (right)")
    wake = _smoothstep((time_seconds - 6.8) / 0.75)
    if wake <= 0.0:
        return 0.0

    phase = 0.55 if ear_index == 0 else 2.15
    sway = 1.35 * math.sin((time_seconds - 7.0) * 1.55 + phase)
    if ear_index == 0:
        flicks = (
            (8.15, 7.2, 0.14), (10.45, -5.6, 0.16),
            (12.65, -6.2, 0.15), (15.05, 5.8, 0.14),
        )
    else:
        flicks = (
            (9.25, -6.8, 0.14), (10.55, 6.4, 0.16),
            (13.55, 6.0, 0.15), (15.65, -5.5, 0.14),
        )
    twitch = sum(
        amplitude * math.exp(-((time_seconds - center) / spread) ** 2)
        for center, amplitude, spread in flicks
    )
    return wake * (sway + twitch)




def _prepare_ascii_body_sprite(
    config: AnimationConfig,
) -> tuple[Image.Image, tuple[int, int], tuple[int, int]]:
    """Extract the cat's torso, scarf and paws as a transparent ASCII sprite."""
    width, height = config.canvas_size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2

    rendered = render_ascii_christmas_artwork(
        config.canvas_size,
        columns=config.ascii_columns,
        font_size=config.ascii_font_size,
        color=True,
        seed=config.seed,
        eyes_open=False,
        head_visible=False,
        tail_visible=False,
        ears_visible=False,
        body_visible=True,
    )
    mask = Image.new("L", config.canvas_size, 0)
    mask_draw = ImageDraw.Draw(mask)
    # This mask follows the outer torso silhouette while keeping the head and
    # tail out of the sprite. Its lower edge includes both front paws.
    mask_draw.ellipse(
        (
            round(235 * sx), round((scene_y + 505) * sy),
            round(725 * sx), round((scene_y + 1060) * sy),
        ),
        fill=255,
    )
    mask = mask.filter(ImageFilter.GaussianBlur(max(0.5, sx * 0.9)))
    bbox = mask.getbbox()
    if bbox is None:
        raise RuntimeError("The ASCII body mask is empty")
    sprite = rendered.crop(bbox).convert("RGBA")
    sprite.putalpha(mask.crop(bbox))
    pivot = (sprite.width // 2, max(1, round(sprite.height * 0.28)))
    return sprite, (bbox[0], bbox[1]), pivot


def _body_idle_pose(
    time_seconds: float,
    size: tuple[int, int],
) -> tuple[int, int, float]:
    """Return small shoulder, torso and paw shifts during the cat's idle loop."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    wake = _smoothstep((time_seconds - 6.8) / 0.7)
    if wake <= 0.0:
        return 0, 0, 0.0
    phase = time_seconds - 7.0
    dx = round(1.8 * sx * math.sin(phase * 1.05))
    dy = round(2.8 * sy * math.sin(phase * 1.75))
    tilt = 0.85 * math.sin(phase * 1.2) * wake
    return dx, dy, tilt


def _compose_animated_cat_head(
    base: Image.Image,
    open_sprite: Image.Image,
    closed_sprite: Image.Image,
    box: tuple[int, int, int, int],
    time_seconds: float,
    size: tuple[int, int],
    ear_sprites: tuple[
        tuple[Image.Image, tuple[int, int], tuple[int, int]],
        tuple[Image.Image, tuple[int, int], tuple[int, int]],
    ],
    body_sprite: tuple[Image.Image, tuple[int, int], tuple[int, int]],
) -> Image.Image:
    """Give the ASCII cat a gentle waking tilt and twitching ASCII ears."""
    width, height = size
    scale = width / 1080.0
    if time_seconds < 6.8:
        angle = 0.0
        dx = dy = 0
    else:
        wake = _smoothstep((time_seconds - 6.8) / 0.8)
        curious_tilt = 3.2 * math.exp(-((time_seconds - 9.4) / 0.72) ** 2)
        return_tilt = -2.0 * math.exp(-((time_seconds - 10.3) / 0.85) ** 2)
        angle = wake * (2.1 * math.sin((time_seconds - 7.0) * 1.15)
                        + curious_tilt + return_tilt)
        dx = round(scale * wake * 4.0 * math.sin((time_seconds - 7.0) * 1.35))
        dy = round(scale * wake * 2.0 * math.sin((time_seconds - 7.0) * 2.0))

    frame = base.convert("RGBA")

    # The torso and paws idle independently of the face: a tiny shoulder roll
    # and breathing bob keep the seated pose alive without making it bounce.
    body_layer, body_position, body_pivot = body_sprite
    body_dx, body_dy, body_angle = _body_idle_pose(time_seconds, size)
    animated_body = body_layer.rotate(
        body_angle,
        resample=Image.Resampling.BICUBIC,
        expand=False,
        center=body_pivot,
    )
    frame.alpha_composite(
        animated_body,
        (body_position[0] + body_dx, body_position[1] + body_dy),
    )

    sprite = open_sprite if _cat_eyes_open(time_seconds) else closed_sprite
    rotated = sprite.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)
    frame.alpha_composite(rotated, (box[0] + dx, box[1] + dy))

    # Keep each ear attached to the rotating head, then add its own tiny twitch.
    head_center = ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)
    cos_angle = math.cos(math.radians(angle))
    sin_angle = math.sin(math.radians(angle))
    for ear_index, (ear_sprite, ear_position, ear_pivot) in enumerate(ear_sprites):
        root_x = ear_position[0] + ear_pivot[0]
        root_y = ear_position[1] + ear_pivot[1]
        offset_x = root_x - head_center[0]
        offset_y = root_y - head_center[1]
        attached_x = head_center[0] + cos_angle * offset_x + sin_angle * offset_y + dx
        attached_y = head_center[1] - sin_angle * offset_x + cos_angle * offset_y + dy
        ear_angle = angle + _ear_flick_angle(time_seconds, ear_index)
        animated_ear = ear_sprite.rotate(
            ear_angle, resample=Image.Resampling.BICUBIC,
            expand=False, center=ear_pivot,
        )
        ear_origin = (
            round(attached_x - ear_pivot[0]),
            round(attached_y - ear_pivot[1]),
        )
        frame.alpha_composite(animated_ear, ear_origin)

    # A tiny open-mouth "mew" expression while the cat tilts its head.
    mew_envelope = _smoothstep((time_seconds - 9.35) / 0.12) * (
        1.0 - _smoothstep((time_seconds - 9.75) / 0.14)
    )
    if mew_envelope > 0:
        draw = ImageDraw.Draw(frame)
        cx, cy = round(464 * scale), round((432 + 574) * height / 1920)
        rx, ry = max(3, round(8 * scale)), max(4, round(11 * scale * mew_envelope))
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry),
                     fill=(93, 52, 65, int(230 * mew_envelope)))
        draw.ellipse((cx - rx // 2, cy, cx + rx // 2, cy + ry),
                     fill=(224, 116, 145, int(190 * mew_envelope)))
    return frame.convert("RGB")


def _intro_outline_overlay(
    size: tuple[int, int],
    time_seconds: float,
) -> Image.Image:
    """Trace a clearly visible, glowing cat silhouette from a single spark."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2

    # A continuous contour: body, left ear, crown, right ear and back down.
    curves = (
        ((295, 1040), (265, 1015), (245, 950), (254, 875)),
        ((254, 875), (246, 790), (256, 685), (278, 625)),
        ((278, 625), (248, 560), (248, 450), (278, 375)),
        ((278, 375), (291, 300), (298, 215), (305, 155)),
        ((305, 155), (348, 197), (385, 260), (430, 282)),
        ((430, 282), (470, 250), (520, 248), (558, 282)),
        ((558, 282), (592, 240), (620, 188), (635, 145)),
        ((635, 145), (658, 220), (671, 305), (660, 378)),
        ((660, 378), (699, 445), (694, 540), (672, 620)),
        ((672, 620), (692, 700), (710, 790), (705, 875)),
        ((705, 875), (700, 960), (670, 1026), (610, 1040)),
        ((610, 1040), (520, 1065), (385, 1062), (295, 1040)),
    )

    scene_points: list[tuple[float, float]] = []
    for curve in curves:
        sampled = _cubic_bezier_points(*curve, steps=18)
        if scene_points:
            sampled = sampled[1:]
        scene_points.extend(sampled)

    points = [
        (round(x * sx), round((scene_y + y) * sy))
        for x, y in scene_points
    ]
    segment_lengths = [
        math.hypot(second[0] - first[0], second[1] - first[1])
        for first, second in zip(points, points[1:])
    ]
    total_length = sum(segment_lengths)

    progress = _smoothstep((time_seconds - 0.62) / 2.28)
    if progress <= 0:
        return Image.new("RGBA", size, (0, 0, 0, 0))

    remaining = total_length * progress
    traced_points = [points[0]]
    spark_position = points[0]
    for first, second, segment_length in zip(
        points, points[1:], segment_lengths
    ):
        if remaining <= 0:
            break
        if remaining >= segment_length:
            traced_points.append(second)
            spark_position = second
            remaining -= segment_length
        else:
            fraction = remaining / max(1.0, segment_length)
            spark_position = (
                round(first[0] + (second[0] - first[0]) * fraction),
                round(first[1] + (second[1] - first[1]) * fraction),
            )
            traced_points.append(spark_position)
            break

    # A broad amber halo under a bright, cool-white core keeps the path
    # legible even when the portrait is viewed on a phone-sized screen.
    glow_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)
    glow_draw.line(
        traced_points,
        fill=(255, 171, 83, 220),
        width=max(6, round(width * 0.016)),
        joint="curve",
    )
    glow = glow_layer.filter(
        ImageFilter.GaussianBlur(max(5, round(width * 0.012)))
    )

    core_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    core_draw = ImageDraw.Draw(core_layer)
    core_draw.line(
        traced_points,
        fill=(196, 226, 244, 250),
        width=max(3, round(width * 0.0065)),
        joint="curve",
    )
    core_draw.line(
        traced_points,
        fill=(255, 249, 226, 255),
        width=max(2, round(width * 0.0028)),
        joint="curve",
    )
    result = Image.alpha_composite(glow, core_layer)

    # The leading spark is brighter than the trail, with a warm outer glow.
    spark_glow = Image.new("RGBA", size, (0, 0, 0, 0))
    spark_draw = ImageDraw.Draw(spark_glow)
    sxp, syp = spark_position
    radius = max(6, round(width * 0.014))
    spark_draw.ellipse(
        (sxp - radius * 2, syp - radius * 2,
         sxp + radius * 2, syp + radius * 2),
        fill=(255, 190, 105, 205),
    )
    spark_glow = spark_glow.filter(
        ImageFilter.GaussianBlur(max(5, round(radius * 0.9)))
    )
    result = Image.alpha_composite(result, spark_glow)

    spark_core = ImageDraw.Draw(result)
    spark_core.ellipse(
        (sxp - radius // 2, syp - radius // 2,
         sxp + radius // 2, syp + radius // 2),
        fill=(255, 253, 238, 255),
    )
    return result

def _window_snow_overlay(
    size: tuple[int, int],
    time_seconds: float,
    seed: int,
) -> Image.Image:
    """Animate fine falling snow only in the exposed window glass."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rng = np.random.default_rng(seed + 811)
    for index in range(220):
        # Three depth bands use different speeds, sizes and opacity, all behind glass.
        depth = index % 3
        depth_speed = (0.66, 1.0, 1.42)[depth]
        speed = (12 + index % 17) * depth_speed
        x_base = 145 + ((index * 67) % 375)
        sway_width = (4.0, 7.0, 11.0)[depth]
        x_scene = x_base + math.sin(time_seconds * 0.72 + index * 0.31) * sway_width
        y_scene = 82 + (
            (index * 137 + time_seconds * speed) % 690
        )
        # Keep flakes behind the cat silhouette and body rather than over the foreground.
        overlaps_head = x_scene > 245 and 145 < y_scene < 650
        overlaps_body = 250 < x_scene < 710 and 515 < y_scene < 1055
        if overlaps_head or overlaps_body:
            continue
        x = round(x_scene * sx)
        y = round((scene_y + y_scene) * sy)
        radius_base = (0.8, 1.25, 1.75)[depth] + (index % 2) * 0.35
        radius = max(1, round(radius_base * sx))
        alpha_base = (92, 142, 185)[depth]
        alpha = min(250, alpha_base + (index * 19) % 62)
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(231, 244, 255, alpha),
        )
        if index % (31 - depth * 4) == 0:
            streak = (3, 5, 8)[depth]
            draw.line(
                (x, y - max(2, round(streak * sy)), x, y + max(2, round(streak * sy))),
                fill=(239, 248, 255, min(255, alpha + 15)),
                width=max(1, round((1 + depth * 0.5) * sx)),
            )
    return overlay


def _tree_twinkle_overlay(
    size: tuple[int, int],
    time_seconds: float,
) -> Image.Image:
    """Add gently pulsing warm glints to the tree lights."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    positions = (
        (875, 104), (850, 245), (910, 350), (800, 438),
        (950, 520), (770, 600), (985, 660), (830, 735),
        (930, 815), (890, 475), (820, 560), (910, 700),
    )
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    cores = Image.new("RGBA", size, (0, 0, 0, 0))
    glow_draw, core_draw = ImageDraw.Draw(glow), ImageDraw.Draw(cores)
    colors = (
        (255, 226, 164), (255, 187, 98), (250, 95, 92),
        (255, 214, 137), (255, 130, 105), (247, 205, 115),
        (255, 228, 166), (255, 173, 94), (248, 105, 96),
        (255, 219, 144), (255, 184, 116), (255, 231, 176),
    )
    for index, (x_scene, y_scene) in enumerate(positions):
        pulse = (
            math.sin(time_seconds * (1.55 + index * 0.19) + index * 1.73) + 1.0
        ) / 2.0
        radius = max(2, round((2.5 + pulse * 3.5) * sx))
        glow_radius = radius * 3
        x, y = round(x_scene * sx), round((scene_y + y_scene) * sy)
        alpha = int(28 + pulse * 82)
        core_alpha = int(72 + pulse * 160)
        color = colors[index]
        glow_draw.ellipse(
            (x - glow_radius, y - glow_radius, x + glow_radius, y + glow_radius),
            fill=(*color, alpha),
        )
        core_draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(*color, core_alpha),
        )
    softened_glow = glow.filter(
        ImageFilter.GaussianBlur(max(4, round(width * 0.007)))
    )
    return Image.alpha_composite(softened_glow, cores)


def _tree_cascade_overlay(
    size: tuple[int, int],
    time_seconds: float,
) -> Image.Image:
    """Light the star first, then let warm lights cascade down the tree."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    lights = (
        (875, 104, 3.45), (850, 250, 3.62), (905, 365, 3.78),
        (790, 500, 3.94), (955, 615, 4.10), (825, 730, 4.26),
        (930, 830, 4.42),
    )
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow)
    for index, (x_scene, y_scene, start) in enumerate(lights):
        pulse = _smoothstep((time_seconds - start) / 0.22)
        shimmer = 0.72 + 0.28 * ((math.sin(time_seconds * 4.1 + index) + 1.0) / 2.0)
        alpha = int(145 * pulse * shimmer)
        if alpha <= 0:
            continue
        x, y = round(x_scene * sx), round((scene_y + y_scene) * sy)
        radius = max(3, round((9 if index == 0 else 6) * sx))
        color = (255, 231, 173, alpha) if index == 0 else (255, 190, 94, alpha)
        draw.ellipse((x - radius * 2, y - radius * 2,
                      x + radius * 2, y + radius * 2), fill=color)
    return glow.filter(ImageFilter.GaussianBlur(max(5, round(width * 0.012))))


def _window_reflection_overlay(
    size: tuple[int, int],
    time_seconds: float,
) -> Image.Image:
    """Add slow, faint glass reflections without obscuring the cat."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    drift = math.sin(time_seconds * 0.75) * 18.0
    for base_x, alpha, line_width in ((150, 18, 5), (250, 11, 3), (510, 10, 4)):
        x = round((base_x + drift) * sx)
        top = round((scene_y + 86) * sy)
        bottom = round((scene_y + (420 if base_x < 200 else 180)) * sy)
        draw.line((x, top, x + round(14 * sx), bottom),
                  fill=(196, 220, 237, alpha),
                  width=max(1, round(line_width * sx)))
    return overlay.filter(ImageFilter.GaussianBlur(max(2, round(width * 0.003))))


def _colourful_light_string_overlay(
    size: tuple[int, int],
    time_seconds: float,
) -> Image.Image:
    """Animate a delicate string of coloured bulbs around the cat's paws."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    cores = Image.new("RGBA", size, (0, 0, 0, 0))
    glow_draw, core_draw = ImageDraw.Draw(glow), ImageDraw.Draw(cores)
    cable = [(220, 916), (305, 895), (405, 925), (510, 902), (620, 920), (690, 905)]
    cable_points = [(round(x * sx), round((scene_y + y) * sy)) for x, y in cable]
    core_draw.line(cable_points, fill=(107, 129, 111, 190), width=max(1, round(3 * sx)), joint="curve")

    bulbs = (
        (240, 912, (90, 210, 170)), (325, 903, (255, 205, 105)),
        (410, 919, (245, 110, 125)), (500, 908, (115, 185, 255)),
        (590, 915, (255, 210, 120)), (670, 908, (140, 220, 155)),
    )
    for index, (x_scene, y_scene, color) in enumerate(bulbs):
        pulse = 0.35 + 0.65 * ((math.sin(time_seconds * 3.0 + index * 1.35) + 1.0) / 2.0)
        alpha = int(80 + pulse * 150)
        x, y = round(x_scene * sx), round((scene_y + y_scene) * sy)
        radius = max(2, round(5 * sx))
        glow_radius = radius * 3
        glow_draw.ellipse((x - glow_radius, y - glow_radius,
                           x + glow_radius, y + glow_radius),
                          fill=(*color, int(alpha * 0.66)))
        core_draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                          fill=(*color, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(max(3, round(width * 0.006))))
    return Image.alpha_composite(glow, cores)


def _tail_path(
    size: tuple[int, int],
) -> tuple[list[tuple[int, int]], tuple[int, int]]:
    """Return the neutral tail curve and its root on the portrait canvas."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2

    curves = (
        (
            (668, 845),
            (725, 858),
            (790, 820),
            (808, 760),
        ),
        (
            (808, 760),
            (828, 697),
            (782, 650),
            (730, 650),
        ),
        (
            (730, 650),
            (705, 650),
            (690, 668),
            (704, 684),
        ),
    )
    scene_points: list[tuple[float, float]] = []
    for curve in curves:
        sampled = _cubic_bezier_points(*curve, steps=20)
        if scene_points:
            sampled = sampled[1:]
        scene_points.extend(sampled)

    points = [
        (round(x * sx), round((scene_y + y) * sy))
        for x, y in scene_points
    ]
    root = (
        round(668 * sx),
        round((scene_y + 845) * sy),
    )
    return points, root


def _prepare_tail_ascii_sprite(
    size: tuple[int, int],
    *,
    columns: int,
    font_size: int,
) -> tuple[Image.Image, tuple[int, int], tuple[int, int]]:
    """Render the curved tail as transparent ASCII glyphs on the cat's grid."""
    width, height = size
    sx = width / 1080.0
    points, root = _tail_path(size)

    # Build a shaded fur mask. The nested strokes produce varied character
    # densities (rather than a continuous bright outline) when sampled.
    source = Image.new("RGB", size, (0, 0, 0))
    draw = ImageDraw.Draw(source)
    draw.line(
        points,
        fill=(112, 112, 112),
        width=max(2, round(58 * sx)),
        joint="curve",
    )
    draw.line(
        points,
        fill=(176, 176, 176),
        width=max(2, round(42 * sx)),
        joint="curve",
    )
    draw.line(
        points,
        fill=(232, 232, 232),
        width=max(1, round(18 * sx)),
        joint="curve",
    )

    glyphs = render_ascii_image(
        source,
        columns=columns,
        font_size=font_size,
        # The renderer's colour path places each glyph at its own grid cell.
        # This avoids horizontal drift when macOS falls back to a
        # proportional font instead of DejaVu/Liberation Mono.
        color=True,
        background=(0, 0, 0),
    )
    glyphs = ImageOps.fit(glyphs, size, method=Image.Resampling.LANCZOS)

    # The renderer's black canvas becomes transparent, leaving only glyphs.
    luminance = np.asarray(glyphs.convert("L"), dtype=np.uint8)
    alpha = np.clip(
        (luminance.astype(np.float32) - 2.0) * (255.0 / 203.0),
        0,
        255,
    ).astype(np.uint8)
    rgba = glyphs.convert("RGBA")
    rgba.putalpha(Image.fromarray(alpha, mode="L"))

    bbox = rgba.getchannel("A").getbbox()
    if bbox is None:
        raise RuntimeError("The ASCII tail renderer produced an empty sprite")

    # Leave transparent margins so the tail can rotate around its root
    # without clipping its tip or its connecting point.
    padding = max(4, round(38 * sx))
    left = max(0, min(bbox[0] - padding, root[0] - padding))
    top = max(0, min(bbox[1] - padding, root[1] - padding))
    right = min(width, max(bbox[2] + padding, root[0] + padding))
    bottom = min(height, max(bbox[3] + padding, root[1] + padding))
    sprite = rgba.crop((left, top, right, bottom))
    pivot = (root[0] - left, root[1] - top)
    return sprite, (left, top), pivot


def _animate_tail_ascii_sprite(
    sprite: Image.Image,
    pivot: tuple[int, int],
    time_seconds: float,
    *,
    opacity: float = 1.0,
) -> Image.Image:
    """Rotate the ASCII tail gently around the point where it joins the body."""
    wake = _smoothstep((time_seconds - 6.8) / 0.6)
    phase = time_seconds - 6.8
    tail_sway = math.sin(phase * 2.05) * 6.0 + math.sin(phase * 3.15) * 1.4
    tip_flick = (
        2.4 * math.exp(-((time_seconds - 9.05) / 0.22) ** 2)
        - 2.8 * math.exp(-((time_seconds - 13.35) / 0.20) ** 2)
        + 2.2 * math.exp(-((time_seconds - 15.2) / 0.18) ** 2)
    )
    angle = (tail_sway + tip_flick) * wake
    animated = sprite.rotate(
        angle,
        resample=Image.Resampling.BICUBIC,
        expand=False,
        center=pivot,
    )
    opacity = min(1.0, max(0.0, opacity))
    if opacity < 1.0:
        animated.putalpha(
            animated.getchannel("A").point(
                lambda value: round(value * opacity)
            )
        )
    return animated


def _tail_sway_overlay(
    size: tuple[int, int],
    time_seconds: float,
    *,
    opacity: float = 1.0,
    columns: int = 150,
    font_size: int = 10,
) -> Image.Image:
    """Return an ASCII-glyph tail layer for tests and standalone previews."""
    sprite, position, pivot = _prepare_tail_ascii_sprite(
        size,
        columns=columns,
        font_size=font_size,
    )
    animated = _animate_tail_ascii_sprite(
        sprite,
        pivot,
        time_seconds,
        opacity=opacity,
    )
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    overlay.alpha_composite(animated, dest=position)
    return overlay

def _body_breath_overlay(
    size: tuple[int, int],
    time_seconds: float,
) -> Image.Image:
    """Add a barely visible breathing pulse to the cat's chest."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    pulse = (math.sin(time_seconds * 1.8) + 1.0) / 2.0
    radius_x = round((57 + pulse * 7) * sx)
    radius_y = round((43 + pulse * 5) * sy)
    cx, cy = round(470 * sx), round((scene_y + 850) * sy)
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.ellipse((cx - radius_x, cy - radius_y, cx + radius_x, cy + radius_y),
                 fill=(250, 246, 238, int(7 + pulse * 7)))
    return overlay


def _greeting_visible_character_count(
    time_seconds: float,
    start_seconds: float,
    character_count: int,
) -> int:
    """Return how many greeting characters should have appeared by this frame."""
    elapsed = time_seconds - start_seconds - GREETING_INITIAL_DELAY
    if elapsed < 0:
        return 0
    return min(
        character_count,
        1 + int(elapsed / GREETING_LETTER_INTERVAL),
    )


def _add_greeting(
    image: Image.Image,
    time_seconds: float,
    config: AnimationConfig,
    *,
    ascii_greeting: Image.Image,
    ascii_glow: Image.Image,
    greeting_bounds: tuple[int, int, int, int],
    greeting_letter_boundaries: tuple[int, ...],
    heart_sprites: tuple[Image.Image, Image.Image, Image.Image],
) -> Image.Image:
    """Reveal an ASCII greeting and drifting ASCII hearts over the scene."""
    if time_seconds < config.greeting_start_seconds:
        return image

    fade_in = _smoothstep(
        (time_seconds - config.greeting_start_seconds) / 0.28
    )
    greeting_end = min(
        config.duration_seconds - 1.0,
        config.greeting_start_seconds + 4.8,
    )
    fade_out = (
        _smoothstep((greeting_end - time_seconds) / 0.8)
        if time_seconds > greeting_end else 1.0
    )
    opacity = fade_in * fade_out
    if opacity <= 0:
        return image

    width, height = image.size
    left, top, right, bottom = greeting_bounds
    visible_characters = _greeting_visible_character_count(
        time_seconds,
        config.greeting_start_seconds,
        len(greeting_letter_boundaries),
    )
    reveal_right = (
        greeting_letter_boundaries[visible_characters - 1]
        if visible_characters else left
    )

    text_alpha = ascii_greeting.getchannel("A").point(
        lambda value: round(value * opacity)
    )
    glow_alpha = ascii_glow.getchannel("A").point(
        lambda value: round(value * opacity)
    )
    if reveal_right < width:
        ImageDraw.Draw(text_alpha).rectangle(
            (reveal_right, 0, width - 1, height - 1), fill=0
        )
    glow_clip_start = min(width, reveal_right + 4)
    if glow_clip_start < width:
        ImageDraw.Draw(glow_alpha).rectangle(
            (glow_clip_start, 0, width - 1, height - 1), fill=0
        )

    text_layer = ascii_greeting.copy()
    text_layer.putalpha(text_alpha)
    glow_layer = ascii_glow.copy()
    glow_layer.putalpha(glow_alpha)

    overlay = Image.alpha_composite(image.convert("RGBA"), glow_layer)
    overlay = Image.alpha_composite(overlay, text_layer)

    # Seven ASCII-glyph hearts drift up in a staggered sequence around the cat.
    # Each one has its own rise, sway and fade, creating a fuller but still airy
    # trail without covering the greeting at the top of the portrait.
    heart_alpha = int(210 * opacity)
    for x_ratio, start_y, end_y, sprite_index, heart_opacity, delay in GREETING_HEART_LAYOUT:
        age = time_seconds - config.greeting_start_seconds - delay
        appear = _smoothstep(age / 0.24)
        disappear = 1.0 - _smoothstep((age - 4.05) / 0.70)
        presence = appear * disappear
        if presence <= 0.0:
            continue

        rise = _smoothstep(age / 3.8)
        y_ratio = start_y + (end_y - start_y) * rise
        sway = math.sin(time_seconds * 1.9 + delay * 2.7) * height * 0.006
        sprite = heart_sprites[sprite_index].copy()
        sprite_alpha = sprite.getchannel("A").point(
            lambda value: round(
                value * heart_alpha * heart_opacity * presence / 255
            )
        )
        sprite.putalpha(sprite_alpha)
        x_drift = math.sin(time_seconds * 1.45 + delay * 3.0) * width * 0.006
        x = round(width * x_ratio + x_drift) - sprite.width // 2
        y = round(height * y_ratio + sway) - sprite.height // 2
        overlay.alpha_composite(sprite, (x, y))

    return overlay.convert("RGB")

def iter_animation_frames(
    config: AnimationConfig = AnimationConfig(),
    *,
    crt_config: CRTConfig | None = CRTConfig(),
) -> Iterator[Image.Image]:
    """Yield the full-screen, 60 FPS reference-inspired Christmas animation.

    The staged opening draws a glowing cat outline before revealing the
    moonlit window scene. Snow, tree glints, a waking cat and floating hearts
    remain independently animated. No code panel or social branding appears.
    """
    visual_size = config.canvas_size
    artwork = create_christmas_artwork(
        visual_size, seed=config.seed, eyes_open=True, tail_visible=False
    )
    targets = sample_image_targets(
        artwork, config.particle_count, brightness_threshold=22, seed=config.seed
    )
    particle_state = create_particle_state(
        targets,
        seed=config.seed,
        spawn_radius=max(30.0, min(visual_size) * 0.45),
        velocity_spread=5.0,
        lifetime_range=(
            max(1.0, config.reveal_seconds * 1.5),
            max(max(1.0, config.reveal_seconds * 1.5) + 0.1, config.duration_seconds * 0.9),
        ),
    )
    body_base, head_open, head_closed, head_box = _prepare_head_layers(config)
    ear_sprites = _prepare_ascii_ear_sprites(config)
    body_sprite = _prepare_ascii_body_sprite(config)
    tail_sprite, tail_position, tail_pivot = _prepare_tail_ascii_sprite(
        visual_size,
        columns=config.ascii_columns,
        font_size=config.ascii_font_size,
    )
    ascii_greeting, ascii_glow, greeting_bounds, greeting_letter_boundaries = (
        _prepare_ascii_greeting(config)
    )
    heart_sprites = _prepare_ascii_heart_sprites(config)
    crt_processor = (
        CRTProcessor(config.canvas_size, crt_config, seed=config.seed)
        if crt_config is not None else None
    )
    frame_count = config.frame_count
    delta_time = 1.0 / config.fps
    black_canvas = Image.new("RGB", visual_size, (0, 0, 0))
    black_visual = Image.new("RGB", visual_size, (0, 0, 0))

    for frame_index in range(frame_count):
        time_seconds = frame_index / config.fps
        if frame_index:
            particle_state = step_particles(particle_state, delta_time)

        cat_scene = _compose_animated_cat_head(
            body_base, head_open, head_closed, head_box, time_seconds,
            visual_size, ear_sprites, body_sprite,
        )
        scene_progress = _smoothstep((time_seconds - 2.65) / 1.55)
        visual = Image.blend(black_visual, cat_scene, scene_progress)

        if time_seconds >= 2.65:
            tail = _animate_tail_ascii_sprite(
                tail_sprite,
                tail_pivot,
                time_seconds,
                opacity=scene_progress,
            )
            tail_composite = visual.convert("RGBA")
            tail_composite.alpha_composite(tail, dest=tail_position)
            visual = tail_composite.convert("RGB")

        intro = _intro_outline_overlay(visual_size, time_seconds)
        intro_alpha = 1.0 - _smoothstep((time_seconds - 2.7) / 0.85)
        if intro_alpha > 0:
            intro.putalpha(intro.getchannel("A").point(
                lambda value: int(value * intro_alpha)
            ))
            visual = Image.alpha_composite(visual.convert("RGBA"), intro).convert("RGB")

        particle_window = _smoothstep((time_seconds - 2.55) / 0.55) * (
            1.0 - _smoothstep((time_seconds - 4.2) / 1.4)
        )
        if particle_window > 0:
            particles = _particle_overlay(particle_state, visual_size, opacity=particle_window)
            visual = Image.alpha_composite(visual.convert("RGBA"), particles).convert("RGB")

        if time_seconds >= 3.7:
            snow = _window_snow_overlay(visual_size, time_seconds, config.seed)
            visual = Image.alpha_composite(visual.convert("RGBA"), snow).convert("RGB")
            reflections = _window_reflection_overlay(visual_size, time_seconds)
            visual = Image.alpha_composite(visual.convert("RGBA"), reflections).convert("RGB")
            cascade = _tree_cascade_overlay(visual_size, time_seconds)
            visual = Image.alpha_composite(visual.convert("RGBA"), cascade).convert("RGB")
            twinkles = _tree_twinkle_overlay(visual_size, time_seconds)
            visual = Image.alpha_composite(visual.convert("RGBA"), twinkles).convert("RGB")
            light_string = _colourful_light_string_overlay(visual_size, time_seconds)
            visual = Image.alpha_composite(visual.convert("RGBA"), light_string).convert("RGB")

        if time_seconds >= 6.8:
            breathing = _body_breath_overlay(visual_size, time_seconds)
            visual = Image.alpha_composite(
                visual.convert("RGBA"), breathing
            ).convert("RGB")

        if time_seconds >= config.greeting_start_seconds:
            visual = _add_greeting(
                visual,
                time_seconds,
                config,
                ascii_greeting=ascii_greeting,
                ascii_glow=ascii_glow,
                greeting_bounds=greeting_bounds,
                greeting_letter_boundaries=greeting_letter_boundaries,
                heart_sprites=heart_sprites,
            )

        frame = visual
        # Keep the opening truly black and clean; CRT texture begins with the scene reveal.
        if crt_processor is not None and time_seconds >= 2.7:
            frame = crt_processor.apply(frame, frame_index=frame_index)

        if frame_index == frame_count - 1:
            frame = black_canvas.copy()
        elif time_seconds >= config.fade_start_seconds:
            fade_end = config.duration_seconds - 1.0 / config.fps
            fade_progress = _smoothstep(
                (time_seconds - config.fade_start_seconds)
                / max(1.0 / config.fps, fade_end - config.fade_start_seconds)
            )
            frame = Image.blend(frame, black_canvas, fade_progress)

        yield frame

