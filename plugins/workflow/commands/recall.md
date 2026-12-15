---
description: Rebuild your recent working context from your chat history, live git state and the shared record (PRs, tickets, incidents), then hand back a tight state brief. Use before starting or resuming work.
argument-hint: "[topic] [window, default last 7 days]"
metadata:
  author: Lauren Tan (pstack)
  source: https://github.com/cursor/plugins/tree/main/pstack/skills/recall
---

Rebuild the user's recent working context for `$ARGUMENTS` and hand back a tight capsule of where things stand now and what to do next. Read only what the in-scope threads need, then stop.

Context lives in two records. Your chat history holds what you did and decided. The shared record holds what happened around the same code under other names: symptoms users keep reporting, fixes that shipped and were reverted, errors still firing. It lives in source control, the issue tracker, chat channels, docs and error tracking. Do not reconstruct a feature with a long bug tail from transcripts alone.

Transcripts are at `~/.claude/projects/<slug>/<session>.jsonl`, where `<slug>` is the workspace path with each `/` and `.` turned into `-`. Each line is one message.

## Steps

1. **Classify.** Resuming one specific prior chat is a session pickup, not this. If the user already gave a full state capsule (paths, branch, the change), use it and skip mining.
2. **Lock the scope.** Pin the window (default the last 7 days), the topic and the workspace (the active one. Never read another project's transcripts unless asked). State the scope back. Never turn "all" into "recent N" silently.
3. **Fan out over chat history.** Spawn parallel read-only subagents on a fast model, each taking a slice. Tell each to order candidates by real modification time (`ls -t`), grep the topic first, read only matching chats and relevant regions, and skip the current chat and noise. Each returns one block per chat: topic, goal, decisions, open threads, struggles and corrections, artifacts (PRs, tickets, branches), citing the session id. For one or two chats, search directly. Raw transcripts stay in the subagents.
4. **Sweep the shared record** whenever the topic names a feature, file, area or bug. One investigator per source (git history, issue tracker, chat, docs, error tracker), in parallel with step 3. Ask each: current state, what was tried and did not hold, what users still report. Null results are findings. Skip an unavailable source and say so.
5. **Verify against live state.** Check the PRs, branches and tickets surfaced with `git` and `gh`. When the answer hinges on what an agent actually did, read the full transcript.
6. **Write the brief.**

## Output contract

- **Capsule.** At most 5 bullets: what this work is and where it stands.
- **Threads.** One line each with exactly one status tag: `[merged #N]`, `[open PR #N]`, `[in flight <branch>]`, `[verified, uncommitted]`, `[reverted #N]` or `[planned, not started]`. An untagged thread is not done, so tag it.
- **Problems.** At most 5 recurring ones, including symptoms users keep reporting and fixes that shipped and were reverted.
- **Next move.** The single most useful concrete action.

Leave out adjacent features unless they block this one. Cut detail before you cut threads. Cite chat findings by session id and shared-record findings by source (PR number, ticket id, error-tracker issue). Sanitize private context before any public output.
