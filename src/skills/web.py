"""Search, music, translation, social media statistics."""

import asyncio
import inspect
import os
import re
import webbrowser
from urllib.parse import quote, quote_plus

import requests

from ..core.text import strip_words
from .base import Command, Skill


class SearchSkill(Skill):
    """'search X on youtube/google' and 'play X on youtube'."""

    needs_internet = True

    def matches(self, c: Command) -> bool:
        return (c.has("youtube") and c.has("search", "play")) or (c.has("google") and c.has("search"))

    @staticmethod
    def extract_terms(text: str, site: str, verb: str) -> str:
        text = re.sub(rf"\b(on|in) {site}\b|\b{site}( for)?\b", " ", text)
        text = re.sub(r"\b(jarvis|can you|could you|please)\b", " ", text)
        text = re.sub(rf"\b{verb}\b( for)?", " ", text, count=1)
        if verb == "play":
            text = re.sub(r"^\s*video\b", " ", text)
        return " ".join(text.split())

    def handle(self, c: Command) -> str:
        site = "youtube" if c.has("youtube") else "google"
        verb = "play" if c.has("play") else "search"
        terms = self.extract_terms(c.text, site, verb) or self.ask(f"What should I {verb}?")
        if not terms:
            return "Cancelled."
        self.sound("success")
        if verb == "play":
            try:
                import pywhatkit

                pywhatkit.playonyt(terms)
                return f"Playing {terms} on YouTube."
            except Exception as e:
                print(f"playonyt failed: {e}")
        url = ("https://www.youtube.com/results?search_query=" if site == "youtube"
               else "https://www.google.com/search?q=")
        webbrowser.open(url + quote_plus(terms))
        return f"{self.settings.salutation}, this is what I found for {terms}."


class SpotifySkill(Skill):
    needs_internet = True

    def matches(self, c: Command) -> bool:
        return c.has("play") and c.has("spotify")

    def handle(self, c: Command) -> str:
        terms = strip_words(c.text, "jarvis", "on spotify", "spotify", "play", "can you",
                            "could you", "some", "songs", "song")
        terms = terms or self.ask("Which song or playlist?")
        if not terms:
            return "Cancelled."
        client_id = os.getenv("SPOTIPY_CLIENT_ID", "").strip()
        secret = os.getenv("SPOTIPY_CLIENT_SECRET", "").strip()
        if client_id and secret:
            try:
                return self._play(terms, client_id, secret)
            except Exception as e:
                print(f"Spotify error: {e}")
        webbrowser.open("https://open.spotify.com/search/" + quote(terms))
        return f"Opening Spotify search for {terms}."

    def _play(self, terms: str, client_id: str, secret: str) -> str:
        import spotipy
        from spotipy.oauth2 import SpotifyClientCredentials

        client = spotipy.Spotify(auth_manager=SpotifyClientCredentials(client_id, secret))
        kind = "playlist" if "playlist" in terms else "album" if "album" in terms else "track"
        query = strip_words(terms, "playlist", "album") or terms
        items = [i for i in client.search(q=query, type=kind, limit=5)[f"{kind}s"]["items"] if i]
        if not items:
            return f"I couldn't find that {kind} on Spotify."
        webbrowser.open(items[0]["uri"])
        return f"Playing {items[0]['name']} on Spotify."


class TranslateSkill(Skill):
    needs_internet = True

    def matches(self, c: Command) -> bool:
        return c.has("translate")

    @staticmethod
    def parse(text: str):
        match = re.search(r"\btranslate\b(.*?)\b(?:to|into|in)\s+([a-z]+)$", text)
        if not match:
            return None
        phrase = re.sub(r"\bfrom [a-z]+\s*$", "", match[1].strip()).strip()
        if phrase in ("this", "it", "something"):
            phrase = ""
        return phrase, match[2]

    @staticmethod
    def parse_pair(text: str):
        """'translate hindi to english' -> ('hindi', 'english'), else None."""
        match = re.search(r"\btranslate(?: from)? ([a-z]+) (?:to|into) ([a-z]+)$", text)
        return (match[1], match[2]) if match else None

    def handle(self, c: Command) -> str:
        parsed = self.parse(c.text)
        if not parsed:
            return "Please say: translate <text> to <language>."
        phrase, language = parsed
        try:
            from googletrans import LANGUAGES, Translator

            source = ""
            pair = self.parse_pair(c.text)
            if pair:
                source = next((k for k, v in LANGUAGES.items() if pair[0] in (k, v.lower())), "")
                if source:  # "hindi" names the language; it is not the text
                    phrase = ""
            phrase = phrase or self.ask("What should I translate?", language=source)
            if not phrase:
                return "Cancelled."
            code = next((k for k, v in LANGUAGES.items() if language in (k, v.lower())), None)
            if not code:
                return f"I don't know the language {language}."
            result = Translator().translate(phrase, dest=code)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
        except Exception as e:
            print(f"Translate error: {e}")
            return "Sorry, I couldn't translate that right now."
        self.say("It means")
        self.assistant.say(result.text, voice_language=LANGUAGES[code])
        return ""


class FollowersSkill(Skill):
    needs_internet = True

    def matches(self, c: Command) -> bool:
        return c.has("followers", "follower", "subscribers", "subscriber", "subs") \
            and c.has("youtube", "instagram", "twitter")

    def handle(self, c: Command) -> str:
        platform = next(p for p in ("youtube", "instagram", "twitter") if p in c.words)
        handle = self.settings.get_social_handle(platform)
        if not handle:
            self.sound("error")
            return "Please fill the social media fields in the Settings window first."
        try:
            if platform == "youtube":
                return self._youtube(handle)
            if platform == "instagram":
                return self._instagram(handle)
        except Exception as e:
            # The URL may contain the API key, so only log the error type.
            print(f"{platform} lookup failed: {type(e).__name__}")
            return f"Sorry, I couldn't fetch your {platform} statistics."
        webbrowser.open("https://twitter.com/" + quote(handle))
        return "I can't read Twitter follower counts, so I opened your profile."

    def _youtube(self, channel: str) -> str:
        key = os.getenv("YOUTUBE_API_KEY", "").strip()
        if not key:
            return "YouTube statistics need YOUTUBE_API_KEY in your .env file."
        data = requests.get("https://www.googleapis.com/youtube/v3/channels",
                            params={"part": "statistics", "id": channel, "key": key}, timeout=10).json()
        stats = data["items"][0]["statistics"]
        if stats.get("hiddenSubscriberCount"):
            return "Your subscribers are hidden."
        return f"You have {stats['subscriberCount']} subscribers and {stats['viewCount']} total views."

    def _instagram(self, handle: str) -> str:
        from bs4 import BeautifulSoup

        page = requests.get(f"https://www.instagram.com/{quote(handle)}",
                            headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        meta = BeautifulSoup(page.text, "html.parser").find("meta", attrs={"name": "description"})
        first, second = meta["content"].split(",")[:2]
        return f"You have {first.strip()} and {second.split('-')[0].strip()}."
