import numpy as np

from ascii_christmas.animation import AnimationConfig, iter_animation_frames


def test_animation_ends_on_a_black_frame_at_one_fps():
    config = AnimationConfig(
        canvas_size=(160, 284),
        fps=1,
        duration_seconds=18,
        particle_count=30,
        ascii_columns=28,
        ascii_font_size=8,
        reveal_seconds=0.8,
        greeting_start_seconds=9,
        fade_start_seconds=16.4,
        seed=15,
    )
    frames = list(
        iter_animation_frames("print('slow-fps')", config, crt_config=None)
    )

    assert len(frames) == 18
    assert np.max(np.asarray(frames[-1])) == 0
