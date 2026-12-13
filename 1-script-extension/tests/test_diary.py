# 3.20: the problem diary (problems.log): only problem lines, no repeats, size cap, old lines go, switch off, never breaks log().
import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L

d = tempfile.mkdtemp()
L.LOG_FILE = os.path.join(d, "launcher.log")
L.PROBLEM_FILE = os.path.join(d, "problems.log")
rd = lambda p: open(p, encoding="utf-8").read() if os.path.exists(p) else ""

# 1. only problem lines are copied; every line still goes to launcher.log
L.log("Profile 1", "chat loaded after 4 s")
L.log("Profile 1", "PROBLEM: not-started: x -> profile stays open")
L.log("Profile 2", "LIMIT reached, Chrome closed itself. Text seen: You are out of free messages until 9:50 PMUpgrade")
L.log("Profile 3", "STUCK: no sign of life for 120 s (no ping) - left open")
L.log("Profile 4", "DIAG: limit text on the page but no clickable Continue found")
d1 = rd(L.PROBLEM_FILE)
assert "chat loaded" not in d1, d1
for w in ("PROBLEM:", "Text seen:", "STUCK", "DIAG:"):
    assert w in d1, (w, d1)
assert "chat loaded" in rd(L.LOG_FILE) and "STUCK" in rd(L.LOG_FILE)

# 2. the same line again at once is written once; a different profile / text is written
L.log("Profile 3", "STUCK: no sign of life for 120 s (no ping) - left open")
L.log("Profile 5", "STUCK: no sign of life for 120 s (no ping) - left open")
assert rd(L.PROBLEM_FILE).count("STUCK") == 2, rd(L.PROBLEM_FILE)

# 2a. 3.21: the extension's "ping silent" line reaches the diary
L.log("Profile 8", "ping silent for 16 s while the walk runs (diagnosis only): first tab: status=complete")
assert "ping silent" in rd(L.PROBLEM_FILE)

# 2b. summary / reset lines are in the diary; lines that differ only after 150 characters are NOT treated as repeats
L.log("-", "===== FINISHED: {'open': 3} =====")
L.log("-", "CHECK these profiles (see the lines above): B")
L.log("Profile 6", "will be opened again at 14 Dec 03:19 (reset time 14 Dec 03:14 + 5 min)")
L.log("Profile 7", "DIAG: " + "x" * 150 + " one")
L.log("Profile 7", "DIAG: " + "x" * 150 + " two")
t2 = rd(L.PROBLEM_FILE)
for w in ("FINISHED", "CHECK these profiles", "will be opened again", " one", " two"):
    assert w in t2, w

# 3. start marker is always written
L.diary("T [-] ===== start =====", "===== start =====", force=True)
assert "===== start =====" in rd(L.PROBLEM_FILE)

# 4. size cap: newest lines stay
L.PROBLEM_MAX_BYTES = 2000
for i in range(200):
    L.log("P", f"PROBLEM: number {i}")
txt = rd(L.PROBLEM_FILE)
assert len(txt.encode()) <= 2000 and "number 199" in txt and "number 0\n" not in txt, len(txt)

# 5. old lines are dropped
L.PROBLEM_MAX_BYTES = 300_000
ts = lambda days: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - days * 86400))
with open(L.PROBLEM_FILE, "w", encoding="utf-8") as f:
    f.write(f"{ts(30)} [-] PROBLEM: ancient\n{ts(1)} [-] PROBLEM: recent\n")
L.trim_problems()
txt = rd(L.PROBLEM_FILE)
assert "ancient" not in txt and "recent" in txt, txt

# 6. switched off = no file; an unwritable place never breaks log()
os.remove(L.PROBLEM_FILE)
L.PROBLEM_DIARY = False
L.log("P", "PROBLEM: off")
assert not os.path.exists(L.PROBLEM_FILE)
L.PROBLEM_DIARY = True
L.PROBLEM_FILE = os.path.join(d, "no_such_folder", "p.log")
L.log("P", "PROBLEM: unwritable")  # must not raise
assert "unwritable" in rd(L.LOG_FILE)
print("problem diary: OK")
