# chrome_manager

এই repository-তে **৪টি আলাদা development version** আছে। প্রত্যেকটি নিজের folder-এ থাকে; এক version-এর runtime code অন্য version-এর file import/call করে না।

## Version overview

| # | Version | কী করে | Current version |
|---|---|---|---|
| ১ | [Script + Browser Extension](1-script-extension/README.md) | একটা একটা করে profile, chat Continue/Try again, শুরুতে আগের Chrome বন্ধ, claude.ai/chats থেকে শুরু, limit হলেই শুধু Chrome close; না হলে খোলা থাকে | Script/Launcher **3.24** · Extension **3.24** |
| ২ | [10 Profile + Limit](2-ten-profile-limit/README.md) | ১০টি profile এক batch-এ, batch শেষ হলে পরের batch, limit detection | Script **1.2.0** |
| ৩ | [Auto Continue + Limit](3-auto-continue-limit/README.md) | এক profile করে, chat scan, Continue/Try again, limit ও reset memory | Script **3.0.2** |
| ৪ | [Display / Pixel Safe](4-display-pixel-safe/README.md) | UIA structural matching; pixel/monitor geometry দিয়ে target বাছাই নয় | Script **4.1.4** |

### কোনটি বেছে নেবেন
- **১:** Browser Extension + Python launcher workflow চাইলে।
- **২:** শুধু ১০টি profile batch করে limit detect করতে চাইলে; chat action নেই।
- **৩:** Chat খুলে paused chat-এ Continue/Try again চালাতে চাইলে।
- **৪:** বিভিন্ন display/resolution/DPI-তে target selection-এর pixel dependency কমানোর আলাদা development line চাইলে।

**Version ৩ ও ৪ স্বাধীন।** Section 3-এ fix করলে Section 4-এ আলাদা করে প্রয়োগ ও test করতে হবে।

## Folder structure

~~~text
chrome_manager/
├── README.md
├── NOTES.md
├── BOOTSTRAP.md
├── .gitignore
├── 1-script-extension/
│   ├── README.md
│   ├── CHANGELOG.md
│   ├── NOTES.md
│   ├── VERSION.md
│   ├── launcher.py
│   ├── launcher.bat
│   ├── launcher.log
│   └── extension/
│       ├── manifest.json
│       ├── background.js
│       └── content.js
├── 2-ten-profile-limit/
│   ├── README.md
│   ├── CHANGELOG.md
│   ├── NOTES.md
│   ├── VERSION.md
│   ├── Chrome_Opener.py
│   ├── Chrome_Opener.bat
│   ├── Chrome_Opener_Close_All.py
│   ├── Chrome_Opener_Close_All.bat
│   └── Chrome_Opener_Shut_Down.py
├── 3-auto-continue-limit/
│   ├── README.md
│   ├── CHANGELOG.md
│   ├── NOTES.md
│   ├── VERSION.md
│   ├── Chrome_Opener.py
│   └── Chrome_Opener_Shut_Down.py
└── 4-display-pixel-safe/
    ├── README.md
    ├── CHANGELOG.md
    ├── NOTES.md
    ├── VERSION.md
    ├── Chrome_Opener.py
    └── Chrome_Opener_Shut_Down.py
~~~

## Version discipline
- Section 1-এর Script/Launcher version এবং Extension manifest version সবসময় একই নম্বর থাকবে (মালিকের সিদ্ধান্ত, ২০২৬-১২-০৬; ২.০ থেকে); দুটোই একসাথে বদলাতে হবে।
- Section 2/3/4-এ Chrome_Opener.py-এর TOOLKIT_VERSION ওই folder-এর Script version।
- প্রতিটি section-এর README.md, CHANGELOG.md, NOTES.md, VERSION.md এবং এই root version table একই release state দেখাবে।
- Runtime ব্যক্তিগত files (activity_log.txt, profile_state.json, report.txt, launcher.log) commit করা যাবে না। একমাত্র ব্যতিক্রম: মালিকের নির্দেশে `1-script-extension/launcher.log` রিপোতে থাকে।

## নোট
সবার জন্য development/maintenance rules: [NOTES.md](NOTES.md)। প্রতিটি version-এর নিজস্ব NOTES.md-এ ওই version-এর detail ও test status আছে.
