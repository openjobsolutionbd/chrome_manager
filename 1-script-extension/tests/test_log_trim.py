# 2.8/3.14: launcher.log stays small: old lines go, the size is capped, lines without a time stamp stay with their line.
import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L

L.LOG_FILE = os.path.join(tempfile.mkdtemp(), "t.log")
ts = lambda days: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - days * 86400))
with open(L.LOG_FILE, "w", encoding="utf-8") as f:
    f.write(f"{ts(5)} [-] old\n  continuation of old\n{ts(1)} [-] new\n  continuation of new\n")
L.trim_log()
txt = open(L.LOG_FILE, encoding="utf-8").read()
assert "old" not in txt and "continuation of new" in txt and "[-] new" in txt, txt
L.LOG_MAX_BYTES = 300
with open(L.LOG_FILE, "w", encoding="utf-8") as f:
    for i in range(100): f.write(f"{ts(0)} [-] line {i}\n")
L.trim_log()
txt = open(L.LOG_FILE, encoding="utf-8").read()
assert len(txt.encode()) <= 300 and "line 99" in txt and "line 0\n" not in txt, txt
print("log trim: OK")
