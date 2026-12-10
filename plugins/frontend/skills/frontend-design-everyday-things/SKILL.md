---
name: frontend-design-everyday-things
description: 'Apply foundational design principles: affordances, signifiers, constraints, feedback, and conceptual models. Use when the user mentions "why is this confusing", "affordance", "error prevention", "discoverability", "human-centered design", or "fault tolerance". Covers the gulfs of execution and evaluation. For usability scoring, see frontend-ux-heuristics.'
license: MIT
metadata:
  author: wondelai
  version: "2.0.0"
  scope: design
---

# Design of Everyday Things

Norman's model for explaining why an interface is confusing and where to intervene. Use it when the question is "why do users fail here?" (diagnosis). For a scored usability review use `frontend-ux-heuristics`; for visual polish use `frontend-refactoring-ui`. When asked to rate, give 0-10 on discoverability, understandability and error tolerance plus the fixes needed to reach 10.

Core stance: there is no "user error", only design that invited it. Good design lets users figure out what to do (discoverability) and what happened (understanding).

## Diagnose with the two gulfs and seven stages

```
Goal -> Plan -> Specify -> Perform     (Gulf of Execution: "How do I do it?")
Perceive -> Interpret -> Compare       (Gulf of Evaluation: "What happened? Is it what I wanted?")
```

Walk a task stage by stage and find where the user stalls:

| Stage | If it fails | Tools |
|-------|-------------|-------|
| Plan/Specify | User does not know what is possible or how | Signifiers, mappings, constraints, conceptual model |
| Perform | Control hard to operate | Affordances (target size, gestures) |
| Perceive/Interpret/Compare | No sign it worked, or unclear meaning | Feedback, visible system state |

## The principles, as decisions

- **Affordance vs signifier**: affordance is what is possible; signifier is the visible cue that tells users. In UI the signifier is what you design (button styling, underline, handles, chevrons, cursor/hover, labels). Beware false affordances (decorative element that looks clickable) and hidden ones (right-click, swipe, long-press: add a visible cue or alternative).
- **Mapping**: control layout should match the thing controlled (edit next to content, sliders up = more, form order matches the mental order, toggle position matches the state). Poor mapping shows up as "which switch is which".
- **Constraints**: prevent invalid actions instead of reporting them: pickers over free text, disabled/hidden irrelevant options (with the reason visible), forced sequence only when real, progressive disclosure, undo.
- **Feedback**: respond to every action within about 0.1s; show progress for long operations; confirm results (saved, sent); show the error + the fix. Silent success/failure leaves users re-clicking.
- **Conceptual model**: users build a model from the system image. Keep the design model and user model aligned with consistent terms, metaphors and the same action giving the same result everywhere; inconsistency breaks the model.
- **Discoverability**: all possible actions and current state should be findable without a manual.

## Human error

| Type | Cause | Design response |
|------|-------|-----------------|
| Action slip | Wrong target (Delete vs Edit) | Separate and space destructive actions, undo |
| Memory lapse | Forgot a step | Reminders, checklists, visible progress (e.g. missing attachment warning) |
| Mode error | Right action in wrong mode | Show the current mode clearly, avoid modes |
| Capture error | Habit overrides intent | Interrupt at decision points |
| Rule/knowledge-based mistake | Wrong rule or wrong model | Better model, context, confirmation with consequences |

Prevent: constraints, sensible defaults, forgiving input (accept variations), undo over confirmation dialogs. Recover: error messages say what happened, how to fix, do not blame, preserve the user's work, offer an alternative path; allow partial save and reset to known good state.

## Human-centered process

Observe real users in context (what they do and work around, not what they say they want) -> ideate widely -> prototype cheaply -> test with real users (about 5 reveal most problems) -> iterate. Watch for feature creep: constrain and disclose progressively.

## Quick diagnostic

| Question | If no |
|----------|-------|
| Can users tell what to do? | Add signifiers, fix affordances |
| Do they understand what happened? | Add feedback and visible state |
| Can they recover from errors? | Undo, clear messages, keep work |
| Does control layout match the effect? | Remap controls |
| Are impossible/irrelevant options removed? | Add constraints |

## Reference guide

Load the one matching the problem: `references/two-gulfs.md` (gulf analysis exercises), `references/seven-stages.md` (stage-by-stage analysis), `references/affordances.md`, `references/signifiers.md`, `references/mappings.md`, `references/constraints.md`, `references/feedback.md` (timing, modality), `references/conceptual-models.md`, `references/human-error.md` (prevention/recovery patterns), `references/case-studies.md` (doors, thermostats, digital products).
