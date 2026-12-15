---
description: Catch the user up on what changed in this chat since their last message, in plain words, and list every decision waiting on them with enough detail to decide from the reply alone.
argument-hint: ""
metadata:
  author: Lauren Tan (pstack)
  source: https://github.com/cursor/plugins/tree/main/pstack/skills/ketchup
---

Catch the user up on what changed since the last message they wrote before this command, and help them understand each change, not only where it stands. Then lay out every call waiting on them. Notifications and subagent results are not their messages. Assume the user remembers their last message and nothing after it.

Use plain words and short sentences, like one person catching up another. Say what changed for the user, not how you did it ("the tests pass", not "CI is green"). Leave out hashes, paths, commands, build numbers and test counts unless the user needs one to act. Name each PR, branch or agent as the user knows it.

## Gather (read-only)

Do not change code, start a job or post anything. Collect your own work since that message, subagent reports, and messages from anyone else in this chat. Check the current state of each PR, CI run or agent this chat touched. Verify each number you show, and say so when you correct one.

An **action item** is a call only the user can take: a product choice, an approval, an irreversible action, or access you lack. Include any still waiting, even one raised before their last message. Work you can still do yourself is not an action item. Never invent a call to fill the reply.

For each item collect: its link, what it changes for users, the evidence behind your pick, its risk and your pick. Write "unknown" for a missing fact the call needs.

## Reply

Spend words on the calls, not on the story.

1. One sentence naming what waits on the user, or saying nothing does. If nothing happened and nothing waits, say so and stop.
2. What happened, under 100 words, pictures first (screenshots, videos, a small Mermaid diagram), then one short bullet per thing they asked for: what came of it and whether it is done, running, failed or not checked. Never mark done something that still waits on them.
3. Action items. Ask the call the user owns and give your pick. Each item has about 30 words: link and name, what it changes for users, evidence, risk (even if low). For items sharing a call, state the call and pick once, then one bullet each, riskiest first. For a choice between options, give each option's gain and cost. Say what waiting costs only when it is more than a delay.
4. One line naming work you can still do yourself.

Never cut items or shrink them to hit a word count. Draw only what a picture explains better than a sentence (at most six boxes, eight words per box). Never draw a status list, never invent numbers or screenshots.
