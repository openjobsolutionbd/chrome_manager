# Section 2: Chrome Opener - notes (v2.2.0)

Shared rules (how to work in this repo, how to talk to the owner): `../NOTES.md`. File paths below are relative to this folder. This section is independent of section 1; never mix their files.

## What it does
- Windows Python tool (`Chrome_Opener.py`, one file, ~2300 lines). Needs `py -m pip install psutil uiautomation`.
- Opens the owner's ~35 Chrome profiles one at a time, reads claude.ai with Windows UI Automation, goes to `claude.ai/chats` in the SAME tab (address bar; sidebar "View all" is the backup and is used to come back from a chat), opens each chat, clicks "Continue" / "Try again" on paused chats, closes the profile window when the free-usage limit message shows (the reset time is saved in `profile_state.json`), and comes back at the reset time.
- `Chrome_Opener_Shut_Down.py`: owner's separate helper (closes app windows normally, then shuts Windows down). Owner decided NOT to join it with the opener.

## Private runtime files (next to the script)
`activity_log.txt`, `profile_state.json`, `report.txt`, `diagnostics.txt`, `ui_snapshot.txt`. NEVER commit them and never paste them anywhere (the script copies text it reads from chats into the log; a GitHub token once ended up in a log). `.gitignore` hides them. Never write tokens or passwords into this repo or these notes.

## Owner decisions
- (2026-11-28) One profile at a time; the next opens only after the previous one's work is finished. When its work is done the window THIS script opened is closed (windows the owner opened himself are never closed).
- (2026-11-28) Work in the main tab, no extra tab; go straight to `claude.ai/chats`.
- (2026-11-28) Owner moves mouse / types -> the script pauses and resumes after 3 quiet seconds (`USER_IDLE_RESUME_SECONDS`). The script's own clicks are not counted (Windows "last input" stamp is compared with the stamp taken right after the script's own action).
- (2026-11-28) After a pass the script waits for the saved reset times (+2 min) and visits those profiles again (`AUTO_RESUME`); profiles that failed or whose window was closed are retried after 5 min, at most 2 times; the PC is kept awake while waiting.
- (2026-11-28) `report.txt` (Bengali, one line per profile) after every pass. Old wrong names saved in `profile_state.json` are removed at start.
- (2026-11-28) The script must never click sidebar buttons ("Upgrade", the filter button, the "+" template button, "Dismiss upgrade banner") as if they were chats.
- (2026-11-28) Owner decided NOT to join the shut-down script with the opener.
- (2026-11-28) Owner closes profile windows by hand while testing; this makes the profile show "window closed" in the log (not a bug).
- (2026-11-29) After clicking "Continue" / "Try again" the script waits 3 seconds (`CHAT_ACTION_SETTLE_SECONDS`).
- (2026-11-29) The owner has no coding knowledge. He runs the tool on his own PC and sends files plus what he saw WITH TIMES. Claude cannot test in real Chrome and cannot watch the PC live: Claude watches the script only through `diagnostics.txt` (black-box recorder). So every change must keep the recorder working and write enough to explain what happened.
- (2026-11-29) Rules serve the work: if a rule blocks the owner's work, change the rule (and write the change here and in the root `NOTES.md`).
- (2026-11-29) Requirement review the owner asked for (open points, nothing built yet unless stated): (1) one-at-a-time has no overall time cap per profile and no outside watchdog, so a frozen tool freezes everything (the recorder only shows where); (2) returning at the reset time is not guaranteed (PC asleep, locked screen, tool frozen/closed) - the recorder measures it (`RETURN` lines); (4) skipping chats that cannot have a button needs a sign in the chat list that we do not know - `--snapshot` data is needed; (5) limit handling: the limit is usually only visible after trying to act, the message has a clock time but no date, a weekly-limit wording may not parse (unverified), old "usage ran out" banners in old chats can look like a limit (unverified).

## Settings (top of `Chrome_Opener.py`)
`AUTO_RESUME` (True), `RESUME_MARGIN_SECONDS` (120), `RETRY_FAILED_AFTER_SECONDS` (300), `MAX_FAILED_RETRIES` (2), `MIN_REVISIT_SECONDS` (600), `USER_IDLE_RESUME_SECONDS` (3), `CHAT_ACTION_MISSING_LIMIT` (3), `CLOSE_WINDOW_WHEN_DONE` (True), `CHAT_ACTION_SETTLE_SECONDS` (3: pause after clicking Continue / Try again), `HEARTBEAT_SECONDS` (30), `HEARTBEAT_GAP_NOTE_SECONDS` (90), `STALL_DUMP_AFTER_SECONDS` (300), `SNAPSHOTS_PER_VISIT` (3), `DIAG_MAX_BYTES` (4 MB), `PAGE_LOAD_MAX_SECONDS` (300), `CHAT_LIST_URL` (`https://claude.ai/chats`), `CHAT_LIST_LOAD_TIMEOUT_SECONDS` (180), `SAFE_CPU_PERCENT` (65) / `SAFE_RAM_PERCENT` (80: no new profile is opened while the PC is busier), `CHAT_SCAN_REVISION` (3: changing it resets the saved chat scans), `TOOLKIT_VERSION`.

## How the code is organised (for the next session)
- `main()`: load state -> loop { visit every profile with `pass_done` False via `_visit_profile` -> `print_summary` -> `write_report` -> `_next_due` / `_wait_until` the earliest reset time -> mark due profiles again }. Ctrl+C saves the state and stops.
- `_visit_profile`: open window (`launch_profile`, or reuse an existing one) -> wait until the page is readable -> limit message? `record_limit` + `close_profile_window` : `scan_chats_for_profile` -> `_recheck_limit` -> close the window if the script opened it (`info["script_launched"]`).
- `scan_chats_for_profile`: types `claude.ai/chats` in the address bar -> loop { `_on_chat_list` check -> `_chat_entry_controls` (only rows right of the sidebar; the left edge comes from the page heading via `_main_pane_left`) -> open a chat -> find "Continue" / "Try again" (`_find_chat_action`) -> click (`_click_control`) -> `_return_to_chat_list` (View all, backup: address bar) }.
- Black-box recorder (block before `log()`): `set_step()` is called at every stage (opening, page load, chat scan steps, click, waiting); a daemon thread writes a `BEAT` line every 30 s, notes a `GAP` after a long silence and a `STALL` (with the main thread's stack) when one step lasts too long; `diag_session_start()` / `diag_session_end()` bracket a run; `ui_snapshot()` dumps the page's controls on failures; `snapshot_mode()` is `--snapshot`. Everything is wrapped in try/except so the recorder can never stop the tool. `log()` also mirrors every line into `diagnostics.txt` and hides tokens.
- Pause on user input: `wait_for_user_idle()` is called before every click, key press, window focus and window launch; `mark_own_input()` after the script's own input.
- State file (`profile_state.json`), per profile: `reopen_at`, `limit_detected`, `chat_scan_completed`, `chat_scan_revision`, `chat_scan_seen`, `chat_action_clicked`, `chat_action_missing`, `pass_done`, `last_status`, `last_visit_at`; plus `_meta.toolkit_version`. Status words in `last_status`: `clear`, `limited`, `window_closed`, `unreadable`, `launch_failed`, `not_signed_in`, `error` (the failing ones are `FAILED_STATUS_KEYS`).

## `diagnostics.txt` - how to read it
One line per event: `[time] KIND text`. Kinds: `SESS` (START with version / END with the reason: finished normally, Ctrl+C, black window closed, logoff, Windows shutdown, CRASHED), `SETUP` (PC sleep/screen-off timeouts, lock-screen self-check: must say `no` because the owner starts the tool at an unlocked screen), `PREV` (the previous run had no END line = it did not end cleanly), `STEP` (stage changes with how long the previous stage took), `BEAT` (every 30 s: profile, stage, seconds in stage, CPU/RAM, seconds since the owner's last mouse/keyboard, lock screen yes/no/unknown), `GAP` (no beat for > 90 s = PC asleep or whole process frozen), `STALL` (stage unchanged > 5 min, then every 15 min: main thread stack = where the code is stuck), `ERROR` (tracebacks), `LIMIT` (limit found + promised return time), `RETURN` (profile visited again: minutes from the promised time), `SNAP` (page controls on failures), `LOG` (copy of `activity_log.txt`). How to find a silent stop: look at the last `BEAT`/`SESS` lines before the silence. Beats continuing with the same stage and a `STALL` = the main thread is stuck (read its stack). A `GAP` = the PC slept or the process was frozen. No END line and no further beats = the process died or the PC lost power (see `PREV` on the next start). `SESS END reason=black window closed` = the owner or Windows closed the window.
Privacy: tokens are replaced by `<secret removed>`; chat titles are cut to 40-60 characters; chat message text is never written (long texts only as a length); links are written with ids replaced. The file is private all the same.

## Testing (important)
Windows UI Automation cannot run on Linux. Changes so far were tested by running single functions with fake controls (rectangles taken from the owner's screenshots), fake Chrome windows and a fake clock - never in real Chrome. Always say so, and ask the owner to run it and send `diagnostics.txt` (it also holds the `activity_log.txt` lines). Read that file first when something fails.
v2.2.0 recorder: tested with fake controls/clock (secret removal, unclean-exit detection, heartbeat, stall, gap, snapshot, size trim). NOT yet verified on the real PC: the lock-screen check (`OpenInputDesktop`), the console-close handler (`SetConsoleCtrlHandler`), the link value read in snapshots (`GetLegacyIAccessiblePattern().Value`), and `powercfg` parsing.

## Bugs found in the owner's logs and fixed (v2.1.0)
- Sidebar buttons "Upgrade", "Group and sort", "New from a template", "Dismiss upgrade banner" were clicked as chats in narrow windows (sidebar wider than 19% of the window) -> the list area is now found from the page heading.
- Text of an OPEN chat was read as chat rows (a pause let the page change) -> rows are only read when the page is the chat list, otherwise it goes back to the list or stops that profile's scan.
- Chat text such as "could not" looked like a pause message -> after 3 visits without a button the chat counts as a normal chat.
- Returning to the list took up to 3 minutes when "View all" failed -> address-bar backup.
- Finished profiles' windows stayed open, so several windows piled up -> they are closed when the work is done.

## Status / known
- The owner's log (2026-11-27 22:52 to 2026-11-28 17:09, versions v1.2 .. v2.0.2) shows three silent stops with no "Ctrl+C" line: 03:18 -> 09:14, 10:07 -> 14:48 (a return at 12:22 never happened), 15:03 -> 17:01. Cause unknown; v2.2.0 records data to find it. The log also shows the owner ran v2.0.2 while v2.1.0 was already in the repo, and six profiles that waited 300 s each with `page_nodes=0` at night (cause guessed: locked screen; unverified).
- Still open from that log: names such as "Filter and group recents" and "Loading" were treated as chats in v2.0.2 (v2.1.0 finds the list area from the page heading instead; not yet seen in a real log).
- Owner's real run on 2026-11-28 10:06 shows a complete pass (clear=27, limited=7); mouse pause works in the log.
- Profiles that end "clear: some chats still pending" are not revisited automatically; windows left open by older runs are not closed by the script.
