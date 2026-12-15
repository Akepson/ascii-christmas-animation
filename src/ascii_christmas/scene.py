"""Layout and compositing helpers for the portrait two-panel scene."""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageOps

RGBColor = tuple[int, int, int]
ImageSize = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Region:
    """A rectangular region expressed in canvas pixels."""

    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class SceneLayout:
    """The two-panel portrait layout used by the animation."""

    canvas_size: ImageSize
    visual_region: Region
    code_region: Region
    divider_height: int


def calculate_scene_layout(
    size: ImageSize = (1080, 1920),
    *,
    visual_fraction: float = 0.55,
    divider_height: int = 3,
) -> SceneLayout:
    """Calculate the top visual panel and lower code-panel rectangles.

    The default split reserves about 55% of the portrait canvas for the cat
    and Christmas-tree scene and the remainder for the code display.
    """
    if len(size) != 2:
        raise ValueError("size must be a (width, height) pair")
    width, height = size
    if width <= 0 or height <= 0:
        raise ValueError("canvas width and height must be greater than zero")
    if not 0.1 <= visual_fraction <= 0.9:
        raise ValueError("visual_fraction must be between 0.1 and 0.9")
    if divider_height < 0:
        raise ValueError("divider_height cannot be negative")
    if divider_height >= height - 1:
        raise ValueError("divider_height leaves no room for both panels")

    visual_height = round(height * visual_fraction)
    visual_height = min(max(1, visual_height), height - divider_height - 1)
    code_y = visual_height + divider_height
    code_height = height - code_y

    return SceneLayout(
        canvas_size=(width, height),
        visual_region=Region(0, 0, width, visual_height),
        code_region=Region(0, code_y, width, code_height),
        divider_height=divider_height,
    )


def compose_vertical_scene(
    visual_content: Image.Image,
    code_panel: Image.Image,
    *,
    size: ImageSize = (1080, 1920),
    visual_fraction: float = 0.55,
    divider_height: int = 3,
    background: RGBColor = (0, 0, 0),
    divider_color: RGBColor = (30, 38, 48),
) -> Image.Image:
    """Compose the upper visual and lower code panels into one RGB canvas.

    Both input images are resized with a cover crop to fill their respective
    regions. Transparent source pixels reveal the configured background.
    """
    for name, color in (("background", background), ("divider_color", divider_color)):
        if len(color) != 3 or any(not 0 <= channel <= 255 for channel in color):
            raise ValueError(f"{name} must be an RGB triple with channels in [0, 255]")

    layout = calculate_scene_layout(
        size,
        visual_fraction=visual_fraction,
        divider_height=divider_height,
    )
    canvas = Image.new("RGB", layout.canvas_size, background)

    visual = ImageOps.fit(
        visual_content.convert("RGBA"),
        (layout.visual_region.width, layout.visual_region.height),
        method=Image.Resampling.LANCZOS,
    )
    code = ImageOps.fit(
        code_panel.convert("RGBA"),
        (layout.code_region.width, layout.code_region.height),
        method=Image.Resampling.LANCZOS,
    )

    canvas.paste(
        visual,
        (layout.visual_region.x, layout.visual_region.y),
        visual.getchannel("A"),
    )
    canvas.paste(
        code,
        (layout.code_region.x, layout.code_region.y),
        code.getchannel("A"),
    )

    if layout.divider_height:
        draw = ImageDraw.Draw(canvas)
        divider_top = layout.visual_region.height
        divider_bottom = layout.code_region.y - 1
        draw.rectangle(
            (0, divider_top, layout.canvas_size[0] - 1, divider_bottom),
            fill=divider_color,
        )

    return canvas
