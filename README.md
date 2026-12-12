# TalentScope AI — Talent Market Scout Agent

**Know the Market. Hire Smarter.**  
An evidence-backed, human-in-the-loop (HITL) talent market intelligence agent built with **LangGraph**, **LangChain**, **FastAPI**, and **React + TypeScript**.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph%20%2B%20HITL-5546C7?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18%20%2B%20TypeScript-61DAFB?style=flat-square&logo=react&logoColor=111)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

---

## Table of Contents

- [Why This Exists](#why-this-exists)
- [Core Capabilities](#core-capabilities)
- [System Architecture](#system-architecture)
- [LangGraph StateGraph Workflow](#langgraph-stategraph-workflow)
- [Human-in-the-Loop Sequence](#human-in-the-loop-sequence)
- [Deterministic Analytics vs. LLM Reasoning](#deterministic-analytics-vs-llm-reasoning)
- [Quick Start (Under 3 Minutes)](#quick-start-under-3-minutes)
- [Environment Configuration](#environment-configuration)
- [API Endpoints](#api-endpoints)
- [Testing & Verification](#testing--verification)
- [Live Sample Runs](#live-sample-runs)
- [Deployment (Vercel + Render)](#deployment-vercel--render)
- [Known Limitations & Roadmap](#known-limitations--roadmap)
- [Project Documentation](#project-documentation)

---

## Why This Exists

Before launching any recruitment advertising campaign, Customer Success Managers (CSMs) and Talent Acquisition leads need fast, defensible answers to three client questions:

1. **Market Demand:** *How many open roles and competing employers exist in this location?*
2. **Compensation Benchmarks:** *What pay range should the job ad offer to stay competitive?*
3. **Skills Positioning:** *Which normalized skills should the job description lead with?*

Answering these manually across job boards takes hours per requisition and rarely leaves behind auditable evidence. **TalentScope AI** automates the entire research workflow inside an explicit **LangGraph `StateGraph`**—pausing for human input when a request is ambiguous, letting a recruiter approve or adjust the search plan before querying live job APIs, computing standardized metrics deterministically in Python, and exporting a traceable **Market Intelligence Brief** (`JSON`, `Markdown`, and interactive dashboard with source postings).

---

## Core Capabilities

| Capability | Implementation |
|---|---|
| **Explicit Orchestration** | 17-node LangGraph `StateGraph` backed by typed `MarketScoutState` (`TypedDict`) |
| **Genuine Human-in-the-Loop** | Two `interrupt()` gates (`clarify_with_user` & `approve_search_plan`) resumed on the same `thread_id` via `Command(resume=...)` and `MemorySaver` |
| **Cross-Run User Memory** | LangGraph `InMemoryStore` persists preferred currency, country, date window, and target posting count across runs |
| **Live Jobs API Tool Calling** | `@tool`-decorated **SerpApi Google Jobs** (`search_serpapi_google_jobs`) and **Adzuna** (`search_adzuna_jobs`) bound via `.bind_tools()`, plus Remotive public fallback |
| **Bounded Retry Loop** | Decision B (`evaluate_posting_volume` → `broaden_search`) strictly caps search broadening at **2 retries** before honestly disclosing thin samples |
| **>200 Postings Scaling** | Conditional fan-out with LangGraph's **`Send` API** splits large posting sets into parallel batches (`BATCH_SIZE=12`), merged without double-counting |
| **Deterministic Market Math** | Python computes deduplication, annualized single-currency salary percentiles (min, P25, median, P75), once-per-posting normalized skills, and `HIGH`/`MEDIUM`/`LOW` confidence tags |
| **Validated Briefs & UI** | Pydantic v2 `MarketBrief` output (`with_structured_output` + retry/fallback) served in a Joveo-inspired **TalentScope AI** React workspace |

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend: TalentScope AI (React + Vite + TypeScript)"]
        UI["7-Step Workspace & Dashboards"]
        Charts["Recharts Analytics & Evidence Table"]
    end

    subgraph Backend["Backend: FastAPI + AnalysisRunner"]
        API["REST Endpoints (/api/analysis/*)"]
        Runner["Thread-Safe Stream Runner"]
    end

    subgraph Agent["LangGraph Engine"]
        Graph["17-Node StateGraph"]
        Saver["MemorySaver (Thread Checkpoints)"]
        Store["InMemoryStore (User Preferences)"]
        Math["Deterministic Python Engine (Salary / Skills / Dedupe)"]
    end

    subgraph External["External APIs"]
        LLM["Gemini / OpenAI / Anthropic / Ollama"]
        Jobs["SerpApi Google Jobs / Adzuna / Remotive"]
    end

    UI <-->|Axios JSON| API
    Charts <-->|Paginated Evidence| API
    API <--> Runner
    Runner <--> Graph
    Graph <--> Saver
    Graph <--> Store
    Graph <--> Math
    Graph <-->|with_structured_output & bind_tools| LLM
    Graph <-->|LangChain @tool + Tenacity Retries| Jobs
```

---

## LangGraph StateGraph Workflow

Every routing decision and pause happens natively inside [`backend/app/agent/graph.py`](backend/app/agent/graph.py):

```mermaid
flowchart TD
    START(["START"]) --> intake["intake_request"]
    intake --> clarity["assess_request_clarity"]

    clarity -->|"Decision A: Request Clear"| plan["plan_job_search"]
    clarity -->|"Decision A: Ambiguous"| clarify["clarify_with_user (HITL interrupt)"]
    clarify -->|"Command(resume)"| validate_c["validate_clarification"]
    validate_c --> plan

    plan --> approve["approve_search_plan (HITL interrupt)"]
    approve -->|"Command(resume)"| fetch["fetch_job_postings (LLM bind_tools)"]

    fetch -->|"Fatal Error"| err["handle_errors"]
    fetch -->|"Success"| dedupe["deduplicate_postings"]

    dedupe --> evalVol["evaluate_posting_volume"]
    evalVol -->|"Decision B: Too Few & retries < 2"| broaden["broaden_search"]
    broaden --> fetch

    evalVol -->|"Decision B: Enough or retries == 2"| sendBatches["Send() Parallel Batches -> analyse_postings"]
    sendBatches --> merge["merge_batch_results"]
    merge --> metrics["calculate_market_metrics"]
    metrics --> brief["generate_market_brief (Pydantic)"]

    brief -->|"Fatal Error"| err
    brief -->|"Valid Output"| validateB["validate_market_brief"]
    validateB --> finalize["finalize_report"]
    finalize --> END_NODE(["END"])
    err --> END_NODE
```

---

## Human-in-the-Loop Sequence

How the frontend, FastAPI runner, `MemorySaver`, and LangGraph `interrupt()` coordinate across pauses without losing state:

```mermaid
sequenceDiagram
    actor User as Recruiter / CSM
    participant UI as TalentScope AI (React)
    participant API as FastAPI + AnalysisRunner
    participant LG as LangGraph StateGraph
    participant Mem as MemorySaver

    User->>UI: Submit "Find Engineer jobs in Texas"
    UI->>API: POST /api/analysis/start
    API->>LG: stream(initial_state, thread_id)
    LG->>Mem: Save checkpoint after clarity check
    LG-->>API: __interrupt__ (clarify_with_user: 3 questions)
    API-->>UI: status = "awaiting_clarification"

    User->>UI: Answer ("Software Engineer", "Austin, TX", "Mid-level")
    UI->>API: POST /api/analysis/{thread_id}/clarify
    API->>LG: stream(Command(resume={"answers": ...}), thread_id)
    Note over LG,Mem: Resumes exact same thread checkpoint
    LG-->>API: __interrupt__ (approve_search_plan)
    API-->>UI: status = "awaiting_plan_approval"

    User->>UI: Edit parameters & click Approve
    UI->>API: POST /api/analysis/{thread_id}/approve-plan
    API->>LG: Background stream(Command(resume=updates), thread_id)
    UI->>API: Poll GET /api/analysis/{thread_id}/status
    LG-->>API: Completed MarketBrief + Markdown
    API-->>UI: Render Intelligence Dashboard & Evidence Explorer
```

---

## Deterministic Analytics vs. LLM Reasoning

To eliminate hallucinated numbers, **TalentScope AI** strictly separates semantic work from arithmetic:

| Responsibility | Handled By | Module |
|---|---|---|
| Request parsing, ambiguity detection, title variants, batch skill extraction, narrative synthesis | **LLM** (`with_structured_output` + fallback model) | [`nodes.py`](backend/app/agent/nodes.py), [`prompts.py`](backend/app/agent/prompts.py) |
| Deduplication (`job_id`, canonical URL, and `(employer, title, location)` composite key) | **Python** | [`deduplication.py`](backend/app/analysis/deduplication.py) |
| Pay standardization (hourly `× 2,080`, daily `× 260`, monthly `× 12`, FX conversion, min/P25/median/P75) | **Python** | [`compensation.py`](backend/app/analysis/compensation.py) |
| Canonical skill normalization (`Postgres` → `PostgreSQL`, `React.js` → `React`) counted **once per posting** | **Python** | [`skills.py`](backend/app/analysis/skills.py) |
| Confidence tags (`HIGH >= 25`, `MEDIUM 8–24`, `LOW < 8`) & hiring outlook validation | **Python** | [`metrics.py`](backend/app/analysis/metrics.py) |

---

## Quick Start (Under 3 Minutes)

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** and **npm**
- A free jobs API key from **SerpApi** (`SERPAPI_API_KEY`, [serpapi.com](https://serpapi.com/)) or **Adzuna** (`ADZUNA_APP_ID` + `ADZUNA_APP_KEY`, [developer.adzuna.com](https://developer.adzuna.com/))
- An LLM key (**Gemini**, **OpenAI**, or **Anthropic**) — *optional: if omitted, deterministic fallback mode still runs cleanly*

### 1. Clone & Configure Environment
```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd "Market Scout Agent"
```

Copy the environment templates:
```powershell
# Windows PowerShell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```
```bash
# macOS / Linux
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Edit `backend/.env` and insert your keys (see [Environment Configuration](#environment-configuration)).

### 2. Start the Backend (Terminal 1)
```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```
> **Windows Tip:** Using `python -m pip` and `python -m uvicorn` (or `python run_server.py`) works even if `pip.exe` is restricted or `Scripts\` is not on your `PATH`.

Verify backend health at `http://localhost:8000/api/health` and Swagger docs at `http://localhost:8000/docs`.

### 3. Start the Frontend (Terminal 2)
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser.

---

## Environment Configuration

Key settings in [`backend/.env.example`](backend/.env.example):

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | Active LLM provider (`gemini`, `openai`, `anthropic`, `ollama`) |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Model name for structured output and tool binding |
| `GEMINI_API_KEY` | `""` | Google Gemini API key (or set `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`) |
| `JOBS_PROVIDER` | `auto` | `auto` picks `serpapi` if configured, else `adzuna`, else `remotive` |
| `SERPAPI_API_KEY` | `""` | SerpApi key for Google Jobs (`engine=google_jobs`) |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | `""` | Adzuna Developer API credentials |
| `ENABLE_PUBLIC_FALLBACK_API` | `true` | Enables Remotive public fallback when primary APIs are unconfigured |
| `MIN_POSTINGS_THRESHOLD` | `10` | Minimum relevant postings before triggering `broaden_search` |
| `MAX_SEARCH_RETRIES` | `2` | Hard upper limit on broadening retries (Decision B) |
| `BATCH_SIZE` | `12` | Postings per parallel `Send()` analysis batch |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed frontend origins |

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service health, configured LLM & jobs provider, aggregate metrics |
| `POST` | `/api/analysis/start` | Start a new LangGraph execution (`thread_id`) |
| `GET` | `/api/analysis/{thread_id}/status` | Current status, active node, logs, warnings, questions, or search plan |
| `POST` | `/api/analysis/{thread_id}/clarify` | Resume paused graph via `Command(resume={"answers": ...})` |
| `GET` | `/api/analysis/{thread_id}/search-plan` | Retrieve the generated search plan |
| `POST` | `/api/analysis/{thread_id}/approve-plan` | Approve/edit plan and launch parallel fetch & analysis |
| `GET` | `/api/analysis/{thread_id}/report` | Retrieve validated Pydantic `MarketBrief` JSON + Markdown |
| `GET` | `/api/analysis/{thread_id}/postings` | Filterable, paginated source job postings (`?search=&work_mode=&has_salary=`) |
| `GET` | `/api/analysis/{thread_id}/export/json` | Download `market_brief_<thread_id>.json` |
| `GET` | `/api/analysis/{thread_id}/export/markdown` | Download `market_brief_<thread_id>.md` |
| `GET` / `PUT` | `/api/preferences` | Read and update LangGraph `InMemoryStore` user defaults |
| `GET` | `/api/history` | List session runs and statuses |

---

## Testing & Verification

### Backend Unit & Integration Tests (`pytest`)
Tests cover deduplication, hourly/monthly/annual pay normalization, once-per-posting skill counting, Adzuna & SerpApi tool retries/errors, clear vs. ambiguous HITL `interrupt()` + `Command(resume=...)`, strict 2-retry cap, 225-posting parallel `Send()` batching, malformed LLM fallback, and FastAPI endpoints:
```powershell
cd backend
python -m pytest -v
```
*Observed result:* **17 passed** (`backend/tests/`).

### Frontend Type-Check, Production Build & Tests (`Vitest`)
```powershell
cd frontend
npm run build
npm test
```
*Observed result:* TypeScript + Vite build succeeded (`dist/`), **2 passed** (`frontend/src/test/App.test.tsx`).

---

## Live Sample Runs

Two end-to-end sample bundles generated through the compiled LangGraph workflow using live `serpapi_google_jobs` data are saved in [`samples/`](samples):

| Sample | Request | HITL Path | Live Result Summary | Files |
|---|---|---|---|---|
| **Sample A (Clear)** | *"Find Data Analyst jobs in Bangalore."* | Skips clarification pause | **78 relevant postings** (22 dups removed) across **72 employers** · Median **1,100,000 INR/yr** · Top skills: `SQL` (60.3%), `Python` (46.2%), `Power BI` (41.0%) | [`market_brief.md`](samples/clear_request/market_brief.md), [`market_brief.json`](samples/clear_request/market_brief.json), [`run_notes.md`](samples/clear_request/run_notes.md) |
| **Sample B (Ambiguous)** | *"Find Engineer jobs in Texas."* | Paused at `clarify_with_user` → resumed as `Software Engineer` in `Austin, TX` | **71 relevant postings** (29 dups removed) across **63 employers** · Median **$150,000 USD/yr** · Top skills: `Java` (35.2%), `AWS` (32.4%), `SQL` (26.8%) | [`market_brief.md`](samples/ambiguous_request/market_brief.md), [`market_brief.json`](samples/ambiguous_request/market_brief.json), [`run_notes.md`](samples/ambiguous_request/run_notes.md) |

Regenerate samples anytime with your configured keys:
```powershell
cd backend
python scripts/generate_samples.py
```

---

## Deployment (Vercel + Render)

> **Architecture Note:** Deploy the **Frontend** on **Vercel** and the **Backend** on a persistent single-process service like **Render** so `MemorySaver` checkpoints and background threads survive across HITL pause/resume HTTP requests.

1. **Backend on Render ([`render.yaml`](render.yaml)):**
   - Root Directory: `backend` | Build: `pip install -r requirements.txt` | Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` | Health Check: `/api/health`
   - Set env vars: `LLM_PROVIDER`, `LLM_MODEL`, `GEMINI_API_KEY`, `JOBS_PROVIDER=auto`, `SERPAPI_API_KEY` (or Adzuna keys), `BATCH_SIZE=12`
2. **Frontend on Vercel ([`frontend/vercel.json`](frontend/vercel.json)):**
   - Root Directory: `frontend` | Framework: `Vite` | Build: `npm run build` | Output: `dist`
   - Set env var: `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`
3. **Connect CORS:**
   - Update `CORS_ORIGINS=https://<your-vercel-app>.vercel.app` in Render and redeploy.

---

## Known Limitations & Roadmap

- **In-Memory Checkpointer:** `MemorySaver` and `InMemoryStore` keep active threads and preferences in process RAM; restarting the backend clears active sessions. *Next:* swap in `PostgresSaver` / `PostgresStore`.
- **Static FX Reference Table:** Cross-currency salary conversions use documented baseline rates in [`compensation.py`](backend/app/analysis/compensation.py) rather than live spot FX. *Next:* integrate cached live FX rates.
- **Future Enhancements:** Semantic embedding deduplication for reworded staffing-agency reposts, side-by-side role/location comparison, and scheduled recurring market refreshes.

---

## Project Documentation

- [Technical Write-Up (1-Page)](docs/technical_writeup.md)
- [Architecture Deep-Dive](docs/architecture.md)
- [Demo Walkthrough Script (2–3 Min)](docs/demo_script.md)
- [MIT License](LICENSE)
