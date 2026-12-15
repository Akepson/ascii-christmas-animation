"""Convert images into ASCII text and raster previews."""

from __future__ import annotations

from pathlib import Path
from typing import TypeAlias

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RGBColor: TypeAlias = tuple[int, int, int]

DEFAULT_CHARSET = " .:-=+*#%@"
DEFAULT_BACKGROUND: RGBColor = (0, 0, 0)
DEFAULT_FOREGROUND: RGBColor = (235, 235, 235)


def _validate_inputs(columns: int, charset: str, character_aspect: float) -> None:
    if columns < 1:
        raise ValueError("columns must be greater than zero")
    if len(charset) < 2:
        raise ValueError("charset must contain at least two characters")
    if character_aspect <= 0:
        raise ValueError("character_aspect must be greater than zero")


def _grid_size(image: Image.Image, columns: int, character_aspect: float) -> tuple[int, int]:
    if image.width < 1 or image.height < 1:
        raise ValueError("image must have non-zero dimensions")

    rows = max(1, round(columns * image.height / image.width * character_aspect))
    return columns, rows


def _sample_image(
    image: Image.Image,
    columns: int,
    character_aspect: float,
) -> Image.Image:
    width, height = _grid_size(image, columns, character_aspect)
    return image.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)


def _encode_sample(sampled: Image.Image, charset: str) -> list[str]:
    grayscale = np.asarray(sampled.convert("L"), dtype=np.uint8)
    indexes = np.rint(grayscale.astype(np.float32) * (len(charset) - 1) / 255.0)
    indexes = indexes.astype(np.int32)
    return ["".join(charset[index] for index in row) for row in indexes]


def image_to_ascii(
    image: Image.Image,
    *,
    columns: int = 100,
    charset: str = DEFAULT_CHARSET,
    character_aspect: float = 0.5,
) -> str:
    """Return an ASCII representation of an image.

    character_aspect is the character cell's width-to-height ratio.
    A value near 0.5 is a useful default for common monospace terminal fonts.
    Dark pixels map to the first character in charset; bright pixels map to
    the last character.
    """
    _validate_inputs(columns, charset, character_aspect)
    sampled = _sample_image(image, columns, character_aspect)
    return "\n".join(_encode_sample(sampled, charset))


def _load_monospace_font(font_size: int) -> ImageFont.ImageFont:
    if font_size < 1:
        raise ValueError("font_size must be greater than zero")

    for font_name in ("DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"):
        try:
            return ImageFont.truetype(font_name, font_size)
        except OSError:
            continue

    return ImageFont.load_default()


def render_ascii_image(
    image: Image.Image,
    *,
    columns: int = 100,
    charset: str = DEFAULT_CHARSET,
    font_size: int = 12,
    color: bool = False,
    background: RGBColor = DEFAULT_BACKGROUND,
    foreground: RGBColor = DEFAULT_FOREGROUND,
) -> Image.Image:
    """Render an image as a PNG-ready RGB image made of ASCII glyphs."""
    if len(background) != 3 or len(foreground) != 3:
        raise ValueError("background and foreground must be RGB triples")
    if any(not 0 <= channel <= 255 for channel in (*background, *foreground)):
        raise ValueError("RGB channels must be between 0 and 255")

    font = _load_monospace_font(font_size)
    cell_width = max(1, round(font.getlength("M")))
    font_box = font.getbbox("Mg")
    cell_height = max(1, font_box[3] - font_box[1])
    character_aspect = cell_width / cell_height

    _validate_inputs(columns, charset, character_aspect)
    sampled = _sample_image(image, columns, character_aspect)
    lines = _encode_sample(sampled, charset)

    canvas = Image.new(
        "RGB",
        (columns * cell_width, len(lines) * cell_height),
        background,
    )
    draw = ImageDraw.Draw(canvas)

    if color:
        sampled_pixels = np.asarray(sampled, dtype=np.uint8)
        for row_index, line in enumerate(lines):
            for column_index, character in enumerate(line):
                fill = tuple(int(value) for value in sampled_pixels[row_index, column_index])
                draw.text(
                    (column_index * cell_width, row_index * cell_height),
                    character,
                    font=font,
                    fill=fill,
                )
    else:
        for row_index, line in enumerate(lines):
            draw.text(
                (0, row_index * cell_height),
                line,
                font=font,
                fill=foreground,
            )

    return canvas


def save_ascii_preview(
    source: str | Path,
    destination: str | Path,
    *,
    columns: int = 100,
    color: bool = False,
    font_size: int = 12,
) -> Path:
    """Load a source image, render it as ASCII, and save the preview."""
    source_path = Path(source)
    destination_path = Path(destination)

    if not source_path.is_file():
        raise FileNotFoundError(f"Input image not found: {source_path}")

    with Image.open(source_path) as input_image:
        preview = render_ascii_image(
            input_image,
            columns=columns,
            color=color,
            font_size=font_size,
        )

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    preview.save(destination_path)
    return destination_path
