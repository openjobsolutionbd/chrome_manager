# chrome_manager - handoff notes

Owner-এর ৪টি সিদ্ধান্ত:
1. Script + Browser Extension version থাকবে।
2. ১০টি profile খোলা + limit ধরার version থাকবে।
3. Auto Continue + limit ধরার version থাকবে।
4. বিভিন্ন display, resolution, scaling/DPI এবং pixel layout-এ কাজের উপযোগী version থাকবে।

## Independent development
চারটি version সম্পূর্ণ আলাদা। একই filename একাধিক folder-এ থাকা ইচ্ছাকৃত। কোনো version-এর runtime code অন্য version-এর file import/call করবে না।

## Version tracking
- Section 1: launcher.py version এবং extension/manifest.json version আলাদা।
- Section 2/3/4: Chrome_Opener.py-এর TOOLKIT_VERSION আলাদা।
- প্রতিটি section-এ VERSION.md থাকবে।
- Root README, section README, CHANGELOG এবং NOTES একই release state দেখাবে।

Runtime files activity_log.txt, profile_state.json, report.txt এবং launcher.log commit করা যাবে না।