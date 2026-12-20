# StarCompanion Bridge — project tracking

## Resume here (last session 2026-12-20)

State: `main` = `v1.1.0` (tag pushed). No other branches, local or remote. Clean tree.

Open threads, in order:

1. **GitHub release for v1.1.0 not created.** The tag exists; no release page and no
   exe attached. `gh` is not logged in on this PC (`gh auth login` first). Build the
   exe with `build_exe.bat`, then `gh release create v1.1.0` with the exe attached.
2. **App work handed off** to the StarCompanion repo:
   `C:\Github\StarCompanion\docs\bridge\SC5_TELEMETRY_HANDOFF.md` (uncommitted in that
   repo; the "Repo download" Claude session was messaged). The key app requirement: the
   bridge rejects a subscribe naming any unknown feed, so the app must fall back to
   `["notification","context"]` against a v1.0.0 bridge.
3. **Unverified on 5.0:** `<CMissionLogEntry::UpdateActiveObjective>` never fired in
   the 2026-12-20 session (objective text still arrives via notifications). `vehicle`
   levels (`levelFrom`/`levelTo`) observed only as `0 -> 2`; the meaning of level 1 is
   unconfirmed. `contract.kind` observed only as `MissionAccept`. A longer session
   (complete or fail a contract, get your own ship destroyed) would confirm all three.
4. **Quantum-travel nav points** (`<OM Nav Point Registering>`, new in 5.0) carry only
   internal ids. They might be resolvable with the p4k reader; not investigated.

Dev notes:

- The system Python (3.14) has no `pytest` or app deps, so 7 to 9 test modules fail to
  import there. Run the suite in a venv:
  `python -m venv .venv && .venv\Scripts\pip install pytest websockets pynput cryptography qrcode zstandard pillow && .venv\Scripts\python -m pytest -q tests`
  (333 passed, 2 skipped on 2026-12-20).
- Live install: `F:\Robert Space Industries\StarCitizen\LIVE` (Game.log, Data.p4k,
  logbackups). Another copy exists at `E:\Gaming\StarCitizen` with no logs.
- Remote history was rewritten (found 2026-12-20; apparently to strip AI trailers). Older clones are
  diverged; reset them to `origin/main` rather than pulling.

## Next up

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
