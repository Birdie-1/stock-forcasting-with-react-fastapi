FROM python:3.12-slim

# One BLAS thread: on a fractional CPU (0.15 on Render's free plan) numpy's thread pool
# fights the CPU quota and one ARIMA fit took ~7x longer than single-threaded.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Compute the demo's Inventory Policies now, on the build machine, instead of at every
# cold start: 15 ARIMA grid searches take ~1 min here but many minutes on the free
# instance's 0.15 CPU. The seed follows the calendar, so this covers each of the next
# 30 days (~2 min); startup loads the matching day after seeding (see scripts/demo_policies.py).
RUN python -m scripts.demo_policies

# The demo database lives inside the container: every deploy or restart starts
# from fresh mock data whose sales end yesterday.
ENV INVENTORY_DB=/tmp/inventory.db \
    SEED_DEMO_DATA=1 \
    PORT=8000

EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
