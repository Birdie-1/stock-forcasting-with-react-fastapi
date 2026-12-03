"""FastAPI entry point: builds the app and mounts the routers."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import init_db
from policies import start_warm_up
from routes import analytics, dashboard, forecast, products, sales, transactions


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if os.environ.get("SEED_DEMO_DATA") == "1":
        from scripts.generate_mock_data import seed_if_empty

        seed_if_empty()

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
    import logging

    import uvicorn

    logging.basicConfig(level=logging.INFO)

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
