# Agentic Demand Forecasting

A proof-of-concept that tests whether an agentic **sensing → forecasting** pipeline handles a real demand shift better than a static forecasting baseline.

> **Status:** working demo. Store selection, baseline, agentic pipeline, simulated consultant, dashboard and the live demo (you play the consultant, with the agent's input) are built. Backend tests cover the consultant and replay logic. The LLM explanation layer, frontend tests and a deployed data setup are not.

## Goal

Show that a pipeline that notices a demand shift and adjusts its forecast beats a static baseline that never finds out about it. The measure is forecast error on the weeks after the shift:

- **RMSE:** typical error in sales units.
- **MAPE:** typical error as a percent of actual sales.

Each is reported over all scored weeks and over **normal weeks** only (the store's usual number of open days), so holiday and short weeks don't hide the comparison.

## Data Source

[Rossmann Store Sales (Kaggle)](https://www.kaggle.com/c/rossmann-store-sales) provides real daily sales history for more than 1,000 stores. **Competitor-opening events** are the ground-truth demand shifts. Stores **882** and **685** were selected (see `backend/data/STORE_SELECTION.md`). Download instructions and licensing notes are in [backend/data/README.md](backend/data/README.md).

## How it works

- **Baseline:** simple exponential smoothing fit on the weeks before the event, held flat afterwards. It never learns about the event.
- **Agentic pipeline:** a [LangGraph](https://langchain-ai.github.io/langgraph/) workflow per store, checkpointed to MongoDB: `sense → (event flagged? forecast : end)`.
  - **sense** looks up the store's competitor opening in `store.csv` (a metadata lookup, not detection from the sales series).
  - **forecast** uses the same model but updates it with each new week (expanding window, one step ahead, never using the week being scored).
  - Nodes call their tools directly. No LLM decides routing or tool use.
- **Simulated consultant:** the same smoothing model, but a person-like rule decides when to update it: a monthly review that adjusts only when the forecast has drifted past a threshold, with timing jitter. Defaults are documented in `backend/analysis/consultant.py`, not tuned. A sweep over thresholds and jitter seeds shows the result does not depend on one lucky setting.
- **Agent long-term memory:** `langgraph-store-mongodb` gives a cross-run key/value store in the `agent_memory` collection. It is infrastructure only: no agent reads or writes it yet.
- All pipelines write the same JSON format to `backend/data/outputs/` (gitignored). Details and the results table are in [backend/data/README.md](backend/data/README.md).
- **What the agent adds:** the offline comparison isolates earlier updates using the same smoothing method.
  In the live demo, the agent also re-chooses alpha each week from its recent forecast errors (adaptive mode).

## High Level Architecture

- **Backend:** FastAPI (Python, managed with uv), read-only endpoints:
  - `GET /api/forecast/{store_id}`: stored baseline and agentic results merged with the store's weekly actuals.
  - `GET /api/consultant-sweep` and `/api/consultant-sweep/curve`: the consultant's RMSE across thresholds and jitter seeds.
  - `GET /api/replay`: the live demo. It is stateless: the browser sends the decisions made so far (`decisions=16:a,20:h,24:c45000`, a = adjust, h = hold, c = publish a set forecast such as the AI agent's), and the backend replays from the start and returns only the weeks up to the next undecided prompt, so the browser never sees future weeks.
  - `GET /api/replay/ai-suggestion`: the AI agent's second opinion on the pending decision. With `DATA_SOURCE=mongo` it also saves the run (see "Saved runs" below), the API's only write.
- **Frontend:** Next.js with LeafyGreen UI and Recharts. The single-screen overview at `/` explains
  the gap between scheduled forecast updates, how the agent raises alerts, and the technologies used,
  labeling each capability as in the demo, partly built, or next (content in `frontend/lib/const/landing.js`). The demo at `/demo` has tabs for:
  - **Forecast dashboard:** store selector, line chart (actual, baseline, agentic, event marker), RMSE/MAPE cards and a table view.
  - **Consultant sweep:** how sensitive the consultant's result is to its settings.
  - **Live demo:** weeks arrive one at a time, on a full-width page. A plain-language intro groups the lines by approach, and before the run starts a short brief tells the visitor they are the planner and what Hold and Adjust do. Settings (the store, plus the consultant rule's miss limit, review timing and miss measure under Advanced) sit in an always-visible panel on the left. In the middle, the landing page's four-step weekly loop is drawn as a pipeline of icons whose connectors light up as each step runs, and the chart labels key moments directly (the first agent alarm, your forecast changes, Static/Manual Forecasting's adjustments). On the right, the typical weekly miss (RMSE) and a scrollable weekly log record what each step found (newest week first, with Static/Manual Forecasting's reviews), so nothing is overwritten. **Agentic Adaptive Forecasting** forecasts one week ahead and updates weekly after the event flag. **Static/Manual Forecasting** simulates an unassisted consultant who reviews roughly once a month. On **Agentic Adaptive Forecasting with HITL**, you choose Adjust or Hold at scheduled reviews and when an agent alarm suggests reviewing sooner; the decision card says in plain words how sales compared with your forecast and what the agent forecasts, with the simple rule's advice in small print. Baseline and Static Model start hidden; the legend checkboxes show them. The competitor opening stays hidden until the end summary, which the page scrolls to when the run ends (with **Run again** and **See the results** buttons). The window is 8 warm-up weeks before the opening month (two monthly reviews, then the agent's first alarm in week 10) plus 28 scored weeks.
- **Deterministic:** stored pipeline results exist for the 2 selected stores (**882** and **685**;
  other stores return 404). The live demo recomputes forecasts during replay; the adaptive agent invokes
  its feedback LangGraph once per observed week, without an LLM.

## Tech Stack

- [FastAPI](https://fastapi.tiangolo.com/) for the backend API
- [LangGraph](https://langchain-ai.github.io/langgraph/) and MongoDB (`langgraph-checkpoint-mongodb` for checkpoints, `langgraph-store-mongodb` for long-term memory) for the agentic pipeline
- [uv](https://docs.astral.sh/uv/) for Python dependency management
- Next.js [App Router](https://nextjs.org/docs/app), [LeafyGreen UI](https://github.com/mongodb/leafygreen-ui) and [Recharts](https://recharts.org/) (MIT) for the frontend

## Development Workflow

- **Target staging.** All development and deployments go to **staging**, not production, until explicitly stated otherwise.
- **Every PR needs a Jira issue.** No PR is opened without a linked Jira issue. Put the issue key in the PR title or description.
- **Git hooks:** run `./setup-hooks.sh` once after cloning. It enables the pre-commit secret scanner (`security_check.sh`).
- **Deployment:** see [KANOPY_DEPLOYMENT_README.md](KANOPY_DEPLOYMENT_README.md).

## Prerequisites

- Python 3.13 (but less than 3.14)
- Node.js 22 or higher
- uv (install via [uv's official documentation](https://docs.astral.sh/uv/getting-started/installation/))
- The Kaggle CSVs in `backend/data/raw/` (see [backend/data/README.md](backend/data/README.md))
- A MongoDB database, only to run the agentic pipeline (not needed to view the dashboard)

## Run it Locally

### 1. Generate the results (once)

The dashboard reads the result files these scripts write. From `backend/`:

```bash
uv run --group analysis python -m scripts.baseline_forecast
uv run --group analysis --group agentic python -m scripts.agentic_forecast
uv run --group analysis python -m scripts.consultant_forecast
uv run --group analysis python -m scripts.consultant_sweep    # writes the sweep the dashboard reads
uv run --group analysis python -m scripts.compare_pipelines   # optional: prints both side by side
```

The agentic script needs `MONGODB_URI` and `DATABASE_NAME` in `backend/.env`. To check that the Mongo memory store works (prints keys and counts only, never values): `uv run --group agentic python -m scripts.memory_smoke_test`.

Run the backend tests from `backend/`: `uv run --group analysis --group agentic --with pytest pytest tests`.

The Live Demo always runs the agent in adaptive mode, a deterministic LangGraph workflow (the API
still accepts `forecast_mode=fixed`, which keeps the store's fitted alpha, but the demo doesn't offer it):
`score_candidates -> select_alpha -> forecast`. Each observed week scores the predictions previously
made by candidate alphas (0.1, 0.3, 0.5, 0.7, 0.9, plus the store's fitted alpha). The agent chooses
the lowest RMSE over at most four recent observed weeks, keeping the previous alpha on ties, then
uses the chosen alpha to update its own forecast for next week. It starts with fitted alpha while
candidate predictions are identical. Higher alpha is not automatically better, and improved RMSE
is not guaranteed. The graph uses LangChain tools, without an LLM, external API, or MongoDB connection.
Static/Manual Forecasting keeps the Static Model; Agentic Adaptive Forecasting with HITL can adopt the adaptive forecast.
This live workflow is separate from the offline, MongoDB-checkpointed forecasting pipeline.

#### AI Agent suggestion (optional)

The decision card's **AI Agent suggestion** button asks an LLM agent for a second opinion on the
pending decision. It's a LangGraph graph (`backend/agentic/advisor.py`): the model calls read-only
tools for the rules-based agent's numbers, sales history before the decision week, promotions and
holidays (recent and planned), synthetic local news (`get_news`) and weather (`get_weather`), and
`compare_alphas`. News and weather come from the `news` and `weather` collections (or the JSON files in
`backend/data/synthetic/` when `DATA_SOURCE=files`). The cutoff is the start of the decision week, set by
the server, not a tool argument: the model only chooses how far back to look, and with
`DATA_SOURCE=mongo` the cutoff is part of the MongoDB query. `compare_alphas` reruns the forecasting
agent's model with different alphas (0.1 to 0.9 plus the store's usual alpha) on the weeks before the
decision, and reports each alpha's forecast for next week and its recent average miss. The agent then
recommends Hold, or Adjust with its own amount: the forecasting agent's forecast, another alpha's, or a
figure justified by promotions or holidays. It also gives the alpha behind the amount, a confidence
level, a short rationale, and the factors it considered.

It's advisory. When it recommends adjusting, **Use AI forecast** publishes its amount once; like
Adjust and Hold, the amount stays until the planner's next decision. The backend rejects amounts more
than 50% away from the published forecast.

**Saved runs.** With `DATA_SOURCE=mongo`, every AI Agent suggestion is saved with LangGraph's MongoDB
checkpointer to its own collections, `advisor_checkpoints` and `advisor_checkpoint_writes`, apart from the
forecasting script's `agentic_checkpoints`. Each run is one thread (for example
`advisor-882-week14-1a2b3c4d5e6f`, also returned by the API as `checkpoint_thread_id`).

- **What's saved:** every step: the system prompt, the question, each model turn and tool call with its
  arguments, each tool result, and the final answer.
- **Metadata:** the store, decision week, trigger, model, forecast mode and earlier decisions.
- **Reading it:** the checkpoints are stored serialized, so Compass shows only the IDs and binary data. Read a
  run back with:

  ```bash
  cd backend
  uv run --group agentic python -m scripts.show_advisor_runs                 # latest runs
  uv run --group agentic python -m scripts.show_advisor_runs <thread_id>     # one run, step by step
  ```

- **Write access:** saving is the API's only write. If the database user can't write (staging's read-only
  user), the suggestion still works; the run just isn't saved and the backend logs a warning.

With `DATA_SOURCE=files` nothing is saved.

The LLM connection (`backend/agentic/llm.py`) supports two gateways, chosen with `LLM_GATEWAY`:

- **`ai-gateway` (default):** MongoDB's AI gateway, using the Anthropic Messages API at
  `https://ai-gateway.corp.mongodb.com/anthropic/v1/messages`. In `backend/.env`, set `LLM_MODEL`
  (for example `claude-haiku-5-5`) and `AI_GATEWAY_API_KEY`. The key is sent in the `x-api-key`
  header. The gateway needs the corporate network, so connect to the VPN when running locally.
- **`grove`:** the Grove gateway, following the Agent Engine manual setup. In Grove, create a
  **New Request** of type **Research** or **AI Agent** (Code Generation keys don't work), then copy a
  **Legacy** key; Gateway keys aren't supported yet. Set `LLM_GATEWAY=grove`, `LLM_PROVIDER`
  (`openai` or `anthropic`, matching the model), `LLM_MODEL`, and `GROVE_API_KEY`. A deployed backend
  must be allowed to reach `grove-gateway-prod.azure-api.net` on port 443.

See `backend/.env.example`, and start the backend with the `agentic` group (step 2 below). Without these
settings, the button shows which settings are missing. To check the connection, run from `backend/`
(prints the model's reply, never the key):

```bash
uv run --group agentic python -c "from dotenv import load_dotenv; load_dotenv(); from agentic.llm import build_chat_model; print(build_chat_model().invoke('Hello!').content)"
```

### 2. Backend

From the root directory (where the `makefile` is):

```bash
make uv_init
make uv_sync
cd backend
uv run --group analysis --group agentic uvicorn main:app --host 0.0.0.0 --port 8000
```

The API will be available at http://localhost:8000. The `analysis` group supplies pandas; the `agentic`
group supplies LangGraph, which the live demo's adaptive agent and the AI suggestion need.

**Note:** if port 8000 is already in use (for example, by Docker containers), stop them with `make clean` or use another port such as `--port 8001`, and set `BACKEND_URL` for the frontend to match.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

The overview page will be available at http://localhost:3000 and the demo at http://localhost:3000/demo (or pass `--port`, e.g. `npx next dev --port 3100`). It calls the backend at `BACKEND_URL` (default `http://localhost:8000`).

Don't run `next build` while the dev server is up: it overwrites `.next` and breaks the running server. If the UI misbehaves after a restart, stop the server, delete `frontend/.next` and start again.

## Run with Docker

From the root directory:

```bash
make build   # build and run
make clean   # remove container and image
```

The Kaggle data and the generated results are not copied into the image (licensing), so the dashboard endpoint will report that the results are missing when run this way. Use the local setup above for the demo.

## Deploy to staging (Kanopy)

The deployed app never touches the Kaggle files, and its only write is saving AI Agent suggestion runs (see above). The data lives in MongoDB Atlas and is loaded **from your own machine**:

```bash
cd backend
uv run --group analysis python -m scripts.load_to_atlas --dry-run   # counts only
uv run --group analysis python -m scripts.load_to_atlas             # upserts, safe to rerun
```

It writes four collections (aggregates for the selected stores only, never the daily CSV rows): `weekly_sales`, `stores`, `forecast_results`, `consultant_sweep`. `weekly_sales` includes each week's promotion and holiday days, which the AI agent's `get_promotions` and `get_holidays` read; documents loaded before these fields existed make those tools answer "not available" until you rerun the loader. It needs `MONGODB_URI` and `DATABASE_NAME` in `backend/.env` (a user that can write). The agent's checkpoints and `agent_memory` live in the same database.

The synthetic news and weather the agents can query are checked in as JSON under `backend/data/synthetic/` and loaded the same way:

```bash
uv run --group analysis python -m scripts.load_context --dry-run   # validates, counts only
uv run --group analysis python -m scripts.load_context             # replaces both collections, safe to rerun
```

- `news`: one document per item and store (`store_id`, `published_at`, `category`, `headline`, `summary`, `distance_m` for the competitor).
- `weather`: one document per store and demo week (`week_start`, `avg_temp_c`, `rain_days`, `condition`).
- Every document has `synthetic: true`. Only the competitor's opening month and distance are real (from `store.csv`).
- The files have no `_id`: MongoDB assigns it, and each run deletes and re-inserts the collection. The script also creates the `{store_id, date}` indexes.
- Before writing anything, the script checks every document against the stores' demo weeks:
  - dates fall inside the demo;
  - weather covers every demo week once;
  - exactly one competitor item, dated in the opening week (demo week 9) at the `store.csv` distance;
  - news text has no sales figures or percentages, and nothing gives the competitor away before week 9.

  It needs the Kaggle CSVs for this check.

On staging the backend runs with `DATA_SOURCE=mongo` (locally the default is `files`). Use a **read-only** database user for the secret the pod reads; to also save AI Agent suggestion runs there, give that user write access to `advisor_checkpoints` and `advisor_checkpoint_writes` only. Deployment is a multi-container pod (frontend on 8080, backend sidecar on 8000) described in `.drone.yml` and `environment/staging.yaml`; pushing to `staging` triggers it. Create the secret `agentic-demand-forecasting-secrets` (keys `MONGODB_URI`, `DATABASE_NAME`) first, as described in [KANOPY_DEPLOYMENT_README.md](KANOPY_DEPLOYMENT_README.md).

## Common errors

- **Backend:** make sure an `.env` file exists with valid values. See `backend/.env.example` for the required keys.
- **Frontend:** make sure an `.env.local` file exists with valid values.
- **Dashboard says results are missing (503):** run the scripts in step 1, and start the backend with `--group analysis`.
- **404 for a store:** only stores 882 and 685 have results.
- **Live demo tab fails to load:** the backend on port 8000 may be an old process without `/api/replay`. Restart it.
- **`python scripts/...` fails with `No module named 'analysis'`:** run scripts as modules, with `uv run ... python -m scripts.<name>` from `backend/`.
