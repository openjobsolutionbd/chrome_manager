# launcher.py (v3.47)  -  opens Chrome profiles one after another (BATCH_SIZE = 1; 3 = old batches of 3); waits longer only when the internet is slow.
# The extension (claude_limit_closer) does the clicking and closes a profile's Chrome ONLY when
# the limit message shows (2.9: a profile that is not at the limit stays OPEN for the owner). This script opens profiles, keeps time, writes ONE
# log file, and opens the next batch when the current batch is finished.
import os, sys, re, json, time, subprocess, threading, socket, queue
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote

VERSION = "3.47"  # the extension's background script sends its own number with each ping; a different one is written to the log
# ---------------- settings ----------------
BATCH_SIZE = 1             # profiles opened together. 3.18 (owner, 2026-12-13): ONE profile, checked fast, then the next (was 3)
WAIT_AFTER_CLICKS = 0      # all chats / Continue clicks finished -> wait this many seconds -> profile counts as done and the next one may start (2.9: the profile is NOT closed; 3.18: 2 -> 0, owner: no waiting)
LAUNCH_GAP = 0.5           # seconds between opening two profiles (3.18: 2 -> 0.5)
NO_EXTENSION_SECONDS = 300 # 3.3 (was 600): slow internet: wait this long for the page to start before calling the extension missing
PROBE_AFTER_SECONDS = 90   # 3.3: the last profile(s) of a batch have not answered for this long -> open ONE profile of the next batch as a test
PROBE_WAIT_SECONDS = 90    # 3.3: how long the test profile gets to answer (answers = the internet is fine, only the stuck profile is slow)
NO_EXTENSION_KNOWN_SECONDS = 180  # profiles the start-up check already found WITHOUT the extension: do not hold the batch
PROFILE_MAX_SECONDS = 45 * 60
PROFILE_SILENT_SECONDS = 10 * 60  # 3.7: a profile that has said hello but sends NO ping for this long is dead or stuck (the first tab pings every second, at worst once a minute) -> left open, the batch goes on
BATCH_MAX_SECONDS = 60 * 60
if BATCH_SIZE == 1:
    # WARNING: with BATCH_SIZE = 1 the four numbers below REPLACE the values set above (NO_EXTENSION_SECONDS, NO_EXTENSION_KNOWN_SECONDS, PROFILE_SILENT_SECONDS,
    # PROFILE_MAX_SECONDS). To change them, change them HERE; the lines above have no effect while BATCH_SIZE is 1.
    # 3.18: with ONE profile at a time a silent profile would hold up everything behind it (before: 3 waited together). So it is given up sooner;
    # it stays open and its work goes on by itself, and if it answers later it counts as "late" (nothing is lost, only the waiting is).
    NO_EXTENSION_SECONDS = NO_EXTENSION_KNOWN_SECONDS = 90
    PROFILE_SILENT_SECONDS = 120
    PROFILE_MAX_SECONDS = 5 * 60
NET_SLOW_MS = 1500         # 3.19 (owner: fast, wait longer ONLY when the internet is slow): connect to claude.ai slower than this (or no connect) = slow internet
NET_SLOW_EXTRA_SECONDS = 90  # 3.19: a profile that is about to be given up gets this much more time, once, if the internet is slow
REMEMBER_RESET_TIMES = True  # 3.19 (owner): a profile that is waiting for its limit reset is NOT opened again when the launcher is started anew; its time is kept in reset_plan.json
PORT = 8765
URL = "https://claude.ai/chats"  # 3.1: the first tab opens the chat list directly (before: /new + "View all")
PROFILES = []              # empty = all profiles found in Chrome; or e.g. ["Default", "Profile 1"]
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "launcher.log")
PLAN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reset_plan.json")  # 3.19: profile -> when it is opened again (survives a restart of the launcher)
PROBLEM_FILE = None        # 3.20: None = problems.log next to launcher.log. It holds only the problem lines of launcher.log (the "problem diary"), so one small file is enough for a diagnosis
PROBLEM_DIARY = True       # 3.20 (owner): False = no diary file at all
PROBLEM_KEEP_DAYS = 14     # 3.20: diary lines older than this are deleted (at start and when the file gets big)
PROBLEM_MAX_BYTES = 300_000  # 3.20: the diary is cut to its newest part when it is bigger than this
PROBLEM_REPEAT_SECONDS = 300  # 3.20: the same problem line of the same profile is written only once per this many seconds
PROBLEM_MARKERS = (        # 3.20: a log line that contains one of these also goes into the diary
    "PROBLEM:", "STUCK", "STOP:", "TIMEOUT", "GIVING UP", "no answer from the extension", "extension answered late",
    "Text seen:", "not a banner", "DIAG:", "Windows refused", "focus guard could not start", "could not open a chat tab",
    "NOT loaded", "NOT installed", "PC check", "limit-like text",
    "FINISHED", "CHECK these profiles", "left open without a proper finish",  # the launcher's own summary of a run
    "will be opened again", "opened again after the limit reset",  # reset plan and its result
    "ping silent",  # 3.21: the extension's diagnosis line when the first tab stops pinging
    "OLD background script",  # 3.42: a profile whose extension still runs an older background script
    "owner kept working",  # 3.22: a profile was opened although the owner was still typing (IDLE_MAX_WAIT_SECONDS passed)
)
LOG_KEEP_DAYS = 3          # 2.8: at every start, log lines older than this many days are deleted
LOG_MAX_BYTES = 1_000_000  # 2.8: and the log is cut to its newest ~1 MB if it is still bigger
RAM_LIMIT_PERCENT = 80     # 3.37 (owner, 2026-12-27: 70 -> 80, waits of up to 41 min). 3.0: PC memory (RAM) used at or above this -> do NOT open the next batch, wait until it is below (3.6: 80 -> 70, owner)
CPU_LIMIT_PERCENT = 70     # 3.6 (owner): processor use (average of the last CPU_AVG_SECONDS) at or above this -> same waiting, so the PC does not get slow or hang
CPU_AVG_SECONDS = 5        # 3.6: one short CPU spike must not stop the work, so the average of the last seconds counts
RAM_CHECK_SECONDS = 5      # 3.0: how often to look at the RAM while waiting
RAM_LOG_SECONDS = 60       # 3.0: how often the waiting is written to the log
FOCUS_GUARD = True         # 3.9 (owner): a Chrome window opened by this launcher must not take the front from the window you are working in (Windows only; set False to switch off)
FOCUS_GUARD_SECONDS = 60   # 3.9: after a launch the guard watches this long for the new window grabbing the front (3.26: 30 -> 60, a slow PC may open the window late)
FOCUS_GUARD_FIRST = 30     # 3.9: ... and only a window that is less than this many seconds old counts as "just opened" (3.26: 6 -> 30, owner 2026-12-20: a new profile window came to the front and STAYED there; Chrome can raise its window again a few seconds after it opened)
FOCUS_GUARD_MAX_RETURNS = 2  # 3.26: if you go back to a new window (it comes to the front again) this many times AFTER it was given back, it is yours and the guard leaves it alone
FOCUS_GUARD_REVISIT_SECONDS = 15  # 3.26: ... a window that comes to the front again within this many seconds of being given back is Chrome raising it once more, NOT you: that never counts, it is given back again. (3.27: 5 -> 15. Real 3.26 log 00:14:52-00:15:07: Chrome raised Profile 5's window again 8 s and 15 s after the launch (its chat tabs opened), the guard counted these as "you went back", and left the window in front.)
FOCUS_GUARD_MAX_TRIES = 30   # 3.26: ... and when Windows refuses, the guard tries at most this many times (about 3 s) per window, then it stops and writes it to the log (before: it tried without end, with an Alt-key tap every time)
RELAUNCH_CHECK_SECONDS = 15  # 3.28: a launched profile that has not answered after this long AND no chrome.exe runs at all (Chrome quit while it was starting) is launched once more
MIN_LAUNCH_SPACING = 4     # 3.26: at least this many seconds between two profile launches, whoever starts them (the main list and the limit-reset re-opening used to open two profiles in the same second)
WAIT_FOR_IDLE = True       # 3.22 (owner): a profile is opened only while you are NOT typing / moving the mouse (Windows only). A new Chrome window takes the front and would catch your keystrokes. False = old behaviour (open at once; the focus guard brings your window back afterwards)
IDLE_SECONDS = 15          # 3.22: "not working" = no keyboard / mouse input for this many seconds
IDLE_MAX_WAIT_SECONDS = 60  # 3.25 (was 10 * 60, owner 2026-12-19: one profile waited 512 s while he worked): if you never stop, the profile is opened anyway after this long (the tool must not wait for ever)
IDLE_POLL_SECONDS = 0.5    # 3.22: how often the last-input time is looked at while waiting
RESET_EXTRA_SECONDS = 5 * 60      # 3.13 (owner): a profile that hit the limit is opened again at its reset time PLUS this much
RESET_MAX_TRIES = 12              # 3.13: after this many failed re-openings of one profile the launcher gives up on it (logged)
RESET_FALLBACK_SECONDS = 30 * 60  # 3.34 (owner, 2026-12-25; was 5 h): no readable reset time in the text -> open again after this long and look (logged)
STAY_ALIVE_AFTER_FINISH = True    # 3.15: after the last batch the launcher keeps running (a profile left open can hit the limit hours later and must be opened again after its reset). Close its window to stop it.
RESET_WATCH_SECONDS = 45 * 60     # 3.13: a re-opened profile that neither finishes nor reports the limit for this long counts as failed (3.33: tried again, not dropped)
# 3.33 (owner, 2026-12-25: no profile may be missed): a profile that did not answer / did not finish is opened again. NEVER given up.
RETRY_FAILED_SECONDS = 5 * 60       # first retry after this long; doubled after every further failure ...
RETRY_FAILED_MAX_SECONDS = 60 * 60  # ... up to this long (a profile that is not logged in must not open every 5 minutes for ever)
CLOSE_OLD_CHROME = True    # 3.1: at start, close every Chrome that is already open (all profiles), then open the profiles fresh
CLOSE_WAIT_SECONDS = 60    # 3.1: how long to wait for Chrome to close by itself before it is closed by force
# 3.3: Chrome slows down windows that are covered or minimized (timers, priority). The first Chrome that starts decides this for
# every profile, so these flags go on every launch; they only count when this launcher started Chrome (close_old_chrome ran first).
CHROME_NO_SLOWDOWN = [
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
    "--disable-features=CalculateNativeWinOcclusion",
    "--hide-crash-restore-bubble",  # 3.5: no "Restore pages? Chrome didn't shut down correctly" after a forced close
]
# ------------------------------------------

state = {}
known_missing = set()   # profiles the start-up check found without the extension
last_refused = 0        # time of the last "refused request" log line
current_batch = set()   # profiles of the batch that is running now
late_limits = []        # profiles that were left open and hit the limit later (they closed themselves)
reset_due = {}          # 3.13: profile -> {"at": when to open it again, "tries": failed re-openings so far, "reopened_at": set while a re-opened profile is being watched}
lock = threading.Lock()


# 3.45: on Windows a click inside the black window can start "Select" mode, and then every print() waits until a key is pressed:
# the whole launcher stood still. So the window is written by its own thread; launcher.log is written first and never waits.
_console = queue.Queue()


def _console_writer():
    while True:
        line = _console.get()
        try:
            print(line, flush=True)
        except Exception:
            pass
        _console.task_done()


threading.Thread(target=_console_writer, daemon=True).start()


def console_drain(seconds=3):
    """Before the program ends: give the window a moment to show the last lines."""
    end = time.time() + seconds
    while _console.unfinished_tasks and time.time() < end:
        time.sleep(0.05)


def log(p, msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{p or '-'}] {msg}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    diary(line, msg)
    _console.put(line)


def problem_path():
    return PROBLEM_FILE or os.path.join(os.path.dirname(LOG_FILE), "problems.log")


_diary_lock = threading.Lock()  # its own lock (NOT `lock`: log() is also called while `lock` is held)
_diary_seen = {}                # (profile text, start of message) -> time it was last written


def diary(line, msg, force=False):
    """3.20: copies problem lines (see PROBLEM_MARKERS) of launcher.log into problems.log, the same text, so the owner can hand
    over this one small file. Never changes anything else; any error here is swallowed, the launcher must not notice it."""
    try:
        if not PROBLEM_DIARY:
            return
        if not force and not any(m in msg for m in PROBLEM_MARKERS):
            return
        now = time.time()
        key = line[20:] if not force else None  # time stamp cut off: exactly the same text again within a short time is not written twice
        with _diary_lock:
            if key is not None:
                if now - _diary_seen.get(key, 0) < PROBLEM_REPEAT_SECONDS:
                    return
                _diary_seen[key] = now
                if len(_diary_seen) > 500:
                    _diary_seen.clear()
            with open(problem_path(), "a", encoding="utf-8") as f:
                f.write(line + "\n")
            if os.path.getsize(problem_path()) > PROBLEM_MAX_BYTES:
                trim_problems()
    except Exception:
        pass


def trim_problems():
    """3.20: keeps problems.log small: drops lines older than PROBLEM_KEEP_DAYS, then keeps only the newest PROBLEM_MAX_BYTES * 2/3.
    A failure here leaves the file as it is."""
    try:
        if not os.path.exists(problem_path()):
            return
        with open(problem_path(), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        cutoff = time.time() - PROBLEM_KEEP_DAYS * 86400
        keep, ok = [], True
        for ln in lines:
            try:
                ok = time.mktime(time.strptime(ln[:19], "%Y-%m-%d %H:%M:%S")) >= cutoff
            except ValueError:
                pass  # a line without a time stamp stays with the line before it
            if ok:
                keep.append(ln)
        limit = PROBLEM_MAX_BYTES * 2 // 3 if sum(len(x.encode("utf-8")) + 1 for x in keep) > PROBLEM_MAX_BYTES else PROBLEM_MAX_BYTES
        size, start = 0, len(keep)
        while start > 0 and size + len(keep[start - 1].encode("utf-8")) + 1 <= limit:
            start -= 1
            size += len(keep[start].encode("utf-8")) + 1
        keep = keep[start:]
        if len(keep) == len(lines):
            return
        tmp = problem_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(keep) + ("\n" if keep else ""))
        os.replace(tmp, problem_path())
    except Exception:
        pass


def trim_log():
    """2.8: keep launcher.log small. Runs once at start-up: drops lines older than LOG_KEEP_DAYS
    and, if the file is still bigger than LOG_MAX_BYTES, keeps only its newest lines. A failure here
    never stops the launcher (the log just stays as it is)."""
    try:
        if not os.path.exists(LOG_FILE):
            return
        with open(LOG_FILE, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        cutoff = time.time() - LOG_KEEP_DAYS * 86400
        keep, ok = [], True
        for ln in lines:
            try:
                ok = time.mktime(time.strptime(ln[:19], "%Y-%m-%d %H:%M:%S")) >= cutoff
            except ValueError:
                pass  # a line without a time stamp stays with the line before it
            if ok:
                keep.append(ln)
        size, start = 0, len(keep)
        while start > 0 and size + len(keep[start - 1].encode("utf-8")) + 1 <= LOG_MAX_BYTES:
            start -= 1
            size += len(keep[start].encode("utf-8")) + 1
        keep = keep[start:]
        if len(keep) == len(lines):
            return
        tmp = LOG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(keep) + ("\n" if keep else ""))
        os.replace(tmp, LOG_FILE)
    except Exception:
        pass


_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
# keyword, then optional "tomorrow" / weekday / "Dec 12", then the time. No word boundary after am/pm on purpose: the real page text
# has no space before the next word ("until 9:50 PMUpgrade...", 2026-12-12 log).
# 3.47: weekdays also in short form ("Thu"), "on Thursday", and weekday + date together ("Thursday, January 7 at ..."): these were read as TODAY.
_WDAY = r"(?:mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)\b\.?"
_MDAY = r"(" + "|".join(_MONTHS) + r")[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
_AT_TIME = re.compile(r"\b(?:until|at|returns?|resets?)\s+(?:on\s+)?(?:(tomorrow)\s*,?\s*(?:at\s+)?)?(?:(" + _WDAY + r")\s*,?\s*(?:at\s+)?)?(?:" + _MDAY + r"\s*,?\s*(?:at\s+)?)?(\d{1,2})(?::(\d{2}))?\s*(?:([ap])\.?\s*m)?")
# 3.27: the weekly-limit text puts the date AFTER the time: "It resets at 9:00 AM on Dec 24, or you can upgrade" (real log 2026-12-19: it was read as "today 9:00 AM"
# and the profile was re-opened a few days too early, again and again). Read only right behind the time, only with "on".
_ON_DATE = re.compile(r"^\s*,?\s*on\s+(?=\w)(" + _WDAY + r")?\s*,?\s*(?:" + _MDAY + r")?")
_IN_TIME = re.compile(r"\bin\s+(?:(\d+)\s*(?:hours?|hrs?|h)\b)?\s*(?:and\s+)?(?:(\d+)\s*(?:minutes?|mins?|m)\b)?")


def parse_reset(text, now):
    """3.13/3.16: the reset time written in a limit message, as a local datetime (None if the text has no readable time).
    Real page texts (launcher.log 2026-12-12): "You are out of free messages(opens in new tab) until 9:50 PMUpgradeClaude is AI...",
    "... until tomorrow at 12:30 AMUpgrade...", "... until Dec 12 at 8:00 PMUpgrade...", "Your free messages return tomorrow at 3:10 AM, or keep going now with".
    Also read: "resets at 7:00 PM", "return at 14:30", "until Sunday at 3:00 AM", "resets in 2 hours 30 minutes".
    Anything else (e.g. "Usage limit reached") -> None (the caller then guesses 5 hours)."""
    t = " ".join(str(text or "").lower().split())
    pos = 0
    while True:
        m = _AT_TIME.search(t, pos)
        if not m:
            break
        pos = m.end()
        tom, wday, mon, mday, hh, mm, ap = m.group(1), m.group(2), m.group(3), m.group(4), int(m.group(5)), m.group(6), m.group(7)
        if not (ap or mm is not None):
            continue  # a bare number ("resets at 2") is not a time
        if not (tom or wday or mon):
            d = _ON_DATE.match(t[m.end():])  # 3.27: "... at 9:00 AM on Dec 24" / "... at 9:00 AM on Sunday"
            if d:
                wday, mon, mday = d.group(1), d.group(2), d.group(3)
        if ap:
            if not 1 <= hh <= 12:
                return None
            hh = hh % 12 + (12 if ap == "p" else 0)
        if hh > 23 or (mm is not None and int(mm) > 59):
            return None
        when = now.replace(hour=hh, minute=int(mm or 0), second=0, microsecond=0)
        if mon:
            try:
                when = when.replace(month=_MONTHS.index(mon) + 1, day=int(mday))
            except ValueError:
                return None
            if when < now - timedelta(days=180):
                when = when.replace(year=when.year + 1)
            elif when > now + timedelta(days=180):
                when = when.replace(year=when.year - 1)  # 3.45: "Dec 31" read on 1 January was planned a whole year ahead
        elif tom:
            when += timedelta(days=1)
        elif wday:
            ahead = ([d[:3] for d in _DAYS].index(wday[:3]) - now.weekday()) % 7
            when += timedelta(days=ahead if ahead or when > now else 7)
        return when
    for m in _IN_TIME.finditer(t):
        if m.group(1) or m.group(2):
            return now + timedelta(hours=int(m.group(1) or 0), minutes=int(m.group(2) or 0))
    return None


def plan_retry(p, why):
    """3.33: the profile failed: put it on the list of profiles to open again. Called with the lock held. The entry is removed only when
    the profile finishes well or reports the limit (then the limit time replaces it)."""
    e = reset_due.get(p)
    if e and not e.get("reopened_at"):
        return
    fail = (e.get("fail", 0) if e else 0) + 1
    delay = min(RETRY_FAILED_SECONDS * 2 ** min(fail - 1, 10), RETRY_FAILED_MAX_SECONDS)
    reset_due[p] = {"at": time.time() + delay, "tries": e["tries"] if e else 0, "fail": fail}
    log(p, f"NOT DONE ({why}) - will be opened again in {delay // 60} min (failure {fail})")


def schedule_reset(p, text):
    """3.13 (owner, 2026-12-12): a profile that hit the limit is opened again at its reset time + 5 minutes. If it is still at the limit
    then, it is tried again 5 minutes later, and so on. Called with the lock held, from the /limit answer."""
    now = time.time()
    e = reset_due.get(p)
    if e and not e.get("reopened_at") and not e.get("fail"):
        return  # already planned: the same limit may be reported more than once
    tries = (e["tries"] + 1) if e else 0
    when = parse_reset(text, datetime.now())
    if when is not None:
        t = when.timestamp()
        if t < now - 6 * 3600:
            t += 86400  # a reset time is never hours in the past: the text meant the next day ("until 1:00 AM" read at 11 PM)
            when = datetime.fromtimestamp(t)
        at = (t if t > now else now) + RESET_EXTRA_SECONDS
        note = f"reset time {when.strftime('%d %b %H:%M')} + {RESET_EXTRA_SECONDS // 60} min"
    else:
        at, note = now + RESET_FALLBACK_SECONDS, f"no readable reset time in the text, looking again after {RESET_FALLBACK_SECONDS // 60} min"
    if tries >= RESET_MAX_TRIES:
        at = max(at, now + RETRY_FAILED_MAX_SECONDS)  # 3.33: never given up, only opened less often
        note += f"; still at the limit after {tries} re-openings, not before 1 hour"
    reset_due[p] = {"at": at, "tries": tries}
    log(p, f"will be opened again at {time.strftime('%d %b %H:%M', time.localtime(at))} ({note}){' - try ' + str(tries + 1) if tries else ''}")


_plan_written = None
_plan_lock = threading.Lock()  # 3.35: two threads save the plan


def _save_plan():
    """3.19: writes the waiting profiles (profile -> time, tries) to reset_plan.json, only when something changed. A profile that is already
    re-opened and being watched is NOT written: if the launcher stops then, that profile is simply opened normally at the next start.
    Never raises (a failed write must not stop the loop)."""
    global _plan_written
    try:
        with lock:
            data = {p: {"at": e["at"], "tries": e["tries"]} for p, e in reset_due.items() if not e.get("reopened_at") and not e.get("fail")}  # 3.33: a failed profile is simply opened with the others after a restart
        text = json.dumps(data, indent=1, sort_keys=True)
        if text == _plan_written:
            return
        tmp = PLAN_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, PLAN_FILE)
        _plan_written = text
    except Exception as e:
        log("", f"could not save {os.path.basename(PLAN_FILE)} (going on): {type(e).__name__}: {e}")


def save_plan():
    with _plan_lock:
        _save_plan()


def load_plan(profiles):
    """3.19 (owner, 2026-12-13): at start-up, profiles that were waiting for their limit reset are NOT opened with the others (opening them
    before their reset time is pointless). Their time goes back into reset_due; reset_loop opens each one at its time (a time already passed = at once).
    Returns the profiles to skip. A missing, broken or old file simply means: nothing to skip."""
    if not REMEMBER_RESET_TIMES:
        return []
    try:
        with open(PLAN_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except Exception as e:
        log("", f"{os.path.basename(PLAN_FILE)} could not be read (ignored, all profiles are opened): {type(e).__name__}: {e}")
        return []
    now = time.time()
    skipped = []
    with lock:
        for p, e in (data.items() if isinstance(data, dict) else []):
            try:
                at, tries = float(e["at"]), int(e["tries"])
            except Exception:
                continue
            if p not in profiles or p in reset_due or at > now + 8 * 86400:  # 3.41: was 3 days; a weekly limit is up to 7 days away
                continue  # unknown profile, or a time that cannot be right
            reset_due[p] = {"at": at, "tries": tries}
            skipped.append(p)
    for p in skipped:
        at = reset_due[p]["at"]
        log(p, "was waiting for its limit reset -> NOT opened now; " + ("opens again at " + time.strftime("%d %b %H:%M", time.localtime(at)) if at > now else "its time has already passed, opens again in a few seconds"))
    return skipped


def reset_loop(chrome):
    """3.13: opens the profiles whose time has come, up to BATCH_SIZE at a time, and waits for that group before the next one."""
    while True:
        time.sleep(5)
        save_plan()  # 3.19
        try:
            reset_step(chrome)
        except Exception as e:  # one bad step must never end the loop: the re-openings would silently stop
            log("", f"reset loop error (going on): {type(e).__name__}: {e}")


def watch_reopened():
    """3.35: looks after the profiles that were opened again (no answer / silent / no result -> planned once more). It runs in its OWN
    thread: before, this was part of reset_step, which can be busy for an hour opening a long list, so nothing was checked meanwhile."""
    now = time.time()
    with lock:
        for p, e in list(reset_due.items()):
            if not e.get("reopened_at"):
                continue
            s = state.get(p)
            # 3.33: not dropped any more, and a silent one is noticed long before the 45 minutes
            wait = NO_EXTENSION_SECONDS + NET_SLOW_EXTRA_SECONDS
            if s and s.get("launched") and s["hello"] is None and not s["finished"] and now - s["launched"] > wait:
                s["finished"], s["result"] = True, "no extension"
                plan_retry(p, f"no answer for {wait} s after it was opened again")
            elif s and s["hello"] is not None and not s["finished"] and now - (s.get("last_ping") or s["hello"]) > PROFILE_SILENT_SECONDS:
                s["finished"], s["result"] = True, "stuck"
                plan_retry(p, f"silent for {PROFILE_SILENT_SECONDS} s")
            elif now - e["reopened_at"] > RESET_WATCH_SECONDS:
                if s:
                    s["finished"], s["result"] = True, "stuck"
                plan_retry(p, f"no result for {RESET_WATCH_SECONDS // 60} min")


def watch_loop():
    while True:
        time.sleep(5)
        save_plan()  # 3.35: also saved while the opening thread is busy
        try:
            watch_reopened()
        except Exception as e:
            log("", f"watch loop error (going on): {type(e).__name__}: {e}")


def reset_step(chrome):
    """3.35: opens only ONE group (the longest overdue first) and returns, so a time that comes up meanwhile is not left behind the whole list."""
    now = time.time()
    due = []
    with lock:
        for p, e in list(reset_due.items()):
            s = state.get(p)
            if not e.get("reopened_at") and e["at"] <= now:
                if e.get("fail") and s and not s["finished"] and now - (s.get("last_ping") or 0) < PROFILE_SILENT_SECONDS:
                    e["at"] = now + RETRY_FAILED_SECONDS  # 3.33: it is alive and still working: look again later
                    continue
                due.append(p)
        due.sort(key=lambda p: reset_due[p]["at"])
    group = due[:BATCH_SIZE]
    if group:
        wait_for_ram()
        launched = []
        for p in group:
            with lock:
                e = reset_due.get(p)
                if not e or e.get("reopened_at"):
                    continue
                e["reopened_at"] = time.time()
                state[p] = {"hello": None, "finished": False, "result": None}  # "launched" is set after the real opening
            log(p, f"reset time + {RESET_EXTRA_SECONDS // 60} min reached -> opening this profile again" + (f" (try {e['tries'] + 1})" if e["tries"] else ""))
            launch(chrome, p)
            with lock:
                state[p]["launched"] = time.time()  # 3.33: counted from the real opening, not from before the idle wait
            launched.append(p)
            time.sleep(LAUNCH_GAP)
        end = time.time() + NO_EXTENSION_SECONDS
        while time.time() < end:
            with lock:
                if all(state[p]["finished"] or p not in reset_due for p in launched):
                    break
            time.sleep(2)


class LauncherServer(ThreadingHTTPServer):
    # 3.16: http.server sets SO_REUSEADDR. On Windows that lets a SECOND launcher bind the same port while the first still runs
    # (real log 2026-12-12: two launchers ran at once, one got the extension's pings and the other saw "no extension" for 13 profiles).
    # Without it the second one fails with "Port 8765 is busy" as intended. (Linux keeps the default: there it is the safe, normal setting.)
    allow_reuse_address = os.name != "nt"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_OPTIONS(self):
        # a website's cross-origin request starts with OPTIONS: refuse it (the extension never needs it)
        self.send_response(403)
        self.end_headers()

    def do_GET(self):
        # Only the extension may talk to us. It sends the header X-CLC: 1. A website cannot add a
        # custom header without a permission check (OPTIONS above is refused), and a plain
        # <img>/no-cors request cannot set it at all.
        if self.headers.get("X-CLC") != "1":
            global last_refused
            if time.time() - last_refused > 60:
                last_refused = time.time()
                log("", "REFUSED a request without the X-CLC header: a profile still has an OLD extension (before v1.7), or a website tried to talk to this program. Reload the extension from the extension folder in every profile.")
            self.send_response(403)
            self.end_headers()
            return
        u = urlparse(self.path)
        q = parse_qs(u.query)
        p = (q.get("profile") or [""])[0]
        if u.path == "/gate":
            # 3.6: the extension asks before it opens chat tabs: "wait" while RAM or CPU is at its limit
            if not p:
                global old_gate_warned
                if not old_gate_warned:
                    old_gate_warned = True
                    log("", "OLD background script is running: copy the whole extension folder again, then reload the extension")
            body = b"wait" if load_busy()[0] else b"go"
            if body == b"wait":
                with lock:
                    note_gate_wait(state.get(p), time.time())
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        reply = "wait"
        with lock:
            s = state.get(p)
            if u.path == "/log":
                log(p, (q.get("msg") or [""])[0])
                reply = "ok"
            elif s and u.path == "/limit":
                # 3.13 (owner): every window of the profile is closed at the limit, also the one he works in (before: kept)
                what = "Chrome closed itself"
                text = (q.get("line") or [""])[0]
                if not s["finished"] or s["result"] == "no extension":
                    s["finished"] = True
                    s["result"] = "limit"
                    log(p, f"LIMIT reached, {what}. Text seen: " + text)
                elif s["result"] != "limit":
                    # 2.9: the profile was left open after its batch and has hit the limit since (a resumed chat)
                    s["result"] = "limit"
                    late_limits.append(p)
                    log(p, f"LIMIT reached later (profile was left open), {what}. Text seen: " + text)
                schedule_reset(p, text)  # 3.13
                reply = "ok"
            elif s and u.path == "/ping" and stale_ping(s, (q.get("run") or [""])[0]):
                # 3.36: a tab left over from an earlier opening of this profile says nothing about the new one
                # 3.39: say so once when the new window stays silent: the extension works in this profile, the new page does not answer
                if s["hello"] is None and not s.get("old_tab_logged") and s.get("launched") and time.time() - s["launched"] > 60:
                    s["old_tab_logged"] = True
                    log(p, "DIAG: the new window has not answered for 60 s, but a tab from an earlier opening does (ignored)")
            elif s and u.path == "/ping":
                bg = (q.get("bg") or [""])[0]
                if bg != VERSION and p not in old_ping_warned:
                    old_ping_warned.add(p)
                    log(p, f"OLD background script is running in this profile ({'v' + bg if bg else 'older than v3.42'}, launcher v{VERSION}) - if this line still shows in the next run, press the reload button of the extension in this profile")
                now = time.time()
                s["last_ping"] = now  # 3.7: for the silence check in the batch loop
                if s["finished"] and s["result"] == "no extension" and p in current_batch:
                    # very slow start: the extension answered after we gave up -> carry on
                    s["finished"] = False
                    s["result"] = None
                    log(p, "extension answered late - continuing")
                if s["finished"] and s["result"] in ("no extension", "stuck") and p not in current_batch:
                    # 3.4: the extension answered AFTER its batch was closed. Its work goes on by itself; the summary
                    # must not call it "no extension" any more (it shows as "late")
                    s["finished"], s["result"] = False, None  # 3.33: its end is watched again (a failed walk must be retried)
                    log(p, "extension answered late (after its batch was closed) - it is working, watching it again")
                if s["finished"]:
                    # 2.9: launcher is finished with this profile; its window stays open (only the limit closes it).
                    # 3.1: after a normal finish the extension may close its own first tab ("finished"); it never closes a profile.
                    reply = "finished" if s["result"] == "open" else "wait"
                else:
                    if s["hello"] is None:
                        s["hello"] = now
                        log(p, "page loaded")
                    done = (q.get("done") or ["0"])[0] == "1"
                    if done and s.get("done_at") is None:
                        s["done_at"] = now
                        s["status"] = (q.get("status") or [""])[0]
                    # 3.18: too long without finishing = "stuck", decided by the batch loop (before it was wrongly counted as "open" here)
                    # 3.45: "done, status limit" is not a normal finish: the /limit report decides it (never came -> silent -> opened again)
                    if s.get("done_at") and now - s["done_at"] >= WAIT_AFTER_CLICKS and s.get("status") != "limit":
                        s["finished"] = True
                        status = s.get("status") or ""
                        if status in ("", "ok"):
                            s["result"] = "open"
                            log(p, "no limit -> profile stays OPEN, next batch may start")
                            e = reset_due.get(p)
                            if e and (e.get("reopened_at") or e.get("fail")):
                                reset_due.pop(p, None)
                                log(p, "opened again: no limit now, the paused chats were continued - done with this profile")
                        else:
                            s["result"] = "problem"
                            log(p, f"PROBLEM: {status} -> profile stays open")
                            if p not in current_batch:  # a profile of the running batch is planned when the batch ends
                                plan_retry(p, "the walk did not finish")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(reply.encode())


def find_chrome():
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            path = os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")
            if os.path.exists(path):
                return path
    sys.exit("chrome.exe not found")


def find_profiles():
    if PROFILES:
        return PROFILES
    ls = os.path.join(os.environ["LOCALAPPDATA"], "Google", "Chrome", "User Data", "Local State")
    with open(ls, encoding="utf-8") as f:
        names = list(json.load(f)["profile"]["info_cache"].keys())
    names.sort(key=lambda n: (n != "Default", int(n.split()[-1]) if n.split()[-1].isdigit() else 0))
    return names


OLD_EXT = "Claude Background Continue"  # old extension: opens extra tabs, must be removed
NEW_EXT = "Claude Limit Closer"


def chrome_data_dir():
    return os.path.join(os.environ["LOCALAPPDATA"], "Google", "Chrome", "User Data")


def profile_display_names():
    try:
        with open(os.path.join(chrome_data_dir(), "Local State"), encoding="utf-8") as f:
            cache = json.load(f)["profile"]["info_cache"]
        return {k: v.get("name", k) for k, v in cache.items()}
    except Exception:
        return {}


def enabled_extension_names(profile):
    """Names of the extensions switched on in this profile (None = could not read)."""
    names, read_ok = set(), False
    for fn in ("Secure Preferences", "Preferences"):
        try:
            with open(os.path.join(chrome_data_dir(), profile, fn), encoding="utf-8") as f:
                data = json.load(f)
            read_ok = True
            for ext in (data.get("extensions", {}).get("settings", {}) or {}).values():
                name = (ext.get("manifest") or {}).get("name")
                if not name and ext.get("path"):
                    # an unpacked ("Load unpacked") extension has no stored manifest, only its folder
                    try:
                        folder = ext["path"]
                        if not os.path.isabs(folder):
                            folder = os.path.join(chrome_data_dir(), profile, folder)
                        with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as mf:
                            name = json.load(mf).get("name")
                    except Exception:
                        name = None
                if name and ext.get("state", 1) != 0 and not ext.get("disable_reasons"):
                    names.add(name)
        except Exception:
            pass
    return names if read_ok else None


def check_extensions(profiles):
    """Tell the owner which profiles still have the old extension, or miss the new one."""
    display = profile_display_names()
    old, missing, unknown = [], [], []
    for p in profiles:
        names = enabled_extension_names(p)
        label = f"{p} ({display.get(p, p)})"
        if names is None:
            unknown.append(label)
            continue
        if OLD_EXT in names:
            old.append(label)
        if NEW_EXT not in names:
            missing.append(label)
            known_missing.add(p)
    if old:
        log("", f"PROBLEM: old extension '{OLD_EXT}' is still ON in: {', '.join(old)}  -> remove it (it opens extra tabs)")
    if missing:
        log("", f"PROBLEM: '{NEW_EXT}' is NOT installed in: {', '.join(missing)}  -> install it")
    if unknown:
        log("", f"could not check extensions in: {', '.join(unknown)}")
    if not (old or missing):
        log("", "extension check OK")
    return bool(old or missing)


def ram_percent():
    """3.0: how much of the PC memory is in use, in percent (None if it cannot be read: then no waiting)."""
    try:
        if os.name == "nt":
            import ctypes

            class MEMSTATUS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMSTATUS()
            st.dwLength = ctypes.sizeof(MEMSTATUS)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return None
            return float(st.dwMemoryLoad)
        info = {}
        with open("/proc/meminfo") as f:  # Linux / test machines
            for ln in f:
                k, v = ln.split(":")
                info[k] = int(v.split()[0])
        return 100.0 * (1 - info["MemAvailable"] / info["MemTotal"])
    except Exception:
        return None


_cpu_samples = []   # 3.6: last CPU readings (one per second)
_cpu_prev = [None]


def cpu_now():
    """3.6: processor use since the last call, in percent (None if it cannot be read)."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            idle, kern, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
                return None
            f = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime
            cur = (f(idle), f(kern) + f(user))  # kernel time includes idle time
        else:
            with open("/proc/stat") as fh:
                v = [int(x) for x in fh.readline().split()[1:]]
            cur = (v[3] + (v[4] if len(v) > 4 else 0), sum(v[:8]))
        prev, _cpu_prev[0] = _cpu_prev[0], cur
        if prev is None or cur[1] <= prev[1]:
            return None
        return max(0.0, min(100.0, 100.0 * (1 - (cur[0] - prev[0]) / (cur[1] - prev[1]))))
    except Exception:
        return None


def cpu_sampler():
    """3.6: a background thread that reads the CPU once per second and keeps the last CPU_AVG_SECONDS readings."""
    while True:
        c = cpu_now()
        if c is not None:
            _cpu_samples.append(c)
            del _cpu_samples[:-CPU_AVG_SECONDS]
        time.sleep(1)


def cpu_percent():
    """3.6: average processor use of the last seconds (None until there are readings: then no waiting)."""
    v = list(_cpu_samples)
    return sum(v) / len(v) if v else None


def load_busy():
    """3.6: (busy, text). busy = RAM or CPU is at or above its limit (RAM 80 %, CPU 70 %)."""
    r, c = ram_percent(), cpu_percent()
    why = []
    if r is not None and r >= RAM_LIMIT_PERCENT:
        why.append(f"RAM {r:.0f}% >= {RAM_LIMIT_PERCENT}%")
    if c is not None and c >= CPU_LIMIT_PERCENT:
        why.append(f"CPU {c:.0f}% >= {CPU_LIMIT_PERCENT}%")
    return bool(why), ", ".join(why) or "ok"


def pc_health():
    """3.12: one line for the log when a profile goes silent: is it the PC or the internet? (real log 2026-12-12: 5 profiles went silent
    right after opening their first chat tab, and windows needed 60-120 s to load; the log could not tell why). Only reads, changes nothing."""
    parts = []
    r, c = ram_percent(), cpu_percent()
    parts.append("RAM " + (f"{r:.0f}%" if r is not None else "?"))
    parts.append("CPU " + (f"{c:.0f}%" if c is not None else "?"))
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq chrome.exe", "/NH"], capture_output=True, text=True, timeout=15).stdout
            parts.append(f"chrome.exe processes {out.lower().count('chrome.exe')}")
    except Exception:
        parts.append("chrome.exe processes ?")
    try:
        t = time.time()
        socket.create_connection(("claude.ai", 443), timeout=5).close()
        parts.append(f"connect to claude.ai {1000 * (time.time() - t):.0f} ms")
    except Exception as e:
        parts.append(f"claude.ai NOT reachable in 5 s ({type(e).__name__})")
    return ", ".join(parts)


def net_slow():
    """3.19: (True/False, text). Is the internet slow? One TCP connect to claude.ai (max 4 s). Read-only. Called when a profile is about to be given up:
    fast internet -> give up at once (speed); slow internet -> the profile gets NET_SLOW_EXTRA_SECONDS more, once."""
    try:
        t = time.time()
        socket.create_connection(("claude.ai", 443), timeout=4).close()
        ms = 1000 * (time.time() - t)
        return ms > NET_SLOW_MS, f"connect to claude.ai {ms:.0f} ms"
    except Exception as e:
        return True, f"claude.ai NOT reachable in 4 s ({type(e).__name__})"


old_ping_warned = set()  # 3.38: profiles already named in the "OLD background.js" line
old_gate_warned = False  # 3.37: a /gate without a profile name comes from a background.js older than 3.36


def stale_ping(s, run):
    """3.36: real 3.35 log: the old, still open first tab of a profile answered for the NEW opening, even before the window was opened
    (Profile 21 21:56:49: "no limit ... done with this profile", opened 21:57:49), so the profile was dropped from the plan without any work.
    A ping without a number (extension not updated yet) is accepted as before."""
    if s.get("run") is None:
        return True  # 3.38: this opening has not started its window yet (idle wait), so the ping is from an old tab
    return bool(run) and run != s.get("run")


def note_gate_wait(s, now):
    """3.36: time a profile spends waiting because the PC is too busy is not counted against its PROFILE_MAX_SECONDS."""
    if not s:
        return
    last = s.get("gate_at")
    if last is not None and now - last <= 10:  # the extension asks every 3 s
        s["gated"] = s.get("gated", 0) + (now - last)
    s["gate_at"] = now


def give_up_reason(s, now, wait_limit):
    """3.19: why this profile would be given up right now ('noext' / 'silent' / 'max'), or None. Same rules as before 3.19, plus the one-time
    extra time (s['extra']) a profile gets when the internet is slow."""
    if s["finished"]:
        return None
    extra = s.get("extra", 0)
    if s["hello"] is None:
        return "noext" if now - s["launched"] > wait_limit + extra else None
    quiet = now - (s.get("last_ping") or s["hello"])
    if quiet > PROFILE_SILENT_SECONDS + extra:
        return "silent"
    if now - s["hello"] - s.get("gated", 0) > PROFILE_MAX_SECONDS + extra:
        return "max"
    return None


def wait_for_ram():
    """3.0 (owner, 2026-12-08): while the PC is too busy the next batch is not opened. 3.6 (owner, 2026-12-10): RAM AND processor,
    since 3.37 RAM 80 %, CPU 70 %. The launcher keeps running (limit messages and pings of the open profiles are still handled) and goes on as
    soon as both are below the limit. Profiles that are already open are never touched. (Name kept; it waits for RAM and CPU.)"""
    waited_since, last_log = None, 0
    while True:
        busy, why = load_busy()
        if not busy:
            if waited_since is not None:
                log("", f"the PC is not too busy any more ({why}) - going on (waited {time.time() - waited_since:.0f} s)")
            return
        now = time.time()
        if waited_since is None:
            waited_since = now
        if now - last_log >= RAM_LOG_SECONDS or last_log == 0:
            log("", f"the PC is too busy ({why}) - the next batch waits (it goes on by itself when the load is lower)")
            last_log = now
        time.sleep(RAM_CHECK_SECONDS)


def chrome_running():
    """3.1: True if any chrome.exe is running (Windows only)."""
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq chrome.exe", "/NH"], capture_output=True, text=True, timeout=30).stdout
        return "chrome.exe" in out.lower()
    except Exception:
        return False


def close_old_chrome():
    """3.1 (owner, 2026-12-09): when the launcher is started, every Chrome that is already open is closed first
    (it does not matter how many were open), then the profiles are opened from the beginning. First a normal close
    (Chrome saves its things), and only if Chrome is still running after CLOSE_WAIT_SECONDS it is closed by force.
    A failure here never stops the launcher."""
    if not CLOSE_OLD_CHROME:
        return
    if os.name != "nt":
        log("", "old Chrome is not closed (this is not Windows)")
        return
    try:
        if not chrome_running():
            log("", "no Chrome was open at the start")
            return
        log("", "Chrome is already open -> closing it first")
        subprocess.run(["taskkill", "/IM", "chrome.exe"], capture_output=True, timeout=60)
        end = time.time() + CLOSE_WAIT_SECONDS
        while time.time() < end and chrome_running():
            time.sleep(1)
        if chrome_running():
            log("", f"Chrome did not close by itself in {CLOSE_WAIT_SECONDS} s -> closing it by force")
            subprocess.run(["taskkill", "/F", "/T", "/IM", "chrome.exe"], capture_output=True, timeout=60)
            end = time.time() + 10
            while time.time() < end and chrome_running():
                time.sleep(1)
        if chrome_running():
            log("", "PROBLEM: Chrome is still open after closing it. Close it by hand; the profiles will still be opened now.")
        else:
            log("", "old Chrome closed")
            time.sleep(2)  # let Chrome finish writing its files before they are read
    except Exception as e:
        log("", f"PROBLEM: could not close the old Chrome: {e}")


# ---------------- 3.9: focus guard (Windows only) ----------------
# Opening a profile makes its new Chrome window jump to the front, in the middle of what the owner is typing. This watcher thread
# looks at the front window ten times a second. When a NEW big Chrome window (born after a launch) takes the front, the window that
# was in front before is brought back. The new window stays behind it, NOT minimized (a covered window keeps running well because of
# the CHROME_NO_SLOWDOWN flags). It never touches a window the owner opened himself or clicked later, and it never crashes the launcher.
focus_guard_until = 0.0


class WinApi:
    def __init__(self):
        import ctypes
        self.c = ctypes
        self.u = ctypes.windll.user32
        self.k = ctypes.windll.kernel32
        P = ctypes.c_void_p
        u = self.u
        u.GetForegroundWindow.restype = P
        u.GetForegroundWindow.argtypes = []
        for name in ("IsWindow", "IsWindowVisible", "IsIconic", "SetForegroundWindow"):
            getattr(u, name).argtypes = [P]
        u.GetWindowThreadProcessId.argtypes = [P, P]
        u.AttachThreadInput.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_int]
        u.GetClassNameW.argtypes = [P, ctypes.c_wchar_p, ctypes.c_int]
        u.GetWindowRect.argtypes = [P, P]
        u.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_uint, P]
        u.SwitchToThisWindow.argtypes = [P, ctypes.c_int]
        self.ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, P, P)

    def foreground(self):
        return self.u.GetForegroundWindow() or 0

    def chrome_windows(self):
        """visible, big Chrome top-level windows: {hwnd: True}"""
        c, u, found = self.c, self.u, {}

        def cb(h, _):
            try:
                if not u.IsWindowVisible(h):
                    return True
                buf = c.create_unicode_buffer(64)
                u.GetClassNameW(h, buf, 64)
                if buf.value != "Chrome_WidgetWin_1":
                    return True
                r = (c.c_long * 4)()
                u.GetWindowRect(h, c.byref(r))
                if (r[2] - r[0]) >= 400 and (r[3] - r[1]) >= 300:  # menus, tooltips and pop-ups are small
                    found[h] = True
            except Exception:
                pass
            return True

        u.EnumWindows(self.ENUM(cb), 0)
        return found

    def usable(self, h):
        u = self.u
        return bool(h) and bool(u.IsWindow(h)) and bool(u.IsWindowVisible(h)) and not u.IsIconic(h)

    def give_back(self, h):
        u, k = self.u, self.k
        fg = u.GetForegroundWindow()
        cur = k.GetCurrentThreadId()
        fg_tid = u.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = bool(fg_tid) and fg_tid != cur and u.AttachThreadInput(cur, fg_tid, 1)
        try:
            u.SetForegroundWindow(h)
        finally:
            if attached:
                u.AttachThreadInput(cur, fg_tid, 0)
        if u.GetForegroundWindow() == h:
            return True
        # 3.17: Windows' "foreground lock" refused (real logs 2026-12-12: "Windows refused" on most first windows of a run, and those
        # windows then stayed in front). The usual remedy: tap the Alt key, then ask again; last resort SwitchToThisWindow.
        try:
            u.keybd_event(0x12, 0, 0, None)
            u.keybd_event(0x12, 0, 2, None)
            u.SetForegroundWindow(h)
        except Exception:
            pass
        if u.GetForegroundWindow() == h:
            return True
        try:
            u.SwitchToThisWindow(h, True)
        except Exception:
            pass
        return u.GetForegroundWindow() == h

    def describe(self, h):
        """window class name only (no title): for the log line when Windows refuses"""
        try:
            buf = self.c.create_unicode_buffer(64)
            self.u.GetClassNameW(h, buf, 64)
            return buf.value or "?"
        except Exception:
            return "?"


class FocusGuard:
    def __init__(self, api, logger):
        self.api = api
        self.log = logger
        self.known = set(api.chrome_windows())  # windows that existed before: never "new"
        self.born = {}                          # new window -> time first seen
        self.owner_fg = 0                       # the window the owner was in before
        self.last_log = 0.0
        self.last_return = {}                   # 3.26: new window -> when it was last taken away from the front (success only)
        self.visits = {}                        # 3.26: new window -> how often the owner (not Chrome) went back to it after it was given back
        self.counted_for = {}                   # 3.26: new window -> the last_return value its latest visit was counted for (count a visit once)
        self.tries = {}                         # 3.26: new window -> how often giving the front back was tried
        self.accepted = set()                   # 3.26: new windows the owner kept going back to: left alone from now on
        self.gave_up = set()                    # 3.26: new windows the guard could not take away from the front (logged once)
        self.noowner_logged = set()             # 3.26: new windows that took the front while no window to give back to was known (logged once)
        self.last_fg = 0                        # 3.28: the front window at the previous tick (the cheap check runs every 20 ms)
        self.last_enum = 0.0                    # 3.28: when the windows were last listed (listing is the expensive part: at most every 0.1 s unless the front changed)
        self.last_try = 0.0                     # 3.28: when giving the front back was last tried (a refused try is repeated at most every 0.1 s)
        self.prev_now = None                    # 3.28: the time of the previous tick (upper bound for "how long was the new window in front")
        self.cur = set()                        # 3.28: the last list of Chrome windows
        self.clock = time.time

    def describe_window(self, h):
        d = getattr(self.api, "describe", None)
        try:
            return "window class '" + d(h) + "'" if d else "window"
        except Exception:
            return "window"

    def tick(self, now, guard_until):
        api = self.api
        fg = api.foreground()
        # 3.28: the front window is read on every (20 ms) tick; the Chrome windows are listed only when the front changed or 0.1 s passed
        if fg != self.last_fg or now - self.last_enum >= 0.1 or now < self.last_enum:
            self.last_enum = now
            self.cur = set(api.chrome_windows())
        self.last_fg = fg
        cur = self.cur
        prev_now, self.prev_now = self.prev_now, now
        if now < guard_until:
            for h in cur - self.known:
                self.born[h] = now
        self.known |= cur
        just_opened = fg in self.born and fg not in self.accepted and now - self.born[fg] < FOCUS_GUARD_FIRST
        if fg and not just_opened:
            self.owner_fg = fg
            return False
        if just_opened and not (self.owner_fg and self.owner_fg != fg and api.usable(self.owner_fg)):
            # 3.26: before this was silent. A window in front that nobody gave back is exactly the "it stays" case the owner reported.
            if fg not in self.noowner_logged:
                self.noowner_logged.add(fg)
                self.log("", "focus guard: a new Chrome window took the front but there is no window of yours to give the front back to (" + self.describe_window(fg) + ")")
            return False
        if just_opened and self.owner_fg and self.owner_fg != fg and api.usable(self.owner_fg):
            last = self.last_return.get(fg)
            if last is not None and now - last >= FOCUS_GUARD_REVISIT_SECONDS and self.counted_for.get(fg) != last:
                self.counted_for[fg] = last
                self.visits[fg] = self.visits.get(fg, 0) + 1
            if self.visits.get(fg, 0) >= FOCUS_GUARD_MAX_RETURNS:
                # 3.26: it was given back already and the owner went to it again and again: he wants this window
                self.accepted.add(fg)
                self.owner_fg = fg
                self.log("", "focus guard: you went back to this new Chrome window again and again, so it is left in front now")
                return False
            if self.tries.get(fg, 0) >= FOCUS_GUARD_MAX_TRIES:
                if fg not in self.gave_up:
                    self.gave_up.add(fg)
                    self.log("", f"focus guard: could not take a new Chrome window away from the front after {FOCUS_GUARD_MAX_TRIES} tries - it STAYS in front ({self.describe_window(fg)}); this is the case to report")
                return False
            if self.last_try and 0 <= now - self.last_try < 0.1:
                return False  # 3.28: a refused try is repeated at most every 0.1 s (the check itself runs every 20 ms)
            self.last_try = now
            self.tries[fg] = self.tries.get(fg, 0) + 1
            t0 = self.clock()
            ok = api.give_back(self.owner_fg)
            # 3.28: upper bound of how long the new window was in front: since the previous tick + the time giving back took
            react_ms = int(((now - prev_now) if prev_now is not None else 0) * 1000 + (self.clock() - t0) * 1000)
            if ok:
                self.last_return[fg] = now
            if now - self.last_log > 1:
                self.last_log = now
                why = ""
                if not ok:
                    d = getattr(api, "describe", None)
                    why = " (Windows refused, will try again" + (f"; back to a '{d(self.owner_fg)}' window, now in front '{d(fg)}'" if d else "") + ")"
                self.log("", f"focus guard: a new Chrome window took the front -> the window you were working in was brought back (reaction {react_ms} ms)" + why)
            return ok
        return False


def focus_guard_loop():
    try:
        guard = FocusGuard(WinApi(), log)
    except Exception as e:
        log("", f"focus guard could not start: {e}")
        return
    while True:
        try:
            guard.tick(time.time(), focus_guard_until)
        except Exception:
            pass
        time.sleep(0.02)  # 3.28: was 0.1 s


def idle_seconds():
    """3.22: seconds since the owner last touched the keyboard or the mouse (Windows: GetLastInputInfo).
    None = cannot be read (not Windows, or the call failed): then there is no waiting."""
    try:
        if os.name != "nt":
            return None
        import ctypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        k = ctypes.windll.kernel32
        k.GetTickCount.restype = ctypes.c_uint
        # both numbers are 32-bit millisecond tick counts that wrap around after 49 days: the subtraction is done modulo 2**32
        return ((k.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0
    except Exception:
        return None


def wait_for_idle(p):
    """3.22 (owner, 2026-12-16): a new Chrome window takes the front, and what the owner types until the focus guard has given the front
    back goes into that new window. So a profile is opened only when there has been no keyboard / mouse input for IDLE_SECONDS.
    Waits at most IDLE_MAX_WAIT_SECONDS, then opens anyway. Never raises; nothing else (open profiles, pings, limit closing) waits."""
    if not WAIT_FOR_IDLE:
        return
    start, last_log, waited = time.time(), 0.0, False
    while True:
        idle = idle_seconds()
        now = time.time()
        ago = "?" if idle is None else f"{idle:.0f}"
        if idle is None or idle >= IDLE_SECONDS:
            if waited:
                if idle is None:
                    log(p, f"owner input time cannot be read any more - opening now (waited {now - start:.0f} s)")
                else:
                    log(p, f"owner stopped working (no input for {ago} s) - opening now (waited {now - start:.0f} s)")
            return
        if now - start >= IDLE_MAX_WAIT_SECONDS:
            log(p, f"opening anyway (owner kept working): last input {ago} s ago, waited {now - start:.0f} s")
            return
        if not waited or now - last_log >= 60:
            waited, last_log = True, now
            log(p, f"owner is working (last keyboard/mouse input {ago} s ago) - this profile waits until there is no input for {IDLE_SECONDS} s (at most {IDLE_MAX_WAIT_SECONDS / 60:.0f} min)")
        time.sleep(IDLE_POLL_SECONDS)


launch_lock = threading.Lock()  # 3.26: the main list and the limit-reset re-opening both call launch(); one at a time, with a gap
_last_launch = [0.0]


_relaunched = set()  # 3.28: profiles that were launched a second time because Chrome was gone (once per profile and run)


def watch_started(chrome, p, launched_at):
    """3.28: real 3.27 log: Profile 3 was launched 1 s after Default (the only Chrome window); Default hit its limit and Chrome was quitting, so
    Profile 3 never started (chrome.exe processes 0, "no answer from the extension after 90 s", never planned). If the profile has not said hello
    after RELAUNCH_CHECK_SECONDS and no chrome.exe is running, launch it once more. Windows only; never raises; at most one tasklist per launch."""
    try:
        time.sleep(RELAUNCH_CHECK_SECONDS)
        with lock:
            s = state.get(p)
            if not s or s.get("hello") is not None or s.get("finished") or p in _relaunched or s.get("launched", launched_at) - launched_at > 1:
                return  # answered / finished / already relaunched / launched again by someone else meanwhile
        if chrome_running():
            return
        with lock:
            s = state.get(p)
            if not s or s.get("hello") is not None or s.get("finished") or p in _relaunched:
                return
            _relaunched.add(p)
        log(p, f"no sign of this profile {RELAUNCH_CHECK_SECONDS} s after it was opened and no chrome.exe is running (Chrome quit while it was starting) - opening it once more")
        launch(chrome, p, again=True)
        with lock:
            s = state.get(p)
            if s is not None and not s.get("finished"):
                s["launched"] = time.time()
    except Exception:
        pass


_run_no = [int(time.time())]  # 3.36: every opening gets its own number, sent back with each ping


def launch(chrome, p, again=False):
    global focus_guard_until
    with launch_lock:  # 3.26 (owner 2026-12-20: windows of other profiles popped up in front of his work): never two profile windows in the same second
        wait = MIN_LAUNCH_SPACING - (time.time() - _last_launch[0])
        if wait > 0:
            time.sleep(wait)
        wait_for_idle(p)  # 3.22 (owner): not while he is typing; the focus guard time below starts only after the wait
        focus_guard_until = time.time() + FOCUS_GUARD_SECONDS
        with lock:
            _run_no[0] += 1
            run = str(_run_no[0])
            if p in state:
                state[p]["run"] = run
        subprocess.Popen([
            chrome,
            f"--profile-directory={p}",
            "--start-maximized",
            *CHROME_NO_SLOWDOWN,
            "--new-window",
            f"{URL}#cm={quote(p)}&run={run}",
        ])
        _last_launch[0] = time.time()
        launched_at = _last_launch[0]
    if os.name == "nt" and not again:
        threading.Thread(target=watch_started, args=(chrome, p, launched_at), daemon=True).start()


def main():
    try:
        server = LauncherServer(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit(f"Port {PORT} is busy. Close the other launcher window first.")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=cpu_sampler, daemon=True).start()  # 3.6: CPU readings for the CPU limit
    if FOCUS_GUARD and os.name == "nt":
        threading.Thread(target=focus_guard_loop, daemon=True).start()  # 3.9: new windows must not steal the front

    trim_log()
    with _diary_lock:
        trim_problems()  # 3.20 (under the diary lock: the server thread may already be logging)
    _start = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [-] ===== launcher v{VERSION} started (BATCH_SIZE={BATCH_SIZE}, RAM {RAM_LIMIT_PERCENT}%, CPU {CPU_LIMIT_PERCENT}%) ====="
    diary(_start, _start, force=True)  # 3.20: marks where each run begins in problems.log
    chrome = find_chrome()
    remaining = find_profiles()
    waiting = load_plan(remaining)  # 3.19: profiles still waiting for their limit reset are not opened now
    remaining = [p for p in remaining if p not in waiting]
    close_old_chrome()  # 3.2: only after chrome.exe and the profile list were found, so a launcher that stops early has not closed anything
    threading.Thread(target=watch_loop, daemon=True).start()  # 3.35
    threading.Thread(target=reset_loop, args=(chrome,), daemon=True).start()  # 3.13: opens limit profiles again after their reset time (3.19: started after the old Chrome was closed)
    log("", f"===== START: {len(remaining)} profiles, batch size {BATCH_SIZE}" + (f"; {len(waiting)} more wait for their limit reset" if waiting else "") + " =====")
    if check_extensions(remaining):
        log("", "starting now (no waiting); the profiles above will not work until the extension is fixed")
    results = {}
    n = 0
    probe = None  # 3.3: a profile of the next batch that was opened early as a test (already launched)
    while remaining or probe:
        if probe is None:
            wait_for_ram()
        batch = ([probe] if probe else []) + remaining[:BATCH_SIZE - (1 if probe else 0)]
        remaining = remaining[len(batch) - (1 if probe else 0):]
        pre_launched, probe = probe, None
        probe_done = False  # one test per batch
        n += 1
        log("", f"--- batch {n}: {', '.join(batch)}")
        with lock:
            current_batch.clear()
            current_batch.update(batch)
            for p in batch:
                if p != pre_launched:  # the test profile keeps its state (it may have answered already)
                    state[p] = {"hello": None, "finished": False, "result": None}
        t0 = time.time()
        if [p for p in batch if p != pre_launched]:
            wait_for_ram()  # 3.5: also for a batch that began with the test profile (before, its other profiles opened unchecked)
        for p in batch:
            if p == pre_launched:
                continue  # already opened as a test
            launch(chrome, p)
            state[p]["launched"] = time.time()
            time.sleep(LAUNCH_GAP)
        while True:
            time.sleep(0.3)  # 2.6: was 2; 3.18: 0.3 (no waiting between profiles)
            now = time.time()
            went_silent = []  # 3.12: profiles that were given up on in this pass (the PC check is logged after the lock is released)
            # 3.19: before a profile is given up, ask ONCE (outside the lock) whether the internet is slow; slow = it gets a little more time
            net = None
            if any(give_up_reason(state[p], now, NO_EXTENSION_KNOWN_SECONDS if p in known_missing else NO_EXTENSION_SECONDS) and not state[p].get("extra") for p in batch):
                net = net_slow()
            with lock:
                for p in batch:
                    s = state[p]
                    wait_limit = NO_EXTENSION_KNOWN_SECONDS if p in known_missing else NO_EXTENSION_SECONDS
                    why = give_up_reason(s, now, wait_limit)
                    if why and net and net[0] and not s.get("extra") and p not in known_missing:
                        s["extra"] = NET_SLOW_EXTRA_SECONDS
                        log(p, f"the internet is slow ({net[1]}) - this profile gets {NET_SLOW_EXTRA_SECONDS} s more before it is given up")
                        continue
                    if why == "silent":
                        quiet = now - (s.get("last_ping") or s["hello"])
                        s["finished"] = True
                        s["result"] = "stuck"
                        went_silent.append(p)
                        log(p, f"STUCK: no sign of life for {int(quiet)} s (no ping) - left open, the next batch goes on (if it answers later it counts as late)")
                    elif why == "max":
                        s["finished"] = True
                        s["result"] = "stuck"
                        log(p, f"STUCK: still not finished after {PROFILE_MAX_SECONDS // 60} min - left open, the next batch goes on")
                    elif why == "noext":
                        s["finished"] = True
                        s["result"] = "no extension"
                        went_silent.append(p)
                        log(p, f"no answer from the extension after {wait_limit + s.get('extra', 0)} s - not installed in this profile, or the page is very slow")
                all_done = all(state[p]["finished"] for p in batch)
                silent = [p for p in batch if not state[p]["finished"] and state[p]["hello"] is None and now - state[p]["launched"] > PROBE_AFTER_SECONDS]
                others_ok = all(state[p]["finished"] or state[p]["hello"] is not None or p in silent for p in batch)
            if went_silent:
                log("", f"PC check now ({', '.join(went_silent)} gave up): {pc_health()}")
            test_p = next((x for x in remaining if x not in known_missing), None)  # 3.5: a profile without the extension can never answer
            busy_now = load_busy()[0] if silent else False
            if (not all_done and silent and test_p and not probe_done and others_ok and len(silent) < len(batch)
                    and all(state[p]["finished"] for p in batch if p not in silent)
                    and not busy_now):
                # 3.3 (owner): only the last profile(s) of this batch are silent. Open the FIRST profile of the next batch as a test.
                # 3.5: never when ALL profiles of the batch are silent, never when the PC is too busy (RAM/CPU), never a profile known to lack the extension.
                probe_done = True
                remaining.remove(test_p)
                probe = test_p
                log("", f"{', '.join(silent)} silent for {PROBE_AFTER_SECONDS} s -> opening {probe} (first of the next batch) as a test: is it the internet or only this profile?")
                with lock:
                    state[probe] = {"hello": None, "finished": False, "result": None}
                launch(chrome, probe)
                state[probe]["launched"] = time.time()
                end = time.time() + PROBE_WAIT_SECONDS
                while time.time() < end and state[probe]["hello"] is None:
                    time.sleep(1)
                if state[probe]["hello"] is not None:
                    log("", f"test profile {probe} answered after {time.time() - state[probe]['launched']:.0f} s -> internet is fine, {', '.join(silent)} is the slow one: leaving it open and going on")
                    with lock:
                        for p in silent:
                            if not state[p]["finished"] and state[p]["hello"] is None:  # 3.5: one that answered meanwhile is NOT stuck
                                state[p]["finished"] = True
                                state[p]["result"] = "stuck"
                    break
                log("", f"test profile {probe} did not answer in {PROBE_WAIT_SECONDS} s -> the internet or the PC is slow: nothing more is opened, waiting ({pc_health()})")
                continue
            if all_done or now - t0 > BATCH_MAX_SECONDS:
                break
        with lock:
            for p in batch:
                s = state[p]
                if not s["finished"]:
                    s["finished"] = True
                    s["result"] = "timeout"
                    log(p, "TIMEOUT: the batch took too long, this profile did not finish")
            for p in batch:
                if state[p]["result"] in ("timeout", "no extension", "problem", "stuck"):
                    plan_retry(p, state[p]["result"])  # 3.33
            current_batch.clear()
        for p in batch:
            results[p] = state[p]["result"]
        left = [p for p in batch if results[p] in ("timeout", "no extension", "problem", "stuck")]
        if left:
            # 2.9: nothing is closed by force any more (it would also close the profiles left open on purpose)
            log("", f"left open without a proper finish: {', '.join(left)}")
        time.sleep(0.3)  # 2.6: was 5; 3.18: 0.3
    for p in results:
        # 3.4/3.5: a profile that answered after its batch was closed ("late"), and what became of it afterwards
        if results[p] in ("stuck", "no extension", "late") and state[p]["result"] in ("late", "limit", "open"):
            results[p] = state[p]["result"]
    summary = {}
    for r in results.values():
        summary[r] = summary.get(r, 0) + 1
    log("", f"===== FINISHED: {summary} (open = left open on purpose; closed itself later at the limit: {len(late_limits)}) =====")
    bad = [p for p, r in results.items() if r in ("problem", "no extension", "timeout", "stuck")]
    if bad:
        log("", f"CHECK these profiles (see the lines above): {', '.join(bad)}")
    # 3.13 (owner): stay alive while profiles wait for their limit reset; they are opened again by reset_loop
    last_note = 0
    last_trim = time.time()
    while True:
        with lock:
            pending = sorted((e["at"], p) for p, e in reset_due.items())
            if time.time() - last_trim >= 3600:  # 3.14 (owner): a launcher that waits for resets for hours keeps its log small too (before: only at start-up)
                last_trim = time.time()
                trim_log()
        if not pending and not STAY_ALIVE_AFTER_FINISH:
            console_drain()
            break
        if time.time() - last_note >= 600:
            last_note = time.time()
            if pending:
                log("", "waiting for limit resets (this window must stay open): " + ", ".join(f"{p} at {time.strftime('%H:%M', time.localtime(a))}" for a, p in pending[:8]) + (" ..." if len(pending) > 8 else ""))
            else:
                log("", "all profiles done; still running: a profile that hits the limit later is opened again after its reset time (close this window to stop)")
        time.sleep(10)


if __name__ == "__main__":
    main()
