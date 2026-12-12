# 2–3 Minute Demo Walkthrough Script

**Target Duration:** 2 minutes 45 seconds  
**Audience:** Joveo Engineering & Product Interviewers  

---

## Screen-Sharing Sequence & Timestamps

### 0:00 – 0:25 | Introduction & Problem Context
- **Screen:** Show the **Overview Dashboard** (`http://localhost:5173`) and `README.md` Mermaid diagram side-by-side or switch tabs.
- **Talking Points:**
  > "Hi, I'm demonstrating the Talent Market Scout Agent built for Joveo. Customer Success Managers normally spend hours manually checking job boards to answer three client questions: how competitive is a role, what should we pay, and which skills should the job description lead with. This app turns a hiring request into an evidence-backed brief using an explicit LangGraph `StateGraph`."

### 0:25 – 0:55 | LangGraph Architecture & Typed State
- **Screen:** Open `backend/app/agent/state.py` and `backend/app/agent/graph.py`.
- **Talking Points:**
  > "Everything is driven by `MarketScoutState` and a 17-node `StateGraph` compiled with `MemorySaver` for thread checkpointing and `InMemoryStore` for cross-run user preferences like currency. We have two explicit conditional edges: Decision A checks request clarity, and Decision B checks posting volume and caps search broadening at two retries. For large datasets over 200 postings, `route_after_volume_check` fans out batches of 50 using LangGraph's `Send` API."

### 0:55 – 1:35 | Live Human-in-the-Loop Pause (`interrupt()` & `Command(resume=...)`)
- **Screen:** Switch to the browser -> Click **New Brief** -> Click preset **Ambiguous Request: Engineer, Texas** -> Submit.
- **Talking Points:**
  > "Watch what happens when I submit an ambiguous request like 'Engineer in Texas.' The graph runs `intake_request` and `assess_request_clarity`, detects that 'Engineer' and 'Texas' are too broad, and calls LangGraph's `interrupt()` inside `clarify_with_user`. The thread is checkpointed in `MemorySaver`."
- **Action:** Select `"Software Engineer"`, `"Austin, TX"`, `"Mid-level, Hybrid"` -> Click **Submit & Resume Workflow**.
- **Talking Points:**
  > "When I submit answers, the backend calls `Command(resume=...)` on the exact same `thread_id`. It then hits our second human-in-the-loop gate—Search Plan Approval—where a CSM can edit title variants, date range, or target postings before touching the Adzuna API."

### 1:35 – 2:15 | Tool Calling, Deterministic Analytics & Market Brief
- **Screen:** Click **Approve & Fetch Live Postings** -> Show **Live Execution Trace** -> Arrive at the **Market Intelligence Dashboard**.
- **Talking Points:**
  > "After approval, `fetch_job_postings` invokes the Adzuna API exposed as a LangChain `@tool` bound to the model via `bind_tools`. Postings are deduplicated by ID, URL, and employer-title-location signature. Crucially, Python handles all numerical math deterministically—annualizing hourly/monthly pay, calculating median and middle-50% bands, and counting normalized skills like `Postgres` → `PostgreSQL` strictly once per posting—while the LLM produces the Pydantic-validated narrative and `HIGH/MEDIUM/LOW` confidence-tagged insights."

### 2:15 – 2:45 | Evidence Traceability, Exports & Closing
- **Screen:** Click **Inspect Postings** to show the Job Evidence table, then highlight **JSON** / **Markdown Brief** export buttons.
- **Talking Points:**
  > "Every number in the brief traces directly back to these collected postings, and the CSM can download the validated `market_brief.json` or client-ready `market_brief.md`. Thanks for watching—I look forward to walking through any part of the graph or edge-case handling live."

---

## Recording & Sharing Instructions

1. **Start both servers locally** (see `README.md`), or open your deployed URL.
2. **Record with Loom, OBS, or QuickTime** at 1080p with microphone audio. Keep the browser zoomed to 100% and font size readable in your IDE (`14pt+`).
3. **Upload & Share:**
   - **Loom:** Record directly and set sharing to *Anyone with the link can view*.
   - **YouTube:** Upload as **Unlisted** (do not publish as Private, or reviewers cannot open it).
   - **Google Drive:** Upload `.mp4` and set link sharing to *Anyone with the link → Viewer*.
4. Include the recording link in your Joveo submission email alongside your public GitHub repo and technical write-up.
