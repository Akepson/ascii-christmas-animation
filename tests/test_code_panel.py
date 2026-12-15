from PIL import Image
import pytest

from ascii_christmas.code_panel import render_code_panel


def test_code_panel_renders_requested_dimensions():
    panel = render_code_panel(
        "def greet(name):\n    return f'hello {name}'\n",
        filename="example.py",
        size=(640, 420),
    )

    assert panel.size == (640, 420)
    assert panel.mode == "RGB"


def test_code_panel_supports_scrolling_highlight_and_cursor_frames():
    source = "\n".join(f"value_{index} = {index}" for index in range(1, 50))

    first = render_code_panel(
        source,
        size=(480, 260),
        start_line=10,
        highlight_line=12,
        frame_index=0,
    )
    second = render_code_panel(
        source,
        size=(480, 260),
        start_line=11,
        highlight_line=13,
        frame_index=1,
    )

    assert first.size == second.size == (480, 260)
    assert first.tobytes() != second.tobytes()


def test_code_panel_can_render_incomplete_source():
    panel = render_code_panel(
        "def unfinished(:\n    value = 'partial",
        size=(480, 220),
    )

    assert isinstance(panel, Image.Image)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"size": (0, 20)}, "size"),
        ({"font_size": 0}, "font_size"),
        ({"start_line": 0}, "start_line"),
        ({"frame_index": -1}, "frame_index"),
    ],
)
def test_invalid_code_panel_configuration_is_rejected(kwargs, message):
    with pytest.raises(ValueError, match=message):
        render_code_panel("print('hello')", **kwargs)
