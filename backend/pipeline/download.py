import os
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen

from pipeline.discover import ProfileIndexEntry


class DownloadError(Exception):
    """A profile could not be downloaded after all retries."""


@dataclass(frozen=True)
class DownloadResult:
    entry: ProfileIndexEntry
    path: Path
    status: str
    error: str | None = None


class _RateLimiter:
    def __init__(self, interval_seconds: float):
        self.interval_seconds = interval_seconds
        self.last_request_at: float | None = None

    def wait(self) -> None:
        now = time.monotonic()
        if self.last_request_at is not None:
            remaining = self.interval_seconds - (now - self.last_request_at)
            if remaining > 0:
                time.sleep(remaining)
        self.last_request_at = time.monotonic()


def _validate_target_path(entry: ProfileIndexEntry, raw_dir: Path) -> Path:
    relative = PurePosixPath(entry.file)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Unsafe profile file path: {entry.file}")

    parts = relative.parts
    if (
        len(parts) < 3
        or parts[0] != entry.dac
        or parts[1] != str(entry.wmo_id)
        or parts[-1] == ""
    ):
        raise ValueError(f"Profile file identity does not match index entry: {entry.file}")

    return raw_dir.joinpath(*parts)


def _download_with_retries(
    url: str,
    *,
    timeout_seconds: int,
    retries: int,
    retry_backoff_seconds: float,
    user_agent: str,
    rate_limiter: _RateLimiter,
) -> bytes:
    if retries < 1:
        raise ValueError("retries must be at least 1")

    request = Request(url, headers={"User-Agent": user_agent})
    last_error: OSError | None = None
    for attempt in range(1, retries + 1):
        rate_limiter.wait()
        try:
            with urlopen(request, timeout=timeout_seconds) as response:
                return response.read()
        except OSError as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(retry_backoff_seconds * attempt)

    raise DownloadError(f"Download failed after {retries} attempts: {last_error}")


def download_profile(
    entry: ProfileIndexEntry,
    *,
    raw_dir: Path,
    gdac_root: str,
    timeout_seconds: int,
    retries: int,
    retry_backoff_seconds: float,
    rate_limit_seconds: float,
    user_agent: str,
    rate_limiter: _RateLimiter | None = None,
) -> DownloadResult:
    """Download one profile atomically, skipping any existing non-empty raw file."""
    target = _validate_target_path(entry, raw_dir)
    if target.is_file() and target.stat().st_size > 0:
        return DownloadResult(entry=entry, path=target, status="skipped")

    url = f"{gdac_root.rstrip('/')}/dac/{entry.file}"
    limiter = rate_limiter or _RateLimiter(rate_limit_seconds)
    try:
        payload = _download_with_retries(
            url,
            timeout_seconds=timeout_seconds,
            retries=retries,
            retry_backoff_seconds=retry_backoff_seconds,
            user_agent=user_agent,
            rate_limiter=limiter,
        )
    except (DownloadError, OSError, ValueError) as exc:
        return DownloadResult(entry=entry, path=target, status="error", error=str(exc))

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.part")
    try:
        with temporary.open("wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(target)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        return DownloadResult(entry=entry, path=target, status="error", error=str(exc))

    return DownloadResult(entry=entry, path=target, status="downloaded")


def download_profiles(
    entries: list[ProfileIndexEntry],
    *,
    raw_dir: Path,
    gdac_root: str,
    timeout_seconds: int,
    retries: int,
    retry_backoff_seconds: float,
    rate_limit_seconds: float,
    user_agent: str,
) -> list[DownloadResult]:
    """Download a batch while preserving existing raw files and continuing on errors."""
    limiter = _RateLimiter(rate_limit_seconds)
    results: list[DownloadResult] = []
    for entry in entries:
        result = download_profile(
            entry,
            raw_dir=raw_dir,
            gdac_root=gdac_root,
            timeout_seconds=timeout_seconds,
            retries=retries,
            retry_backoff_seconds=retry_backoff_seconds,
            rate_limit_seconds=rate_limit_seconds,
            user_agent=user_agent,
            rate_limiter=limiter,
        )
        results.append(result)
    return results
