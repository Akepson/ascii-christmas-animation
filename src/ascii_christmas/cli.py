"""Command-line interface for generating ASCII previews."""

from __future__ import annotations

import argparse
from pathlib import Path

from ascii_christmas.renderer import save_ascii_preview


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ascii-christmas",
        description="Convert an image into an ASCII-art PNG preview.",
    )
    parser.add_argument("input", type=Path, help="Path to the source image.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/ascii-preview.png"),
        help="Destination PNG path (default: output/ascii-preview.png).",
    )
    parser.add_argument(
        "--columns",
        type=int,
        default=110,
        help="Number of ASCII character columns (default: 110).",
    )
    parser.add_argument(
        "--font-size",
        type=int,
        default=12,
        help="Font size in pixels (default: 12).",
    )
    parser.add_argument(
        "--color",
        action="store_true",
        help="Use sampled colours from the source image.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        output = save_ascii_preview(
            args.input,
            args.output,
            columns=args.columns,
            color=args.color,
            font_size=args.font_size,
        )
    except (FileNotFoundError, OSError, ValueError) as error:
        parser.error(str(error))

    print(f"ASCII preview saved to: {output}")
    return 0
