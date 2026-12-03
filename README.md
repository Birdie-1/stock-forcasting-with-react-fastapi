# Stock Forecasting: Inventory Management with ARIMA

[![CI](https://github.com/Birdie-1/stock-forcasting-with-react-fastapi/actions/workflows/ci.yml/badge.svg)](https://github.com/Birdie-1/stock-forcasting-with-react-fastapi/actions/workflows/ci.yml)

![Dashboard: products that need reordering, with Reorder Point and recommended order quantity](docs/screenshots/dashboard.png)

A full-stack inventory system for a small liquor shop. It records stock movements and sales, forecasts each product's daily demand with ARIMA, and tells the owner **when to reorder (Reorder Point)** and **how much to order (EOQ)** so they neither run out nor tie up cash in excess stock.

## The problem

A shop owner who reorders by gut feeling ends up with two kinds of losses: empty shelves for the fast sellers (lost sales) and boxes of slow sellers sitting in the back (money locked in stock, plus holding cost). The textbook answer is classic inventory theory:

| Question | Answer used here |
|---|---|
| How much to order each time? | **EOQ** (Economic Order Quantity), which balances ordering cost against holding cost |
| How much buffer to keep for bad weeks? | **Safety Stock** at a 95% service level (Z-score × demand std × √lead time) |
| When to place the order? | **Reorder Point** = demand during lead time + Safety Stock |
| What will demand look like next month? | **ARIMA** fitted per product, with `(p,d,q)` chosen by AIC grid search and an ADF test for stationarity |

The dashboard turns those numbers into a short list: products at or below their Reorder Point, with the quantity to order.

![Forecasting page: EOQ, Safety Stock, Reorder Point cards and an ARIMA forecast with 95% confidence interval](docs/screenshots/forecast.png)

## Features

- **Dashboard**: stock value, products that need reordering with a recommended order quantity, recent transactions, stock status
- **Forecasting**: per-product ARIMA forecast with a 95% confidence band, a total cost curve showing where EOQ sits, and a sawtooth simulation of stock over time
- **Products**: CRUD with the cost inputs EOQ needs (unit cost, ordering cost, holding cost %, lead time)
- **Transactions**: stock-in / stock-out log. Every stock-out is also recorded as a sale, so forecasts learn from day-to-day use
- **Sales import**: CSV upload (`product_code,date,quantity`) for historical data
- **Analytics**: sales trends, best sellers, stock value by category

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
                                   └─ inventory.py   EOQ / Safety Stock / ROP, one helper every route uses
```

- **One source of truth for reorder numbers.** `compute_inventory_policy()` in `backend/inventory.py` is the only place EOQ, Safety Stock and Reorder Point are computed. The dashboard, forecast and analytics routes all call it, so they can't disagree.
- **Pages hold state, components draw.** `frontend/src/pages/` fetch data and lay out a page. Chart logic (weekly grouping, cost curve, sawtooth simulation) lives in plain functions in `frontend/src/lib/` with unit tests, so it can be tested without rendering React.
- **Shared vocabulary.** [`GLOSSARY.md`](GLOSSARY.md) defines every domain term (Product, On-hand Stock, Reorder Point …) with its Thai UI label. Code, tests and docs use those words.
- **Decisions are written down.** [`docs/adr/`](docs/adr/) records architectural decisions and why, e.g. moving Reorder Point from historical averages to the ARIMA forecast ([ADR 0001](docs/adr/0001-forecast-drives-reorder-point.md)) and caching per-product results because one ARIMA grid search takes ~4 s ([ADR 0002](docs/adr/0002-persist-inventory-numbers-per-product.md)). Both are planned, not yet implemented: today the reorder numbers come from historical demand.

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
| GET / PUT / DELETE | `/api/products/{id}` | Read / update / delete one product |
| GET / POST | `/api/transactions` | Transaction log / record a stock-in or stock-out (updates stock atomically) |
| POST | `/api/sales/bulk` | Insert sales records as JSON (does not touch stock) |
| POST | `/api/sales/upload` | Import a sales CSV (`product_code,date,quantity`); deducts stock |
| GET | `/api/sales/{product_id}` | Raw daily sales for a product |
| GET | `/api/forecast/{product_id}` | ARIMA forecast + EOQ / Safety Stock / Reorder Point (needs ≥ 10 sales) |
| GET | `/api/dashboard` | KPIs and products at or below their Reorder Point |
| GET | `/api/analytics` | Sales trend, top products, value by category, stock health |

## Deployment

The backend ships as a Docker image ([`backend/Dockerfile`](backend/Dockerfile)), since statsmodels and SciPy need a full Python environment. With `SEED_DEMO_DATA=1` (set in the image) the API fills an empty database with mock data on startup, so every deploy or restart of the free-tier demo comes up with fresh data that ends yesterday.

1. **Backend on Render**: New → Blueprint → pick this repo. [`render.yaml`](render.yaml) defines the service.
2. **Frontend on Vercel**: import the repo, set *Root Directory* to `frontend`, and set the environment variable `VITE_API_URL` to the Render URL. [`frontend/vercel.json`](frontend/vercel.json) rewrites all paths to `index.html` for client-side routing.

## Project structure

```
backend/
  main.py            app, CORS, startup (schema + optional demo seed)
  db.py              schema, connections, per-request DbConnection dependency
  models.py          request bodies
  forecasting.py     ARIMA
  inventory.py       EOQ / Safety Stock / ROP
  routes/            one APIRouter per area
  scripts/           generate_mock_data, mock_low_stock, export_products
  tests/             pytest
  Dockerfile
frontend/src/
  app.jsx            routes
  pages/             one component per route
  components/        page pieces + shared ui/ building blocks
  lib/               pure, tested chart and formatting functions
  services/api.js    API client
docs/adr/            architecture decision records
GLOSSARY.md          domain vocabulary (English ↔ Thai)
```

## Authors

- **Naruebordee Boonma**
- **Yotwarit Ardnonla**

## License

MIT
