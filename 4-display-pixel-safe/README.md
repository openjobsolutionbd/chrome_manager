# ৪. Display / Pixel Safe — Chrome Opener (v4.1.5)

এটি Auto Continue + Limit workflow-এর একটি **সম্পূর্ণ আলাদা development copy**। লক্ষ্য হলো বিভিন্ন monitor size, resolution এবং Windows scaling/DPI-তে UI Automation target selection যেন manually calculated screen pixel position-এর ওপর নির্ভর না করে।

## কাজ
- এক profile একবারে খোলে।
- Windows UI Automation tree থেকে Claude page পড়ে।
- Main chat-list heading, control type ও tree order দিয়ে chat row খোঁজে।
- Paused chat-এর Continue / Try again action semantic message context ও tree order দিয়ে খোঁজে।
- Free-limit দেখলে profile বন্ধ করে reset time state-এ রাখে।

## Display / pixel rules
- Chat-row selection-এ window-width percentage, pane left/right boundary, row pixel height বা BoundingRectangle filter ব্যবহার হয় না।
- Continue / Try again selection-এ screen coordinate বা rectangle distance ব্যবহার হয় না।
- UIA InvokePattern / SelectionItemPattern থাকলে সেগুলো দিয়ে control activate করার চেষ্টা হয়; provider pattern না দিলে Control.Click() compatibility fallback থাকে।
- Main chat-list boundary শনাক্ত করা না গেলে sidebar বা open-conversation text-কে chat row ধরে নেয় না; scan fail-closed করে।

## Files and version
- Script: **4.1.5** — Chrome_Opener.py
- Browser Extension: নেই
- Chrome_Opener_Shut_Down.py — Section 4-এর নিজস্ব shutdown helper
- VERSION.md, README.md, CHANGELOG.md, NOTES.md — Section 4-এর নিজস্ব version record

## Test status
আসল Windows/Chrome-এ এখনো multi-display test হয়নি। 100%, 125%, 150% scaling, ভিন্ন resolution এবং single/multiple monitor-এ test pending। এখনই production multi-DPI-tested বলা যাবে না।
