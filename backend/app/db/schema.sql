CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS argo_floats (
    wmo_id INTEGER PRIMARY KEY,
    platform_type VARCHAR(64),
    project_name VARCHAR(128),
    last_seen_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS argo_profiles (
    profile_id VARCHAR(128) PRIMARY KEY,
    wmo_id INTEGER NOT NULL REFERENCES argo_floats(wmo_id) ON DELETE CASCADE,
    cycle_number INTEGER NOT NULL,
    profile_timestamp TIMESTAMPTZ NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    location GEOGRAPHY(Point, 4326) NOT NULL,
    data_mode VARCHAR(4) DEFAULT 'R',
    ingested_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (wmo_id, cycle_number, profile_timestamp)
);

CREATE TABLE IF NOT EXISTS argo_measurements (
    id BIGSERIAL PRIMARY KEY,
    profile_id VARCHAR(128) NOT NULL REFERENCES argo_profiles(profile_id) ON DELETE CASCADE,
    level_idx INTEGER NOT NULL,
    pressure_dbar DOUBLE PRECISION,
    pres_qc SMALLINT,
    depth_m DOUBLE PRECISION,
    temp_c DOUBLE PRECISION,
    temp_qc SMALLINT,
    psal_psu DOUBLE PRECISION,
    psal_qc SMALLINT,
    doxy DOUBLE PRECISION,
    doxy_qc SMALLINT,
    cons_temp_c DOUBLE PRECISION,
    abs_sal_gkg DOUBLE PRECISION,
    sigma0_kgm3 DOUBLE PRECISION,
    UNIQUE (profile_id, level_idx)
);

CREATE INDEX IF NOT EXISTS idx_profiles_timestamp ON argo_profiles (profile_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_profiles_wmo ON argo_profiles (wmo_id);
CREATE INDEX IF NOT EXISTS idx_profiles_location_gist ON argo_profiles USING GIST (location);
CREATE INDEX IF NOT EXISTS idx_measurements_profile ON argo_measurements (profile_id);