# Jarvis Desktop Assistant

A voice and text assistant for the desktop, written in Python and PyQt5. Speech is transcribed on your
computer, it only reacts when you talk to it, and you choose which AI answers: a local model through
Ollama, or Claude, OpenAI or Gemini.

[![Tests](https://github.com/vatsal-bhakodia/jarvis/actions/workflows/tests.yml/badge.svg)](https://github.com/vatsal-bhakodia/jarvis/actions/workflows/tests.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

![Main window](docs/screenshots/main.png)

## Features

- **Local speech recognition** with faster-whisper; audio stays on your machine by default.
- **Knows when you mean it:** acts when a sentence starts or ends with "Jarvis".
- **Choice of AI:** Ollama, Claude, OpenAI or Gemini, switchable by voice.
- **Memory:** remembers facts and past conversation, searched locally.
- **Everyday tools:** reminders, alarms, tasks, notes, PDF reading, screenshots, apps, volume, weather,
  news, search, translation, WhatsApp. See [all commands](docs/COMMANDS.md).

## Screenshots

| Task planner | Settings |
|---|---|
| ![Tasks](docs/screenshots/tasks.png) | ![Settings](docs/screenshots/settings.png) |

| Contacts | AI settings |
|---|---|
| ![Contacts](docs/screenshots/contacts.png) | ![AI settings](docs/screenshots/ai-settings.png) |

![Splash screen](docs/screenshots/splash.png)

*Screenshots use demo data.*

## Installation

Needs Python 3.10 or newer (developed on 3.13) and a microphone.

**System packages (Linux)**

```bash
sudo pacman -S espeak-ng portaudio                # Arch
sudo apt install espeak-ng portaudio19-dev        # Debian / Ubuntu
```

**Project**

```bash
git clone https://github.com/vatsal-bhakodia/jarvis.git
cd jarvis
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # optional API keys
python main.py
```

The first run asks for your name and downloads the speech model (about 500 MB for `small`).
For local AI, install [Ollama](https://ollama.com), then `ollama serve` and `ollama pull <model>`.

## Platform support

| Platform | Status |
|---|---|
| Linux (X11) | Main target |
| Linux (Wayland) | Works; keyboard and window automation is mostly blocked, screenshots need KDE Spectacle |
| Windows | Code exists but is **untested** since the rewrite. Help wanted! |
| macOS | Not supported yet |

## Privacy

- Speech is transcribed locally unless you choose Google under the **AI** button.
- With a cloud AI provider, your question and relevant memories are sent to that provider.
- Weather, news, search and similar features contact their own services.
- Contacts, reminders and memory are stored **unencrypted** in `data.db`.

## Contributing

Contributions are welcome, including from first-timers. Read [CONTRIBUTING.md](CONTRIBUTING.md), pick an
[issue](https://github.com/vatsal-bhakodia/jarvis/issues), and see [the architecture](docs/ARCHITECTURE.md).
Planned work is in the [roadmap](docs/ROADMAP.md).

## License and credits

[GPL-3.0](LICENSE). Third-party assets are listed in [CREDITS.md](CREDITS.md).

This is a personal fan project, not affiliated with or endorsed by Marvel.
