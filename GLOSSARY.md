# Inventory Forecasting

Tracks stock for a shop's products, records what sells, forecasts future demand, and tells the user when and how much to reorder.

Canonical terms are English. The Thai label is what the user sees in the UI.

## Stock movement

**Product**:
A distinct item the shop stocks and sells, identified by its product code.
Thai: สินค้า
_Avoid_: Item, SKU

**On-hand Stock**:
The quantity of a Product physically held right now.
Thai: สต๊อกคงเหลือ
_Avoid_: Current stock, inventory level

**Stock-in**:
A movement that increases On-hand Stock, such as receiving a delivery.
Thai: รับเข้า
_Avoid_: Receipt, inbound

**Stock-out**:
A movement that decreases On-hand Stock. Every Stock-out is a Sale; there is no other kind of outflow (no breakage, spoilage, or supplier returns).
Thai: จ่ายออก
_Avoid_: Outbound, withdrawal

**Sale**:
A quantity of a Product sold on a given Shop Day. Every Stock-out is a Sale, and a Sale has a matching Stock-out on the same Shop Day unless it was backfilled.
Thai: ยอดขาย
_Avoid_: Order, sales record

**Sales Backfill**:
Sales recorded after the fact with no Stock-out, because the On-hand Stock count already reflects them. Used to load sales history.
_Avoid_: Import (unqualified), historical upload

**Shop Day**:
A calendar day in the shop's timezone (Asia/Bangkok). Every date-level idea (a Sale's date, "today", "the last 30 days") is a Shop Day.
_Avoid_: Date (unqualified), UTC day

## Demand and planning

**Demand**:
How much of a Product customers buy per Shop Day, as evidenced by its Sales. A complete Shop Day (up to yesterday) with no Sales counts as zero Demand; today is still in progress, so its Sales count from tomorrow.
_Avoid_: Usage, consumption

**Forecast**:
The projected Demand for a Product for each Shop Day starting tomorrow, derived from its Demand up to yesterday, the last complete Shop Day.
Thai: พยากรณ์
_Avoid_: Prediction, projection

**Planning Horizon**:
The fixed number of upcoming Shop Days whose Forecast feeds the Inventory Policy: the lead time or 30 days, whichever is longer. It does not depend on how far ahead a user chooses to view the Forecast.
Thai: ช่วงวางแผน
_Avoid_: Forecast period, forecast window

**Inventory Policy**:
A Product's Reorder Point, Safety Stock and EOQ, taken together with the Policy Basis they were derived from. Each quantity is a whole unit, rounded up.
_Avoid_: Metrics, inventory metrics, reorder numbers

**Inventory Turnover**:
How many times a year the shop sells through its stock: the cost of Sales over the last 365 Shop Days divided by the current value of On-hand Stock (current value stands in for average value, which is not tracked).
_Avoid_: Turn rate, turnover ratio

**Reorder Point**:
The On-hand Stock level at or below which a new order should be placed: the Demand expected during the lead time plus Safety Stock.
Thai: จุดสั่งซื้อ (ROP)
_Avoid_: ROP (in prose), trigger level, minimum stock

**Safety Stock**:
The buffer of On-hand Stock held to absorb Demand that runs higher than expected during the lead time.
Thai: Safety Stock
_Avoid_: Buffer stock, reserve

**Policy Basis**:
Which evidence a Product's Reorder Point, Safety Stock and EOQ were derived from: **Forecast** when one exists, otherwise **History** (plain averages of past Sales).
_Avoid_: Method, mode

**EOQ**:
The order quantity that minimises the combined yearly cost of ordering and holding a Product.
Thai: ปริมาณสั่งซื้อที่เหมาะสม
_Avoid_: Recommended order, order size

## Stock Status

**Stock Status**:
The single classification of a Product's stock position, shared by every screen. Exactly one of the values below, checked in this order.
_Avoid_: Stock health, low stock

**Out of Stock**:
On-hand Stock is zero or less. Takes precedence over every other status.
Thai: หมดสต๊อก

**Reorder**:
On-hand Stock is above zero but at or below the Reorder Point.
Thai: ต้องสั่งซื้อ
_Avoid_: Low stock, nearly out (ใกล้หมด)

**Healthy**:
Any Product that is neither Out of Stock nor Reorder, including a Product with no Sales yet.
Thai: ปกติ
_Avoid_: Normal, OK
