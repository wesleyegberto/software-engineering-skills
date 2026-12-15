# Context budget

Context overflow degrades reasoning quality, creates compression artifacts and halts progress.

- **Size phases and cap scope.** Limit the files per phase, set turn budgets and account for the cost of each mechanism (every tool result, every file read, every agent report lands in context).
- **Route bulk to subagents.** Large outputs, long files, repeated reads and trace parsing run in a subagent. The main thread keeps the reduced finding, not the raw payload.
- **Summaries, not dumps.** Ask subagents for a fixed report shape (status, evidence pointer, open issues) and do not paste their raw output into the next brief. Pass file pointers instead of inlined context.
- **Avoid the last 20% of the window** for large multi-file work. Hand off earlier with a short state capsule (see the `/recall` command).
