"""Weather, location, distance, IP address, internet speed."""

import re
import webbrowser
from urllib.parse import quote

import requests

from .base import Command, Skill


class WeatherSkill(Skill):
    needs_internet = True
    TOPICS = ("weather", "temperature", "humidity", "sunrise", "sunset")
    CONDITIONS = ("hot", "cold", "rain", "raining", "snow", "snowing", "humid")
    NOT_A_CITY = {"the", "morning", "evening", "afternoon", "night", "today", "tonight",
                  "tomorrow", "now", "right", "moment", "my", "city", "here", "celsius"}

    def matches(self, c: Command) -> bool:
        return c.has(*self.TOPICS) or (c.has(*self.CONDITIONS) and bool(c.search(r"\bis it\b|\bwill it\b")))

    def extract_city(self, text: str) -> str:
        match = re.search(r"\b(?:in|at|of|for)\s+([a-z .'-]+)$", text)
        if not match:
            return ""
        words = [w for w in match[1].split() if w not in self.NOT_A_CITY]
        return " ".join(words)

    def handle(self, c: Command) -> str:
        if c.has("forecast", "open"):
            webbrowser.open("https://www.google.com/search?q=" + quote(c.text.replace("open", "").strip()))
            return "Here is the weather forecast."
        service = self.assistant.weather_service
        if not service.api_key:
            return "Weather needs OPEN_WEATHER_MAP_KEY in your .env file."
        city = self.extract_city(c.text) or service.get_location()
        if not city:
            return "Sorry, I couldn't determine your location."
        weather = service.get_weather(city)
        if not weather:
            return f"Sorry, I couldn't retrieve the weather for {city}."
        return service.describe(weather, c.text)


class NetworkInfoSkill(Skill):
    def matches(self, c: Command) -> bool:
        return bool(c.search(r"\bip address\b|\bwhere (am i|we are|are we)\b"))

    def handle(self, c: Command) -> str:
        if "ip address" in c.text:
            try:
                response = requests.get("https://api.ipify.org?format=json", timeout=8)
                return f"Your IP address is {response.json()['ip']}."
            except (requests.RequestException, KeyError, ValueError):
                return "Sorry, I couldn't get your IP address."
        city = self.assistant.weather_service.get_location()
        if not city:
            return "I am not able to find where we are."
        return f"{self.settings.salutation}, we are currently in {city}."


class DistanceSkill(Skill):
    needs_internet = True

    def matches(self, c: Command) -> bool:
        return "how far" in c.text

    @staticmethod
    def parse_places(text: str):
        """Return (destination, origin); origin 'here' means current location."""
        rest = text.split("how far", 1)[1].strip()
        rest = re.sub(r"^(is it to|is it|is|are we from|to)\s+", "", rest)
        if " from " in f" {rest}":
            destination, origin = f" {rest}".split(" from ", 1)
        else:
            destination, origin = rest, "here"
        destination = re.sub(r"^(to)\s+", "", destination.strip())
        destination = re.sub(r"\s+(away)$", "", destination)
        origin = re.sub(r"\s+(away)$", "", origin.strip())
        if destination in ("", "it", "here"):
            destination, origin = origin, "here"
        return destination, origin

    def handle(self, c: Command) -> str:
        destination, origin = self.parse_places(c.text)
        if destination in ("", "here"):
            return "Please tell me what place you want the distance to."
        try:
            import geocoder
            from geopy.distance import great_circle
            from geopy.geocoders import Nominatim

            locator = Nominatim(user_agent="jarvis-assistant")

            def coordinates(place):
                if place == "here":
                    return tuple(geocoder.ip("me").latlng or ()) or None
                found = locator.geocode(place, timeout=10)
                return (found.latitude, found.longitude) if found else None

            end, start = coordinates(destination), coordinates(origin)
            if not end:
                return f"Sorry, I couldn't find {destination}."
            if not start:
                return f"Sorry, I couldn't find {origin}."
            km = great_circle(start, end).km
        except Exception as e:
            print(f"Distance error: {e}")
            return "Sorry, I couldn't calculate that distance right now."
        webbrowser.open("https://www.google.com/maps/place/" + quote(destination))
        return f"{destination.title()} is about {km:.1f} kilometres away from {origin}."


class SpeedTestSkill(Skill):
    needs_internet = True

    def matches(self, c: Command) -> bool:
        return bool(c.search(r"\b(internet|wi-?fi|network) speed\b|\bspeed test\b"))

    def handle(self, c: Command) -> str:
        self.say(f"Wait, let me check {self.settings.salutation}")
        try:
            import speedtest

            test = speedtest.Speedtest()
            test.get_best_server()
            down, up = test.download() / 1e6, test.upload() / 1e6
        except Exception as e:
            print(f"Speedtest error: {e}")
            return "Sorry, I couldn't run the internet speed test."
        return f"Download speed is {down:.1f} Mbps and upload speed is {up:.1f} Mbps."
