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

## Phase 3 — Full-screen artwork

- [x] Create a full-height 9:16 cat-and-Christmas-tree illustration
- [x] Preserve the cat and tree proportions on a portrait canvas
- [x] Convert the complete portrait artwork into ASCII glyphs
- [x] Add open and closed cat-eye states
- [x] Remove the lower source-code panel and split-screen layout

## Phase 4 — Animation timeline

- [x] Build a deterministic frame iterator
- [x] Reveal the full-screen scene with particles converging toward the artwork
- [x] Animate the cat's eye blink
- [x] Add a short greeting and floating hearts
- [x] Fade the complete composition to black

## Phase 5 — CRT effects and video rendering

- [x] Add subtle scanlines, deterministic noise and vignette
- [x] Stream frames into an H.264 MP4 without buffering the full animation
- [x] Add a command-line MP4 renderer
- [x] Remove the source-code file argument from the render command
- [x] Tune the default H.264 quality for a smaller, visually acceptable export
- [ ] Validate a full 1080 × 1920, 60 FPS, 18-second master render on the target Mac
- [x] Set 60 FPS as the default in the animation configuration and render CLI
- [ ] Measure render time and peak memory use on the target machine
- [x] Support a local user-supplied soundtrack, trim/volume/fade controls and AAC muxing (keep the audio file out of Git)

## Phase 6 — Initial visual polish

- [x] Increase greeting size and support a scalable cross-platform font fallback
- [x] Soften CRT scanlines and vignette to preserve room midtones and ASCII readability
- [x] Personalize the greeting as “Merry Christmas Erica”
- [x] Improve tree brightness, ornament colours and glow
- [x] Refine cat head-to-body ratio, foreleg shape, fur texture and ear length
- [x] Reduce CRT scanlines/noise/vignette for clearer colours
- [ ] Compare timing, framing and effects against the reference video in detail
- [x] Increase the moonlit town and window contrast without washing out the ASCII cat
- [ ] Tune final scene timing and particle density after the reference-recreation work

## Phase 7 — Reference animation recreation (in progress)

- [x] Rebuild the intro with a continuous, high-contrast glowing trail that clearly traces the cat silhouette
- [x] Reveal the cat from the outline into its full ASCII form with a staged transition and particle pass
- [x] Build the window view with panes, a moonlit snowy sky, distant buildings and warm lit windows
- [x] Animate denser, brighter snowfall outside the window and add subtle reflections on the glass
- [x] Establish a warm indoor room with curtains, a timber window frame, radiator, rug and wooden floor
- [x] Lift wall, floor and distant-city midtones so the full portrait room remains legible after ASCII conversion
- [ ] Stage the room and Christmas-tree reveal independently from the cat
- [x] Light the tree star first, then cascade the remaining warm lights downward
- [x] Add ongoing tree-light twinkle, red ornaments, gift boxes, ornament glints and warm light halos
- [x] Animate the cat waking up with sleepy/closed eyes, head tilt, eyes opening and natural blinks
- [x] Add a waking head tilt and a tapered ASCII-glyph tail that stays attached to the body while swaying
- [x] Add a subtle chest-breathing pulse
- [x] Render the tail with the same ASCII character grid and font as the cat body
- [x] Animate the left and right ears as independent ASCII sprites with soft sway and alert flicks
- [x] Separate the ASCII torso and paws into a gently bobbing idle layer
- [x] Add a three-depth snowfall field and independently pulsing tree-light cores
- [x] Add a restrained shoulder/torso/paw idle movement with the independent ASCII body layer
- [x] Add the small “mew” moment / mouth expression from the reference
- [x] Animate the string of colourful lights near the cat’s paws/body
- [x] Add seven staggered, rising ASCII-glyph hearts in three sizes around the cat and tree
- [x] Reveal “Merry Christmas Erica” one complete ASCII character at a time
- [x] Preserve the full-screen composition and final fade to black
- [x] Keep the source-code panel, Instagram logo, handle and branded outro excluded

## Explicitly out of scope

- Terminal or source-code panel in the video
- Instagram logo
- Social-media handle
- Branded social outro

- [x] Support optional local audio track muxing in the render CLI

- [x] Add a warm wall sconce and lift portrait-margin lighting for better ASCII readability
