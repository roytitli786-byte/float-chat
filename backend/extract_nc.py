from pathlib import Path
import xarray as xr

nc_path = Path(r"C:\Users\User\Downloads\20190101_prof.nc")

wanted_vars = [
    "PLATFORM_NUMBER",
    "CYCLE_NUMBER",
    "JULD",
    "LATITUDE",
    "LONGITUDE",
    "PRES",
    "PRES_ADJUSTED",
    "PRES_QC",
    "TEMP",
    "TEMP_ADJUSTED",
    "TEMP_QC",
    "PSAL",
    "PSAL_ADJUSTED",
    "PSAL_QC",
]

with xr.open_dataset(nc_path) as ds:
    available = [v for v in wanted_vars if v in ds.data_vars]
    subset = ds[available]

    print("Available core variables:", available)
    print("Dimensions:", dict(subset.sizes))

    # Step 3: Preview sample values from the first profile (index 0)
    print("\n--- Sample Profile 0 Metadata ---")
    for name in ["PLATFORM_NUMBER", "CYCLE_NUMBER", "JULD", "LATITUDE", "LONGITUDE"]:
        if name in subset:
            val = subset[name].isel({dim: 0 for dim in subset[name].dims if dim != "N_LEVELS"})
            print(f"{name}: {val.values}")

    # Preview first 5 pressure/temperature/salinity levels for profile 0
    print("\n--- Sample Measurements (Profile 0, First 5 Levels) ---")
    for name in ["PRES", "TEMP", "PSAL", "TEMP_QC", "PSAL_QC"]:
        if name in subset:
            arr = subset[name]
            idx = {dim: 0 for dim in arr.dims}
            if "N_LEVELS" in arr.dims:
                idx["N_LEVELS"] = slice(0, 5)
            print(f"{name}: {arr.isel(idx).values}")