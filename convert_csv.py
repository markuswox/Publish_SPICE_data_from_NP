import xarray as xr
import pandas as pd
import numpy as np
import yaml
import os
import csv
from datetime import datetime
from dateutil.parser import parse
import re


def convert_csv_to_netcdf(config):
    """
    Converts CSV files to NetCDF format based on a given configuration.

    Args:
        config (dict): Configuration dictionary containing input paths as a list, output path, and global attributes.
    """

    # Get the list of input CSV files from the configuration
    data_files = config.get('input_path', {})

    # Loop through each CSV file in the input path
    for data_file in data_files:

        # Detect the first row where column 0 is a datetime
        with open(data_file, 'r') as f:
            reader = csv.reader(f)
            for i, row in enumerate(reader):
                if len(row) == 0:
                    continue  # skip empty rows
                try:
                    parse(row[0])
                    start_row = i
                    break
                except:
                    continue

        # Now read CSV from that row
        df = pd.read_csv(data_file, skiprows=range(start_row), header=None,  # CSV has no header
                names=[
                    'time','period','pressure','humidity','h1','t1','h2','t2','h3','t3','h4','t4','h5','t5','h6','t6'
                ]  # Assigning column names for the data
            )

        # Convert time column to datetime64
        df['time'] = pd.to_datetime(df['time'])

        # Reference time
        reference_time = '1970-01-01T00:00:00'

        # Calculating the numeric time offsets in seconds since the reference time
        time_numeric = (df['time'] - pd.Timestamp(reference_time)).dt.total_seconds()

        # Creating an xarray Dataset from the DataFrame
        # Defining coordinates (time) and data variables (other columns)
        ds = xr.Dataset(
            coords={
                'time': time_numeric,
            },
            data_vars={
            }
        )

        # Adding data variables to netcdf
        for col in df.columns:
            if col != 'time':  # Exclude the coordinate column
                if type(df[col].values) == 'int64':
                    ds[col] = ('time', np.int32(df[col].values))  # Assign the column to data_vars with the 'time' dimension
                else:
                    ds[col] = ('time', df[col].values)  # Assign the column to data_vars with the 'time' dimension

        # Adding std names for each variable

        ds['period'].attrs['standard_name'] = 'harmonic_period'
        ds['pressure'].attrs['standard_name'] = 'air_pressure'
        ds['humidity'].attrs['standard_name'] = 'humidity_mixing_ratio'

        for key, value in ds.data_vars.items():
            if re.fullmatch(r"h\d+", key):
                ds[key].attrs['standard_name'] = 'surface_snow_thickness'
            if re.fullmatch(r"t\d+", key):
                ds[key].attrs['standard_name'] = 'air_temperature'
        

        # Adding units for each variable
        ds['period'].attrs['units'] = f'seconds since {reference_time}'
        ds['pressure'].attrs['units'] = 'hPa'
        ds['humidity'].attrs['units'] = 'percent'

        for key, value in ds.data_vars.items():
            if re.fullmatch(r"h\d+", key):
                ds[key].attrs['units'] = 'm'
            if re.fullmatch(r"t\d+", key):
                ds[key].attrs['units'] = 'degree_Celsius'


        # Adding long names for each variable
        ds['period'].attrs['long_name'] = 'period between measurements'
        ds['pressure'].attrs['long_name'] = 'air pressure at surface'
        ds['humidity'].attrs['long_name'] = 'humidity mixing ratio at surface'

        for key, value in ds.data_vars.items():
            if re.fullmatch(r"h\d+", key):
                ds[key].attrs['long_name'] = f'snow height (m) at timestamp + period x{int(key[-1])-1}'
                print(f'{ds[key].attrs['long_name']}')
        
            if re.fullmatch(r"t\d+", key):
                ds[key].attrs['long_name'] = f'air temperature (°C) at timestamp x{int(key[-1])-1}'
                print(f'{ds[key].attrs['long_name']}')


        # Adding featureType and title
        ds.attrs['title'] = str(os.path.splitext(os.path.basename(data_file))[0])  # Use the file name (without extension) as the title

        # Adding spatial and temporal coverage metadata
        ds.attrs['time_coverage_start'] = np.min(ds['time'].values)
        ds.attrs['time_coverage_end'] = np.max(ds['time'].values)
        ds.attrs['date_created'] = str(np.datetime64('today', 'D'))  # Record the creation date

        # Adding ACDD global attributes specified in the configuration
        global_attributes = config.get('global_attributes', {})
        for key, values in global_attributes.items():
            if values:
                ds.attrs[key] = values

        # Saving the dataset to a NetCDF file
        netcdf_file = f"{str(os.path.splitext(os.path.basename(data_file))[0])}.nc"

        output_path = config.get('output_path', {})[0]

        #Adding attribute history
        ds.attrs['history'] = f"{np.datetime64('now')} {os.getlogin()} {os.path.basename(__file__)} -input {os.path.basename(data_file)} -output {netcdf_file}"

        ds.to_netcdf(output_path + '/' + netcdf_file)
        print(f"NetCDF file '{output_path + netcdf_file}' created successfully!")

        print(ds)
        
        for i, k in ds.attrs.items():
            print(f'{i} : {k} \n')

        print('---------------------------------------------------------------------------------------------------------------')


if __name__ == "__main__":

    with open('config.yaml', 'r') as file:
        config = yaml.safe_load(file)

    convert_csv_to_netcdf(config)