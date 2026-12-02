# Section 4: Display / Pixel Safe - notes (v4.1.4)

## Purpose
A separate display/pixel-focused development line based on the Auto Continue + Limit workflow. This folder must not import or call Section 3 files.

## Version
Script: 4.1.4
Browser Extension: N/A
CHAT_SCAN_REVISION: 7 (invalidate old saved chat-scan state after structural row-selection changes)

## Selection and activation
- The main chat-list boundary is inferred from UIA heading names, page-specific markers and tree order, not screen coordinates.
- If the page provides only an ambiguous sidebar heading, it is not accepted as the main list boundary.
- Chat rows are selected by control type, normalized name, placeholder filtering and UIA traversal order.
- No pane percentages, row pixel heights, monitor dimensions or BoundingRectangle values are used to filter chat rows.
- Continue / Try again is associated with paused/error message context by UIA tree-index distance, not rectangle proximity.
- _click_control prefers GetInvokePattern().Invoke() or GetSelectionItemPattern().Select(); Control.Click() is retained only as a compatibility fallback.
- If the main-list heading cannot be identified, chat scanning fails closed rather than scanning the full root tree.
- Chat rows are taken only from the Claude page Document subtree that contains the main-list heading (control type + tree depth). Chrome's own tab strip/toolbar/omnibox controls can follow the page in tree order (vertical tabs) and must never become rows. No Document ancestor => fail closed (v4.1.1).
- v4.1.2: `_is_non_chat_page_control` drops page controls that are inside the Document but are not chats: sidebar account block (email, 'name · Free', 'name Free', lone plan label), lone punctuation such as '·', 'Get apps and extensions', and the 'Newest document available…' keyboard hint. Plan-label rules apply only to Button/Custom/Text controls, never to Hyperlink/ListItem rows, so a real chat titled e.g. 'sugar free' is kept. Evidence: activity_log of 2026-12-02/03 (profiles 3, 10, 12, 21).
- v4.1.3: `_is_non_chat_page_control` also drops names starting with 'filter and group' (the 'Filter and group recents' toolbar button). Log evidence: 8 profiles each waited the full 90s readiness timeout on it.
- v4.1.4: Claude's empty chat page says 'No activity yet.' (seen in the v4.1.3 log, Profile 1, with screenshot). It is now an explicit empty-state marker in `_wait_for_chat_list` and is excluded from chat rows, so a profile with zero chats completes the scan instead of timing out.
- Known open: in the same log a few real chats ('question input in repo', 'PC Cleaner chat') also logged 'could not open chat'; cause not yet visible in the log, needs a live Windows trace.

## Required real-device test matrix
- Windows scaling: 100%, 125%, 150%.
- At least one low and one high display resolution.
- Single monitor and multiple monitors.
- Sidebar View all navigation.
- Chat-list heading and row detection.
- Continue and Try again detection and successful activation.
- Limit detection and reset-state persistence.

## Status
Real Windows/Chrome multi-DPI and multi-monitor validation is still pending. The tree-order heuristics must be verified against the live accessibility tree before describing this version as production-ready.

## Audit history
v4.0.0 was initially a renamed copy of Section 3.0.1 and still used pixel/rectangle-based chat-list filtering. v4.1.0 replaces that filtering with UIA structural matching and fixes the stale action-candidate tuple.
