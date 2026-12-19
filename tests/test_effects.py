from PIL import Image
import numpy as np
import pytest

from ascii_christmas.effects import CRTConfig, CRTProcessor


def test_default_crt_effects_are_gentle():
    config = CRTConfig()

    assert config.scanline_strength == 0.012
    assert config.noise_amplitude == 1
    assert config.vignette_strength == 0.025


def test_crt_processor_preserves_frame_size_and_is_deterministic():
    source = Image.new("RGB", (96, 64), (180, 190, 200))
    processor = CRTProcessor((96, 64), seed=12)

    first = processor.apply(source, frame_index=4)
    second = processor.apply(source, frame_index=4)

    assert first.size == source.size
    assert first.mode == "RGB"
    assert first.tobytes() == second.tobytes()
    assert first.tobytes() != source.tobytes()


def test_crt_noise_changes_between_frames_but_not_for_same_frame():
    source = Image.new("RGB", (80, 60), (160, 160, 160))
    processor = CRTProcessor((80, 60), seed=4)

    frame_a = processor.apply(source, frame_index=1)
    frame_b = processor.apply(source, frame_index=2)

    assert frame_a.tobytes() != frame_b.tobytes()


def test_zero_strength_configuration_returns_unmodified_pixels():
    source = Image.new("RGB", (40, 30), (90, 120, 150))
    processor = CRTProcessor(
        source.size,
        CRTConfig(
            scanline_strength=0,
            noise_amplitude=0,
            vignette_strength=0,
        ),
    )

    result = processor.apply(source)

    assert np.array_equal(np.asarray(result), np.asarray(source))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"scanline_strength": -0.1},
        {"scanline_strength": 1.0},
        {"scanline_spacing": 0},
        {"noise_amplitude": 33},
        {"vignette_strength": -0.1},
    ],
)
def test_invalid_crt_configuration_is_rejected(kwargs):
    with pytest.raises(ValueError):
        CRTConfig(**kwargs)


def test_crt_processor_rejects_wrong_image_dimensions():
    processor = CRTProcessor((40, 30))
    with pytest.raises(ValueError, match="does not match"):
        processor.apply(Image.new("RGB", (30, 40)))
