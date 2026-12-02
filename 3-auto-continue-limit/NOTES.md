# Section 3: Auto Continue + Limit - notes (v3.0.2)

Shared rules (how to work in this repo, how to talk to the owner): `../NOTES.md`. File paths below are relative to this folder. This section is independent of sections 1, 2 and 4; never mix their files.

## 3.0.1 changes
- Continue/Try again selection no longer uses screen/display rectangles or window-size percentages as a validity filter; semantic UIA tree order/context is used.
- User-input pause time is added back to the profile deadline, so the 5-minute budget measures automation time rather than time the owner intentionally paused it.
- `CHAT_SCAN_REVISION` is 4 so old saved chat-scan state is not reused blindly after the selection logic change.

## History in one paragraph
Until 2026-12-01 the repo had two near-identical openers: section 2 (v2.1.0, WITH memory: saved state, comes back at reset times, report) and section 4 (v1.0.2, "simple", built from the same code but WITHOUT memory, plus a per-profile time cap, maximized windows and a few fixes found in the owner's real logs). On 2026-12-02 the owner decided to merge them into ONE section (this one) taking the good features of both, and to keep only 3 sections in total (1, 2, 3). Section 4's folder was deleted (it stays in git history before the merge commit). Sections 1 and 3 were not part of this task and are untouched; the owner will work on section 3 later. In the same chat the owner also said NOT to work on the Enter-key problem of section 3 (it stays recorded in `../3-only-chrome-opener/NOTES.md`).

## What it does
- Windows Python tool (`Chrome_Opener.py`, one file, ~2000 lines). Needs `py -m pip install psutil uiautomation`.
- Opens the owner's ~35 Chrome profiles one at a time on `https://claude.ai/new` (the limit message is detected reliably there), maximized, reads claude.ai with Windows UI Automation, goes to the chat list in the SAME tab (sidebar "View all" first, address bar `claude.ai/chats` as backup), opens each chat, clicks "Continue" / "Try again" on paused chats, closes the profile window when the free-usage limit message shows (the reset time is saved in `profile_state.json`), and comes back at the reset time.
- A visit never lasts longer than `PROFILE_MAX_SECONDS` (5 min). When the time is up the window is closed, status `timeout`, the chats already inspected stay saved, and the profile is retried later like any failed one.
- `Chrome_Opener_Shut_Down.py`: owner's separate helper (closes app windows normally, then shuts Windows down). Owner decided NOT to join it with the opener. (It was byte-identical in the old sections 2 and 4.)

## Private runtime files (next to the script)
`activity_log.txt`, `profile_state.json`, `report.txt`. NEVER commit them and never paste them anywhere (the script copies text it reads from chats into the log; a GitHub token once ended up in a log). `.gitignore` hides them. Never write tokens or passwords into this repo or these notes.

## Owner decisions
- (2026-12-02) Merge old sections 2 and 4 into this one; keep the good features of both; 3 sections in total (1, 2, 3 - numbers unchanged); section 3 later. What was taken from each side is in "What the merge took" below.
- (2026-11-28) One profile at a time; the next opens only after the previous one's work is finished. When its work is done the window THIS script opened is closed (windows the owner opened himself are never closed).
- (2026-11-28) Work in the main tab, no extra tab.
- (2026-11-28) Owner moves mouse / types -> the script pauses and resumes after 3 quiet seconds (`USER_IDLE_RESUME_SECONDS`). The script's own clicks are not counted (Windows "last input" stamp is compared with the stamp taken right after the script's own action).
- (2026-11-28) After a pass the script waits for the saved reset times (+2 min) and visits those profiles again (`AUTO_RESUME`); profiles that failed or whose window was closed are retried after 5 min, at most 2 times; the PC is kept awake while waiting.
- (2026-11-28) `report.txt` (Bengali, one line per profile) after every pass. Old wrong names saved in `profile_state.json` are removed at start.
- (2026-11-28) The script must never click sidebar buttons ("Upgrade", the filter button, the "+" template button, "Dismiss upgrade banner") as if they were chats.
- (2026-11-28) Owner decided NOT to join the shut-down script with the opener.
- (2026-11-28) Owner closes profile windows by hand while testing; this makes the profile show "window closed" in the log (not a bug).
- (2026-11-28, from old section 4) Time cap 5 min per profile (owner's number; raise `PROFILE_MAX_SECONDS` if profiles with many chats get cut). Fast when the connection is good, patient when it is slow: the waits depend on the page state, the cap is the only fixed limit. A page that never becomes readable (`unreadable`) is closed too. A profile that is not signed in is still left open for the owner (asked? not decided - ask).
- (2026-11-28, from old section 4) `TARGET_URL` stays `https://claude.ai/new`: tried `/chats` in the owner's 22:25 run, the limit message was NOT detected at first load there (profile 4 "no usage limit", found only later in a chat dialog).
- (2026-11-29, from old section 4) A chat-list row named only "Loading" is never a chat.
- (2026-11-29, from old section 4) Every profile window must open full size (maximized).

## What the merge took
From the old section 4 (all of it was written against the same code base, so each item was added to this file as a small edit): `PROFILE_MAX_SECONDS` + `_profile_deadline` / `_profile_time_up()` (checked between attempts and between chats; `wait_until_page_loaded` and `_wait_for_stable_window_content` never wait past it; status `timeout` is in `FAILED_STATUS_KEYS`); `maximize_window()` (+ `ShowWindow` / `IsZoomed` signatures, `SW_MAXIMIZE`; called in `launch_profile` while the window is still opacity 0, and in `_visit_profile` for an already-open window after `wait_for_user_idle`); "Loading" placeholder rows (`CHAT_PLACEHOLDER_*`, `placeholders_out` of `_chat_entry_controls`); `close_profile_window` sends WM_CLOSE up to 3 times, never a kill; `unreadable` closes the window; chat list via "View all" first, address bar as backup; one more try (0.7 s later) to open a chat row; `info["last_click_at"]` so the limit-dialog wait (15 s) counts from the LAST click; Bengali `timeout` word in `report.txt`.
NOT taken: `CHAT_ACTION_MISSING_LIMIT` stays 3 (section 4 used 2 only because it has no memory across visits); `_return_to_chat_list` keeps the address-bar backup (section 4 used `Alt+Left`; the owner's logs do not prove either is better - 6 of 8 "could not return" cases came right after a mouse pause); everything that exists only to forget things (no state file, no "stop after one pass").
Memory kept from section 2: `profile_state.json`, reset times, `AUTO_RESUME`, retries, `report.txt` per round, `CHAT_SCAN_REVISION` (3).

## Settings (top of `Chrome_Opener.py`)
`AUTO_RESUME` (True), `RESUME_MARGIN_SECONDS` (120), `RETRY_FAILED_AFTER_SECONDS` (300), `MAX_FAILED_RETRIES` (2), `MIN_REVISIT_SECONDS` (600), `PROFILE_MAX_SECONDS` (300), `USER_IDLE_RESUME_SECONDS` (3), `CHAT_ACTION_MISSING_LIMIT` (3), `CHAT_PLACEHOLDER_WAIT_TRIES` (3) / `CHAT_PLACEHOLDER_WAIT_SECONDS` (2), `CLOSE_WINDOW_WHEN_DONE` (True), `TARGET_URL`, `PAGE_LOAD_MAX_SECONDS` (300), `CHAT_LIST_URL` (`https://claude.ai/chats`), `CHAT_LIST_LOAD_TIMEOUT_SECONDS` (180), `SAFE_CPU_PERCENT` (65) / `SAFE_RAM_PERCENT` (80: no new profile is opened while the PC is busier), `CHAT_SCAN_REVISION` (3: changing it resets the saved chat scans), `TOOLKIT_VERSION`.
Slow internet (owner's standing rule): wait until the page has really loaded, never hurry; on a slow connection raise the constants, do not shorten them. Waits per step: profile page up to `PAGE_LOAD_MAX_SECONDS`, chat list `CHAT_LIST_LOAD_TIMEOUT_SECONDS`, each chat `CHAT_PAGE_LOAD_SECONDS` (90 s) - all clamped by `PROFILE_MAX_SECONDS`.

## How the code is organised (for the next session)
- `main()`: load state -> loop { visit every profile with `pass_done` False via `visit_profile` -> `print_summary` -> `write_report` -> `_next_due` / `_wait_until` the earliest reset time -> mark due profiles again }. Ctrl+C saves the state and stops.
- `visit_profile` sets the deadline, then `_visit_profile`: open window (`launch_profile`, or reuse an existing one + maximize) -> wait until the page is readable -> limit message? `record_limit` + `close_profile_window` : `scan_chats_for_profile` (up to `CHAT_SCAN_ATTEMPTS`) -> time cap reached? close + `timeout` -> `_recheck_limit` -> close the window if the script opened it (`info["script_launched"]`).
- `scan_chats_for_profile`: opens the chat list (View all, backup address bar) -> loop { time cap check -> `_on_chat_list` check -> `_chat_entry_controls` (only rows right of the sidebar; the left edge comes from the page heading via `_main_pane_left`; skips "Loading" rows) -> open a chat -> find "Continue" / "Try again" (`_find_chat_action`) -> click (`_click_control`) -> `_return_to_chat_list` }.
- Pause on user input: `wait_for_user_idle()` is called before every click, key press, window focus and window launch; `mark_own_input()` after the script's own input.
- State file (`profile_state.json`), per profile: `reopen_at`, `limit_detected`, `chat_scan_completed`, `chat_scan_revision`, `chat_scan_seen`, `chat_action_clicked`, `chat_action_missing`, `pass_done`, `last_status`, `last_visit_at`; plus `_meta.toolkit_version`. Status words in `last_status`: `clear`, `limited`, `window_closed`, `timeout`, `unreadable`, `launch_failed`, `not_signed_in`, `error` (the failing ones are `FAILED_STATUS_KEYS`).
- Known quirk (harmless): unused local variables `tab_open_requested`, `tab_confirmed`, `original_tab_caption` in `scan_chats_for_profile` (pyflakes warns; were there before the merge).

## Testing (important)
Windows UI Automation cannot run on Linux. Everything is tested by running functions with fake controls, a fake `user32` and a fake clock - never in real Chrome. Always say so, and ask the owner to run it and send `activity_log.txt`. Read that log first when something fails.
v3.0.0 merge test (29 checks, all passed, script not kept in the repo): version 3.0.0; `maximize_window` (normal window gets SW_MAXIMIZE, already maximized or vanished window untouched); `close_profile_window` (stubborn window gets exactly 3 requests then gives up after ~6 s and stays tracked, normal window closes with 1); "Loading" / "Loading..." / "Loading…" / "  LOADING " skipped while "Loading dishes recipe" stays a chat, and old callers without `placeholders_out` still work; time cap during a scan -> `timeout`, window closed once, `timeout` counted as failed; unreadable page -> window closed; normal run -> `clear`, window closed, scan completion remembered, `profile_state.json` written; limit message -> reset time saved and window closed; a timed-out profile gets an automatic retry (not sooner than 10 min) at most `MAX_FAILED_RETRIES` times; report shows the Bengali timeout word; `_wait_for_stable_window_content` never waits past the cap. NOT tested: the real click flow, the real window maximizing, a real pass.

## Bugs found in the owner's logs and fixed (v2.1.0)
- Sidebar buttons "Upgrade", "Group and sort", "New from a template", "Dismiss upgrade banner" were clicked as chats in narrow windows (sidebar wider than 19% of the window) -> the list area is now found from the page heading.
- Text of an OPEN chat was read as chat rows (a pause let the page change) -> rows are only read when the page is the chat list, otherwise it goes back to the list or stops that profile's scan.
- Chat text such as "could not" looked like a pause message -> after 3 visits without a button the chat counts as a normal chat.
- Returning to the list took up to 3 minutes when "View all" failed -> address-bar backup.
- Finished profiles' windows stayed open, so several windows piled up -> they are closed when the work is done.

## Status / known
- Owner's real run of v2.1.0 on 2026-11-28 10:06 shows a complete pass (clear=27, limited=7); mouse pause works in the log. v3.0.0 has NOT been run on the real PC yet: the next step is one full run WITHOUT touching mouse/keyboard, then send `activity_log.txt` (that separates script problems from interference).
- Profiles that end "clear: some chats still pending" are not revisited automatically; windows left open by older runs are not closed by the script.
- Findings from the owner's real logs of the old section-4 code (2026-11-28, read 2026-11-29; the code is the same family, so they may still apply here):
  - `window_closed` (8 times in two runs): `_visit_profile` only reports it when `IsWindow(hwnd)` is false and that path does not call `close_profile_window`, so the script did not close those windows. In 7 of 8 cases "Mouse/keyboard in use" was logged right before; the window was already gone before the retry. Working guess: the owner closed them by hand while watching - NOT confirmed (owner asked 2026-11-29, no answer).
  - "found Continue, but the button could not be clicked" (2 times), both right after a mouse pause. Probably the guard in `_click_control` that cancels a click when the page may have changed during a pause; not verified.
  - "pause/error message found but its action button was not identified" for two chats (one is a chat about this very tool, so its text may contain trigger words - a guess). Asked the owner for screenshots; no answer yet.
  - A profile whose page never counted as stable for 5 min was cut by the cap; the cap also counts the owner's mouse pauses (~107 s in that visit). Open question to the owner: should pause time not count?
  - A chat got "Try again" clicked (disappearance confirmed) in two runs 33 min apart; maybe the error comes back after the click; not verified.
  - Owner report (2026-11-29): Continue is often visible but not clicked, e.g. when loading is slow. Code facts: `_find_chat_action` accepts a Continue/Try again only if it is right of 18% of the window width, more than 105 px below the window top and within 160 px (Try again: 180) of its message, so a small window (sidebar hidden, text wrapped) can make it skip the real button (guess) - maximizing (now in this version) is the first remedy; `_click_control` cancels the click if the owner was active and the button moved or was renamed (proven in code). If it still happens in maximized windows, ask the owner for profile + chat name and read that part of the log.
- Chats are identified by title; two chats with the same title in one profile are opened once (the second is skipped).


## Adversarial audit fix (v3.0.2)
A stale rect tuple reference in _find_chat_action() could raise NameError when a Continue/Try again candidate was found. The selector now stores only the UIA tree index and control; context matching uses the same tree-index representation. Real Chrome/Windows validation remains pending.
