# 3.22: the launcher opens a profile only while the owner is NOT typing / moving the mouse (fake input clock, fake Popen, fake Windows API).
import os, sys, time, types, tempfile, ctypes
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L

d = tempfile.mkdtemp()
L.LOG_FILE = os.path.join(d, "launcher.log"); L.PROBLEM_FILE = os.path.join(d, "problems.log")
rd = lambda p: open(p, encoding="utf-8").read() if os.path.exists(p) else ""
L.WAIT_FOR_IDLE = True; L.IDLE_SECONDS = 15; L.IDLE_MAX_WAIT_SECONDS = 600; L.IDLE_POLL_SECONDS = 0.02

# ---- 1. idle_seconds() against a FAKE Windows API (the real one exists only on Windows) ----
real_idle, real_os = L.idle_seconds, L.os


def windows_idle(dw_time, tick, ok=True, broken=False):
    def GetLastInputInfo(ref):
        if not ok:
            return 0
        ref._obj.dwTime = dw_time
        return 1

    def GetTickCount():
        return tick

    saved = getattr(ctypes, "windll", None)
    ctypes.windll = None if broken else types.SimpleNamespace(
        user32=types.SimpleNamespace(GetLastInputInfo=GetLastInputInfo),
        kernel32=types.SimpleNamespace(GetTickCount=GetTickCount))
    L.os = types.SimpleNamespace(name="nt")
    try:
        return real_idle()
    finally:
        L.os = real_os
        if saved is None:
            del ctypes.windll
        else:
            ctypes.windll = saved


assert abs(windows_idle(90000, 100000) - 10.0) < 1e-9, "10 s since the last input"
assert abs(windows_idle(0xFFFFFF00, 0x100) - 0.512) < 1e-9, "the 32-bit tick counter wrapped around between the two readings"
assert windows_idle(1, 2, ok=False) is None, "GetLastInputInfo failed -> unreadable"
assert windows_idle(1, 2, broken=True) is None, "no Windows API at all -> unreadable"
if os.name != "nt":
    assert real_idle() is None, "other systems: unreadable, so no waiting"

# ---- 2. launch() with a fake input clock and a fake Chrome ----
opened = []


class FakePopen:
    def __init__(self, cmd, *a, **k):
        opened.append(cmd)


real_popen = L.subprocess.Popen
L.subprocess.Popen = FakePopen


def run(readings, p="P"):
    # readings: what idle_seconds() answers one after the other (the last answer repeats); returns (seconds it took, calls, start time)
    it, cur, calls = iter(readings), [readings[0]], [0]

    def fake():
        calls[0] += 1
        try:
            cur[0] = next(it)
        except StopIteration:
            pass
        return cur[0]

    L.idle_seconds = fake
    opened.clear()
    t = time.time()
    L.launch("chrome", p)
    return time.time() - t, calls[0], t


count = lambda s: rd(L.LOG_FILE).count(s)

# owner busy for 3 readings, then idle: waits, logs once, opens ONE Chrome, and the focus guard time starts only after the wait
took, calls, t0 = run([2.0, 2.0, 2.0, 20.0])
assert calls == 4 and took >= 0.05, (calls, took)
assert len(opened) == 1 and "--profile-directory=P" in opened[0], opened
assert count("owner is working") == 1 and count("owner stopped working") == 1, rd(L.LOG_FILE)
assert L.focus_guard_until - L.FOCUS_GUARD_SECONDS >= t0 + 0.05, "focus guard time must start after the wait"

# already idle: no waiting, no new log line
before = count("owner is working")
took, calls, _ = run([100.0])
assert calls == 1 and took < 0.5 and len(opened) == 1 and count("owner is working") == before

# unreadable (not Windows): no waiting
took, calls, _ = run([None])
assert calls == 1 and took < 0.5 and len(opened) == 1

# switched off: the clock is not even looked at
L.WAIT_FOR_IDLE = False
took, calls, _ = run([1.0])
assert calls == 0 and took < 0.5 and len(opened) == 1
L.WAIT_FOR_IDLE = True

# the owner never stops: opened anyway after the maximum, and the line goes to the problem diary
L.IDLE_MAX_WAIT_SECONDS = 0.15
took, calls, _ = run([1.0])
assert took >= 0.14 and len(opened) == 1, took
assert "opening anyway (owner kept working)" in rd(L.LOG_FILE)
assert "owner kept working" in rd(L.PROBLEM_FILE), "this line must reach problems.log"
L.IDLE_MAX_WAIT_SECONDS = 600

# the clock becomes unreadable while waiting: no endless waiting
took, calls, _ = run([2.0, None])
assert len(opened) == 1 and count("cannot be read any more") == 1

L.subprocess.Popen = real_popen
print("idle wait: OK")
