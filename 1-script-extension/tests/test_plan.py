# 3.19: profiles waiting for their limit reset are remembered across a restart and are NOT opened with the others.
import os, sys, time, json, threading, urllib.request, urllib.parse, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L

d = tempfile.mkdtemp()
L.LOG_FILE = os.path.join(d, "sim.log"); L.PLAN_FILE = os.path.join(d, "plan.json")
L.PORT = 18769; L.STAY_ALIVE_AFTER_FINISH = False; L.LAUNCH_GAP = 0; L.WAIT_AFTER_CLICKS = 0
L.find_chrome = lambda: "fake"; L.find_profiles = lambda: ["A", "B", "C", "D"]
L.close_old_chrome = lambda: None; L.check_extensions = lambda ps: False
L.wait_for_ram = lambda: None; L.trim_log = lambda: None; L.net_slow = lambda: (False, "fake")

# 1) save: waiting profiles are written, a re-opened (watched) one is not
now = time.time()
L.reset_due.update({"B": {"at": now + 3600, "tries": 0}, "C": {"at": now + 7200, "tries": 2}, "D": {"at": now - 10, "tries": 1, "reopened_at": now - 5}})
L.save_plan()
saved = json.load(open(L.PLAN_FILE))
assert set(saved) == {"B", "C"} and saved["C"]["tries"] == 2, saved
# nothing changed -> no rewrite
m = os.path.getmtime(L.PLAN_FILE); time.sleep(0.05); L.save_plan(); assert os.path.getmtime(L.PLAN_FILE) == m

# 2) load: "restart" = empty memory; unknown profile and absurd time are ignored; broken file is harmless
L.reset_due.clear()
json.dump({"B": {"at": now + 3600, "tries": 0}, "C": {"at": now - 60, "tries": 2}, "Z": {"at": now + 60, "tries": 0}, "A": {"at": now + 10 * 86400, "tries": 0}, "D": {"at": "x"}}, open(L.PLAN_FILE, "w"))
skip = L.load_plan(["A", "B", "C", "D"])
assert sorted(skip) == ["B", "C"] and set(L.reset_due) == {"B", "C"}, (skip, L.reset_due)
L.reset_due.clear()
open(L.PLAN_FILE, "w").write("{not json")
assert L.load_plan(["A", "B"]) == [] and L.reset_due == {}
os.remove(L.PLAN_FILE)
assert L.load_plan(["A", "B"]) == []
L.REMEMBER_RESET_TIMES = False
json.dump({"B": {"at": now + 3600, "tries": 0}}, open(L.PLAN_FILE, "w"))
assert L.load_plan(["A", "B"]) == []
L.REMEMBER_RESET_TIMES = True

# 3) a whole run: B waits for its reset (in the future) -> never opened; A, D are opened and finish
L.reset_due.clear(); L._plan_written = None
json.dump({"B": {"at": time.time() + 3600, "tries": 0}, "C": {"at": time.time() + 3600, "tries": 0}}, open(L.PLAN_FILE, "w"))
opened = []

def ping(p, done=0):
    u = f"http://127.0.0.1:{L.PORT}/ping?profile={urllib.parse.quote(p)}&done={done}&status=ok"
    urllib.request.urlopen(urllib.request.Request(u, headers={"X-CLC": "1"}), timeout=3).read()

def worker(p):
    opened.append(p)
    for _ in range(2): ping(p); time.sleep(0.5)
    for _ in range(3): ping(p, 1); time.sleep(0.5)

L.launch = lambda chrome, p: threading.Thread(target=worker, args=(p,), daemon=True).start()
# the end of main() waits for the planned profiles; run it in a thread and look at the result after the others are done
th = threading.Thread(target=L.main, daemon=True); th.start()
t = time.time()
while time.time() - t < 30 and "FINISHED" not in (open(L.LOG_FILE).read() if os.path.exists(L.LOG_FILE) else ""): time.sleep(0.3)
log = open(L.LOG_FILE).read()
assert sorted(opened) == ["A", "D"], opened
assert "[B] was waiting for its limit reset -> NOT opened now" in log and "2 more wait" in log, log
assert "[B] reset time" not in log, log
print("remember reset times: OK")
os._exit(0)  # main() keeps waiting for the planned profiles, as designed
