# chrome_manager - handoff notes

**New session? Read `BOOTSTRAP.md` first (short start-up guide), then this file.**

**RULE: এই repository-তে ৪টি independent development line আছে। কোনো line বদলালে সেই line-এর README/CHANGELOG/NOTES/VERSION এবং root README একই commit-এ update করতে হবে। Section 1-এ Script (launcher.py) ও Browser Extension-এর version সবসময় একই নম্বর থাকবে (মালিকের সিদ্ধান্ত, ২০২৬-১২-০৬; ২.০ থেকে)। অন্য section-এর code reuse/call করা যাবে না; আলাদা folder-এ independent copy রাখতে হবে।**

## Owner is non-technical
Owner-কে সহজ বাংলায় সংক্ষেপে বলতে হবে। আগে যাচাই, তারপর সিদ্ধান্ত; অনুমানকে নিশ্চিত তথ্য হিসেবে বলা যাবে না।

## Repo layout: four independent versions
- 1-script-extension/ - Section 1: Python launcher + Chrome Browser Extension. Launcher 3.36; Extension 3.36.
- 2-ten-profile-limit/ - Section 2: Python tool that opens profiles in batches of 10, watches the free-limit message, and does not enter chats or click Continue.
- 3-auto-continue-limit/ - Section 3: Python/UI Automation tool; one profile at a time, chat scan, Continue/Try again, limit detection and reset memory. Current version 3.0.2.
- 4-display-pixel-safe/ - Section 4: independent Python/UI Automation line focused on structural target selection across display sizes, resolutions and DPI. Current version 4.1.4.

**All four sections are TOTALLY independent.** Each folder holds its own copy of every file it needs. Never make one section import, call or point to another section's files. When fixing a copied program, change and record it only in that section.
- Folder names start with section number (1-, 2-, 3-, 4-). Only Section 1 is an active development line; Sections 2, 3 and 4 are FROZEN (owner, 2026-12-09, see Owner's rules).
- Section 1 uses the launcher.py header and extension/manifest.json as version sources; both must show the SAME number (from 2.0). Sections 2/3/4 use TOOLKIT_VERSION in their own Chrome_Opener.py.
- The root README, each section README, CHANGELOG, NOTES and VERSION.md must agree.
- .gitignore hides __pycache__/ and private runtime files (activity_log.txt, profile_state.json, report.txt, launcher.log). Never force-add them. (2026-12-19: the old `1-script-extension/launcher.log` exception was removed together with the file; the log is private again.)
Read the relevant section NOTES.md before changing that version.

## Owner's rules
- No lectures. Say only what blocks what the owner wants and what the owner must do to remove it. Verify with evidence before advising.
- Propose extras first; do not build them before the owner agrees.
- (2026-12-25) Coding bugs: fix them without asking permission. A new feature: the owner decides first.
- (2026-12-09) FROZEN: Sections 2, 3 and 4 (`2-ten-profile-limit/`, `3-auto-continue-limit/`, `4-display-pixel-safe/`). The owner does not want any work on them. Do not edit, rename, re-version or "clean up" anything inside those folders (code, docs, file names, versions), and do not copy from or point to them. Only the owner can lift the freeze, in chat. The CI check keeps running on them as before. Only Section 1 is worked on.
- The repo is the main handoff source: it must hold everything another session needs.
- After a merge, tell the owner with a green check mark next to the word merge, exactly in this form: "✅মার্জ (PR #N)" (check mark first, then মার্জ). Use the check mark only when the merge really happened.

- (2026-12-05) Section 1: the repo folder `1-script-extension/` and the owner's Drive folder of the same name must hold the SAME files (code and docs). Claude's Drive connector cannot overwrite existing Drive files (canEdit=false), so after any change to section 1 the changed files are pushed to the repo (no zip, owner 2026-12-10) and the owner copies them to the PC and to Drive; say so in the report.

## Working together
1. Start from current main and read this file, then the NOTES.md of the section being changed.
2. Work on a dedicated branch named work/<topic>; do not work on another session's branch.
3. Before merging, compare with latest main and preserve all parallel work.
4. Touch only files required by the task.
5. Update README.md, CHANGELOG.md, NOTES.md and VERSION.md together whenever a version changes.
6. Push only completed changes. Do not rewrite history or force-push.
7. Record active work here and remove the entry when finished.

## Branch rule
- (owner, 2026-12-07) A branch whose work is finished is deleted automatically: `.github/workflows/auto-delete-merged-branch.yml` deletes the branch when its pull request is merged. Do not keep old branches.

## Active work
- None. The four-version adversarial audit and CI validation are complete. Real Windows/Chrome multi-display validation remains a documented follow-up.

## Open for later
- Section 2 (10 Profile + Limit): owner previously asked not to change the Close_All Enter-key behavior yet. Known risk: helper may send Enter when foreground focus is elsewhere. Do not change without owner approval.
