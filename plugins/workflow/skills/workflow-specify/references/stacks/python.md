# Python exploration checklist

Exploration checklist for `/workflow-specify` (Step 1) and `/workflow-plan` (Step 1, gaps only). For each point, record in `codebase-analysis.md` what the project does today, in one or two lines with an example location. Skip points that do not apply to the feature.

1. **Structure:** package layout, framework (FastAPI, Django, Flask), where routers/views, services, models, schemas and settings live.
2. **API layer:** request/response schemas (pydantic, serializers), validation, error handling.
3. **Data:** ORM (SQLAlchemy, Django ORM), repositories, migrations (Alembic, Django migrations).
4. **Async and background:** async patterns, task queues/schedulers.
5. **Security:** auth dependencies/middleware, permissions.
6. **Tooling and style:** `pyproject.toml`, uv/pip, ruff/black, type checking.
7. **Testing:** pytest setup, fixtures, factories, file naming.
8. **Impact map.**
