"""Render a compact, syntax-coloured Python editor panel with Pillow."""

from __future__ import annotations

import builtins
import io
import keyword
import tokenize
from pathlib import Path
from typing import TypeAlias

from PIL import Image, ImageDraw, ImageFont

RGBColor: TypeAlias = tuple[int, int, int]

BACKGROUND: RGBColor = (10, 14, 20)
TITLE_BACKGROUND: RGBColor = (18, 24, 32)
GUTTER_BACKGROUND: RGBColor = (12, 18, 25)
TEXT_COLOR: RGBColor = (202, 211, 222)
LINE_NUMBER_COLOR: RGBColor = (88, 102, 119)
KEYWORD_COLOR: RGBColor = (198, 120, 221)
STRING_COLOR: RGBColor = (152, 195, 121)
NUMBER_COLOR: RGBColor = (209, 154, 102)
COMMENT_COLOR: RGBColor = (104, 119, 134)
BUILTIN_COLOR: RGBColor = (86, 182, 194)
OPERATOR_COLOR: RGBColor = (171, 178, 191)
HIGHLIGHT_COLOR: RGBColor = (20, 30, 41)
ACCENT_COLOR: RGBColor = (105, 205, 145)


def _load_font(font_size: int) -> ImageFont.ImageFont:
    if font_size < 1:
        raise ValueError("font_size must be greater than zero")
    for name in ("DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"):
        try:
            return ImageFont.truetype(name, font_size)
        except OSError:
            continue
    return ImageFont.load_default()


def _token_color(token: tokenize.TokenInfo) -> RGBColor:
    if token.type == tokenize.COMMENT:
        return COMMENT_COLOR
    if token.type == tokenize.STRING:
        return STRING_COLOR
    if token.type == tokenize.NUMBER:
        return NUMBER_COLOR
    if token.type == tokenize.OP:
        return OPERATOR_COLOR
    if token.type == tokenize.NAME:
        if keyword.iskeyword(token.string):
            return KEYWORD_COLOR
        if token.string in dir(builtins):
            return BUILTIN_COLOR
    return TEXT_COLOR


def _collect_token_spans(source: str) -> dict[int, list[tuple[int, int, RGBColor]]]:
    """Return syntax-colour spans keyed by 1-based source line."""
    lines = source.splitlines() or [""]
    spans: dict[int, list[tuple[int, int, RGBColor]]] = {}

    try:
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        for token in tokens:
            if token.type in (
                tokenize.ENDMARKER,
                tokenize.ENCODING,
                tokenize.INDENT,
                tokenize.DEDENT,
                tokenize.NEWLINE,
                tokenize.NL,
            ):
                continue

            start_row, start_col = token.start
            end_row, end_col = token.end
            color = _token_color(token)

            for row in range(start_row, end_row + 1):
                if row < 1 or row > len(lines):
                    continue
                left = start_col if row == start_row else 0
                right = end_col if row == end_row else len(lines[row - 1])
                if right > left:
                    spans.setdefault(row, []).append((left, right, color))
    except (IndentationError, tokenize.TokenError):
        # A partially written snippet is still useful as a visual code panel.
        pass

    return spans


def render_code_panel(
    source: str,
    *,
    filename: str = "catlights.py",
    size: tuple[int, int] = (1080, 820),
    font_size: int = 16,
    start_line: int = 1,
    highlight_line: int | None = None,
    show_cursor: bool = True,
    frame_index: int = 0,
    status_label: str = "RUNNING · 60 FPS",
) -> Image.Image:
    """Render a source-code excerpt as a dark editor panel.

    start_line and frame_index can be changed frame by frame to create a
    scrolling code view and a blinking caret in the final animation.
    """
    if len(size) != 2 or size[0] <= 0 or size[1] <= 0:
        raise ValueError("size must be a positive (width, height) pair")
    if start_line < 1:
        raise ValueError("start_line must be greater than zero")
    if frame_index < 0:
        raise ValueError("frame_index cannot be negative")

    width, height = size
    font = _load_font(font_size)
    font_box = font.getbbox("Mg")
    line_height = max(font_size + 7, font_box[3] - font_box[1] + 7)
    title_height = max(38, font_size * 2 + 8)
    top_padding = 16
    bottom_padding = 12

    source_lines = source.splitlines() or [""]
    token_spans = _collect_token_spans(source)
    line_number_width = max(3, len(str(len(source_lines))))
    gutter_width = max(58, round(font.getlength("0" * line_number_width)) + 30)
    first_code_y = title_height + top_padding
    visible_lines = max(1, (height - first_code_y - bottom_padding) // line_height)
    available_text_width = max(1, width - gutter_width - 24)
    visible_characters = max(1, int(available_text_width / max(font.getlength("M"), 1)))

    panel = Image.new("RGB", size, BACKGROUND)
    draw = ImageDraw.Draw(panel)

    # Editor title bar and subtle status indicator.
    draw.rectangle((0, 0, width, title_height), fill=TITLE_BACKGROUND)
    draw.ellipse((16, title_height // 2 - 5, 26, title_height // 2 + 5), fill=(204, 91, 91))
    draw.ellipse((34, title_height // 2 - 5, 44, title_height // 2 + 5), fill=(220, 178, 92))
    draw.ellipse((52, title_height // 2 - 5, 62, title_height // 2 + 5), fill=(105, 183, 120))
    draw.text((82, (title_height - font_size) // 2 - 1), filename, font=font, fill=TEXT_COLOR)

    status_width = font.getlength(status_label)
    draw.ellipse(
        (max(0, width - status_width - 42), title_height // 2 - 4,
         max(0, width - status_width - 34), title_height // 2 + 4),
        fill=ACCENT_COLOR,
    )
    draw.text(
        (max(0, width - status_width - 24), (title_height - font_size) // 2 - 1),
        status_label,
        font=font,
        fill=ACCENT_COLOR,
    )

    # Editor gutter and vertical separator.
    draw.rectangle(
        (0, title_height + 1, gutter_width + 8, height),
        fill=GUTTER_BACKGROUND,
    )
    draw.line(
        (gutter_width + 8, title_height, gutter_width + 8, height),
        fill=(35, 44, 55),
        width=1,
    )

    cursor_position: tuple[float, int] | None = None
    for visible_index in range(visible_lines):
        absolute_line = start_line + visible_index
        y = first_code_y + visible_index * line_height
        line = source_lines[absolute_line - 1] if absolute_line <= len(source_lines) else ""

        if highlight_line == absolute_line:
            draw.rectangle(
                (gutter_width + 9, y - 2, width - 1, y + line_height - 1),
                fill=HIGHLIGHT_COLOR,
            )

        number = str(absolute_line)
        number_x = gutter_width - 14 - font.getlength(number)
        draw.text((number_x, y), number, font=font, fill=LINE_NUMBER_COLOR)

        clipped_line = line[:visible_characters]
        text_x = gutter_width + 20
        spans = token_spans.get(absolute_line, [])
        cursor = 0

        for span_start, span_end, color in spans:
            left = min(max(span_start, cursor), len(clipped_line))
            right = min(max(span_end, left), len(clipped_line))
            if left > cursor:
                segment = clipped_line[cursor:left]
                draw.text((text_x + font.getlength(clipped_line[:cursor]), y), segment,
                          font=font, fill=TEXT_COLOR)
            if right > left:
                segment = clipped_line[left:right]
                draw.text((text_x + font.getlength(clipped_line[:left]), y), segment,
                          font=font, fill=color)
            cursor = max(cursor, right)
            if cursor >= len(clipped_line):
                break

        if cursor < len(clipped_line):
            draw.text(
                (text_x + font.getlength(clipped_line[:cursor]), y),
                clipped_line[cursor:],
                font=font,
                fill=TEXT_COLOR,
            )

        if visible_index == min(visible_lines - 1, len(source_lines) - start_line):
            cursor_position = (text_x + font.getlength(clipped_line), y)

    # A two-frame cadence is enough for a restrained terminal caret blink.
    if show_cursor and frame_index % 2 == 0 and cursor_position is not None:
        cursor_x, cursor_y = cursor_position
        if cursor_x < width - 6:
            draw.rectangle(
                (round(cursor_x), cursor_y, round(cursor_x) + 2, cursor_y + font_size + 1),
                fill=(225, 233, 242),
            )

    return panel


def render_code_file(
    path: str | Path,
    **kwargs: object,
) -> Image.Image:
    """Read a UTF-8 source file and render it as a code panel."""
    source_path = Path(path)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source file not found: {source_path}")
    source = source_path.read_text(encoding="utf-8")
    return render_code_panel(source, filename=source_path.name, **kwargs)
