"""Skill registry."""

from .assistant_control import ListeningModeSkill, MemorySkill, ModelSkill
from .chat import ChatSkill
from .documents import NoteSkill, PdfReaderSkill, ScreenshotSkill
from .general import DateTimeSkill, InterfaceSkill
from .information import DistanceSkill, NetworkInfoSkill, SpeedTestSkill, WeatherSkill
from .news import NewsSkill
from .planner import AlarmSkill, ReminderSkill, TaskSkill
from .system import CloseSkill, OpenSkill, PowerSkill, VolumeSkill, WindowSkill
from .web import FollowersSkill, SearchSkill, SpotifySkill, TranslateSkill
from .whatsapp import WhatsAppSkill

# Order matters: the first match wins, so specific skills come before generic ones.
SKILL_CLASSES = (
    ReminderSkill,  # first: the reminder text may contain any other keyword
    MemorySkill,
    NoteSkill,
    TranslateSkill,
    ModelSkill,
    ListeningModeSkill,
    WhatsAppSkill,
    SearchSkill,
    SpotifySkill,
    AlarmSkill,
    PowerSkill,
    TaskSkill,
    InterfaceSkill,
    FollowersSkill,
    NewsSkill,
    PdfReaderSkill,
    ScreenshotSkill,
    VolumeSkill,
    WindowSkill,
    NetworkInfoSkill,
    DistanceSkill,
    SpeedTestSkill,
    WeatherSkill,
    DateTimeSkill,
    OpenSkill,
    CloseSkill,
    ChatSkill,  # must stay last
)
