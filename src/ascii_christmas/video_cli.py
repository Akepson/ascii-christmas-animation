"""Command-line entry point for rendering the complete Christmas MP4."""

from __future__ import annotations

import argparse
from pathlib import Path

from ascii_christmas.animation import AnimationConfig, iter_animation_frames
from ascii_christmas.effects import CRTConfig
from ascii_christmas.video import export_mp4, mux_audio_track


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ascii-christmas-render",
        description="Render the ASCII Christmas animation to an H.264 MP4.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/christmas-animation.mp4"),
        help="Destination MP4 path.",
    )
    parser.add_argument("--width", type=int, default=1080, help="Canvas width.")
    parser.add_argument("--height", type=int, default=1920, help="Canvas height.")
    parser.add_argument("--fps", type=int, default=60, help="Frames per second.")
    parser.add_argument(
        "--duration",
        type=float,
        default=18.0,
        help="Animation duration in seconds.",
    )
    parser.add_argument(
        "--particles",
        type=int,
        default=2600,
        help="Number of particles used during the reveal.",
    )
    parser.add_argument("--seed", type=int, default=17, help="Random seed.")
    parser.add_argument(
        "--quality",
        type=int,
        choices=range(0, 11),
        default=6,
        help="FFmpeg quality from 0 (smaller file) to 10 (higher quality).",
    )
    parser.add_argument(
        "--no-crt",
        action="store_true",
        help="Disable scanlines, noise and vignette post-processing.",
    )
    parser.add_argument(
        "--audio",
        type=Path,
        default=None,
        help="Optional user-supplied audio track to mux into the MP4.",
    )
    parser.add_argument(
        "--audio-volume",
        type=float,
        default=1.0,
        help="Audio gain multiplier from 0 to 4 (default: 1.0).",
    )
    parser.add_argument(
        "--audio-fade-in",
        type=float,
        default=0.0,
        help="Optional audio fade-in duration in seconds.",
    )
    parser.add_argument(
        "--audio-fade-out",
        type=float,
        default=0.0,
        help="Optional audio fade-out duration in seconds.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        config = AnimationConfig(
            canvas_size=(args.width, args.height),
            fps=args.fps,
            duration_seconds=args.duration,
            particle_count=args.particles,
            seed=args.seed,
        )
        crt_config = None if args.no_crt else CRTConfig()
        frames = iter_animation_frames(config, crt_config=crt_config)
        result = export_mp4(
            frames,
            args.output,
            fps=config.fps,
            quality=args.quality,
        )
        if args.audio is not None:
            mux_audio_track(
                result.path,
                args.audio,
                duration=config.duration_seconds,
                volume=args.audio_volume,
                fade_in=args.audio_fade_in,
                fade_out=args.audio_fade_out,
            )
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))

    print(
        f"Rendered {result.frame_count} frames at {result.fps:g} FPS "
        f"({result.size[0]}x{result.size[1]}) to {result.path}"
        + (f" with audio from {args.audio}" if args.audio is not None else "")
    )
    return 0
