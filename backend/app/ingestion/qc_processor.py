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


def _flatten_var(pts: xr.Dataset, name: str, n_points: int, n_prof: int | None = None, n_lev: int | None = None) -> np.ndarray:
    if name not in pts:
        return np.full(n_points, np.nan)
    arr = np.asarray(pts[name].values)
    if n_prof is not None and n_lev is not None:
        return np.broadcast_to(arr.reshape(n_prof, -1), (n_prof, n_lev)).reshape(-1)
    return arr.reshape(-1)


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

    if "N_POINTS" in pts.sizes:
        n_points = int(pts.sizes["N_POINTS"])
        if n_points == 0:
            return []
        lat_arr = _flatten_var(pts, "LATITUDE", n_points)
        lon_arr = _flatten_var(pts, "LONGITUDE", n_points)
        time_arr = _flatten_var(pts, "TIME", n_points)
        wmo_arr = _flatten_var(pts, "PLATFORM_NUMBER", n_points)
        cyc_arr = _flatten_var(pts, "CYCLE_NUMBER", n_points) if "CYCLE_NUMBER" in pts else np.zeros(n_points)

        pres_arr = _flatten_var(pts, "PRES", n_points)
        temp_arr = _flatten_var(pts, "TEMP", n_points)
        psal_arr = _flatten_var(pts, "PSAL", n_points)
        doxy_arr = _flatten_var(pts, "DOXY", n_points)

        pres_qc_arr = _flatten_var(pts, "PRES_QC", n_points)
        temp_qc_arr = _flatten_var(pts, "TEMP_QC", n_points)
        psal_qc_arr = _flatten_var(pts, "PSAL_QC", n_points)
        doxy_qc_arr = _flatten_var(pts, "DOXY_QC", n_points)
    elif "N_PROF" in pts.sizes and "N_LEVELS" in pts.sizes:
        n_prof = int(pts.sizes["N_PROF"])
        n_lev = int(pts.sizes["N_LEVELS"])
        n_points = n_prof * n_lev
        if n_points == 0:
            return []
        lat_arr = _flatten_var(pts, "LATITUDE", n_points, n_prof, n_lev)
        lon_arr = _flatten_var(pts, "LONGITUDE", n_points, n_prof, n_lev)
        time_arr = _flatten_var(pts, "TIME", n_points, n_prof, n_lev)
        wmo_arr = _flatten_var(pts, "PLATFORM_NUMBER", n_points, n_prof, n_lev)
        cyc_arr = _flatten_var(pts, "CYCLE_NUMBER", n_points, n_prof, n_lev) if "CYCLE_NUMBER" in pts else np.zeros(n_points)

        pres_arr = _flatten_var(pts, "PRES", n_points, n_prof, n_lev)
        temp_arr = _flatten_var(pts, "TEMP", n_points, n_prof, n_lev)
        psal_arr = _flatten_var(pts, "PSAL", n_points, n_prof, n_lev)
        doxy_arr = _flatten_var(pts, "DOXY", n_points, n_prof, n_lev)

        pres_qc_arr = _flatten_var(pts, "PRES_QC", n_points, n_prof, n_lev)
        temp_qc_arr = _flatten_var(pts, "TEMP_QC", n_points, n_prof, n_lev)
        psal_qc_arr = _flatten_var(pts, "PSAL_QC", n_points, n_prof, n_lev)
        doxy_qc_arr = _flatten_var(pts, "DOXY_QC", n_points, n_prof, n_lev)
    else:
        return []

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