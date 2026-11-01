# Terminal monitor mode (`--monitor`)

Purely observability: it never changes what gets built, only whether each enabler/story gets a live terminal pane. It costs a relay chore per event, so enable it only when the user wants to watch progress.

Used by `workflow-implement` Steps 4 and 5 when `MONITOR_MODE` is true.

1. **Before spawning** an agent, call the `programming-skills:terminal-monitor` skill with `mode=agent`, `label=<unit title>`, `pane-name=<E1, S1, ...>`, `agent-name=<exact name passed to Agent>` (terminal-monitor Step 2). Use the same `name` in both calls. For stories running in parallel in a tier, open all panes before spawning any agent.
2. **While the agent runs**, relay every `<teammate-message>` / `idle_notification` received for it into its pane immediately (terminal-monitor Step 3), for the whole life of the agent, not just the first event.
3. **After it finishes**, push the closing line into the pane (terminal-monitor Step 4). Do not close the pane.
4. **Final report:** mention that the panes were left open for review and that the user can close the session with `tmux kill-session -t agent-monitor`.
