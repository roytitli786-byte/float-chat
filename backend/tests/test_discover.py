from datetime import date

from pipeline.discover import REGION_BOXES, filter_profiles, parse_index


INDEX_TEXT = """\
# Title : Profile directory file
file,date,latitude,longitude,ocean,profiler_type,institution,date_update
aoml/2902201/profiles/D2902201_001.nc,20240101120000,15.0,70.0,A,845,AO,20240102120000
csiro/2902202/profiles/R2902202_001.nc,20240601120000,-10.0,80.0,I,845,CS,20240602120000
aoml/2902203/profiles/R2902203_001.nc,20250101120000,15.0,70.0,A,845,AO,20250102120000
bad-row
"""


def test_parse_index_extracts_identity_and_metadata():
    entries = parse_index(INDEX_TEXT)

    assert len(entries) == 3
    assert entries[0].dac == "aoml"
    assert entries[0].wmo_id == 2902201
    assert entries[0].data_mode == "D"
    assert entries[1].data_mode == "R"
    assert entries[1].latitude == -10.0


def test_filter_profiles_applies_inclusive_date_region_dac_and_wmo():
    entries = parse_index(INDEX_TEXT)

    matches = filter_profiles(
        entries,
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        region=REGION_BOXES["indian_ocean"],
        dac="aoml",
    )

    assert [entry.wmo_id for entry in matches] == [2902201]

    wmo_matches = filter_profiles(entries, wmo_id=2902202)
    assert [entry.wmo_id for entry in wmo_matches] == [2902202]
