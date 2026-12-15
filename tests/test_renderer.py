from PIL import Image

from ascii_christmas.renderer import image_to_ascii, render_ascii_image


def test_image_to_ascii_returns_expected_grid_size():
    image = Image.new("RGB", (40, 20), (255, 255, 255))

    result = image_to_ascii(image, columns=20, character_aspect=0.5)

    lines = result.splitlines()
    assert len(lines) == 10
    assert all(len(line) == 20 for line in lines)


def test_dark_and_bright_pixels_map_to_charset_extremes():
    image = Image.new("L", (2, 1))
    image.putpixel((0, 0), 0)
    image.putpixel((1, 0), 255)

    result = image_to_ascii(
        image,
        columns=2,
        charset=" .",
        character_aspect=0.5,
    )

    assert result == " ."


def test_invalid_column_count_is_rejected():
    image = Image.new("RGB", (10, 10), (128, 128, 128))

    try:
        image_to_ascii(image, columns=0)
    except ValueError as error:
        assert "columns" in str(error)
    else:
        raise AssertionError("Expected ValueError for columns=0")


def test_render_ascii_image_returns_rgb_preview():
    image = Image.new("RGB", (40, 20), (255, 255, 255))

    result = render_ascii_image(image, columns=20, font_size=12)

    assert result.mode == "RGB"
    assert result.width > 0
    assert result.height > 0
