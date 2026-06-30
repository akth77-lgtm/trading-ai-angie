# Trading AI Angie

Trading AI Angie is a full-stack trading platform that combines:
- A FastAPI backend for market data, signal generation, risk checks, and order execution.
- A React + Vite frontend for monitoring market data, signals, trades, and system health.
- Interactive Brokers (IBKR) as the broker and market data source.

## Core Project Rules

The project is built around these core rules:

1. Modular backend design by domain
- `market_data`: snapshots, history, live quote retrieval.
- `angie_engine`: signal generation and orchestration.
- `risk_manager`: pre-trade risk validation.
- `order_executor`: IBKR order placement and execution retrieval.
- `database`: persistence and CRUD for trades, settings, signals.

2. Clear responsibility boundaries
- Signal generation, risk validation, and order placement are separated.
- A signal is not executed until risk checks pass.

3. Persistence-first workflow
- Important runtime events (market snapshots, signals, trades, settings) are persisted for traceability.

4. Broker-first integration
- The system is configured for IBKR-only operation.
- No Alpaca dependencies are used in backend code or environment settings.

5. API schema enforcement
- Request and response models are validated using Pydantic schemas.

6. Local developer experience
- Backend and frontend run independently for fast iteration.

## AI Responsibilities in Smart Trading

The AI engine (Angie Engine) performs these tasks:

1. Signal generation
- Computes `buy`, `sell`, or `hold` from recent market snapshots.
- Produces `confidence`, `change_pct`, and a structured `reason`.

2. Strategy thresholding
- Compares market movement against configured thresholds (for example `jump_threshold`).

3. Risk-aware execution gating
- Sends every actionable signal through the risk manager before execution.

4. Position sizing governance
- Uses approved quantity from risk logic instead of blind fixed sizing.

5. Safety order parameters
- Derives `stop_loss` and `trailing_stop` from current settings when applicable.

6. Auditable decisions
- Persists generated signals and trade lifecycle events for post-trade analysis.

## Architecture

```text
Frontend (React/Vite)
  |
  | HTTP (REST)
  v
Backend (FastAPI)
  |- /market-data     -> IBKR quotes, snapshot storage, company profile
  |- /angie-engine    -> signal generation + orchestration
  |- /risk_manager    -> pre-trade risk checks
  |- /order-executor  -> place/list orders and executions via IBKR
  |- /database        -> settings/trades/signals persistence
  |
  +--> Database (configured by ANGIE_DATABASE_URL)
  +--> IBKR Gateway/TWS (host/port/client ID settings)
```

## Key API Endpoints

System:
- `GET /health`
- `GET /ib-connection-test`

Market data:
- `GET /market-data/symbols`
- `GET /market-data/live/{symbol}?save=true|false`
- `GET /market-data/snapshot/{symbol}`
- `GET /market-data/history/{symbol}`
- `GET /market-data/company/{symbol}`
- `POST /market-data/snapshot`

Signal engine:
- `POST /angie-engine/signal`

Risk manager:
- `POST /risk_manager/check`

Orders and executions:
- `POST /order-executor/order`
- `GET /order-executor/orders`
- `GET /order-executor/executions`

Database:
- `GET /database/health`
- `GET /database/trades`
- `GET /database/trades/{trade_id}`
- `POST /database/trades`
- `PATCH /database/trades/{trade_id}`
- `GET /database/settings/current`
- `PUT /database/settings/current`
- `GET /database/signals`

## Repository Structure

```text
backend/
  app/
    core/
    modules/
      angie_engine/
      database/
      market_data/
      order_executor/
      risk_manager/
  alembic/
  tests/

frontend/
  src/
    components/
```

## Run Locally

Prerequisites:
- Python 3.14+
- Node.js 18+
- IBKR Gateway or TWS running and API enabled

Backend:
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:
```powershell
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

Frontend URL:
- `http://localhost:5173`

Backend URL:
- `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`

## Configuration

Configuration is loaded from `backend/.env` with prefix `ANGIE_`.

Important variables:
- `ANGIE_IB_ENABLED=true`
- `ANGIE_IB_HOST=127.0.0.1`
- `ANGIE_IB_PORT=4001`
- `ANGIE_IB_CLIENT_ID=1`
- `ANGIE_DATABASE_URL=...`

Note:
- The code default database URL is PostgreSQL, but your local `.env` can override it (for example SQLite).

## Operational Notes

1. IBKR API client ID collisions
- If another app/session uses the same client ID, connection retries may occur.
- Keep IBKR API sessions clean and avoid duplicated client IDs.

2. Live quote availability
- If live ticks are unavailable from IBKR, quote retrieval may use IBKR historical data fallback.

3. Health indicators
- Backend health and broker connectivity are surfaced separately in the UI.

## Safety Disclaimer

This project is for development and research use.
Do not deploy automated trading to production without:
- strict risk controls,
- robust monitoring,
- fail-safe procedures,
- and broker-side protections.
