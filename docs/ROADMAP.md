# Implementation roadmap

The project is built incrementally. Each phase should be testable before the next one is integrated.

## Phase 1 — ASCII renderer

- [x] Image-to-character conversion
- [x] Monochrome and sampled-colour PNG output
- [x] Command-line interface
- [x] Unit tests for core conversion and raster output

## Phase 2 — Particle engine

- [x] Define a deterministic particle model (position, velocity, lifetime, colour)
- [x] Sample target points from a silhouette or source image
- [x] Initialize particles in a dispersed state and attract them to image targets
- [x] Add seeded randomness so tests and renders can be reproduced
- [x] Handle empty target sets, transparent pixels and invalid parameters

## Phase 3 — Scene composition and artwork

- [x] Define the vertical 9:16 canvas and two-panel scene layout
- [x] Compose an upper visual region and lower code-editor region
- [x] Render Python source with syntax colours, line numbers and a blinking caret
- [x] Create a deterministic cat-and-Christmas-tree illustration in Pillow
- [x] Convert the generated illustration into ASCII glyph artwork
- [x] Add open and closed cat-eye states

## Phase 4 — Animation timeline (in progress)

- [x] Build a deterministic frame iterator
- [x] Reveal the scene with particles converging toward the artwork
- [x] Animate the cat's eye blink
- [x] Add a short greeting and floating hearts
- [x] Scroll the code panel and blink its caret
- [x] Fade the complete composition to black
- [ ] Tune the timing against the reference video

## Phase 5 — Lighting and CRT effects

- [ ] Glow / bloom pass
- [ ] Scanlines and subtle noise
- [ ] Controlled flicker and restrained glitch
- [ ] Keep effects configurable and independent from scene logic

## Phase 6 — Video rendering

- [ ] Add MP4 / H.264 encoding
- [ ] Render at 1080 × 1920 and 30 FPS
- [ ] Validate output dimensions, duration, frame rate and playback

## Phase 7 — Polish

- [ ] Compare the render against the reference video
- [ ] Tune timing, typography, colour and particle density
- [ ] Profile render time and memory use
- [ ] Document the final render workflow

## Explicitly out of scope

- Instagram logo
- Social-media handle
- Branded social outro
