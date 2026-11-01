# Common mistakes

Quick check for the whole plan.

| Mistake | Symptom | Fix |
|---------|---------|----- |
| No reuse search | "Create `UserValidator`" when it already exists | Search first; plan "extend `UserValidator`" with its path |
| Ignoring project docs | "Use MongoDB" in a PostgreSQL + Prisma project | Read the stack document and cite it |
| Vague architecture | "A backend and a frontend" | Name entities, services, routes, pages |
| No data model | Entities appear during implementation | ERD + migration plan |
| Incomplete contracts | "POST /users - create user" | Schemas, validation, status codes |
| Vague or inflated testing | "Write tests" / 18 unit tests for trivial code | Behaviors and levels |
| No estimate | Scope creep unnoticed | Estimate the task count (step 7) |
| Ungrounded claims | Paths and patterns that do not exist | Apply the grounding rules |
