"""Weather and IP-based location."""

import datetime as dt
import os
from dataclasses import dataclass
from typing import Optional

import requests


@dataclass
class Weather:
    city: str
    temp: int
    description: str
    humidity: int
    sunrise: int
    sunset: int
    icon: str


class WeatherService:
    URL = "https://api.openweathermap.org/data/2.5/weather"

    @property
    def api_key(self) -> str:
        return (os.getenv("OPEN_WEATHER_MAP_KEY") or "").strip()

    def get_location(self) -> Optional[str]:
        try:
            response = requests.get("https://ipinfo.io/json", timeout=10)
            response.raise_for_status()
            return response.json().get("city")
        except (requests.RequestException, ValueError) as e:
            print(f"Error getting location: {e}")
            return None

    def get_weather(self, city: str) -> Optional[Weather]:
        if not self.api_key:
            print("OPEN_WEATHER_MAP_KEY is not set.")
            return None
        try:
            response = requests.get(
                self.URL, params={"q": city, "appid": self.api_key, "units": "metric"}, timeout=10)
            response.raise_for_status()
            data = response.json()
            return Weather(
                city=data.get("name") or city.title(),
                temp=round(data["main"]["temp"]),
                description=data["weather"][0]["description"],
                humidity=data["main"]["humidity"],
                sunrise=data["sys"]["sunrise"],
                sunset=data["sys"]["sunset"],
                icon=data["weather"][0]["icon"],
            )
        except (requests.RequestException, KeyError, IndexError, ValueError) as e:
            # Don't print the exception text: request URLs contain the API key.
            print(f"Error fetching weather for {city!r}: {type(e).__name__}")
            return None

    @staticmethod
    def describe(w: Weather, query: str, now: Optional[dt.datetime] = None) -> str:
        now = now or dt.datetime.now()
        words = set(query.replace("?", " ").split())
        if "sunrise" in words or "sunset" in words:
            name = "sunrise" if "sunrise" in words else "sunset"
            moment = dt.datetime.fromtimestamp(getattr(w, name))
            verb = "was" if moment < now else "will be"
            return f"In {w.city}, the {name} {verb} at {moment:%I:%M %p}."
        if "hot" in words:
            answer = ("No, it is not hot" if w.temp < 25 else "Yes, it is hot" if w.temp <= 30
                      else "Yes, it is very hot" if w.temp <= 35 else "Yes, it is extremely hot")
            return f"{answer}. Temperature at {w.city} is {w.temp}°C."
        if "cold" in words:
            answer = ("No, it is not cold" if w.temp > 25 else "It is a bit chilly" if w.temp >= 20
                      else "Yes, it is cold" if w.temp >= 10 else "Yes, it is very cold")
            return f"{answer}. Temperature at {w.city} is {w.temp}°C."
        if "humid" in words:
            answer = ("No, it is dry" if w.humidity < 50 else "Yes, it is a bit humid"
                      if w.humidity <= 60 else "Yes, it is quite humid"
                      if w.humidity <= 70 else "Yes, it is very humid")
            return f"{answer}. Humidity level at {w.city} is {w.humidity}%."
        for kind, matches in (("rain", ("rain", "drizzle", "thunderstorm")), ("snow", ("snow", "sleet"))):
            if words & {kind, f"{kind}ing"}:
                wet = any(m in w.description for m in matches)
                return f"{'Yes' if wet else 'No'}, it is {w.description} in {w.city}."
        if "humidity" in words:
            return f"The humidity level in {w.city} is {w.humidity}%."
        if "temperature" in words:
            return f"It is {w.temp}°C in {w.city}."
        return f"Currently in {w.city}, it's {w.description}, {w.temp}°C, with {w.humidity}% humidity."
