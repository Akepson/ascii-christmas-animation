# ASCII Christmas Animation

A Python project for creating a vertical, generative Christmas animation built from ASCII characters, particles, light and CRT-style effects.

**Creative constraint:** the final sequence ends cleanly with a fade to black. It does not contain an Instagram logo, social handle, or branded outro.

## Current status

The repository includes:

- An ASCII renderer for monochrome and coloured PNG previews.
- A deterministic particle engine that samples visible image pixels and attracts particles toward their targets.
- A portrait scene compositor with an upper visual panel and a lower code-editor panel.
- A Python code-panel renderer with syntax colours, line numbers, source scrolling and a blinking caret.
- A procedural cat-and-Christmas-tree illustration with open and closed eye states.
- A deterministic frame iterator that combines the artwork, particle reveal, blinks, greeting, scrolling code panel and final fade.

MP4 encoding and the final CRT polish are the next implementation stages.

## Project targets

| Target | Initial value |
|---|---:|
| Canvas | 1080 × 1920 (9:16) |
| Frame rate | 30 FPS |
| Target duration | Approximately 18 seconds |
| Video format | MP4 / H.264 |
| Visual split | Approximately 55% scene / 45% code panel |
| Visual style | ASCII, glowing particles, dark background, CRT texture |
| Ending | Fade to black; no social branding |

## Requirements

- Python 3.10+
- Pillow
- NumPy

## Setup

~~~bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv/Scripts/Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
~~~

## Generate an ASCII preview

~~~bash
ascii-christmas path/to/image.png --output output/ascii-preview.png --columns 110 --color
~~~

## Generate the Christmas artwork

~~~python
from ascii_christmas.artwork import (
    create_christmas_artwork,
    render_ascii_christmas_artwork,
)

artwork = create_christmas_artwork()
artwork.save("output/christmas-artwork.png")

ascii_artwork = render_ascii_christmas_artwork()
ascii_artwork.save("output/christmas-ascii.png")
~~~

## Generate animation frames

~~~python
from ascii_christmas.animation import AnimationConfig, iter_animation_frames

with open("src/ascii_christmas/artwork.py", encoding="utf-8") as source_file:
    code_source = source_file.read()

config = AnimationConfig()
for frame_number, frame in enumerate(iter_animation_frames(code_source, config)):
    frame.save(f"output/frame-{frame_number:04d}.png")
~~~

The frame iterator is deterministic for a fixed configuration and seed. It yields RGB frames at the configured canvas size; a separate video-export module will encode them as MP4.

## Run the tests

~~~bash
pytest
~~~

## Repository layout

~~~text
src/ascii_christmas/
  renderer.py        Image-to-ASCII conversion and PNG rendering
  particle_engine.py Image target sampling and deterministic particle simulation
  scene.py           Portrait two-panel layout and image compositing
  code_panel.py      Syntax-coloured source-code panel
  artwork.py         Procedural cat and Christmas-tree illustration
  animation.py       Deterministic frame-by-frame animation timeline
  cli.py             Command-line interface
  __main__.py        python -m entry point

tests/
  test_renderer.py
  test_particle_engine.py
  test_scene.py
  test_code_panel.py
  test_artwork.py
  test_animation.py

assets/              Source images and other project assets
output/              Generated previews and final renders (not committed)
docs/
  ROADMAP.md         Implementation phases
~~~
