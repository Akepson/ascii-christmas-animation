import inspect

import numpy as np
import pytest
from PIL import ImageFont

import ascii_christmas.renderer as ascii_renderer

from ascii_christmas.animation import (
    AnimationConfig,
    GREETING_TEXT,
    GREETING_HEART_LAYOUT,
    _ear_flick_angle,
    _greeting_visible_character_count,
    _prepare_ascii_body_sprite,
    _body_idle_pose,
    _prepare_ascii_ear_sprites,
    _tree_twinkle_overlay,
    _fit_greeting_font,
    _body_breath_overlay,
    _colourful_light_string_overlay,
    _intro_outline_overlay,
    _load_greeting_font,
    _prepare_ascii_greeting,
    _prepare_ascii_heart_sprites,
    _tail_sway_overlay,
    _tree_cascade_overlay,
    _window_reflection_overlay,
    _window_snow_overlay,
    iter_animation_frames,
)
from ascii_christmas.artwork import create_christmas_artwork


def test_greeting_font_fallback_scales_to_a_readable_size():
    font = _load_greeting_font(96)
    bounds = font.getbbox("Merry Christmas")

    assert bounds[3] - bounds[1] >= 60
    assert font.getlength("Merry Christmas") >= 500


def test_personalized_greeting_text_fits_the_portrait_canvas():
    assert GREETING_TEXT == "Merry Christmas Erica"

    font = _fit_greeting_font(GREETING_TEXT, canvas_width=1080, preferred_size=99)

    assert font.size < 99
    assert font.getlength(GREETING_TEXT) + 4 <= 1080 * 0.92


def test_personalized_greeting_and_hearts_are_ascii_glyph_layers():
    config = AnimationConfig(
        canvas_size=(360, 640),
        fps=2,
        duration_seconds=2,
        particle_count=20,
        ascii_columns=90,
        ascii_font_size=8,
        reveal_seconds=0.5,
        greeting_start_seconds=0.5,
        fade_start_seconds=1.5,
    )
    greeting, glow, bounds, letter_boundaries = _prepare_ascii_greeting(config)
    hearts = _prepare_ascii_heart_sprites(config)

    greeting_alpha = np.asarray(greeting.getchannel("A"))
    assert bounds[2] > bounds[0]
    assert bounds[3] > bounds[1]
    assert np.count_nonzero(greeting_alpha) > 250
    assert len(np.unique(greeting_alpha)) > 8
    assert glow.getchannel("A").getbbox() is not None
    assert len(letter_boundaries) == len(GREETING_TEXT)
    assert letter_boundaries[-1] == bounds[2]
    assert all(
        left < right
        for left, right in zip((bounds[0], *letter_boundaries[:-1]), letter_boundaries)
    )

    assert len(hearts) == 3
    for heart in hearts:
        heart_alpha = np.asarray(heart.getchannel("A"))
        assert heart_alpha.max() > 0
        assert np.count_nonzero(heart_alpha) > 50
        assert len(np.unique(heart_alpha)) > 5


def test_greeting_streams_one_character_at_a_time():
    count = len(GREETING_TEXT)

    assert GREETING_TEXT == "Merry Christmas Erica"
    assert _greeting_visible_character_count(9.9, 10.0, count) == 0
    assert _greeting_visible_character_count(10.2, 10.0, count) == 1
    assert _greeting_visible_character_count(10.2 + 5 * 0.105, 10.0, count) == 6
    assert _greeting_visible_character_count(13.0, 10.0, count) == count


def test_greeting_has_seven_staggered_hearts_around_the_cat():
    assert len(GREETING_HEART_LAYOUT) == 7
    assert len({spec[0] for spec in GREETING_HEART_LAYOUT}) == 7
    assert {spec[3] for spec in GREETING_HEART_LAYOUT} == {0, 1, 2}
    stagger_delays = [spec[5] for spec in GREETING_HEART_LAYOUT]
    assert len(set(stagger_delays)) == 7
    assert min(stagger_delays) == 0.0
    assert max(stagger_delays) >= 1.0


def test_ascii_ears_are_separate_antialiased_sprites_and_twitch_independently():
    config = AnimationConfig(
        canvas_size=(360, 640),
        fps=10,
        duration_seconds=2,
        particle_count=20,
        ascii_columns=90,
        ascii_font_size=8,
        reveal_seconds=0.5,
        greeting_start_seconds=0.5,
        fade_start_seconds=1.5,
    )
    ears = _prepare_ascii_ear_sprites(config)

    assert len(ears) == 2
    for sprite, position, pivot in ears:
        alpha = np.asarray(sprite.getchannel("A"))
        assert sprite.mode == "RGBA"
        assert alpha.max() > 0
        assert np.count_nonzero(alpha) > 40
        assert len(np.unique(alpha)) > 4
        assert 0 <= pivot[0] < sprite.width
        assert 0 <= pivot[1] < sprite.height

    assert _ear_flick_angle(5.0, 0) == 0.0
    assert _ear_flick_angle(8.15, 0) > 3.0
    assert _ear_flick_angle(9.25, 1) < -3.0
    assert _ear_flick_angle(9.25, 0) != _ear_flick_angle(9.25, 1)


def test_body_is_a_separate_ascii_layer_with_a_gentle_idle_pose():
    config = AnimationConfig(
        canvas_size=(360, 640),
        fps=10,
        duration_seconds=2,
        particle_count=20,
        ascii_columns=90,
        ascii_font_size=8,
        reveal_seconds=0.5,
        greeting_start_seconds=0.5,
        fade_start_seconds=1.5,
    )
    sprite, position, pivot = _prepare_ascii_body_sprite(config)
    alpha = np.asarray(sprite.getchannel("A"))

    assert sprite.mode == "RGBA"
    assert alpha.max() > 0
    assert np.count_nonzero(alpha) > 400
    assert len(np.unique(alpha)) > 5
    assert 0 <= pivot[0] < sprite.width
    assert 0 <= pivot[1] < sprite.height
    assert _body_idle_pose(5.0, config.canvas_size) == (0, 0, 0.0)
    assert _body_idle_pose(8.0, config.canvas_size) != _body_idle_pose(
        8.5, config.canvas_size
    )


def test_tree_twinkles_have_independent_bulbs_and_colours():
    first = _tree_twinkle_overlay((360, 640), time_seconds=8.0)
    second = _tree_twinkle_overlay((360, 640), time_seconds=8.5)
    alpha = np.asarray(first.getchannel("A"))

    assert np.count_nonzero(alpha) > 10
    assert first.tobytes() != second.tobytes()


def test_window_snow_is_bright_and_dense_enough_to_read():
    snow = _window_snow_overlay((360, 640), time_seconds=5.0, seed=13)
    alpha = np.asarray(snow.getchannel("A"))

    assert int(alpha.max()) > 225
    assert np.count_nonzero(alpha) > 350


def test_intro_spark_draws_a_bright_continuous_outline_after_black_opening():
    blank = _intro_outline_overlay((360, 640), time_seconds=0.0)
    traced = _intro_outline_overlay((360, 640), time_seconds=1.8)
    alpha = np.asarray(traced.getchannel("A"))

    assert blank.getchannel("A").getbbox() is None
    assert traced.getchannel("A").getbbox() is not None
    assert int(alpha.max()) >= 240
    assert int(np.count_nonzero(alpha > 12)) > 250


def test_window_snow_stays_inside_the_window_glass():
    snow = _window_snow_overlay((540, 960), time_seconds=5.0, seed=13)
    alpha = np.asarray(snow.getchannel("A"))
    nonzero = np.argwhere(alpha > 0)

    assert len(nonzero) > 0
    assert int(nonzero[:, 1].min()) >= 64
    assert int(nonzero[:, 1].max()) <= 268
    assert int(nonzero[:, 0].min()) >= 255
    assert int(nonzero[:, 0].max()) <= 605


def test_window_snow_changes_position_over_time():
    first = _window_snow_overlay((180, 320), time_seconds=4.0, seed=7)
    second = _window_snow_overlay((180, 320), time_seconds=4.5, seed=7)

    assert first.tobytes() != second.tobytes()


def test_tree_lights_cascade_from_the_star_downward():
    before = _tree_cascade_overlay((180, 320), time_seconds=3.3)
    after = _tree_cascade_overlay((180, 320), time_seconds=4.6)

    assert before.getchannel("A").getbbox() is None
    assert after.getchannel("A").getbbox() is not None


def test_paw_light_string_twinkles_over_time():
    first = _colourful_light_string_overlay((180, 320), time_seconds=5.0)
    second = _colourful_light_string_overlay((180, 320), time_seconds=5.5)

    assert first.tobytes() != second.tobytes()


def test_tail_is_ascii_glyphs_attached_to_the_body_and_sways():
    still = _tail_sway_overlay(
        (360, 640), time_seconds=6.0, columns=90, font_size=8
    )
    awake_a = _tail_sway_overlay(
        (360, 640), time_seconds=7.0, columns=90, font_size=8
    )
    awake_b = _tail_sway_overlay(
        (360, 640), time_seconds=7.5, columns=90, font_size=8
    )
    still_alpha = np.asarray(still.getchannel("A"))

    # The ASCII layer reaches back into the cat's torso at its attachment point.
    root_patch = still_alpha[410:440, 208:238]
    assert np.count_nonzero(root_patch) > 0

    # Rendered glyphs have antialiased pixel values and a transparent background.
    assert len(np.unique(still_alpha)) > 8
    assert np.count_nonzero(still_alpha) > 100
    assert awake_a.tobytes() != awake_b.tobytes()


def test_ascii_tail_attachment_survives_a_proportional_font_fallback(monkeypatch):
    fallback_font = ImageFont.load_default()
    monkeypatch.setattr(
        ascii_renderer,
        "_load_monospace_font",
        lambda font_size: fallback_font,
    )

    tail = _tail_sway_overlay(
        (360, 640), time_seconds=6.0, columns=90, font_size=8
    )
    alpha = np.asarray(tail.getchannel("A"))

    # This is the Mac fallback-font case: a proportional font must not shift
    # the ASCII tail away from its body attachment point.
    root_patch = alpha[410:440, 208:238]
    assert np.count_nonzero(root_patch) > 0


def test_window_reflections_and_chest_breathing_are_animated():
    reflection_a = _window_reflection_overlay((540, 960), time_seconds=4.0)
    reflection_b = _window_reflection_overlay((540, 960), time_seconds=5.0)
    breath_a = _body_breath_overlay((180, 320), time_seconds=4.0)
    breath_b = _body_breath_overlay((180, 320), time_seconds=5.0)

    assert reflection_a.tobytes() != reflection_b.tobytes()
    assert breath_a.tobytes() != breath_b.tobytes()


def test_artwork_supports_open_and_closed_eye_states():
    opened = create_christmas_artwork((360, 352), seed=12, eyes_open=True)
    closed = create_christmas_artwork((360, 352), seed=12, eyes_open=False)

    assert opened.size == closed.size
    assert opened.tobytes() != closed.tobytes()


def test_animation_config_calculates_frame_count():
    config = AnimationConfig(
        canvas_size=(240, 426),
        fps=4,
        duration_seconds=2.5,
        particle_count=80,
        ascii_columns=42,
        ascii_font_size=8,
        reveal_seconds=0.7,
        greeting_start_seconds=0.9,
        fade_start_seconds=2.0,
    )

    assert config.frame_count == 10


def test_animation_api_does_not_accept_or_render_source_code():
    parameters = inspect.signature(iter_animation_frames).parameters

    assert "code_source" not in parameters
    assert "source" not in parameters


def test_animation_frame_iterator_returns_deterministic_fullscreen_frames():
    config = AnimationConfig(
        canvas_size=(240, 426),
        fps=2,
        duration_seconds=1.5,
        particle_count=80,
        ascii_columns=44,
        ascii_font_size=8,
        reveal_seconds=0.6,
        greeting_start_seconds=0.4,
        fade_start_seconds=1.0,
        seed=23,
    )

    first_run = list(iter_animation_frames(config, crt_config=None))
    second_run = list(iter_animation_frames(config, crt_config=None))

    assert len(first_run) == config.frame_count == 3
    assert all(frame.size == config.canvas_size for frame in first_run)
    assert all(frame.mode == "RGB" for frame in first_run)
    assert [frame.tobytes() for frame in first_run] == [
        frame.tobytes() for frame in second_run
    ]


def test_default_artwork_and_animation_use_full_portrait_canvas():
    assert create_christmas_artwork().size == (1080, 1920)
    assert AnimationConfig().canvas_size == (1080, 1920)
    assert AnimationConfig().fps == 60
    assert AnimationConfig().frame_count == 1080


def test_animation_ends_on_a_black_frame():
    config = AnimationConfig(
        canvas_size=(180, 320),
        fps=2,
        duration_seconds=2,
        particle_count=40,
        ascii_columns=35,
        ascii_font_size=8,
        reveal_seconds=0.5,
        greeting_start_seconds=0.8,
        fade_start_seconds=1.0,
        seed=4,
    )

    frames = list(iter_animation_frames(config, crt_config=None))
    last_pixels = np.asarray(frames[-1])

    assert np.max(last_pixels) == 0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"canvas_size": (0, 100)},
        {"fps": 0},
        {"duration_seconds": 0},
        {"particle_count": -1},
        {"ascii_columns": 0},
        {"reveal_seconds": 0},
        {"greeting_start_seconds": 5, "duration_seconds": 4},
        {"fade_start_seconds": 5, "duration_seconds": 4},
    ],
)
def test_invalid_animation_config_is_rejected(kwargs):
    with pytest.raises(ValueError):
        AnimationConfig(**kwargs)


def test_animation_supports_short_durations_less_than_one_second():
    config = AnimationConfig(
        canvas_size=(160, 284),
        fps=2,
        duration_seconds=1,
        particle_count=30,
        ascii_columns=28,
        ascii_font_size=8,
        reveal_seconds=0.4,
        greeting_start_seconds=0.5,
        fade_start_seconds=0.75,
        seed=15,
    )
    frames = list(iter_animation_frames(config, crt_config=None))

    assert len(frames) == config.frame_count == 2
    assert all(frame.size == config.canvas_size for frame in frames)
