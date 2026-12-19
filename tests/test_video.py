from PIL import Image
import inspect
import subprocess
import wave

import numpy as np
import pytest

from ascii_christmas.video import export_mp4, mux_audio_track


def test_h264_export_uses_balanced_quality_by_default():
    assert inspect.signature(export_mp4).parameters["quality"].default == 6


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


def test_fullscreen_animation_frames_can_be_streamed_directly_to_mp4(tmp_path):
    pytest.importorskip("imageio_ffmpeg")
    from ascii_christmas.animation import AnimationConfig, iter_animation_frames

    config = AnimationConfig(
        canvas_size=(160, 284),
        fps=2,
        duration_seconds=1,
        particle_count=30,
        ascii_columns=28,
        ascii_font_size=8,
        reveal_seconds=0.4,
        greeting_start_seconds=0.5,
        fade_start_seconds=0.75,
        seed=15,
    )
    frames = iter_animation_frames(config, crt_config=None)
    result = export_mp4(
        frames,
        tmp_path / "animation.mp4",
        fps=config.fps,
        quality=4,
    )

    assert result.frame_count == config.frame_count
    assert result.size == config.canvas_size
    assert result.path.is_file()



def test_mux_audio_track_adds_aac_without_reencoding_video(tmp_path):
    pytest.importorskip("imageio_ffmpeg")

    video_path = tmp_path / "silent.mp4"
    audio_path = tmp_path / "source.wav"
    result = export_mp4(_sample_frames(), video_path, fps=4, quality=5)

    sample_rate = 44100
    with wave.open(str(audio_path), "wb") as track:
        track.setnchannels(1)
        track.setsampwidth(2)
        track.setframerate(sample_rate)
        track.writeframes(np.zeros(sample_rate, dtype=np.int16).tobytes())

    output = mux_audio_track(
        result.path,
        audio_path,
        duration=1.0,
        volume=0.9,
        fade_in=0.1,
        fade_out=0.2,
    )

    assert output == video_path
    assert output.stat().st_size > 1000
    import imageio_ffmpeg

    probe = subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-i",
            str(output),
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert "Video: h264" in probe.stderr
    assert "Audio: aac" in probe.stderr


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"duration": 0}, "duration"),
        ({"volume": -0.1}, "volume"),
        ({"volume": 4.1}, "volume"),
        ({"fade_in": -0.1}, "fade_in"),
        ({"fade_out": -0.1}, "fade_out"),
        ({"duration": 1.0, "fade_in": 0.8, "fade_out": 0.4}, "cannot exceed"),
    ],
)
def test_mux_audio_track_rejects_invalid_settings(tmp_path, kwargs, message):
    with pytest.raises(ValueError, match=message):
        settings = {"duration": 1.0}
        settings.update(kwargs)
        mux_audio_track(
            tmp_path / "missing.mp4",
            tmp_path / "missing.wav",
            **settings,
        )


def test_mux_audio_track_requires_existing_input_files(tmp_path):
    with pytest.raises(FileNotFoundError, match="video file"):
        mux_audio_track(
            tmp_path / "missing.mp4",
            tmp_path / "missing.wav",
            duration=1.0,
        )
