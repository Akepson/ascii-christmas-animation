# Implementation roadmap

The project is built incrementally. Each phase should be testable before the next one is integrated.

## Phase 1 — ASCII renderer (current)

- [x] Image-to-character conversion
- [x] Monochrome and sampled-colour PNG output
- [x] Command-line interface
- [x] Unit tests for core conversion and raster output

## Phase 2 — Particle engine

- [ ] Define a deterministic particle model (position, velocity, lifetime, colour)
- [ ] Sample target points from a silhouette or source image
- [ ] Animate particles from a dispersed state into the target
- [ ] Add seeded randomness so tests and renders can be reproduced

## Phase 3 — Scene composition

- [ ] Define the vertical 9:16 canvas and scene coordinate system
- [ ] Build the cat and Christmas-tree composition
- [ ] Separate foreground, background and decorative layers
- [ ] Add eye states and small heart elements where appropriate

## Phase 4 — Lighting and CRT effects

- [ ] Glow / bloom pass
- [ ] Scanlines and subtle noise
- [ ] Controlled flicker and restrained glitch
- [ ] Keep effects configurable and independent from scene logic

## Phase 5 — Timeline and video rendering

- [ ] Build a frame-based timeline
- [ ] Implement scene transitions and final fade to black
- [ ] Render at the target frame rate
- [ ] Export MP4 / H.264 and validate output dimensions and duration

## Phase 6 — Polish

- [ ] Compare the render against the reference video
- [ ] Tune timing, typography, colour and particle density
- [ ] Profile render time and memory use
- [ ] Document the final render workflow

## Explicitly out of scope

- Instagram logo
- Social-media handle
- Branded social outro
