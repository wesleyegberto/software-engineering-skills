# Structure Patterns — Reference

Code for the decisions in `SKILL.md`. Load the section you need.

## 1. Layered split (handler → service → repository)

Each layer depends only on the layer below it. Handlers parse/format HTTP, services hold business rules and raise domain errors, repositories do I/O.

```python
class UserRepository:
    async def get_by_id(self, user_id: str) -> User | None:
        row = await self._db.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
        return User(**row) if row else None

class UserService:
    def __init__(self, repo: UserRepository) -> None:
        self._repo = repo

    async def get_user(self, user_id: str) -> User:
        user = await self._repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError(user_id)   # domain error, not HTTP 404
        return user

@app.get("/users/{user_id}")
async def get_user(user_id: str) -> UserResponse:
    return UserResponse.from_user(await user_service.get_user(user_id))
```

Pull I/O out of business rules so the rule is a pure function:

```python
# Not: calculate_discount(user_id) running two SQL queries inside
def calculate_discount(user: User, order_history: list[Order]) -> float:
    return 0.15 if len(order_history) > 10 else 0.0
```

Never return ORM models from handlers; map to a response schema (`UserResponse.model_validate(user)` with `model_config = ConfigDict(from_attributes=True)`; Pydantic v2).

## 2. Composition and constructor injection with Protocols

Depend on small `Protocol`s, inject through `__init__`, build the real graph in one composition root, use fakes in tests.

```python
from typing import Protocol

class Cache(Protocol):
    async def get(self, key: str) -> str | None: ...
    async def set(self, key: str, value: str, ttl: int) -> None: ...

class UserService:
    def __init__(self, repository: UserRepository, cache: Cache, logger: Logger) -> None:
        self._repo, self._cache, self._logger = repository, cache, logger

# composition root (production)
service = UserService(PostgresUserRepository(db), RedisCache(redis), StructlogLogger())
# test
service = UserService(InMemoryUserRepository(), FakeCache(), NullLogger())
```

Optional collaborators (`sms_sender: SmsSender | None = None`) are fine for channel-style composition; do not subclass a service just to swap one dependency.

## 3. Registry instead of a factory class

```python
FORMATTERS: dict[str, type[Formatter]] = {"json": JsonFormatter, "csv": CsvFormatter}

def get_formatter(name: str) -> Formatter:
    if name not in FORMATTERS:
        raise ValueError(f"Unknown format: {name}")
    return FORMATTERS[name]()
```

Reach for a registration decorator/plugin mechanism only when third parties must add entries without editing this module.

## 4. Splitting a long function

Extract when it mixes distinct concerns, nests 3+ levels, or you cannot name it without "and". The top-level function should read as the workflow:

```python
def process_order(order: Order) -> Result:
    validate_order(order)
    reserve_inventory(order)
    payment = charge_payment(order)
    send_confirmation(order, payment)
    return Result(success=True, order_id=order.id)
```

Line counts (20-50) are a smell threshold, not a rule.

## 5. Rule of three, worked

`process_orders` and `process_returns` both loop validate → process → collect. Do not extract yet: validation, processing and errors differ. Revisit at the third case, and only if the three share the same *reason to change*. A wrong abstraction costs more than duplication.
