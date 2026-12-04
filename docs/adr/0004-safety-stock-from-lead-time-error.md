# Size Safety Stock from the Forecast's error over the whole lead time

ADR 0001 sized Safety Stock as z × the model's daily forecast error × √lead time. That rule assumes each day's error is independent of the others. An ARIMA Forecast's errors are not: with AR terms, a day that sells more than forecast pulls the next days' actuals up too, and with differencing (d ≥ 1) every shock carries on to all later days. Over a lead time the errors therefore add up to more than √L daily errors, and the rule left Safety Stock too thin. Measured on the demo data, the Reorder Point covered the actual lead-time Demand in 93.3% of 60 backtest folds (56/60). In a larger check on independently simulated data (150 folds) it covered 91.3%, against a 95% target. The worst case was the raincoat (ARIMA (3,1,3), 14-day lead time), whose Safety Stock needed to be nearly twice as large.

We decided that the Forecast basis sizes Safety Stock from the standard deviation of the error in the total Forecast over the lead time (Forecast days 2 .. L+1, since today is skipped). `FittedModel.lead_time_std()` computes it exactly from the fitted model: each day's error is a weighted sum of the daily shocks (the model's MA(∞) weights, with differencing folded into the AR side), so the total's variance is the daily error variance × the sum of each shock's squared total weight. With no AR, MA or differencing this equals the old σ√L. The History basis keeps σ√L, because it has no model of how days relate.

## Considered

- **Simulate the model forward and take the 95th percentile of the lead-time total.** Gives the same spread (checked in the tests), but is random unless seeded and costs thousands of paths per policy. The closed form is exact and instant.
- **Keep σ√L and raise the service level to compensate.** Hides the cause, and the shortfall differs by product: none for a white-noise model, large for a differenced one.

## Consequences

- Safety Stock and the Reorder Point rise for products whose model has AR terms or differencing, most for long lead times. On the demo data the backtest's Reorder Point service level went from 93.3% to 95.0% (57/60).
- The API's `demand_std` is still the daily forecast error. It is no longer the σ in a σ√L formula, so the Safety Stock can't be recomputed from it by hand.
- The backtest now reports the Reorder Point's achieved service level, so a change to the forecasting code shows whether the policy still meets its target, not only whether the Forecast's error moved.
- Still not modelled: the Normal approximation for slow sellers, and yearly seasonality ARIMA can't see. On the independent 150-fold check the new rule reached 92.7%, still short of 95%.
