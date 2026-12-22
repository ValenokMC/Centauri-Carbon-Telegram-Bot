# Centauri Carbon Telegram Bot — Project Status

Last updated: 2026-12-22. Also see [`CHANGELOG.md`](../CHANGELOG.md) and
[`docs/live-card-experiment.md`](live-card-experiment.md).

## Current state

- **Local ETA fix on `release/1.3.0`:** Percentage-only M73 ticks no longer split timed intervals. Pace is smoothed since the last speed or exclusion change. All 399 tests and the public-safety scan passed locally. Live print validation is pending.

- **Latest release:** `v1.3.0` (2026-12-22, draft release built from `main` after PR #15 `f07af0b` and release bump PR #16). Includes OpenCentauri/COSMOS Moonraker support, delayed print start, bed/object maps with fast `file_id` caching, pause-aware ETA recovery, timezone-aware night light-off, security/reliability fixes, and the compact mobile UI.
- **OpenCentauri/COSMOS:** the Moonraker backend is running in production on a real first-generation Centauri Carbon.
- **Live-card `v1.2.0` experiment:** reverted in PR #13 (`docs/live-card-experiment.md`). PR #12 (`fix/faster-pictures`) is closed; its non-widget picture speedups were ported in PR #15.
- **Centauri Carbon 2:** still unsupported. The experimental MQTT stub and probe require a real CC2 printer before full support can be implemented.

## Next steps

1. Review and publish the GitHub draft release `v1.3.0` after confirming the live bot card and fast bed/object pictures on a phone.
2. Keep CC2 support experimental until real CC2 hardware is available for protocol validation.

## Open questions

- Can CC2 hardware time be arranged for protocol validation, or should the CC2 probe remain explicitly experimental for now?
