# Section 1: Claude Limit Closer - notes (extension v1.8, launcher.py v1.3.5)

Shared rules (how to work in this repo, how to talk to the owner): `../NOTES.md`. File paths below are relative to this folder.

## What it does
~35 Chrome profiles are logged in to claude.ai. The tool opens them in batches of 10,
continues paused chats, and closes each profile when the free limit is hit.

## Division of work (decided by the owner)
- `extension/` acts like a human (as in the owner's video) and closes the profile's Chrome
  when the limit / reset-time message shows ("You are out of free messages until ...").
- `launcher.py` does everything else: opens profiles (10 at a time, then the next 10,
  no rounds), keeps time, writes `launcher.log` (one file), starts the next batch.

## Extension flow (timings measured from the owner's video)
1. Page fully loaded -> wait 2.7 s -> click "View all".
2. Chat list: wait 3.25 s (first) / 2.5 s (later) -> click a chat (max 20 chats, in order).
3. Chat opened -> stay until it has loaded (title changed + page text unchanged for 3 s; up to 90 s; slow internet) -> wait 1 s -> click "Continue" (up to 12 s search). Load time of every chat is written to the log.
4. After Continue -> wait 6.75 s -> click "View all" again -> next chat.
5. Last chat done -> launcher waits 3 s (`WAIT_AFTER_CLICKS`) -> tells extension to close Chrome.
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

## v1.8 / 1.3.5: one tab per chat (owner request 2026-12-04, NOT yet tested in real Chrome)
- Main tab (/new -> View all -> chat list) reads up to 20 chat links and asks background.js (`openChats`) to open ALL of them at once as background tabs right beside it, with `#cm=<profile>&child=<i>-<n>` in the address. The main tab stays in front.
- Each chat tab (`CHILD`): waits until the chat has loaded, waits 1 s, looks up to 12 s for Continue, clicks it, checks again after 3 s, then sends `chatDone` (stored per tab in chrome.storage.session). Chat tabs do not ping launcher.py and are not closed by the extension.
- Main tab polls `chatsStatus` every 2 s (a chat tab the person closed counts as finished); all done -> `walk finished` -> ping done -> launcher waits 3 s -> close. Max wait 240 s, then `PROBLEM: N of M chat tabs did not finish`.
- Limit text in ANY tab (they all carry the profile name) closes the whole profile at once.
- launcher.py: LAUNCH_GAP 4 -> 2 s.
- Owner chose: all tabs at once (not one by one), chat tabs stay open, 2 s between profiles.
- Risks to check in the log: (1) up to 20 tabs x 10 profiles = 200 tabs open at once -> slow computer / slow internet; (2) background tabs may load slower or not render until focused (watch `loaded after N s` and `NOT loaded`); (3) 240 s cap may be too short for slow internet. If problems: reduce the 20-chat limit (`slice(0, 20)` in content.js) or open in groups.

## Real Chrome test (2026-12-04, Windows, 10 profiles, extension 1.7)
- Launcher + extension talk correctly; every profile with the extension walked its chats and closed. Chat load 4-13 s (one 41 s), Continue clicks worked, "no Continue button" is normal for chats that are not paused.
- The limit banner WAS detected in real Chrome (2 of 10 profiles, closed itself within ~1 s): real text is "You are out of free messages(opens in new tab) until 2..." (the log keeps only up to the first digit after "until").
- The 3 s wait after the last click (launcher.py 1.3.2) is the owner's choice: chats are closed 3-6 s after Continue, so only profiles already at/near the limit show a LIMIT line.
- Before launcher 1.3.4 the start-up check wrongly said "NOT installed" for every profile (unpacked extensions have no stored manifest in Preferences); fixed in 1.3.4.
- Extension must be installed by hand in each profile (Load unpacked, same folder). Profiles without it wait 180 s and show "no answer from the extension". Use `PROFILES` in launcher.py to run only the profiles that have it.

## Owner's rules for this section (said in chat)
- Profiles opened one at a time, maximized, in front. Batches of 10, no rounds.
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
