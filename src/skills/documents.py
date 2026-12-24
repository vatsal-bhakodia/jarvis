"""Notes, PDF reading and screenshots."""

import datetime as dt
import re
import shutil
from typing import Optional, Tuple

from ..config.paths import project_root
from ..core.text import words_to_numbers
from .base import Command, Skill


class NoteSkill(Skill):
    PATTERN = r"\b(?:write|make|take)\b(?: me)?(?: a| an| new)? note\b(?: that| saying)?"

    def matches(self, c: Command) -> bool:
        return bool(c.search(self.PATTERN))

    def handle(self, c: Command) -> str:
        content = c.raw[c.search(self.PATTERN).end():].strip(" :,")
        content = content or self.ask(f"What should I note, {self.settings.salutation}?")
        if not content:
            return "Cancelled."
        folder = project_root() / "notes"
        folder.mkdir(exist_ok=True)
        path = folder / f"{dt.datetime.now():%I-%M-%S-%p_%d.%m.%Y}-note.txt"
        path.write_text(content, encoding="utf-8")

        self.say("Where do you want to save it?")
        chosen = self.ui.choose_directory("Save note to")
        if chosen:
            path = shutil.move(str(path), str(chosen / path.name))
        self.assistant.system_control.open_file(path)
        self.sound("success")
        return "Note saved." if chosen else "Note saved in the notes folder."


def parse_page_range(text: Optional[str], total: int) -> Optional[Tuple[int, int]]:
    """'page 3', '2 to 5', '2-5', 'all' -> (first, last); None if unusable."""
    if not text:
        return None
    text = words_to_numbers(text.lower())
    if re.search(r"\ball\b|\bwhole\b", text):
        return 1, total
    numbers = [int(n) for n in re.findall(r"\d+", text)]
    if not numbers:
        return None
    first, last = numbers[0], numbers[1] if len(numbers) > 1 else numbers[0]
    if not 1 <= first <= last <= total:
        return None
    return first, last


class PdfReaderSkill(Skill):
    def matches(self, c: Command) -> bool:
        return c.has("read") and c.has("pdf")

    def handle(self, c: Command) -> str:
        self.sound("popup")
        self.say("Please select the PDF file.")
        path = self.ui.choose_file("Select a PDF file", "PDF files (*.pdf)")
        if not path:
            return "Cancelled."
        try:
            import PyPDF2

            pdf = PyPDF2.PdfReader(str(path))
            total = len(pdf.pages)
            pages = parse_page_range(c.text, total)
            if not pages:
                answer = self.ask(f"This PDF has {total} pages. Which pages should I read?")
                pages = parse_page_range(answer, total)
            if not pages:
                return "I did not get a valid page range."
            self.assistant.system_control.open_file(path)
            for index in range(pages[0] - 1, pages[1]):
                if self.assistant.interrupted.is_set():
                    break
                # Line by line so "stop speaking" takes effect quickly.
                for line in (pdf.pages[index].extract_text() or "").splitlines():
                    if self.assistant.interrupted.is_set():
                        break
                    self.say(line.strip())
        except Exception as e:
            print(f"PDF reader error: {e}")
            return "Sorry, I couldn't read the PDF."
        return ""


class ScreenshotSkill(Skill):
    def matches(self, c: Command) -> bool:
        return bool(c.search(r"\bscreen ?shot\b"))

    @staticmethod
    def safe_name(text: str) -> str:
        text = re.sub(r'[\\/:*?"<>|]+', "", text)
        return re.sub(r"\s+", "_", text.strip()).strip("._")[:80]

    def handle(self, c: Command) -> str:
        control = self.assistant.system_control
        try:
            image = control.grab_screen()  # capture before we start talking
        except Exception as e:
            print(f"Screenshot failed: {e}")
            return "Sorry, I couldn't take the screenshot."
        self.sound("screenshot")
        match = c.search(r"\b(?:as|named|called)\s+(.+)$")
        name = match[1] if match else self.ask("What should I name it?")
        path = control.take_screenshot(self.safe_name(name or "") or None, image=image)
        if not path:
            return "Sorry, I couldn't save the screenshot."
        control.open_file(path)
        return f"Done {self.settings.salutation}, saved as {path.name}."
