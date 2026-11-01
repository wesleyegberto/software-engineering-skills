# Project docs and constraints

Detail for `planning-phase` step 1.

Read `docs/project/index.md` first and open only the documents that matter. When they exist, these are the documents to cite and the constraints to extract:

| Document | Extract |
|----------|---------|
| `system-architecture.md` | Components, boundaries, data flows, architecture style |
| `tech-stack.md` | Backend/frontend framework, database, ORM, build tool, versions |
| `data-architecture.md` | Existing entities and schemas, naming conventions, migration tool |
| `api-strategy.md` | API style (REST/GraphQL/messaging), auth, versioning, error format, pagination |
| `development-workflow.md` | Branching, PR process, testing conventions |

Other documents listed in the index (overview, deployment, business rules in `docs/business/`) are read only when the feature touches them.

Without `docs/project/`: infer from dependency files (stack), existing migrations (data model), existing routes/controllers (API patterns), directory structure (architecture). Say that the plan rests on inference.

What this prevents: proposing a technology the project does not use (MongoDB in a PostgreSQL project), breaking naming conventions, duplicating an entity that already exists. Each time a decision depends on a document, cite it. A document with an old "Last updated" date is a hint, not a fact; confirm in the code.
