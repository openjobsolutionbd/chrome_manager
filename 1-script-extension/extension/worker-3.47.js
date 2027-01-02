// 3.43 (real 3.42 log: 32 of 33 profiles ran an old background.js although the new files were in the folder): Chrome keeps the saved copy of
// this script for an unpacked extension, also after a restart and a higher version number. A NEW FILE NAME makes it read the script again
// (tested in Chrome 158). Copies older than 3.38 could not notice this by themselves.
// 3.46: ONE new name was not enough. The next versions kept the name worker.js, so Chrome went on running the old copy again (reproduced
// in Chrome 158, also with registration.update()). So the VERSION IS PART OF THE FILE NAME: at every version bump rename this file and
// change manifest.json with it (CI checks this).
const BASE = "http://127.0.0.1:8765";

async function call(path) {
  try {
    const r = await fetch(BASE + path, { headers: { "X-CLC": "1" } });
    return (await r.text()).trim();
  } catch (e) {
    return ""; // Python not running: ignore
  }
}

// 3.8 (owner): the extension reloads ITSELF when the files in its folder are newer than the running copy, so after new files are
// copied into the folder nobody has to press the reload button (chrome://extensions) in every profile. Once a minute it reads
// manifest.json from disk; a different version number than the running one means new files. It never reloads while a walk is
// running (the first tab pings every second), and at most 3 times in 30 minutes (no endless loop). The very first time (to get
// this feature in) the reload button still has to be pressed by hand once per profile.
// 3.38: the version of THIS script. Real 3.37 log: the folder held the new files and the manifest said 3.37, but Chrome still ran an
// older background script in some profiles (it kept the copy it had). CI checks that this equals manifest.json.
const CODE_VERSION = "3.47";
const SELFCHECK_IDLE_MS = 120 * 1000;     // no walk activity for this long = safe to reload
const SELFCHECK_MAX_RELOADS = 3;          // per SELFCHECK_WINDOW_MS
const SELFCHECK_WINDOW_MS = 30 * 60 * 1000;
let lastPing = 0;                          // last time the first tab pinged
let lastWalkPing = 0;                      // 3.38: last ping of a walk that is still running (a finished or failed one does not count)
async function selfCheck() {
  try {
    const running = chrome.runtime.getManifest().version;
    const r = await fetch(chrome.runtime.getURL("manifest.json"), { cache: "no-store" });
    const disk = (await r.json()).version;
    if (!disk || (disk === running && disk === CODE_VERSION)) return "same";
    if (Date.now() - lastWalkPing < SELFCHECK_IDLE_MS) return "busy";
    const got = await chrome.storage.local.get("selfReloads");
    const now = Date.now();
    const recent = (got.selfReloads || []).filter((t) => now - t < SELFCHECK_WINDOW_MS);
    if (recent.length >= SELFCHECK_MAX_RELOADS) return "limit";
    recent.push(now);
    await chrome.storage.local.set({ selfReloads: recent });
    await Promise.race([call(`/log?profile=&msg=${encodeURIComponent(`extension files on disk are v${disk}, running v${running} (background script v${CODE_VERSION}) -> reloading itself`)}`), new Promise((res) => setTimeout(res, 500))]);
    chrome.runtime.reload();
    return "reloading";
  } catch (e) {
    return "error";
  }
}
// 3.11: after ANY reload of the extension (self-reload or the owner's reload button) the claude.ai tabs that were open before still run the
// OLD content script, which is dead ("Extension context invalidated"): no Continue clicks, no close at the limit. A page reload gives them
// the new script. Only tabs of windows the owner is NOT using (not focused, no input for 10 minutes) are reloaded, because a reload can
// lose an unsent message. A chat tab opened by the walk keeps its #job address and only re-checks its chat once more (harmless).
try {
  chrome.runtime.onInstalled.addListener(async (d) => {
    if (!d || d.reason !== "update") return;
    try {
      const busy = new Set(await busyWindows());
      const tabs = await chrome.tabs.query({ url: "https://claude.ai/chat/*" });
      for (const t of tabs) if (!busy.has(t.windowId)) chrome.tabs.reload(t.id).catch(() => {});
      // 3.42 (real 3.41 log: an old background script reloaded the extension 2 s after Profile 4's window opened; its chat-list tab was
      // left with a dead script and the profile did not answer): a launcher tab (#cm=) in a window with NO chat tab has not walked yet, so
      // it is loaded again. Nothing can be typed on that page, so a focused window does not matter.
      const lists = await chrome.tabs.query({ url: ["https://claude.ai/chats*", "https://claude.ai/recents*"] });
      const withChats = new Set(tabs.map((t) => t.windowId));
      for (const t of lists) if (/[#&]cm=/.test(t.url || "") && !withChats.has(t.windowId)) chrome.tabs.reload(t.id).catch(() => {});
    } catch (e) {}
  });
} catch (e) {}
try {
  chrome.alarms.create("clc-selfcheck", { periodInMinutes: 1 });
  chrome.alarms.onAlarm.addListener((a) => { if (a.name === "clc-selfcheck") selfCheck(); });
} catch (e) {}

// 3.3 (owner, 2026-12-09): the window the owner is working in must stay in front, everything else runs in the background.
// MINIMIZE_NEW_WINDOWS: a window opened by launcher.py is minimized at once, and its chat tabs open without coming to the front.
// Set it to false to get the old behaviour back (maximized window, first chat tab in front).
// 3.5: default is now FALSE. The repo's own notes (2026-12-06, real logs) show that chat tabs that are NOT in front load slowly
// (52 s) and gave 0 Continue clicks in 173 chats; a minimized window is the same situation or worse. Turn it on only after a real
// test on 3 profiles shows Continue clicks still work (look for "Continue clicked" in launcher.log).
const MINIMIZE_NEW_WINDOWS = false;
// A window counts as "in use by the owner" while it is the focused window, or while the owner has clicked / typed / scrolled in
// one of its claude.ai tabs within this time. (3.13: no longer protects a window from the limit close; it still keeps the 3.11 page re-arm away from such a window.)
const USER_BUSY_MS = 10 * 60 * 1000;

// 3.9 (owner): stillness. While the owner has clicked / typed / scrolled in a window within this time, nothing of ours may change
// that window: no new chat tab comes to the front of his tab, and the window is not maximized again.
const OWNER_QUIET_MS = 60 * 1000;
async function ownerTypedRecently(winId) {
  try {
    const u = (await chrome.storage.local.get("userAt")).userAt || {};
    return Date.now() - (u[winId] || 0) < OWNER_QUIET_MS;
  } catch (e) {
    return false;
  }
}

// 3.10: the window that has the keyboard focus is the one the owner is in (he may be only reading, no typing)
async function windowFocused(winId) {
  try {
    return !!(await chrome.windows.get(winId)).focused;
  } catch (e) {
    return false;
  }
}

// 3.39 (real log 2026-12-28: a profile opened 3 times kept 3 chat-list windows): a new walk closes the chat-list tabs that earlier openings
// left behind. ONLY tabs on the chat list that launcher.py opened (#cm= in the address, or remembered here), never a chat, never the new tab,
// never a tab of the focused window (the owner is in it). Never throws.
async function closeOldListTabs(newTabId) {
  try {
    const known = (await chrome.storage.session.get("walkTabs")).walkTabs || [];
    const tabs = await chrome.tabs.query({ url: ["https://claude.ai/chats*", "https://claude.ai/recents*"] });
    let closed = 0;
    for (const t of tabs) {
      if (t.id === newTabId || !(known.includes(t.id) || /[#&]cm=/.test(t.url || ""))) continue;
      if (await windowFocused(t.windowId)) continue;
      try { await chrome.tabs.remove(t.id); closed++; } catch (e) {}
    }
    await chrome.storage.session.set({ walkTabs: [newTabId] });
    return closed;
  } catch (e) {
    return 0;
  }
}

// windows of this profile the owner is using right now
async function busyWindows() {
  const wins = await chrome.windows.getAll();
  let u = {};
  try { u = (await chrome.storage.local.get("userAt")).userAt || {}; } catch (e) {}
  const now = Date.now();
  return wins.filter((w) => w.focused || now - (u[w.id] || 0) < USER_BUSY_MS).map((w) => w.id);
}

// close every window of this profile = this profile's Chrome closes.
// 3.13 (owner, 2026-12-12): ALWAYS, also the window the owner is working in. (3.3-3.12 kept a window he was using; he did not want that:
// "whenever the limit shows, the profile closes". launcher.py opens the profile again after the reset time.) content.js asks again
// after 30 s while the limit text is still there, in case a window was left.
async function closeAll() {
  const wins = await chrome.windows.getAll();
  wins.forEach((w) => chrome.windows.remove(w.id).catch(() => {}));
}

const LIMIT_TELL_MAX_MS = 10000; // 3.35 (was 3 s, one try)
const q = (s) => encodeURIComponent(s || "");

// 3.21 (DIAGNOSIS ONLY, changes nothing): the real log of 2026-12-13 shows profiles whose first tab stopped pinging right after the chat tabs
// were opened (launcher.py: "STUCK: no sign of life for 120 s (no ping)") although RAM, CPU and internet were fine, and that worked normally
// later. The reason is not known. When the pings stop for PING_SILENT_MS while a walk is running, ONE log line says what the first tab, the chat
// tabs and the window look like at that moment (tab status, in front, discarded; window focused/state; how long this background script runs:
// a small number = it was restarted). It clicks nothing, closes nothing, opens nothing; every error in it is swallowed.
const PING_SILENT_MS = 15000;          // no ping for this long = write the line
const PING_WATCH_EVERY_MS = 5000;      // how often the silence is checked
const PING_WATCH_MAX_MS = 10 * 60 * 1000; // a watch ends by itself after this long
const WORKER_STARTED = Date.now();
let pingWatch = null;
function stopPingWatch() {
  try {
    if (pingWatch) { clearInterval(pingWatch.timer); clearTimeout(pingWatch.cap); }
  } catch (e) {}
  pingWatch = null;
}
function startPingWatch(profile, firstTabId, winId, chatTabIds) {
  try {
    stopPingWatch();
    const w = { profile, firstTabId, winId, chatTabIds, startedAt: Date.now() };
    pingWatch = w;
    w.cap = setTimeout(() => { if (pingWatch === w) stopPingWatch(); }, PING_WATCH_MAX_MS);
    w.timer = setInterval(async () => {
      try {
        if (pingWatch !== w) return;
        const silent = Date.now() - Math.max(lastPing, w.startedAt);
        if (silent < PING_SILENT_MS) return;
        stopPingWatch(); // one line per watch
        const tabInfo = async (id) => {
          try {
            const t = await chrome.tabs.get(id);
            return `status=${t.status}, in front=${!!t.active}, discarded=${!!t.discarded}`;
          } catch (e) {
            return "tab is gone";
          }
        };
        let win = "?";
        try { const x = await chrome.windows.get(winId); win = `${x.focused ? "focused" : "not focused"}, ${x.state}`; } catch (e) { win = "window is gone"; }
        const chats = [];
        for (let i = 0; i < (chatTabIds || []).length; i++) chats.push(`chat tab ${i + 1}: ${await tabInfo(chatTabIds[i])}`);
        const line = `ping silent for ${Math.round(silent / 1000)} s while the walk runs (diagnosis only): first tab: ${await tabInfo(firstTabId)}; ${chats.join("; ") || "no chat tab id"}; window: ${win}; background script running for ${Math.round((Date.now() - WORKER_STARTED) / 1000)} s`;
        call(`/log?profile=${q(profile)}&msg=${q(line)}`);
      } catch (e) {}
    }, PING_WATCH_EVERY_MS);
  } catch (e) {}
}
try {
  // the first tab was closed (normal end of the walk) or the whole window is gone: nothing to watch any more
  chrome.tabs.onRemoved.addListener((id) => { if (pingWatch && pingWatch.firstTabId === id) stopPingWatch(); });
} catch (e) {}

// 3.41 (real 3.39 log: "first tab (chat list) closed" written twice): the last walk ping and the 1-second ping can both be answered "finished"
const closingTabs = new Set();

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  const winId = sender.tab && sender.tab.windowId;

  // all waiting happens here: timers of covered/hidden Chrome windows get slowed down
  if (msg.type === "sleep") {
    setTimeout(() => sendResponse(true), msg.ms);
    return true;
  }
  // 3.3: was "maximize". The new window goes to the background (minimized) so the window the owner works in stays in front.
  if (msg.type === "background" && winId != null) {
    (async () => {
      try {
        if (MINIMIZE_NEW_WINDOWS) {
          await chrome.windows.update(winId, { state: "minimized" });
          return;
        }
        // 3.9: launcher.py already starts Chrome maximized; maximizing again can pull the window to the front. Only when needed,
        // and never in a window the owner is working in.
        if (await ownerTypedRecently(winId)) return;
        const w = await chrome.windows.get(winId);
        if (w.focused) return; // 3.10: the owner is in this window: do not resize it under his hands
        if (w.state !== "maximized") await chrome.windows.update(winId, { state: "maximized" });
      } catch (e) {}
    })();
    return;
  }
  // 3.10: only for the log: is this tab's window in front, is the tab itself in front? (evidence that background work works)
  if (msg.type === "frontState" && winId != null) {
    chrome.windows.get(winId).then(
      (w) => sendResponse({ win: !!w.focused, state: w.state, tab: !!(sender.tab && sender.tab.active) }),
      () => sendResponse(null)
    );
    return true;
  }
  // 3.3: the owner clicked / typed / scrolled in a claude.ai tab of this window (real input only, content.js checks isTrusted)
  if (msg.type === "userActive" && winId != null) {
    // 3.45: storage.local, not storage.session: Chrome empties session storage when the extension reloads, so right after a
    // self-reload the windows the owner had just used were reloaded too (an unsent message could be lost). Old entries are dropped.
    chrome.storage.local.get("userAt").then((d) => {
      const now = Date.now();
      const userAt = Object.fromEntries(Object.entries(d.userAt || {}).filter(([, t]) => now - t < USER_BUSY_MS));
      userAt[winId] = now;
      chrome.storage.local.set({ userAt });
    }).catch(() => {});
    return;
  }
  // 3.6 (owner): before chat tabs are opened, ask launcher.py whether the PC is too busy (RAM at 80 % or CPU at 70 %). "wait" -> content.js waits.
  if (msg.type === "gate") {
    call(`/gate?profile=${q(msg.profile)}`).then((r) => sendResponse(r === "wait" ? "wait" : "go"));
    return true;
  }
  if (msg.type === "log") {
    call(`/log?profile=${q(msg.profile)}&msg=${q(msg.msg)}`);
    return;
  }
  if (msg.type === "limit") {
    // the extension closes the profile itself (v2.1). It still tells launcher.py (for the log and the
    // batch), waits at most LIMIT_TELL_MAX_MS for the answer (3.28; was 0.6 s: real logs lost limit reports, so the profile was never planned for re-opening), then closes whether or not launcher.py answered.
    // Only a tab that carries a profile name (opened by launcher.py) may close Chrome.
    // 3.13: no window is kept any more (the line also carries the reset time, launcher.py plans the re-opening from it).
    stopPingWatch(); // 3.21: the profile closes now, pings will stop (normal)
    if (msg.profile) {
      // 3.35: one lost report = the profile is never opened again. So it is sent again (every second) until launcher.py answers "ok";
      // after LIMIT_TELL_MAX_MS the profile closes anyway (launcher.py not running).
      const told = (async () => {
        const end = Date.now() + LIMIT_TELL_MAX_MS;
        while ((await call(`/limit?profile=${q(msg.profile)}&line=${q(msg.line)}`)) !== "ok" && Date.now() < end)
          await new Promise((r) => setTimeout(r, 1000));
      })();
      Promise.race([told, new Promise((r) => setTimeout(r, LIMIT_TELL_MAX_MS))]).then(() => closeAll());
    }
    return;
  }
  if (msg.type === "ping") {
    lastPing = Date.now();
    if (!msg.done) lastWalkPing = lastPing;
    if (msg.done) stopPingWatch(); // 3.21: the walk is over, nothing to watch
    // 2.9: launcher.py never says "close" any more. A profile is closed only by the limit message (above).
    const tabId = sender.tab && sender.tab.id, tabWin = sender.tab && sender.tab.windowId;
    call(`/ping?profile=${q(msg.profile)}&run=${q(msg.run)}&done=${msg.done ? 1 : 0}&status=${q(msg.status)}&bg=${CODE_VERSION}`).then(async (reply) => {
      // 3.1: launcher.py says "finished" after a normal finish: the first (list) tab is no longer needed, so only the chat tabs stay.
      // Only when the walk opened chat tabs and there is another tab in the window (closing the last tab would close the window).
      if (reply !== "finished" || !msg.closeMe || tabId == null || closingTabs.has(tabId)) return;
      closingTabs.add(tabId);
      try {
        const tabs = await chrome.tabs.query({ windowId: tabWin });
        if (tabs.length > 1) {
          // 3.7: the log line now says WHICH page was closed and how many tabs are left (log 2026-12-10 showed 6-7 of these lines
          // in one second for one profile; only ONE tab, the chat list, should ever be closed). Only the path is logged, never the address after #.
          let where = "?";
          try { where = new URL(sender.tab.url).pathname; } catch (e) {}
          await chrome.tabs.remove(tabId);
          call(`/log?profile=${q(msg.profile)}&msg=${q(`first tab (chat list) closed (page ${where}, ${tabs.length - 1} tab(s) left); the chat tabs stay open`)}`);
        } else closingTabs.delete(tabId); // nothing closed: a later ping may try again
      } catch (e) {
        closingTabs.delete(tabId);
      }
    });
    return;
  }
  // open the given chats, each in its own tab.
  // 3.27 (owner 2026-12-20 + his real 3.26 log: ALL 15 chat-tab openings were followed in the same second by a "focus guard: a new Chrome window took the
  // front" line): a tab created with active:true makes Chrome raise its window again, so every profile took the front TWICE (at launch, and when its chat
  // tabs opened). Now NO chat tab is created active, so the window stays where it is. The same log shows hidden chat tabs load as fast as the one in front
  // (15-20 s both; "Continue" clicks and limit texts were found in hidden tabs).
  if (msg.type === "openTabs" && winId != null) {
    (async () => {
      const chatTabIds = [];
      const r = await Promise.all(
        msg.urls.map((url, i) =>
          chrome.tabs.create({ windowId: winId, url, active: false }).then(
            (t) => { try { if (t && t.id != null) chatTabIds[i] = t.id; } catch (e) {} return 1; }, // 3.21: only the tab id is kept (for the diagnosis line)
            (e) => {
              // 2.7: the reason used to be thrown away, so the log only said "0 of N chat tabs could be opened"
              call(`/log?profile=${q(msg.profile)}&msg=${q("could not open a chat tab: " + ((e && e.message) || e))}`);
              return 0;
            }
          )
        )
      );
      if (sender.tab && sender.tab.id != null && msg.profile) startPingWatch(msg.profile, sender.tab.id, winId, chatTabIds.filter((x) => x != null)); // 3.21
      sendResponse(r.reduce((a, b) => a + b, 0));
    })();
    return true;
  }
  // one key per chat tab, so tabs finishing at the same moment do not overwrite each other
  if (msg.type === "jobDone") {
    chrome.storage.session.set({ [`job_${msg.run}_${msg.n}`]: true });
    return;
  }
  if (msg.type === "jobCount") {
    const keys = Array.from({ length: msg.total }, (_, i) => `job_${msg.run}_${i + 1}`);
    chrome.storage.session.get(keys).then((d) => sendResponse(Object.keys(d).length));
    return true;
  }
  if (msg.type === "shouldScan" && winId != null) {
    chrome.storage.session.get("scanned").then((d) => {
      const scanned = d.scanned || {};
      const tabId = sender.tab && sender.tab.id;
      const prev = scanned[winId];
      // 3.4: a walk that was STARTED but not FINISHED is resumed when the SAME tab asks again (the page was reloaded in the
      // middle of it). A finished walk, or another tab of the window, is refused as before. Chats that are already done show
      // no Continue button any more, so nothing is clicked twice.
      if (prev && !(prev.state === "running" && prev.tabId === tabId)) return sendResponse(false);
      scanned[winId] = { state: "running", tabId };
      chrome.storage.session.set({ scanned }).then(() => sendResponse(prev ? "resume" : true));
      if (!prev && tabId != null) {
        closeOldListTabs(tabId).then((n) => { if (n) call(`/log?profile=${q(msg.profile)}&msg=${q(`closed ${n} old chat-list tab(s) left by earlier openings`)}`); });
      }
    });
    return true; // async answer
  }
  if (msg.type === "walkFinished" && winId != null) {
    chrome.storage.session.get("scanned").then((d) => {
      const scanned = d.scanned || {};
      scanned[winId] = { state: "done", tabId: sender.tab && sender.tab.id };
      chrome.storage.session.set({ scanned });
    });
    return false;
  }
});
