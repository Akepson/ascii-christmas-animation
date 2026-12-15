from PIL import Image
import pytest

from ascii_christmas.video import export_mp4


def _sample_frames(count=4, size=(64, 48)):
    for index in range(count):
        yield Image.new(
            "RGB",
            size,
            (index * 45, 80, 190 - index * 30),
        )


def test_export_mp4_writes_streamed_h264_video(tmp_path):
    pytest.importorskip("imageio_ffmpeg")

    destination = tmp_path / "test-output.mp4"
    result = export_mp4(_sample_frames(), destination, fps=4, quality=5)

    assert result.path == destination
    assert result.frame_count == 4
    assert result.fps == 4
    assert result.size == (64, 48)
    assert destination.is_file()
    assert destination.stat().st_size > 1000


def test_export_mp4_rejects_empty_frame_iterable(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        export_mp4([], tmp_path / "empty.mp4")


def test_export_mp4_rejects_mismatched_frame_dimensions(tmp_path):
    pytest.importorskip("imageio_ffmpeg")

    def frames():
        yield Image.new("RGB", (64, 48), "black")
        yield Image.new("RGB", (80, 48), "white")

    with pytest.raises(ValueError, match="all frames must have size"):
        export_mp4(frames(), tmp_path / "mismatch.mp4", fps=3)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"fps": 0}, "fps"),
        ({"fps": float("nan")}, "fps"),
        ({"quality": 11}, "quality"),
        ({"codec": ""}, "codec"),
    ],
)
def test_export_mp4_rejects_invalid_options(tmp_path, kwargs, message):
    with pytest.raises(ValueError, match=message):
        export_mp4(_sample_frames(), tmp_path / "invalid.mp4", **kwargs)


def test_export_mp4_requires_even_dimensions(tmp_path):
    with pytest.raises(ValueError, match="even width and height"):
        export_mp4(_sample_frames(size=(63, 48)), tmp_path / "odd.mp4")
