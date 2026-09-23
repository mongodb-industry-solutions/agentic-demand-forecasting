# Agentic Demand Forecasting

A proof-of-concept that tests whether an agentic **sensing → forecasting** pipeline reacts faster to a real demand shift than a static forecasting baseline.

> **Status:** early setup. Store selection in progress. This README is a first version and will be rewritten as the project evolves.

## Goal

Show that the agentic pipeline catches a demand shift and adjusts its forecast sooner than a static baseline. Two metrics measure this:

- **Forecast error (RMSE):** how accurate each approach is before and after the shift.
- **Detection lag:** time between the real shift and the moment the pipeline reacts.

## Data Source

[Rossmann Store Sales (Kaggle)](https://www.kaggle.com/c/rossmann-store-sales) provides real daily sales history for more than 1,000 stores. **Competitor-opening events** are the ground-truth demand shifts, so we can check each approach against a known change.

## High Level Architecture

- **Backend:** FastAPI (Python, managed with uv). Serves forecasting and sensing results.
- **Frontend:** Next.js. Visualizes the static and agentic forecasts side by side, along with the metrics.
- **Replay-based demo:** results are **pre-computed** for 2 selected stores and replayed in the UI. Nothing is computed live during the demo.

## Tech Stack

- [FastAPI](https://fastapi.tiangolo.com/) for the backend API
- [uv](https://docs.astral.sh/uv/) for Python dependency management
- Next.js [App Router](https://nextjs.org/docs/app) for the frontend

## Development Workflow

- **Target staging.** All development and deployments go to **staging**, not production, until explicitly stated otherwise.
- **Every PR needs a Jira issue.** No PR is opened without a linked Jira issue. Put the issue key in the PR title or description.
- **Git hooks:** run `./setup-hooks.sh` once after cloning. It enables the pre-commit secret scanner (`security_check.sh`).
- **Deployment:** see [KANOPY_DEPLOYMENT_README.md](KANOPY_DEPLOYMENT_README.md).

## Prerequisites

- Python 3.13 (but less than 3.14)
- Node.js 22 or higher
- uv (install via [uv's official documentation](https://docs.astral.sh/uv/getting-started/installation/))

## Run it Locally

### Backend

From the root directory (where the `makefile` is):

```bash
make uv_init
make uv_sync
cd backend
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

The API will be available at http://localhost:8000.

**Note:** if port 8000 is already in use (for example, by Docker containers), stop them with `make clean` or use another port such as `--port 8001`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The UI will be available at http://localhost:3000.

## Run with Docker

From the root directory:

```bash
make build   # build and run
make clean   # remove container and image
```

## Common errors

- **Backend:** make sure an `.env` file exists with valid values. See `backend/.env.example` for the required keys.
- **Frontend:** make sure an `.env.local` file exists with valid values.
