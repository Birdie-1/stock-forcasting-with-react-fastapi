# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Project

```bash
# Both servers together
chmod +x start.sh && ./start.sh

# Backend only (http://localhost:8000, Swagger at /docs)
cd backend && source venv/bin/activate && python main.py

# Frontend only (http://localhost:3000)
cd frontend && npm run dev

# Seed database (drops and recreates inventory.db)
cd backend && source venv/bin/activate && python -m scripts.generate_mock_data

# Backend tests (first time: pip install -r requirements-dev.txt)
cd backend && source venv/bin/activate && python -m pytest

# Frontend tests (vitest, pure functions in src/lib; runs with TZ=Asia/Bangkok)
cd frontend && npm test
```

No linter is configured. CI (`.github/workflows/ci.yml`) runs pytest, vitest and `npm run build` on every push and PR.

Domain vocabulary lives in `GLOSSARY.md`; architectural decisions in `docs/adr/`. Use the glossary's terms in code and prose.

## Architecture

### Backend — `backend/`

FastAPI app split by responsibility. Uses raw `sqlite3` (not an ORM); `conn.row_factory = sqlite3.Row` lets rows be cast to `dict`.

- `main.py` — builds the app, CORS, `lifespan` (runs `init_db`; with `SEED_DEMO_DATA=1` also seeds an empty DB via `scripts.generate_mock_data.seed_if_empty`), mounts routers
- `db.py` — schema, `connect()`, `connection()` context manager, and the `DbConnection` FastAPI dependency (one connection per request, always closed). DB path defaults to `backend/inventory.db`; override with `INVENTORY_DB`
- `models.py` — Pydantic request bodies
- `forecasting.py` — ARIMA (`to_daily_series`, `find_best_arima_params`, `forecast_demand`)
- `inventory.py` — EOQ / Safety Stock / ROP math and `compute_inventory_policy()`, the single helper all routes use for reorder figures
- `routes/` — one `APIRouter` per area (`products`, `transactions`, `sales`, `forecast`, `dashboard`, `analytics`)
- `scripts/` — `generate_mock_data` (seeded; sales end yesterday Bangkok time, transactions stored in UTC), `mock_low_stock`, `export_products`; run from `backend/` with `python -m scripts.<name>`
- `Dockerfile` — demo image: DB in `/tmp`, `SEED_DEMO_DATA=1`, listens on `$PORT`. `render.yaml` (repo root) deploys it; `frontend/vercel.json` handles SPA rewrites
- `tests/` — pytest; the `client` fixture gives each test a fresh temp database

**Database schema (3 tables):**
- `products` — catalog with EOQ inputs (`unit_cost`, `ordering_cost`, `holding_cost_percentage`, `lead_time_days`, `current_stock`)
- `sales_history` — one row per day/product for past sales; drives ARIMA and analytics
- `transactions` — stock-in / stock-out log; `'out'` transactions are automatically mirrored into `sales_history`

**ARIMA pipeline:**
1. `find_best_arima_params()` — grid-searches `(p,d,q)` up to `(3,2,3)` by AIC; runs ADF test to decide `d` range
2. `forecast_demand()` — requires ≥10 data points; resamples to daily, fits ARIMA, returns forecast + confidence intervals
3. `get_product_demand_metrics()` (in `inventory.py`) — computes `avg_daily` and `demand_std` from `sales_history`; feeds `compute_inventory_policy()`

**Inventory math helpers:** `calculate_eoq()`, `calculate_safety_stock()` (Z-score, 95% default), `calculate_rop()`. ADR 0001/0002 describe the planned move to Forecast-driven, cached Inventory Policies.

**API routes:**
| Route | Purpose |
|---|---|
| `GET/POST /api/products` | List (with optional `?search=`) / create |
| `GET/PUT/DELETE /api/products/{id}` | Single product CRUD |
| `POST /api/transactions` | Stock in/out; updates `current_stock` atomically |
| `GET /api/transactions` | Transaction log |
| `POST /api/sales/bulk` | Bulk insert sales records (JSON) |
| `POST /api/sales/upload` | CSV upload (columns: `product_code`, `date`, `quantity`) |
| `GET /api/sales/{product_id}` | Raw sales history |
| `GET /api/forecast/{product_id}` | ARIMA forecast + EOQ/SS/ROP metrics |
| `GET /api/dashboard` | KPI summary, low-stock alerts |
| `GET /api/analytics` | Sales trends, top products, category value, stock health |

### Frontend — `frontend/src/`

React 18 SPA with React Router v7. All routing is URL-based via `react-router-dom` (not state-based).

- `app.jsx` — router root; mounts `<Layout>` with nested page routes
- `components/Layout.jsx` — sidebar nav shell
- `pages/` — one file per route: `Dashboard`, `Products`, `Transactions`, `Forecasting`, `SalesUpload`, `Analytics`. Pages hold state, data fetching and layout only
- `components/<page>/` — the pieces of one page (`dashboard/`, `analytics/`, `forecast/`); `ProductModal` / `TransactionModal` at the top level
- `components/ui/` — shared building blocks: `Card`, `StatCard`, `MetricCard`, `Modal` + `ModalActions`, `FormControls` (`Field`, `Input`, `Select`, `Textarea`, `ProductOptions`), `Spinner`, `Skeleton`, `EmptyState`, `ConfirmationModal`
- `lib/` — pure, tested functions: `forecastChart.js` (weekly grouping, cost curve, sawtooth simulation), `format.js` (Thai dates in Asia/Bangkok, baht), `download.js`
- `hooks/useForm.js` — form state + `bind(field, parse)` for inputs
- `constants.js` — `API_URL` (from `VITE_API_URL`, default `http://localhost:8000`), chart colors, tooltip style, labels
- `services/api.js` — `apiCall()` (toasts errors), `sendJson()`, `uploadFile()`; fetches the backend directly (no Vite proxy)
- Charts use **Recharts**; icons use **lucide-react**; toasts use **react-hot-toast**. Tailwind classes that vary by prop are spelled out in full in lookup maps (see `StatCard`, `MetricCard`) so Tailwind can find them

### Key data flow to know

`'out'` transactions → automatically written to `sales_history` → feeds ARIMA forecasts and all analytics. If sales history is sparse (< 10 rows for a product), `/api/forecast` returns 400.
