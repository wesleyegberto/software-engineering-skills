# Error Handling Patterns

## Parse to domain types at the boundary

```python
class OutputFormat(Enum):
    JSON = "json"
    CSV = "csv"

def parse_output_format(value: str) -> OutputFormat:
    try:
        return OutputFormat(value.lower())
    except ValueError:
        valid = ", ".join(f.value for f in OutputFormat)
        raise ValueError(f"Invalid format '{value}'. Valid options: {valid}") from None
```

Messages state what was received and what is valid. Report all invalid fields at once when validating a form-like input (Pydantic does this; hand-written checks should collect into a list and raise once).

## Pydantic model for structured input

```python
class CreateUserInput(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    name: str = Field(min_length=1, max_length=100)
    age: int = Field(ge=0, le=150)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        if "@" not in v:
            raise ValueError("Invalid email format")
        return v.lower()
```
Translate `ValidationError.errors()` into your API's 4xx body at the edge; do not let it surface as a 500.

## Exception hierarchy with context

```python
class ApiError(Exception):
    def __init__(self, message: str, status_code: int, response_body: str | None = None) -> None:
        self.status_code = status_code
        self.response_body = response_body
        super().__init__(message)

class RateLimitError(ApiError):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after
        super().__init__(f"Rate limit exceeded. Retry after {retry_after}s", 429)
```
One base per package/layer; subclasses carry structured fields callers can act on (retry_after, status_code). Map status codes in one function (`match response.status_code`), not at each call site.

## Chaining

```python
try:
    response = httpx.post(url, files={"file": f}); response.raise_for_status()
except httpx.HTTPStatusError as e:
    raise ServiceError(f"Upload failed: server returned {e.response.status_code}") from e
except httpx.RequestError as e:
    raise ServiceError("Upload failed: network error") from e
```
`from e` keeps the cause; `from None` hides it deliberately (e.g. when the original is noise like `KeyError` in a lookup).

## Batch with partial failures

```python
@dataclass
class BatchResult[T]:           # Python 3.12 syntax; use Generic[T] on older versions
    succeeded: dict[int, T]
    failed: dict[int, Exception]

    @property
    def all_succeeded(self) -> bool:
        return not self.failed

def process_batch(items: list[Item]) -> BatchResult[Processed]:
    succeeded, failed = {}, {}
    for idx, item in enumerate(items):
        try:
            succeeded[idx] = process_single_item(item)
        except Exception as e:
            failed[idx] = e
    return BatchResult(succeeded, failed)
```
Log the failed indices/ids once with the summary; return the result so the caller decides (retry, report, abort).

## Progress callback

```python
ProgressCallback = Callable[[int, int, str], None]   # current, total, status

def process_large_batch(items, on_progress: ProgressCallback | None = None) -> BatchResult:
    for idx, item in enumerate(items):
        if on_progress:
            on_progress(idx, len(items), f"Processing {item.id}")
        ...
```
Keeps the core logic free of UI/logging concerns.
