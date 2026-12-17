from datetime import date

from pipeline.run import build_parser


def test_cli_parses_example_month_range_and_region():
    args = build_parser().parse_args(
        [
            "--start",
            "2024-01",
            "--end",
            "2024-12",
            "--region",
            "indian_ocean",
            "--dac",
            "aoml",
            "--wmo",
            "2902201",
        ]
    )

    assert args.start == date(2024, 1, 1)
    assert args.end == date(2024, 12, 31)
    assert args.region == "indian_ocean"
    assert args.dac == "aoml"
    assert args.wmo == 2902201
