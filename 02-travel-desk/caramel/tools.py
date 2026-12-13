# File 2 of 10: the tools the agents may call: real weather, and our hotel list.
import json  # reads the hotel list file
from datetime import date, timedelta  # works out the day we leave
from pathlib import Path  # finds files on Mac, Linux and Windows
import httpx  # calls web services
from langchain.tools import tool  # turns a function into a tool a model can call

HOTELS = json.loads((Path(__file__).parent.parent / "data/hotels.json").read_text())  # read once
PLACES = "https://geocoding-api.open-meteo.com/v1/search"  # city name -> place on the map
FORECAST = "https://api.open-meteo.com/v1/forecast"  # place -> daily forecast (free, no key)
SKY = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "fog"}  # in words


def sky(code: int) -> str:  # turns a weather code into words
    return SKY.get(code) or ("snow" if 71 <= code <= 86 else "rain or showers")  # the rest is wet


@tool  # the weather agent may call this
def get_weather(city: str, check_in: str, nights: int) -> str:  # its name and inputs
    """Daily weather forecast for a city, from check_in (YYYY-MM-DD) for some nights."""
    try:  # the internet can fail, so we are ready for it
        found = httpx.get(PLACES, params={"name": city, "count": 1}, timeout=10).json()  # look up
        if not found.get("results"):  # the map service does not know this name
            return f"I could not find a city called {city}."  # an honest answer
        spot = found["results"][0]  # the best match
        leave = date.fromisoformat(check_in) + timedelta(days=nights)  # the day we leave
        ask = {"latitude": spot["latitude"], "longitude": spot["longitude"],  # where
               "start_date": check_in, "end_date": leave.isoformat(), "timezone": "auto",  # when
               "daily": "weather_code,temperature_2m_max,precipitation_probability_max"}  # what
        reply = httpx.get(FORECAST, params=ask, timeout=10)  # ask for the forecast
        if reply.status_code != 200:  # for example, dates more than 16 days ahead
            return f"No forecast for {city} on those dates yet."  # say so, calmly
        d = reply.json()["daily"]  # one list per measurement, one entry per day
        rows = [r for r in zip(d["time"], d["weather_code"], d["temperature_2m_max"],  # the days
                               d["precipitation_probability_max"]) if r[1] is not None]  # with data
        if not rows:  # the last days of the range can still be empty
            return f"No forecast for {city} on those dates yet."  # say so, calmly
        return "\n".join(f"{day}: {sky(code)}, {high} C, rain chance {rain}%"  # one line a day
                         for day, code, high, rain in rows)  # for every day of the trip
    except (httpx.HTTPError, ValueError) as error:  # offline, or a date that makes no sense
        return f"Weather is not available right now ({type(error).__name__})."  # no crash


@tool(response_format="content_and_artifact")  # text for the model, exact data for our code
def find_hotels(city: str, max_price: int, likes: str = "") -> tuple[str, list]:  # inputs
    """Hotels in a city that cost at most max_price euros a night, best match first."""
    wishes = likes.lower().replace(",", " ").split()  # "quiet, breakfast" -> two words
    fits = [h for h in HOTELS  # every hotel in the list...
            if h["city"].lower() == city.lower() and h["price_eur"] <= max_price]  # ...that fits
    fits.sort(key=lambda h: (-sum(w in h["tags"] for w in wishes), -h["rating"]))  # best first
    if not fits:  # nothing in the list matches
        return f"No hotel in {city} at or under {max_price} euros a night.", []  # say so
    lines = [f"{h['name']}: {h['price_eur']} euros a night, rating {h['rating']}, "  # name, price
             f"{', '.join(h['tags'])}" for h in fits[:3]]  # ...and its tags, for the top three
    return "\n".join(lines), fits[:3]  # the model reads the lines; our code keeps the real data
