# Changelog

All notable changes to this project are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.3.0] — 2026-12-22

### Removed

- The live print card from 1.2.0 (Bot API 10.4 widget, `status_widget`) is
  reverted: the bot is back to the ordinary status message of 1.1.x. What was
  tried and why it was rolled back: [docs/live-card-experiment.md](docs/live-card-experiment.md).

### Added

- Delayed print start on COSMOS. A `.gcode` sent into the chat is uploaded to
  the printer and offered for printing now or at a set time: quick choices
  ("in 2 h", "tomorrow 07:00") or a typed time in the owner's zone. A reminder
  with a camera frame goes out before the start, and `/plan` lists and cancels
  planned starts. At the start time the print begins on its own only when the
  printer is idle, the file is still there, the filament sensor sees filament
  and no print has run since the job was planned; any doubt, including a check
  that could not be made, turns into a question with the reasons. Jobs survive
  a restart. New settings: `schedule_utc_offset`, `schedule_reminder_min`,
  `schedule_late_grace_min`.
- "Delete all files" on the COSMOS file screen, behind the existing
  `moonraker_allow_file_delete` opt-in. The confirmation is one-use and bound to
  the list as it was shown, so a file uploaded meanwhile is kept; the file being
  printed is always kept, and planned starts that would lose their file are
  counted in the question.

- Firmware auto-detection. The setup wizard now asks the printer which firmware
  it runs instead of making the user pick, and `backend: "auto"` repeats that
  probe on every start. Moonraker answering `/printer/info` is positive proof of
  OpenCentauri/COSMOS; the stock SDCP port is only consulted when it stays
  silent, and an unanswered printer is reported rather than guessed at.

- OpenCentauri/COSMOS support through a dependency-free Moonraker polling
  backend for status, files, webcam snapshots and explicitly enabled job
  controls.
- Backend capability policy: Moonraker starts read-only, with separate opt-ins
  for pause/resume/cancel and remote file start.
- A confirmed "exclude object" control for multi-object COSMOS prints. The bot
  binds the confirmation to the exact object and print file, then rechecks both
  against Moonraker immediately before sending the fixed Klipper command.

- A finish time next to the time left on COSMOS ("done ≈ tomorrow at 01:26").
  The time left now comes from the job's own G-code: the slicer's per-minute
  `M73` marks and the `EXCLUDE_OBJECT` markers give the slicer time still ahead
  and which model it belongs to. Removing a model takes its share off at once; a
  speed change rescales the estimate immediately, and the pace the printer
  actually keeps since the last speed or object change gradually takes over.
  The file is read once per job, streamed and never stored; files without `M73`
  keep the previous estimate. The finish time is hidden while paused.
- The object-removal screen on COSMOS shows a picture of the bed with every
  model outlined and numbered; the buttons carry the same numbers, so two
  copies of one model can be told apart. Removed models are hatched red, and
  the model being printed is marked in the list. Drawn without third-party
  libraries.

### Fixed

- Ignore percentage-only M73 ticks and smooth ETA across speed changes and object exclusions.
- The automatic night light-off and scheduled starts use the configured local
  timezone instead of silently applying UTC to the owner's wall-clock time.
- COSMOS time estimates recover after temporary metadata or G-code read
  failures, account for removed objects in the measured pace and keep paused
  polling from distorting that pace. An unknown remaining time is shown as
  "уточняется" rather than a misleading "1 мин".
- Dynamic printer, file, object, macro and error text is escaped in Telegram
  HTML. The progress percentage appears only next to the progress bar, and the
  layer-zero heating phase is labelled "Прогрев" with a heating note by the ETA.
- Transient polling, camera and Telegram upload failures are handled with
  bounded retries and a fresh connection where needed, without stopping status
  updates or repeatedly blocking on a stalled photo upload.
- Object removal was never offered for models whose names are not in Latin
  letters. Orca names objects after the model file, so a Cyrillic file name
  hid the button. Any alphabet is now accepted; whitespace and the characters
  Klipper treats specially (`; # * = " ' \`) are still refused.
- After confirming a print, a scheduled start or a deletion, the status landed
  in the confirmation message, which the refresh loop does not track: it froze
  while the loop kept editing the older one. The result now goes into the one
  tracked status message and the confirmation is removed.

### Changed

- The "Support the author" button now opens CloudTips instead of Tribute: a
  lower fee, and it takes SBP and any Russian bank card. Tribute stays in the
  README and the GitHub Sponsor button for paying with a foreign card.
- With full controls, printing uses four rows for refresh/details, pause/stop,
  light/speed and heating/Tools. A separate object-removal row appears when
  permitted with multiple active objects. Restricted controls can reduce the
  row count. The two-column Tools menu includes details when idle and scheduling
  during printing when available. Stock SDCP no longer advertises
  COSMOS-only actions, and all previous callback actions remain accepted.
- Bed-mesh and object-map images are cached by their source data. Telegram photo
  ids are reused after the first upload, with fresh rendering as a compatibility
  fallback.
- Object removal has its own ✂️ icon instead of sharing 🧩 with macros.
- The "printer cooled down" notice repeats the frame taken when the print
  ended, with the bed still up, instead of a fresh frame of the lowered bed.
  "Refresh" still shows the live camera.
- The five owner-approved COSMOS macros now use clear Russian action names in
  Telegram. The macro screen and confirmation explain what each action does;
  the original Klipper name remains visible only as a technical identifier.

### Security

- File-start confirmations are one-use, expire after five minutes and bind to
  the exact path instead of a mutable list index.
- New private-chat configurations verify both the destination chat and callback
  sender. Existing group-chat configurations remain compatible until an owner
  user id is configured.
- Moonraker API keys are sent only in a request header and are omitted from
  configuration summaries and URLs.

## [1.1.3] — 2026-10-26

### Removed

- The optional anonymous statistics added in 1.1.0. The bot now talks only to
  Telegram and to the printer. On its first start it deletes the random
  installation id and report date an older version may have left in
  `state.json`. The setup wizard no longer asks about statistics and drops the
  old `anonymous_statistics` setting from `config.json`. `PRIVACY.md` describes
  the change.

## [1.1.2] — 2026-08-23

### Fixed

- Connection-lost and connection-restored notices now replace the single main
  bot panel instead of accumulating as separate Telegram messages. The offline
  view drops the stale camera frame, and the restored status returns to the
  bottom of the chat with a fresh frame when available.
- A Telegram failure while showing a network notice can no longer interrupt
  the printer reconnection loop.

## [1.1.1] — 2026-08-23

### Fixed

- Opening Files or pressing Back from a still-clickable older bot message now
  updates the tracked main message and removes the stale one instead of leaving
  two bot panels in the chat.

## [1.1.0] — 2026-08-23

### Added

- Optional anonymous installation statistics, disabled by default and offered
  separately by the setup wizard. When enabled, the bot reports only a random
  installation id, project code and version at most once per 30 days. Declining
  disables no feature, failures never affect the bot, and consent can be
  withdrawn by re-running the wizard.
- A complete bilingual privacy description in `PRIVACY.md`.

### Fixed

- Opening the printer file list with `/files` and then pressing Back no longer
  leaves a duplicate status message in the Telegram chat.

## [1.0.0] — 2026-08-23

First public release.

The bot itself is not new: it has been running against a real Centauri Carbon
for months. What is new is that somebody other than its author can install it.
Configuration is done by a wizard instead of by editing Python, and nothing
personal is baked into the code.

### Added

- **Setup wizard** (`Setup.cmd`). Checks Python, takes the token without echoing
  it, validates the format locally, verifies it with `getMe`, discovers the
  owner's `chat_id` from `getUpdates`, probes the printer's status and camera
  ports separately, and writes the configuration. The user never opens a Python
  file, and never types a chat id by hand.
- **Monitoring-only mode**, offered by the wizard, which refuses every control
  command.
- **Read-only diagnosis** (`Check.cmd`): shows the configuration without the
  token, and probes both printer ports.
- **Optional autostart** (`Install-Autostart.cmd`, `Remove-Autostart.cmd`) via
  the Windows Task Scheduler. Per-user, no administrator rights, prints exactly
  what it will create and asks first.
- **`/help` screen** with links to the documentation, the issue tracker, the
  support bot, and a way to support the author.
- **Rotating logs** with the token scrubbed, so a log is safe to attach to a bug
  report.
- **A once-a-month support note**, appended to a successfully finished print and
  to nothing else.

### Changed

- **User data now lives in `%LOCALAPPDATA%\CentauriCarbonTelegramBot\`** rather
  than beside the script. Updating or re-extracting the program can no longer
  overwrite a token, a maintenance counter, or a pinned message id.
- **The single-file script became a package.** Configuration, storage, the
  Telegram transport, the SDCP client, the lifecycle state machine and the
  interface are now separate modules — with characteristic tests written against
  the original behaviour *before* the split.
- Configuration and state files are written atomically.
- The interface is unchanged. Every message and every button behaves as it did;
  that is what the characteristic tests are for.

### Security

- The token is never written to a log, never printed by the wizard, and never
  included in an error message.
- `config.json` cannot reach the repository: it is not there, it is gitignored,
  and `tools/check_public_safety.py` fails the build if one appears.

[Unreleased]: https://github.com/ValenokMC/Centauri-Carbon-Telegram-Bot/compare/v1.1.3...HEAD
[1.1.3]: https://github.com/ValenokMC/Centauri-Carbon-Telegram-Bot/compare/v1.1.2...v1.1.3
[1.1.2]: https://github.com/ValenokMC/Centauri-Carbon-Telegram-Bot/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/ValenokMC/Centauri-Carbon-Telegram-Bot/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/ValenokMC/Centauri-Carbon-Telegram-Bot/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ValenokMC/Centauri-Carbon-Telegram-Bot/releases/tag/v1.0.0
