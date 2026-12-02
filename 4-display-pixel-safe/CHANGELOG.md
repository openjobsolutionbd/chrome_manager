# ৪. Display / Pixel Safe — পরিবর্তনের ইতিহাস

## 4.1.1 — ২০২৬-১২-০৩
- বাগ ফিক্স: chat scan আগে Chrome-এর নিজের বাটন (Tab search, New Tab, Close this view, Mute tab, Tab groups ইত্যাদি) ও address bar-কে chat row ধরে খুলতে চেষ্টা করত (লগে ১৬ profile × ১০ বাটন)। এখন row শুধু Claude page-এর Document subtree থেকে নেওয়া হয় (UIA control type + tree depth; pixel বা rectangle নয়)।
- Document শনাক্ত না হলে scan fail-closed করে।
- CHAT_SCAN_REVISION 6: আগের সংরক্ষিত ভুল "pending" chat বাতিল হবে।
- Real Windows/Chrome-এ (vertical tabs সহ) যাচাই pending।

## 4.1.0 — ২০২৬-১২-০২
- Chat-list detection ও row selection থেকে window/pane percentage, pixel bounds, row height এবং BoundingRectangle filtering সরানো।
- UIA heading, control type, semantic label এবং tree order দিয়ে chat row নির্বাচন।
- Continue/Try again context matching tree-index-based করা।
- UIA InvokePattern / SelectionItemPattern অগ্রাধিকার; unsupported হলে Click fallback।
- Saved chat-scan invalidation-এর জন্য CHAT_SCAN_REVISION 5।
- Real Windows multi-DPI validation pending।

## 4.0.0 — ২০২৬-১২-০২
- Section 3 থেকে independent Display / Pixel Safe development line তৈরি।
