// 3.23: the limit patterns of content.js against real banner texts. Run: node tests/test_limit_text.js
const fs = require("fs"), vm = require("vm"), path = require("path"), assert = require("assert");
const src = fs.readFileSync(path.join(__dirname, "..", "extension", "content.js"), "utf8");
const grab = (name) => { const m = src.match(new RegExp("const " + name + " = (\\[[\\s\\S]*?\\n  \\]);")); assert.ok(m, name); return vm.runInNewContext(m[1]); };
const ANY = grab("LIMIT_ANY"), BANNER = grab("LIMIT_BANNER");
const clean = (v) => String(v || "").replace(/[\u200b-\u200d\u2060\u00ad\ufeff]/g, "").replace(/\s+/g, " ").trim();
const hit = (list, t) => list.some((r) => r.test(clean(t)));
const banners = [
  "You are out of free messages(opens in new tab) until 9:50 PMUpgradeClaude is AI",
  "You are out of free messages until tomorrow at 12:50 AM",
  "Your free messages return tomorrow at 3:10 AM, or keep going now with",
  "You hit your 5-hour message limit. It resets at 7:00 PM",
  "Usage limit reached",
  "Usage limit reached at 5:00 PM",
  "Your usage limit resets Dec 18 at 2:10 AM.",      // 3.23, owner's screenshot
  "Your usage limit resets at 7:00 PM",
  "usage limit resets in 2 hours",
];
for (const t of banners) { assert.ok(hit(ANY, t), "ANY: " + t); assert.ok(hit(BANNER, t), "BANNER: " + t); }
const notBanner = ["How do usage limits work?", "my usage limit", "usage limit", "Please continue", "Dec 18 at 2:10 AM"];
for (const t of notBanner) assert.ok(!hit(BANNER, t), "must NOT be a banner: " + t);
// a chat sentence that only talks about the limit is no banner (it does not START with the phrase)
assert.ok(!hit(BANNER, "I think your usage limit resets Dec 18 at 2:10 AM, so wait."));
console.log("limit text patterns: OK");
