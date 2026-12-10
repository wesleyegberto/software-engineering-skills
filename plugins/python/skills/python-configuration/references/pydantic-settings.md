# pydantic-settings Patterns

## Central settings with fail-fast startup

```python
import sys
from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    db_host: str = "localhost"          # local default, overridden in deployed envs
    db_port: int = 5432
    db_name: str
    db_user: str
    db_password: str                    # no default for secrets
    redis_url: str = "redis://localhost:6379"
    enable_new_feature: bool = False

try:
    settings = Settings()
except ValidationError as e:
    print("CONFIGURATION ERROR")
    for err in e.errors():
        print(f"  - {err['loc'][0]}: {err['msg']}")
    sys.exit(1)
```

Field names map to env vars case-insensitively (`db_host` reads `DB_HOST`); `alias=` is only needed when the name differs. Use `env_prefix="MYAPP_"` to namespace.

## Lists and coercion

```python
class Settings(BaseSettings):
    allowed_hosts: list[str] = Field(default_factory=list)

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def split_hosts(cls, v):
        return [h.strip() for h in v.split(",") if h.strip()] if isinstance(v, str) else v
```
By default pydantic-settings parses complex types (list/dict) from env as JSON (`ALLOWED_HOSTS='["a","b"]'`); the validator above allows comma-separated values (annotate the field with `NoDecode` in recent versions to skip the JSON attempt).

## Environment switch

```python
class Environment(str, Enum):
    LOCAL = "local"; STAGING = "staging"; PRODUCTION = "production"

class Settings(BaseSettings):
    environment: Environment = Environment.LOCAL

    @computed_field
    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PRODUCTION
```
Branch on a few explicit flags; avoid `if environment == ...` scattered through code.

## Nested groups

```python
class DatabaseSettings(BaseModel):
    host: str = "localhost"
    port: int = 5432
    name: str
    password: str

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_nested_delimiter="__", env_file=".env")
    database: DatabaseSettings
    redis: RedisSettings
```
Env: `DATABASE__HOST=db.example.com`, `DATABASE__PASSWORD=...`.

## Secrets from mounted files

```python
model_config = SettingsConfigDict(secrets_dir="/run/secrets")   # reads /run/secrets/db_password
```
Env vars take precedence over `secrets_dir`, which takes precedence over defaults; `.env` sits between env and secrets in the default order. File name must match the field name.

## Cross-field validation

```python
@model_validator(mode="after")
def check_replica(self):
    if self.read_replica_host == self.db_host and self.read_replica_port == self.db_port:
        raise ValueError("Read replica cannot be the primary database")
    return self
```
Fail at boot for contradictory combinations, not at first use.

## Testing settings

Build instances explicitly (`Settings(db_password="x", _env_file=None)`) or use `monkeypatch.setenv`; never mutate the module-level singleton. For FastAPI, expose settings through a `@lru_cache` function used as a dependency so tests can override it.
