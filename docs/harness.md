# The workflow as a harness

AI agents produce code faster than a person can read it. The scarce resource is human attention, not code. The plugin is a **harness**: a structure around the agent that keeps the output reliable and spends your attention only where it matters.

This page shows how each part maps to the plugin.

```mermaid
flowchart LR
    classDef layer fill:#e3f2fd,stroke:#1e88e5,color:#0d3c61
    classDef step fill:#f1f8e9,stroke:#689f38,color:#1b3a0c
    classDef human fill:#fff8e1,stroke:#f9a825,color:#5d4200

    subgraph H["The harness: five layers around the agent"]
        direction LR
        L1["1. Durable artifacts<br/><small>prd, spec, plan</small>"]:::layer
        L2["2. Machine-checkable guardrails<br/><small>checks, tests, verify</small>"]:::layer
        L3["3. Engineering memory<br/><small>analysis, status, git history</small>"]:::layer
        L4["4. Attention gates<br/><small>approvals, inbox</small>"]:::layer
        L5["5. Delegation<br/>rules<br/><small>size triage<br/>one agent per unit</small>"]:::layer
    end

    IN["Inputs<br/>idea, Jira issue, file"] --> AG["AI coding agents"]:::step
    AG --> VAL["Automated<br/>validation<br/><small>coverage check,<br/>tests, verify</small>"]:::step
    VAL --> REV["Human review<br/><small>review and decide</small>"]:::human
    REV --> DEP["Deploy"]

    H -. shapes .-> AG
    H -. gates .-> REV
    ATT(["Human attention<br/>(scarce)"]):::human -. spent only at the gates .-> REV
```

Read it from left to right. Inputs become tasks. Agents turn them into code. Automated validation filters the output. A person reviews only what passed it. The five layers above decide how the agents work and where the person is asked to look.

## The five layers in the plugin

| Layer | What it means | Where it is in the plugin |
|---|---|---|
| **1. Durable driving artifacts** | The work is driven by documents that outlive the chat, not by prompts. | `prd.md`, `spec.md` and `plan.md` per feature. The spec holds Given/When/Then scenarios (`SC-n`), each tagged with a test level. Ids link a plan unit back to a scenario and a PRD item. See [Files and ids](../plugins/workflow/docs/files.md). |
| **2. Machine-checkable guardrails** | A tool decides if the output is acceptable, not the agent's own opinion. | `wfactory check` (every PRD item is in the spec, every scenario is in exactly one unit), tests per unit, the Definition of Done, and [`/workflow-verify`](../plugins/workflow/docs/workflow-verify.md), which judges in a clean context. |
| **3. Engineering memory** | Decisions and context stay in the repository, so a new run starts informed. | `codebase-analysis.md` (analyzed once, reused), `implementation-status.md`, `factory.json` and `memory.md` per feature, and one git branch per unit. |
| **4. Attention gates** | The human reviews at named points, not continuously. | Each skill ends with a confirmation. The factory stops at three gates: spec, plan and pull request. `wfactory inbox` and the dashboard list what waits for you. |
| **5. Delegation rules** | Risk decides who does the work. | [Size triage](../plugins/workflow/skills/workflow-intake/references/size-triage.md): XS/S goes to `/workflow-quick-fix`, M gets a lean flow, L/XL gets the full flow with `architecture.md` and separate gates. One agent builds one unit. You can always override the suggestion. |

## Where your attention goes

Your attention is spent at four places, and only there:

1. The interviews in `/workflow-explore-idea` and `/workflow-specify`, which fill the gaps the agents cannot decide.
2. The approval of the spec and of the plan.
3. The review of the pull request, after the automated validation passed.
4. The questions an agent raises when a decision is yours.

Everything between these points runs without you: the agents write code, and the checks and tests run on their own.

## What changes in practice

| Without it | With it |
|---|---|
| Every review checks something different | A review follows a checklist, by severity, in a fixed report format |
| The agent starts coding from a one-line prompt | The agent interviews you, writes a PRD, a spec and a plan, and then builds it |
| Tests and checks are skipped or claimed as passing | Each unit ends with the real output of the tests and the checks |
| The spec silently drops a journey, a business rule or a validation criterion of the PRD | `wfactory check` lists every PRD item (`J-n`, `BR-n`, `VC-n`) that the spec does not cover. An item stays out only with a written reason ("not covered: …") |
| Test scenarios are written without a link to the user journeys | Every scenario (`SC-n`) is traced to the PRD items it proves. The spec check also reports scenarios without exactly one test level, open questions and a missing `architecture.md` in L/XL |
| A scenario is forgotten in the plan, or two stories test the same one | The plan check reports each `SC-n` that is in no unit or in more than one, and each id the plan cites that the spec does not have |
| The agent makes a failing test pass by skipping it, loosening it or adding a suppression | `unit_check.py` flags skipped tests, suppressions, bypass flags and deleted tests in the added lines. A unit is done only if each of its scenarios has a passing test that names it |
| "Done" is the agent's own word | A script applies fixed rules to the agent's quality result. Gates run by `verify.sh` are recorded with their real output, and a gate that is not configured is recorded as `NOT CONFIGURED`, not as passed |
| The code is reviewed by the same context that wrote it | `/workflow-verify` judges in a clean context. It builds an acceptance matrix per scenario, and numbers its findings (`F1`, `F2`, …) so you can say "fix F3" |
| Every change goes through the full process | Size triage sends a small fix to `/workflow-quick-fix` and keeps the full flow for work that changes contracts, schemas or several layers |
| Each session re-reads the codebase and asks the same questions | The codebase is analyzed once (`codebase-analysis.md`). Interviews pre-fill what the sources already say and ask only about the gaps. `memory.md` keeps where each feature stopped |
| You find out about a blocked run by looking at every terminal | The factory stops at the gates (spec, plan, pull request). `wfactory inbox` and the dashboard list what waits for you, across projects |

## Further reading

Posts on why the harness and the process matter when you work with AI:

- [AI harness for software engineering teams](https://newsletter.agentengineering.co/p/ai-harness-for-software-engineering) (Agent Engineering): why code is no longer the scarce resource and how a harness protects human attention. This project follows its idea.
- [Harness engineering for coding agent users](https://martinfowler.com/articles/harness-engineering.html) (Martin Fowler): a mental model of guides and sensors that build trust in agent output.
- [The Anatomy of Harness Engineering](https://developers.googleblog.com/the-anatomy-of-harness-engineering-how-to-evaluate-iterate-and-guard-ai-coding-agents/) (Google Developers Blog): how to evaluate, iterate and guard coding agents.
- [Announcing the 2025 DORA report](https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report) (Google Cloud): the report on how AI adoption affects software delivery.
- [Early 2025 AI and experienced open-source developer productivity](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/) (METR): a randomized trial of how AI tools change the productivity of experienced developers.
