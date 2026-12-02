# chrome_manager

এখন রিপোতে ৪টি আলাদা, স্বাধীন development version আছে।

| # | Folder | উদ্দেশ্য | Version |
|---|---|---|---|
| ১ | 1-script-extension/ | Script + Browser Extension; ১০টি করে profile, Continue/Try again, limit | Script 1.2.1 · Extension 1.5 |
| ২ | 2-ten-profile-limit/ | ১০ profile batch + limit; chat action নেই | Script 1.2.0 |
| ৩ | 3-auto-continue-limit/ | Auto Continue/Try again + limit + reset memory | Script 3.0.1 |
| ৪ | 4-display-pixel-safe/ | Display/resolution/DPI/pixel-independent UIA target selection | Script 4.0.0 |

Version 3 এবং 4 ইচ্ছাকৃতভাবে আলাদা development line। একটির code change অন্যটিতে automatically যাবে না।

## Version rule
Script version এবং Browser Extension version আলাদা। Version 1-এ launcher এবং extension-এর version আলাদা করে track হবে। Version 2/3/4-এ Script version আলাদা থাকবে।

## Independence rule
প্রতিটি folder নিজের প্রয়োজনীয় file নিজের folder-এ রাখবে। কোনো version অন্য version থেকে import/call করবে না।