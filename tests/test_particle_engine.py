import numpy as np
import pytest
from PIL import Image

from ascii_christmas.particle_engine import (
    ParticleTargets,
    create_particle_state,
    sample_image_targets,
    step_particles,
)


def test_sampling_is_reproducible_and_returns_source_coordinates():
    image = Image.new("RGB", (12, 8), (0, 0, 0))
    pixels = image.load()
    for y in range(2, 6):
        for x in range(3, 9):
            pixels[x, y] = (240, 180, 90)

    first = sample_image_targets(image, 15, seed=42)
    second = sample_image_targets(image, 15, seed=42)

    assert first.count == 15
    np.testing.assert_array_equal(first.positions, second.positions)
    np.testing.assert_array_equal(first.colors, second.colors)
    assert np.all(first.positions[:, 0] >= 3)
    assert np.all(first.positions[:, 0] <= 8)
    assert np.all(first.positions[:, 1] >= 2)
    assert np.all(first.positions[:, 1] <= 5)
    assert np.all(first.colors == np.array([240, 180, 90], dtype=np.uint8))


def test_sampling_returns_empty_targets_for_dark_or_zero_count_input():
    dark = Image.new("RGB", (5, 5), (0, 0, 0))

    no_visible_pixels = sample_image_targets(dark, 20, seed=1)
    no_particles_requested = sample_image_targets(
        np.zeros((5, 5, 3), dtype=np.uint8), 0, seed=1
    )

    assert no_visible_pixels.count == 0
    assert no_particles_requested.count == 0
    assert no_visible_pixels.positions.shape == (0, 2)
    assert no_visible_pixels.colors.shape == (0, 3)


def test_sampling_accepts_transparency_and_ignores_fully_transparent_pixels():
    image = np.zeros((2, 2, 4), dtype=np.uint8)
    image[0, 0] = (255, 255, 255, 0)
    image[1, 1] = (255, 255, 255, 255)

    targets = sample_image_targets(image, 5, seed=3)

    assert targets.count == 5
    np.testing.assert_array_equal(targets.positions, np.tile([1, 1], (5, 1)))


def test_particle_initialization_is_reproducible_and_preserves_targets():
    targets = ParticleTargets(
        positions=np.array([[10, 20], [30, 40]], dtype=np.float32),
        colors=np.array([[255, 255, 255], [255, 80, 40]], dtype=np.uint8),
    )

    first = create_particle_state(targets, seed=7, spawn_radius=50)
    second = create_particle_state(targets, seed=7, spawn_radius=50)

    np.testing.assert_array_equal(first.positions, second.positions)
    np.testing.assert_array_equal(first.lifetimes, second.lifetimes)
    np.testing.assert_array_equal(first.targets, targets.positions)
    np.testing.assert_array_equal(first.colors, targets.colors)
    assert first.count == 2
    assert np.all(first.alive)


def test_zero_particles_are_supported():
    targets = ParticleTargets(
        positions=np.empty((0, 2), dtype=np.float32),
        colors=np.empty((0, 3), dtype=np.uint8),
    )

    state = create_particle_state(targets, seed=1)
    updated = step_particles(state, 1 / 30)

    assert state.count == 0
    assert updated.count == 0
    assert updated.positions.shape == (0, 2)


def test_particles_move_toward_targets_without_mutating_previous_state():
    targets = ParticleTargets(
        positions=np.array([[0, 0], [100, 100]], dtype=np.float32),
        colors=np.array([[255, 255, 255], [255, 120, 60]], dtype=np.uint8),
    )
    initial = create_particle_state(
        targets,
        seed=11,
        spawn_radius=100,
        velocity_spread=0,
    )
    initial_distance = np.linalg.norm(initial.positions - initial.targets, axis=1)

    current = initial
    for _ in range(30):
        current = step_particles(current, 1 / 60)

    final_distance = np.linalg.norm(current.positions - current.targets, axis=1)

    assert np.all(final_distance < initial_distance)
    assert np.all(initial.ages == 0)
    assert np.all(current.ages > 0)


def test_expired_particles_are_frozen():
    targets = ParticleTargets(
        positions=np.array([[0, 0]], dtype=np.float32),
        colors=np.array([[255, 255, 255]], dtype=np.uint8),
    )
    state = create_particle_state(
        targets,
        seed=5,
        spawn_radius=100,
        lifetime_range=(0.01, 0.01),
    )
    expired = step_particles(state, 0.02)
    frozen = step_particles(expired, 0.02)

    assert not expired.alive[0]
    np.testing.assert_array_equal(frozen.positions, expired.positions)
    np.testing.assert_array_equal(frozen.ages, expired.ages)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"spawn_radius": -1}, "spawn_radius"),
        ({"velocity_spread": -1}, "velocity_spread"),
        ({"lifetime_range": (0, 1)}, "lifetime_range"),
        ({"lifetime_range": (2, 1)}, "lifetime_range"),
    ],
)
def test_invalid_particle_initialization_parameters_are_rejected(kwargs, message):
    targets = ParticleTargets(
        positions=np.array([[0, 0]], dtype=np.float32),
        colors=np.array([[255, 255, 255]], dtype=np.uint8),
    )

    with pytest.raises(ValueError, match=message):
        create_particle_state(targets, **kwargs)


@pytest.mark.parametrize(
    ("delta_time", "kwargs"),
    [
        (-0.1, {}),
        (0.1, {"attraction": -1}),
        (0.1, {"damping": -1}),
        (0.1, {"max_speed": 0}),
    ],
)
def test_invalid_simulation_parameters_are_rejected(delta_time, kwargs):
    targets = ParticleTargets(
        positions=np.array([[0, 0]], dtype=np.float32),
        colors=np.array([[255, 255, 255]], dtype=np.uint8),
    )
    state = create_particle_state(targets, seed=2)

    with pytest.raises(ValueError):
        step_particles(state, delta_time, **kwargs)


def test_image_arrays_must_have_supported_shape():
    with pytest.raises(ValueError, match="shape"):
        sample_image_targets(np.zeros((4, 4, 2), dtype=np.uint8), 3)
