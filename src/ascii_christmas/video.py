"""Stream animation frames into an MP4 file using an FFmpeg backend."""

from __future__ import annotations

import os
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
    quality: int = 8,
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
