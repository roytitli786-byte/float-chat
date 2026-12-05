import math
import gsw
import numpy as np
import xarray as xr

GOOD_QC_FLAGS = {1, 2}


def _clean_float(val) -> float | None:
    if val is None or np.ma.is_masked(val):
        return None
    f = float(val)
    return None if math.isnan(f) or math.isinf(f) else f


def _clean_qc(val) -> int | None:
    f = _clean_float(val)
    return int(f) if f is not None else None


def extract_qc_records(ds: xr.Dataset, strict_qc: bool = True) -> list[dict]:
    """
    Convert an argopy/xarray dataset into normalized profile + measurement rows,
    filtering out bad/unverified readings based on QC flags.
    """
    if ds is None or len(ds.data_vars) == 0:
        return []

    # Normalize to point representation if indexed by N_POINTS
    pts = ds.argo.point2profile() if "N_PROF" not in ds.dims and hasattr(ds, "argo") else ds
    records: list[dict] = []

    n_points = pts.sizes.get("N_POINTS", 0)
    if n_points == 0:
        return []

    lat_arr = pts["LATITUDE"].values
    lon_arr = pts["LONGITUDE"].values
    time_arr = pts["TIME"].values
    wmo_arr = pts["PLATFORM_NUMBER"].values
    cyc_arr = pts["CYCLE_NUMBER"].values if "CYCLE_NUMBER" in pts else np.zeros(n_points)

    pres_arr = pts["PRES"].values if "PRES" in pts else np.full(n_points, np.nan)
    temp_arr = pts["TEMP"].values if "TEMP" in pts else np.full(n_points, np.nan)
    psal_arr = pts["PSAL"].values if "PSAL" in pts else np.full(n_points, np.nan)
    doxy_arr = pts["DOXY"].values if "DOXY" in pts else np.full(n_points, np.nan)

    pres_qc_arr = pts["PRES_QC"].values if "PRES_QC" in pts else np.full(n_points, np.nan)
    temp_qc_arr = pts["TEMP_QC"].values if "TEMP_QC" in pts else np.full(n_points, np.nan)
    psal_qc_arr = pts["PSAL_QC"].values if "PSAL_QC" in pts else np.full(n_points, np.nan)
    doxy_qc_arr = pts["DOXY_QC"].values if "DOXY_QC" in pts else np.full(n_points, np.nan)

    for i in range(n_points):
        lat = _clean_float(lat_arr[i])
        lon = _clean_float(lon_arr[i])
        wmo = _clean_qc(wmo_arr[i])
        cyc = _clean_qc(cyc_arr[i]) or 0

        if lat is None or lon is None or wmo is None:
            continue

        t_qc = _clean_qc(temp_qc_arr[i])
        s_qc = _clean_qc(psal_qc_arr[i])
        p_qc = _clean_qc(pres_qc_arr[i])

        if strict_qc:
            if t_qc is not None and t_qc not in GOOD_QC_FLAGS:
                continue
            if s_qc is not None and s_qc not in GOOD_QC_FLAGS:
                continue

        pres = _clean_float(pres_arr[i])
        temp = _clean_float(temp_arr[i])
        psal = _clean_float(psal_arr[i])
        doxy = _clean_float(doxy_arr[i])
        d_qc = _clean_qc(doxy_qc_arr[i])

        depth_m = None
        abs_sal = None
        cons_temp = None
        sigma0 = None

        if pres is not None:
            depth_m = _clean_float(gsw.z_from_p(pres, lat))
            if depth_m is not None:
                depth_m = abs(depth_m)

        if psal is not None and pres is not None and temp is not None:
            abs_sal = _clean_float(gsw.SA_from_SP(psal, pres, lon, lat))
            if abs_sal is not None:
                cons_temp = _clean_float(gsw.CT_from_t(abs_sal, temp, pres))
                if cons_temp is not None:
                    sigma0 = _clean_float(gsw.sigma0(abs_sal, cons_temp))

        ts_raw = str(np.datetime_as_string(time_arr[i], unit="s"))
        profile_id = f"{wmo}_{cyc}_{ts_raw}"

        records.append({
            "profile_id": profile_id,
            "wmo_id": wmo,
            "cycle_number": cyc,
            "profile_timestamp": time_arr[i],
            "latitude": lat,
            "longitude": lon,
            "pressure_dbar": pres,
            "pres_qc": p_qc,
            "depth_m": depth_m,
            "temp_c": temp,
            "temp_qc": t_qc,
            "psal_psu": psal,
            "psal_qc": s_qc,
            "doxy": doxy,
            "doxy_qc": d_qc,
            "cons_temp_c": cons_temp,
            "abs_sal_gkg": abs_sal,
            "sigma0_kgm3": sigma0,
        })

    return records