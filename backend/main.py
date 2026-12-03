"""FastAPI entry point: builds the app and mounts the routers."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import init_db
from routes import analytics, dashboard, forecast, products, sales, transactions


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if os.environ.get("SEED_DEMO_DATA") == "1":
        from scripts.generate_mock_data import seed_if_empty

        seed_if_empty()
    yield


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
