// Logic tests of extension/background.js with a MOCK chrome object (no browser). Run: node tests/test_extension.js
const fs = require("fs"), vm = require("vm"), path = require("path"), assert = require("assert");
const same = (a, b, m) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b), m);
const src = fs.readFileSync(path.join(__dirname, "..", "extension", "background.js"), "utf8");

function load({ userAtAgoMs = null, winState = "normal", focused = false, tabsInWindows = [] } = {}) {
  const h = { listener: null, installed: null, created: [], updates: [], reloaded: [], removed: [], urls: [] };
  const store = { userAt: userAtAgoMs == null ? {} : { 7: Date.now() - userAtAgoMs, ...(h.extra || {}) } };
  const chrome = {
    runtime: { getManifest: () => ({ version: "3.20" }), getURL: (p) => p, onMessage: { addListener: (f) => (h.listener = f) }, onInstalled: { addListener: (f) => (h.installed = f) }, reload() {} },
    alarms: { create() {}, onAlarm: { addListener() {} } },
    storage: { session: { get: async () => store, set: async () => {} }, local: { get: async () => ({}), set: async () => {} } },
    windows: { getAll: async () => [{ id: 1, focused: false }, { id: 2, focused: false }, { id: 3, focused: true }], get: async () => ({ state: winState, focused }), update: async (id, o) => h.updates.push(o), remove: async (id) => h.removed.push(id), onRemoved: { addListener() {} }, onFocusChanged: { addListener() {} } },
    tabs: { create: async (o) => h.created.push(o), query: async () => tabsInWindows, reload: async (id) => h.reloaded.push(id), remove: async () => {}, onRemoved: { addListener() {} } },
  };
  const ctx = { chrome, fetch: async (u) => (h.urls.push(String(u)), { text: async () => "", json: async () => ({ version: "3.20" }) }), console, setTimeout, Date, encodeURIComponent, URL, Promise, Set, JSON, Math, Object, Array };
  vm.createContext(ctx); vm.runInContext(src, ctx);
  h.store = store; return h;
}
const sender = { tab: { id: 1, windowId: 7, active: true } };
const openAndBackground = (h) => new Promise((res) => h.listener({ type: "openTabs", urls: ["a", "b"], activeFirst: true, profile: "P" }, sender, () => { h.listener({ type: "background" }, sender); setTimeout(res, 30); }));

(async () => {
  let h = load(); await openAndBackground(h);
  same(h.created.map((c) => c.active), [true, false], "idle owner: first tab in front");
  same(h.updates, [{ state: "maximized" }], "idle owner, not maximized: maximize");
  h = load({ winState: "maximized" }); await openAndBackground(h);
  same(h.updates, [], "already maximized: no update");
  h = load({ userAtAgoMs: 10000 }); await openAndBackground(h);
  same(h.created.map((c) => c.active), [false, false], "owner typed 10 s ago: no tab in front");
  same(h.updates, [], "owner typed 10 s ago: no maximize");
  h = load({ userAtAgoMs: 300000 }); await openAndBackground(h);
  same(h.created.map((c) => c.active), [true, false], "owner typed 5 min ago: normal");
  h = load({ focused: true }); await openAndBackground(h);
  same(h.created.map((c) => c.active), [false, false], "focused window: no tab in front");
  same(h.updates, [], "focused window: no maximize");
  // 3.11: re-arm tabs after a reload; window 1 typed in 60 s ago (busy), window 3 focused (busy), window 2 idle
  h = load({ tabsInWindows: [{ id: 11, windowId: 1 }, { id: 22, windowId: 2 }, { id: 33, windowId: 3 }] });
  h.store.userAt = { 1: Date.now() - 60000 };
  await h.installed({ reason: "update" });
  same(h.reloaded, [22], "only the idle window's tab is reloaded");
  h.reloaded.length = 0; await h.installed({ reason: "install" }); await h.installed({ reason: "chrome_update" });
  same(h.reloaded, [], "only reason 'update' re-arms");
  // 3.13: limit seen -> EVERY window of the profile closes (also the focused one, id 3) and no "kept" is sent
  h = load(); h.listener({ type: "limit", profile: "P", line: "You are out of free messages until 2:30 PM" }, sender, () => {});
  await new Promise((r) => setTimeout(r, 900));
  same(h.removed, [1, 2, 3], "limit: all windows close, also the focused one");
  assert.ok(h.urls.some((u) => u.includes("/limit?") && u.includes("2%3A30%20PM") && !u.includes("kept")), "limit line with the time reaches launcher.py");
  console.log("extension logic: OK");
})().catch((e) => { console.error("FAILED:", e.message); process.exit(1); });
