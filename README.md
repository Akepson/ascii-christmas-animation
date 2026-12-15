# ASCII Christmas Animation

A Python project for creating a vertical, generative Christmas animation built from ASCII characters, particles, light and CRT-style effects.

**Creative constraint:** the final sequence ends cleanly with a fade to black. It does not contain an Instagram logo, social handle, or branded outro.

## Current status

The repository includes:

- An ASCII renderer for monochrome and coloured PNG previews.
- A deterministic particle engine that samples visible image pixels and attracts particles toward their targets.
- A portrait scene compositor with an upper visual panel and a lower code-editor panel.
- A Pillow-based Python code-panel renderer with syntax colours, line numbers, source scrolling and a blinking caret.

The cat/tree artwork, facial animation, lighting treatment and video timeline are the next implementation stages.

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

## Particle engine API

~~~python
from PIL import Image

from ascii_christmas.particle_engine import (
    create_particle_state,
    sample_image_targets,
    step_particles,
)

with Image.open("assets/cat.png") as image:
    targets = sample_image_targets(image, count=2500, seed=42)

particles = create_particle_state(targets, seed=42, spawn_radius=220)
particles = step_particles(particles, delta_time=1 / 30)
~~~

## Scene composition and code panel

The composition helpers create the portrait split found in the reference: the visual scene above and a readable source-code panel below.

~~~python
from PIL import Image

from ascii_christmas.code_panel import render_code_panel
from ascii_christmas.scene import compose_vertical_scene

visual = Image.open("assets/visual-scene.png")
with open("src/ascii_christmas/particle_engine.py", encoding="utf-8") as source_file:
    code_panel = render_code_panel(
        source_file.read(),
        filename="particle_engine.py",
        start_line=1,
    )

frame = compose_vertical_scene(visual, code_panel)
frame.save("output/layout-preview.png")
~~~

The code panel accepts start_line, highlight_line and frame_index, so the timeline can scroll source code and animate its caret.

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
  cli.py             Command-line interface
  __main__.py        python -m entry point

tests/
  test_renderer.py
  test_particle_engine.py
  test_scene.py
  test_code_panel.py

assets/              Source images and other project assets
output/              Generated previews and final renders (not committed)
docs/
  ROADMAP.md         Implementation phases
~~~

## Working principles

1. Build and validate one module at a time.
2. Keep the rendering engine independent from the animation timeline.
3. Add tests for reusable logic before integrating it into scenes.
4. Keep generated media out of Git unless there is a specific reason to version it.
5. Preserve the reference's visual language without adding unrequested branding.
