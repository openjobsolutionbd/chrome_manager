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
    // close only when launcher.py answered: no launcher = a hand-opened Chrome, leave it alone
    if (msg.profile)
      call(`/limit?profile=${q(msg.profile)}&line=${q(msg.line)}`).then((t) => {
        if (t !== "") closeAll();
      });
    return;
  }
  if (msg.type === "ping") {
    call(`/ping?profile=${q(msg.profile)}&done=${msg.done ? 1 : 0}&status=${q(msg.status)}`).then((t) => {
      if (t === "close") closeAll();
    });
    return;
  }
  // main tab: open one new tab (beside it, in the background) for every chat, all at once
  if (msg.type === "openChats" && sender.tab) {
    const base = sender.tab.index + 1;
    const n = msg.hrefs.length;
    (async () => {
      const ids = [];
      for (let i = 0; i < n; i++) {
        try {
          const t = await chrome.tabs.create({
            windowId: sender.tab.windowId,
            index: base + i,
            active: false,
            url: `https://claude.ai${msg.hrefs[i]}#cm=${q(msg.profile)}&child=${i + 1}-${n}`,
          });
          ids.push(t.id);
        } catch (e) {}
      }
      await chrome.storage.session.set({ ["win_" + sender.tab.windowId]: ids });
      sendResponse(ids.length);
    })();
    return true;
  }
  // chat tab: "I am finished" (kept per tab, so many tabs never overwrite each other)
  if (msg.type === "chatDone" && sender.tab) {
    chrome.storage.session.set({ ["chat_" + sender.tab.id]: msg.status || "ok" });
    return;
  }
  // main tab: how many chat tabs are finished? (a tab the person closed counts as finished)
  if (msg.type === "chatsStatus" && winId != null) {
    (async () => {
      const d = await chrome.storage.session.get("win_" + winId);
      const ids = d["win_" + winId] || [];
      const st = await chrome.storage.session.get(ids.map((id) => "chat_" + id));
      const open = new Set((await chrome.tabs.query({ windowId: winId })).map((t) => t.id));
      sendResponse({ total: ids.length, done: ids.filter((id) => st["chat_" + id] || !open.has(id)).length });
    })();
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
