# The Forecast drives the Inventory Policy

Originally the ARIMA Forecast was display-only and all reorder numbers came from historical averages, which contradicted the README's promise and ignored trend and seasonality. We decided that lead-time Demand is the sum of the Forecast over the lead time, and that Safety Stock uses the standard deviation of the fitted model's residuals (its daily forecast error) rather than the raw historical standard deviation, which would double-count variation the model already explains. EOQ's annual demand is the mean daily Forecast over a fixed Planning Horizon of `max(lead_time_days, 30)` days × 365. That horizon is deliberately independent of the forecast length the user picks on screen, so the Inventory Policy never shifts when someone changes a chart setting, and one cached policy per Product is enough.

## Consequences

- Safety Stock's σ√L rule was replaced by the model's error over the whole lead time (ADR 0004).
- When no Forecast is possible (fewer than 10 Sales, or every ARIMA fit fails), the Product falls back to the History basis (historical mean and standard deviation of daily Sales), and the API reports which **Policy Basis** was used so the UI can show it.
- With fewer than 2 Sales there is no Reorder Point at all; Stock Status can then only be Healthy or Out of Stock.
