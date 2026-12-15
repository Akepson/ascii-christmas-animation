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
from ascii_christmas.code_panel import render_code_panel
from ascii_christmas.effects import CRTConfig, CRTProcessor
from ascii_christmas.particle_engine import (
    create_particle_state,
    sample_image_targets,
    step_particles,
)
from ascii_christmas.scene import calculate_scene_layout, compose_vertical_scene

RGBColor = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class AnimationConfig:
    """Rendering parameters for the portrait animation."""

    canvas_size: tuple[int, int] = (1080, 1920)
    fps: int = 30
    duration_seconds: float = 18.0
    visual_fraction: float = 0.55
    divider_height: int = 3
    particle_count: int = 2600
    ascii_columns: int = 150
    ascii_font_size: int = 10
    reveal_seconds: float = 3.2
    greeting_start_seconds: float = 9.0
    fade_start_seconds: float = 16.4
    seed: int = 17

    def __post_init__(self) -> None:
        if len(self.canvas_size) != 2 or any(value <= 0 for value in self.canvas_size):
            raise ValueError("canvas_size must contain positive width and height")
        if self.fps < 1:
            raise ValueError("fps must be greater than zero")
        if not math.isfinite(self.duration_seconds) or self.duration_seconds <= 0:
            raise ValueError("duration_seconds must be finite and greater than zero")
        if not 0.1 <= self.visual_fraction <= 0.9:
            raise ValueError("visual_fraction must be between 0.1 and 0.9")
        if self.divider_height < 0:
            raise ValueError("divider_height cannot be negative")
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
    for name in ("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, font_size)
        except OSError:
            continue
    return ImageFont.load_default()


def _add_greeting(image: Image.Image, time_seconds: float, config: AnimationConfig) -> Image.Image:
    if time_seconds < config.greeting_start_seconds:
        return image

    fade_in = _smoothstep((time_seconds - config.greeting_start_seconds) / 0.65)
    greeting_end = min(config.duration_seconds - 1.0, config.greeting_start_seconds + 5.0)
    if time_seconds > greeting_end:
        fade_out = _smoothstep((greeting_end - time_seconds) / 0.8)
    else:
        fade_out = 1.0
    alpha = int(230 * fade_in * fade_out)
    if alpha <= 0:
        return image

    width, height = image.size
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    glow_draw = ImageDraw.Draw(glow)

    font_size = max(12, round(width * 0.064))
    font = _load_greeting_font(font_size)
    text = "Merry Christmas"
    bounds = draw.textbbox((0, 0), text, font=font, stroke_width=1)
    text_width = bounds[2] - bounds[0]
    x = (width - text_width) // 2
    y = max(12, round(height * 0.035))

    glow_draw.text((x, y), text, font=font, fill=(255, 201, 145, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(max(3, width // 120)))
    overlay = Image.alpha_composite(overlay, glow)
    draw = ImageDraw.Draw(overlay)
    draw.text(
        (x, y),
        text,
        font=font,
        fill=(255, 241, 218, alpha),
        stroke_width=1,
        stroke_fill=(244, 173, 132, alpha),
    )

    heart_alpha = int(205 * fade_in * fade_out)
    drift = round(math.sin(time_seconds * 2.3) * height * 0.012)
    _draw_heart(draw, (round(width * 0.19), round(height * 0.37) + drift), max(14, width // 24),
                (255, 118, 157, heart_alpha))
    _draw_heart(draw, (round(width * 0.78), round(height * 0.33) - drift), max(12, width // 28),
                (247, 139, 173, heart_alpha))
    _draw_heart(draw, (round(width * 0.27), round(height * 0.59) - drift), max(10, width // 34),
                (255, 166, 184, heart_alpha // 2))

    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")


def _blink_is_active(time_seconds: float) -> bool:
    blink_windows = ((5.15, 0.18), (10.65, 0.18), (14.2, 0.2))
    return any(start <= time_seconds < start + duration for start, duration in blink_windows)


def iter_animation_frames(
    code_source: str,
    config: AnimationConfig = AnimationConfig(),
    *,
    crt_config: CRTConfig | None = CRTConfig(),
) -> Iterator[Image.Image]:
    """Yield the complete animation one RGB frame at a time.

    The scene uses a particle reveal, a subtle eye blink, a short greeting
    overlay, a scrolling code panel and a final fade to black. It deliberately
    contains no social logo or handle.
    """
    layout = calculate_scene_layout(
        config.canvas_size,
        visual_fraction=config.visual_fraction,
        divider_height=config.divider_height,
    )
    visual_size = (layout.visual_region.width, layout.visual_region.height)
    code_size = (layout.code_region.width, layout.code_region.height)

    artwork = create_christmas_artwork(visual_size, seed=config.seed, eyes_open=True)
    targets = sample_image_targets(
        artwork,
        config.particle_count,
        brightness_threshold=22,
        seed=config.seed,
    )
    particle_state = create_particle_state(
        targets,
        seed=config.seed,
        spawn_radius=max(30.0, max(visual_size) * 0.45),
        velocity_spread=5.0,
        lifetime_range=(
            max(1.0, config.reveal_seconds * 1.5),
            max(
                max(1.0, config.reveal_seconds * 1.5) + 0.1,
                config.duration_seconds * 0.9,
            ),
        ),
    )

    ascii_open = render_ascii_christmas_artwork(
        visual_size,
        columns=config.ascii_columns,
        font_size=config.ascii_font_size,
        color=True,
        seed=config.seed,
        eyes_open=True,
    )
    ascii_closed = render_ascii_christmas_artwork(
        visual_size,
        columns=config.ascii_columns,
        font_size=config.ascii_font_size,
        color=True,
        seed=config.seed,
        eyes_open=False,
    )
    ascii_open = ImageOps.fit(ascii_open, visual_size, method=Image.Resampling.LANCZOS)
    ascii_closed = ImageOps.fit(ascii_closed, visual_size, method=Image.Resampling.LANCZOS)

    code_lines = code_source.splitlines() or [""]
    crt_processor = (
        CRTProcessor(config.canvas_size, crt_config, seed=config.seed)
        if crt_config is not None
        else None
    )
    frame_count = config.frame_count
    delta_time = 1.0 / config.fps
    black_visual = Image.new("RGB", visual_size, (2, 4, 9))
    black_canvas = Image.new("RGB", config.canvas_size, (0, 0, 0))

    for frame_index in range(frame_count):
        time_seconds = frame_index / config.fps
        if frame_index:
            particle_state = step_particles(particle_state, delta_time)

        base_progress = _smoothstep(time_seconds / config.reveal_seconds)
        base_opacity = 0.08 + 0.92 * base_progress
        source_ascii = ascii_closed if _blink_is_active(time_seconds) else ascii_open
        visual = Image.blend(black_visual, source_ascii, base_opacity)

        particle_opacity = 1.0 - _smoothstep((time_seconds - config.reveal_seconds) / 2.4) * 0.9
        if time_seconds > config.reveal_seconds + 2.4:
            particle_opacity = 0.08
        particles = _particle_overlay(particle_state, visual_size, opacity=particle_opacity)
        visual = Image.alpha_composite(visual.convert("RGBA"), particles).convert("RGB")
        visual = _add_greeting(visual, time_seconds, config)

        max_start_line = max(1, len(code_lines))
        start_line = min(max_start_line, 1 + int(time_seconds * 2.4))
        highlight_line = min(max_start_line, start_line + 5)
        code_panel = render_code_panel(
            code_source,
            filename="catlights.py",
            size=code_size,
            font_size=max(8, round(config.canvas_size[0] * 0.014)),
            start_line=start_line,
            highlight_line=highlight_line,
            show_cursor=True,
            frame_index=frame_index,
            status_label=f"RUNNING · {config.fps} FPS",
        )

        frame = compose_vertical_scene(
            visual,
            code_panel,
            size=config.canvas_size,
            visual_fraction=config.visual_fraction,
            divider_height=config.divider_height,
        )

        if crt_processor is not None:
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
