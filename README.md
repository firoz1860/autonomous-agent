# Autonomous Document Agent

A single-agent system that takes a natural-language request, **plans its own
work**, executes each step, and returns a polished Microsoft Word (`.docx`)
document. Built with FastAPI. Runs with a free LLM (Groq / Ollama) or fully
offline via a deterministic fallback.

```
POST /agent  {"request": "..."}  ->  plan + TODO list + downloadable .docx
```

## Quick start

```bash
./run.sh                 # creates venv, installs deps, serves on :8000
# in another terminal:
./demo.sh                # runs both required test cases, saves two .docx files
```

To use a real model, copy `.env.example` to `.env` and set `GROQ_API_KEY`
(free tier). With no key the agent automatically uses the deterministic
planner, so the service always works.

## Architecture

```
request ─► Agent.handle
             │
             ├─ Planner      classify document type + build TODO list of sections
             │                 ├─ LLM planner (JSON-mode)         ─┐ retry + fallback
             │                 └─ deterministic keyword templates  ┘
             │
             ├─ Executor     draft each section, self-check, recover weak ones
             │
             └─ document      render cover + assumptions + TOC + sections -> .docx
```

| Layer | File | Responsibility |
|-------|------|----------------|
| API | `app/main.py` | `/agent`, `/health`, document download, path-traversal guard |
| Orchestrator | `app/agent.py` | plan → execute → reflect → render |
| Planning | `app/planner.py` | LLM + deterministic multi-step planning |
| Execution | `app/executor.py` | per-section drafting + self-check recovery |
| LLM client | `app/llm.py` | retry, backoff, JSON extraction, fallback signal |
| Rendering | `app/document.py` | `python-docx` styled output |
| Contract | `app/schemas.py` | Pydantic request/response + validation |

## The one engineering improvement: Retry & fallback logic

**What:** every LLM call in `app/llm.py` retries transient failures (429/5xx,
timeouts, network errors) with exponential backoff. When all retries are
exhausted it raises `LLMUnavailable`, which the planner and executor catch to
switch to a deterministic path — keyword-based document templates and a
structured mock writer.

**Why:** an autonomous agent that hard-fails whenever the model is rate-limited,
slow, or unconfigured is not production-usable. Free LLM tiers rate-limit
aggressively, so this is the failure mode that actually happens.

**How it improves the agent:** the `/agent` endpoint has a **100% success
contract** — it always returns a valid plan and a valid `.docx`, degrading
gracefully in quality rather than erroring. The same design also makes the whole
project runnable and testable offline with zero credentials.

Request validation & guardrails (`app/schemas.py`) and a reflection/self-check
pass (`app/executor.py`) are included as secondary hardening.

## Test cases

- **Standard:** *"Create a business proposal to sell our analytics platform to a
  mid-size retail chain"* → Business Proposal, 6 sections.
- **Complex / ambiguous:** *"we need to get the team aligned on the thing for
  next quarter, budget is tight but leadership wants everything, just make it
  work"* → the agent chooses a Project Plan, records its assumptions, and
  produces a complete document despite the missing/conflicting detail.

## Tests

```bash
./.venv/bin/pytest -q      # 7 tests, run fully offline (fallback path)
```
