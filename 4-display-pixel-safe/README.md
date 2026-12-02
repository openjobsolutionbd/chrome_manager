# ৪. Display / Pixel Safe — Chrome Opener

Script: 4.0.0

লক্ষ্য হলো বিভিন্ন monitor size, resolution, scaling/DPI এবং pixel layout-এ UI Automation target selection স্থিতিশীল রাখা। Screen coordinate, monitor size/DPI বা cached pixel geometry দিয়ে target বাদ দেওয়া যাবে না। UIA tree structure, control name এবং semantic context ব্যবহার করতে হবে।

এটি Section 3-এর independent development copy; Section 3 বদলালে Section 4 নিজে থেকে বদলাবে না।

Real Windows-এ 100%, 125%, 150% scaling এবং ভিন্ন resolution/monitor-এ test করতে হবে।