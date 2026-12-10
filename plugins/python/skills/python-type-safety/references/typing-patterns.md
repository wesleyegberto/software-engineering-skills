# Typing patterns

## Narrowing

```python
user = find_user(user_id)
if user is None:
    raise UserNotFoundError(user_id)
user.name                      # narrowed to User

valid = [i for i in items if i is not None]   # list[Item]
```

Custom guard:

```python
from typing import TypeGuard, TypeIs   # TypeIs: 3.13 / typing_extensions

def is_str_list(v: list[object]) -> TypeIs[list[str]]: ...
```

Exhaustiveness:

```python
from typing import assert_never
match status:
    case Status.OK: ...
    case Status.FAILED: ...
    case _: assert_never(status)
```

## Generic Result container

```python
class Result[T, E: Exception]:           # 3.12; older: Generic[T, E] with TypeVars
    def __init__(self, value: T | None = None, error: E | None = None) -> None:
        if (value is None) == (error is None):
            raise ValueError("exactly one of value or error")
        self._value, self._error = value, error

    def unwrap(self) -> T:
        if self._error is not None:
            raise self._error
        return self._value  # type: ignore[return-value]
```

Prefer two constructors (`Result.ok(v)`, `Result.err(e)`) or a union of two dataclasses (`Ok[T] | Err[E]`) so `None` is a valid value and narrowing works without ignores.

## Generic repository

```python
class Repository[T, ID](ABC):
    @abstractmethod
    async def get(self, id: ID) -> T | None: ...
    @abstractmethod
    async def save(self, entity: T) -> T: ...

class UserRepository(Repository[User, str]): ...
```

## Bounded TypeVar

```python
ModelT = TypeVar("ModelT", bound=BaseModel)

def validate(model_cls: type[ModelT], data: dict) -> ModelT:
    return model_cls.model_validate(data)
```

Use `bound=` for "any subtype of X" (return type preserved); constrained TypeVars (`TypeVar("T", int, str)`) only when behavior truly differs per type.

## Protocols

```python
class Closeable(Protocol):
    def close(self) -> None: ...

class HasId(Protocol):
    @property
    def id(self) -> str: ...           # read-only property: accepts attrs and properties

class Comparable(Protocol):
    def __lt__(self, other: Any) -> bool: ...
```

`@runtime_checkable` only when you really need `isinstance`. Keep Protocols small (one capability). Define them where they are consumed, not where implemented.

Callable with keyword args:

```python
class OnProgress(Protocol):
    def __call__(self, current: int, total: int, *, message: str = "") -> None: ...
```

Simple callbacks: `Callable[[int, int], None]`, `Callable[[Request], Awaitable[Response]]` (from `collections.abc`).

## Overloads

```python
@overload
def load(path: str, *, as_text: Literal[True]) -> str: ...
@overload
def load(path: str, *, as_text: Literal[False] = ...) -> bytes: ...
def load(path: str, *, as_text: bool = False) -> str | bytes: ...
```

## Aliases

```python
type UserId = str                          # 3.12+
type Handler[T] = Callable[[Request], T]

UserId: TypeAlias = str                    # 3.9-3.11
UserId = NewType("UserId", str)            # distinct type, prevents mixing with OrderId
```

## TypedDict and kwargs

```python
class Options(TypedDict, total=False):
    timeout: float
    retries: int

def call(**kwargs: Unpack[Options]) -> None: ...
```

Use `NotRequired[...]` / `Required[...]` for per-key optionality.
