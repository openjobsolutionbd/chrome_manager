# 3.7: a profile that says hello and then goes silent must not block the batch (real HTTP server, fake Chrome).
import os, sys, time, threading, urllib.request, urllib.parse, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L

L.LOG_FILE = os.path.join(tempfile.mkdtemp(), "sim.log"); L.PLAN_FILE = os.path.join(tempfile.mkdtemp(), "plan.json")
L.PORT = 18765; L.STAY_ALIVE_AFTER_FINISH = False; L.LAUNCH_GAP = 0; L.WAIT_AFTER_CLICKS = 1; L.PROFILE_SILENT_SECONDS = 6
L.find_chrome = lambda: "fake"; L.find_profiles = lambda: ["A", "B", "C", "D", "E"]
L.close_old_chrome = lambda: None; L.check_extensions = lambda ps: False
L.wait_for_ram = lambda: None; L.trim_log = lambda: None
L.net_slow = lambda: (False, "fake: fast internet")  # 3.19: no real network in the test


def ping(p, done=0):
    u = f"http://127.0.0.1:{L.PORT}/ping?profile={urllib.parse.quote(p)}&done={done}&status=ok"
    urllib.request.urlopen(urllib.request.Request(u, headers={"X-CLC": "1"}), timeout=3).read()


def worker(p):
    if p == "B":  # says hello, pings 2 s, then dies
        for _ in range(2): ping(p); time.sleep(1)
        return
    for _ in range(3): ping(p); time.sleep(1)
    for _ in range(4): ping(p, 1); time.sleep(1)


L.launch = lambda chrome, p: threading.Thread(target=worker, args=(p,), daemon=True).start()
t = time.time(); L.main(); took = time.time() - t
log = open(L.LOG_FILE).read()
assert "[B] STUCK" in log, log
assert "FINISHED" in log and "'stuck': 1" in log, log
assert took < 60, took
print(f"silent profile: OK ({took:.0f} s)")
