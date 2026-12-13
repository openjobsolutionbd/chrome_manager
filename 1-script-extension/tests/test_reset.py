# 3.13: reading the reset time from the limit text, and the planned re-opening (real HTTP server, fake Chrome).
import os, sys, time, threading, urllib.request, urllib.parse, tempfile
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L

# ---- 1. the parser (today = Saturday 2026-12-12 15:30) ----
now = datetime(2026, 12, 12, 15, 30)
cases = [
    ("You are out of free messages until tomorrow at 12:50 AM", "2026-12-13 00:50"),
    ("You are out of free messages(opens in new tab) until 2:30 PM", "2026-12-12 14:30"),
    ("You hit your 5-hour message limit. It resets at 7:00 PM", "2026-12-12 19:00"),
    ("Your free messages return at 14:30", "2026-12-12 14:30"),
    ("Your free messages return at 5 pm", "2026-12-12 17:00"),
    ("You are out of free messages until Sunday at 3:00 AM", "2026-12-13 03:00"),
    ("You are out of free messages until Saturday at 3:00 PM", "2026-12-19 15:00"),
    ("Limit resets in 2 hours 30 minutes", "2026-12-12 18:00"),
    # real texts from the owner's launcher.log of 2026-12-12 (no space before "Upgrade": the old reader took PM as 24-hour time)
    ("You are out of free messages(opens in new tab) until 9:50 PMUpgradeClaude is AI ", "2026-12-12 21:50"),
    ("You are out of free messages(opens in new tab) until 10:50 PMUpgradeClaude is AI", "2026-12-12 22:50"),
    ("You are out of free messages(opens in new tab) until tomorrow at 12:30 AMUpgradeClaude is AI", "2026-12-13 00:30"),
    ("You are out of free messages(opens in new tab) until tomorrow at 2:10 AMUpgradeClaude is AI", "2026-12-13 02:10"),
    ("You are out of free messages(opens in new tab) until Dec 12 at 8:00 PMUpgradeClaude", "2026-12-12 20:00"),
    ("Your free messages return tomorrow at 3:10 AM, or keep going now with", "2026-12-13 03:10"),
    ("You are out of free messages(opens in new tab) until Jan 3 at 1:00 AMUpgrade", "2027-01-03 01:00"),
    ("Usage limit reached", None), ("the format 5:00 pm", None), ("until 2", None), ("It resets at 2", None), ("until 13:75", None), ("until 13:00 pm", None),
]
for text, want in cases:
    got = L.parse_reset(text, now)
    got = got.strftime("%Y-%m-%d %H:%M") if got else None
    assert got == want, (text, got, want)
print("reset time parser: OK")

# ---- 2. plan + re-open: limit -> opened again after (reset + extra) -> still limit -> retry -> finishes ----
L.LOG_FILE = os.path.join(tempfile.mkdtemp(), "sim.log"); L.PLAN_FILE = os.path.join(tempfile.mkdtemp(), "plan.json")
L.PORT = 18766; L.STAY_ALIVE_AFTER_FINISH = False; L.LAUNCH_GAP = 0; L.WAIT_AFTER_CLICKS = 1
L.RESET_EXTRA_SECONDS = 3; L.RESET_RETRY_SECONDS = 3
L.find_chrome = lambda: "fake"; L.find_profiles = lambda: ["A", "B"]
L.close_old_chrome = lambda: None; L.check_extensions = lambda ps: False
L.wait_for_ram = lambda: None; L.trim_log = lambda: None
L.parse_reset = lambda text, n: n + timedelta(seconds=1)   # "the reset is in 1 s" (real parsing is tested above)


def get(path):
    return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{L.PORT}{path}", headers={"X-CLC": "1"}), timeout=3).read()


opens = {"A": [], "B": []}


def worker(p, n):
    for _ in range(2): get(f"/ping?profile={p}&done=0&status="); time.sleep(0.5)
    if p == "A" and n < 2:      # A: limit the first AND the second time, fine the third time
        get(f"/limit?profile={p}&line={urllib.parse.quote('You are out of free messages until 2:30 PM')}")
        get(f"/limit?profile={p}&line=again")   # a repeated report of the same limit must not plan twice
        return
    for _ in range(4): get(f"/ping?profile={p}&done=1&status=ok"); time.sleep(0.5)


def fake_launch(chrome, p):
    opens[p].append(time.time())
    threading.Thread(target=worker, args=(p, len(opens[p]) - 1), daemon=True).start()


L.launch = fake_launch
t = time.time(); L.main(); took = time.time() - t
log = open(L.LOG_FILE).read()
assert len(opens["A"]) == 3 and len(opens["B"]) == 1, (opens, log)
assert log.count("will be opened again") == 2, log
assert "opened again after the limit reset" in log and "GIVING UP" not in log, log
assert opens["A"][1] - opens["A"][0] >= 3, "must wait for reset + extra"
print(f"re-open after reset: OK ({took:.0f} s)")

# ---- 3. the limit on tries, and a reset time that lies far in the past is read as the next day ----
L.reset_due.clear(); L.RESET_MAX_TRIES = 2
L.parse_reset = lambda text, n: None
L.schedule_reset("X", "usage limit reached")
assert L.reset_due["X"]["tries"] == 0
L.reset_due["X"]["reopened_at"] = 1       # opened again, still at the limit
L.schedule_reset("X", "usage limit reached")
assert L.reset_due["X"]["tries"] == 1
L.reset_due["X"]["reopened_at"] = 1
L.schedule_reset("X", "usage limit reached")
assert "X" not in L.reset_due and "GIVING UP" in open(L.LOG_FILE).read(), "gives up after RESET_MAX_TRIES re-openings (here 2)"
L.parse_reset = lambda text, n: n - timedelta(hours=10)
L.schedule_reset("Y", "x")
assert 13.9 * 3600 < L.reset_due["Y"]["at"] - time.time() < 14.2 * 3600, "10 h in the past = next day"
print("tries limit + day rollover: OK")
