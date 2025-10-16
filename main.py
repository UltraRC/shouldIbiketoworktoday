import openmeteo_requests
import os
from datetime import datetime, time, timedelta

import pandas as pd
import requests_cache
from retry_requests import retry

def save_weather_data(text):
    # Make sure the "data" directory exists
    os.makedirs("data", exist_ok=True)
    
    # Find the next available filename
    i = 0
    while True:
        filename = f"{i:02d}_weather_data.csv"
        filepath = os.path.join("data", filename)
        if not os.path.exists(filepath):
            break
        i += 1
    
    # Write data to the file
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(text)
    
    print(f"Saved data to: {filepath}")

# Write a function which returns a dataframe that contains the hourly weather for the next seven days
# Arguments: 
def get_7_day_hourly_weather(latitude, longitude):
    # Setup the Open-Meteo API client with cache and retry on error
    cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
    retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
    openmeteo = openmeteo_requests.Client(session = retry_session)

    # Make sure all required weather variables are listed here
    # The order of variables in hourly or daily is important to assign them correctly below
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        # Te Anau weather location
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ["temperature_2m", "rain", "showers", "wind_speed_10m"],
        "timezone": "Pacific/Auckland",
        "forecast_days": 7,
    }
    responses = openmeteo.weather_api(url, params=params)

    # Process first location. Add a for-loop for multiple locations or weather models
    response = responses[0]
    print(f"Coordinates: {response.Latitude()}°N {response.Longitude()}°E")
    print(f"Elevation: {response.Elevation()} m asl")
    print(f"Timezone: {response.Timezone()}{response.TimezoneAbbreviation()}")
    print(f"Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")

    # Process hourly data. The order of variables needs to be the same as requested.
    hourly = response.Hourly()
    hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()
    hourly_rain = hourly.Variables(1).ValuesAsNumpy()
    hourly_showers = hourly.Variables(2).ValuesAsNumpy()
    hourly_wind_speed_10m = hourly.Variables(3).ValuesAsNumpy()

    hourly_data = {"date": pd.date_range(
        start = pd.to_datetime(hourly.Time(), unit = "s", utc = True),
        end = pd.to_datetime(hourly.TimeEnd(), unit = "s", utc = True),
        freq = pd.Timedelta(seconds = hourly.Interval()),
        inclusive = "left"
    )}

    hourly_data["temperature_2m"] = hourly_temperature_2m
    hourly_data["rain"] = hourly_rain
    hourly_data["showers"] = hourly_showers
    hourly_data["wind_speed_10m"] = hourly_wind_speed_10m

    return pd.DataFrame(data = hourly_data)

'''
Should I bike to work today? (Yes/No)?

Things to consider ordered from least to most important when deciding to ride my bike to work or not:
- If it will be raining while I am biking to OR from work.
- If the ground is wet while I am biking to or from work because I don't have mud guards and will arrive with a wet back
- If it is insanly windy
- If it is really hot or really cold

To start with, I will only consider the first thing on the list: 
- If it will be raining while I am biking to OR from work.
'''

'''
    Returns the maximum rate of rainfall in mm/hr between two times.
    Provide an hourly weather dataframe that includes a "date" column and a "rain" column.
    Provide a start time and an end time.
'''
def get_cummulative_commute_rainfall(df, start_datetime, end_datetime):
    date_and_rain_df = df[['date', 'rain']].copy()

    # Convert the date/time values into proper datetime value types
    date_and_rain_df['date'] = pd.to_datetime(date_and_rain_df['date']).dt.tz_localize(None)

    # Filter for rows with the passed date
    today_rows_df = date_and_rain_df[
            (date_and_rain_df["date"].dt.date >= start_datetime.date()) &
            (date_and_rain_df["date"].dt.date <= end_datetime.date())
    ]

    # Filter for today's commute rows
    commute_rows = today_rows_df[
                        (today_rows_df["date"].dt.hour >= start_datetime.hour) & 
                        (today_rows_df["date"].dt.hour <= end_datetime.hour)
    ]

    print(commute_rows)

    # get the maximum rainfall in mm/hr durning any of the filtered rows
    total_rain = commute_rows['rain'].max()

    return total_rain

def main():
    te_anau_latitude        = -45.4167
    te_anau_longitude       = 167.7167
    
    christchurch_latitude   = -43.5333
    christchurch_longitude  = 172.6333

    # Get the live hourly weather data for christchurch for the next 7 days
    # live_weather_df = get_7_day_hourly_weather(christchurch_latitude, christchurch_longitude)

    # live_weather_df.to_csv('data/chirsthurch_weater_data_16_10_2025.csv')

    # Get the weather date from the csv file
    test_weather_df = pd.read_csv('data/chirsthurch_weather_data_16_10_2025.csv')

    weather_df = test_weather_df
    # weather_df = live_weather_df

    # Get the time/date of this instant
    today = datetime.now() + timedelta(days=0)

    morning_commute_time_start  = datetime.combine(today, time(7, 0))
    morning_commute_time_end    = datetime.combine(today, time(8, 30))
    afternoo_commute_time_start = datetime.combine(today, time(16, 00))
    afternoo_commute_time_end   = datetime.combine(today, time(17, 30))

    # get the morning peak hourly rainfall
    morning_peak_rain_fallrate = get_cummulative_commute_rainfall(
                        weather_df, morning_commute_time_start, morning_commute_time_end
    )

    # get the afternoon peak hourly rainfall
    afternoon_peak_rain_fallrate = get_cummulative_commute_rainfall(
                        weather_df, afternoo_commute_time_start, afternoo_commute_time_end
    )

    overall_commute_max_rainfall_rate = max(morning_peak_rain_fallrate, afternoon_peak_rain_fallrate)

    print(f"\nMaximum hourly rainfall during commute will be: {overall_commute_max_rainfall_rate:.2f} mm/hr\n")

    if overall_commute_max_rainfall_rate >= 0.5:
        print("❌ You should NOT bike to work today!\n")
    else:
        print("✅ Today is a good day to bike to work!\n")

main()