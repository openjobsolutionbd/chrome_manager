# Version Identity — Section 1

Script/Launcher: 3.22
Browser Extension: 3.23 (3.23 only adds the "Your usage limit resets ..." banner text to content.js; launcher.py is unchanged and stays 3.22)
Compatibility: launcher 3.22 ↔ extension 3.23 (both send/require the header `X-CLC: 1`, introduced in 1.3.1 / 1.7). Update both together. Owner's decision (2026-12-06): from 2.0 on, Script and Extension always carry the SAME version number; 3.23 breaks this once, on purpose: the extension reloads itself only when its manifest version changes (rule 3.8), and launcher.py needed no change.
