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
    assert args.fps == 30
    assert args.duration == 18
    assert args.quality == 6
