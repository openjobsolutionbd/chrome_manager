# BOOTSTRAP - start here (for a new Claude session)

Written 2026-12-07 at the owner's request. Short entry point only: **NOTES.md is the source of truth** (rules, layout, versions) and each section has its own NOTES.md. Versions are NOT repeated here so they cannot go stale.

## 1. Who and what
- Owner is non-technical and speaks Bangla. Answer in simple Bangla, short, no jargon, no lectures; ask at most ONE question at a time; decide for him like a senior engineer. Verify with evidence before advising; never present a guess as fact.
- This repo is `openjobsolutionbd/chrome_manager`. It is NOT the OJS repo (`open_job_solution`): OJS rules (its CLAUDE.md, `Tools/Repo cleanup/LOG.md`) do not apply here.
- Four independent sections (`1-` to `4-`). **Only Section 1 is active** (`1-script-extension/`: `launcher.py` + Chrome extension "Claude Limit Closer"). **Sections 2, 3 and 4 are FROZEN by the owner (2026-12-09): touch nothing in them** (see NOTES.md, Owner's rules).

## 2. First steps in every session
1. `git clone --depth 1 https://github.com/openjobsolutionbd/chrome_manager` (one clone, long timeout), then read `NOTES.md`, then the NOTES.md of the section you will change.
2. Work on `work/<topic>`. Version bump = launcher.py header, `extension/manifest.json`, README, CHANGELOG, NOTES, VERSION.md, root README/NOTES and the CI check `.github/workflows/validate-independent-versions.yml`, all in one commit.
3. (owner, 2026-12-11, final) Do NOT ask "shall I merge?". When the work is finished and checked (CI green, branch head = local head, see the merging checklist below), merge it yourself right away; if a problem shows up later, the owner will say. Report exactly: `✅মার্জ (PR #N)`. A merged branch is deleted automatically (`auto-delete-merged-branch.yml`).
4. After any section 1 change, do NOT send a zip (owner, 2026-12-10, final: zips cost him too many Claude tokens). Push the changed files straight to the repo; he takes them from the repo (PC and his Drive folder `1-script-extension`; Claude cannot overwrite Drive files). Tell him to copy the files into his extension folder (`D:\PROJECT\Chrome Manager\extension`); from 3.8 on the extension reloads itself within a minute (one manual reload per profile is needed only once, to get 3.8 in). He confirms the running version in `launcher.log` (`walk started (extension vX.Y)`).

## 3. Environment facts learned (cloud session)
- `gh pr create` fails here; use `gh api repos/openjobsolutionbd/chrome_manager/pulls -f title=... -f head=... -f base=main`, then check CI (`.../commits/<sha>/check-runs`), then `gh api -X PUT .../pulls/N/merge -f merge_method=merge`.
- GitHub writes other than push/PR/merge (deleting branches, repo settings) are blocked by the session proxy. Do not try to bypass. A GitHub Action run by the owner is the workaround that worked once.
- Never use a token the owner pastes into the chat (also one visible in a screenshot, 2026-12-10): tell him to revoke it.
- **Merging checklist (lesson 2026-12-10):** a commit made after `git push` is NOT in the PR. Before `PUT .../merge` run `git status -sb` and `git ls-remote origin <branch>` and compare with `git rev-parse HEAD`; after the merge `git log origin/main` must show the work. One merge once left out a local commit (3 limit texts, restore-bubble flag, 60 s close wait) and the next versions were built on that gap. Always run CI (`check-runs`) and fix its failure (e.g. forgetting the launcher.py header version) BEFORE merging.
- Stop-hook false alarm "unpushed commit, no remote branch": the push is fine; the clone just lacks the local tracking ref. Fix: `git fetch origin B:refs/remotes/origin/B; git config branch.B.remote origin; git config branch.B.merge refs/heads/B`.
- The shell has no real claude.ai access. Test extension logic with Playwright on fake pages. Best harness (2026-12-10): a local HTTPS fake claude.ai (self-signed cert, port 8443) + Chrome flags `--host-resolver-rules=MAP claude.ai 127.0.0.1:8443 --ignore-certificate-errors --no-proxy-server`, the real extension loaded with `--load-extension`, `xvfb-run`, and the real launcher `Handler` on port 8765. (`page.route` does NOT catch tabs the extension itself creates; they hit the real network.) Test launcher batch logic with a Python simulation that replaces `launch`, `find_chrome`, `find_profiles`, `close_old_chrome`, `wait_for_ram` and uses short constants. Windows-only code (`GetSystemTimes`, taskkill) cannot be run here: say so. Pitfall found: in `content.js` `const T` is defined after the always-on watcher; never use `T.x` inside code that runs before it (it silently killed limit detection once).

## 4. Section 1 in six lines
1. `launcher.py` opens Chrome profiles in batches (BATCH_SIZE), local server on 127.0.0.1:8765, writes `launcher.log`.
2. First tab of each profile: opens claude.ai/new, "View all", lists chats, opens them one by one in front; each chat tab is its own job.
3. Chat tab: acts on the limit text / "Continue" the moment it shows, waits for slow pages (condition-based), leaves when the button is gone.
4. Limit text seen -> extension closes the profile's windows itself. Walk done -> the next batch starts; since 2.9 the profile stays OPEN (only the limit closes a profile).
5. Read a log with: `grep -c 'no Continue button'`, `'LIMIT reached'`, `'no answer from the extension'`, `'DIAG'`, `'STOP'`, `'STUCK'`, `'TIMEOUT'`, `'NOT loaded'`; measure per-batch time from the `--- batch` lines.
6. All timing knobs and the reasons for their values are in `1-script-extension/NOTES.md` (`T = {...}` in content.js, constants at the top of launcher.py).

## 5. State on 2026-12-10 (dated; check NOTES.md / CHANGELOG / the log for newer)
- Section 1 is at v3.9 on main (3.8 self-reload, update.bat; 3.9 stillness/focus guard). v3.6/v3.7 ran on the owner's real Windows PC (logs 2026-12-10 and 2026-12-11): findings are in `1-script-extension/NOTES.md`. v3.8 and v3.9 have not run on the PC yet. Next log: check `focus guard:` lines (and whether the owner still gets pulled away), `STUCK:` lines, `extension files on disk are ... reloading itself`, and the `first tab (chat list) closed (page ..., N tab(s) left)` lines.
- Owner rules added 2026-12-09/10 (all coded): first tab opens `claude.ai/chats` and closes itself; old Chrome is closed at start; the window he works in is never closed by the limit and must not be pushed behind; NO_EXTENSION_SECONDS 300; test-profile rule (last profile of a batch silent 90 s -> open only the first profile of the next batch; answers fast = internet fine, leave the stuck one; no answer = PC/internet slow, open nothing more); RAM 70 % and CPU 70 % (average of 5 s): above either the launcher opens no batch and the extension opens no chat tab, below it goes on by itself.
- Open risks (not verified on a real PC): `MINIMIZE_NEW_WINDOWS` is OFF on purpose, because the real logs of 2026-12-06 show chat tabs not in front load slowly (52 s) and gave 0 Continue clicks in 173 chats; moving new windows to the background needs a real 3-profile test first. The launcher flags `--disable-background-timer-throttling` etc. only help when the launcher started that Chrome. A window the owner uses in a non-claude.ai tab and then leaves can be closed at the next limit resend. After a page reload the walk restarts in the same tab and may open duplicate chat tabs.
- The owner's Drive folder `1GniS-b4kRMQ-fHXU6NUHSyeLIBcu9AXF` holds loose v3.2 files and no zip. The Drive connector cannot edit or delete them (his own files); it can only add new files. He copies the files from the repo himself.
- Profile 38 lacked the extension; Profile 3 was silent once (cause unknown).
- A bug report on 3.2 (BUG-01..04) was checked against code: all four were real and fixed in 3.4/3.5. Reports from outside Claude are leads, not facts: verify each claim in the code and, where possible, with a fake-page test before fixing.
- Section 2: do NOT touch the Enter-key behavior without the owner's approval.

## 6. Paste-ready first message for a new chat
> chrome_manager রিপো (openjobsolutionbd/chrome_manager) নিয়ে কাজ। আগে রিপো ক্লোন করে BOOTSTRAP.md ও NOTES.md পড়ো, তারপর আমার নতুন লগ বা নির্দেশ অনুযায়ী কাজ করো। সহজ বাংলায় বলো, একবারে একটার বেশি প্রশ্ন কোরো না, আমার হয়ে সিদ্ধান্ত নাও। কাজ শেষ ও যাচাই হলে নিজেই মার্জ করবে, আমাকে জিজ্ঞেস করবে না।
