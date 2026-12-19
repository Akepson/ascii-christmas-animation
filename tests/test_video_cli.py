from ascii_christmas.video_cli import build_parser


def test_render_cli_has_no_source_code_panel_argument():
    parser = build_parser()
    args = parser.parse_args(["--output", "output/fullscreen.mp4"])

    assert args.output.as_posix() == "output/fullscreen.mp4"
    assert not hasattr(args, "source")


def test_render_cli_keeps_portrait_fullscreen_defaults():
    args = build_parser().parse_args([])

    assert args.width == 1080
    assert args.height == 1920
    assert args.fps == 60
    assert args.duration == 18
    assert args.quality == 6



def test_render_cli_accepts_an_optional_music_track_and_audio_controls():
    args = build_parser().parse_args(
        [
            "--audio",
            "assets/christmas-song.m4a",
            "--audio-volume",
            "0.9",
            "--audio-fade-in",
            "0.2",
            "--audio-fade-out",
            "1.5",
        ]
    )

    assert args.audio.as_posix() == "assets/christmas-song.m4a"
    assert args.audio_volume == 0.9
    assert args.audio_fade_in == 0.2
    assert args.audio_fade_out == 1.5


def test_render_cli_keeps_audio_optional_by_default():
    args = build_parser().parse_args([])

    assert args.audio is None
    assert args.audio_volume == 1.0
    assert args.audio_fade_in == 0.0
    assert args.audio_fade_out == 0.0
