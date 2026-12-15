# ASCII Christmas Animation

A Python project for creating a vertical, generative Christmas animation built from ASCII characters, particles, light and CRT-style effects.

**Creative constraint:** the final sequence ends cleanly with a fade to black. It does not contain an Instagram logo, social handle, or branded outro.

## Current status

The repository starts with a small, testable ASCII-rendering foundation:

- Convert an image into ASCII characters.
- Render the characters to a PNG preview.
- Preserve sampled source colours when the color option is enabled.
- Run automated tests for the renderer.

Particle animation, scene composition, CRT effects and video export are planned but are not implemented yet.

## Project targets

| Target | Initial value |
|---|---:|
| Canvas | 1080 × 1920 (9:16) |
| Frame rate | 30 FPS |
| Target duration | Approximately 18 seconds |
| Video format | MP4 / H.264 |
| Visual style | ASCII, glowing particles, dark background, CRT texture |
| Ending | Fade to black; no social branding |

These are working targets and can be adjusted as the visual prototype develops.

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

Or run the module directly:

~~~bash
python -m ascii_christmas path/to/image.png --output output/ascii-preview.png --columns 110 --color
~~~

Omit the color option for a monochrome preview.

## Run the tests

~~~bash
pytest
~~~

## Repository layout

~~~text
src/ascii_christmas/
  renderer.py       Image-to-ASCII conversion and PNG rendering
  cli.py            Command-line interface
  __main__.py       python -m entry point

tests/
  test_renderer.py  Renderer unit tests

assets/             Source images and other project assets
output/             Generated previews and final renders (not committed)
docs/
  ROADMAP.md        Implementation phases
~~~

## Development roadmap

See docs/ROADMAP.md for the planned milestones.

## Working principles

1. Build and validate one module at a time.
2. Keep the rendering engine independent from the animation timeline.
3. Add tests for reusable logic before integrating it into scenes.
4. Keep generated media out of Git unless there is a specific reason to version it.
5. Preserve the reference's visual language without adding unrequested branding.
