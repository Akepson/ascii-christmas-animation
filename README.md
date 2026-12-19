# ASCII Christmas Animation

A Python project for creating a full-screen portrait Christmas animation built from ASCII characters, particles, light and CRT-style effects.

**The final video is one continuous 9:16 scene.** It does not show a terminal, source-code lines, editor panel, Instagram logo, social handle, or branded outro. It ends with a clean fade to black.

## Current status

The repository includes:

- An ASCII renderer for monochrome and coloured PNG previews.
- A deterministic particle engine that samples visible image pixels and attracts particles toward their targets.
- A procedural cat, moonlit winter window, snowy town, warm lit living room and Christmas-tree scene composed on a full-height portrait canvas.
- Open and closed eye states for the cat.
- A reference-inspired timeline with a traced light-spark intro, falling window snow, twinkling tree lights, a separately animated waking cat, floating hearts, progressive greeting and final fade.
- Configurable CRT post-processing with scanlines, subtle frame-seeded noise and vignette.
- Streaming H.264 MP4 export, with optional user-supplied music or sound effects muxed as AAC without re-encoding the video.

## Project targets

| Target | Value |
|---|---:|
| Canvas | 1080 × 1920 (9:16) |
| Frame rate | 60 FPS |
| Duration | Approximately 18 seconds |
| Video format | MP4 / H.264 |
| Composition | Full-screen Christmas scene |
| Visual style | ASCII, glowing particles, dark background, CRT texture |
| Ending | Fade to black |

## Requirements

- Python 3.10+
- Pillow
- NumPy
- imageio-ffmpeg (optional, required only for MP4 export)

## Setup

~~~bash
python3 -m venv .venv
source .venv/bin/activate

python -m ensurepip --upgrade
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e ".[dev,video]"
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

## Render the full-screen MP4

~~~bash
ascii-christmas-render \
  --output output/christmas-animation.mp4 \
  --width 1080 \
  --height 1920 \
  --fps 60 \
  --duration 18
~~~

The default quality is set to 6/10 for a smaller H.264 file with a good visual balance; raise it toward 10 for maximum quality or lower it for a smaller file. Use `--no-crt` to disable scanlines, noise and vignette. The renderer streams one frame at a time into FFmpeg rather than retaining the whole animation in memory. To add a local audio file, use `--audio`; optional `--audio-volume`, `--audio-fade-in` and `--audio-fade-out` controls are also available. Audio assets are supplied locally and are not stored in the public repository.

~~~bash
ascii-christmas-render \\
  --output output/christmas-animation-with-music.mp4 \\
  --width 1080 \\
  --height 1920 \\
  --fps 60 \\
  --duration 18 \\
  --audio path/to/your-music.m4a \\
  --audio-volume 1.0
~~~

The audio is trimmed to the requested animation duration, encoded as AAC, and muxed without re-encoding the H.264 video stream.

## Generate frames programmatically

~~~python
from ascii_christmas.animation import AnimationConfig, iter_animation_frames
from ascii_christmas.effects import CRTConfig
from ascii_christmas.video import export_mp4

config = AnimationConfig()
frames = iter_animation_frames(config, crt_config=CRTConfig())
result = export_mp4(
    frames,
    "output/christmas-animation.mp4",
    fps=config.fps,
)
print(result)
~~~

## Run the tests

~~~bash
pytest
~~~

## Repository layout

~~~text
src/ascii_christmas/
  renderer.py        Image-to-ASCII conversion and PNG rendering
  particle_engine.py Image target sampling and deterministic particle simulation
  artwork.py         Full-height cat and Christmas-tree illustration
  animation.py       Full-screen deterministic animation timeline
  effects.py         CRT post-processing
  video.py           Streaming H.264 MP4 exporter and optional AAC audio muxer
  video_cli.py       Complete animation rendering command with optional music
  cli.py             ASCII image preview command
  __main__.py        python -m entry point

tests/
  test_renderer.py
  test_particle_engine.py
  test_artwork.py
  test_animation.py
  test_animation_low_fps.py
  test_effects.py
  test_video.py
  test_video_cli.py

assets/              Source images and other project assets
output/              Generated previews and final renders (not committed)
docs/
  ROADMAP.md         Implementation phases
~~~
