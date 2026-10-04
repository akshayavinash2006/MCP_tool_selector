"""weather-currency: weather, air quality, sunrise/sunset and currency conversion.

Values are deterministic functions of (city, date) and a fixed rate table so that
evaluation runs are reproducible and need no network or API keys.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from servers.state import parse_date, today

mcp = FastMCP("weather-currency")

CITY_ALIASES = {"bangalore": "bengaluru", "bombay": "mumbai", "madras": "chennai", "calcutta": "kolkata", "nyc": "new york"}
# base temperature (C), rain tendency 0..1, latitude-ish sunrise offset in minutes
CLIMATE = {
    "bengaluru": (24, 0.55, 0), "mumbai": (29, 0.6, 15), "delhi": (31, 0.2, 5), "chennai": (31, 0.4, -10),
    "kolkata": (30, 0.5, -35), "hyderabad": (28, 0.35, -2), "pune": (26, 0.45, 12), "mysuru": (25, 0.5, 2),
    "london": (14, 0.55, 60), "new york": (18, 0.35, 40), "singapore": (29, 0.6, 20), "dubai": (36, 0.02, -20),
    "tokyo": (22, 0.4, -60), "sydney": (17, 0.3, -30),
}
CONDITIONS = ["clear", "partly cloudy", "cloudy", "light rain", "thunderstorms"]

# Units of currency per 1 USD (fixed snapshot for reproducibility).
RATES = {"USD": 1.0, "INR": 83.5, "EUR": 0.92, "GBP": 0.79, "JPY": 148.2, "AED": 3.67, "SGD": 1.35, "AUD": 1.52, "CAD": 1.36, "CNY": 7.24}


def _city(name: str) -> str:
    c = name.strip().lower()
    return CITY_ALIASES.get(c, c)


def _rng(*parts: Any) -> float:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def _weather(city: str, date: dt.date) -> dict[str, Any]:
    base, rain, _ = CLIMATE.get(city, (25, 0.4, 0))
    r = _rng(city, date.isoformat())
    idx = min(int((r * 0.6 + rain * 0.6) * len(CONDITIONS)), len(CONDITIONS) - 1)
    return {
        "date": date.isoformat(),
        "condition": CONDITIONS[idx],
        "temp_max_c": round(base + 4 + r * 3, 1),
        "temp_min_c": round(base - 5 + r * 2, 1),
        "chance_of_rain_pct": int(min(95, rain * 70 + r * 30)),
        "humidity_pct": int(40 + rain * 40 + r * 10),
    }


@mcp.tool()
def get_current_weather(city: Annotated[str, Field(description="City name, e.g. Bengaluru")]) -> dict[str, Any]:
    """Returns the current weather conditions (temperature, humidity, sky) for a city."""
    c = _city(city)
    w = _weather(c, today())
    return {"city": c.title(), "temperature_c": round((w["temp_max_c"] + w["temp_min_c"]) / 2, 1),
            "condition": w["condition"], "humidity_pct": w["humidity_pct"]}


@mcp.tool()
def get_weather_forecast(
    city: Annotated[str, Field(description="City name")],
    days: Annotated[int, Field(description="Number of days to forecast (1-7), starting tomorrow", ge=1, le=7)] = 3,
) -> dict[str, Any]:
    """Returns a daily weather forecast for the coming days for a city."""
    c = _city(city)
    return {"city": c.title(), "forecast": [_weather(c, today() + dt.timedelta(days=i)) for i in range(1, int(days) + 1)]}


@mcp.tool()
def get_air_quality(city: Annotated[str, Field(description="City name")]) -> dict[str, Any]:
    """Returns the current air quality index (AQI) and main pollutant for a city."""
    c = _city(city)
    aqi = int(30 + _rng(c, "aqi", today()) * (220 if c == "delhi" else 120))
    band = "good" if aqi <= 50 else "moderate" if aqi <= 100 else "unhealthy for sensitive groups" if aqi <= 150 else "unhealthy"
    return {"city": c.title(), "aqi": aqi, "category": band, "main_pollutant": "PM2.5"}


@mcp.tool()
def get_sunrise_sunset(
    city: Annotated[str, Field(description="City name")],
    date: Annotated[str | None, Field(description="ISO date or 'today'/'tomorrow'; defaults to today")] = None,
) -> dict[str, Any]:
    """Returns sunrise and sunset times for a city on a date."""
    c = _city(city)
    d = parse_date(date) or today().isoformat()
    off = CLIMATE.get(c, (0, 0, 0))[2]
    rise = dt.datetime(2000, 1, 1, 6, 10) + dt.timedelta(minutes=off)
    sset = dt.datetime(2000, 1, 1, 18, 15) + dt.timedelta(minutes=off)
    return {"city": c.title(), "date": d, "sunrise": rise.strftime("%H:%M"), "sunset": sset.strftime("%H:%M")}


@mcp.tool()
def convert_currency(
    amount: Annotated[float, Field(description="Amount of money to convert")],
    from_currency: Annotated[str, Field(description="ISO code of the source currency, e.g. USD")],
    to_currency: Annotated[str, Field(description="ISO code of the target currency, e.g. INR")],
) -> dict[str, Any]:
    """Converts an amount of money from one currency to another at the current rate."""
    f, t = from_currency.strip().upper(), to_currency.strip().upper()
    for code in (f, t):
        if code not in RATES:
            raise ValueError(f"unsupported currency {code}; supported: {sorted(RATES)}")
    rate = RATES[t] / RATES[f]
    return {"amount": amount, "from": f, "to": t, "rate": round(rate, 6), "converted": round(float(amount) * rate, 2)}


@mcp.tool()
def get_exchange_rate(
    base: Annotated[str, Field(description="ISO code of the base currency")],
    target: Annotated[str, Field(description="ISO code of the quote currency")],
) -> dict[str, Any]:
    """Returns the current exchange rate between two currencies (1 unit of base in target)."""
    b, t = base.strip().upper(), target.strip().upper()
    for code in (b, t):
        if code not in RATES:
            raise ValueError(f"unsupported currency {code}")
    return {"base": b, "target": t, "rate": round(RATES[t] / RATES[b], 6), "as_of": today().isoformat()}


if __name__ == "__main__":
    mcp.run()
