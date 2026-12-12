# 3.16: LauncherServer must not allow a second launcher on the same port on Windows (SO_REUSEADDR lets it). Checked here by the setting
# and, where the OS honours it, by really binding twice.
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L

assert L.LauncherServer.allow_reuse_address == (os.name != "nt")
if os.name == "nt":  # on Windows the second bind must fail
    a = L.LauncherServer(("127.0.0.1", 18767), L.Handler)
    try:
        L.LauncherServer(("127.0.0.1", 18767), L.Handler)
        raise SystemExit("FAILED: a second launcher could bind the same port")
    except OSError:
        pass
    finally:
        a.server_close()
print("port setting: OK")
