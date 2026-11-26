# NLP service

A FastAPI service for extracting names, dates, times, party sizes, phone numbers and configured intents from text. It also evaluates business opening hours and contains an optional OSCAR question-answering path.

This reference describes the checked-in implementation. A successful service startup, dependency installation and provider calls are not verified in the documentation environment. Known implementation limits are documented beside the affected features.

## Start locally

Use Python 3.11, matching the Dockerfile, and an isolated environment. These are setup instructions, not a tested dependency lock:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r app/requirements.txt
```

The application requires `resources/settings.ini` relative to its working directory. From the repository root, check the local file before creating or changing it:

```bash
ls -l app/resources/settings.ini
```

If it is absent, copy `app/resources/settings_template-v0.9.ini` to that path. Existing checkouts may have a symlink to the tracked template: replace that symlink with a private regular file before adding credentials. Configure `API_KEY` and review all paths, language lists and data sources using the [configuration procedure](docs/runbook.md#configuration).

For a limited local smoke check, set `USE_CACHED_DATA=True` and `OSCAR_ENABLED=False`, with the bundled allowed-sector cache and name files available. This avoids training-data downloads during import, but does **not** load intent training data; it is unsuitable for validating intent or phone-response behavior. See the [cache limitations](docs/architecture.md#initialization-and-caches).

```bash
cd app
uvicorn main:app --reload --host 127.0.0.1 --port 7999
```

Run these checks in a second terminal after startup completes:

```bash
curl --fail-with-body http://127.0.0.1:7999/
```

Expected root response: `{"service":"on"}`. Interactive API documentation is at `/docs`, with the generated schema at `/openapi.json`, after the application imports successfully.

## First extraction

Set `NLP_API_KEY` in your shell to the API key configured for this service. This is a client-side example variable; the service reads `API_KEY` from its configuration/environment.

```bash
curl --fail-with-body -X POST http://127.0.0.1:7999/extract \
  -H "key: ${NLP_API_KEY}" -H 'Content-Type: application/json' \
  -d '{"text":"Mi chiamo Anna","language":"it","entity_types":["FIRST_NAME"],"timezone_str":"Europe/Rome","variables":{"TIMEZONE_STR":"Europe/Rome"}}'
```

Extraction responses contain `result`, explanatory `text` and a string `score` (`"1"` for any successful extraction, `"0"` for no success). Extracted fields are inside `result`; a score is not a probability. Exact output depends on data, language and request content.

## Documentation

- [API reference](docs/api.md): authentication, endpoints, fields, examples and failure behavior.
- [Architecture](docs/architecture.md): data flow, initialization, caches and external dependencies.
- [Operations runbook](docs/runbook.md): configuration, smoke checks, containers, troubleshooting and rollback.
- [Documentation index](docs/README.md): current context and work records.

## Development and contributions

Start with the [repository instructions](AGENTS.md). Keep source behavior and its API documentation aligned, use an isolated environment, and validate changes with the narrowest relevant checks.

The existing test module is `app/test_main.py`. With separately installed test dependencies, the invocation from the repository root is:

```bash
cd app
python -m pytest test_main.py
```

`pytest` and `httpx` are not declared in `app/requirements.txt`. The extraction tests use GET, omit required practical inputs and assert older response fields; they are not current acceptance coverage. Importing the test module imports the service and can initialize data or call providers according to configuration. Read the [validation procedure](docs/runbook.md#validation) before running it.

No dependency lock, contribution approval policy or deployment owner is defined by these docs. The requirements use open lower bounds for many packages, pin `openai==0.27.2`, and use Pydantic v1-style model configuration. Establish a compatible environment before treating a test or build failure as a regression.
