# FloatChat backend

## Raw Argo GDAC pipeline

Run from this `backend/` directory:

```bash
python -m pipeline.run --start 2024-01 --end 2024-12 --region indian_ocean
```

The command reads the official GDAC profile index, filters profiles by the
selected month range and region, downloads raw netCDF files to `data/raw/`,
parses them, writes `data/processed/measurements.parquet` and
`data/processed/profiles.parquet`, and upserts rows into PostgreSQL/PostGIS.

Optional filters:

```bash
python -m pipeline.run --start 2024-01 --end 2024-12 --region indian_ocean --dac aoml --wmo 2902201
```

Pipeline settings can be set in `.env` with the `ARGO_PIPELINE_` prefix. The
defaults are Indian Ocean, 2024-01-01 through 2024-12-31, and the official
`https://data-argo.ifremer.fr/ar_index_global_prof.txt` index.
