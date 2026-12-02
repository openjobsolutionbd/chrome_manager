# Section 3: Auto Continue + Limit

Script version: 3.0.1

Workflow: profile → claude.ai/new → chat list → chat → Continue/Try again → limit detect → close/save reset → later resume।

User pause time budget consume করবে না। UIA target selection screen/display geometry-নির্ভর হবে না। CHAT_SCAN_REVISION saved scan state invalidate করতে ব্যবহৃত হয়।

এই section অন্য section-এর file import/call করবে না।

## Adversarial audit fix (v3.0.2)
A stale rect tuple reference in _find_chat_action() could raise NameError when a Continue/Try again candidate was found. The selector now stores only the UIA tree index and control; context matching uses the same tree-index representation. Real Chrome/Windows validation remains pending.
