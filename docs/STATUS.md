# Centauri Carbon Telegram Bot — Project Status

Last updated: 2026-12-22. Also see [`CHANGELOG.md`](../CHANGELOG.md) and
[`docs/live-card-experiment.md`](live-card-experiment.md).

## Current state

- **Latest commit on `main`:** `3bdd179` (2026-12-11, PR #14: multi-model agent
  instructions and project status).
- **Latest public release:** `v1.1.3` (2026-10-26). COSMOS/Moonraker support,
  delayed print start, CloudTips, the 48-hour message-refresh fix and the fixes
  listed under `[Unreleased]` still need a new release. The live-card `v1.2.0`
  experiment was reverted in PR #13 because of desktop and phone UX drawbacks.
- **OpenCentauri/COSMOS:** the Moonraker backend is covered by automated tests
  and verified on a real first-generation Centauri Carbon. The compatibility
  tables in both READMEs now reflect that hardware validation.
- **Centauri Carbon 2:** still unsupported. The experimental MQTT stub and probe
  require a real CC2 printer before full support can be implemented.

## Work in progress

- `fix/core-eta-moonraker`: print outcome and status-label fixes, local-time
  handling, Moonraker ETA recovery, pause-aware estimates and camera credential
  protection.
- `fix/app-faster-pictures`: bounded Telegram upload retries, background camera
  capture, generated-image caching and Telegram `file_id` reuse.
- `fix/mobile-ui-ux`: HTML-safe status text, explicit heating state, compact
  two-column mobile keyboards and the Tools submenu. Its handler integration can
  use the picture-cache methods when available and renders directly without them.

## Next steps

1. Run the complete test suite and public-safety scan on each integration PR,
   then squash-merge the three fix branches through green CI.
2. Exercise the merged UI on a phone during idle, heating, printing and paused
   states, including old-message callbacks and repeated bed/object pictures.
3. Cut a clean `v1.2.x` / `v1.3.0` public release after the merged unreleased
   changes are verified together.
4. Close or rebase the older `fix/faster-pictures` PR #12 if the new focused
   picture branch supersedes it; keep it independent of the reverted widget.

## Open questions

- Should the next release be `v1.2.1` or `v1.3.0`, given that the live-card
  `v1.2.0` line was reverted and the new release contains substantial features?
- Can CC2 hardware time be arranged for protocol validation, or should the CC2
  probe remain explicitly experimental for now?
