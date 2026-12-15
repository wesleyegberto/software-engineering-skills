# Forensics

The deliverable is a cited diagnosis, not a fix. Hand back to a bug-fix or perf loop once the cause is known.

## Live process (runtime forensics)

Instrument the live process. Do not theorize from source.

1. Capture the live signal: a CPU profile for a spinning process, a heap snapshot for a leak, a trace for a visual glitch. A real artifact, not a guess.
2. Reduce it to the smoking gun: the function on the hot path, the retainer chain from the leaked object to a GC root, the loop firing without input. Parse large artifacts in a subagent and keep the reduced finding in the main thread.
3. Prove the mechanism before believing it. Inject instrumentation into the running process (or hotfix the live code without reloading) to confirm the hypothesis cheaply.
4. Map the finding to source: file, symbol and the line that allocates or schedules.

Reply with the signal captured, the reduced finding, how you proved the mechanism, the source location and artifact paths.

## Existing capture (trace forensics)

The artifact is a fixed dataset. Read it, do not re-run it.

1. Identify the format and load it with the right tool (DevTools or a trace parser for cpuprofile and `.json.gz`, a text editor for a spindump, heap tooling for a heapsnapshot).
2. Transform it into something queryable: dump the trace or heap snapshot into sqlite, one row per sample, frame or node. Reach the queryable shape before you read.
3. Narrow to the cause. Query the frames holding the most time and walk the call tree to the hot path. For a leak, follow the retainer chain to a GC root. For a spindump, find the thread stuck on CPU or blocked and its wait reason.
4. Attribute to source via the artifact's own symbols. A frame with no source mapping is not yet a diagnosis. Resolve the symbols or say the artifact does not carry them.
5. With a paired capture, diff before and after to confirm. Otherwise mark the finding as the strongest hypothesis the artifact supports, not a confirmed cause.

Reply with the artifact and format, the reduced finding, the source location, artifact paths, and whether a paired capture confirmed it.
