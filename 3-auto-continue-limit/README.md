# ৩. Auto Continue + Limit — Chrome Opener

Script: 3.0.1

এক profile একবারে খোলে, main tab-এ chat list-এ যায়, paused chat-এ Continue/Try again চাপতে পারে, free-limit detect করে এবং reset time মনে রাখে। User pause time profile budget consume করে না। Continue/Try again selection-এ display rectangle/monitor size দিয়ে target বাদ দেওয়া হয় না।

Browser Extension নেই। Real Windows + Chrome validation এখনো প্রয়োজন।

## Audit correction (v3.0.2)
The Continue/Try again selector previously kept a stale reference to a local rectangle variable after rectangle-based filtering was removed. That could raise NameError when an action candidate was found. The selector now stores only the UIA tree index and control.
