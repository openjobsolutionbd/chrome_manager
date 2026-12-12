# Logic test of the 3.9 focus guard with a FAKE Windows API (runs anywhere; the real Windows calls are not covered here).
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import launcher as L


class Fake:
    def __init__(s):
        s.fg = 0; s.chrome = {}; s.alive = set(); s.calls = []; s.refuse = False
    def foreground(s): return s.fg
    def chrome_windows(s): return dict(s.chrome)
    def usable(s, h): return h in s.alive
    def give_back(s, h):
        s.calls.append(h)
        if s.refuse: return False
        s.fg = h; return True


def run(script, refuse=False):
    api = Fake(); api.alive = {1, 5}; api.chrome = {5: True}; api.refuse = refuse
    g = L.FocusGuard(api, lambda p, m: None)
    for t, act in script:
        act(api); g.tick(t, 15.0)
    return api.calls


def add(h, fg=True):
    def f(a):
        a.chrome[h] = True; a.alive.add(h)
        if fg: a.fg = h
    return f


def setfg(h): return lambda a: setattr(a, "fg", h)
nop = lambda a: None

assert run([(0, setfg(1)), (1, add(10)), (1.1, nop)]) == [1], "owner in another app must get the front back"
assert run([(0, setfg(5)), (1, add(10)), (1.1, nop)]) == [5], "owner in an old Chrome window must get the front back"
assert run([(0, setfg(1)), (1, add(10, fg=False)), (2, setfg(1)), (20, setfg(10)), (21, nop)]) == [], "owner clicking the new window later must be left alone"
assert run([(0, setfg(1)), (30, add(11)), (30.1, nop)]) == [], "a window opened after the guard time is not ours"
assert run([(0, setfg(1)), (1, add(10)), (1.2, nop), (5, nop), (8, nop)], refuse=True) == [1, 1, 1], "refused: retry only while the window is young"
print("focus guard: OK")
