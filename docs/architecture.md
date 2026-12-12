# Architecture Overview — Talent Market Scout Agent

## LangGraph StateGraph Topology

```mermaid
flowchart TD
    START([START]) --> intake[intake_request]
    intake --> clarity[assess_request_clarity]
    clarity -->|clear| plan[plan_job_search]
    clarity -->|ambiguous| clarify["clarify_with_user (interrupt)"]
    clarify -->|Command resume| validate_c[validate_clarification]
    validate_c --> plan
    plan --> approve["approve_search_plan (interrupt)"]
    approve -->|Command resume| fetch[fetch_job_postings]
    fetch -->|fatal error| err[handle_errors]
    fetch -->|ok| dedupe[deduplicate_postings]
    dedupe --> evalVol[evaluate_posting_volume]
    evalVol -->|too few & retries < 2| broaden[broaden_search]
    broaden --> fetch
    evalVol -->|enough or retries = 2| sendBatches["Send() parallel batches -> analyse_postings"]
    sendBatches --> merge[merge_batch_results]
    merge --> metrics[calculate_market_metrics]
    metrics --> brief[generate_market_brief]
    brief -->|fatal error| err
    brief -->|ok| validateB[validate_market_brief]
    validateB --> finalize[finalize_report]
    finalize --> END([END])
    err --> END
```

## Typed State (`MarketScoutState`)

| Field Group | Key Fields | Purpose |
|---|---|---|
| Session | `thread_id`, `user_id`, `created_at` | Stable thread identity for `MemorySaver` & `InMemoryStore` |
| Intake | `original_request`, `role`, `location`, `seniority`, `work_mode`, `currency` | Normalized client hiring inputs |
| Clarification | `request_is_clear`, `clarification_questions`, `clarification_answers` | Drives Decision A & records HITL Q&A in run notes |
| Search & Retry | `search_plan`, `search_plan_approved`, `search_attempt`, `maximum_retries`, `search_modifications` | Editable search plan & 2-retry loop guard |
| Postings | `raw_job_postings`, `deduplicated_postings`, `relevant_postings`, `duplicates_removed_count` | Full evidence lineage from API to brief |
| Batching | `batch_analysis_results` (`operator.add`), `merged_batch_summary` | Parallel `Send()` fan-out / fan-in container |
| Outputs | `market_statistics`, `salary_statistics`, `skill_statistics`, `confidence_scores`, `final_market_brief`, `final_markdown` | Deterministic metrics + Pydantic-validated brief |
| Audit | `execution_logs`, `warnings`, `errors`, `current_stage`, `fatal_error` | Real-time UI progress and honest error reporting |

## Separation of Responsibilities: LLM vs. Deterministic Python

- **LLM (`with_structured_output` & `bind_tools`)**: Natural-language parsing, ambiguity detection, search title expansion, `@tool` argument selection, semantic skill extraction in batches, and narrative synthesis.
- **Deterministic Python**: Deduplication, compensation annualization & percentile math (min, P25, median, P75), once-per-posting canonical skill counting, confidence tag thresholds (`HIGH >= 25`, `MEDIUM 8-24`, `LOW < 8`), and Markdown rendering.
