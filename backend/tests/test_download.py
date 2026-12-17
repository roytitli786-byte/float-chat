from datetime import datetime, timezone

import pipeline.download as download_module
from pipeline.discover import ProfileIndexEntry
from pipeline.download import download_profile, download_profiles


def _entry() -> ProfileIndexEntry:
    return ProfileIndexEntry(
        file="aoml/2902201/profiles/D2902201_001.nc",
        profile_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        latitude=15.0,
        longitude=70.0,
        ocean="A",
        profiler_type="845",
        institution="AO",
        date_update=None,
        dac="aoml",
        wmo_id=2902201,
        data_mode="D",
    )


class _Response:
    def __init__(self, payload: bytes):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self) -> bytes:
        return self.payload


def test_download_profile_is_idempotent_and_preserves_raw_file(tmp_path, monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, timeout))
        return _Response(b"netcdf-content")

    monkeypatch.setattr(download_module, "urlopen", fake_urlopen)
    entry = _entry()
    kwargs = {
        "raw_dir": tmp_path,
        "gdac_root": "https://data-argo.ifremer.fr",
        "timeout_seconds": 10,
        "retries": 1,
        "retry_backoff_seconds": 0,
        "rate_limit_seconds": 0,
        "user_agent": "test",
    }

    first = download_profile(entry, **kwargs)
    second = download_profile(entry, **kwargs)

    assert first.status == "downloaded"
    assert second.status == "skipped"
    assert len(calls) == 1
    assert first.path.read_bytes() == b"netcdf-content"
    assert calls[0][0].endswith("/dac/aoml/2902201/profiles/D2902201_001.nc")


def test_download_profiles_retries_transient_error(tmp_path, monkeypatch):
    attempts = []

    def fake_urlopen(request, timeout):
        attempts.append(request.full_url)
        if len(attempts) == 1:
            raise OSError("temporary failure")
        return _Response(b"netcdf-content")

    monkeypatch.setattr(download_module, "urlopen", fake_urlopen)
    monkeypatch.setattr(download_module.time, "sleep", lambda _: None)

    results = download_profiles(
        [_entry()],
        raw_dir=tmp_path,
        gdac_root="https://data-argo.ifremer.fr",
        timeout_seconds=10,
        retries=2,
        retry_backoff_seconds=0,
        rate_limit_seconds=0,
        user_agent="test",
    )

    assert len(attempts) == 2
    assert results[0].status == "downloaded"
