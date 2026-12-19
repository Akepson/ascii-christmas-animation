"""Stream animation frames into an MP4 file using an FFmpeg backend."""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image


@dataclass(frozen=True, slots=True)
class VideoExportResult:
    """Metadata for a successfully written video."""

    path: Path
    frame_count: int
    fps: float
    size: tuple[int, int]


def export_mp4(
    frames: Iterable[Image.Image],
    output: str | Path,
    *,
    fps: float = 30,
    quality: int = 6,
    codec: str = "libx264",
) -> VideoExportResult:
    """Encode RGB frames into an H.264 MP4 without buffering the full video.

    The imageio-ffmpeg dependency is loaded lazily, so the core ASCII renderer
    can still be installed without the optional video extra. Output is written
    to a temporary file in the destination directory and atomically moved into
    place only after FFmpeg closes successfully.
    """
    if not np.isfinite(fps) or fps <= 0:
        raise ValueError("fps must be finite and greater than zero")
    if not isinstance(quality, int) or not 0 <= quality <= 10:
        raise ValueError("quality must be an integer between 0 and 10")
    if not codec or not codec.strip():
        raise ValueError("codec cannot be empty")

    iterator = iter(frames)
    try:
        first_frame = next(iterator)
    except StopIteration as error:
        raise ValueError("frames cannot be empty") from error

    if not isinstance(first_frame, Image.Image):
        raise TypeError("each frame must be a PIL Image")

    width, height = first_frame.size
    if width <= 0 or height <= 0 or width % 2 or height % 2:
        raise ValueError("MP4 frames must have positive even width and height")

    try:
        import imageio_ffmpeg
    except ImportError as error:
        raise RuntimeError(
            "MP4 export requires the optional video dependencies. "
            "Install them with: pip install -e '.[video]'"
        ) from error

    destination = Path(output)
    if destination.suffix.lower() != ".mp4":
        raise ValueError("output path must use the .mp4 extension")
    destination.parent.mkdir(parents=True, exist_ok=True)

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.stem}.",
        suffix=".mp4",
        dir=destination.parent,
    )
    os.close(file_descriptor)
    temporary_path = Path(temporary_name)

    writer = None
    frame_count = 0
    try:
        writer = imageio_ffmpeg.write_frames(
            str(temporary_path),
            size=(width, height),
            pix_fmt_in="rgb24",
            pix_fmt_out="yuv420p",
            fps=float(fps),
            quality=quality,
            codec=codec,
            macro_block_size=2,
            output_params=["-movflags", "+faststart"],
        )
        writer.send(None)

        _send_frame(writer, first_frame, (width, height))
        frame_count += 1

        for frame in iterator:
            _send_frame(writer, frame, (width, height))
            frame_count += 1

        writer.close()
        writer = None

        if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
            raise RuntimeError("FFmpeg did not produce a valid MP4 file")

        os.replace(temporary_path, destination)
    except Exception:
        if writer is not None:
            try:
                writer.close()
            except Exception:
                pass
        temporary_path.unlink(missing_ok=True)
        raise

    return VideoExportResult(
        path=destination,
        frame_count=frame_count,
        fps=float(fps),
        size=(width, height),
    )


def _send_frame(writer, frame: Image.Image, expected_size: tuple[int, int]) -> None:
    if not isinstance(frame, Image.Image):
        raise TypeError("each frame must be a PIL Image")
    if frame.size != expected_size:
        raise ValueError(
            f"all frames must have size {expected_size}; received {frame.size}"
        )
    pixels = np.asarray(frame.convert("RGB"), dtype=np.uint8)
    writer.send(np.ascontiguousarray(pixels))



def mux_audio_track(
    video: str | Path,
    audio: str | Path,
    *,
    duration: float,
    volume: float = 1.0,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
) -> Path:
    """Mux a user-supplied audio track into an MP4 without re-encoding video.

    The audio is trimmed to the requested duration, optionally volume-adjusted
    and faded, then encoded as AAC. The operation replaces the input video only
    after FFmpeg succeeds, so a failed mux never destroys the silent render.
    """
    if not np.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be finite and greater than zero")
    if not np.isfinite(volume) or not 0 <= volume <= 4:
        raise ValueError("volume must be finite and between 0 and 4")
    if not np.isfinite(fade_in) or fade_in < 0:
        raise ValueError("fade_in must be finite and non-negative")
    if not np.isfinite(fade_out) or fade_out < 0:
        raise ValueError("fade_out must be finite and non-negative")
    if fade_in + fade_out > duration:
        raise ValueError("fade_in plus fade_out cannot exceed duration")

    video_path = Path(video)
    audio_path = Path(audio)
    if not video_path.is_file():
        raise FileNotFoundError(f"video file does not exist: {video_path}")
    if not audio_path.is_file():
        raise FileNotFoundError(f"audio file does not exist: {audio_path}")
    if video_path.resolve() == audio_path.resolve():
        raise ValueError("video and audio inputs must be different files")
    if video_path.suffix.lower() != ".mp4":
        raise ValueError("video path must use the .mp4 extension")

    try:
        import imageio_ffmpeg
    except ImportError as error:
        raise RuntimeError(
            "Audio muxing requires the optional video dependencies. "
            "Install them with: pip install -e '.[video]'"
        ) from error

    filters = [f"atrim=duration={duration:.6f}", "asetpts=PTS-STARTPTS"]
    if volume != 1.0:
        filters.append(f"volume={volume:.6f}")
    if fade_in > 0:
        filters.append(f"afade=t=in:st=0:d={fade_in:.6f}")
    if fade_out > 0:
        fade_start = max(0.0, duration - fade_out)
        filters.append(
            f"afade=t=out:st={fade_start:.6f}:d={fade_out:.6f}"
        )

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{video_path.stem}.audio.",
        suffix=".mp4",
        dir=video_path.parent,
    )
    os.close(file_descriptor)
    temporary_path = Path(temporary_name)

    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-af",
        ",".join(filters),
        "-t",
        f"{duration:.6f}",
        "-movflags",
        "+faststart",
        str(temporary_path),
    ]
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=max(60.0, duration * 8.0),
        )
        if completed.returncode != 0:
            details = completed.stderr.strip()[-3000:]
            raise RuntimeError(f"FFmpeg audio mux failed: {details}")
        if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
            raise RuntimeError("FFmpeg did not produce an audio-enabled MP4")
        os.replace(temporary_path, video_path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    return video_path
