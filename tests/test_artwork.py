import numpy as np
import pytest

from ascii_christmas.artwork import (
    create_christmas_artwork,
    render_ascii_christmas_artwork,
)
from ascii_christmas.particle_engine import sample_image_targets


def test_christmas_artwork_has_requested_size_and_is_reproducible():
    first = create_christmas_artwork((360, 352), seed=21)
    second = create_christmas_artwork((360, 352), seed=21)

    assert first.size == (360, 352)
    assert first.mode == "RGB"
    assert first.tobytes() == second.tobytes()
    assert len(np.unique(np.asarray(first).reshape(-1, 3), axis=0)) > 20


def test_moonlit_window_view_is_present_in_the_artwork():
    artwork = np.asarray(create_christmas_artwork())
    moon_pixel = artwork[432 + 176, 492]

    assert int(moon_pixel.mean()) > 170


def test_snowy_town_buildings_remain_visible_in_dark_window():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    building_pixel = artwork[432 + 700, 95]

    # The window is a background element, so it must retain enough contrast
    # to survive the ASCII conversion without competing with the foreground.
    assert int(building_pixel.mean()) > 35


def test_indoor_room_has_warm_walls_and_a_wooden_floor():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    wall_pixel = artwork[432 + 80, 980]
    floor_pixel = artwork[432 + 1040, 1000]

    assert int(wall_pixel[0]) > int(wall_pixel[2])
    assert int(wall_pixel.mean()) > 75
    assert int(floor_pixel[0]) > int(floor_pixel[2])
    assert int(floor_pixel.mean()) > 65


def test_warm_wall_sconce_is_visible_near_the_window():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    sconce_pixel = artwork[432 + 278, 700]

    assert int(sconce_pixel[0]) > int(sconce_pixel[2])
    assert int(sconce_pixel.mean()) > 120


def test_window_is_framed_by_visible_red_curtains():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    curtain_pixel = artwork[432 + 200, 60]

    assert int(curtain_pixel[0]) > int(curtain_pixel[1]) * 1.8
    assert int(curtain_pixel[2]) > int(curtain_pixel[1])


def test_portrait_canvas_extends_the_room_wall_and_floor():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    upper_wall = artwork[150, 900]
    lower_floor = artwork[1750, 900]

    assert int(upper_wall[0]) > int(upper_wall[2])
    assert int(upper_wall.mean()) > 105
    assert int(lower_floor[0]) > int(lower_floor[2])
    assert int(lower_floor.mean()) > 100


def test_head_can_be_rendered_as_an_independent_layer():
    with_head = create_christmas_artwork((360, 640), head_visible=True)
    without_head = create_christmas_artwork((360, 640), head_visible=False)

    assert with_head.size == without_head.size
    assert with_head.tobytes() != without_head.tobytes()


def test_cat_ears_can_be_rendered_as_independent_layers():
    with_ears = create_christmas_artwork((360, 640), ears_visible=True)
    without_ears = create_christmas_artwork((360, 640), ears_visible=False)

    assert with_ears.size == without_ears.size
    assert with_ears.tobytes() != without_ears.tobytes()


def test_body_can_be_rendered_as_an_independent_layer():
    with_body = create_christmas_artwork((360, 640), body_visible=True)
    without_body = create_christmas_artwork((360, 640), body_visible=False)

    assert with_body.size == without_body.size
    assert with_body.tobytes() != without_body.tobytes()


def test_cat_head_has_a_more_compact_outline():
    full = create_christmas_artwork(seed=17)
    headless = create_christmas_artwork(seed=17, head_visible=False)
    # This point was inside the former oversized cheek, but is now outside
    # the smaller feline head silhouette.
    assert full.getpixel((265, 432 + 440)) == headless.getpixel((265, 432 + 440))


def test_cat_has_slimmer_forelegs_and_layered_grey_fur():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    torso = artwork[432 + 610:432 + 960, 270:700]
    unique_tones = np.unique(torso.reshape(-1, 3), axis=0)

    assert len(unique_tones) > 24
    assert int(artwork[432 + 980, 365].mean()) > 185
    assert int(artwork[432 + 980, 565].mean()) > 185


def test_cat_face_has_distinct_muzzle_pads_and_natural_eye_details():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    left_muzzle = artwork[432 + 525, 440]
    right_muzzle = artwork[432 + 525, 484]
    nose = artwork[432 + 540, 464]

    assert int(left_muzzle.mean()) > 180
    assert int(right_muzzle.mean()) > 180
    assert int(nose[0]) > int(nose[1])
    assert int(nose[2]) > int(nose[1])


def test_tail_can_be_rendered_as_an_independent_layer():
    with_tail = create_christmas_artwork((360, 640), tail_visible=True)
    without_tail = create_christmas_artwork((360, 640), tail_visible=False)

    assert with_tail.size == without_tail.size
    assert with_tail.tobytes() != without_tail.tobytes()


def test_christmas_tree_has_visible_red_baubles():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    red_bauble = artwork[432 + 300, 824]

    assert int(red_bauble[0]) > int(red_bauble[1]) * 1.8
    assert int(red_bauble[0]) > int(red_bauble[2]) * 1.8


def test_wrapped_gifts_are_visible_at_the_foot_of_the_tree():
    artwork = np.asarray(create_christmas_artwork(seed=17))
    red_gift = artwork[432 + 925, 733]
    green_gift = artwork[432 + 948, 930]

    assert int(red_gift[0]) > int(red_gift[1]) * 1.5
    assert int(green_gift[1]) > int(green_gift[0]) * 1.4


def test_christmas_tree_keeps_a_clear_green_contrast():
    artwork = create_christmas_artwork(seed=10)
    tree_pixel = np.asarray(artwork)[432 + 180, 875]

    assert int(tree_pixel[1]) >= 145
    assert int(tree_pixel[1]) > int(tree_pixel[0]) * 1.5


def test_generated_artwork_can_be_sampled_for_particle_targets():
    artwork = create_christmas_artwork((240, 235), seed=5)
    targets = sample_image_targets(artwork, 500, seed=5)

    assert targets.count == 500
    assert np.all(targets.positions[:, 0] >= 0)
    assert np.all(targets.positions[:, 0] < 240)
    assert np.all(targets.positions[:, 1] >= 0)
    assert np.all(targets.positions[:, 1] < 235)


def test_ascii_artwork_renderer_returns_a_valid_image():
    result = render_ascii_christmas_artwork(
        (320, 313),
        columns=55,
        font_size=8,
        seed=9,
    )

    assert result.mode == "RGB"
    assert result.width > 0
    assert result.height > 0


@pytest.mark.parametrize("size", [(0, 100), (100, 0), (-1, 20)])
def test_invalid_artwork_size_is_rejected(size):
    with pytest.raises(ValueError, match="size"):
        create_christmas_artwork(size)
