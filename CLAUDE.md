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

- `main.py` — builds the app, CORS, `lifespan` (runs `init_db`; with `SEED_DEMO_DATA=1` also seeds an empty DB via `scripts.generate_mock_data.seed_if_empty`; then starts the policy warm-up thread unless `POLICY_WARM_UP=0`), mounts routers
- `db.py` — schema, `connect()` (turns on `PRAGMA foreign_keys`), `connection()` context manager, and the `DbConnection` FastAPI dependency (one connection per request, always closed). DB path defaults to `backend/inventory.db`; override with `INVENTORY_DB`
- `models.py` — Pydantic request bodies
- `shopday.py` — Shop Days in Asia/Bangkok (`shop_today()`, `last_complete_shop_day()`)
- `backtest.py` — rolling-origin backtest: ARIMA vs naive / seasonal naive / 28-day moving average / historical mean, scored by WAPE, bias, lead-time error and 95% interval coverage. `python -m scripts.backtest` seeds a throwaway demo DB, runs it in parallel and writes `docs/backtest.md` (re-run after changing forecasting code)
- `forecasting.py` — ARIMA (`daily_demand`, `fit_best_arima` → `FittedModel.forecast()`, `fit_arima`)
- `inventory.py` — EOQ / Safety Stock / ROP math and `compute_inventory_policy()` → `InventoryPolicy` (pure, no DB)
- `policies.py` — the per-product policy cache (`get_inventory_policy`, `mark_policy_stale`, `warm_up`), `stock_status()` and `products_with_status()`. Routes read reorder figures only through here
- `routes/` — one `APIRouter` per area (`products`, `transactions`, `sales`, `forecast`, `dashboard`, `analytics`)
- `scripts/demo_policies.py` — the Docker build seeds the demo data for each of the next 30 days and precomputes every policy (+ its 365-day Forecast) per day into `demo_policies.json`, keyed by input fingerprint. A freshly seeded container loads the matching variant (no ARIMA); with no match it refits only the saved ARIMA order (`preferred_orders`), never a grid search first (ADR 0003)
- `scripts/` — `generate_mock_data` (a Thai minimart: 15 products, 3 years of Poisson daily sales following the real calendar — weekends, hot/rainy season, school holidays, paydays, Songkran/New Year; the last 30 days simulated as daily Stock-outs plus deliveries so transactions, sales and stock agree; rice is deliberately left Out of Stock; seeded, so the same end date gives the same data; sales end yesterday Bangkok time, transactions stored in UTC), `backtest`, `mock_low_stock`, `export_products`; run from `backend/` with `python -m scripts.<name>`
- `Dockerfile` — demo image: DB in `/tmp`, `SEED_DEMO_DATA=1`, listens on `$PORT`. `render.yaml` (repo root) deploys it; `frontend/vercel.json` handles SPA rewrites
- `tests/` — pytest; the `client` fixture gives each test a fresh temp database with the warm-up off

**Database schema (4 tables):**
- `products` — catalog with EOQ inputs (`unit_cost`, `ordering_cost`, `holding_cost_percentage`, `lead_time_days`, `current_stock`)
- `sales_history` — one row per day/product for past sales; drives ARIMA and analytics
- `transactions` — stock-in / stock-out log; `'out'` transactions are automatically mirrored into `sales_history`
- `inventory_policies` — cached Inventory Policy per product (ADR 0002): basis, ROP / SS / EOQ, ARIMA order, `demand_through`, `stale`

**Inventory Policy pipeline (ADR 0001):**
1. `daily_demand()` — Demand per Shop Day from the first Sale through yesterday (today is still in progress); missing days are 0
2. ≥10 Sales: `fit_best_arima()` grid-searches `(p,d,q)` up to `(3,2,3)` by AIC (ADF test picks the `d` range, ~4 s). Policy Basis `forecast`: lead-time demand = sum of the Forecast over the lead time, Safety Stock = z × `FittedModel.lead_time_std()` (the model's error in the lead-time total, which exceeds σ√L when daily errors are correlated; ADR 0004), EOQ from the mean Forecast over the Planning Horizon `max(lead_time, 30)`
3. 2–9 Sales, or every fit fails: basis `history` (mean / std of daily Demand). Fewer than 2: no policy (`reorder_point` null)
4. ROP / SS / EOQ are whole units, rounded up (`whole_units()`)

**Caching (ADR 0002):** a cached row is fresh while `stale = 0` and `demand_through` is yesterday. Sales inside the series (`mark_policy_stale(conn, id, sale_date)`) and changed cost / lead-time inputs make it stale; it is recomputed on the next read. The policy's 365-day Forecast is stored in `policy_forecasts`, so `/api/forecast` serves it without refitting (it refits the cached order only if that row is missing).

**Stock Status:** `stock_status(on_hand, reorder_point)` → `out_of_stock` (≤ 0) > `reorder` (≤ ROP) > `healthy`. The API returns it on products, dashboard, forecast and analytics; the frontend never derives it.

**API routes:**
| Route | Purpose |
|---|---|
| `GET/POST /api/products` | List (with optional `?search=`) / create |
| `GET/PUT/DELETE /api/products/{id}` | Single product CRUD; DELETE is 409 once the product has sales or transactions |
| `POST /api/transactions` | Stock in/out; updates `current_stock` atomically |
| `GET /api/transactions` | Transaction log |
| `POST /api/sales/bulk` | Sales Backfill as JSON (stock untouched) |
| `POST /api/sales/upload` | CSV upload (`product_code`, `date`, `quantity`) + form field `mode` = `record` (Sale + Stock-out, stock can't go negative) or `backfill`; validates every row, all or nothing |
| `GET /api/sales/{product_id}` | Raw sales history |
| `GET /api/forecast/{product_id}` | `{product, stock_status, inventory_policy, forecast}`; `forecast` is null (still 200) without an ARIMA fit |
| `GET /api/dashboard` | KPI summary, `stock_status_counts`, `reorder_products` (out of stock first) |
| `GET /api/analytics` | Sales trends, top products, category value, `stock_status_counts`, `inventory_turnover` (last 365 Shop Days) |

### Frontend — `frontend/src/`

React 18 SPA with React Router v7. All routing is URL-based via `react-router-dom` (not state-based).

- `app.jsx` — router root; mounts `<Layout>` with nested page routes
- `components/Layout.jsx` — sidebar nav shell
- `pages/` — one file per route: `Dashboard`, `Products`, `Transactions`, `Forecasting`, `SalesUpload`, `Analytics`. Pages hold state, data fetching and layout only
- `components/<page>/` — the pieces of one page (`dashboard/`, `analytics/`, `forecast/`); `ProductModal` / `TransactionModal` at the top level
- `components/ui/` — shared building blocks: `StockStatusBadge`, `Card`, `StatCard`, `MetricCard`, `Modal` + `ModalActions`, `FormControls` (`Field`, `Input`, `Select`, `Textarea`, `ProductOptions`), `Spinner`, `Skeleton`, `EmptyState`, `ConfirmationModal`
- `lib/` — pure, tested functions: `forecastChart.js` (weekly grouping, cost curve, sawtooth simulation), `format.js` (Thai dates in Asia/Bangkok, baht), `download.js`
- `hooks/useForm.js` — form state + `bind(field, parse)` for inputs
- `constants.js` — `API_URL` (from `VITE_API_URL`, default `http://localhost:8000`), chart colors, tooltip style, labels, `STOCK_STATUS` / `POLICY_BASIS_LABELS`
- `services/api.js` — `apiCall()` (toasts errors), `sendJson()`, `uploadFile()`; fetches the backend directly (no Vite proxy)
- Charts use **Recharts**; icons use **lucide-react**; toasts use **react-hot-toast**. Tailwind classes that vary by prop are spelled out in full in lookup maps (see `StatCard`, `MetricCard`) so Tailwind can find them

### Key data flow to know

`'out'` transactions → automatically written to `sales_history` (dated today, Bangkok) → feeds ARIMA forecasts and all analytics. A Sale dated today enters the Inventory Policy the next Shop Day. With < 10 Sales a product's policy uses the History basis and `/api/forecast` returns `forecast: null`.
