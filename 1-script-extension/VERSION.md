# Version Identity — Section 1

Script/Launcher: 1.3.2
Browser Extension: 1.7
Compatibility: launcher 1.3.2 ↔ extension 1.7 (extension 1.7 sends the header `X-CLC: 1` with every request; launcher 1.3.1 refuses requests without it. Older pairs do not work together: update both)