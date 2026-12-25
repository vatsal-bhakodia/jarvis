import datetime as dt

import pytest

from src.ai import AIManager, ChatProvider
from src.assistant import JarvisAssistant
from src.config.database import DatabaseConfig
from src.config.settings import Settings
from src.core.addressing import AddressFilter
from src.core.reminder_manager import ReminderManager
from src.core.time_parser import parse_alarm, parse_reminder
from src.memory import MemoryStore
from src.skills.base import Command
from src.skills.documents import parse_page_range
from src.skills.information import DistanceSkill
from src.skills.system import VolumeSkill
from src.skills.web import SearchSkill, TranslateSkill
from src.skills.whatsapp import find_contact, phone_number

NOW = dt.datetime(2026, 12, 24, 10, 0)  # a Thursday


def at(*args):
    return dt.datetime(*args)


@pytest.mark.parametrize("query, task, when, interval", [
    ("remind me to call mom at 5 pm", "call mom", at(2026, 12, 24, 17), "None"),
    ("remind me at 5 p.m. to call mom", "call mom", at(2026, 12, 24, 17), "None"),
    ("remind me in five minutes to drink water", "drink water", at(2026, 12, 24, 10, 5), "None"),
    ("remind me to stretch after 2 hours", "stretch", at(2026, 12, 24, 12), "None"),
    ("remind me to pay my rent on 5th january", "pay your rent", at(2027, 1, 5, 7), "None"),
    ("remind me to go to the gym tomorrow at 6:30 am", "go to the gym", at(2026, 12, 25, 6, 30), "None"),
    ("remind me to submit the report day after tomorrow", "submit the report", at(2026, 12, 26, 7), "None"),
    ("remind me to take a break every day at 3 pm", "take a break", at(2026, 12, 24, 15), "1 day"),
    ("remind me to water plants every monday at 9", "water plants", at(2026, 12, 28, 9), "monday"),
    ("set a reminder to sleep tonight", "sleep", at(2026, 12, 24, 20), "None"),
    ("remind me to read at 8", "read", at(2026, 12, 24, 20), "None"),
    ("remind me to meet sam on friday at 14:15", "meet sam", at(2026, 12, 25, 14, 15), "None"),
    ("remind me at 9 am to jog", "jog", at(2026, 12, 25, 9), "None"),
])
def test_reminder_parsing(query, task, when, interval):
    spec = parse_reminder(query, NOW)
    assert (spec.task, spec.when, spec.interval) == (task, when, interval)


@pytest.mark.parametrize("query", [
    "remind me to x on 31st february", "remind me to x at 25:00", "remind me to x today at 9 am",
])
def test_reminder_rejects_impossible(query):
    with pytest.raises(ValueError):
        parse_reminder(query, NOW)


def test_reminder_without_task():
    assert parse_reminder("remind me at 5 pm", NOW) is None


@pytest.mark.parametrize("query, when", [
    ("set alarm for 7 30 am", at(2026, 12, 25, 7, 30)),
    ("set alarm for 730 pm", at(2026, 12, 24, 19, 30)),
    ("set an alarm at 11", at(2026, 12, 24, 11)),
    ("set alarm in 10 minutes", at(2026, 12, 24, 10, 10)),
])
def test_alarm_parsing(query, when):
    assert parse_alarm(query, NOW) == when


@pytest.fixture
def db(tmp_path):
    return DatabaseConfig(str(tmp_path / "test.db"))


def test_due_reminder_fires_once(db):
    said = []
    manager = ReminderManager(db, said.append)
    db.insert_reminder("a", "2026-12-24", "10:00 AM", "None")
    db.insert_reminder("b", "2026-12-20", "09:00 AM", "1 day")
    manager.check(NOW)
    manager.check(NOW)
    assert len(said) == 2
    assert db.get_reminders() == [("b", "2026-12-25", "09:00 AM", "1 day")]


def test_parsers():
    assert VolumeSkill.parse("set volume to fifty") == ("set", 50)
    assert VolumeSkill.parse("unmute") == ("unmute", None)
    assert DistanceSkill.parse_places("how far is new delhi from mumbai") == ("new delhi", "mumbai")
    assert DistanceSkill.parse_places("how far is goa from here") == ("goa", "here")
    assert SearchSkill.extract_terms("search for red pandas on youtube", "youtube", "search") == "red pandas"
    assert TranslateSkill.parse("translate i want to eat into hindi") == ("i want to eat", "hindi")
    assert parse_page_range("pages two to five", 10) == (2, 5)
    assert parse_page_range("page 12", 10) is None
    assert find_contact("message ann marie now", [("ann", "1"), ("ann marie", "2")]) == ("ann marie", "2")


class Quiet:
    is_speaking = False

    def __init__(self):
        self.said = []

    def speak(self, text, voice_language=""):
        self.said.append(text)

    def play(self, name):
        pass

    def stop(self):
        pass


class FakeProvider(ChatProvider):
    name, label, default_model = "ollama", "Ollama", "small"

    def __init__(self):
        super().__init__()
        self.requests = []

    def _create_client(self):
        return None

    def list_models(self):
        return ["llama3:8b", "small", "qwen:7b"]

    def chat(self, model, system, messages):
        self.requests.append((model, system, messages))
        return "**Hello** there"


class FakeControl:
    def __init__(self):
        self.closed = []

    def close_app(self, name):
        self.closed.append(name)
        return True


@pytest.fixture
def jarvis(tmp_path, db):
    quiet = Quiet()
    ai = AIManager(Settings(str(tmp_path / "ai.json")), [FakeProvider()])
    return JarvisAssistant(Settings(str(tmp_path / "config.json")), db, quiet, quiet, FakeControl(),
                           ai=ai, memory=MemoryStore(db, embedder=lambda text: None))


@pytest.mark.parametrize("text, skill", [
    ("remind me to open youtube at 5 pm", "ReminderSkill"),
    ("what's the time", "DateTimeSkill"),
    ("what is the weather today", "WeatherSkill"),
    ("is it hot outside", "WeatherSkill"),
    ("take a screenshot", "ScreenshotSkill"),
    ("open notepad", "OpenSkill"),
    ("close firefox", "CloseSkill"),
    ("stop alarm", "AlarmSkill"),
    ("cancel shutdown", "PowerSkill"),
    ("show my tasks", "InterfaceSkill"),
    ("open google.com", "OpenSkill"),
    ("search google for python news", "SearchSkill"),
    ("send whatsapp message to sam", "WhatsAppSkill"),
    ("write a note buy milk", "NoteSkill"),
])
def test_routing(jarvis, text, skill):
    command = Command(text)
    assert next(type(s).__name__ for s in jarvis.skills if s.matches(command)) == skill


def test_sleep_and_wake(jarvis):
    jarvis.process("go to sleep")
    jarvis.process("close firefox")
    assert jarvis.is_sleeping and not jarvis.system_control.closed
    jarvis.process("wake up jarvis")
    assert not jarvis.is_sleeping
    jarvis.process("close firefox")
    assert jarvis.system_control.closed == ["firefox"]


def test_follow_up_question(jarvis):
    jarvis.ASK_TIMEOUT = 5
    jarvis.speech_engine.speak = lambda text, lang="": (
        jarvis.submit("7 am") if text == "For what time?" else None)
    jarvis.process("set an alarm")
    assert jarvis.alarm.target.hour == 7
    jarvis.alarm.cancel()


def test_translate_source_language():
    assert TranslateSkill.parse_pair("translate hindi to english") == ("hindi", "english")
    assert TranslateSkill.parse_pair("translate good morning to hindi") is None


@pytest.mark.parametrize("heard, request_text", [
    ("Jarvis what's the time", "what's the time"),
    ("hey jarvis, open firefox", "open firefox"),
    ("close firefox jarvis", "close firefox"),
    ("I told jarvis to close it", None),
    ("close the window please", None),
])
def test_address_filter(heard, request_text):
    assert AddressFilter().strip_name(heard) == request_text


def heard(jarvis, text):
    jarvis.submit(text)
    return None if jarvis._inbox.empty() else jarvis._inbox.get()


def test_background_talk_is_ignored(jarvis):
    assert heard(jarvis, "close firefox") is None
    assert heard(jarvis, "bye") is None
    assert heard(jarvis, "jarvis close firefox") == "close firefox"
    jarvis.addressing.open_window(15)
    assert heard(jarvis, "what's the time") == "what's the time"   # follow-up command
    assert heard(jarvis, "so how was your weekend") is None         # chatter
    assert heard(jarvis, "close firefox") is None                   # risky: needs the name
    jarvis.settings.set("listen_mode", "open")
    assert heard(jarvis, "close firefox") == "close firefox"


def test_chat_uses_memory_and_switches_model(jarvis):
    provider = jarvis.ai.provider
    jarvis.process("remember that my dog is called Bruno")
    jarvis.process("tell me something nice")
    model, system, messages = provider.requests[-1]
    assert model == "small" and "Bruno" in system
    assert messages == [{"role": "user", "content": "tell me something nice"}]
    assert jarvis.speech_engine.said[-1] == "Hello there"
    jarvis.process("switch model to llama 3")
    jarvis.process("and another")
    assert provider.requests[-1][0] == "llama3:8b"
    assert [m["role"] for m in provider.requests[-1][2]][0] == "user"


def test_memory_search(db):
    memory = MemoryStore(db, embedder=lambda text: None)
    memory.add("user", "my flight to Delhi is on Friday")
    for i in range(10):
        memory.add("user", f"filler {i}")
    assert "Delhi" in memory.search("when are my flights?")[0]
    memory.clear()
    assert memory.search("flight") == []


@pytest.mark.parametrize("transcript, skill", [
    # exactly what the local model produced, after the same clean-up
    ("jarvis, what is the time", "DateTimeSkill"),
    ("set the volume to 50, jarvis", "VolumeSkill"),
    ("jarvis, open firefox", "OpenSkill"),
    ("remind me to call mom at 5 p.m. jarvis", "ReminderSkill"),
    ("jarvis, switch to claude", "ModelSkill"),
])
def test_local_transcripts_route(jarvis, transcript, skill):
    request = heard(jarvis, transcript)
    assert type(jarvis._match(Command(request))).__name__ == skill


def test_speech_stays_local_by_default(jarvis):
    assert type(jarvis.voice_recognition.transcriber).__name__ == "WhisperTranscriber"
    jarvis.settings.set("speech_engine", "google")
    assert type(jarvis.voice_recognition.transcriber).__name__ == "GoogleTranscriber"

def test_phone_number_uses_setting(monkeypatch):
    monkeypatch.setenv("DEFAULT_COUNTRY_CODE", "+44")
    assert phone_number("9876543210") == "449876543210"


def test_phone_number_defaults_to_91(monkeypatch):
    monkeypatch.delenv("DEFAULT_COUNTRY_CODE", raising=False)
    assert phone_number("9876543210") == "919876543210"