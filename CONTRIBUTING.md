# Contributing

Thanks for helping! First-time contributors are welcome.

## Workflow

1. Find an [issue](https://github.com/vatsal-bhakodia/jarvis/issues) or open one. Comment to get it assigned
   before you start, so two people don't do the same work.
2. Fork, then branch: `git checkout -b fix/short-description`.
3. Make a focused change and add a test.
4. Run the checks:
   ```bash
   python -m pytest tests
   flake8 --max-line-length 120 --select=F,E9,E501 src main.py tests
   ```
5. Open a pull request that links the issue. Add a screenshot for UI changes.

## Guidelines

- New capabilities are new `Skill` classes; see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- Never commit API keys, `.env`, `config.json` or `data.db`.
- Anything destructive must require the name or a confirmation.
- Only add assets you have the right to share, and list them in [CREDITS.md](CREDITS.md).
- AI-assisted code is fine if you have run it and can explain it.

## Commit messages

Short, imperative: `Add joke skill`, `Fix reminder on month end`.

By contributing you agree that your work is licensed under GPL-3.0.
