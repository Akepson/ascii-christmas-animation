"""Configurable CRT post-processing effects for generated animation frames."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image


@dataclass(frozen=True, slots=True)
class CRTConfig:
    """Subtle CRT-style treatment that keeps the scene readable."""

    scanline_strength: float = 0.012
    scanline_spacing: int = 3
    noise_amplitude: int = 1
    vignette_strength: float = 0.025

    def __post_init__(self) -> None:
        if not 0 <= self.scanline_strength <= 0.8:
            raise ValueError("scanline_strength must be between 0 and 0.8")
        if self.scanline_spacing < 1:
            raise ValueError("scanline_spacing must be greater than zero")
        if not 0 <= self.noise_amplitude <= 32:
            raise ValueError("noise_amplitude must be between 0 and 32")
        if not 0 <= self.vignette_strength <= 0.8:
            raise ValueError("vignette_strength must be between 0 and 0.8")


class CRTProcessor:
    """Apply deterministic scanlines, subtle luminance noise and vignette.

    Geometry masks are precomputed once for the configured canvas, making
    processing predictable and avoiding per-frame mask reconstruction.
    """

    def __init__(
        self,
        size: tuple[int, int],
        config: CRTConfig = CRTConfig(),
        *,
        seed: int = 17,
    ) -> None:
        if len(size) != 2 or size[0] <= 0 or size[1] <= 0:
            raise ValueError("size must be a positive (width, height) pair")
        if seed < 0:
            raise ValueError("seed cannot be negative")

        self.size = size
        self.config = config
        self.seed = seed
        width, height = size

        scanlines = np.ones((height, 1, 1), dtype=np.float32)
        scanlines[:: config.scanline_spacing] *= 1.0 - config.scanline_strength
        self._scanlines = scanlines

        if config.vignette_strength:
            x = np.linspace(-1.0, 1.0, width, dtype=np.float32)
            y = np.linspace(-1.0, 1.0, height, dtype=np.float32)
            radius_squared = (x[None, :] ** 2 + y[:, None] ** 2) / 2.0
            vignette = 1.0 - config.vignette_strength * np.clip(radius_squared, 0.0, 1.0)
            self._vignette = vignette[:, :, None]
        else:
            self._vignette = np.ones((height, width, 1), dtype=np.float32)

    def apply(self, image: Image.Image, *, frame_index: int = 0) -> Image.Image:
        """Return a processed RGB frame without mutating the source image."""
        if image.size != self.size:
            raise ValueError(f"image size {image.size} does not match processor size {self.size}")
        if frame_index < 0:
            raise ValueError("frame_index cannot be negative")

        pixels = np.asarray(image.convert("RGB"), dtype=np.float32)
        pixels *= self._scanlines
        pixels *= self._vignette

        if self.config.noise_amplitude:
            rng = np.random.default_rng(np.random.SeedSequence([self.seed, frame_index]))
            noise = rng.integers(
                -self.config.noise_amplitude,
                self.config.noise_amplitude + 1,
                size=(self.size[1], self.size[0], 1),
                dtype=np.int16,
            )
            pixels += noise

        result = np.clip(pixels, 0, 255).astype(np.uint8)
        return Image.fromarray(result)
