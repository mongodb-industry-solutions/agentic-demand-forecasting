# Agentic Demand Forecasting

An interactive reference application that shows how agentic forecasting can detect meaningful demand
changes, update model recommendations, and support a planner's final decision.

## What it demonstrates

The solution separates the forecast model from the human-owned planning process:

- **Model recommendation:** the system's current forecast, based on historical data and newly
  observed demand.
- **Published forecast:** the official number approved by the planner.

It compares a static model, an adaptive agentic model, and manual versus agent-assisted human
publishing. Forecast quality is measured after a real demand shift:

- **RMSE:** typical error in sales units.
- **MAPE:** typical error as a percent of actual sales.

Both metrics are reported over all scored weeks and over **normal weeks** only, where normal weeks
match the store's usual number of open days. This keeps holiday and short-week effects from obscuring
the comparison.

## Data Source

[Rossmann Store Sales (Kaggle)](https://www.kaggle.com/c/rossmann-store-sales) provides real daily sales history for more than 1,000 stores. **Competitor-opening events** are the ground-truth demand shifts. Stores **882** and **685** were selected (see `backend/data/STORE_SELECTION.md`). Download instructions and licensing notes are in [backend/data/README.md](backend/data/README.md).

## How it works

- **Baseline:** simple exponential smoothing fitted on the weeks before the event and held constant
  afterwards.
- **Agentic pipeline:** a [LangGraph](https://langchain-ai.github.io/langgraph/) workflow per store, checkpointed to MongoDB: `sense → (event flagged? forecast : end)`.
  - **sense** looks up the store's competitor opening in `store.csv` (a metadata lookup, not detection from the sales series).
  - **forecast** uses the same model but updates it with each new week (expanding window, one step ahead).
  - Nodes call their tools directly. No LLM decides routing or tool use.
- **Manual published forecast:** a person-like rule reviews on a monthly schedule and publishes an
  adjustment only when forecast drift exceeds a threshold. Defaults are documented in
  `backend/analysis/consultant.py`, and a threshold/timing sweep measures sensitivity.
- **Agent-assisted published forecast:** the planner reviews the adaptive model recommendation and
  decides whether to adopt it at scheduled reviews or agent-triggered alarms.
- **Agent memory:** `langgraph-store-mongodb` provides a cross-run key/value store in the
  `agent_memory` collection.
- All pipelines write the same JSON format to `backend/data/outputs/` (gitignored). Details and the results table are in [backend/data/README.md](backend/data/README.md).
- **What the agent adds:** the offline comparison isolates earlier updates using the same smoothing method.
  In the live demo, the agent also re-chooses alpha each week from its recent forecast errors (adaptive mode).

## Application architecture

- **Backend:** FastAPI (Python, managed with uv), with endpoints for results, replay, and advisory AI:
  - `GET /api/forecast/{store_id}`: stored baseline and agentic results merged with the store's weekly actuals.
  - `GET /api/consultant-sweep` and `/api/consultant-sweep/curve`: the consultant's RMSE across thresholds and jitter seeds.
  - `GET /api/replay`: the live demo. It is stateless: the browser sends the decisions made so far, and the backend replays from the start and returns only the weeks up to the next undecided prompt, so the browser never sees future weeks.
  - `GET /api/replay/ai-suggestion`: the AI agent's second opinion on the pending decision. It first selects an advisor procedure document from the `procedures` collection (binding only that procedure's tools), then runs the tool loop. With `DATA_SOURCE=mongo` it saves the run to `advisor_checkpoints` and `advisor_checkpoint_writes` (the API's only write); with `DATA_SOURCE=files` it falls back to an in-memory session store.
  - `GET /api/chatbot/runs`, `GET /api/chatbot/runs/{thread_id}`, and `POST /api/chatbot/message`: powers the bottom-right **Chatbot** pill on `/demo`, allowing users to inspect the latest advisor checkpoints, view the expandable step-by-step trace, and ask questions about the advisor's thinking process.
- **Frontend:** Next.js with LeafyGreen UI and Recharts. The overview at `/` explains the difference
  between model recommendations and published forecasts, while `/demo` provides:
  - **Forecast dashboard:** store selector, line chart (actual, baseline, agentic, event marker), RMSE/MAPE cards and a table view.
  - **Consultant sweep:** how sensitive the consultant's result is to its settings.
  - **Live demo:** weeks arrive one at a time through a four-step process: new data, agent check,
    alarm, and planner decision. The user acts as the planner and chooses **Adjust** or **Hold** at
    monthly reviews and agent-triggered alarms. The chart distinguishes **Static Model
    Recommendation**, **Agentic Model Recommendation**, **Manual Published Forecast**, and
    **Agent-Assisted Published Forecast**. A weekly log and RMSE scoreboard explain the running
    result, and the competitor-opening event is revealed at the end.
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

The live demo runs the agent in adaptive mode, a deterministic LangGraph workflow (the API
still accepts `forecast_mode=fixed`, which keeps the store's fitted alpha, but the demo doesn't offer it):
`score_candidates -> select_alpha -> forecast`. Each observed week scores the predictions previously
made by candidate alphas (0.1, 0.3, 0.5, 0.7, 0.9, plus the store's fitted alpha). The agent chooses
the lowest RMSE over at most four recent observed weeks, keeping the previous alpha on ties, then
uses the chosen alpha to update its own forecast for next week. It starts with fitted alpha while
candidate predictions are identical. Higher alpha is not automatically better, and improved RMSE
is not guaranteed. The graph uses LangChain tools, without an LLM, external API, or MongoDB connection.
The Manual Published Forecast uses the Static Model Recommendation; the Agent-Assisted Published
Forecast can adopt the Agentic Model Recommendation.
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

The LLM connection (`backend/agentic/llm.py`) supports two gateways, selected with `LLM_GATEWAY`:

- **`ai-gateway` (default):** set `LLM_MODEL` to the model name and `AI_GATEWAY_API_KEY` to the
  gateway credential. The application connects to an Anthropic-compatible AI gateway, router or provider.
- **`grove`:** set `LLM_GATEWAY=grove`, `LLM_PROVIDER` to `openai` or `anthropic`, `LLM_MODEL`,
  and `GROVE_API_KEY`.

Copy `backend/.env.example` to `backend/.env` and fill in the URL and credential values for the
selected gateway. Gateway URLs are not stored in source code; the same variables can be supplied by the
runtime environment. Start the backend with the `agentic` group (step 2 below). Without these settings,
the button shows which settings are missing.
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

Open the overview at http://localhost:3000 and the interactive demo at
http://localhost:3000/demo (or pass `--port`, for example `npx next dev --port 3100`). The frontend
calls the backend at `BACKEND_URL`, which defaults to `http://localhost:8000`.

Don't run `next build` while the dev server is up: it overwrites `.next` and breaks the running server. If the UI misbehaves after a restart, stop the server, delete `frontend/.next` and start again.

## Run with Docker

From the root directory:

```bash
make build   # build and run
make clean   # remove container and image
```

The Kaggle data and the generated results are not copied into the image (licensing), so the dashboard endpoint will report that the results are missing when run this way. Use the local setup above for the demo.

## Deploy to staging

The staging application reads aggregate demo data from MongoDB Atlas rather than accessing the Kaggle
files directly. Load that data from a trusted workstation:

```bash
cd backend
uv run --group analysis python -m scripts.load_to_atlas --dry-run   # counts only
uv run --group analysis python -m scripts.load_to_atlas             # upserts, safe to rerun
```

It writes four collections (aggregates for the selected stores only, never the daily CSV rows): `weekly_sales`, `stores`, `forecast_results`, `consultant_sweep`. `weekly_sales` includes each week's promotion and holiday days, which the AI agent's `get_promotions` and `get_holidays` read; documents loaded before these fields existed make those tools answer "not available" until you rerun the loader. It needs `MONGODB_URI` and `DATABASE_NAME` in `backend/.env` (a user that can write). The agent's checkpoints and `agent_memory` live in the same database.

The synthetic news, weather, and advisor procedure definitions are checked in as JSON under `backend/data/synthetic/` and loaded the same way:

```bash
uv run --group analysis python -m scripts.load_context --dry-run   # validates, counts only
uv run --group analysis python -m scripts.load_context             # upserts all three collections, safe to rerun
```

- `news`: one document per item and store (`store_id`, `published_at`, `category`, `headline`, `summary`, `distance_m` for the competitor).
- `weather`: one document per store and demo week (`week_start`, `avg_temp_c`, `rain_days`, `condition`).
- `procedures`: advisor procedure documents (`procedure_id`, `name`, `description`, `when_to_use`, `tools`, `instructions`, `enabled`) that let the LLM choose which tool set to bind for a decision.
- Every document has `synthetic: true`. Only the competitor's opening month and distance are real (from `store.csv`).
- The files have no `_id`: MongoDB assigns it, and each run deletes and re-inserts the collection. The script also creates the `{store_id, date}` indexes.
- Before writing anything, the script checks every document against the stores' demo weeks:
  - dates fall inside the demo;
  - weather covers every demo week once;
  - exactly one competitor item, dated in the opening week (demo week 9) at the `store.csv` distance;
  - news text has no sales figures or percentages, and nothing gives the competitor away before week 9.

  It needs the Kaggle CSVs for this check.

On staging the backend runs with `DATA_SOURCE=mongo` (locally the default is `files`). Use a
**read-only** database user for the secret the pod reads; to also save AI Agent suggestion runs there,
give that user write access to `advisor_checkpoints` and `advisor_checkpoint_writes` only.

Before deployment, create `agentic-demand-forecasting-secrets` with every key referenced by
`environment/staging.yaml`:

- `MONGODB_URI`
- `DATABASE_NAME`
- `VOYAGE_API_KEY`
- `LLM_PROVIDER`
- `LLM_MODEL`
- `LLM_GATEWAY`
- `GROVE_API_KEY`
- `GROVE_OPENAI_BASE_URL`
- `GROVE_ANTHROPIC_BASE_URL`
- `AI_GATEWAY_API_KEY`
- `AI_GATEWAY_ANTHROPIC_BASE_URL`

All values are operator-provided and must remain outside source control. A missing required
`secretKeyRef` key prevents the pod from starting. The multi-container deployment is described in
`.drone.yml` and `environment/staging.yaml`; see
[KANOPY_DEPLOYMENT_README.md](KANOPY_DEPLOYMENT_README.md) for the secret-creation workflow.

## Troubleshooting

- **Backend:** make sure an `.env` file exists with valid values. See `backend/.env.example` for the required keys.
- **Dashboard says results are missing (503):** run the scripts in step 1, and start the backend with `--group analysis`.
- **404 for a store:** only stores 882 and 685 have results.
- **Live demo tab fails to load:** the backend on port 8000 may be an old process without `/api/replay`. Restart it.
- **`python scripts/...` fails with `No module named 'analysis'`:** run scripts as modules, with `uv run ... python -m scripts.<name>` from `backend/`.
