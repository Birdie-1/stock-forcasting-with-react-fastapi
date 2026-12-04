# Precompute the demo's policies per upcoming day, and fall back to the saved ARIMA order

The demo seed used to repeat the same daily quantities, shifted so the last Sale was yesterday. One precomputed policy file, built with the Docker image, therefore matched every later cold start. When the seed became a minimart that follows the real calendar (weekends, seasons, school holidays, paydays), the quantities started changing with the day the data is generated. A file built on Monday no longer matched a container that seeded itself on Thursday. The free instance would then have run 15 ARIMA grid searches on 0.15 CPU, which takes many minutes.

We decided that the image build seeds the data for each of the next 30 days and saves every Product's policy and Forecast for each of them, keyed by the existing input fingerprint. The first day runs the full AIC grid search and the other 29 reuse the order it chose. At startup a matching variant is loaded with no ARIMA at all. When nothing matches (the image is older than 30 days, or the data changed), the policy is recomputed from the current data but fits only the saved order. That is one fit instead of about 15, with the grid search as a fallback if the order gives no usable fit.

Measured in Docker limited to 0.15 CPU: startup with a matching variant seeds and loads 15 policies in about 4.5 s; the refit fallback takes about 85 s. The build takes about 2 minutes longer and the file is about 4 MB.

## Considered

- **Keep repeating the same quantities.** Fast, but the weekend bump and the seasons would land on different weekdays and months depending on the day. A hot-season peak drawn in August undermines a demo meant to look like a real shop.
- **Refit the saved order on every start, with no per-day variants.** Simpler, but every cold start would take about 1.5 minutes instead of about 25 s.
- **Reuse the saved order in production too.** Rejected. ADR 0001 has each recomputation run the full grid search, and real data can drift to a different best order. The saved order is only a shortcut for the demo seed, whose structure doesn't change.

## Consequences

- A policy is still never loaded for data it wasn't computed from. The fingerprint check is unchanged, and the fallback computes from the current data.
- Within 30 days of a deploy, a policy may come from the build day's ARIMA order rather than a fresh grid search on that day's data. The order is chosen on nearly the same 3 years of data, so the difference is small.
- Redeploying (any push to `main`) resets the 30-day window.
