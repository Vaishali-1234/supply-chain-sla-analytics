# Power BI Star Schema Setup & DAX Measure Library

This guide lets you load the Power BI-ready CSVs (`data/powerbi/*.csv`) into **Power BI Desktop** in ~10 minutes and build an interactive `.pbix` report on top of the exact same Star Schema used in SQLite and Python.

---

## 1. Star Schema Data Model (Relationships)

Import all 7 CSVs from `data/powerbi/` via **Get Data → Text/CSV**:

| From (Dimension `1`) | Column | To (Fact `*`) | Column | Cardinality | Cross-Filter |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `dim_calendar` | `date_key` | `fact_shipments` | `order_date_key` | `1 : *` | Single |
| `dim_warehouses` | `warehouse_id` | `fact_shipments` | `warehouse_id` | `1 : *` | Single |
| `dim_carriers` | `carrier_id` | `fact_shipments` | `carrier_id` | `1 : *` | Single |
| `dim_suppliers` | `supplier_id` | `fact_shipments` | `supplier_id` | `1 : *` | Single |
| `dim_products` | `product_id` | `fact_shipments` | `product_id` | `1 : *` | Single |
| `dim_warehouses` | `warehouse_id` | `fact_inventory_monthly` | `warehouse_id` | `1 : *` | Single |
| `dim_products` | `product_id` | `fact_inventory_monthly` | `product_id` | `1 : *` | Single |

> **Tip:** Keep `dim_calendar` sorted chronologically by setting `month_name` → **Sort by Column** → `month_num`, and `year_month` as your axis for time trends.

---

## 2. Core DAX Measures (Copy-Paste into a `_Measures` Table)

```dax
Total Shipments =
COUNTROWS(fact_shipments)

Total Revenue (INR) =
SUM(fact_shipments[revenue_inr])

Total Freight Cost (INR) =
SUM(fact_shipments[freight_cost_inr])

Total SLA Penalties (INR) =
SUM(fact_shipments[sla_penalty_inr])

On-Time % =
DIVIDE(
    CALCULATE(COUNTROWS(fact_shipments), fact_shipments[is_on_time] = 1),
    [Total Shipments],
    0
)

In-Full % =
DIVIDE(
    CALCULATE(COUNTROWS(fact_shipments), fact_shipments[is_in_full] = 1),
    [Total Shipments],
    0
)

OTIF % =
DIVIDE(
    CALCULATE(COUNTROWS(fact_shipments), fact_shipments[is_otif] = 1),
    [Total Shipments],
    0
)

SLA Breach % =
1 - [On-Time %]

Avg Delay Days (Late Orders) =
CALCULATE(
    AVERAGE(fact_shipments[delay_days]),
    fact_shipments[is_on_time] = 0
)

OTIF % Previous Month =
CALCULATE(
    [OTIF %],
    DATEADD(dim_calendar[full_date], -1, MONTH)
)
```

> **Note on `dim_calendar` Time Intelligence:** In Power BI, convert `dim_calendar[full_date]` to **Date** type and mark `dim_calendar` as your **Date Table** (`Table tools → Mark as date table → full_date`). Then use `DATEADD(dim_calendar[full_date], -1, MONTH)` for MoM comparisons:

```dax
OTIF % MoM Change (pts) =
VAR CurrOTIF = [OTIF %]
VAR PrevOTIF =
    CALCULATE(
        [OTIF %],
        DATEADD(dim_calendar[full_date], -1, MONTH)
    )
RETURN
IF(NOT ISBLANK(PrevOTIF), (CurrOTIF - PrevOTIF) * 100, BLANK())

Rolling 3M OTIF % =
AVERAGEX(
    DATESINPERIOD(dim_calendar[full_date], LASTDATE(dim_calendar[full_date]), -3, MONTH),
    [OTIF %]
)

Total Carrying Cost (INR) =
SUM(fact_inventory_monthly[monthly_carrying_cost_inr])

Dead Stock Alerts =
CALCULATE(
    COUNTROWS(fact_inventory_monthly),
    fact_inventory_monthly[dead_stock_flag] = 1
)
```

---

## 3. Recommended 3-Page Power BI Report Layout
1. **Page 1 — Executive OTIF Overview:** 4 KPI cards (`Total Shipments`, `OTIF %`, `Total SLA Penalties`, `Total Carrying Cost`), Line & Clustered Column chart (`year_month` vs `OTIF %` + `SLA Penalties`), Slicers for `year`, `region`, `priority_level`.
2. **Page 2 — Carrier & Lane Bottlenecks:** Matrix visual (`dim_warehouses[city]` on rows, `dim_carriers[carrier_name]` on columns, `SLA Breach %` with red-amber-green conditional formatting) + Scatter plot (`Total Shipments` vs `SLA Breach %`).
3. **Page 3 — ABC-XYZ Inventory & Supplier Risk:** Load `outputs/abc_xyz_optimization.csv` as an enrichment table linked `1:1` to `dim_products[product_id]` to visualize a 3×3 `abc_class × xyz_class` matrix and `potential_annual_carrying_savings_inr`.
