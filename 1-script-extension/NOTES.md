# Section 1: Claude Limit Closer - notes (extension v1.9, launcher.py v1.4.0)

Shared rules (how to work in this repo, how to talk to the owner): `../NOTES.md`. File paths below are relative to this folder.

## What it does
~35 Chrome profiles are logged in to claude.ai. The tool opens them in batches of 10,
continues paused chats, and closes each profile when the free limit is hit.

## Division of work (decided by the owner)
- `extension/` acts like a human (as in the owner's video) and closes the profile's Chrome
  when the limit / reset-time message shows ("You are out of free messages until ...").
- `launcher.py` does everything else: opens profiles (10 at a time, then the next 10,
  no rounds), keeps time, writes `launcher.log` (one file), starts the next batch.

## Extension flow (1.8)
1. First tab: page fully loaded -> wait 2.7 s -> click "View all" -> chat list: wait 3.25 s and until the list is stable.
2. All listed chats (max 20) are opened AT ONCE, each in its own background tab (`openTabs` in background.js). The address carries `#cm=<profile>&job=<run>.<n>.<total>`.
3. Each chat tab: wait until loaded (up to 90 s) -> 1 s -> "Continue" (up to 12 s search) -> after the click 6.75 s, click again if still there -> report `jobDone`. Chat tabs do not ping the launcher; they stay open.
4. First tab waits until all tabs reported (max 180 s, else `PROBLEM:`) -> launcher waits 3 s (`WAIT_AFTER_CLICKS`) -> extension closes all windows of the profile.
Limit message seen at any time -> close the profile's windows immediately (only in a tab opened by launcher.py, i.e. one that has a profile name, and only if launcher.py answered).
The walk ends with a status (`ok` / `limit` / reason it stopped / `not-started: ...`) that is sent with every ping; launcher.py logs `PROBLEM:` for anything but ok/limit.
Waiting is done by background.js (covered windows slow down page timers).

## How the two talk
Launcher opens `https://claude.ai/new#cm=<profile>`; the extension reads the profile
name from the address and talks to `http://127.0.0.1:8765` (/ping, /limit, /log). /ping carries `done` and `status`. A profile that launcher.py already finished and that still pings gets `close`; a profile marked "no extension" that answers later in the SAME batch is revived ("extension answered late").

## Install / run
Load `extension/` in every profile (same folder for all; after replacing its files, the log line `walk started (extension vX)` shows which version really ran) (chrome://extensions -> Developer mode -> Load unpacked).
Remove the old claude_background_continue extension (double clicks). Close Chrome, then double-click `launcher.bat` (it runs `py launcher.py` in its own folder and keeps the window open so errors stay visible; same `py` command the old .bat used).
First test with `BATCH_SIZE = 2` in launcher.py, then send `launcher.log` for review.

## Status / known risks
- `launcher.bat` was written from the old .bat's pattern and not run on Windows yet. Not yet tested in real Chrome. Limit text is matched in English only.
- v1.6/1.3.0 fixed the five big bugs of the 2026-12-04 review (tested with a simulated launcher client and jsdom pages, NOT real Chrome/Windows):
  1. Limit text inside chat text no longer closes Chrome (banner must be a short block starting with "You are out of ..."; chat reply / user message / code / typing box excluded). If the real banner does not start that way, the log line `limit-like text seen but it is not a banner` shows it: READ IT FIRST.
  2. Hand-opened claude.ai pages (no profile name) never close Chrome.
  3. Ping starts at once (no waiting for page load); late profiles are revived / closed (see above); `NO_EXTENSION_SECONDS` = 180.
  4. Batch end with a "timeout"/"no extension" profile -> launcher runs `taskkill /IM chrome.exe` (normal close, not forced). Chrome has ONE process for all profiles, so this closes every Chrome window; it runs only in that bad case. Not run on Windows yet.
  5. Failed walks are logged as `PROBLEM:` and counted as `problem` (not `closed`).
- v1.7/1.3.1 fixed more from the same review (tested: launcher requests with a real local server, extension with jsdom pages; NOT real Chrome/Windows):
  - A "Try again"/"Retry" button is clicked only inside the paused/limit bar (no generic fallback). If the real "Try again" is NOT inside such a bar it will no longer be clicked: the `DIAG:` log lines show it.
  - `launcher.bat` tries `py`, then `python`.
  - launcher.py answers only requests with header `X-CLC: 1` (sent by background.js); OPTIONS and no-header requests get 403; no CORS header. Extension and launcher must be updated together.
  - Whole-page text is read once per second only when the page changed (5 s when idle).
- Known, NOT fixed yet: (a) page reload in the middle of a walk: the walk is not resumed; it is reported as `PROBLEM: not-started: page is ...` and the remaining chats are skipped; (b) logged-out profile is reported as `PROBLEM` (not counted as closed) but still closes after 3 s; (c) English only ("View all", limit text): other languages need the real page texts first, not guessed.
- Covered windows (10 at once) may run slowly; check the log.

## Real Chrome test (2026-12-04, Windows, 10 profiles, extension 1.7)
- Launcher + extension talk correctly; every profile with the extension walked its chats and closed. Chat load 4-13 s (one 41 s), Continue clicks worked, "no Continue button" is normal for chats that are not paused.
- The limit banner WAS detected in real Chrome (2 of 10 profiles, closed itself within ~1 s): real text is "You are out of free messages(opens in new tab) until 2..." (the log keeps only up to the first digit after "until").
- The 3 s wait after the last click (launcher.py 1.3.2) is the owner's choice: chats are closed 3-6 s after Continue, so only profiles already at/near the limit show a LIMIT line.
- Before launcher 1.3.4 the start-up check wrongly said "NOT installed" for every profile (unpacked extensions have no stored manifest in Preferences); fixed in 1.3.4.
- Extension must be installed by hand in each profile (Load unpacked, same folder). Profiles without it wait 180 s and show "no answer from the extension". Use `PROFILES` in launcher.py to run only the profiles that have it.

## Owner's rules for this section (said in chat)
- (2026-12-04) Open every chat in a new tab, all at once. After a chat is checked its tab stays open. Gap between opening profiles: 2 s.
- Profiles launched one after another (2 s apart), maximized, in front. Batches of 10, no rounds.
- Limit message seen -> close that profile at once. No limit -> all clicks done, wait 3 s (owner changed 10 -> 3 on 2026-12-04), close.
- No extension popup / log UI. All logs in ONE file (`launcher.log`) that the owner can show to Claude.
- Send only changed files, not the whole zip. Final package name: ClaudeLimitCloser-vX.Y.zip.
- Extension is installed by hand, once per profile (owner decided 2026-11-27). Do NOT build auto-loading from one folder.

## Current problems (2026-11-27)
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
- Slow internet (v1.3): the walk waits for every chat and the chat list to load (up to 90 s); load times are logged ("loaded after N s").
- Open: a profile has a 15-minute cap in launcher.py (`PROFILE_MAX_SECONDS`); with very slow internet a profile may be closed before all chats are done. Owner has not asked to change it.
- Next check: owner runs `launcher.bat` with `BATCH_SIZE = 2` and sends `launcher.log`.

## 1.8 test status
- Tested in real Chromium on Linux with the real extension + real launcher request handler against FAKE claude.ai pages: 4 and 20 chats (all clicked), limit in one chat (profile closed at once), 0 chats. Not tested on real claude.ai: whether background (hidden) tabs render the chat and the Continue bar, whether many Continues at once are accepted, and RAM use with 10 profiles. Next: run with `BATCH_SIZE = 2` and read `launcher.log`.
- Owner's 1.7 log (2026-12-04): profiles listed 1-4 chats each. In one chat "no Continue button" was logged and the watcher clicked "continue" 2 s later: the button can appear later than the 12 s search.
- Real run of 1.8 (2026-12-04 10:00 log): freshly installed profiles opened chat tabs; profiles that already had the extension logged `only 0 of N chat tabs could be opened`. Probable cause (NOT confirmed): Chrome kept the old background.js there; fix to try: press reload on chrome://extensions in those profiles. In the opened tabs the job found no Continue (once the watcher clicked it 4 s later); not yet explained.

## Real run of 1.9 / launcher 1.4.0 (2026-12-04 and 2026-12-05, owner's launcher.log, Windows, 34 profiles)
- Source of the code: owner's Drive folder `1-script-extension` (identical to branch `work/section1-parallel-tabs`); this replaced the section 1 files of main (1.8) on 2026-12-05. The Drive copies of NOTES/README/CHANGELOG/VERSION/blueprint were older (1.7); the docs here were brought up to 1.9.
- `STOP: only 0 of N chat tabs could be opened` appeared 27 times (1.8 + 1.9), mostly the same profiles again and again (Profile 1, 2, 3, 6, 16 in both 2026-12-05 / 2026-12-04 evening runs). The log line is written within the same second as `found N chats`, so `openTabs` answered at once with 0: the real error of `chrome.tabs.create` is swallowed (`() => 0` in background.js) and NOT in the log. Next step: log the real error and retry / open the tabs one by one.
- Continue: 0 walk clicks in 1.8/1.9 (1.7 had 17); 57x `no Continue button`; 3 late `clicked "continue" (watcher)` lines (Profile 6 in 1.7, Profile 19 and 14 in 1.9) show the button can appear after the 12 s search. Profile 14's click came in the same second as `closing`.
- Chat load in background tabs is slow: 35x 40 s or more, 5x `NOT loaded after 90 s` (1.7 sequential: 4-13 s). 10 profiles x up to 20 tabs at once is the probable cause (not confirmed).
- 13 profiles without the extension (20, 21, 23, 24, 25, 27, 28, 29, 30, 32, 35, 36, 38) cost 180 s each batch; `found 0 chats` in Profile 22 and Profile 4.
- Limit banner detection and self-closing still work (Profile 1, 2, 3, 6, 9).
