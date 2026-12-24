"""Everything the assistant may ask of a user interface."""

from pathlib import Path
from typing import List, Optional, Tuple


class NullUI:
    """Headless default; the Qt window provides a real implementation."""

    def message(self, role: str, text: str) -> None: ...

    def clear_chat(self) -> None: ...

    def show_window(self, name: str) -> None:
        """name: 'settings', 'tasks', 'contacts' or 'ai'."""

    def show_news(self, articles: List[Tuple[str, Optional[bytes]]]) -> None: ...

    def show_headline(self, index: int) -> None: ...

    def close_news(self) -> None: ...

    def choose_file(self, title: str, file_filter: str) -> Optional[Path]:
        return None

    def choose_directory(self, title: str) -> Optional[Path]:
        return None

    def quit(self) -> None: ...
