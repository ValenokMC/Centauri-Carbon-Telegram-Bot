# Centauri Carbon Telegram Bot

Telegram bot for monitoring and controlling a first-generation Elegoo Centauri Carbon 3D printer (stock SDCP 3.0.0 firmware or OpenCentauri/COSMOS Moonraker firmware), running on Windows PC or Linux without cloud dependencies (`ValenokMC/Centauri-Carbon-Telegram-Bot`, MIT).

## Language

- Communicate with the owner in Russian, plain words.
- Code, comments, documentation, and commit messages are in English; bot UI strings (`src/centauri_bot/ui.py`) are in Russian. Do not half-translate either side.

## Owner & context

- **Public repository.** Never commit tokens, private LAN IPs, server hostnames/keys, personal names, or local user profile or drive paths. Use `printer.local` in tests.
- Every PR and release runs `tools/check_public_safety.py`, which rejects private data — never add personal values to its allow-list.

## Layout

- `src/centauri_bot/` — Python stdlib-only bot (`app.py`, `handlers.py`, `ui.py`, `printer_state.py`, `sdcp.py`, `moonraker.py`, `backend.py`, `schedule.py`, `eta.py`, `objectmap.py`, `heightmap.py`, `setup_wizard.py`, `autostart.py`, `config.py`, `storage.py`, `telegram_api.py`, `support.py`, `detect.py`, `mqtt.py`).
- `tests/` — pytest suite (`tests/test_isolation.py` enforces zero sockets, zero Telegram calls, zero writes to real `%LOCALAPPDATA%`, zero sleep).
- `tools/` — `build_release.py`, `check_public_safety.py`, `cc2-probe.py`.
- `docs/` — `installation.md`, `configuration.md`, `architecture.md`, `security.md`, `troubleshooting.md`, `GITHUB_SETUP.md`, `live-card-experiment.md`, `centauri-carbon-2.md`, `centauri-carbon-2-probe_RU.md`.
- `examples/config.example.json` — only config file in git; Windows user scripts: `Setup.cmd`, `Run.cmd`, `Check.cmd`, `Install-Autostart.cmd`, `Remove-Autostart.cmd`.

## Stack & commands

Python 3.9+ with **no third-party runtime dependencies** (standard library only; `pytest` for tests).

```powershell
python -m pytest tests/ -q
python tools/check_public_safety.py
python tools/build_release.py --version 0.0.0-dev
```

## Rules

- **Standard library only in `src/`:** Do not introduce third-party runtime dependencies.
- **One polling instance per token:** Telegram allows only one `getUpdates` consumer per bot token; never start a local copy using a token already running on a server.
- **Isolation tests are non-negotiable:** If a change breaks `tests/test_isolation.py`, the code is wrong, not the test.
- **Public safety:** Never forward printer port 3030 externally (SDCP has no auth). Scrub tokens from logs; never include `config.json` in reports.
- **Support restraint:** Zero telemetry/analytics. "Support the author" reminder may appear at most once every 30 days on successful prints only (enforced by tests).
- **Comments explain why:** Record what failed before and why a constraint exists.
- **Protected `main`:** All changes go through PRs (squash-merge only) passing all 5 CI checks (Python 3.9/3.12 tests, stdlib import check, byte-compile, public-safety scan, release archive check).

## Secrets

- Real bot token, chat ID, and printer LAN IP live outside the repo (`%LOCALAPPDATA%\CentauriCarbonTelegramBot\config.json` on Windows, `/var/lib/centauri-carbon-telegram-bot/config.json` on Linux). Never commit or print them.

## Workflow

- Feature branch off `main` → run `pytest` + `check_public_safety.py` → open PR → green CI → squash merge. Commits: plain imperative English (`component: summary`). No AI authorship lines.

## Status

- Read `docs/STATUS.md` first; update `docs/STATUS.md` at the end of every work session.

## Tool-specific notes

- Use `AGENTS.md` across all agents (`CLAUDE.md` and `GEMINI.md` reference `@AGENTS.md`).
