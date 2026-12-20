# StarCompanion Bridge — project tracking

## Now

Nothing in progress.

## Next up

- App side: subscribe to the new `contract` and `vehicle` feeds and render them.
- Quantum-travel nav points (`<OM Nav Point Registering>`, new in 5.0) need names
  from `Data.p4k` — the p4k reader is now on `main`.

- Real app icon artwork, replacing the generated placeholder `.ico`.
- System tray icon / minimize-to-tray (deliberately cut from the GUI work).

## Done

- Decision 2026-11-17 (owner): encrypted p4k entries are deliberately not read; the p4k reader has
  no decryption code and raises `P4KError("entry is encrypted; not supported")` for them.

- Verified 2026-12-20 on a real SC 5.0 install (Build 13468618): p4k reader, name resolution (`locationName`,
  notification `@key`), keybind export (`{"type":"keybinds"}`). global.ini and defaultProfile.xml are readable (not
  encrypted); `Stanton3_Area18` resolves to "Area18"; the export returned 453 bindings with
  defaults loaded.

- WSS/TLS websocket server with mandatory pairing token, QR pairing, cert pinning.
- Keyboard injection: letters, digits, punctuation via keyboard layout, named
  special keys, numpad by virtual key, `MOD+KEY` combinations, held keys.
- Mouse injection: click, alt-click, held click, scroll.
- Connection handling: 4-connection cap with oldest-dropped, 100 msg/s rate limit,
  4096-byte message cap, opt-in acks, keepalive pings that never disconnect a
  backgrounded phone.
- Live telemetry: `Game.log` tailer with three feeds (notifications, location
  context, objectives), per-connection opt-in, account id and character GEID
  stripped before any frame leaves the machine.
- Game install detection outside `C:\Program Files`: default paths, then the RSI
  launcher log, then conventional folder names on every drive.
- Verified against a running game 2026-08-13 (Build 12344265 / SC 4.9.188).
  Objectives are unreliable because the game logs them inconsistently; the app
  shows notifications instead.
- Standalone single-file exe via `build_exe.bat` / PyInstaller.
- Test suite under `tests/`.
- SC 5.0 (Build 13468618), 2026-12-20: existing feeds verified on a live session;
  added `contract` (mission type/organization/contact) and `vehicle` (destroyed,
  insurance claim, `own` via the local GEID read from the log head).
- Desktop GUI: dark-themed Tkinter window with status, pairing card and QR,
  telemetry state, live activity pane, and a settings panel (port, Game.log
  path, telemetry switch, start-with-Windows). Failures stay on screen with a
  Retry rather than closing the window. `--console` keeps the original terminal
  behaviour. Design:
  `docs/superpowers/specs/2026-08-14-bridge-gui-design.md`.
- Windowed exe verified building and running on a real Windows PC (2026-08-15).
  The first build there failed at startup with `No module named 'telemetry'`;
  the local packages are now named explicitly in `build_exe.bat`, which also
  refuses to build from an incomplete checkout. The root cause on that machine
  was never reproduced — a clean build collects all three packages unaided.
