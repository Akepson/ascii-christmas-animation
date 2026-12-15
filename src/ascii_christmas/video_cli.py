"""Command-line entry point for rendering the complete Christmas MP4."""

from __future__ import annotations

import argparse
from pathlib import Path

from ascii_christmas.animation import AnimationConfig, iter_animation_frames
from ascii_christmas.effects import CRTConfig
from ascii_christmas.video import export_mp4


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ascii-christmas-render",
        description="Render the ASCII Christmas animation to an H.264 MP4.",
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("src/ascii_christmas/animation.py"),
        help="Python source displayed in the lower editor panel.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/christmas-animation.mp4"),
        help="Destination MP4 path.",
    )
    parser.add_argument("--width", type=int, default=1080, help="Canvas width.")
    parser.add_argument("--height", type=int, default=1920, help="Canvas height.")
    parser.add_argument("--fps", type=int, default=30, help="Frames per second.")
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
        default=8,
        help="FFmpeg quality from 0 (lower) to 10 (higher).",
    )
    parser.add_argument(
        "--no-crt",
        action="store_true",
        help="Disable scanlines, noise and vignette post-processing.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if not args.source.is_file():
        parser.error(f"Code source file not found: {args.source}")

    try:
        code_source = args.source.read_text(encoding="utf-8")
        config = AnimationConfig(
            canvas_size=(args.width, args.height),
            fps=args.fps,
            duration_seconds=args.duration,
            particle_count=args.particles,
            seed=args.seed,
        )
        crt_config = None if args.no_crt else CRTConfig()
        frames = iter_animation_frames(code_source, config, crt_config=crt_config)
        result = export_mp4(
            frames,
            args.output,
            fps=config.fps,
            quality=args.quality,
        )
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))

    print(
        f"Rendered {result.frame_count} frames at {result.fps:g} FPS "
        f"({result.size[0]}x{result.size[1]}) to {result.path}"
    )
    return 0
