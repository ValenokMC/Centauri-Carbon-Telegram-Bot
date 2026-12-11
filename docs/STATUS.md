# Centauri Carbon Telegram Bot — Project Status

Last updated: 2026-12-11. Also see [`CHANGELOG.md`](../CHANGELOG.md) and [`docs/live-card-experiment.md`](live-card-experiment.md).

## Current state

- **Latest commit on `main`:** `5f111c8` (2026-11-10, PR #13: `Revert the live print card and record the experiment`).
- **Latest public release:** `v1.1.3` (2026-10-26). Features merged after `1.1.3` (COSMOS/Moonraker backend, delayed print start, CloudTips support button, 48-hour message refresh) are on `main` under `[Unreleased]` in `CHANGELOG.md`.
- **Live card experiment (`v1.2.0`):** Tested in PR #11 (`9c8e90a`) and reverted in PR #13 because Bot API 10.4 widget rendering had desktop/UX drawbacks (documented in `docs/live-card-experiment.md`).

## Where work stopped

- **Open PR #12 (`fix/faster-pictures`):** Speeds up image delivery (40s → 1s), currently tied to the reverted widget branch and unmerged.
- **Centauri Carbon 2 support (`feature/centauri-carbon-2`):** Experimental MQTT stub (`src/centauri_bot/mqtt.py`) and probe script (`tools/cc2-probe.py`); full CC2 support is unimplemented and requires a real CC2 printer for testing.
- **README note:** `README.md` still marks OpenCentauri/COSMOS Moonraker hardware validation as pending, although the Moonraker backend is in active personal use.

## Next steps

1. Verify current live instance state (if running on personal server/PC) and review whether `fix/faster-pictures` (PR #12) should be rebased onto `main` independently of the reverted live-card widget.
2. Cut a clean `v1.2.x` / `v1.3.0` public release once post-1.1.3 features (`[Unreleased]`) are ready to ship.
3. Update README COSMOS compatibility note when appropriate.

## Open questions

- Rebase `fix/faster-pictures` onto current `main` (without widgets) or close PR #12?
- Should a new release tag be cut from current `main` (`COSMOS` + delayed print start)?
