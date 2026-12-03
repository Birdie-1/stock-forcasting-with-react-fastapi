"""FastAPI entry point: builds the app and mounts the routers."""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import connection, init_db
from policies import start_warm_up
from routes import analytics, dashboard, forecast, products, sales, transactions

# uvicorn only configures its own loggers; this makes the app's (e.g. the warm-up timing) visible too.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if os.environ.get("SEED_DEMO_DATA") == "1":
        from scripts.demo_policies import load_policies
        from scripts.generate_mock_data import seed_if_empty

        if seed_if_empty():
            # Policies computed when the image was built (scripts/demo_policies.py), so the
            # warm-up below has nothing left to do instead of minutes of ARIMA on a small CPU.
            with connection() as conn:
                log.info("Loaded %d precomputed Inventory Policies", load_policies(conn))

    # Fill the Inventory Policy cache in the background (ADR 0002). POLICY_WARM_UP=0 turns it off.
    warm_up = None
    if os.environ.get("POLICY_WARM_UP", "1") != "0":
        warm_up = start_warm_up()
    yield
    if warm_up is not None:
        thread, stop = warm_up
        stop.set()  # finishes the Product it is on, then exits
        thread.join()


app = FastAPI(title="Inventory Forecasting System", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (products, transactions, sales, forecast, dashboard, analytics):
    app.include_router(module.router)


@app.get("/")
def root():
    return {"message": "Inventory Forecasting System API"}


if __name__ == "__main__":
    import uvicorn


    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
