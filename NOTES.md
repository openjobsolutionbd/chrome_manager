# chrome_manager - handoff notes (section 1 Claude Limit Closer: extension v1.5, launcher.py v1.2.1; section 2 Chrome Opener v3.0.1; section 3 Only Chrome Opener v1.2.0)

**RULE: Every time you make a new version, or change `1-claude-limit-closer-with-extention/`, `2-chrome-opener-with-py/`, `3-only-chrome-opener/` or a decision, update the root `README.md` (version table), the changed section's own `README.md`, `CHANGELOG.md` and `NOTES.md` (and this file if a shared rule changed) in the SAME commit. Also write in the section's `NOTES.md` whatever the owner said in chat that another session would need (decisions, problems seen, test results). The owner does NOT rely on Claude's own memory: if a chat is deleted, this repo must still hold everything. Never leave these files out of date.**

Owner is non-technical: explain simply, keep replies short, propose extras before building.

## Repo layout: three independent sections (owner's decision 2026-12-02; it was four from 2026-11-28 until old sections 2 and 4 were merged)
- `1-claude-limit-closer-with-extention/` - section 1: Chrome extension + `launcher.py` + `launcher.bat` (+ its own `README.md`).
- `2-chrome-opener-with-py/` - section 2: `Chrome_Opener.py` (Python/UI Automation tool WITH memory: comes back at reset times, 5-minute cap per profile, maximized windows) + `Chrome_Opener_Shut_Down.py` (+ its own `README.md`). Since v3.0.0 (2026-12-02) it is the merge of the old section 2 (v2.1.0) and the old section 4 ("simple" v1.0.2, no memory); the old section 4 folder was deleted by the owner's decision, its history is in git before that commit.
- `3-only-chrome-opener/` - section 3 (added 2026-11-28 at the owner's request): `Chrome_Opener.py` (Python/UI Automation tool that ONLY opens profiles in batches of 10 (the next 10 open only when all of the previous 10 are finished) and watches for the limit message) + `Chrome_Opener.bat` + `Chrome_Opener_Close_All.py/.bat` + `Chrome_Opener_Shut_Down.py` (+ its own `README.md`). It is a different program from section 2's `Chrome_Opener.py` even though the file name is the same.
**The three sections are TOTALLY independent (owner's rule, 2026-11-28).** Each section folder must hold its own copy of every file it needs (e.g. `Chrome_Opener_Shut_Down.py` exists in sections 2 AND 3, and they may differ). Never make a section import, call or point to another section's files, never move a file to a shared place, and never mix their files. When you fix something in a copy, change it only in that section and record it in that section's `CHANGELOG.md`. This file (`NOTES.md`), the root `README.md` and `.gitignore` are shared. Each section has its own `NOTES.md` (owner's decision 2026-11-28) with that section's details; this root file has only the shared rules.
- Folder names start with the section number (1-, 2-, 3-). Number 4 is retired: do not reuse it for something else without telling the owner. The version of each section is written in 3 places that must always agree: the title of the section's `README.md`, the top entry of its `CHANGELOG.md`, and the version table in the root `README.md` (plus the version inside the code: `extension/manifest.json`, `launcher.py` header, `TOOLKIT_VERSION` in each section's `Chrome_Opener.py`). Each released version also gets a git tag: `claude-limit-closer-vX.Y` / `chrome-opener-vX.Y.Z` / `only-chrome-opener-vX.Y.Z` (the old tag `chrome-opener-simple-v1.0.2` belongs to the retired section 4; the old tag `v1.1.0` belongs to the project before the 2026-11-27 replacement).
- `.gitignore` hides `__pycache__/` and the private runtime files (`activity_log.txt`, `profile_state.json`, `report.txt`, `launcher.log`). Never force-add them.
Section details: `1-claude-limit-closer-with-extention/NOTES.md`, `2-chrome-opener-with-py/NOTES.md` and `3-only-chrome-opener/NOTES.md` (read the one for the section you work on).


## Owner's rules (apply to every section)
- How to talk to the owner: no lectures. Say only what blocks what the owner wants and what the OWNER must do to remove it (not how you fix it). Never give half information: on a subject give the full facts briefly so the owner can decide. Verify with evidence before advising. Nothing unverified or wrong goes into the repo.
- Owner wants simple things; propose extras first, do not build them before the owner agrees.
- The owner asked (2026-11-28) that the important facts are also kept in Claude's own memory, but the repo stays the main source: it must always hold everything another session needs.

## Working together (several sessions use this repo)
So that one session's work never breaks another's:
1. Start: `git pull` main and read this file first, then the `NOTES.md` of the section you work on.
2. Work on your own branch named `work/<topic>`, never directly on someone else's branch.
3. Before merging into main: pull main again. If main changed meanwhile, merge main into your branch and KEEP both sides' changes. Never overwrite or delete another session's work.
4. Touch only the files your task needs. If two tasks need the same file, the later one waits for the first to be merged.
5. Update `README.md`, `CHANGELOG.md` and the section's `NOTES.md` (and this file if a shared rule changed) in the same merge. When something becomes old or wrong, delete it.
6. Push to main only finished, working changes. Do not rewrite history (no force push).
7. Put the task you are doing under "Active work" below when you start, and remove the line when you finish.

## Active work
- Chrome Opener 3.0.1 stability fixes completed on branch `work/chrome-opener-3.0.1-stability`.

## Open for later (owner's words 2026-12-02)
- Section 3: the owner will work on it later. Known open problem (recorded in `3-only-chrome-opener/NOTES.md`): the tool presses Enter after closing a window; if focus is in another app the Enter can land there. The owner said on 2026-12-02: do NOT work on this now.
