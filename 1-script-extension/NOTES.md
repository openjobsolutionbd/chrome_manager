# Section 1: Claude Limit Closer - notes (extension v3.8, launcher.py v3.8)

Shared rules (how to work in this repo, how to talk to the owner): `../NOTES.md`. File paths below are relative to this folder.

## What it does
~35 Chrome profiles are logged in to claude.ai. The tool opens them in batches of 3,
continues paused chats, and closes a profile ONLY when the free limit is hit (2.9: the others stay open for the owner).

## Division of work (decided by the owner)
- `extension/` acts like a human (as in the owner's video) and closes the profile's Chrome
  when the limit / reset-time message shows ("You are out of free messages until ...").
- `launcher.py` does everything else: opens profiles (3 at a time, then the next 3,
  no rounds), keeps time, writes `launcher.log` (one file), starts the next batch.

## Files (moved here from the removed section1-blueprint.md, 2026-12-10)
| File | Job |
|---|---|
| `update.bat` | owner double-clicks it: keeps a clone of the repo in `_repo` next to it (fetch + reset --hard origin/main), then copies `extension/` (robocopy /E, never deletes) and `launcher.py`/`launcher.bat` into its own folder; needs Git (+ one GitHub login in the browser, repo is private); does not update itself; English messages only (cmd code page) |
| `launcher.bat` | runs `launcher.py` with `py` (else `python`); keeps the window open on errors |
| `launcher.py` | opens profiles, keeps time, starts the next batch, writes `launcher.log`, local server on 127.0.0.1:8765, answers only requests with header `X-CLC: 1` |
| `extension/content.js` | walks the chat list, clicks Continue / Try again, looks for the limit text |
| `extension/background.js` | does the waiting (covered windows keep correct time), talks to launcher.py, opens chat tabs, closes windows |
| `extension/manifest.json` | extension identity and permissions (version = launcher.py version) |

## Extension flow (1.8, 3.1)
1. First tab (3.1: launcher opens `https://claude.ai/chats` directly): page fully loaded -> chat list: wait 1 s and until the list is stable. No "View all" click on the list page (the old path /new -> "View all" -> list is still there for a page that is not the list: 2.7 s + 3.25 s waits). A list page starts a walk ONLY if its address carries `#cm=` (a chat list the owner opens by hand never starts a walk).
2. Listed chats (max 20) are opened in groups of `T.tabsAtOnce` (content.js, now 1 = one after another), each in its own tab; the first tab of a group comes to the FRONT (`openTabs` + `activeFirst` in background.js). The next group starts when the group before it has reported. The address carries `#cm=<profile>&job=<run>.<n>.<total>`.
3. Each chat tab (2.6): one fast loop (300 ms) acts on the limit text or the "Continue" button THE MOMENT it shows up, even while loading; waits for a slow page up to 300 s; a loaded chat that shows no paused/limit text is left after 6 s (with such text but no button: 12 s). Real log 2026-12-07 (2.5): 54 of 56 chats had no button and waited 13 s each = about half of the run time. After the click it leaves as soon as the button is gone (else after 6.75 s clicks again) -> report `jobDone`. Chat tabs do not ping the launcher; they stay open.
4. First tab waits until the tabs of the group reported (max 480 s per group since 2.4, else `PROBLEM:`) -> launcher waits 2 s since 2.6 (`WAIT_AFTER_CLICKS`) -> the profile counts as done and the next batch may start. Since 2.9 the profile is NOT closed (owner, 2026-12-08): it stays open with its chat tabs; the watcher in those tabs still clicks a late Continue, and if the limit appears later the extension closes the profile itself (launcher logs `LIMIT reached later`).
3.1 first tab closes itself: when the walk ended `ok`, opened at least one chat tab, and launcher.py has counted the profile as finished, launcher.py answers the next ping with `finished` and background.js closes ONLY that first tab (never when another tab does not exist, never after a problem/limit, never with 0 chats). So only the chat tabs stay. The decision comes from the launcher's answer, not from a timer, so a slow PC cannot make the launcher wait for a ping that never comes.
Limit message seen at any time -> close the profile's windows immediately (only in a tab opened by launcher.py, i.e. one that has a profile name). Since 2.1 the extension closes by itself: it tells launcher.py (/limit), waits at most 0.6 s for the answer (2.6; was 1.5 s), then closes even if launcher.py did not answer (owner's decision 2026-12-06). Risk: a tab restored by Chrome with an old `#cm=` address would also close Chrome when the limit text shows.
The walk ends with a status (`ok` / `limit` / reason it stopped / `not-started: ...`) that is sent with every ping; launcher.py logs `PROBLEM:` for anything but ok/limit.
Waiting is done by background.js (covered windows slow down page timers).

## How the two talk
Launcher opens `https://claude.ai/new#cm=<profile>`; the extension reads the profile
name from the address and talks to `http://127.0.0.1:8765` (/ping, /limit, /log). /ping carries `done` and `status`. Since 2.9 launcher.py never answers `close` (before: a finished profile that still pinged got `close`); a profile marked "no extension" that answers later in the SAME batch is revived ("extension answered late").

## Install / run
Load `extension/` in every profile (same folder for all; after replacing its files, the log line `walk started (extension vX)` shows which version really ran) (chrome://extensions -> Developer mode -> Load unpacked).
Remove the old claude_background_continue extension (double clicks). Close Chrome, then double-click `launcher.bat` (it runs `py launcher.py` in its own folder and keeps the window open so errors stay visible; same `py` command the old .bat used).
`BATCH_SIZE` is 3 (owner, 2026-12-07). Run, then send `launcher.log` for review.

## Status / known risks
- Real Windows runs: 2026-12-04 (v1.7, 10 profiles) and 2026-12-10 (v3.6, 34 profiles; see the 3.7 entry at the end). Limit text is matched in English only.
- v1.6/1.3.0 fixed the five big bugs of the 2026-12-04 review (tested with a simulated launcher client and jsdom pages, NOT real Chrome/Windows):
  1. Limit text inside chat text no longer closes Chrome (banner must be a short block starting with "You are out of ..."; chat reply / user message / code / typing box excluded). If the real banner does not start that way, the log line `limit-like text seen but it is not a banner` shows it: READ IT FIRST.
  2. Hand-opened claude.ai pages (no profile name) never close Chrome.
  3. Ping starts at once (no waiting for page load); late profiles are revived / closed (see above); `NO_EXTENSION_SECONDS` = 600 since 2.4, 300 since 3.3 (owner: "half") (180 s only for profiles the start-up check already found without the extension).
  4. (REMOVED in 2.9) Batch end with a "timeout"/"no extension" profile used to run `taskkill /IM chrome.exe`; Chrome has ONE process for all profiles, so it closed every Chrome window, including profiles left open on purpose. Now such profiles are only listed in the log (`left open without a proper finish`).
  5. Failed walks are logged as `PROBLEM:` and counted as `problem` (not `closed`).
- v1.7/1.3.1 fixed more from the same review (tested: launcher requests with a real local server, extension with jsdom pages; NOT real Chrome/Windows):
  - A "Try again"/"Retry" button is clicked only inside the paused/limit bar (no generic fallback). If the real "Try again" is NOT inside such a bar it will no longer be clicked: the `DIAG:` log lines show it.
  - `launcher.bat` tries `py`, then `python`.
  - launcher.py answers only requests with header `X-CLC: 1` (sent by background.js); OPTIONS and no-header requests get 403; no CORS header. Extension and launcher must be updated together.
  - Whole-page text is read once per second only when the page changed (5 s when idle).
- Known, NOT fixed yet: (a) page reload in the middle of a walk: (since 3.4 the walk resumes in the same tab and may reopen chat tabs; before that it was not resumed). Since 2.7 it is reported as `PROBLEM: not-started: this window already did its walk (page reloaded?)` (before 2.7 it was wrongly reported as ok); (b) logged-out profile (the page goes to /login) is reported as `PROBLEM` and closes at once; (c) English only ("View all", limit text): other languages need the real page texts first, not guessed; (d) a /new page WITHOUT a "View all" link (brand-new account with no chats, or a human-check page) waits up to `T.maxPage` = 600 s and holds its whole batch (owner chose long waits for slow internet; not changed). Found by code reading, NOT seen in a real log.
- 3.0: RAM limit `RAM_LIMIT_PERCENT` = 80 (owner, 2026-12-08; 3.6: now 70, plus CPU 70): before each batch `wait_for_ram()` waits while the PC memory is >= the limit and goes on below it; the launcher keeps running. Windows reads it with `GlobalMemoryStatusEx` (NOT yet run on a real PC; on Linux `/proc/meminfo`). If the memory is unreadable there is no waiting. The RAM does not fall by itself while profiles stay open.
- 2.9 RISK (told to the owner): with every profile left open (about 34 profiles x 2-3 tabs) the PC needs much more RAM than before. First real run decides whether a limit (e.g. max open profiles) is needed. Result counts in the FINISHED line: `open` = left open on purpose, `limit` = closed at the limit, `problem` / `no extension` = left open too.
- 2.8: `launcher.log` trims itself at every start (`LOG_KEEP_DAYS` = 3, `LOG_MAX_BYTES` = 1 MB; `trim_log()` in launcher.py). Older lines are gone, so send the owner's log soon after a run.
- 2.7: when a chat tab cannot be opened, the log now shows the browser's own reason (`could not open a chat tab: ...`). Before, only "only 0 of N chat tabs could be opened" was logged and the cause (see the 2026-12-04/05 logs) stayed unknown. READ THAT LINE FIRST if it appears.
- Covered windows (10 at once) may run slowly; check the log.

## Real Chrome test (2026-12-04, Windows, 10 profiles, extension 1.7)
- Launcher + extension talk correctly; every profile with the extension walked its chats and closed. Chat load 4-13 s (one 41 s), Continue clicks worked, "no Continue button" is normal for chats that are not paused.
- The limit banner WAS detected in real Chrome (2 of 10 profiles, closed itself within ~1 s): real text is "You are out of free messages(opens in new tab) until 2..." (the log keeps only up to the first digit after "until").
- The wait after the last click (launcher.py 1.3.2: 3 s; since 2.6 `WAIT_AFTER_CLICKS` = 2 s) is the owner's choice: chats are closed 3-6 s after Continue, so only profiles already at/near the limit show a LIMIT line.
- Before launcher 1.3.4 the start-up check wrongly said "NOT installed" for every profile (unpacked extensions have no stored manifest in Preferences); fixed in 1.3.4.
- Extension must be installed by hand in each profile (Load unpacked, same folder). Profiles without it wait up to 300 s (180 s if the start-up check already reported them) and show "no answer from the extension". Use `PROFILES` in launcher.py to run only the profiles that have it.

## Owner's rules for this section (said in chat)
- (2026-12-09) When the launcher is clicked: first CLOSE every Chrome that is already open (any number), then open the profiles from the start (3.1: `close_old_chrome()`; normal `taskkill /IM chrome.exe`, and after `CLOSE_WAIT_SECONDS` (60 s since 3.5) by force `/F /T`; setting `CLOSE_OLD_CHROME`). Risk: an unsaved page in an already-open Chrome is lost; a forced close can make Chrome offer to restore pages.
- (2026-12-09) 3.2 (owner: "fix both"): `close_old_chrome()` runs only after `find_chrome()` and `find_profiles()` succeeded. A list page that has no chats after the wait, or that was left for another page (login), ends the walk with `STOP:` -> `PROBLEM:` (was `ok` for 0 chats). A real 0-chat profile is therefore also reported as PROBLEM (stays open, harmless); `STOP` for it still needs the 300 s list wait.
- (2026-12-09) The first (main) tab opens claude.ai/chats directly. When all chat tabs are open and the work is done, the main tab closes itself: only the chat tabs stay (5 chats -> 5 tabs, not 6).
- (2026-12-09) Already built before (2.9), confirmed by the owner: after Continue / Try again, a profile whose limit is over closes itself; a profile not at the limit stays open. About 34-35 profiles may end with only 10-15 still open: this is fine.
- (2026-12-04; the "all at once" part was replaced on 2026-12-06, see below) Open every chat in a new tab, all at once. After a chat is checked its tab stays open. Gap between opening profiles: 2 s.
- (2026-12-06) CHANGED after the real logs (all-at-once in background tabs: 0 Continue clicks in 173 chats, load 52 s on average; one at a time: 17 clicks in 49 chats, load 6 s): chats now open one after another, each in front; tabs still stay open. `T.tabsAtOnce` in content.js raises the number again (3 was tested only with fake pages). Owner approved the change.
- Profiles launched one after another (2 s apart), maximized, in front. Batches of 3 (owner, 2026-12-07; was 10), no rounds.
- Limit message seen -> close that profile at once. No limit -> all clicks done, wait 2 s, then the NEXT batch starts and the profile STAYS OPEN (owner, 2026-12-08: he works in those profiles later; only the limit closes a profile; batches of 3 keep going).
- No extension popup / log UI. All logs in ONE file (`launcher.log`) that the owner can show to Claude.
- (owner, 2026-12-10, final) No zip at all: push the changed files straight to the repo; the owner takes them from there.
- Extension is installed by hand, once per profile (owner decided 2026-11-27). Do NOT build auto-loading from one folder.

## History of old problems (2026-11-27, ARCHIVE - mostly solved in 1.5-2.x; kept for the reasoning)
- Owner reports: the Continue / Try again click after the free limit "does not work at all" (also with extension 1.3 installed and enabled, screenshot of a paused chat).
  Cause not found: in a simulated copy of that page v1.3 did click. So v1.4 changes two things, tested only in the simulated page (jsdom), not in real Chrome:
  1. Button matching now uses the same rules as the old extension (name from text / aria-label / title, invisible characters ignored, limit text up to 12 levels above the button).
  2. Clicking sends pointer + mouse events and then click (old code sent a bare click only).
- Owner screenshot: "You are out of free messages until tomorrow at 12:50 AM" was not detected (the profile's windows did not close; the extension closes them itself, launcher not needed).
  v1.5: limit-text matching now ignores invisible characters (a simulated page with such characters was NOT detected before the fix, detected after). Not confirmed as the real cause.
  Not testable in the simulation: the text split over separate blocks (jsdom has no real innerText).
- Owner's sample video (claude_chat_continue_click_1.mp4) shows the wanted flow: /new -> "View all" -> open a chat -> "Continue" in the "Paused when your free usage ran out" bar -> chat runs -> "View all" -> next chat. It matches the walk above ("Extension flow").
- v1.4 also writes `DIAG:` lines to `launcher.log` when the limit text is on the page but no Continue button is found (lists the real buttons it sees). If the click still fails, READ THESE LINES FIRST: they show what the real page contains.
- Logs only reach `launcher.log` while `launcher.py` is running.
- Slow internet (v1.3): the walk waits for every chat and the chat list to load (up to 300 s since 2.4; first page, "View all" and the list up to 600 s); load times are logged ("loaded after N s").
- Slow internet (owner, 2026-12-07): wait until the window has really loaded. 2.4 raised: first page and list 60-90 -> 600 s, chat page 90 -> 300 s, group 180 -> 480 s, `NO_EXTENSION_SECONDS` 180 -> 600 (3.3: 300), `PROFILE_MAX_SECONDS` 15 -> 45 min, `BATCH_MAX_SECONDS` 25 -> 60 min. NOT tested on real slow internet.
- (Old note, done long ago: run with a small `BATCH_SIZE` and send `launcher.log`.)

## 1.8 test status
- Tested in real Chromium on Linux with the real extension + real launcher request handler against FAKE claude.ai pages: 4 and 20 chats (all clicked), limit in one chat (profile closed at once), 0 chats. Not tested on real claude.ai: whether background (hidden) tabs render the chat and the Continue bar, whether many Continues at once are accepted, and RAM use with 10 profiles. Next: run with `BATCH_SIZE = 2` and read `launcher.log`.
- Owner's 1.7 log (2026-12-04): profiles listed 1-4 chats each. In one chat "no Continue button" was logged and the watcher clicked "continue" 2 s later: the button can appear later than the 12 s search.
- Real run of 1.8 (2026-12-04 10:00 log): freshly installed profiles opened chat tabs; profiles that already had the extension logged `only 0 of N chat tabs could be opened`. Probable cause (NOT confirmed): Chrome kept the old background.js there; fix to try: press reload on chrome://extensions in those profiles. In the opened tabs the job found no Continue (once the watcher clicked it 4 s later); not yet explained.
- (owner, 2026-12-07) Faster Continue click and profile close, with the internet speed in mind (2.6): page/limit check every 0.5 s (was 1 s), chat tab checks every 0.3 s while loading, ping 1 s (was 2 s), launcher poll 1 s (was 2 s), close wait 2 s (was 3 s), /new page waits 1.5 s + 1 s (were 2.7 + 3.25 s). Everything still waits for the page itself (condition-based), so a slow connection is not rushed. Tested on fake pages in Chromium (fast / slow / no button / button stays); NOT on real claude.ai.
- (2026-12-09) 3.3 (owner): `NO_EXTENSION_SECONDS` 600 -> 300; walk only in the launcher-opened tab; windows in use (focused or trusted input in the last 10 min) are not closed at the limit (re-checked every 30 s); new windows minimized; Chrome no-slowdown flags; probe profile (see CHANGELOG, `PROBE_AFTER_SECONDS`/`PROBE_WAIT_SECONDS` = 90, a guess). Tested only on fake pages + a simulation of the batch loop, NOT on real Windows/claude.ai. Known: a focused window that stays focused while the owner is away is also kept at the limit.
- (2026-12-10) 3.4: fixed 4 bugs from the v3.2 bug report (checked by code + fake pages): watcher no longer presses icon-only "Retry" or buttons in chat text; click log shows real names; interrupted walk resumes in the same tab (may reopen chat tabs); late answer -> `late` in summary. Still not tested on real Windows/claude.ai.
- (2026-12-10) 3.5: deep check of 3.3/3.4 found that merged 3.3 had lost commit 3e57120 (3 limit texts, restore-bubble flag, 60 s close wait) and that minimized windows + background chat tabs contradict the 2026-12-06 real logs (0 clicks in 173 chats). Both fixed; MINIMIZE_NEW_WINDOWS is now false until a real test. Known: a window the owner uses in a non-claude.ai tab and then leaves is closed at the next limit resend.
- (2026-12-10) 3.6 (owner): RAM limit 80 -> 70 and a new CPU limit 70 (average of the last 5 s). Launcher: `load_busy()`, `wait_for_ram()` now waits for RAM or CPU; `/gate` endpoint; extension asks `/gate` before each chat tab group and waits while "wait". CPU on Windows via `GetSystemTimes` (not run on real Windows); on Linux `/proc/stat`. Unreadable -> no waiting.
- (2026-12-10) 3.7: FIRST REAL LOG (v3.6 on the owner's Windows PC, 34 profiles). Worked: RAM gate (2 waits of ~2 min, then went on by itself), 20+ profiles closed themselves at the limit (new texts seen: "You hit your 5-hour message limit", "Usage limit reached", "Your free messages return tomorrow"), many Continue / Try again clicks. Problems found: (1) the run never finished: batch 10 waited ~56 min for Profile 29 (hello, one chat tab opened, then total silence) and 4 profiles were never opened; cause of its silence unknown. Root bug: `PROFILE_MAX_SECONDS` was only checked when a ping arrived, so a silent profile was never timed out. Fixed: the batch loop now marks a profile `stuck` after `PROFILE_SILENT_SECONDS` (600) without any ping, or after `PROFILE_MAX_SECONDS`; it stays open and counts as `late` if it answers later. (2) Profile 23: a chat tab did not load in 480 s (STOP), next batch 8 min late; not changed. (3) "first tab (chat list) closed" appeared 6-7 times in one second for Default/Profile 2/Profile 4/Profile 11 etc.; each line = one real `tabs.remove`, but only the list tab should close. Cause NOT known: 3.7 only logs the page path and the number of tabs left (a `/chat/...` path in that line would prove chat tabs are being closed). (4) Most Continue clicks came from the late watcher, not the chat job (job leaves after 6 s with "no Continue button"); not changed. Not tested on real Windows; the silence logic was tested with a simulation only.
- (2026-12-11) 3.8: first log with 3.7 (29 profiles): 4 profiles lacked the extension at start (16, 17, 20, 25): the 90 s test-profile rule and the `late` counting worked. Profile 21: chat tab opened, then silence (same pattern as Profile 29 on 2026-12-10; the log ended before STUCK/STOP could show). Profiles 18 and 22 printed the OLD `first tab (chat list) closed` text while `walk started` said v3.7 = new manifest + old background.js. Owner's extension folder on his PC: `D:\PROJECT\Chrome Manager\extension`. 3.8 adds self-reload (`selfCheck()` in background.js, alarm every minute, permission `alarms`): the extension reads its own manifest.json from disk and calls `chrome.runtime.reload()` when the version differs, never while the first tab pinged in the last 2 min, max 3 reloads per 30 min. The loop guard was NOT run in a real browser (test blocked), only read.
