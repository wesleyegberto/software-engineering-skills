# Terminal monitor mode (`--monitor`)

Purely observability: it never changes what gets built, only whether each enabler/story gets a live terminal pane. It costs a relay chore per event, so enable it only when the user wants to watch progress.

Used by `workflow-implement` Steps 3 and 4 when `MONITOR_MODE` is true. The panes are driven by `scripts/monitor.py` of the `programming-skills:terminal-monitor` skill (standard library only; tmux or iTerm2; with neither it answers `terminal: none` and the run goes on without panes). Load that skill once to get its folder, then call `python3 <terminal-monitor folder>/scripts/monitor.py ...`.

1. **Before spawning** an agent, open its pane: `monitor.py open <E1|S1|...> --label "<unit title>"`. Use the `name` that `extract_unit.py --monitor` printed for the agent. For stories running in parallel in a tier, open all panes before spawning any agent.
2. **While the agent runs**, relay every `<teammate-message>` / `idle_notification` received for it into its pane immediately: `monitor.py push <pane> --text "[<name>] <summary>"`, for the whole life of the agent, not just the first event.
3. **After it finishes**, `monitor.py close <pane> --label "<unit title>"` pushes the closing line. The pane stays open.
4. **Final report:** mention that the panes were left open for review and that the user can end the session with `python3 <terminal-monitor folder>/scripts/monitor.py kill` (or `tmux kill-session -t agent-monitor`).

Panes are opened in the tmux session `agent-monitor`; the script prints how to attach to it.
