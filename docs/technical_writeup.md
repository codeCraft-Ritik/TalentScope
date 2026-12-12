# Talent Market Scout Agent — Technical Write-Up

## 1. Architecture: Graph, Typed State, and Routing

The agent is built as an explicit **LangGraph `StateGraph`** (`backend/app/agent/graph.py`) backed by a `TypedDict` schema (`MarketScoutState` in `backend/app/agent/state.py`). Separating orchestration into discrete nodes keeps each responsibility testable and easy to trace in an interview:

- **Intake & Clarity (`intake_request` → `assess_request_clarity`)**: Parses natural-language or structured fields, reads default preferences (currency, country, date range) from a LangGraph `InMemoryStore`, and evaluates whether both the role discipline and geographic scope are actionable.
- **Decision A (`route_after_clarity`)**: Routes clear requests directly to `plan_job_search`, while ambiguous requests (e.g., *"Engineer in Texas"*) pause at `clarify_with_user` and resolve through `validate_clarification`.
- **Search Planning & Fetch (`plan_job_search` → `approve_search_plan` → `fetch_job_postings` → `deduplicate_postings` → `evaluate_posting_volume`)**: Generates editable title variants and parameters, waits for human approval, invokes the Adzuna Jobs API exposed as a LangChain `@tool` (`search_adzuna_jobs`) bound to the model via `bind_tools`, deduplicates by ID, canonical URL, and `(employer, title, location)` composite key, and checks posting volume.
- **Decision B (`route_after_volume_check`)**: If relevant postings fall below `MIN_POSTINGS_THRESHOLD`, `broaden_search` widens the date window and geography at most **twice** (`max_retries = 2`). Once sufficient postings exist—or retries are exhausted—the router fans out batches of ≤50 postings in parallel using LangGraph's **`Send` API** (`analyse_postings`), preventing context-window overflow on runs exceeding 200 postings.
- **Deterministic Aggregation & Structured Brief (`merge_batch_results` → `calculate_market_metrics` → `generate_market_brief` → `validate_market_brief` → `finalize_report`)**: Rather than letting the LLM invent statistics, Python deterministically computes employer counts, recency buckets, annualized single-currency salary percentiles (min, P25, median, P75), once-per-posting normalized skill frequencies, and `HIGH`/`MEDIUM`/`LOW` confidence tags. The LLM receives these verified metrics via `with_structured_output(LLMBriefNarrative)` (with retry and fallback model support) to produce narrative insights, recommendations, and an outlook (`Favourable`, `Competitive`, or `Hard to fill`), rendered to `market_brief.json` and `market_brief.md`.

## 2. Human-in-the-Loop Design

The workflow uses LangGraph's native **`interrupt()`** paired with a **`MemorySaver`** checkpointer and stable `thread_id` per session:

1. **Clarification Pause (`clarify_with_user`)**: When Decision A detects ambiguity, the node calls `interrupt({"type": "clarification", "questions": ...})`. Graph state is checkpointed in `MemorySaver` and execution suspends. The FastAPI endpoint returns the exact 1–3 questions to the React UI. When the user submits answers, `POST /api/analysis/{thread_id}/clarify` resumes the exact same checkpoint via `Command(resume={"answers": ...})`.
2. **Search Plan Approval (`approve_search_plan`)**: Before calling external job APIs, the graph calls `interrupt({"type": "plan_approval", "search_plan": ...})`, allowing a CSM to adjust job title variants, location, date range, or target posting count before resuming with `Command(resume=...)`.

## 3. Failure Modes & Honest Trade-offs

- **Low Salary Disclosure & Mixed Pay Periods**: Many job ads omit pay or mix hourly, monthly, and annual figures. Our heuristic treats low values (<250) or `/hr` descriptions as hourly (`× 2,080`) and excludes `salary_is_predicted="1"` estimates from main medians, though ambiguous employer phrasing can still cause occasional misclassifications.
- **Static FX Conversion Table**: Multi-currency normalization uses documented static reference rates rather than a live FX API; any conversion is explicitly flagged in `run_notes.assumptions`.
- **Adzuna Rate Limits & Regional Coverage**: Free-tier Adzuna accounts throttle concurrent requests and vary in depth outside major metros. We mitigate this with Tenacity exponential backoff on HTTP 429/5xx, strict 2-retry broadening bounds, and an optional Remotive fallback (explicitly tagged as remote-only in limitations).
- **In-Memory Checkpointer Limits**: `MemorySaver` and `InMemoryStore` keep active thread checkpoints and preferences in process RAM; restarting the backend clears active sessions.

## 4. What's Next

With additional engineering time, the highest-leverage improvements would be:
1. Replacing `MemorySaver` and `InMemoryStore` with **`PostgresSaver` / `PostgresStore`** so paused threads and client briefs survive server restarts and horizontal scaling.
2. Adding **live FX rate caching** and **semantic embedding deduplication** (catching near-identical agency reposts with slightly reworded titles).
3. Supporting **side-by-side role/location comparison** runs using independently collected datasets and automated scheduled market refreshers.
