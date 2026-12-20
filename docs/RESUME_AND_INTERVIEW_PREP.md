# Resume Bullets & Interview Preparation Kit (Tailored for CGI Data Analyst Drive)

## 1. Resume-Ready Project Section (Copy-Paste & Customize)

**Supply Chain OTIF, ABC-XYZ Inventory & Carrier SLA Optimization** | *SQL, Python, Power BI, Excel, Scikit-Learn*
* Built an end-to-end **Star Schema Data Warehouse** (SQLite & Power BI-ready CSVs) by cleaning **34,180 raw shipment records** (deduplication, null/outlier handling) into **33,896 clean shipments** across 6 regional hubs, 5 carriers, and 150 SKUs.
* Authored advanced **SQL queries (CTEs, Window Functions `LAG`, `RANK`, `SUM() OVER`)** to track **OTIF (69.12%)**, 3-month rolling trends, Pareto revenue tiers, and warehouse × carrier bottlenecks—pinpointing **SwiftHaul Logistics (`39.49%` breach rate, ₹35.50L penalties)** on Delhi/Mumbai lanes.
* Validated root causes using **Chi-Square, Mann-Whitney U, and Welch t-tests** (`p < 0.001`) and engineered an **ABC-XYZ Safety Stock & Reorder Point model** in Python and Excel, identifying **₹6.55 Cr/year** in combined carrying cost and SLA penalty savings.
* Trained a dispatch-time **Gradient Boosting SLA Breach Classifier (0.9595 ROC-AUC)** and delivered a **4-tab interactive Plotly HTML dashboard**, **Power BI DAX model**, and **formula-driven Excel KPI workbook**.

*(Short 2-line version if resume space is tight:)*
* Engineered a Star-Schema supply chain analytics pipeline (**33,896 shipments, SQL + Python + Power BI + Excel**) using CTEs/window functions, statistical testing, and **ABC-XYZ safety stock** modeling to uncover **₹6.55 Cr/yr** in carrying cost and SLA penalty savings.
* Trained a **Gradient Boosting SLA breach risk predictor (0.9595 ROC-AUC)** and built an interactive 4-tab executive dashboard exposing carrier lane bottlenecks (**39.49% breach rate**) and Tier-2 supplier partial-fill gaps (`p < 0.001`).

---

## 2. Top 10 Interview Questions & Model Answers

### Q1. Walk me through your Supply Chain project from raw data to business impact.
> "I started with 34,180 raw shipment staging records containing realistic data issues like duplicate shipment IDs, trailing whitespace/casing in carrier names, negative order quantities, and missing delivery dates. In Python, I built an ETL pipeline to clean those down to 33,896 valid shipments and modeled them into a **Star Schema** (`fact_shipments`, `fact_inventory_monthly`, and 5 dimension tables) stored in SQLite and exported for Power BI. Using SQL window functions, I measured overall **OTIF at 69.12%** (77.77% On-Time, 88.27% In-Full) and ₹97.59L in SLA penalties. Combining carrier bottleneck analysis, statistical hypothesis tests, ABC-XYZ inventory optimization, and a Gradient Boosting early-warning classifier (0.9595 ROC-AUC), I quantified **₹6.55 Cr/year** in combined inventory carrying and SLA penalty savings."

### Q2. What is OTIF and why measure it instead of just On-Time %?
> "**OTIF (On-Time In-Full)** measures the percentage of orders delivered both on or before the promised SLA date **and** with 100% of the ordered quantity (`shipped_qty >= order_qty`). In my dataset, On-Time was **77.77%** and In-Full was **88.27%**, which looks decent separately—but combined OTIF was only **69.12%**. Tracking OTIF prevents hiding partial shipments behind fast delivery times."

### Q3. How did you use SQL Window Functions in this project?
> "Three main places: (1) `LAG(otif_pct)` over `year_month` to compute month-over-month OTIF deltas and `AVG(otif_pct) OVER (ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)` for a 3-month rolling trend; (2) `SUM(revenue) OVER (ORDER BY revenue DESC)` for cumulative Pareto revenue share (`<=70%` Class A, `<=90%` Class B, else Class C); and (3) `RANK() OVER (ORDER BY sla_breach_pct DESC)` to rank congested Warehouse × Carrier lanes."

### Q4. Explain ABC-XYZ Inventory Classification and your Safety Stock formula.
> "**ABC** segments SKUs by revenue contribution (Pareto 70/20/10), while **XYZ** segments them by demand volatility using the Coefficient of Variation ($CV = \sigma / \mu$). High-value stable items (**AX**) get high service targets ($Z = 2.05$, 98% service level) without over-buffering, while erratic low-value (**CZ**) items avoid excess dead stock. I computed optimal Safety Stock incorporating **both demand variability and supplier lead-time variability**: $SS = Z \cdot \sqrt{\bar{L}\sigma_D^2 + \bar{D}^2\sigma_L^2}$."

### Q5. Why did you choose a Star Schema instead of one flat CSV table?
> "A Star Schema separates numeric measurements (`fact_shipments`, `fact_inventory_monthly`) from descriptive attributes (`dim_calendar`, `dim_warehouses`, `dim_carriers`, `dim_suppliers`, `dim_products`). In Power BI and SQLite, this avoids repeating string columns across 33,896 rows, enforces clean `1:*` single-direction filtering, enables Time Intelligence DAX functions via `dim_calendar`, and lets both fact tables share `dim_warehouses` and `dim_products`."

### Q6. Which statistical tests did you run and what did they prove?
> "Instead of relying solely on visual charts, I ran:
> 1. **Chi-Square test of independence** showing SLA breaches depend significantly on carrier (`χ² = 2982.45, p < 0.001`) and Q4 Peak Season (`31.6%` vs `18.1%` non-peak, `p = 8.27e-169`).
> 2. **Mann-Whitney U test** (non-parametric, because delay days are right-skewed) confirming SwiftHaul on Delhi & Mumbai hubs has significantly higher delays (`1.95d` vs `0.22d` mean, `p < 0.001`).
> 3. **Welch's t-test** proving Tier-2 suppliers have significantly lower fill rates than Tier-1 (`95.56%` vs `98.30%`, `p = 6.10e-168`)."

### Q7. How did you avoid data leakage in your ML SLA Breach Predictor?
> "Target leakage happens if you include features only known *after* delivery, such as `transit_days`, `delay_days`, or `actual_delivery_date`. I strictly restricted my model inputs to **dispatch-time features** (`carrier_id`, `warehouse_id`, `distance_km`, `priority_level`, `shipment_mode`, `order_qty`, `weight_kg`, `is_peak_season`, `is_monsoon_season`, supplier `reliability_score`, and pre-dispatch weather alert flag). I benchmarked Logistic Regression (`0.8787` AUC), Random Forest (`0.9537` AUC), and Gradient Boosting (`0.9595` AUC)."

### Q8. How did you use Excel alongside Python/SQL/Power BI?
> "I generated a formatted multi-sheet Excel workbook (`openpyxl`) with live Excel formulas (`SUM`, `AVERAGE`, dynamic `Penalty Share %`, `Freight per Shipment`, and a SKU-level `ROUNDUP` Reorder Point calculator) plus red-amber-green conditional formatting so operations managers who live in Excel can adjust safety-stock inputs directly."

### Q9. What DAX measures would you highlight in Power BI?
> "`DIVIDE()` for safe ratio calculation (`OTIF %`, `On-Time %`, `SLA Breach %`), `CALCULATE()` with filter overrides for `Avg Delay Days (Late Orders)`, and `DATEADD(dim_calendar[full_date], -1, MONTH)` + `DATESINPERIOD()` for MoM OTIF change and Rolling 3M OTIF %."

### Q10. If CGI deployed this for a real client tomorrow, what would your top 3 recommendations be?
> "1. Re-route at least 50–55% of Priority/Critical shipments off **SwiftHaul** on the congested **Delhi-NCR and Mumbai** lanes to **Delhivery/SafeXpress**.\n> 2. Enforce vendor scorecards and safety-stock buffers on **Tier-2 suppliers** driving short-shipped orders.\n> 3. Pre-position fast-moving **AX/AY** SKUs ahead of **Q4 Peak** and **Monsoon** months while liquidating **CZ** dead stock across overstocked West/North hubs."
