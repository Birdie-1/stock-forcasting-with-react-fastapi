# System Architecture & Scope

This document outlines who the Stock Forecasting System is for, what it does, and how data moves through it. Domain terms (Product, Sale, Stock-out, Reorder Point …) follow [`GLOSSARY.md`](GLOSSARY.md).

## 1. Scope & Intended Users

The system is designed around two kinds of user. They describe **who uses which screens**, not access control: there is no login, and every screen is open to anyone who can reach the app.

### Warehouse Keeper (ผู้ดูแลคลังสินค้า)
Day-to-day operations and data entry.
*   **Product Management**: Add, edit, search and delete Products. A Product that already has Sales or transactions can't be deleted.
*   **Stock Movements**: Record Stock-in and Stock-out. Every Stock-out is also recorded as a Sale.
*   **Sales Import**: Upload a sales CSV (`product_code,date,quantity`) in one of two modes: *Record sales* (each row also takes stock out) or *Sales Backfill* (history only, stock untouched). The whole file is validated first; one bad row and nothing is imported.
*   **Forecast Review**: Check a Product's demand Forecast and its Inventory Policy (EOQ, Safety Stock, Reorder Point).
*   **Stock Monitoring**: See each Product's On-hand Stock and Stock Status, and its movement history in the transaction log.

### Warehouse Manager (ผู้จัดการคลังสินค้า)
Monitoring and decisions.
*   **Inventory Overview**: Total stock value and how many Products are Out of Stock, need a Reorder, or are Healthy.
*   **Replenishment**: The list of Products to order now, with the recommended quantity (EOQ).
*   **Demand Analysis**: Forecast trends with confidence intervals, the cost curve behind EOQ, and a simulation of stock over time.
*   **Performance Tracking**: Sales trends, best sellers, stock value by category, and Inventory Turnover over the last 365 Shop Days.

---

## 2. Context Diagram

How the two users and the sales CSV interact with the system.

```mermaid
graph TD
    Keeper([Warehouse Keeper])
    Manager([Warehouse Manager])
    System[["Stock Forecasting System"]]
    CSV[Sales Data CSV]

    %% Keeper Interactions
    Keeper -- "Product Data (CRUD)" --> System
    Keeper -- "Stock-in / Stock-out" --> System
    Keeper -- "Sales Import (Record / Backfill)" --> System
    System -- "Stock Status, Forecasts & Inventory Policies" --> Keeper

    %% Manager Interactions
    Manager -- "Open Dashboard & Analytics" --> System
    System -- "KPIs & Reorder List" --> Manager
    System -- "Forecast Trends & Charts" --> Manager

    %% External Data
    CSV -- "Historical Sales" --> System
```

---

## 3. Data Flow Diagram (DFD) Level 0

The internal processes, the data stores behind them, and which user each one serves.

```mermaid
graph TD
    %% Entities
    Keeper([Warehouse Keeper])
    Manager([Warehouse Manager])
    CSV[Sales Data CSV]

    %% Processes
    P1[1.0 Manage Products]
    P2[2.0 Record Stock Movements]
    P3[3.0 Import Sales]
    P4[4.0 Compute Inventory Policies]
    P5[5.0 Provide Dashboard & Analytics]
    P6[6.0 Search & Filter]

    %% Data Stores
    DS1[(D1: Products)]
    DS2[(D2: Sales History)]
    DS3[(D3: Transactions)]
    DS4[(D4: Inventory Policies & Forecasts)]

    %% Keeper Flows
    Keeper -- "Add / Edit / Delete Product" --> P1
    P1 -- "Product Details & Stock Status" --> Keeper
    P1 -- "Save Product" --> DS1
    P1 -- "Cost or lead time changed: mark stale" --> DS4

    Keeper -- "Stock-in / Stock-out" --> P2
    P2 -- "New On-hand Stock" --> Keeper
    P2 -- "Log Movement" --> DS3
    P2 -- "Update On-hand Stock" --> DS1
    P2 -- "Stock-out = Sale" --> DS2
    P2 -- "Mark stale" --> DS4

    CSV -- "Sales File" --> P3
    Keeper -- "Choose Mode & Upload" --> P3
    P3 -- "Store Sales" --> DS2
    P3 -- "Record mode: Stock-outs" --> DS3
    P3 -- "Record mode: Deduct Stock" --> DS1
    P3 -- "Mark stale" --> DS4

    Keeper -- "Open Forecast" --> P4
    P4 -- "Forecast & Inventory Policy" --> Keeper

    Keeper -- "Search Criteria" --> P6
    P6 -- "Search Results" --> Keeper

    %% Manager Flows
    Manager -- "View Overview / KPIs" --> P5
    P5 -- "Charts, Reorder List & Turnover" --> Manager

    %% Internal Data Flows
    DS1 -- "Cost Inputs & Lead Time" --> P4
    DS2 -- "Daily Demand" --> P4
    P4 -- "Fresh Policy & Forecast" --> DS4
    DS4 -- "Cached Policy & Forecast" --> P4

    DS1 -- "On-hand Stock & Value" --> P5
    DS4 -- "Reorder Points" --> P5
    DS2 -- "Sales Trends" --> P5
    DS3 -- "Recent Activity" --> P5

    DS1 -- "Product Info" --> P6
    DS3 -- "Transaction Log" --> P6
```

### Process Descriptions

1.  **1.0 Manage Products**: The Keeper maintains Product master data: unit cost, ordering cost, holding cost %, lead time and On-hand Stock. Changing a cost input or the lead time marks the Product's cached Inventory Policy stale. Deleting is refused once the Product has Sales or transactions.
2.  **2.0 Record Stock Movements**: The Keeper records Stock-in and Stock-out, and On-hand Stock is updated in the same database transaction. A Stock-out larger than On-hand Stock is rejected. Every Stock-out is also written to Sales History on today's Shop Day (Asia/Bangkok), which is how the forecast learns from day-to-day use.
3.  **3.0 Import Sales**: The Keeper uploads a CSV and picks a mode. *Record sales* writes a Sale, a Stock-out and a stock deduction per row, and refuses any file that would take a Product below zero. *Sales Backfill* writes Sales only. Rows are validated before anything is written (unknown product code, a date that is malformed or in the future, a quantity below 1), so a file is imported completely or not at all.
4.  **4.0 Compute Inventory Policies**: For each Product, fits ARIMA to its daily Demand (orders chosen by AIC grid search) and derives the Inventory Policy from the Forecast: Reorder Point = Forecast summed over the lead time + Safety Stock, Safety Stock from the model's forecast error, EOQ from the Forecast's average over the Planning Horizon. With fewer than 10 Sales it falls back to historical averages, and the Policy Basis says which was used ([ADR 0001](docs/adr/0001-forecast-drives-reorder-point.md)). Results are cached in D4 and recomputed only when marked stale or when a new Shop Day of data exists ([ADR 0002](docs/adr/0002-persist-inventory-numbers-per-product.md)).
5.  **5.0 Provide Dashboard & Analytics**: Combines Products, Sales, transactions and cached policies into one Stock Status per Product (Out of Stock > Reorder > Healthy), the reorder list with EOQ, sales trends, best sellers, value by category and Inventory Turnover.
6.  **6.0 Search & Filter**: Product search by code, name or category, and the transaction log filtered by Product.
