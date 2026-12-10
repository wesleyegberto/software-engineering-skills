# Fixtures, mocking and monkeypatch

## Fixtures

```python
@pytest.fixture
def db() -> Generator[Database, None, None]:
    database = Database("sqlite:///:memory:")
    database.connect()
    yield database          # teardown runs even if the test fails
    database.disconnect()

@pytest.fixture(scope="session")   # expensive, read-only resources only
def app_config(): ...

@pytest.fixture(autouse=True)      # use sparingly: hidden coupling
def reset_state(): ...

@pytest.fixture(params=["sqlite", "postgresql"])   # test runs once per param
def db_backend(request):
    return request.param
```

- Put shared fixtures in `conftest.py` at the lowest directory that needs them.
- Prefer function scope; widen the scope only for expensive, immutable resources. A wider-scope fixture cannot depend on a narrower one.
- Factory fixtures (`def make_user(**overrides): ...`) beat many near-identical fixtures.

## Mocking with unittest.mock

```python
def test_get_user_not_found():
    response = Mock()
    response.raise_for_status.side_effect = requests.HTTPError("404")
    with patch("app.client.requests.get", return_value=response) as get:
        with pytest.raises(requests.HTTPError):
            client.get_user(999)
    get.assert_called_once_with("https://api.example.com/users/999")
```

- **Patch where the name is looked up**, not where it is defined (with `import requests`, `app.client.requests.get` and `requests.get` patch the same object; the real trap is `from requests import get`, which needs `app.client.get`; likewise `app.client.get_user` when the module does `from x import get_user`).
- Use `create_autospec(Cls, instance=True)` or `patch(..., autospec=True)` so the mock rejects calls with the wrong signature.
- `side_effect=[a, b, exc]` for sequences; `call_args.kwargs[...]` to inspect arguments.
- Mock boundaries you do not own (HTTP, clock, queue); use fakes for your own collaborators (in-memory repository).

## monkeypatch

```python
def test_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/test")
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(config, "api_key", "test-key")
    monkeypatch.setattr("app.module.time.sleep", lambda _: None)
```

Undone automatically after the test. Use `monkeypatch.chdir(tmp_path)` for cwd-dependent code.

## Temporary files

Use `tmp_path` (pathlib) / `tmp_path_factory` (session scope); never write to the repo tree.

## Exceptions

```python
with pytest.raises(ValueError, match="must be positive") as exc_info:
    f(-1)
assert exc_info.value.field == "amount"
```

Always assert the message or attributes, not just the type.
