-- ============================================================================
-- Supply Chain, Inventory (ABC-XYZ) & Carrier SLA Optimization
-- Advanced SQL Analytics Suite (SQLite / ANSI-SQL Compatible)
-- ============================================================================

-- 1. Executive Monthly OTIF Trend with MoM Delta & Rolling 3-Month OTIF
WITH monthly_kpis AS (
    SELECT
        c.year_month,
        COUNT(*) AS total_shipments,
        ROUND(SUM(f.revenue_inr) / 1000000.0, 2) AS revenue_million_inr,
        ROUND(AVG(f.is_on_time) * 100.0, 2) AS on_time_pct,
        ROUND(AVG(f.is_in_full) * 100.0, 2) AS in_full_pct,
        ROUND(AVG(f.is_otif) * 100.0, 2) AS otif_pct,
        ROUND(SUM(f.sla_penalty_inr), 0) AS total_sla_penalty_inr,
        ROUND(AVG(f.delay_days), 2) AS avg_delay_days
    FROM fact_shipments f
    JOIN dim_calendar c ON f.order_date_key = c.date_key
    GROUP BY c.year_month
)
SELECT
    year_month,
    total_shipments,
    revenue_million_inr,
    on_time_pct,
    in_full_pct,
    otif_pct,
    ROUND(otif_pct - LAG(otif_pct) OVER (ORDER BY year_month), 2) AS mom_otif_change_pts,
    ROUND(AVG(otif_pct) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_otif_pct,
    total_sla_penalty_inr,
    avg_delay_days
FROM monthly_kpis
ORDER BY year_month;


-- 2. Carrier Performance & SLA Bottleneck Scorecard
SELECT
    cr.carrier_id,
    cr.carrier_name,
    cr.service_tier,
    cr.contract_sla_days,
    COUNT(*) AS total_shipments,
    ROUND(AVG(f.transit_days), 2) AS avg_transit_days,
    ROUND(AVG(f.is_on_time) * 100.0, 2) AS on_time_pct,
    ROUND((1.0 - AVG(f.is_on_time)) * 100.0, 2) AS sla_breach_pct,
    ROUND(AVG(CASE WHEN f.is_on_time = 0 THEN f.delay_days END), 2) AS avg_days_late_when_breached,
    ROUND(SUM(f.freight_cost_inr), 0) AS total_freight_inr,
    ROUND(SUM(f.sla_penalty_inr), 0) AS total_sla_penalty_inr,
    RANK() OVER (ORDER BY AVG(f.is_on_time) DESC) AS sla_rank
FROM fact_shipments f
JOIN dim_carriers cr ON f.carrier_id = cr.carrier_id
GROUP BY cr.carrier_id, cr.carrier_name, cr.service_tier, cr.contract_sla_days
ORDER BY sla_breach_pct DESC;


-- 3. Warehouse x Carrier Lane Bottleneck Matrix (Identifying Congestion Hotspots)
WITH lane_stats AS (
    SELECT
        w.warehouse_id,
        w.city AS warehouse_city,
        w.region,
        cr.carrier_id,
        cr.carrier_name,
        COUNT(*) AS shipments,
        ROUND((1.0 - AVG(f.is_on_time)) * 100.0, 2) AS sla_breach_pct,
        ROUND(AVG(f.is_otif) * 100.0, 2) AS otif_pct
    FROM fact_shipments f
    JOIN dim_warehouses w ON f.warehouse_id = w.warehouse_id
    JOIN dim_carriers cr ON f.carrier_id = cr.carrier_id
    GROUP BY w.warehouse_id, w.city, w.region, cr.carrier_id, cr.carrier_name
)
SELECT
    warehouse_id,
    warehouse_city,
    region,
    carrier_id,
    carrier_name,
    shipments,
    sla_breach_pct,
    otif_pct,
    RANK() OVER (ORDER BY sla_breach_pct DESC) AS bottleneck_severity_rank
FROM lane_stats
ORDER BY sla_breach_pct DESC;


-- 4. Supplier Reliability & Partial-Fill (In-Full %) Impact Analysis
SELECT
    s.supplier_id,
    s.supplier_name,
    s.supplier_tier,
    s.contracted_lead_days,
    COUNT(*) AS total_orders,
    ROUND(AVG(f.supplier_lead_days), 2) AS actual_avg_lead_days,
    ROUND(AVG(f.supplier_lead_days) - s.contracted_lead_days, 2) AS lead_time_slip_days,
    ROUND(AVG(f.is_in_full) * 100.0, 2) AS in_full_pct,
    ROUND(AVG(f.fill_rate_pct), 2) AS avg_qty_fill_rate_pct,
    SUM(f.order_qty - f.shipped_qty) AS total_unfulfilled_units
FROM fact_shipments f
JOIN dim_suppliers s ON f.supplier_id = s.supplier_id
GROUP BY s.supplier_id, s.supplier_name, s.supplier_tier, s.contracted_lead_days
ORDER BY in_full_pct ASC;


-- 5. SQL Pareto (ABC) Revenue Classification per SKU using Window Functions
WITH sku_rev AS (
    SELECT
        p.product_id,
        p.sku_code,
        p.category,
        p.demand_profile,
        SUM(f.order_qty) AS total_units_ordered,
        SUM(f.revenue_inr) AS total_revenue_inr
    FROM fact_shipments f
    JOIN dim_products p ON f.product_id = p.product_id
    GROUP BY p.product_id, p.sku_code, p.category, p.demand_profile
),
sku_cum AS (
    SELECT
        *,
        SUM(total_revenue_inr) OVER () AS grand_total_revenue,
        SUM(total_revenue_inr) OVER (ORDER BY total_revenue_inr DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_revenue
    FROM sku_rev
)
SELECT
    product_id,
    sku_code,
    category,
    demand_profile,
    total_units_ordered,
    ROUND(total_revenue_inr, 2) AS total_revenue_inr,
    ROUND((running_revenue / grand_total_revenue) * 100.0, 2) AS cumulative_rev_pct,
    CASE
        WHEN (running_revenue / grand_total_revenue) <= 0.70 THEN 'A'
        WHEN (running_revenue / grand_total_revenue) <= 0.90 THEN 'B'
        ELSE 'C'
    END AS abc_class
FROM sku_cum
ORDER BY total_revenue_inr DESC;


-- 6. Seasonal & Weather Stress-Test (Peak vs. Monsoon vs. Normal)
SELECT
    CASE
        WHEN c.is_peak_season = 1 THEN 'Peak Q4 (Oct-Dec)'
        WHEN c.is_monsoon_season = 1 THEN 'Monsoon (Jul-Sep)'
        ELSE 'Normal Months'
    END AS season_regime,
    COUNT(*) AS shipments,
    ROUND(AVG(f.is_on_time) * 100.0, 2) AS on_time_pct,
    ROUND(AVG(f.is_in_full) * 100.0, 2) AS in_full_pct,
    ROUND(AVG(f.is_otif) * 100.0, 2) AS otif_pct,
    ROUND(SUM(f.sla_penalty_inr), 0) AS penalty_inr,
    ROUND(AVG(f.weather_disruption_flag) * 100.0, 2) AS weather_disruption_pct
FROM fact_shipments f
JOIN dim_calendar c ON f.order_date_key = c.date_key
GROUP BY season_regime
ORDER BY otif_pct ASC;
