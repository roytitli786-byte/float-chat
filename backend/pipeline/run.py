import argparse
import calendar
import logging
from datetime import date

from pipeline.config import PipelineSettings, pipeline_settings
from pipeline.discover import REGION_BOXES, fetch_index, filter_profiles, parse_index
from pipeline.download import download_profiles
from pipeline.load import load_parquet_files
from pipeline.parse import parse_profile_file
from pipeline.transform import transform_profiles

logger = logging.getLogger("floatchat.pipeline")


def _parse_month(value: str) -> date:
    try:
        parsed = date.fromisoformat(f"{value}-01")
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected YYYY-MM") from exc
    return parsed


def _parse_end_month(value: str) -> date:
    start = _parse_month(value)
    last_day = calendar.monthrange(start.year, start.month)[1]
    return date(start.year, start.month, last_day)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract raw Argo GDAC profiles")
    parser.add_argument("--start", type=_parse_month, help="Start month (YYYY-MM)")
    parser.add_argument("--end", type=_parse_end_month, help="End month (YYYY-MM)")
    parser.add_argument("--region", choices=sorted(REGION_BOXES), help="Configured region")
    parser.add_argument("--dac", help="Optional DAC name")
    parser.add_argument("--wmo", type=int, help="Optional float WMO ID")
    return parser


def run_pipeline(
    *,
    start: date,
    end: date,
    region_name: str,
    dac: str | None,
    wmo_id: int | None,
    settings: PipelineSettings = pipeline_settings,
) -> dict[str, int]:
    """Run discovery, download, parse, transform, and database load."""
    region = REGION_BOXES[region_name]
    index_text = fetch_index(
        settings.index_url,
        timeout_seconds=settings.index_timeout_seconds,
    )
    entries = parse_index(index_text)
    selected = filter_profiles(
        entries,
        start=start,
        end=end,
        region=region,
        dac=dac,
        wmo_id=wmo_id,
    )
    logger.info("Discovered %d matching profiles", len(selected))

    download_results = download_profiles(
        selected,
        raw_dir=settings.raw_dir,
        gdac_root=settings.gdac_root,
        timeout_seconds=settings.download_timeout_seconds,
        retries=settings.download_retries,
        retry_backoff_seconds=settings.download_retry_backoff_seconds,
        rate_limit_seconds=settings.download_rate_limit_seconds,
        user_agent=settings.download_user_agent,
    )

    parse_results = []
    for result in download_results:
        if result.status == "error":
            logger.warning("Download failed for %s: %s", result.entry.file, result.error)
            continue
        parse_result = parse_profile_file(
            result.path,
            data_mode_hint=result.entry.data_mode,
        )
        if parse_result.error is not None:
            logger.warning("Parse failed for %s: %s", result.entry.file, parse_result.error)
        parse_results.append(parse_result)

    measurements_path, profiles_path = transform_profiles(
        parse_results,
        settings.processed_dir,
    )
    load_stats = load_parquet_files(profiles_path, measurements_path)
    return {
        "discovered": len(selected),
        "downloaded": sum(r.status == "downloaded" for r in download_results),
        "skipped": sum(r.status == "skipped" for r in download_results),
        "download_errors": sum(r.status == "error" for r in download_results),
        "parsed_files": sum(r.error is None for r in parse_results),
        "parse_errors": sum(r.error is not None for r in parse_results),
        **load_stats,
    }


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    parser = build_parser()
    args = parser.parse_args(argv)

    start = args.start or pipeline_settings.default_start
    end = args.end or pipeline_settings.default_end
    region_name = args.region or pipeline_settings.default_region
    dac = args.dac or pipeline_settings.default_dac
    wmo_id = args.wmo if args.wmo is not None else pipeline_settings.default_wmo

    if region_name not in REGION_BOXES:
        parser.error(f"unknown region: {region_name}")

    summary = run_pipeline(
        start=start,
        end=end,
        region_name=region_name,
        dac=dac,
        wmo_id=wmo_id,
    )
    logger.info("Pipeline complete: %s", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
