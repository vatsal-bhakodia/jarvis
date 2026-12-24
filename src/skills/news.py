"""Headlines from NewsAPI, shown in the news window and read aloud."""

import os
from typing import Dict, Optional, Tuple

import requests

from ..core.text import strip_words
from .base import Command, Skill

CATEGORIES = ("business", "entertainment", "general", "health", "science", "sports", "technology")


class NewsSkill(Skill):
    needs_internet = True

    def matches(self, c: Command) -> bool:
        return c.has("news", "headlines")

    @staticmethod
    def build_request(c: Command, country: str) -> Tuple[str, Dict[str, str], int, str]:
        base = "https://newsapi.org/v2/"
        category = next((x for x in CATEGORIES if x in c.words), None)
        if category:
            return (base + "top-headlines", {"country": country, "category": category}, 10,
                    f"The news about {category} is")
        if c.has("about", "of", "on"):
            topic = strip_words(c.text, "jarvis", "search", "tell me", "show me", "read", "the",
                                "latest", "news", "headlines", "for", "about", "of", "on")
            if topic:
                return base + "everything", {"q": topic}, 5, f"The news about {topic} is"
        return base + "top-headlines", {"country": country}, 10, "Today's top news headlines are"

    def handle(self, c: Command) -> str:
        key = os.getenv("NEWS_API_KEY", "").strip()
        if not key:
            return "News needs NEWS_API_KEY in your .env file."
        self.say("Collecting news")
        try:
            country = requests.get("https://ipinfo.io/json", timeout=10).json().get("country", "in").lower()
        except (requests.RequestException, ValueError):
            country = "in"
        url, params, limit, intro = self.build_request(c, country)
        try:
            data = requests.get(url, params=params, headers={"X-Api-Key": key}, timeout=15).json()
        except (requests.RequestException, ValueError) as e:
            print(f"News error: {type(e).__name__}")
            return "Sorry, I couldn't get the news."
        articles = [a for a in data.get("articles", []) if a.get("title")][:limit]
        if not articles:
            return "I couldn't find any news for that."
        self.ui.show_news([(a["title"], self._image(a.get("urlToImage"))) for a in articles])
        self.say(intro)
        cancel = self.assistant.interrupted
        for index, article in enumerate(articles):
            if cancel.is_set():
                break
            self.ui.show_headline(index)
            self.say(article["title"])
        self.ui.close_news()
        return ""

    @staticmethod
    def _image(url: Optional[str]) -> Optional[bytes]:
        if not url:
            return None
        try:
            response = requests.get(url, timeout=5)
            return response.content if response.ok else None
        except requests.RequestException:
            return None
