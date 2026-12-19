# Version Identity — Section 1

Script/Launcher: 3.24
Browser Extension: 3.24 (3.24 changes only the version numbers: no behaviour change; the "Your usage limit resets ..." banner text from 3.23 stays)
Compatibility: launcher 3.24 ↔ extension 3.24 (both send/require the header `X-CLC: 1`, introduced in 1.3.1 / 1.7). Update both together. Owner's decision (2026-12-06): from 2.0 on, Script and Extension always carry the SAME version number; the 3.23/3.22 split was a one-time exception and ends with 3.24. The extension reloads itself only when its manifest version changes (rule 3.8), so copy the `extension` folder to the PC after this change.
