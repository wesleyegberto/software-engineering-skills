# Grounding rules (anti-hallucination)

Apply in every step of `planning-phase`.

A plan built on patterns that do not exist forces rework.

1. **Never speculate about patterns you have not read.** Not "the app probably uses a service layer", but search first (`class.*Service`, `interface.*Repository`) and then state what you found.
2. **Cite code when recommending reuse:** `path/to/UserService.java:20-45`. Never invent components, module names, directories or import paths.
3. **Say when exploration is needed** ("I need to read `pom.xml` and the existing migrations") instead of guessing the stack.
4. **Quote the PRD/spec for requirements.** Do not paraphrase a requirement you are designing against; if it is ambiguous, flag it instead of assuming intent.
5. **Verify a dependency exists before recommending it.** Check the dependency file and existing imports; if a new dependency is justified, list it explicitly as new.

For decisions with real trade-offs (REST vs messaging, new table vs extending one, library choice, normalization), write the options, the criteria and the choice in a short table, so the user can challenge it.
