from dotenv import load_dotenv
import os
import requests
from datetime import datetime, timedelta

# Load environment variables
load_dotenv()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

def get_weather_forecast(city: str, days: int = 5) -> dict:
    """
    Get current weather + forecast (up to 5 days) for a city using OpenWeather.
    Returns a dictionary with current weather and next forecasts.
    """
    if not OPENWEATHER_API_KEY:
        return {"error": "OPENWEATHER_API_KEY is missing in .env"}

    # 1) Current weather
    current_url = "https://api.openweathermap.org/data/2.5/weather"
    current_params = {
        "q": city,
        "appid": OPENWEATHER_API_KEY,
        "units": "metric",
    }
    current_res = requests.get(current_url, params=current_params, timeout=20)
    if current_res.status_code != 200:
        return {"error": f"Current weather failed: {current_res.text}"}
    current_data = current_res.json()

    # 2) Forecast (3-hourly for 5 days)
    forecast_url = "https://api.openweathermap.org/data/2.5/forecast"
    forecast_params = {
        "q": city,
        "appid": OPENWEATHER_API_KEY,
        "units": "metric",
    }
    forecast_res = requests.get(forecast_url, params=forecast_params, timeout=20)
    if forecast_res.status_code != 200:
        return {"error": f"Forecast failed: {forecast_res.text}"}
    forecast_data = forecast_res.json()

    # Reduce forecast to one entry per day (around midday)
    daily = {}
    for item in forecast_data.get("list", []):
        dt_txt = item.get("dt_txt")  # e.g., "2026-02-14 12:00:00"
        if not dt_txt:
            continue
        date_part, time_part = dt_txt.split(" ")
        if time_part.startswith("12"):  # pick 12:00
            daily[date_part] = {
                "temp_c": item["main"]["temp"],
                "feels_like_c": item["main"]["feels_like"],
                "description": item["weather"][0]["description"],
            }

    # Keep only requested days
    daily_items = list(daily.items())[:days]
    forecast_out = [{"date": d, **v} for d, v in daily_items]

    return {
        "city": city,
        "current": {
            "temp_c": current_data["main"]["temp"],
            "feels_like_c": current_data["main"]["feels_like"],
            "humidity": current_data["main"]["humidity"],
            "description": current_data["weather"][0]["description"],
        },
        "forecast": forecast_out,
    }
def get_city_summary(city: str, sentences: int = 3) -> dict:
    """
    Get a short cultural/historic summary of a city using Wikipedia REST API.
    Returns a dictionary with title + extract.
    """
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{city}"

    headers = {
        "User-Agent": "mcp-trip-planner-lab/1.0 (educational project)"
    }

    res = requests.get(url, headers=headers, timeout=20)

    if res.status_code != 200:
        return {"error": f"Wikipedia lookup failed: {res.text}"}

    data = res.json()
    extract = data.get("extract", "")

    # Trim to limited number of sentences
    parts = extract.split(". ")
    short = ". ".join(parts[:sentences]).strip()

    if short and not short.endswith("."):
        short += "."

    return {
        "title": data.get("title", city),
        "summary": short
    }

def get_flight_options_link(from_city: str, to_city: str, depart_date: str, return_date: str) -> dict:
    """
    Returns a Skyscanner link for flight search.
    Dates must be YYYY-MM-DD.
    """
    base = "https://www.skyscanner.com/transport/flights"
    from_code = from_city.strip().lower().replace(" ", "-")
    to_code = to_city.strip().lower().replace(" ", "-")

    # Skyscanner uses a country-site domain; .com works for most lab use.
    # This URL pattern is a best-effort search link (works as a clickable option).
    url = f"{base}/{from_code}/{to_code}/{depart_date}/{return_date}/"
    return {"provider": "Skyscanner", "url": url}


def get_hotel_options_link(city: str, checkin_date: str, checkout_date: str) -> dict:
    """
    Returns a Booking.com link for hotel search.
    Dates must be YYYY-MM-DD.
    """
    base = "https://www.booking.com/searchresults.html"
    params = {
        "ss": city,
        "checkin": checkin_date,
        "checkout": checkout_date,
    }

    # Build a URL with query parameters
    query = "&".join([f"{k}={requests.utils.quote(str(v))}" for k, v in params.items()])
    url = f"{base}?{query}"
    return {"provider": "Booking.com", "url": url}

