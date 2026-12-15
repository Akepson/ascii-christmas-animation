"""Deterministic, image-driven particle primitives for animation scenes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray
from PIL import Image

FloatArray: TypeAlias = NDArray[np.float32]
ColorArray: TypeAlias = NDArray[np.uint8]


def _float_array(values: object, *, name: str, dimensions: tuple[int, ...]) -> FloatArray:
    array = np.asarray(values, dtype=np.float32)
    if array.ndim != len(dimensions) or any(
        expected != -1 and actual != expected
        for actual, expected in zip(array.shape, dimensions)
    ):
        raise ValueError(f"{name} must have shape {dimensions}, got {array.shape}")
    if not np.isfinite(array).all():
        raise ValueError(f"{name} must contain only finite values")
    return np.ascontiguousarray(array)


def _color_array(values: object, *, name: str, count: int) -> ColorArray:
    array = np.asarray(values)
    if array.shape != (count, 3):
        raise ValueError(f"{name} must have shape ({count}, 3), got {array.shape}")
    if not np.issubdtype(array.dtype, np.number) or not np.isfinite(array).all():
        raise ValueError(f"{name} must contain finite numeric RGB values")
    return np.ascontiguousarray(np.clip(array, 0, 255), dtype=np.uint8)


@dataclass(frozen=True, slots=True)
class ParticleTargets:
    """Target positions (x, y) and RGB colours sampled from an image."""

    positions: FloatArray
    colors: ColorArray

    def __post_init__(self) -> None:
        positions = _float_array(self.positions, name="positions", dimensions=(-1, 2))
        colors = _color_array(self.colors, name="colors", count=len(positions))
        object.__setattr__(self, "positions", positions)
        object.__setattr__(self, "colors", colors)

    @property
    def count(self) -> int:
        """Number of sampled target points."""
        return len(self.positions)


@dataclass(frozen=True, slots=True)
class ParticleState:
    """Complete simulation state for a collection of particles.

    Positions and targets use image-space pixel coordinates (x, y).
    The arrays are stored as float32 for efficient frame-by-frame updates.
    """

    positions: FloatArray
    velocities: FloatArray
    targets: FloatArray
    colors: ColorArray
    ages: FloatArray
    lifetimes: FloatArray

    def __post_init__(self) -> None:
        positions = _float_array(self.positions, name="positions", dimensions=(-1, 2))
        count = len(positions)
        velocities = _float_array(
            self.velocities, name="velocities", dimensions=(count, 2)
        )
        targets = _float_array(self.targets, name="targets", dimensions=(count, 2))
        ages = _float_array(self.ages, name="ages", dimensions=(count,))
        lifetimes = _float_array(self.lifetimes, name="lifetimes", dimensions=(count,))
        colors = _color_array(self.colors, name="colors", count=count)

        if np.any(ages < 0):
            raise ValueError("ages cannot be negative")
        if np.any(lifetimes <= 0):
            raise ValueError("lifetimes must be greater than zero")

        object.__setattr__(self, "positions", positions)
        object.__setattr__(self, "velocities", velocities)
        object.__setattr__(self, "targets", targets)
        object.__setattr__(self, "colors", colors)
        object.__setattr__(self, "ages", ages)
        object.__setattr__(self, "lifetimes", lifetimes)

    @property
    def count(self) -> int:
        """Number of particles in this state."""
        return len(self.positions)

    @property
    def alive(self) -> NDArray[np.bool_]:
        """Boolean mask identifying particles that have not expired."""
        return self.ages < self.lifetimes


def _image_to_rgba(image: Image.Image | NDArray[np.generic]) -> NDArray[np.uint8]:
    if isinstance(image, Image.Image):
        rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    else:
        source = np.asarray(image)
        if source.ndim == 2:
            source = np.repeat(source[:, :, None], 3, axis=2)
        if source.ndim != 3 or source.shape[2] not in (3, 4):
            raise ValueError("image array must have shape (height, width, 3 or 4)")
        if source.shape[0] == 0 or source.shape[1] == 0:
            raise ValueError("image must have non-zero width and height")
        if not np.issubdtype(source.dtype, np.number) or not np.isfinite(source).all():
            raise ValueError("image array must contain finite numeric values")
        if np.issubdtype(source.dtype, np.floating) and source.size and source.max() <= 1:
            source = source * 255
        source = np.clip(source, 0, 255).astype(np.uint8)
        if source.shape[2] == 3:
            alpha = np.full((*source.shape[:2], 1), 255, dtype=np.uint8)
            source = np.concatenate((source, alpha), axis=2)
        rgba = source
    if rgba.shape[0] == 0 or rgba.shape[1] == 0:
        raise ValueError("image must have non-zero width and height")
    return rgba


def sample_image_targets(
    image: Image.Image | NDArray[np.generic],
    count: int,
    *,
    brightness_threshold: float = 8.0,
    alpha_threshold: int = 1,
    seed: int | None = None,
) -> ParticleTargets:
    """Sample bright, visible pixels as particle targets.

    Coordinates are returned in source-image pixel space. Brighter pixels are
    more likely to be selected. Sampling is without replacement when enough
    candidate pixels exist and with replacement otherwise. A fixed seed makes
    the selected points reproducible.

    An image with no qualifying pixels, or a requested count of zero, returns
    an empty target collection.
    """
    if count < 0:
        raise ValueError("count cannot be negative")
    if not np.isfinite(brightness_threshold) or not 0 <= brightness_threshold <= 255:
        raise ValueError("brightness_threshold must be between 0 and 255")
    if not 0 <= alpha_threshold <= 255:
        raise ValueError("alpha_threshold must be between 0 and 255")

    rgba = _image_to_rgba(image)
    if count == 0:
        return ParticleTargets(
            positions=np.empty((0, 2), dtype=np.float32),
            colors=np.empty((0, 3), dtype=np.uint8),
        )

    rgb = rgba[:, :, :3].astype(np.float32)
    luminance = (
        0.2126 * rgb[:, :, 0]
        + 0.7152 * rgb[:, :, 1]
        + 0.0722 * rgb[:, :, 2]
    )
    visible = (rgba[:, :, 3] >= alpha_threshold) & (luminance > brightness_threshold)
    ys, xs = np.nonzero(visible)

    if len(xs) == 0:
        return ParticleTargets(
            positions=np.empty((0, 2), dtype=np.float32),
            colors=np.empty((0, 3), dtype=np.uint8),
        )

    rng = np.random.default_rng(seed)
    candidate_luminance = luminance[ys, xs]
    probabilities = candidate_luminance / candidate_luminance.sum()
    selected = rng.choice(
        len(xs),
        size=count,
        replace=count > len(xs),
        p=probabilities,
    )

    positions = np.column_stack((xs[selected], ys[selected])).astype(np.float32)
    colors = rgba[ys[selected], xs[selected], :3]
    return ParticleTargets(positions=positions, colors=colors)


def create_particle_state(
    targets: ParticleTargets,
    *,
    seed: int | None = None,
    spawn_radius: float = 180.0,
    velocity_spread: float = 0.0,
    lifetime_range: tuple[float, float] = (3.0, 5.0),
) -> ParticleState:
    """Create particles dispersed around their target points.

    Particles spawn at random positions inside a disk around each target and
    then converge when passed to :func:`step_particles`. Their target colour
    is retained throughout the simulation.
    """
    if not np.isfinite(spawn_radius) or spawn_radius < 0:
        raise ValueError("spawn_radius must be finite and non-negative")
    if not np.isfinite(velocity_spread) or velocity_spread < 0:
        raise ValueError("velocity_spread must be finite and non-negative")
    if len(lifetime_range) != 2:
        raise ValueError("lifetime_range must contain (minimum, maximum)")
    life_min, life_max = lifetime_range
    if (
        not np.isfinite(life_min)
        or not np.isfinite(life_max)
        or life_min <= 0
        or life_max < life_min
    ):
        raise ValueError("lifetime_range must be positive and ordered")

    count = targets.count
    rng = np.random.default_rng(seed)

    angles = rng.uniform(0.0, 2.0 * np.pi, size=count)
    radii = spawn_radius * np.sqrt(rng.random(count))
    offsets = np.column_stack((np.cos(angles), np.sin(angles))) * radii[:, None]
    positions = targets.positions + offsets
    velocities = rng.normal(0.0, velocity_spread, size=(count, 2))
    lifetimes = rng.uniform(life_min, life_max, size=count)

    return ParticleState(
        positions=positions,
        velocities=velocities,
        targets=targets.positions.copy(),
        colors=targets.colors.copy(),
        ages=np.zeros(count, dtype=np.float32),
        lifetimes=lifetimes,
    )


def step_particles(
    state: ParticleState,
    delta_time: float,
    *,
    attraction: float = 12.0,
    damping: float = 5.0,
    max_speed: float = 1600.0,
) -> ParticleState:
    """Advance the particle system by one time step using spring attraction.

    The update uses a semi-implicit Euler step. Expired particles are frozen;
    the function does not mutate the input state, which makes deterministic
    tests and frame re-rendering straightforward.
    """
    parameters = {
        "delta_time": delta_time,
        "attraction": attraction,
        "damping": damping,
        "max_speed": max_speed,
    }
    if any(not np.isfinite(value) for value in parameters.values()):
        raise ValueError("simulation parameters must be finite")
    if delta_time < 0:
        raise ValueError("delta_time cannot be negative")
    if attraction < 0:
        raise ValueError("attraction cannot be negative")
    if damping < 0:
        raise ValueError("damping cannot be negative")
    if max_speed <= 0:
        raise ValueError("max_speed must be greater than zero")

    positions = state.positions.copy()
    velocities = state.velocities.copy()
    ages = state.ages.copy()
    active = state.alive

    if delta_time > 0 and np.any(active):
        acceleration = (
            (state.targets[active] - positions[active]) * attraction
            - velocities[active] * damping
        )
        velocities[active] += acceleration * delta_time

        speeds = np.linalg.norm(velocities[active], axis=1)
        too_fast = speeds > max_speed
        if np.any(too_fast):
            velocities_active = velocities[active]
            velocities_active[too_fast] *= (
                max_speed / speeds[too_fast]
            )[:, None]
            velocities[active] = velocities_active

        positions[active] += velocities[active] * delta_time
        ages[active] += delta_time

    return ParticleState(
        positions=positions,
        velocities=velocities,
        targets=state.targets.copy(),
        colors=state.colors.copy(),
        ages=ages,
        lifetimes=state.lifetimes.copy(),
    )
