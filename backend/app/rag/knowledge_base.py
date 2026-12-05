from app.rag.chroma_client import get_argo_collection

ARGO_KNOWLEDGE_DOCS = [
    {
        "id": "schema_floats",
        "text": (
            "Table argo_floats: wmo_id (INTEGER PRIMARY KEY, World Meteorological Organization float ID), "
            "platform_type (VARCHAR), project_name (VARCHAR), last_seen_at (TIMESTAMPTZ), created_at (TIMESTAMPTZ)."
        ),
        "metadata": {"category": "schema", "table": "argo_floats"},
    },
    {
        "id": "schema_profiles",
        "text": (
            "Table argo_profiles: profile_id (VARCHAR PRIMARY KEY), wmo_id (INTEGER FK -> argo_floats.wmo_id), "
            "cycle_number (INTEGER), profile_timestamp (TIMESTAMPTZ in UTC), latitude (DOUBLE PRECISION), "
            "longitude (DOUBLE PRECISION), location (PostGIS GEOGRAPHY(Point, 4326)), data_mode (VARCHAR: R=real-time, A=adjusted, D=delayed)."
        ),
        "metadata": {"category": "schema", "table": "argo_profiles"},
    },
    {
        "id": "schema_measurements",
        "text": (
            "Table argo_measurements: id (BIGSERIAL PK), profile_id (VARCHAR FK -> argo_profiles.profile_id), "
            "level_idx (INTEGER), pressure_dbar (DOUBLE PRECISION), pres_qc (SMALLINT), depth_m (DOUBLE PRECISION), "
            "temp_c (DOUBLE PRECISION in-situ temperature in °C), temp_qc (SMALLINT), psal_psu (DOUBLE PRECISION practical salinity in PSU), "
            "psal_qc (SMALLINT), doxy (DOUBLE PRECISION dissolved oxygen), doxy_qc (SMALLINT), "
            "cons_temp_c (TEOS-10 conservative temperature °C), abs_sal_gkg (TEOS-10 absolute salinity g/kg), sigma0_kgm3 (potential density anomaly)."
        ),
        "metadata": {"category": "schema", "table": "argo_measurements"},
    },
    {
        "id": "qc_standards",
        "text": (
            "ARGO Quality Control (QC) flag standards: 0 = no QC performed, 1 = good data, 2 = probably good data, "
            "3 = probably bad data that are potentially correctable, 4 = bad data. "
            "By default, filter temp_qc IN (1, 2) and psal_qc IN (1, 2) to prioritize verified scientific measurements."
        ),
        "metadata": {"category": "domain_rules", "topic": "qc_flags"},
    },
    {
        "id": "spatial_and_basins",
        "text": (
            "Spatial queries use PostGIS on argo_profiles.location (SRID 4326) or latitude/longitude columns. "
            "Common ocean basin bounding boxes: Arabian Sea (longitude 50.0 to 78.0, latitude 5.0 to 25.0), "
            "Bay of Bengal (longitude 78.0 to 98.0, latitude 5.0 to 23.0), Tropical Indian Ocean (longitude 40.0 to 110.0, latitude -20.0 to 25.0)."
        ),
        "metadata": {"category": "spatial", "topic": "basins_and_postgis"},
    },
    {
        "id": "sql_patterns",
        "text": (
            "Join argo_profiles p and argo_measurements m on p.profile_id = m.profile_id when filtering by time, "
            "float wmo_id, or location and selecting temp_c, psal_psu, depth_m, or pressure_dbar. "
            "Always order depth profiles by m.depth_m ASC or m.pressure_dbar ASC and order time series by p.profile_timestamp ASC."
        ),
        "metadata": {"category": "sql_guidance", "topic": "joins_and_ordering"},
    },
]


def seed_knowledge_base() -> int:
    collection = get_argo_collection()
    existing_ids = set(collection.get(include=[])["ids"])

    new_docs = [doc for doc in ARGO_KNOWLEDGE_DOCS if doc["id"] not in existing_ids]
    if not new_docs:
        return 0

    collection.add(
        ids=[doc["id"] for doc in new_docs],
        documents=[doc["text"] for doc in new_docs],
        metadatas=[doc["metadata"] for doc in new_docs],
    )
    return len(new_docs)