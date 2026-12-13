# 3.19: a silent profile is given up at once when the internet is fast, but gets a little more time (once) when the internet is slow.
import os, sys, time, threading, urllib.request, urllib.parse, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L


def run(slow, port, name):
    L.LOG_FILE = os.path.join(tempfile.mkdtemp(), "sim.log"); L.PLAN_FILE = os.path.join(tempfile.mkdtemp(), "plan.json"); L._plan_written = None
    L.PORT = port; L.STAY_ALIVE_AFTER_FINISH = False; L.LAUNCH_GAP = 0; L.WAIT_AFTER_CLICKS = 0
    L.PROFILE_SILENT_SECONDS = 4; L.NET_SLOW_EXTRA_SECONDS = 8
    L.find_chrome = lambda: "fake"; L.find_profiles = lambda: [name]
    L.close_old_chrome = lambda: None; L.check_extensions = lambda ps: False
    L.wait_for_ram = lambda: None; L.trim_log = lambda: None
    L.net_slow = lambda: (slow, "fake")

    def ping(p, done=0):
        u = f"http://127.0.0.1:{L.PORT}/ping?profile={urllib.parse.quote(p)}&done={done}&status=ok"
        urllib.request.urlopen(urllib.request.Request(u, headers={"X-CLC": "1"}), timeout=3).read()

    def worker(p):  # pings 2 s, is silent 6 s (more than the 4 s limit, less than 4 + 8), then finishes
        for _ in range(2): ping(p); time.sleep(1)
        time.sleep(6)
        for _ in range(3): ping(p, 1); time.sleep(1)

    L.launch = lambda chrome, p: threading.Thread(target=worker, args=(p,), daemon=True).start()
    L.main()
    return open(L.LOG_FILE).read()


# (a different profile name per run: the worker thread of the first run is still alive and would answer for the second)
fast = run(False, 18767, "A")
assert "[A] STUCK" in fast and "internet is slow" not in fast, fast
slow = run(True, 18768, "S")
assert "the internet is slow" in slow and "[S] STUCK" not in slow and "'open': 1" in slow, slow

# unit: the rules themselves
s = {"finished": False, "hello": 100.0, "last_ping": 100.0, "launched": 90.0}
L.PROFILE_SILENT_SECONDS = 120; L.PROFILE_MAX_SECONDS = 300
assert L.give_up_reason(s, 200.0, 90) is None
assert L.give_up_reason(s, 230.0, 90) == "silent"
s["extra"] = 90
assert L.give_up_reason(s, 230.0, 90) is None and L.give_up_reason(s, 320.0, 90) == "silent"
n = {"finished": False, "hello": None, "launched": 0.0}
assert L.give_up_reason(n, 80.0, 90) is None and L.give_up_reason(n, 95.0, 90) == "noext"
assert L.give_up_reason({"finished": True, "hello": None, "launched": 0.0}, 999.0, 90) is None
print("slow internet: OK")
