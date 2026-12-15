from PIL import Image
import pytest

from ascii_christmas.scene import calculate_scene_layout, compose_vertical_scene


def test_default_layout_splits_portrait_canvas_into_two_panels():
    layout = calculate_scene_layout()

    assert layout.canvas_size == (1080, 1920)
    assert layout.visual_region.width == 1080
    assert layout.visual_region.height == 1056
    assert layout.code_region.y == 1059
    assert layout.code_region.height == 861


def test_compose_vertical_scene_places_visual_and_code_panels():
    visual = Image.new("RGB", (40, 30), (220, 20, 20))
    code = Image.new("RGB", (30, 20), (20, 40, 220))

    result = compose_vertical_scene(
        visual,
        code,
        size=(100, 200),
        visual_fraction=0.55,
        divider_height=2,
    )

    assert result.size == (100, 200)
    assert result.mode == "RGB"
    assert result.getpixel((50, 20)) == (220, 20, 20)
    assert result.getpixel((50, 150)) == (20, 40, 220)
    assert result.getpixel((50, 110)) == (30, 38, 48)


@pytest.mark.parametrize(
    ("size", "fraction", "divider"),
    [
        ((0, 100), 0.55, 2),
        ((100, 100), 0.05, 2),
        ((100, 100), 0.95, 2),
        ((100, 100), 0.55, 100),
    ],
)
def test_invalid_layout_configuration_is_rejected(size, fraction, divider):
    with pytest.raises(ValueError):
        calculate_scene_layout(
            size,
            visual_fraction=fraction,
            divider_height=divider,
        )
