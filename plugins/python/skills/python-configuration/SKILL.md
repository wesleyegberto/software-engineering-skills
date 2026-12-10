---
name: python-configuration
description: Python configuration via environment variables and typed pydantic-settings — fail-fast startup validation, local defaults vs required secrets, nested settings, environment switches, secrets from mounted files, .env handling, testing settings. Use when externalizing hard-coded values, setting up or refactoring a Settings class, handling secrets, adding per-environment behavior, or reviewing how a service reads config.
metadata:
  scope: implementation
  version: "2.0.0"
---

# Python Configuration Management

All environment-specific values come from the environment, are parsed once into a typed object at startup, and a missing required value crashes the process immediately with a readable message. Full templates are in `references/pydantic-settings.md`.

## References

| Load | When |
|------|------|
| `references/pydantic-settings.md` | Writing or changing a `Settings` class: fail-fast block, list parsing, environment enum, nested groups, `secrets_dir`, cross-field validation, test overrides |

## Decisions

| Question | Rule |
|----------|------|
| Where is config read? | One `Settings` module. No `os.getenv`/`os.environ` elsewhere. |
| Default or required? | Default only for values safe locally (`localhost`, port, log level, flags off). Secrets and anything production-specific have no default. |
| Env var naming | Namespaced (`DB_HOST`, `REDIS_URL`, `AUTH_TOKEN_TTL_SECONDS`), or `env_prefix`; nested models use `__`. |
| Per-environment behavior | A few explicit settings/flags (`log_level`, `enable_x`); an `ENVIRONMENT` enum only for genuine mode switches. No per-env config files in code. |
| Secrets | Env var injected by the platform, or `secrets_dir` for mounted files; never in the repo, image, or logs. Use `SecretStr` so they do not print. |
| Feature flags | Booleans in settings for static flags; a flag service if they must change at runtime. |
| Module-level singleton or injected? | Singleton is fine for apps; expose via a cached accessor/dependency so tests can override. Libraries must not read env themselves; accept config as arguments. |

## Conventions

- Settings object is immutable after load (`frozen=True` in `model_config` if nothing mutates it).
- `.env` is for local development only; commit `.env.example` with placeholders, gitignore `.env`.
- Document each variable (name, type, default, required) in the README or `.env.example`.
- Validate contradictory combinations in a `model_validator` so they fail at boot.
- Convert strings to enums, URLs (`AnyUrl`, `PostgresDsn`), durations and paths in the model, not at use sites.

## Gotchas

- Precedence in pydantic-settings: init arguments, env vars, `.env`, `secrets_dir`, defaults. A stale exported shell variable silently beats `.env`.
- List/dict env values are parsed as JSON by default; comma-separated needs a `mode="before"` validator (see reference).
- `bool` accepts `true/1/yes/on`; an empty string is a validation error, not `False`.
- Instantiating `Settings()` at import time makes any test importing the module require env vars; set them in `conftest.py` or construct lazily.
- Do not log the settings object; redact or use `SecretStr`.
- Changing env after process start has no effect; settings are read once.

## Checklist

- [ ] No hard-coded hosts, credentials, keys, or environment-specific values
- [ ] One typed `Settings`, imported (or injected) everywhere
- [ ] Missing required config stops startup with a clear message listing the fields
- [ ] Secrets have no defaults and are `SecretStr`; `.env` is gitignored
- [ ] Variables documented (`.env.example` or README)
- [ ] Tests override settings without touching the real environment
