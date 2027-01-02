(() => {
  if (window.__clc) return;
  window.__clc = true;

  // profile name given by launcher.py in the address (#cm=Profile%201)
  let PROFILE = "";
  let FROM_LAUNCHER = false; // 3.1: this page was opened by launcher.py right now (the address itself carries #cm=)
  let RUN = ""; // 3.36: the number of this opening (launcher.py), sent with every ping
  try {
    const r = location.hash.match(/[#&]run=(\d+)/);
    if (r) sessionStorage.setItem("clc_run", r[1]);
    RUN = sessionStorage.getItem("clc_run") || "";
  } catch (e) {}
  try {
    const m = location.hash.match(/cm=([^&]+)/);
    if (m) {
      FROM_LAUNCHER = true;
      PROFILE = decodeURIComponent(m[1]);
      sessionStorage.setItem("clc_profile", PROFILE);
    } else {
      PROFILE = sessionStorage.getItem("clc_profile") || "";
    }
  } catch (e) {}

  // a chat tab opened by the walk carries its job in the address: &job=<run>.<number>.<total>
  let JOB = null;
  try {
    const m = location.hash.match(/[#&]job=(\d+)\.(\d+)\.(\d+)/);
    if (m && location.pathname.startsWith("/chat/")) JOB = { run: m[1], n: Number(m[2]), total: Number(m[3]) };
  } catch (e) {}

  // waiting is done by the background script (page timers are slowed in covered windows)
  const sleep = (ms) => {
    try {
      return chrome.runtime
        .sendMessage({ type: "sleep", ms })
        .catch(() => new Promise((r) => setTimeout(r, ms)));
    } catch (e) {
      return new Promise((r) => setTimeout(r, ms));
    }
  };
  const send = (m) => {
    try {
      chrome.runtime.sendMessage(m).catch(() => {});
    } catch (e) {}
  };
  // like send, but gives back the answer of the background script (null if there is none)
  const ask = (m) => {
    try {
      return chrome.runtime.sendMessage(m).catch(() => null);
    } catch (e) {
      return Promise.resolve(null);
    }
  };
  const log = (msg) => send({ type: "log", profile: PROFILE || "manual", msg });
  // 3.10: where this tab is right now, for the log: "focused" = the window has the keyboard focus; "not focused" = any other window (covered
  // or just not the active one); "in front" / "hidden" = this tab is / is not the selected tab of its window. Lets the owner and Claude see whether the work in the background really works (load times, clicks).
  const frontInfo = async () => {
    const s = await ask({ type: "frontState" });
    return s ? ` [window ${s.win ? "focused" : s.state === "minimized" ? "minimized" : "not focused"}, tab ${s.tab ? "in front" : "hidden"}]` : "";
  };

  let lastContinueClick = 0;
  const clickCount = new WeakMap(); // 3.4: how often the watcher pressed each button
  let walkDone = false;
  let limitSent = false;
  let limitSentAt = 0; // the limit is sent again every LIMIT_RESEND_MS while the text is still there (in case the first close did not work)
  const LIMIT_RESEND_MS = 30000;
  let walking = false;
  let openedChats = 0; // 3.1: how many chat tabs the walk opened (the first tab closes itself only if there is at least one)
  let walkStatus = ""; // "ok" / "limit" / the reason the walk did not finish; sent to launcher.py

  // ---------- 3.3: the owner is using this window ----------
  // Only real input counts (isTrusted): the clicks of this extension are script events and are ignored.
  // the background script uses this for stillness (no new tab in front of his tab, no re-maximizing) and to leave his windows alone when the extension reloads.
  // (3.13: it no longer protects a window from the limit close; the limit closes every window of the profile.)
  let lastUserSent = 0;
  const userActive = (e) => {
    if (!e.isTrusted) return;
    const now = Date.now();
    if (now - lastUserSent < 10000) return;
    lastUserSent = now;
    send({ type: "userActive" });
  };
  for (const t of ["pointerdown", "keydown", "wheel"]) window.addEventListener(t, userActive, { capture: true, passive: true });

  // ---------- limit message (reset time) ----------
  // Real page text: "You are out of free messages until tomorrow at 12:50 AM".
  // It counts only when it is a short block of its own that STARTS with that sentence.
  // The same words inside a chat message, a code block or the typing box are NOT a limit.
  const clean = (v) => String(v || "").replace(/[\u200b-\u200d\u2060\u00ad\ufeff]/g, "").replace(/\s+/g, " ").trim();
  // 3.31: more wordings ("You've hit your limit", "You've reached your usage limit", "Message limit reached"). They count only
  // with a real reset time behind them (clock time or "in N hours / minutes"), never on a bare number.
  const MORE_LIMIT = "(?:(?:you(?: have|['\\u2019]ve)? )?(?:hit|reached) (?:your|the) (?:usage |message )?limit|message limit reached)" +
    ".{0,80}?(?:resets?|returns?|try again|until).{0,30}?(?:\\d{1,2}(?::\\d{2}\\s*(?:[ap]\\.?m)?|\\s*[ap]\\.?m)\\b|\\bin \\d{1,3}\\s*(?:hours?|hrs?|minutes?|mins?)\\b)";
  const LIMIT_ANY = [
    new RegExp(MORE_LIMIT, "i"),
    /out of (free )?messages.{0,60}?(until|resets?).{0,40}?\d/i,
    /(usage )?limit (reached|resets?)\s*(at|in)\s*\d/i,
    // 3.23: "Your usage limit resets Dec 18 at 2:10 AM." (owner's screenshot 2026-12-17)
    /(your )?usage limit (reached|resets?).{0,40}?\d/i,
    // 3.5: three more real texts (owner's screenshots, 2026-12-09)
    /(your )?free messages (return|reset).{0,40}?\d/i,
    /you hit your .{0,20}limit.{0,80}?(resets?|return).{0,40}?\d/i,
    /usage limit reached/i,
  ];
  const LIMIT_BANNER = [
    new RegExp("^" + MORE_LIMIT, "i"),
    /^(you are |you're |you\u2019re |you have )?out of (free )?messages.{0,60}?(until|resets?).{0,40}?\d/i,
    /^(usage )?limit (reached|resets?)\s*(at|in)\s*\d/i,
    /^(your )?usage limit (reached|resets?).{0,40}?\d/i,
    /^(your )?free messages (return|reset).{0,40}?\d/i,
    /^you hit your .{0,20}limit.{0,80}?(resets?|return).{0,40}?\d/i,
    /^usage limit reached\.?$/i,
  ];
  const CHAT_TEXT = '[data-testid="user-message"], .font-claude-response, .font-claude-message, [data-is-streaming], pre, code, textarea, [contenteditable="true"], a[href^="/chat/"]';
  // 3.41 (found by reading the code, reproduced in a fake page): a chat's NAME in the sidebar / chat list ("Usage limit reached ...")
  // was taken as the real banner and closed Chrome. A link to a chat, and a box around it, is never the banner and never the Continue button.
  const CHAT_LINK = 'a[href^="/chat/"]';
  let lastBannerScan = 0, lastBanner = null, ignoredLogged = 0, ignoredLast = 0, notBannerSince = 0;
  // 3.30: how often the page may be read for the limit (they also cap the load on the PC)
  const READ_GAP_MS = 250; // was 500
  const SCAN_GAP_MS = 500; // the full banner search (was 4000: a real banner could wait that long)
  const SETTLE_MS = 6000; // limit words seen but no banner yet (still fading in?): look again for this long after the last page change
  // 3.45 (reproduced on a fake page): a plain box AROUND a chat message or the typing box starts with the same words as that message,
  // so its text was taken as the banner and closed Chrome. Such a box counts only if the words are there without the chat text too.
  function ownText(el) {
    let s = "";
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) if (!n.parentElement.closest(CHAT_TEXT)) s += n.nodeValue;
    return clean(s);
  }
  function findBanner() {
    for (const el of document.body.querySelectorAll("*")) {
      const raw = el.textContent;
      if (!raw || raw.length > 300) continue;
      let t = clean(raw);
      const re = LIMIT_BANNER.find((r) => r.test(t));
      // 3.13: the match ends at the first digit of the time; 60 more characters are kept so launcher.py can read the whole reset time ("... until 2:30 PM")
      if (!re || !shown(el) || el.closest(CHAT_TEXT) || el.querySelector(CHAT_LINK)) continue;
      if (el.querySelector(CHAT_TEXT)) t = ownText(el);
      if (re.test(t)) return t.slice(0, t.match(re)[0].length + 60).slice(0, 220); // 3.47: was +30 / 150: a long notice lost its reset time
    }
    return null;
  }
  // The whole-page text is read only when the page changed since the last read (an idle page costs
  // nothing), at most every READ_GAP_MS; an unchanged page is re-read after 5 s at the latest.
  // 3.30: a page change is checked for the limit at once, not only at the next tick of the watcher.
  let pageDirty = true, lastLimitRead = 0, lastLimitLine = null, lastChange = Date.now();
  try {
    new MutationObserver(() => {
      pageDirty = true;
      lastChange = Date.now();
      try { reportLimit(limitLine()); } catch (e) {}
    }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  } catch (e) {}
  function limitLine() {
    if (!document.body) return null;
    const now = Date.now();
    if (now - lastLimitRead < READ_GAP_MS || (!pageDirty && now - lastLimitRead < 5000)) return lastLimitLine;
    lastLimitRead = now;
    pageDirty = false;
    lastLimitLine = readLimitLine();
    return lastLimitLine;
  }
  // 3.42 (real logs 3.39 and 3.41: Profile 28 "Usage limit reached" ignored, cause unknown): say where the words sit, to tell a missed
  // banner from words inside a chat. The text of chats and chat names is never written.
  function whereIs(re) {
    try {
      const has = (e) => re.test(clean(e.textContent));
      const hits = [...document.body.querySelectorAll("*")].filter((e) => shown(e) && has(e) && ![...e.children].some(has));
      return hits.slice(0, 2).map((e) => e.closest(CHAT_TEXT) ? "inside chat text or a chat name"
        : `<${e.tagName.toLowerCase()}> "${barText(e, e).slice(0, 80)}" inside "${barText(e.parentElement, e).slice(0, 100)}"`).join(" | ") || "no single element";
    } catch (e) {
      return "?";
    }
  }
  function readLimitLine() {
    const text = clean(document.body.innerText);
    const re = LIMIT_ANY.find((r) => r.test(text));
    if (!re) {
      notBannerSince = 0;
      return null;
    }
    const now = Date.now();
    if (now - lastBannerScan >= SCAN_GAP_MS) {
      lastBannerScan = now;
      lastBanner = findBanner();
      if (lastBanner) notBannerSince = 0;
      else if (!notBannerSince) notBannerSince = now;
      // logged only if it is still no banner after 2 s
      if (!lastBanner && now - notBannerSince >= 2000 && ignoredLogged < 3 && now - ignoredLast > 30000) {
        ignoredLogged++;
        ignoredLast = now;
        log("limit-like text seen but it is not a banner (inside a chat?), ignored: " + text.match(re)[0].slice(0, 100) + " [where: " + whereIs(re) + "]");
      }
    }
    // no banner yet: the next tick reads again, even if the page does not change any more
    if (!lastBanner && now - lastChange < SETTLE_MS) pageDirty = true;
    return lastBanner;
  }
  // 3.45 (reproduced): the walk / chat job often saw the limit before the watcher did and said "done" first; launcher.py then wrote
  // "no limit" and forgot how often this profile had been re-opened. So whoever sees the limit reports it at once.
  const limitShown = () => {
    const line = limitLine();
    if (line) reportLimit(line);
    return !!line;
  };

  // ---------- Continue / Try again button ----------
  function visible(el) {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }
  // same matching rules as the old extension (names read from text / aria-label / title, invisible characters ignored)
  const norm = (v) => String(v || "").replace(/[\u200b-\u200d\ufeff]/g, "").replace(/\s+/g, " ").trim().toLowerCase();
  const MARKERS = ["paused when your free usage ran out", "free usage ran out", "usage ran out", "stopped by a usage limit", "usage limit", "out of free", "free messages return"];
  function shown(el) {
    if (!el || !el.isConnected) return false;
    const st = getComputedStyle(el);
    if (st.display === "none" || st.visibility === "hidden" || Number(st.opacity) === 0) return false;
    return el.getClientRects().length > 0;
  }
  function actionName(el) {
    // 3.4: the name must come from the visible TEXT of the button. An icon-only button (aria-label "Retry" under a chat
    // message) is NOT the paused bar's button and is never clicked (it would regenerate the answer)
    for (const raw of [el.innerText, el.value, el.textContent]) {
      const m = norm(raw).match(/^(continue|try again|retry)(?=$|[\s:·])/);
      if (m) return m[1];
    }
    return null;
  }
  function limitContext(el) {
    let p = el.parentElement;
    for (let i = 1; i <= 12 && p && p !== document.body; i++, p = p.parentElement) {
      if (!shown(p)) continue;
      const t = barText(p, el);
      if (MARKERS.some((m) => t.includes(m))) return t.length + i * 3;
    }
    return null;
  }
  // 3.5: the text of p WITHOUT chat text (a chat that only TALKS about the usage limit is not the limit bar). Text that sits in a
  // chat-text element which also holds the button itself is kept (the paused bar may be inside the assistant message).
  function barText(p, el) {
    const parts = [];
    const w = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      const a = n.parentElement && n.parentElement.closest(CHAT_TEXT);
      if (a && p.contains(a) && !a.contains(el)) continue;
      parts.push(n.nodeValue);
    }
    return norm(parts.join(" "));
  }
  function actionButtons() {
    return [...document.querySelectorAll("button,[role='button'],a,input[type='button'],input[type='submit']")].filter(
      (e) => !e.matches(CHAT_LINK) && shown(e) && !e.disabled && e.getAttribute("aria-disabled") !== "true"
    );
  }
  // 3.32 (owner's screenshot): the box "This response didn't load" has its own "Try again" and no limit words.
  // It is pressed at most LOAD_RETRY_MAX times in one tab (every retry may use the free limit).
  // 3.33 (owner: no click may be missed): 3 per 10 minutes, not 3 for ever
  const LOAD_RETRY_MAX = 3;
  const LOAD_RETRY_WINDOW_MS = 600000;
  let loadRetries = []; // times of the recent presses
  const mayRetryLoad = () => (loadRetries = loadRetries.filter((t) => Date.now() - t < LOAD_RETRY_WINDOW_MS)).length < LOAD_RETRY_MAX;
  // 3.44 (owner's screenshot 2027-01-01): the box "This response ended early." has its own "Continue" and no limit words either.
  // Same limit: at most LOAD_RETRY_MAX presses in 10 minutes.
  const OWN_BOXES = { "try again": /this response didn['\u2019]t load|can['\u2019]t reach claude/, continue: /this response ended early/ };
  function inLoadFailBox(el) {
    const words = OWN_BOXES[actionName(el)];
    if (!words) return false;
    let p = el.parentElement;
    // 3.40 (real 3.39 log: the DIAG line showed "this response didn't load. try again" and it was not pressed): the words sit more than
    // 4 levels above the button. Now 10, the same depth the DIAG line reads; the 200-character limit still keeps it to the small box.
    for (let i = 1; i <= 10 && p && p !== document.body; i++, p = p.parentElement) {
      const t = barText(p, el);
      if (t.length > 200) return false; // bigger than the small box
      if (words.test(t)) return true; // 3.34: "can't reach" added, real log 2026-12-25
    }
    return false;
  }
  function findContinue() {
    const els = actionButtons();
    let best = null, bestScore = Infinity;
    for (const e of els) {
      if (!actionName(e)) continue;
      const score = limitContext(e);
      if (score !== null && score < bestScore) { best = e; bestScore = score; }
    }
    // only a button inside the paused / limit bar counts; a "Try again" elsewhere on the page is left alone
    if (!best && mayRetryLoad()) best = els.find(inLoadFailBox) || null;
    return best;
  }
  // full press (pointer + mouse + click), in case the page ignores a bare click()
  function press(el) {
    if (inLoadFailBox(el)) loadRetries.push(Date.now());
    try {
      for (const t of ["pointerdown", "mousedown", "pointerup", "mouseup"])
        el.dispatchEvent(new MouseEvent(t, { bubbles: true, cancelable: true, view: window }));
    } catch (e) {}
    el.click();
  }
  // if the page shows a limit text but no button is found, write what the page really contains into the log
  let diagCount = 0, diagLast = 0;
  // 3.33: the words around a "Try again" that is not pressed, so that the box can be recognised later (chat text left out)
  function nearText(el) {
    let p = el.parentElement, t = "";
    for (let i = 1; i <= 10 && p && p !== document.body && t.length < 30; i++, p = p.parentElement) t = barText(p, el);
    return t.slice(0, 100);
  }
  function diagnose() {
    if (diagCount >= 5 || Date.now() - diagLast < 20000) return;
    if (!/usage ran out|usage limit|try again/.test(norm(document.body ? document.body.innerText : ""))) return;
    diagLast = Date.now();
    diagCount++;
    const items = [...document.querySelectorAll("button,[role='button'],a")]
      .filter((e) => /continue|try again|retry/i.test(e.textContent || ""))
      .slice(0, 6)
      .map((e) => `${e.tagName.toLowerCase()} "${norm(e.textContent).slice(0, 40)}" shown=${shown(e)} disabled=${!!e.disabled || e.getAttribute("aria-disabled")} ctx=${limitContext(e)}${/try again/i.test(e.textContent || "") && limitContext(e) === null ? ` near="${nearText(e)}"` : ""}`);
    log("DIAG: limit text on the page but no clickable Continue found. Candidates: " + (items.join(" | ") || "none"));
  }

  function reportLimit(line) {
    if (!line || (limitSent && Date.now() - limitSentAt < LIMIT_RESEND_MS)) return;
    limitSent = true;
    limitSentAt = Date.now();
    // only a tab opened by launcher.py (it has a profile name) may close Chrome
    if (PROFILE) send({ type: "limit", profile: PROFILE, line: line.slice(0, 220) }); // 3.47: was 120
  }

  // ---------- always-on watcher (limit -> close; hand-opened chats -> Continue) ----------
  const POLL = 500; // 2.6: how often the page is checked for the limit text / Continue (was 1000). Declared here, NOT inside T (T is defined further down)
  (async () => {
    for (;;) {
      await sleep(POLL);
      try {
        const line = limitLine();
        if (line) {
          reportLimit(line);
          continue;
        }
        if (walking) continue; // the walk clicks Continue itself, with the video timing
        if (Date.now() - lastContinueClick < 6000) continue;
        const b = findContinue();
        const cc = b && clickCount.get(b);
        if (cc && cc.n >= 3 && Date.now() - cc.at < 60000) diagnose(); // 3.4/3.5: pressed 3 times and still there: rest for 60 s, then try again
        else if (b) {
          lastContinueClick = Date.now();
          clickCount.set(b, { n: cc && Date.now() - cc.at < 60000 ? cc.n + 1 : 1, at: Date.now() });
          press(b);
          log(`clicked "${actionName(b)}" (watcher) button text="${norm(b.textContent).slice(0, 40)}" aria="${norm(b.getAttribute("aria-label")).slice(0, 40)}" page=${location.pathname}${await frontInfo()}`);
        } else diagnose();
      } catch (e) {}
    }
  })();

  // ---------- helper: wait (checking every 300 ms) until fn() gives a value, or ms has passed ----------
  async function waitFor(fn, ms) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      const v = fn();
      if (v) return v;
      await sleep(300);
    }
    return null;
  }

  // ---------- tell launcher.py we are alive (a ping every second) ----------
  // only the first tab pings: the chat tabs report to it through the background script
  if (PROFILE && !JOB) {
    // 3.12: Chrome can freeze a hidden tab; if it wakes up again, say so in the log (a frozen first tab sends no pings)
    document.addEventListener("resume", () => log("this first tab had been frozen by Chrome and woke up again"));
    (async () => {
      // no waiting for the page to load: a slow page must not look like a missing extension
      for (;;) {
        // 3.1: closeMe = the walk finished fine and opened chat tabs: when launcher.py has counted this profile as finished,
        // the background script closes THIS first tab only (the chat tabs stay). Never when something went wrong, never the last tab.
        send({ type: "ping", profile: PROFILE, run: RUN, done: walkDone, status: walkStatus, closeMe: walkDone && walkStatus === "ok" && openedChats > 0 && onListPage() });
        await sleep(1000); // 2.6: 2 s -> 1 s, so a "finished" answer reaches the first tab sooner (since 2.9 launcher.py never says "close")
      }
    })();
  }

  // ---------- one-time walk through recent chats ----------
  const viewAll = () =>
    [...document.querySelectorAll("a,button")].find(
      (e) => /^view all$/i.test(e.textContent.trim()) && visible(e)
    );
  // 3.1: the chat list page itself (launcher.py now opens claude.ai/chats directly; claude.ai may also name it /recents)
  const onListPage = () => /^\/(chats|recents)\/?$/.test(location.pathname);
  const chatLinks = () => [...document.querySelectorAll("a[href^='/chat/']")].filter(visible);

  async function openList() {
    const v = await waitFor(viewAll, T.maxPage);
    if (!v) return false;
    v.click();
    return !!(await waitFor(
      () => location.pathname.startsWith("/recents") || location.pathname.startsWith("/chats"),
      T.maxPage
    ));
  }

  // slow internet: do not leave the chat list before it has really loaded
  async function waitListLoaded() {
    const t0 = Date.now();
    let last = -1, same = 0;
    // 3.43: after the one reload wait less, so the whole wait stays under launcher.py's 5 minutes (before: 60 s + 300 s, so the profile
    // was marked STUCK one minute before this could report "no chats")
    let max = T.maxLoad;
    try { if (sessionStorage.getItem("clc_list_reload") === (RUN || "1")) max = T.maxLoadReloaded; } catch (e) {}
    while (Date.now() - t0 < max) {
      await sleep(500); // 3.18: 1000 -> 500 (same check, half the waiting: the list counts as loaded when the number of chats is the same 3 times in a row)
      if (!onListPage()) return; // 3.2: sent away from the list (for example to the login page): do not wait for chats that will never come
      const n = chatLinks().length;
      same = n > 0 && n === last ? same + 1 : 0;
      last = n;
      if (same >= 3) return;
      if (n === 0 && Date.now() - t0 >= T.listReload) reloadListOnce();
    }
  }

  // 3.38 (real 3.37 log: Profile 33 showed the chat list page without any chat for the full 5 minutes, four times; a later opening found its
  // chat in 4 s): reload the page ONCE in this opening. The address gets #cm= back, so the walk starts again after the reload.
  function reloadListOnce() {
    try {
      const key = "clc_list_reload";
      if (!PROFILE || sessionStorage.getItem(key) === (RUN || "1")) return;
      sessionStorage.setItem(key, RUN || "1");
      log(`no chat in the list after ${Math.round(T.listReload / 1000)} s - loading the page again (once)`);
      history.replaceState(history.state, "", `${location.pathname}#cm=${encodeURIComponent(PROFILE)}${RUN ? "&run=" + RUN : ""}`);
      location.reload();
    } catch (e) {}
  }

  // timings copied from the user's video (milliseconds)
  const T = {
    fastPoll: 300,        // 2.6: chat tab: check for limit text / Continue this often while the page loads
    beforeViewAll: 1500,  // /new page -> click "View all" (2.6: 2700 -> 1500)
    firstList: 300,       // list page -> open the chats (2.6: 3250 -> 1000; 3.18: 300; waitListLoaded checks the list really loaded)
    findContinue: 12000,  // loaded chat WITH paused/limit text but no button yet: keep looking this long (in the 1.7 log a button appeared late)
    findQuick: 1000,      // loaded chat with NO paused/limit text at all: leave after this long (2.6: 13 -> 6 s; 3.18 owner: speed, 6 -> 1 s). A button that shows up later is clicked by the always-on watcher, which keeps running in the tab
    afterContinue: 6750,  // Continue clicked -> check the button again
    maxTabs: 480000,      // longest wait for one group of chat tabs to finish (2.4: 180 -> 480 s; must be longer than maxLoad + the Continue search)
    tabsAtOnce: 5,        // chats opened together (3.18 owner: speed; was 1 = one after another). The first is in front, the others in the background; since 3.3 the Chrome flags keep background tabs at full speed (real log 2026-12-12: hidden chat tabs loaded in 8-12 s and the watcher clicked in them)
    maxLoad: 300000,      // slow internet: wait up to this long for a page to load (2.4: 90 -> 300 s)
    listReload: 60000,    // 3.38: chat list still empty after this long: load the page again, once
    maxLoadReloaded: 180000, // 3.43: ... and then wait at most this long for the list
    maxPage: 600000,      // slow internet: first page / "View all" / chat list may take this long (2.4: 60-90 -> 600 s)
    loadNoTitle: 20000,   // chat title never changed: accept the page as loaded after this long
    stableMs: 800,        // page text unchanged for this long (and readyState complete) = chat loaded (3.18: 1500 -> 800)
  };

  // the walk could not go on: write it to the log and give launcher.py the reason
  function stop(why) {
    log("STOP: " + why);
    return "STOP: " + why;
  }

  async function walk() {
    walking = true;
    send({ type: "background" }); // 3.3: the window goes to the background (was: maximized); the background script decides
    // 3.12: how this page came to be (real log 2026-12-12: the chat list page was "reloaded in the middle of the walk" for no known reason)
    let how = "?";
    try { how = (performance.getEntriesByType("navigation")[0] || {}).type || "?"; } catch (e) {}
    log(`walk started (extension v${chrome.runtime.getManifest().version}) [page load: ${how}${document.wasDiscarded ? ", this tab had been discarded by Chrome" : ""}]`);
    if (onListPage()) {
      // 3.1: already on the chat list: no "View all" click needed
      await waitFor(() => document.readyState === "complete", T.maxPage);
      if (limitShown()) return "limit";
    } else {
      await waitFor(() => document.readyState === "complete" && viewAll(), T.maxPage);
      if (!viewAll()) return stop("'View all' not found (not loaded, or not logged in)");
      await sleep(T.beforeViewAll);
      if (limitShown()) return "limit";
      if (!(await openList())) return stop("could not open the chat list");
    }
    await sleep(T.firstList);
    await waitListLoaded();
    // 3.2: a profile that is not logged in (or whose list never loaded) must show up as PROBLEM, not as a normal finish
    if (!onListPage()) return stop("the chat list page did not stay open (not logged in?): " + location.pathname);
    const hrefs = [...new Set(chatLinks().map((a) => a.getAttribute("href")))].slice(0, 20);
    log(`found ${hrefs.length} chats`);
    log(`window size ${innerWidth}x${innerHeight}`); // 3.3: check that the chat list is not squeezed into a narrow layout while the window is minimized
    if (!hrefs.length) {
      // 3.29 (owner: Profile 17 has chats but 6 runs in a row ended here after the full 5 min): write what the page really shows, so the cause can be found. Reads only.
      try {
        const all = [...document.querySelectorAll("a[href*='/chat/']")];
        const links = [...document.querySelectorAll("a")];
        const txt = (document.body ? document.body.innerText : "").replace(/\s+/g, " ").trim().slice(0, 150);
        log(`DIAG 0 chats: title="${document.title}" path=${location.pathname} ready=${document.readyState} links=${links.length} chatLinks=${all.length} (visible ${all.filter(visible).length}) first=[${all.slice(0, 3).map((a) => (a.getAttribute("href") || "").slice(0, 40)).join(", ")}] text="${txt}"`);
      } catch (e) {}
    }
    if (!hrefs.length) return stop("no chats found on the chat list (not logged in, the list did not load, or there really are no chats)");
    // chats are opened in groups of T.tabsAtOnce, each in its own tab (the first of a group in front);
    // the next group starts when the group before it is finished. The tabs stay open.
    const run = String(Date.now());
    const urls = hrefs.map((h, i) => `${location.origin}${h}#cm=${encodeURIComponent(PROFILE || "manual")}&job=${run}.${i + 1}.${hrefs.length}`);
    for (let from = 0; from < urls.length; from += T.tabsAtOnce) {
      const group = urls.slice(from, from + T.tabsAtOnce);
      const upTo = from + group.length; // chats 1..upTo must be finished before the next group
      // 3.6 (owner): while the PC is too busy (launcher.py says "wait": RAM at 80 % or CPU at 70 %) no new chat tab is opened.
      // The work goes on by itself when the load is lower. A limit message still ends the walk.
      let gateLogged = false;
      while ((await ask({ type: "gate", profile: PROFILE })) === "wait") {
        if (!gateLogged) { gateLogged = true; log("PC is too busy (RAM/CPU limit) - waiting before opening the next chat tab"); }
        if (limitShown()) return "limit";
        await sleep(3000);
      }
      if (gateLogged) log("PC load is lower again - going on");
      const opened = await ask({ type: "openTabs", urls: group, activeFirst: true, profile: PROFILE || "manual" });
      if (opened !== group.length) return stop(`only ${opened || 0} of ${group.length} chat tabs could be opened (chats ${from + 1}-${upTo} of ${urls.length})`);
      openedChats = upTo;
      log(`opened chat tabs ${from + 1}-${upTo} of ${urls.length}`);
      const end = Date.now() + T.maxTabs;
      let done = 0;
      while (Date.now() < end) {
        await sleep(250); // 3.18: 500 -> 250
        if (limitShown()) return "limit";
        done = (await ask({ type: "jobCount", run, total: upTo })) || 0;
        if (done >= upTo) break;
      }
      if (done < upTo) return stop(`only ${done} of ${upTo} chat tabs finished`);
    }
    log("walk finished");
    return "ok";
  }

  // ---------- one chat in its own tab ----------
  async function chatJob() {
    const tag = `chat ${JOB.n}/${JOB.total}`;
    const t0 = Date.now();
    let b = null, loadedAt = 0, last = -1, changedAt = Date.now(), titleOk = false, markerSeen = false, lastMarkerCheck = 0;
    // 2.6: one fast loop. The limit text or the Continue button is acted on THE MOMENT it shows up, even
    // while the page is still loading. "Loaded" only decides when to give up: a slow connection is
    // waited for (up to T.maxLoad), a loaded chat without a button is left after T.findContinue.
    while (Date.now() - t0 < T.maxLoad + T.findContinue) {
      await sleep(T.fastPoll);
      if (limitShown()) {
        log(`${tag}: limit text seen after ${Math.round((Date.now() - t0) / 1000)} s`);
        return;
      }
      b = findContinue();
      if (b) break;
      if (!location.pathname.startsWith("/chat/")) continue;
      if (document.title !== "Claude") titleOk = true;
      const len = document.body ? document.body.innerText.length : 0;
      if (len !== last) { last = len; changedAt = Date.now(); }
      const loaded = document.readyState === "complete" && Date.now() - changedAt >= T.stableMs && (titleOk || Date.now() - t0 > T.loadNoTitle);
      if (loaded && !loadedAt) {
        loadedAt = Date.now();
        log(`${tag}: loaded after ${Math.round((loadedAt - t0) / 1000)} s${await frontInfo()}`);
      }
      if (loadedAt) {
        // 2.6: a Continue button only counts inside the paused / limit bar. If the loaded chat shows no such
        // text at all, give up early (T.findQuick); if the text is there but the button is not, keep looking
        if (!markerSeen && Date.now() - lastMarkerCheck > 1000) {
          lastMarkerCheck = Date.now();
          const txt = norm(document.body ? document.body.innerText : "");
          markerSeen = MARKERS.some((m) => txt.includes(m));
        }
        if (Date.now() - loadedAt > (markerSeen ? T.findContinue : T.findQuick)) break;
      }
    }
    if (!loadedAt && !b) log(`${tag}: NOT loaded after ${Math.round((Date.now() - t0) / 1000)} s`);
    if (!b) return log(`${tag}: no Continue button`);
    press(b);
    lastContinueClick = Date.now();
    // 3.18 (owner): NO waiting after a click: click, report, go on. (2.6-3.17 waited up to 6.75 s for the button to disappear.)
    // This tab stays open and the always-on watcher (below) checks again after 6 s and clicks once more if the button is still there.
    log(`${tag}: Continue clicked`);
  }

  if (JOB) {
    walking = true; // the watcher must not click while this tab does its own job
    chatJob()
      .catch((e) => log(`chat ${JOB.n}/${JOB.total}: ERROR: ${e}`))
      .finally(() => {
        walking = false;
        send({ type: "jobDone", run: JOB.run, n: JOB.n });
      });
  } else if (FROM_LAUNCHER && (location.pathname === "/new" || location.pathname === "/" || onListPage())) {
    // 3.3: a walk starts only in the tab launcher.py opened (address/sessionStorage carries #cm=). A claude.ai page the
    // owner opens by hand (/new, /, chat list) never starts a walk, so it cannot disturb the work he is doing
    // 3.43: right after new files are copied, the page can be ready a few seconds BEFORE the background script is. No answer then does NOT
    // mean "this window already did its walk": ask again (up to 60 times, half a second apart).
    const askScan = (tries) => chrome.runtime.sendMessage({ type: "shouldScan", profile: PROFILE }, (yes) => {
      if (chrome.runtime.lastError && yes === undefined && tries < 60) return void setTimeout(() => askScan(tries + 1), 500);
      if (yes && yes === "resume") log("page was reloaded in the middle of the walk - starting the walk again (finished chats show no Continue button)");
      if (yes)
        walk()
          .then((st) => { walkStatus = st; })
          .catch((e) => { walkStatus = "ERROR: " + e; log("ERROR: " + e); })
          .finally(() => {
            walking = false;
            walkDone = true;
            // 3.36: a walk that failed before it opened any chat tab ("Can't reach Claude") is NOT marked complete, so that the
            // reload by "Try again" walks again (real log 2026-12-26: Profile 12 pressed it again and again and never walked).
            if (walkStatus === "ok" || openedChats > 0) send({ type: "walkFinished" }); // 3.4: from now on this window's walk counts as complete (not repeated)
            // 3.18: tell launcher.py at once (the next ping would come up to 1 s later)
            send({ type: "ping", profile: PROFILE, run: RUN, done: true, status: walkStatus, closeMe: walkStatus === "ok" && openedChats > 0 && onListPage() });
          });
      else {
        // 2.7: this window already did its walk (the page was reloaded in the middle of it, or a second
        // start page was opened). The walk is NOT repeated, so say so: launcher.py logs it as PROBLEM
        // (before 2.7 this was reported as "ok" and the unvisited chats went unnoticed)
        walkStatus = "not-started: this window already did its walk (page reloaded?)";
        log("STOP: " + walkStatus);
        walkDone = true;
      }
    });
    askScan(0);
  } else {
    walkStatus = "not-started: page is " + location.pathname + " (not logged in?)";
    walkDone = true;
  }
})();
