# BOOTSTRAP - start here (for a new Claude session)

Written 2026-12-07 at the owner's request. Short entry point only: **NOTES.md is the source of truth** (rules, layout, versions) and each section has its own NOTES.md. Versions are NOT repeated here so they cannot go stale.

## 1. Who and what
- Owner is non-technical and speaks Bangla. Answer in simple Bangla, short, no jargon, no lectures; ask at most ONE question at a time; decide for him like a senior engineer. Verify with evidence before advising; never present a guess as fact.
- This repo is `openjobsolutionbd/chrome_manager`. It is NOT the OJS repo (`open_job_solution`): OJS rules (its CLAUDE.md, `Tools/Repo cleanup/LOG.md`) do not apply here.
- Four independent sections (`1-` to `4-`). **Only Section 1 is active** (`1-script-extension/`: `launcher.py` + Chrome extension "Claude Limit Closer"). **Sections 2, 3 and 4 are FROZEN by the owner (2026-12-09): touch nothing in them** (see NOTES.md, Owner's rules).

## 2. First steps in every session
1. `git clone --depth 1 https://github.com/openjobsolutionbd/chrome_manager` (one clone, long timeout), then read `NOTES.md`, then the NOTES.md of the section you will change.
2. Work on `work/<topic>`. Version bump = launcher.py header, `extension/manifest.json`, README, CHANGELOG, NOTES, VERSION.md, root README/NOTES and the CI check `.github/workflows/validate-independent-versions.yml`, all in one commit.
3. Merge only when the owner says so. Report exactly: `✅মার্জ (PR #N)`. A merged branch is deleted automatically (`auto-delete-merged-branch.yml`).
4. After any section 1 change, send the owner a zip of the changed files (he copies them to the PC and to his Drive folder `1-script-extension`; Claude cannot overwrite Drive files) and tell him to reload the extension in every profile. He confirms the running version in `launcher.log` (`walk started (extension vX.Y)`).

## 3. Environment facts learned (cloud session)
- `gh pr create` fails here; use `gh api repos/openjobsolutionbd/chrome_manager/pulls -f title=... -f head=... -f base=main`, then check CI (`.../commits/<sha>/check-runs`), then `gh api -X PUT .../pulls/N/merge -f merge_method=merge`.
- GitHub writes other than push/PR/merge (deleting branches, repo settings) are blocked by the session proxy. Do not try to bypass. A GitHub Action run by the owner is the workaround that worked once.
- Never use a token the owner pastes into the chat: tell him to revoke it.
- Stop-hook false alarm "unpushed commit, no remote branch": the push is fine; the clone just lacks the local tracking ref. Fix: `git fetch origin B:refs/remotes/origin/B; git config branch.B.remote origin; git config branch.B.merge refs/heads/B`.
- The shell has no real claude.ai access. Test extension logic with Playwright on fake pages (route `https://claude.ai/**`, stub `chrome.runtime`, run `content.js`). Pitfall found: in `content.js` `const T` is defined after the always-on watcher; never use `T.x` inside code that runs before it (it silently killed limit detection once).

## 4. Section 1 in six lines
1. `launcher.py` opens Chrome profiles in batches (BATCH_SIZE), local server on 127.0.0.1:8765, writes `launcher.log`.
2. First tab of each profile: opens claude.ai/new, "View all", lists chats, opens them one by one in front; each chat tab is its own job.
3. Chat tab: acts on the limit text / "Continue" the moment it shows, waits for slow pages (condition-based), leaves when the button is gone.
4. Limit text seen -> extension closes the profile's windows itself. Walk done -> the next batch starts; since 2.9 the profile stays OPEN (only the limit closes a profile).
5. Read a log with: `grep -c 'no Continue button'`, `'LIMIT reached'`, `'no answer from the extension'`, `'DIAG'`, `'STOP'`, `'TIMEOUT'`, `'NOT loaded'`; measure per-batch time from the `--- batch` lines.
6. All timing knobs and the reasons for their values are in `1-script-extension/NOTES.md` (`T = {...}` in content.js, constants at the top of launcher.py).

## 5. State on 2026-12-07 (dated; check NOTES.md / the log for newer)
- Last real log (extension 2.5, batches of 3): 56 chats loaded, only 2 Continue clicks, 54 chats with no button wasted ~13 s each (about half the run time) -> fixed in 2.6 (not yet verified on real claude.ai; waiting for the owner's next `launcher.log`).
- Profile 30 and Profile 38 do not have the extension installed (owner must install it).
- Leftover branches `work/remove-delete-workflow`, `work/section1-version-2.5` need the owner's "Delete branch" click. Stray old folder `claude_background_continue/` (one DOCUMENTATION.md) was merged on request; it belongs to no section.
- Section 2: do NOT touch the Enter-key behavior without the owner's approval.

## 6. Paste-ready first message for a new chat
> chrome_manager রিপো (openjobsolutionbd/chrome_manager) নিয়ে কাজ। আগে রিপো ক্লোন করে BOOTSTRAP.md ও NOTES.md পড়ো, তারপর আমার নতুন লগ বা নির্দেশ অনুযায়ী কাজ করো। সহজ বাংলায় বলো, একবারে একটার বেশি প্রশ্ন কোরো না, আমার হয়ে সিদ্ধান্ত নাও। আমি "মার্জ করো" বললে তবেই মার্জ করবে।
