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

# Seed database (only needed if inventory.db doesn't exist)
cd backend && source venv/bin/activate && python generate_mock_data.py
```

There is no test suite and no linter configured.

## Architecture

### Backend — `backend/main.py`

Single-file FastAPI app. All routes, Pydantic models, DB setup, and business logic live here. Uses raw `sqlite3` (not an ORM); `conn.row_factory = sqlite3.Row` lets rows be cast to `dict`.

**Database schema (3 tables):**
- `products` — catalog with EOQ inputs (`unit_cost`, `ordering_cost`, `holding_cost_percentage`, `lead_time_days`, `current_stock`)
- `sales_history` — one row per day/product for past sales; drives ARIMA and analytics
- `transactions` — stock-in / stock-out log; `'out'` transactions are automatically mirrored into `sales_history`

**ARIMA pipeline:**
1. `find_best_arima_params()` — grid-searches `(p,d,q)` up to `(3,2,3)` by AIC; runs ADF test to decide `d` range
2. `forecast_demand()` — requires ≥10 data points; resamples to daily, fits ARIMA, returns forecast + confidence intervals
3. `get_product_demand_metrics()` — shared helper that computes `avg_daily` and `demand_std` from `sales_history`; used consistently across `/api/forecast`, `/api/dashboard`, and `/api/analytics`

**Inventory math helpers:** `calculate_eoq()`, `calculate_safety_stock()` (Z-score, 95% default), `calculate_rop()`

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
- `pages/` — one file per route: `Dashboard`, `Products`, `Transactions`, `Forecasting`, `SalesUpload`, `Analytics`
- `services/api.js` — single `apiCall()` helper that fetches from `http://localhost:8000` directly (no proxy configured in vite.config.js)
- Charts use **Recharts**; icons use **lucide-react**; toasts use **react-hot-toast**

### Key data flow to know

`'out'` transactions → automatically written to `sales_history` → feeds ARIMA forecasts and all analytics. If sales history is sparse (< 10 rows for a product), `forecast_demand()` returns `None` and the API returns a fallback response with no forecast data.
