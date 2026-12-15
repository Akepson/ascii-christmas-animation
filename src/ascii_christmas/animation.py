"""Deterministic frame generator for the Christmas ASCII animation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterator

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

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

RGBColor = tuple[int, int, int]
GREETING_TEXT = "Merry Christmas my Doudounee"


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
        tail_visible=False,
    )
    opened = render_ascii_christmas_artwork(
        size, columns=config.ascii_columns, font_size=config.ascii_font_size,
        color=True, seed=config.seed, eyes_open=True, head_visible=True,
        tail_visible=False,
    )
    closed = render_ascii_christmas_artwork(
        size, columns=config.ascii_columns, font_size=config.ascii_font_size,
        color=True, seed=config.seed, eyes_open=False, head_visible=True,
        tail_visible=False,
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

    mask_draw.polygon([point(x, y) for x, y in ((275, 360), (305, 155), (444, 315))],
                      fill=255)
    mask_draw.polygon([point(x, y) for x, y in ((490, 315), (635, 145), (660, 376))],
                      fill=255)
    ellipse = (
        round(255 * sx), round((scene_y + 230) * sy),
        round(675 * sx), round((scene_y + 650) * sy),
    )
    mask_draw.ellipse(ellipse, fill=255)
    head_mask = mask.crop(box)

    open_sprite = opened.crop(box).convert("RGBA")
    open_sprite.putalpha(head_mask)
    closed_sprite = closed.crop(box).convert("RGBA")
    closed_sprite.putalpha(head_mask)
    return base, open_sprite, closed_sprite, box


def _compose_animated_cat_head(
    base: Image.Image,
    open_sprite: Image.Image,
    closed_sprite: Image.Image,
    box: tuple[int, int, int, int],
    time_seconds: float,
    size: tuple[int, int],
) -> Image.Image:
    """Give the ASCII cat a gentle waking tilt and small head movement."""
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

    sprite = open_sprite if _cat_eyes_open(time_seconds) else closed_sprite
    rotated = sprite.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)
    frame = base.convert("RGBA")
    frame.alpha_composite(rotated, (box[0] + dx, box[1] + dy))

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
    """Draw a glowing spark as it traces the cat silhouette from darkness."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    path = (
        (510, 160), (450, 255), (315, 220), (292, 440), (320, 690),
        (278, 900), (345, 1018), (565, 1035), (680, 960), (735, 1000),
        (810, 970), (820, 830), (770, 790), (700, 690), (675, 500),
        (660, 230), (610, 145), (510, 160),
    )
    points = [(round(x * sx), round((scene_y + y) * sy)) for x, y in path]
    segments: list[tuple[tuple[int, int], tuple[int, int], float]] = []
    total_length = 0.0
    for first, second in zip(points, points[1:]):
        length = math.hypot(second[0] - first[0], second[1] - first[1])
        segments.append((first, second, length))
        total_length += length

    progress = _smoothstep((time_seconds - 0.62) / 2.28)
    if progress <= 0:
        return Image.new("RGBA", size, (0, 0, 0, 0))
    draw_layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(draw_layer)
    travelled = total_length * progress
    distance = 0.0
    spark_position = points[0]
    dot_spacing = max(4, round(6 * sx))

    for first, second, segment_length in segments:
        if travelled <= distance:
            break
        segment_progress = min(1.0, (travelled - distance) / max(1.0, segment_length))
        draw_length = segment_length * segment_progress
        steps = max(1, int(draw_length / dot_spacing))
        for index in range(steps + 1):
            fraction = min(segment_progress, index * dot_spacing / max(1.0, segment_length))
            x = round(first[0] + (second[0] - first[0]) * fraction)
            y = round(first[1] + (second[1] - first[1]) * fraction)
            radius = max(1, round(1.6 * sx))
            draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                         fill=(214, 233, 241, 205))
        spark_position = (
            round(first[0] + (second[0] - first[0]) * segment_progress),
            round(first[1] + (second[1] - first[1]) * segment_progress),
        )
        distance += segment_length

    glow = draw_layer.filter(ImageFilter.GaussianBlur(max(5, round(width * 0.012))))
    spark_glow = Image.new("RGBA", size, (0, 0, 0, 0))
    spark_draw = ImageDraw.Draw(spark_glow)
    sxp, syp = spark_position
    radius = max(7, round(width * 0.014))
    spark_draw.ellipse((sxp - radius * 2, syp - radius * 2,
                        sxp + radius * 2, syp + radius * 2),
                       fill=(255, 202, 117, 170))
    spark_glow = spark_glow.filter(ImageFilter.GaussianBlur(max(6, radius)))
    result = Image.alpha_composite(glow, spark_glow)
    spark_draw = ImageDraw.Draw(result)
    spark_draw.ellipse((sxp - radius // 2, syp - radius // 2,
                        sxp + radius // 2, syp + radius // 2),
                       fill=(255, 250, 225, 255))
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
    for index in range(58):
        x_base = 68 + ((index * 71) % 520)
        x_scene = x_base + math.sin(time_seconds * 0.7 + index) * 11
        y_scene = 76 + ((index * 137 + time_seconds * (15 + index % 13)) % 680)
        # Keep flakes behind the cat silhouette and body rather than over the foreground.
        overlaps_head = x_scene > 245 and 145 < y_scene < 650
        overlaps_body = 250 < x_scene < 710 and 515 < y_scene < 1055
        if overlaps_head or overlaps_body:
            continue
        x = round(x_scene * sx)
        y = round((scene_y + y_scene) * sy)
        radius = max(1, round((1 + index % 2) * sx))
        alpha = 95 + (index * 17) % 110
        draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                     fill=(221, 238, 248, alpha))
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
        (875, 104), (825, 335), (935, 430), (770, 555),
        (980, 670), (815, 760), (925, 830),
    )
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow)
    for index, (x_scene, y_scene) in enumerate(positions):
        pulse = (math.sin(time_seconds * (2.0 + index * 0.17) + index * 1.4) + 1.0) / 2.0
        radius = max(2, round((5 + pulse * 8) * sx))
        x, y = round(x_scene * sx), round((scene_y + y_scene) * sy)
        alpha = int(35 + pulse * 110)
        draw.ellipse((x - radius * 2, y - radius * 2,
                      x + radius * 2, y + radius * 2),
                     fill=(255, 196, 103, alpha))
    return glow.filter(ImageFilter.GaussianBlur(max(4, round(width * 0.008))))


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
    for base_x, alpha, line_width in ((115, 18, 5), (185, 11, 3), (548, 10, 4)):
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


def _tail_sway_overlay(
    size: tuple[int, int],
    time_seconds: float,
) -> Image.Image:
    """Give the exposed tail tip a gentle side-to-side swish."""
    width, height = size
    sx, sy = width / 1080.0, height / 1920.0
    scene_y = (1920 - 1056) // 2
    wake = _smoothstep((time_seconds - 6.8) / 0.6)
    offset = math.sin((time_seconds - 6.8) * 2.7) * 19.0 * wake
    points = (
        (690, 815), (748 + offset * 0.35, 782 + offset * 0.25),
        (790 + offset, 720 + offset), (774 + offset * 1.15, 638 + offset * 0.8),
        (727 + offset * 1.2, 610 + offset),
    )
    scaled = [(round(x * sx), round((scene_y + y) * sy)) for x, y in points]
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    if wake > 0:
        draw.line(scaled, fill=(105, 118, 132, 220), width=max(7, round(34 * sx)), joint="curve")
        draw.line(scaled, fill=(190, 198, 207, 238), width=max(5, round(25 * sx)), joint="curve")
        tip_x, tip_y = scaled[-1]
        draw.ellipse((tip_x - max(2, round(4 * sx)), tip_y - max(2, round(4 * sy)),
                      tip_x + max(2, round(4 * sx)), tip_y + max(2, round(4 * sy))),
                     fill=(232, 236, 241, 230))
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


def _add_greeting(image: Image.Image, time_seconds: float, config: AnimationConfig) -> Image.Image:
    if time_seconds < config.greeting_start_seconds:
        return image

    fade_in = _smoothstep((time_seconds - config.greeting_start_seconds) / 0.55)
    greeting_end = min(config.duration_seconds - 1.0, config.greeting_start_seconds + 4.8)
    fade_out = _smoothstep((greeting_end - time_seconds) / 0.8) if time_seconds > greeting_end else 1.0
    alpha = int(235 * fade_in * fade_out)
    if alpha <= 0:
        return image

    width, height = image.size
    text_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_layer)
    glow_draw = ImageDraw.Draw(glow)
    text = GREETING_TEXT
    font = _fit_greeting_font(text, width, max(12, round(width * 0.092)))
    bounds = text_draw.textbbox((0, 0), text, font=font, stroke_width=2)
    text_width = bounds[2] - bounds[0]
    x = (width - text_width) // 2 - bounds[0]
    y = max(12, round(height * 0.06))
    text_progress = _smoothstep((time_seconds - config.greeting_start_seconds - 0.15) / 1.25)
    characters = max(1, min(len(text), math.ceil(len(text) * text_progress)))
    visible_text = text[:characters]

    glow_draw.text((x, y), visible_text, font=font, fill=(255, 201, 145, alpha))
    text_draw.text((x, y), visible_text, font=font, fill=(255, 241, 218, alpha),
                   stroke_width=2, stroke_fill=(244, 173, 132, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(max(3, width // 120)))
    overlay = Image.alpha_composite(image.convert("RGBA"), glow)
    overlay = Image.alpha_composite(overlay, text_layer)

    # Hearts rise from the cat's paws and drift gently while the greeting writes on.
    draw = ImageDraw.Draw(overlay)
    drift_progress = _smoothstep((time_seconds - config.greeting_start_seconds) / 4.0)
    heart_alpha = int(195 * fade_in * fade_out)
    drift = round(math.sin(time_seconds * 2.1) * height * 0.012)
    heart_specs = (
        (0.18, 0.70 - 0.34 * drift_progress, max(14, width // 24), (255, 118, 157, heart_alpha)),
        (0.79, 0.74 - 0.42 * drift_progress, max(12, width // 28), (247, 139, 173, heart_alpha)),
        (0.29, 0.76 - 0.46 * drift_progress, max(10, width // 34), (255, 166, 184, heart_alpha // 2)),
    )
    for x_ratio, y_ratio, heart_size, color in heart_specs:
        _draw_heart(draw, (round(width * x_ratio), round(height * y_ratio) + drift),
                    heart_size, color)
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
    artwork = create_christmas_artwork(visual_size, seed=config.seed, eyes_open=True)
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
            body_base, head_open, head_closed, head_box, time_seconds, visual_size
        )
        scene_progress = _smoothstep((time_seconds - 2.65) / 1.55)
        visual = Image.blend(black_visual, cat_scene, scene_progress)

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
            tail = _tail_sway_overlay(visual_size, time_seconds)
            visual = Image.alpha_composite(visual.convert("RGBA"), tail).convert("RGB")
            breathing = _body_breath_overlay(visual_size, time_seconds)
            visual = Image.alpha_composite(visual.convert("RGBA"), breathing).convert("RGB")

        if time_seconds >= 9.8:
            visual = _add_greeting(visual, time_seconds, config)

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

