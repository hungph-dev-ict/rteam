# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**Branch `feature/hirec-only`:** the app is only the Hirec Form Filler (interview notes → Hirec feedback form), with an English UI; the generated Hirec feedback is Vietnamese. The rest of the recruiting platform (CV extraction, questions, evaluation, employees, schema and form-structure settings, `vi`/`ja`) is parked for phase 6: commented between `>>> PHASE 6` / `<<< PHASE 6` markers in `app/main.py`, and in `frontend/src/phase6/App.full.jsx`. `agents/`, `harness/` and `knowledge/` are untouched but unreachable. FastAPI backend, React/Vite frontend, Node/Playwright scripts.

## Commands

Run Python from the repo root: `knowledge/` paths are relative to the working directory.

```bash
# Setup (run.sh and clean.sh expect .venv; copy .env.example to .env for real LLM providers)
python3 -m venv .venv && source .venv/bin/activate
./build.sh                      # pip deps + files/ npm deps + Chromium for Playwright
(cd frontend && npm install)    # not covered by build.sh

./run.sh      # backend :8000 (--reload) and Vite :5173 (proxies /api to :8000)
./stop.sh     # kill -9 whatever holds those ports
./clean.sh    # wipe DB rows, evaluations.csv and uploaded resumes

(cd frontend && npm run build)
```

`npm run lint` in `frontend/` calls `oxlint`, which is not among the package's dependencies.

### Tests

There is no test framework; each test is a standalone script that runs all its phases (no single-case selection). Both write to the real `data/app.sqlite`. Both exercise parked endpoints, so on this branch `test_position_schemas.py` and the last phase of `test_harness.py` fail.

```bash
python scripts/test_harness.py            # workflow end to end with the mock provider, in-process
python scripts/test_position_schemas.py   # position/schema APIs; needs the backend running on :8000
```

## Architecture

### Parked workflow (phase 6)

`app/graph.py` is still imported for `db` and `_provider_kwargs`. Its LangGraph workflow (`read_file → resolve_schema → extract_profile → save_candidate`) has no checkpointer: `execute_plan` returns early to pause for the user, and `/api/run` (commented out) rebuilds `GraphState` from the SQLite `runs` row.

### LLM providers

Providers in `models/` register with `@register_provider` and must also be imported in `models/__init__.py`. `get_llm_provider` **silently falls back to `mock`** for unknown names. Constructor arguments come from `_provider_kwargs` in `app/graph.py`. The code default for `DEFAULT_PROVIDER` is `mock`; `.env.example` sets `google`.

`MockProvider` picks its canned response by matching substrings in the system prompt and prompt, so rewording an agent prompt can change which mock branch answers. `/api/automation/hirec-generate` does not get a meaningful payload from it (its prompt matches the interview-question branch).

### Hirec automation

`app/main.py` spawns `node` scripts in `files/`, passing JSON config on stdin and reading one JSON result from stdout:

- `parse_form_url.js` scrapes a live form's structure (its endpoint is parked).
- `hirec_runner.js` fills the form. All logging goes to stderr; lines prefixed `[PROGRESS]` are JSON events that `/api/automation/hirec-fill-stream` relays to the UI as SSE. Each run has its own server thread (180s watchdog), so it finishes and is recorded even if the client disconnects. `success` means every task filled and Hirec accepted the draft save; keep it strict.

`data/automation/form_structure_{ba,pm,se}.json` describes each form. Element tag and ID suffix decide the field type (`DIV` ending `_choose` = rating with a reason, `TEXTAREA` not ending `_Reason` = free text), and this interpretation is repeated in `hirec-generate`, `validate-json` and `frontend/src/payload.js` (the runner only looks fields up by ID). Hirec requires reasons and free text of at least 20 characters. Run history is a JSON file (`data/automation/run_history.json`, last 50), not SQLite.

The Express service in `files/` (`src/server.js`, `Dockerfile`, `files/README.md`) is a separate standalone microservice that the FastAPI app does not use. Its payload and cookie format in that README do not describe `hirec_runner.js`.

### Frontend

`App.jsx` holds the three-step flow (input, review, result); the review editor is built from the form structure, not from the keys the LLM returns. Styles are in `hirec.css`; `App.css` and `index.css` belong to the parked UI. `VITE_API_URL` overrides the default same-origin `/api`.
