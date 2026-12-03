# ৪. Display / Pixel Safe — পরিবর্তনের ইতিহাস

## 4.1.4 — ২০২৬-১২-০৩
- বাগ ফিক্স: যে profile-এ কোনো chat নেই, Claude সেখানে "No activity yet." লেখে। এটা ফাঁকা অবস্থা হিসেবে চেনা হতো না; লেখাটাকেই chat row ধরে চাপা হতো, ফলে ৯০ সেকেন্ড অপেক্ষা, scan ব্যর্থ ও window বন্ধ হতো (৪.১.৩-এর লগে Profile 1)। এখন "No activity yet" ফাঁকা chat তালিকা হিসেবে ready ধরা হয় এবং scan 0 chat নিয়ে সঙ্গে সঙ্গে সম্পূর্ণ হয়।
- Real Windows/Chrome-এ যাচাই pending।

## 4.1.3 — ২০২৬-১২-০৩
- বাগ ফিক্স: chat তালিকার টুলবার বাটন "Filter and group recents" chat row ধরে খোলা হতো; ফলে প্রতিবার ৯০ সেকেন্ড readiness অপেক্ষা নষ্ট হতো (লগে ৮টি profile-এ, মোট প্রায় ১২ মিনিট)। এখন "filter and group…" দিয়ে শুরু হওয়া নাম chat তালিকা থেকে বাদ।
- Real Windows/Chrome-এ যাচাই pending।

## 4.1.2 — ২০২৬-১২-০৩
- বাগ ফিক্স: Claude page-এর ভেতরের sidebar account অংশ (email, "নাম · Free", "Debugging Free"), "Get apps and extensions", একা "·"/"Free" এবং "Newest document available…" কিবোর্ড-হিন্ট chat row ধরে খোলার চেষ্টা হতো (লগে অন্তত ৪টি profile-এ)। এখন এগুলো chat তালিকা থেকে বাদ; নাম + control type দিয়ে সিদ্ধান্ত, pixel নয়।
- আসল chat ("sugar free", "Pro tips…" ইত্যাদি) যাতে বাদ না পড়ে, তাই plan-label নিয়ম শুধু Button/Custom/Text control-এ; Hyperlink/ListItem row-তে নয়।
- CHAT_SCAN_REVISION 7; JUNK_CHAT_TITLES-এ নতুন ভুল নাম যোগ।
- CI: Section 4-এর প্রত্যাশিত version 4.1.2 এবং synthetic test-এ `_web_document_span` ও নতুন helper যোগ (4.1.1-এ CI পুরোনো 4.1.0 ধরে ছিল ও function লোড করতে পারত না)।
- Real Windows/Chrome-এ যাচাই pending।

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
