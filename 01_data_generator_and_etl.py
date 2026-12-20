"""
01_data_generator_and_etl.py
----------------------------
Generates realistic enterprise supply chain raw staging data (with intentional
data-quality imperfections), executes a clean ETL pipeline, builds a Star Schema
for Power BI (CSV exports), and loads an indexed SQLite Data Warehouse.
"""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PBI_DIR = BASE_DIR / "data" / "powerbi"
DB_PATH = BASE_DIR / "data" / "supply_chain_dw.db"


def ensure_dirs() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PBI_DIR.mkdir(parents=True, exist_ok=True)


def build_dimensions() -> dict[str, pd.DataFrame]:
    # 1. Calendar dimension: 2025-01-01 to 2026-12-31 (24 months)
    dates = pd.date_range("2025-01-01", "2026-12-31", freq="D")
    dim_calendar = pd.DataFrame(
        {
            "date_key": dates.strftime("%Y%m%d").astype(int),
            "full_date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": "Q" + dates.quarter.astype(str),
            "month_num": dates.month,
            "month_name": dates.strftime("%b"),
            "year_month": dates.strftime("%Y-%m"),
            "week_of_year": dates.isocalendar().week.astype(int),
            "day_name": dates.strftime("%a"),
            "is_weekend": dates.dayofweek.isin([5, 6]).astype(int),
            # Peak seasons: Oct-Dec festive/Q4 surge & Jul-Aug monsoon logistics pressure
            "is_peak_season": dates.month.isin([10, 11, 12]).astype(int),
            "is_monsoon_season": dates.month.isin([7, 8, 9]).astype(int),
        }
    )

    # 2. Warehouses (6 Indian enterprise regional fulfillment hubs)
    dim_warehouses = pd.DataFrame(
        [
            ("WH-BLR", "Bengaluru South Hub", "South", "Bengaluru", "Karnataka", 95000, 1450000),
            ("WH-HYD", "Hyderabad Central Hub", "South", "Hyderabad", "Telangana", 78000, 1180000),
            ("WH-MUM", "Mumbai Bhiwandi Hub", "West", "Mumbai", "Maharashtra", 110000, 1720000),
            ("WH-DEL", "Delhi-NCR Gurugram Hub", "North", "Gurugram", "Haryana", 105000, 1650000),
            ("WH-PUN", "Pune Chakan Hub", "West", "Pune", "Maharashtra", 65000, 960000),
            ("WH-CHE", "Chennai Sriperumbudur Hub", "South", "Chennai", "Tamil Nadu", 72000, 1080000),
        ],
        columns=[
            "warehouse_id",
            "warehouse_name",
            "region",
            "city",
            "state",
            "capacity_units",
            "monthly_fixed_cost_inr",
        ],
    )

    # 3. Carriers (5 logistics partners with distinct cost/SLA profiles)
    dim_carriers = pd.DataFrame(
        [
            ("CR-01", "BlueDart Enterprise", "Air & Priority", 42.0, 2, 1800),
            ("CR-02", "Delhivery Freight", "Express Surface", 24.0, 4, 1200),
            ("CR-03", "SwiftHaul Logistics", "Standard Surface", 17.5, 5, 1100),
            ("CR-04", "SafeXpress Cargo", "Managed Surface", 21.0, 4, 1250),
            ("CR-05", "MetroRail Parcel", "Multimodal Rail", 15.0, 6, 950),
        ],
        columns=[
            "carrier_id",
            "carrier_name",
            "service_tier",
            "base_cost_per_kg_inr",
            "contract_sla_days",
            "penalty_per_late_order_inr",
        ],
    )

    # 4. Suppliers (12 suppliers across tiers with realistic lead-time reliability)
    supplier_rows = [
        ("SUP-01", "Apex Industrial Components", "West India", "Tier-1", 4, 0.94),
        ("SUP-02", "Deccan Precision Tech", "South India", "Tier-1", 3, 0.96),
        ("SUP-03", "Vanguard Packaging Corp", "North India", "Tier-1", 5, 0.91),
        ("SUP-04", "Kaveri Polymers Ltd", "South India", "Tier-2", 6, 0.84),
        ("SUP-05", "Zenith Electronics Supply", "East Asia Import", "Tier-1", 9, 0.88),
        ("SUP-06", "Bharat Fasteners & Alloys", "West India", "Tier-2", 7, 0.77),
        ("SUP-07", "Indus Automation Parts", "North India", "Tier-1", 4, 0.93),
        ("SUP-08", "Narmada Chemical Inputs", "Central India", "Tier-2", 8, 0.74),
        ("SUP-09", "Surya Consumer Goods", "West India", "Tier-1", 4, 0.92),
        ("SUP-10", "Eastern Port Imports", "Port Gateway", "Tier-2", 10, 0.71),
        ("SUP-11", "Trident Medical & Lab", "South India", "Tier-1", 5, 0.95),
        ("SUP-12", "Metro Hardware Distributors", "North India", "Tier-2", 6, 0.80),
    ]
    dim_suppliers = pd.DataFrame(
        supplier_rows,
        columns=[
            "supplier_id",
            "supplier_name",
            "source_region",
            "supplier_tier",
            "contracted_lead_days",
            "reliability_score",
        ],
    )

    # 5. Products (150 SKUs across 5 enterprise categories with Pareto value spread)
    categories = [
        ("Industrial Spare Parts", (1800, 14500), (1.2, 18.0), 0.22),
        ("IT & Networking Hardware", (3500, 28000), (0.8, 12.0), 0.25),
        ("Packaging & Consumables", (180, 1400), (0.5, 8.5), 0.16),
        ("Electrical & Automation", (1200, 9800), (1.0, 14.0), 0.20),
        ("Healthcare & Lab Supplies", (900, 8200), (0.4, 6.0), 0.24),
    ]
    product_rows = []
    sku_counter = 1
    for cat_idx, (cat_name, cost_rng, wt_rng, hold_rate) in enumerate(categories):
        for i in range(30):
            # Log-normal multiplier creates realistic Pareto 80/20 value skew
            pareto_factor = np.clip(rng.lognormal(mean=-0.2, sigma=0.75), 0.25, 4.5)
            base_cost = rng.uniform(*cost_rng) * (0.45 + 0.35 * pareto_factor)
            unit_cost = round(float(base_cost), 2)
            margin = rng.uniform(1.18, 1.48)
            unit_price = round(unit_cost * margin, 2)
            weight = round(float(rng.uniform(*wt_rng)), 2)
            demand_profile = rng.choice(["Stable", "Seasonal", "Erratic"], p=[0.45, 0.35, 0.20])
            prod_id = f"PRD-{sku_counter:03d}"
            sku_code = f"SKU-{cat_idx+1}{i+1:02d}-{cat_name[:3].upper()}"
            product_rows.append(
                (
                    prod_id,
                    sku_code,
                    f"{cat_name.split()[0]} Unit {sku_counter:03d}",
                    cat_name,
                    unit_cost,
                    unit_price,
                    weight,
                    hold_rate,
                    demand_profile,
                    f"SUP-{rng.integers(1, 13):02d}",
                )
            )
            sku_counter += 1

    dim_products = pd.DataFrame(
        product_rows,
        columns=[
            "product_id",
            "sku_code",
            "product_name",
            "category",
            "unit_cost_inr",
            "unit_price_inr",
            "weight_kg",
            "holding_cost_rate_annual",
            "demand_profile",
            "primary_supplier_id",
        ],
    )

    return {
        "dim_calendar": dim_calendar,
        "dim_warehouses": dim_warehouses,
        "dim_carriers": dim_carriers,
        "dim_suppliers": dim_suppliers,
        "dim_products": dim_products,
    }


def generate_raw_shipments(dims: dict[str, pd.DataFrame], n_orders: int = 34000) -> pd.DataFrame:
    cal = dims["dim_calendar"]
    wh = dims["dim_warehouses"]
    cr = dims["dim_carriers"]
    sup = dims["dim_suppliers"].set_index("supplier_id")
    prd = dims["dim_products"]

    # Order dates weighted slightly upward in 2026 and Q4 peak months
    weights = np.where(cal["year"] == 2026, 1.15, 1.0) * np.where(cal["is_peak_season"] == 1, 1.35, 1.0)
    weights = weights / weights.sum()
    chosen_dates = rng.choice(cal["full_date"].values, size=n_orders, p=weights)
    order_dt = pd.to_datetime(chosen_dates)

    # Product popularity (Pareto weights: top 20% SKUs get ~65% of order volume)
    sku_ranks = np.arange(1, len(prd) + 1)
    sku_probs = 1.0 / np.power(sku_ranks, 0.85)
    sku_probs = sku_probs / sku_probs.sum()
    prd_idx = rng.choice(len(prd), size=n_orders, p=sku_probs)
    prd_sample = prd.iloc[prd_idx].reset_index(drop=True)

    wh_probs = np.array([0.21, 0.15, 0.22, 0.20, 0.10, 0.12])
    wh_idx = rng.choice(len(wh), size=n_orders, p=wh_probs)
    wh_sample = wh.iloc[wh_idx].reset_index(drop=True)

    # Carrier assignment varies somewhat by warehouse
    cr_probs = np.array([0.18, 0.26, 0.24, 0.20, 0.12])
    cr_idx = rng.choice(len(cr), size=n_orders, p=cr_probs)
    cr_sample = cr.iloc[cr_idx].reset_index(drop=True)

    priority = rng.choice(["Critical", "High", "Standard"], size=n_orders, p=[0.14, 0.34, 0.52])
    shipment_mode = np.where(
        cr_sample["carrier_id"] == "CR-01",
        "Air",
        np.where(cr_sample["carrier_id"] == "CR-05", "Rail", "Road"),
    )

    distance_km = rng.integers(120, 2150, size=n_orders)
    # Order quantity depends on demand profile
    base_qty = np.where(
        prd_sample["demand_profile"] == "Stable",
        rng.poisson(18, size=n_orders) + 4,
        np.where(
            prd_sample["demand_profile"] == "Seasonal",
            rng.poisson(24, size=n_orders) + 2,
            rng.gamma(shape=1.3, scale=18.0, size=n_orders).astype(int) + 1,
        ),
    )
    # Peak season boosts order quantity by ~20%
    is_peak = order_dt.month.isin([10, 11, 12])
    is_monsoon = order_dt.month.isin([7, 8, 9])
    order_qty = np.maximum(1, (base_qty * np.where(is_peak, 1.22, 1.0)).astype(int))

    # Supplier fulfillment reliability drives In-Full %
    sup_ids = prd_sample["primary_supplier_id"].values
    sup_rel = sup.loc[sup_ids, "reliability_score"].values
    sup_contract_lead = sup.loc[sup_ids, "contracted_lead_days"].values

    # Actual supplier lead time & stock availability
    supplier_delay = rng.normal(
        loc=np.where(sup_rel < 0.82, 2.1, 0.3),
        scale=np.where(sup_rel < 0.82, 1.9, 0.8),
        size=n_orders,
    )
    supplier_lead_days = np.maximum(1, np.round(sup_contract_lead + supplier_delay).astype(int))

    # Partial-fill probability higher when supplier reliability is low or demand is erratic
    short_prob = np.clip(
        (1.0 - sup_rel) * 0.72
        + np.where(prd_sample["demand_profile"] == "Erratic", 0.06, 0.0)
        + np.where(is_peak, 0.04, 0.0),
        0.02,
        0.38,
    )
    is_short = rng.random(n_orders) < short_prob
    fill_ratio = np.where(is_short, rng.uniform(0.62, 0.94, size=n_orders), 1.0)
    shipped_qty = np.maximum(1, np.floor(order_qty * fill_ratio).astype(int))
    shipped_qty = np.where(is_short & (shipped_qty == order_qty) & (order_qty > 1), order_qty - 1, shipped_qty)

    # Carrier transit days: combine distance + carrier efficiency + injected bottlenecks!
    contract_sla = cr_sample["contract_sla_days"].values
    base_transit = contract_sla * 0.48 + (distance_km / 2400.0)

    # Injected Bottlenecks (realistic domain patterns to discover):
    # 1) SwiftHaul Logistics (CR-03) on Delhi & Mumbai hubs struggles with congestion
    swifthaul_bottleneck = (
        (cr_sample["carrier_id"] == "CR-03") & (wh_sample["warehouse_id"].isin(["WH-DEL", "WH-MUM"]))
    )
    # 2) MetroRail Parcel (CR-05) slows down during Monsoon (Jul-Sep)
    monsoon_rail = (cr_sample["carrier_id"] == "CR-05") & is_monsoon
    # 3) Weather disruption flag
    weather_flag = (
        rng.random(n_orders)
        < np.where(is_monsoon, 0.16, np.where(is_peak & (wh_sample["warehouse_id"] == "WH-DEL"), 0.11, 0.03))
    )

    transit_noise = rng.normal(loc=0.0, scale=0.65, size=n_orders)
    extra_delay = (
        np.where(swifthaul_bottleneck, rng.uniform(2.4, 4.4, size=n_orders), 0.0)
        + np.where(monsoon_rail, rng.uniform(2.2, 4.0, size=n_orders), 0.0)
        + np.where(weather_flag, rng.uniform(1.5, 3.2, size=n_orders), 0.0)
        + np.where(is_peak, rng.uniform(0.5, 1.6, size=n_orders), 0.0)
        + np.where(priority == "Critical", -0.5, 0.0)
        + np.where(sup_rel < 0.80, rng.uniform(0.5, 1.6, size=n_orders), 0.0)
    )

    actual_transit_days = np.maximum(1, np.round(base_transit + transit_noise + extra_delay).astype(int))
    promised_date = order_dt + pd.to_timedelta(contract_sla, unit="D")
    actual_date = order_dt + pd.to_timedelta(actual_transit_days, unit="D")

    freight_cost = np.round(
        shipped_qty * prd_sample["weight_kg"].values * cr_sample["base_cost_per_kg_inr"].values
        * (0.65 + distance_km / 2600.0)
        * np.where(priority == "Critical", 1.25, 1.0),
        2,
    )

    raw_df = pd.DataFrame(
        {
            "shipment_id": [f"SHP-{i+100001}" for i in range(n_orders)],
            "order_id": [f"ORD-{i+500001}" for i in range(n_orders)],
            "order_date": order_dt.strftime("%Y-%m-%d"),
            "promised_delivery_date": promised_date.strftime("%Y-%m-%d"),
            "actual_delivery_date": actual_date.strftime("%Y-%m-%d"),
            "warehouse_id": wh_sample["warehouse_id"].values,
            "carrier_id": cr_sample["carrier_id"].values,
            "carrier_name_raw": cr_sample["carrier_name"].values,
            "supplier_id": sup_ids,
            "product_id": prd_sample["product_id"].values,
            "priority_level": priority,
            "shipment_mode": shipment_mode,
            "distance_km": distance_km,
            "order_qty": order_qty,
            "shipped_qty": shipped_qty,
            "supplier_lead_days": supplier_lead_days,
            "freight_cost_inr": freight_cost,
            "weather_disruption_flag": weather_flag.astype(int),
        }
    )

    # Inject realistic raw data imperfections (~1.2% rows) for ETL cleaning demonstration
    dirty_df = raw_df.copy()
    # 1) Trailing/lowercase carrier names on 250 rows
    messy_idx = rng.choice(len(dirty_df), size=250, replace=False)
    dirty_df.loc[messy_idx, "carrier_name_raw"] = dirty_df.loc[messy_idx, "carrier_name_raw"].str.lower() + "  "
    # 2) Duplicate 180 shipment rows
    dup_rows = dirty_df.sample(n=180, random_state=SEED)
    dirty_df = pd.concat([dirty_df, dup_rows], ignore_index=True)
    # 3) 45 corrupted negative/zero order quantities
    bad_qty_idx = rng.choice(len(dirty_df), size=45, replace=False)
    dirty_df.loc[bad_qty_idx, "order_qty"] = rng.choice([-3, 0], size=45)
    # 4) 60 rows missing actual_delivery_date (cancelled / stuck orders)
    null_dt_idx = rng.choice(len(dirty_df), size=60, replace=False)
    dirty_df.loc[null_dt_idx, "actual_delivery_date"] = np.nan

    return dirty_df


def run_etl_pipeline(raw_df: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    raw_count = len(raw_df)

    # Step 1: Deduplicate on shipment_id
    df = raw_df.drop_duplicates(subset=["shipment_id"], keep="first").copy()
    dups_removed = raw_count - len(df)

    # Step 2: Standardize text fields
    df["carrier_name_clean"] = df["carrier_name_raw"].astype(str).str.strip().str.title()

    # Step 3: Remove invalid quantities (order_qty <= 0)
    invalid_qty_mask = df["order_qty"].isna() | (df["order_qty"] <= 0)
    invalid_qty_removed = int(invalid_qty_mask.sum())
    df = df.loc[~invalid_qty_mask].copy()

    # Step 4: Handle missing delivery dates (mark as 'Cancelled/Unfulfilled' & drop from delivered SLA calc or flag)
    missing_dt_mask = df["actual_delivery_date"].isna()
    missing_dates_removed = int(missing_dt_mask.sum())
    df = df.loc[~missing_dt_mask].copy()

    # Step 5: Parse dates & join dimension attributes for business KPIs
    for col in ["order_date", "promised_delivery_date", "actual_delivery_date"]:
        df[col] = pd.to_datetime(df[col])

    prd = dims["dim_products"][["product_id", "unit_cost_inr", "unit_price_inr", "weight_kg"]]
    cr = dims["dim_carriers"][["carrier_id", "contract_sla_days", "penalty_per_late_order_inr"]]
    cal = dims["dim_calendar"][["full_date", "is_peak_season", "is_monsoon_season"]]

    df = df.merge(prd, on="product_id", how="left")
    df = df.merge(cr, on="carrier_id", how="left")
    df = df.merge(cal, left_on=df["order_date"].dt.strftime("%Y-%m-%d"), right_on="full_date", how="left")

    df["transit_days"] = (df["actual_delivery_date"] - df["order_date"]).dt.days
    df["delay_days"] = np.maximum(0, (df["actual_delivery_date"] - df["promised_delivery_date"]).dt.days)
    df["is_on_time"] = (df["actual_delivery_date"] <= df["promised_delivery_date"]).astype(int)
    df["is_in_full"] = (df["shipped_qty"] >= df["order_qty"]).astype(int)
    df["is_otif"] = ((df["is_on_time"] == 1) & (df["is_in_full"] == 1)).astype(int)
    df["fill_rate_pct"] = np.round((df["shipped_qty"] / df["order_qty"]) * 100.0, 2)
    df["revenue_inr"] = np.round(df["shipped_qty"] * df["unit_price_inr"], 2)
    df["cogs_inr"] = np.round(df["shipped_qty"] * df["unit_cost_inr"], 2)
    df["sla_penalty_inr"] = np.where(df["is_on_time"] == 0, df["penalty_per_late_order_inr"], 0.0)
    df["order_status"] = np.where(
        df["is_otif"] == 1,
        "OTIF",
        np.where(
            (df["is_on_time"] == 0) & (df["is_in_full"] == 0),
            "Late & Short",
            np.where(df["is_on_time"] == 0, "Late", "Short Shipped"),
        ),
    )

    df["order_date_key"] = df["order_date"].dt.strftime("%Y%m%d").astype(int)
    df["promised_date_key"] = df["promised_delivery_date"].dt.strftime("%Y%m%d").astype(int)
    df["actual_date_key"] = df["actual_delivery_date"].dt.strftime("%Y%m%d").astype(int)

    fact_cols = [
        "shipment_id",
        "order_id",
        "order_date_key",
        "promised_date_key",
        "actual_date_key",
        "warehouse_id",
        "carrier_id",
        "supplier_id",
        "product_id",
        "priority_level",
        "shipment_mode",
        "distance_km",
        "order_qty",
        "shipped_qty",
        "fill_rate_pct",
        "unit_cost_inr",
        "unit_price_inr",
        "revenue_inr",
        "cogs_inr",
        "freight_cost_inr",
        "sla_penalty_inr",
        "supplier_lead_days",
        "contract_sla_days",
        "transit_days",
        "delay_days",
        "is_on_time",
        "is_in_full",
        "is_otif",
        "order_status",
        "weather_disruption_flag",
    ]
    fact_shipments = df[fact_cols].copy()

    # Build monthly warehouse-product inventory snapshot table for ABC-XYZ & carrying cost analytics
    df["year_month"] = df["order_date"].dt.strftime("%Y-%m")
    monthly_demand = (
        df.groupby(["year_month", "warehouse_id", "product_id"], as_index=False)
        .agg(
            monthly_order_qty=("order_qty", "sum"),
            monthly_short_qty=("order_qty", lambda s: 0),
            shortage_events=("is_in_full", lambda s: int((s == 0).sum())),
        )
    )
    monthly_demand["shortage_units"] = (
        df.assign(short_u=df["order_qty"] - df["shipped_qty"])
        .groupby(["year_month", "warehouse_id", "product_id"])["short_u"]
        .sum()
        .values
    )

    prd_cost = dims["dim_products"][["product_id", "unit_cost_inr", "holding_cost_rate_annual", "demand_profile"]]
    inv = monthly_demand.merge(prd_cost, on="product_id", how="left")

    # Simulate realistic overstocking in West/North hubs for C/Z items & stockouts on volatile items
    wh_overstock_bias = inv["warehouse_id"].map(
        {"WH-MUM": 1.38, "WH-DEL": 1.30, "WH-BLR": 1.08, "WH-HYD": 1.05, "WH-PUN": 1.22, "WH-CHE": 1.02}
    )
    inv_multiplier = rng.uniform(1.15, 2.25, size=len(inv)) * wh_overstock_bias
    inv["avg_on_hand_qty"] = np.maximum(
        2,
        np.round(inv["monthly_order_qty"] * inv_multiplier - inv["shortage_units"] * 0.4).astype(int),
    )
    inv["stockout_days"] = np.clip(inv["shortage_events"] * rng.integers(1, 4, size=len(inv)), 0, 18)
    inv["avg_inventory_value_inr"] = np.round(inv["avg_on_hand_qty"] * inv["unit_cost_inr"], 2)
    inv["monthly_carrying_cost_inr"] = np.round(
        inv["avg_inventory_value_inr"] * (inv["holding_cost_rate_annual"] / 12.0), 2
    )
    inv["months_of_supply"] = np.round(inv["avg_on_hand_qty"] / np.maximum(1, inv["monthly_order_qty"]), 2)
    inv["dead_stock_flag"] = ((inv["months_of_supply"] >= 3.2) & (inv["stockout_days"] == 0)).astype(int)

    fact_inventory = inv[
        [
            "year_month",
            "warehouse_id",
            "product_id",
            "monthly_order_qty",
            "shortage_units",
            "avg_on_hand_qty",
            "avg_inventory_value_inr",
            "monthly_carrying_cost_inr",
            "months_of_supply",
            "stockout_days",
            "dead_stock_flag",
        ]
    ].copy()

    etl_stats = {
        "raw_records": int(raw_count),
        "duplicates_removed": int(dups_removed),
        "invalid_qty_removed": int(invalid_qty_removed),
        "missing_delivery_dates_removed": int(missing_dates_removed),
        "clean_fact_shipments": int(len(fact_shipments)),
        "clean_fact_inventory_rows": int(len(fact_inventory)),
    }
    return fact_shipments, fact_inventory, etl_stats


def export_star_schema_and_sqlite(
    dims: dict[str, pd.DataFrame],
    fact_shipments: pd.DataFrame,
    fact_inventory: pd.DataFrame,
) -> None:
    tables = {
        **dims,
        "fact_shipments": fact_shipments,
        "fact_inventory_monthly": fact_inventory,
    }
    for name, table in tables.items():
        table.to_csv(PBI_DIR / f"{name}.csv", index=False)

    if DB_PATH.exists():
        DB_PATH.unlink()

    with sqlite3.connect(DB_PATH) as conn:
        for name, table in tables.items():
            table.to_sql(name, conn, if_exists="replace", index=False)

        indexes = [
            "CREATE INDEX idx_fact_order_date ON fact_shipments(order_date_key);",
            "CREATE INDEX idx_fact_wh ON fact_shipments(warehouse_id);",
            "CREATE INDEX idx_fact_cr ON fact_shipments(carrier_id);",
            "CREATE INDEX idx_fact_sup ON fact_shipments(supplier_id);",
            "CREATE INDEX idx_fact_prd ON fact_shipments(product_id);",
            "CREATE INDEX idx_inv_wh_prd ON fact_inventory_monthly(warehouse_id, product_id);",
        ]
        for idx_sql in indexes:
            conn.execute(idx_sql)
        conn.commit()


def main() -> None:
    ensure_dirs()
    dims = build_dimensions()
    raw_df = generate_raw_shipments(dims, n_orders=34000)
    raw_df.to_csv(RAW_DIR / "raw_shipments_staging.csv", index=False)

    fact_shipments, fact_inventory, etl_stats = run_etl_pipeline(raw_df, dims)
    export_star_schema_and_sqlite(dims, fact_shipments, fact_inventory)

    print("ETL Summary:", etl_stats)
    print(f"Power BI Star Schema CSVs exported to: {PBI_DIR}")
    print(f"SQLite Data Warehouse created at: {DB_PATH}")


if __name__ == "__main__":
    main()
