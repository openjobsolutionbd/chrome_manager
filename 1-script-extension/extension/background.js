const BASE = "http://127.0.0.1:8765";

async function call(path) {
  try {
    const r = await fetch(BASE + path, { headers: { "X-CLC": "1" } });
    return (await r.text()).trim();
  } catch (e) {
    return ""; // Python not running: ignore
  }
}

// close every window of this profile = this profile's Chrome closes
async function closeAll() {
  const wins = await chrome.windows.getAll();
  wins.forEach((w) => chrome.windows.remove(w.id).catch(() => {}));
}

const q = (s) => encodeURIComponent(s || "");

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  const winId = sender.tab && sender.tab.windowId;

  // all waiting happens here: timers of covered/hidden Chrome windows get slowed down
  if (msg.type === "sleep") {
    setTimeout(() => sendResponse(true), msg.ms);
    return true;
  }
  if (msg.type === "maximize" && winId != null) {
    chrome.windows.update(winId, { state: "maximized" }).catch(() => {});
    return;
  }
  if (msg.type === "log") {
    call(`/log?profile=${q(msg.profile)}&msg=${q(msg.msg)}`);
    return;
  }
  if (msg.type === "limit") {
    // the extension closes the profile itself (v2.1). It still tells launcher.py (for the log and the
    // batch), waits at most 0.6 s for the answer (2.6; was 1.5 s), then closes whether or not launcher.py answered.
    // Only a tab that carries a profile name (opened by launcher.py) may close Chrome.
    if (msg.profile) {
      const told = call(`/limit?profile=${q(msg.profile)}&line=${q(msg.line)}`);
      Promise.race([told, new Promise((r) => setTimeout(r, 600))]).then(() => closeAll());
    }
    return;
  }
  if (msg.type === "ping") {
    // 2.9: launcher.py never says "close" any more. A profile is closed only by the limit message (above).
    const tabId = sender.tab && sender.tab.id, tabWin = sender.tab && sender.tab.windowId;
    call(`/ping?profile=${q(msg.profile)}&done=${msg.done ? 1 : 0}&status=${q(msg.status)}`).then(async (reply) => {
      // 3.1: launcher.py says "finished" after a normal finish: the first (list) tab is no longer needed, so only the chat tabs stay.
      // Only when the walk opened chat tabs and there is another tab in the window (closing the last tab would close the window).
      if (reply !== "finished" || !msg.closeMe || tabId == null) return;
      try {
        const tabs = await chrome.tabs.query({ windowId: tabWin });
        if (tabs.length > 1) {
          await chrome.tabs.remove(tabId);
          call(`/log?profile=${q(msg.profile)}&msg=${q("first tab (chat list) closed; the chat tabs stay open")}`);
        }
      } catch (e) {}
    });
    return;
  }
  // open the given chats, each in its own tab. activeFirst: the first of them comes to the front
  // (a tab in front loads much faster than one in the background)
  if (msg.type === "openTabs" && winId != null) {
    Promise.all(
      msg.urls.map((url, i) =>
        chrome.tabs.create({ windowId: winId, url, active: !!msg.activeFirst && i === 0 }).then(
          () => 1,
          (e) => {
            // 2.7: the reason used to be thrown away, so the log only said "0 of N chat tabs could be opened"
            call(`/log?profile=${q(msg.profile)}&msg=${q("could not open a chat tab: " + ((e && e.message) || e))}`);
            return 0;
          }
        )
      )
    ).then((r) => sendResponse(r.reduce((a, b) => a + b, 0)));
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
      if (scanned[winId]) return sendResponse(false);
      scanned[winId] = true;
      chrome.storage.session.set({ scanned }).then(() => sendResponse(true));
    });
    return true; // async answer
  }
});
