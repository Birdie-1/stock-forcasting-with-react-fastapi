# Stock Forecasting: Inventory Management with ARIMA

[![CI](https://github.com/Birdie-1/stock-forcasting-with-react-fastapi/actions/workflows/ci.yml/badge.svg)](https://github.com/Birdie-1/stock-forcasting-with-react-fastapi/actions/workflows/ci.yml)

**Live demo: [stock-forcasting-with-react-fastapi-eight.vercel.app](https://stock-forcasting-with-react-fastapi-eight.vercel.app)** · API docs: [Swagger UI](https://stock-forecasting-api-z8z8.onrender.com/docs)

> The API runs on Render's free plan and sleeps after 15 minutes without traffic, so the first visit can take about a minute while it wakes up. The demo data is regenerated on every start (sales end yesterday), so feel free to add products, record transactions or upload CSVs.

![Dashboard: products that need reordering, with Reorder Point and recommended order quantity](docs/screenshots/dashboard.png)

A full-stack inventory system for a small liquor shop. It records stock movements and sales, forecasts each product's daily demand with ARIMA, and tells the owner **when to reorder (Reorder Point)** and **how much to order (EOQ)** so they neither run out nor tie up cash in excess stock.

## The problem

A shop owner who reorders by gut feeling ends up with two kinds of losses: empty shelves for the fast sellers (lost sales) and boxes of slow sellers sitting in the back (money locked in stock, plus holding cost). The textbook answer is classic inventory theory:

| Question | Answer used here |
|---|---|
| How much to order each time? | **EOQ** (Economic Order Quantity), which balances ordering cost against holding cost |
| How much buffer to keep for bad weeks? | **Safety Stock** at a 95% service level (Z-score × the forecast's daily error × √lead time) |
| When to place the order? | **Reorder Point** = forecast demand over the lead time + Safety Stock |
| What will demand look like next month? | **ARIMA** fitted per product, with `(p,d,q)` chosen by AIC grid search and an ADF test for stationarity |

The forecast feeds the reorder numbers directly: lead-time demand is the sum of the forecast, and EOQ uses the forecast's average over a 30-day planning horizon. Products with fewer than 10 sales fall back to plain historical averages, and the UI shows which basis was used. All quantities are whole units, rounded up.

Every product gets one **Stock Status**, shared by all screens: *Out of Stock* (nothing on hand), *Reorder* (at or below the Reorder Point) or *Healthy*. The dashboard turns that into a short list of products to order, with the quantity.

![Forecasting page: EOQ, Safety Stock and Reorder Point cards from the ARIMA forecast, the forecast with its 95% confidence interval, the total cost curve and the sawtooth stock simulation](docs/screenshots/forecast.png)

## Is ARIMA worth it? A backtest

A forecast is only worth its complexity if it beats the simple rules a shop owner could use instead. [`scripts/backtest.py`](backend/scripts/backtest.py) checks that on the demo data. For each product it hides the last month, forecasts it from the history before it exactly as the app does, and repeats this at 4 rolling origins (15 products × 4 = 60 folds, 30 days each).

| Method | WAPE | Lead-time error | Folds where it beat ARIMA |
|---|---:|---:|---:|
| **ARIMA (the app's Forecast)** | **16.6%** | **8.0%** | — |
| 28-day moving average | 18.3% | 8.7% | 15 / 60 |
| Seasonal naive (same weekday last week) | 19.9% | 8.5% | 8 / 60 |
| Naive (last day repeated) | 23.5% | 18.7% | 8 / 60 |
| Historical mean (the app's fallback) | 30.5% | 28.5% | 7 / 60 |

*WAPE* is total absolute error ÷ total actual demand. *Lead-time error* is the error of total demand over each product's lead time, which is what the Reorder Point is built on. Full results per product: [`docs/backtest.md`](docs/backtest.md).

What this shows:

- **ARIMA wins, but not by much over a moving average.** It is best overall and beats the 28-day moving average in 45 of 60 folds. The demo data's built-in random noise alone is worth roughly 13% WAPE, so there is little room left for any method.
- **The 95% interval is honest.** Actual demand fell inside ARIMA's 95% interval on 95.7% of days. Safety Stock is sized from the same forecast error, so it is neither padded nor thin.
- **The fallback is the weak spot.** The plain historical mean over-forecasts by 28% because it ignores the sales trend. It only applies to products with fewer than 10 sales, but a recent-window average would be a better fallback.
- **Caveat:** this is synthetic data with a known structure (trend, yearly cycle, weekend bump, noise). Real sales will have promotions, holidays and stock-outs, and the margins will look different.

Reproduce it with `python -m scripts.backtest` from `backend/` (about a minute on 8 cores). It seeds a throwaway copy of the demo data and never touches `inventory.db`.

## Features

- **Dashboard**: stock value, products that are out of stock or need reordering with a recommended order quantity, recent transactions, stock status
- **Forecasting**: per-product ARIMA forecast with a 95% confidence band, a total cost curve showing where EOQ sits, and a sawtooth simulation of stock over time
- **Products**: CRUD with the cost inputs EOQ needs (unit cost, ordering cost, holding cost %, lead time), with each product's Stock Status. Products that already have sales or transactions can't be deleted
- **Transactions**: stock-in / stock-out log. Every stock-out is also recorded as a sale, so forecasts learn from day-to-day use
- **Sales import**: CSV upload (`product_code,date,quantity`) in two modes: *Record sales* (each row also takes stock out) or *Backfill* (history only, stock untouched). The whole file is validated first; one bad row and nothing is imported
- **Analytics**: sales trends, best sellers, stock value by category, stock status, inventory turnover over the last 365 days

The UI is in Thai (the target user is a Thai shop owner). Dates and "today" use Asia/Bangkok time.

## Tech stack

| Layer | Tools |
|---|---|
| Backend | Python 3.12, FastAPI, SQLite (raw `sqlite3`, no ORM), pandas, statsmodels (ARIMA, ADF), SciPy |
| Frontend | React 18, React Router 7, Vite, Tailwind CSS, Recharts, lucide-react |
| Testing | pytest (API tests against a fresh temp database per test), Vitest (chart and formatting logic) |
| CI / Deploy | GitHub Actions, Docker (backend), Render + Vercel |

## How it is built

```
frontend (React SPA) ──fetch──▶ backend (FastAPI) ──▶ SQLite
                                   │
                                   ├─ routes/        one router per area (products, transactions, sales,
                                   │                 forecast, dashboard, analytics)
                                   ├─ forecasting.py ARIMA: daily series → AIC grid search → forecast + CI
                                   ├─ inventory.py   EOQ / Safety Stock / ROP → Inventory Policy
                                   └─ policies.py    per-product policy cache + Stock Status
```

- **One source of truth for reorder numbers.** `compute_inventory_policy()` in `backend/inventory.py` is the only place EOQ, Safety Stock and Reorder Point are computed, and `get_inventory_policy()` / `stock_status()` in `backend/policies.py` are the only way routes read them. The dashboard, products, forecast and analytics routes can't disagree.
- **Slow math is cached, not repeated.** One ARIMA grid search takes about 4 s, so each product's policy is stored in SQLite with the last day of data it used. It is marked stale when that product's sales or cost inputs change, recomputed on the next read, and the whole cache is warmed in a background thread at startup.
- **Pages hold state, components draw.** `frontend/src/pages/` fetch data and lay out a page. Chart logic (weekly grouping, cost curve, sawtooth simulation) lives in plain functions in `frontend/src/lib/` with unit tests, so it can be tested without rendering React.
- **Shared vocabulary.** [`GLOSSARY.md`](GLOSSARY.md) defines every domain term (Product, On-hand Stock, Reorder Point …) with its Thai UI label. Code, tests and docs use those words.
- **Decisions are written down.** [`docs/adr/`](docs/adr/) records architectural decisions and why, e.g. moving Reorder Point from historical averages to the ARIMA forecast ([ADR 0001](docs/adr/0001-forecast-drives-reorder-point.md)) and caching per-product results because one ARIMA grid search takes ~4 s ([ADR 0002](docs/adr/0002-persist-inventory-numbers-per-product.md)). Both are implemented.

## Getting started

Requires Python 3.12+ and Node.js 18+.

```bash
git clone https://github.com/Birdie-1/stock-forcasting-with-react-fastapi.git
cd stock-forcasting-with-react-fastapi
./start.sh
```

`start.sh` creates the virtualenv, installs dependencies, generates mock data if there is no database yet, and starts both servers:

- Frontend: http://localhost:3000
- Backend: http://localhost:8000 (Swagger UI at http://localhost:8000/docs)

### Manual setup

```bash
# Backend
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
python -m scripts.generate_mock_data   # (re)creates inventory.db: 15 products, 3 years of daily sales ending yesterday
python main.py

# Frontend (another terminal)
cd frontend
npm install
npm run dev                             # VITE_API_URL=http://host:port to point at another backend
```

Mock data always ends yesterday, so re-run `generate_mock_data` whenever the charts look out of date.

### Tests

```bash
cd backend && python -m pytest    # API + inventory math
cd frontend && npm test           # chart and formatting logic
```

Both suites run on every push via [GitHub Actions](.github/workflows/ci.yml). CI also builds the frontend.

## API

All routes are under `/api`. Full interactive docs at `/docs`.

| Method | Route | Purpose |
|---|---|---|
| GET / POST | `/api/products` | List (optional `?search=`) / create |
| GET / PUT / DELETE | `/api/products/{id}` | Read / update / delete one product (delete returns 409 once it has sales or transactions) |
| GET / POST | `/api/transactions` | Transaction log / record a stock-in or stock-out (updates stock atomically) |
| POST | `/api/sales/bulk` | Insert sales records as JSON (does not touch stock) |
| POST | `/api/sales/upload` | Import a sales CSV (`product_code,date,quantity`) with form field `mode=record` (also stock-out) or `mode=backfill` (sales only); all or nothing |
| GET | `/api/sales/{product_id}` | Raw daily sales for a product |
| GET | `/api/forecast/{product_id}` | `stock_status`, `inventory_policy` (EOQ / Safety Stock / Reorder Point and their basis) and `forecast` (null with fewer than 10 sales) |
| GET | `/api/dashboard` | KPIs, Stock Status counts, products that are out of stock or need reordering |
| GET | `/api/analytics` | Sales trend, top products, value by category, Stock Status counts, inventory turnover |

## Deployment

The backend ships as a Docker image ([`backend/Dockerfile`](backend/Dockerfile)), since statsmodels and SciPy need a full Python environment. With `SEED_DEMO_DATA=1` (set in the image) the API fills an empty database with mock data on startup, so every deploy or restart of the free-tier demo comes up with fresh data that ends yesterday. The image build also precomputes that data's Inventory Policies and Forecasts (`scripts/demo_policies.py`), so a cold start on the 0.15-CPU free instance answers in about 25 s instead of spending minutes on ARIMA.

The live demo runs exactly this setup: [frontend on Vercel](https://stock-forcasting-with-react-fastapi-eight.vercel.app), [API on Render](https://stock-forecasting-api-z8z8.onrender.com/docs). Both redeploy automatically on every push to `main`.

1. **Backend on Render**: New → Blueprint → pick this repo. [`render.yaml`](render.yaml) defines the service.
2. **Frontend on Vercel**: import the repo, set *Root Directory* to `frontend`, and set the environment variable `VITE_API_URL` to the Render URL. [`frontend/vercel.json`](frontend/vercel.json) rewrites all paths to `index.html` for client-side routing.

## Project structure

```
backend/
  main.py            app, CORS, startup (schema + optional demo seed)
  db.py              schema, connections, per-request DbConnection dependency
  models.py          request bodies
  forecasting.py     ARIMA
  inventory.py       EOQ / Safety Stock / ROP → Inventory Policy
  policies.py        policy cache, startup warm-up, Stock Status
  shopday.py         Shop Days (Asia/Bangkok)
  backtest.py        rolling-origin backtest of ARIMA vs baselines
  routes/            one APIRouter per area
  scripts/           generate_mock_data, backtest, demo_policies, mock_low_stock, export_products
  tests/             pytest
  Dockerfile
frontend/src/
  app.jsx            routes
  pages/             one component per route
  components/        page pieces + shared ui/ building blocks
  lib/               pure, tested chart and formatting functions
  services/api.js    API client
docs/adr/            architecture decision records
docs/backtest.md     latest backtest report (generated)
GLOSSARY.md          domain vocabulary (English ↔ Thai)
```

## Authors

- **Naruebordee Boonma**
- **Yotwarit Ardnonla**

## License

MIT
