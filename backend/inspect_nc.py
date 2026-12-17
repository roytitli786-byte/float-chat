import xarray as xr

ds = xr.open_dataset(r"C:\Users\User\Downloads\20190101_prof.nc")
print(ds)
print("Variables:", list(ds.data_vars))
print("Coordinates:", list(ds.coords))