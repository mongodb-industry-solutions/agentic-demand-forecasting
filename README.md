# Agentic Demand Forecasting

A new competitor opens nearby and sales quietly drop—but a forecast stuck on a fixed schedule keeps over-ordering for weeks. This interactive demo shows how an agentic forecasting workflow on MongoDB and LangGraph catches demand shifts early, updates model recommendations, and supports a human planner's final call.

## What it demonstrates

The app separates the **forecast model** from the **human-owned planning process**:

- **Model recommendation:** the system's forecast from historical data and recent sales (Static vs. Agentic Adaptive).
- **Published forecast:** the official number approved by the planner (Manual vs. Agent-Assisted).

Accuracy after a demand shift is scored with **RMSE** (sales units) and **MAPE** (% of actual sales), reported across all weeks and **normal weeks** only (usual open days, excluding holiday/short-week distortion).

## Data Source

[Rossmann Store Sales (Kaggle)](https://www.kaggle.com/c/rossmann-store-sales) daily sales history with competitor-opening events as ground-truth shifts. Stores **882** and **685** are included (see `backend/data/STORE_SELECTION.md` and [backend/data/README.md](backend/data/README.md)).

## How it works

- **Baseline:** exponential smoothing fit before the event and held flat afterwards.
- **Agentic pipeline:** deterministic [LangGraph](https://langchain-ai.github.io/langgraph/) workflow checkpointed to MongoDB (`sense → (event flagged? forecast : end)`). Looks up the opening in `store.csv` and updates one step ahead each week.
- **Manual published forecast:** monthly review rule that adjusts only when drift exceeds a threshold (`backend/analysis/consultant.py`), paired with a threshold/timing sensitivity sweep.
- **Agent-assisted published forecast:** planner reviews the adaptive recommendation (weekly `α` tuning) at scheduled reviews and early agent alarms.
- **Agent memory:** `langgraph-store-mongodb` key/value store in `agent_memory`.
- **Outputs:** all pipelines write JSON to `backend/data/outputs/` (gitignored; see [backend/data/README.md](backend/data/README.md)).

## Application architecture

- **Backend (FastAPI + uv):**
  - `GET /api/forecast/{store_id}`: baseline and agentic results with weekly actuals (stores `882` and `685`; others return 404).
  - `GET /api/consultant-sweep` and `/api/consultant-sweep/curve`: consultant RMSE across thresholds and jitter seeds.
  - `GET /api/replay`: stateless live demo replay up to the next undecided prompt (never exposes future weeks).
  - `GET /api/replay/ai-suggestion`: LLM advisor second opinion. Selects a procedure from MongoDB `procedures` (or `backend/data/synthetic/procedures.json` with `DATA_SOURCE=files`), binds its tools, and saves checkpoints to `advisor_checkpoints` / `advisor_checkpoint_writes` (`DATA_SOURCE=mongo`) or an in-memory session store (`DATA_SOURCE=files`).
  - `GET /api/chatbot/runs`, `GET /api/chatbot/runs/{thread_id}`, `POST /api/chatbot/message`: powers the bottom-right **Chatbot** pill and expandable trace viewer on `/demo`.
- **Frontend (Next.js + LeafyGreen UI + Recharts):**
  - Overview at `/` and `/demo` tabs for **Live demo** (weekly replay, Adjust/Hold, AI Agent suggestion, Chatbot, reveal summary) and **Static results** (forecast dashboard + consultant sweep).

## Tech Stack

- [FastAPI](https://fastapi.tiangolo.com/), [uv](https://docs.astral.sh/uv/)
- [LangGraph](https://langchain-ai.github.io/langgraph/) & MongoDB (`langgraph-checkpoint-mongodb`, `langgraph-store-mongodb`)
- Next.js [App Router](https://nextjs.org/docs/app), [LeafyGreen UI](https://github.com/mongodb/leafygreen-ui), [Recharts](https://recharts.org/)

## Prerequisites

- Python `3.13` (`<3.14`), Node.js `22+`, [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Kaggle CSVs in `backend/data/raw/` ([backend/data/README.md](backend/data/README.md))
- MongoDB (required for `agentic_forecast` and `DATA_SOURCE=mongo`; optional for local `DATA_SOURCE=files`)

## Run it Locally

### 1. Generate the results (once)

From `backend/`:

```bash
uv run --group analysis python -m scripts.baseline_forecast
uv run --group analysis --group agentic python -m scripts.agentic_forecast
uv run --group analysis python -m scripts.consultant_forecast
uv run --group analysis python -m scripts.consultant_sweep    # writes the sweep the dashboard reads
uv run --group analysis python -m scripts.compare_pipelines   # optional: prints both side by side
```

`agentic_forecast` requires `MONGODB_URI` and `DATABASE_NAME` in `backend/.env`.
Verify Mongo memory store: `uv run --group agentic python -m scripts.memory_smoke_test`.
Run backend tests from `backend/`: `uv run --group analysis --group agentic --with pytest pytest tests`.

The live demo runs an adaptive deterministic LangGraph loop (`score_candidates -> select_alpha -> forecast`) that picks the lowest-RMSE `α` over recent weeks without calling an LLM.

#### AI Agent suggestion (optional)

Clicking **Ask AI Agent** invokes `backend/agentic/advisor.py` with point-in-time read-only tools (rules assessment, sales history, promotions, holidays, synthetic news/weather, and `compare_alphas`). It recommends **Hold** or **Adjust** (forecast and/or reaction speed `α`), capped within ±50% of the published forecast.

**Saved runs:** With `DATA_SOURCE=mongo`, every step and metadata record is checkpointed to `advisor_checkpoints` and `advisor_checkpoint_writes` (`checkpoint_thread_id`). Saving is the API's only write; if the DB user is read-only, suggestions still work without saving. With `DATA_SOURCE=files`, runs stay in session memory for the Chatbot.

Read saved MongoDB runs from CLI:

```bash
cd backend
uv run --group agentic python -m scripts.show_advisor_runs                 # latest runs
uv run --group agentic python -m scripts.show_advisor_runs <thread_id>     # one run, step by step
```

**LLM configuration (`backend/agentic/llm.py`):** copy `backend/.env.example` to `backend/.env` and set `LLM_GATEWAY`:

- **`ai-gateway` (default):** `LLM_MODEL`, `AI_GATEWAY_ANTHROPIC_BASE_URL` (without `/v1/messages`), `AI_GATEWAY_API_KEY`.
- **`grove`:** `LLM_GATEWAY=grove`, `LLM_PROVIDER` (`openai` or `anthropic`), `LLM_MODEL`, `GROVE_API_KEY`, and matching `GROVE_OPENAI_BASE_URL` / `GROVE_ANTHROPIC_BASE_URL`.

Test the connection from `backend/`:

```bash
uv run --group agentic python -c "from dotenv import load_dotenv; load_dotenv(); from agentic.llm import build_chat_model; print(build_chat_model().invoke('Hello!').content)"
```

### 2. Backend

From the root directory:

```bash
make uv_init
make uv_sync
cd backend
uv run --group analysis --group agentic uvicorn main:app --host 0.0.0.0 --port 8000
```

Runs at http://localhost:8000 (use `--port 8001` and update `BACKEND_URL` if port 8000 is busy).

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Runs at http://localhost:3000 and http://localhost:3000/demo (or pass `--port`, e.g. `npx next dev --port 3100`). Calls `BACKEND_URL` (default `http://localhost:8000`).

> Don't run `next build` while the dev server is running (it overwrites `.next`). If needed, stop the server, delete `frontend/.next`, and restart.

## Run with Docker

From the root directory:

```bash
make build   # build and run
make clean   # remove container and image
```

 Raw Kaggle data and generated results are excluded from the image (licensing). For Atlas/staging, generate the outputs above, then from `backend/` run `uv run --group analysis python -m scripts.load_to_atlas --dry-run`, `uv run --group analysis python -m scripts.load_to_atlas`, and `uv run --group analysis python -m scripts.load_context` from a trusted workstation; the deployed API reads those MongoDB collections.


Use a **read-only** DB user for staging pods (plus write access only on `advisor_checkpoints` and `advisor_checkpoint_writes` to persist advisor runs). Before deploying via `.drone.yml` and `environment/staging.yaml` (see [KANOPY_DEPLOYMENT_README.md](KANOPY_DEPLOYMENT_README.md)), create `agentic-demand-forecasting-secrets` with all required keys:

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

## Troubleshooting

- **Backend `.env`:** verify required keys against `backend/.env.example`.
- **503 missing results:** run step 1 scripts and start uvicorn with `--group analysis`.
- **404 for a store:** only stores `882` and `685` have results.
- **Live demo won't load:** restart any older backend process on port 8000.
- **`No module named 'analysis'`:** run scripts as modules from `backend/` (`uv run ... python -m scripts.<name>`).


## Authors

 - [**Kirill Makienko**](https://www.linkedin.com/in/kirill-m-t) - Lead Developer & Maintainer
 - [**Javier Guajardo**](https://www.linkedin.com/in/jguajardo) - Developer & Maintainer  
 - [**Humza Akhtar**](https://www.linkedin.com/in/humzaakhtar) - Field CTO - Manufacturing and Mobility Industry

 ## MIT License

Copyright (c) 2025 MongoDB

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.