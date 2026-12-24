# Architecture

```
microphone -> VoiceRecognition -> Transcriber --+
typed text -------------------------------------+-> JarvisAssistant.submit
                                                    | addressed to Jarvis?
                                                    v
                                               input queue -> worker thread
                                                    -> first matching Skill -> speak + memory
```

| Folder | Contents |
|---|---|
| `main.py` | Application startup |
| `src/assistant.py` | Routing, sleep/wake, follow-up questions |
| `src/skills/` | One class per capability; `__init__.py` sets priority |
| `src/ai/` | AI providers and model switching |
| `src/memory/` | Conversation memory |
| `src/core/` | Speech in and out, address filter, reminders, alarm, parsing |
| `src/features/` | OS control (shared base, Linux, Windows) and weather |
| `src/config/` | Settings and database |
| `src/views/`, `src/ui/` | Qt windows and `.ui` files |

## Adding a skill

```python
class JokeSkill(Skill):
    def matches(self, command):
        return command.has("joke")

    def handle(self, command):
        return "Why do programmers prefer dark mode? Light attracts bugs."
```

Add it to `SKILL_CLASSES` in `src/skills/__init__.py`, before `ChatSkill`. Set `needs_name = True`
for risky actions and `needs_internet = True` for online ones. Add a routing test.

## Threading rule

Skills run on the worker thread. Never touch Qt widgets from them; go through `self.ui`.
