# Enterprise Supply Chain, ABC-XYZ Inventory & Carrier SLA Optimization

An end-to-end **Data Analytics & Operations Consulting** project covering ETL data engineering, **Power BI-ready Star Schema modeling**, advanced **SQL analytics** (CTEs & Window Functions), **statistical hypothesis testing**, **ABC-XYZ Safety Stock optimization**, **Machine Learning SLA Breach prediction**, an **automated Excel KPI workbook**, and an **interactive Plotly HTML executive dashboard**.

---

## Architecture Overview

```mermaid
flowchart LR
    A["Raw Staging CSV<br/>(34,180 dirty records)"] --> B["Python ETL Pipeline<br/>(01_data_generator_and_etl.py)"]
    B --> C["SQLite Data Warehouse<br/>(supply_chain_dw.db)"]
    B --> D["Power BI Star Schema CSVs<br/>(5 Dims + 2 Facts)"]
    C --> E["Advanced SQL Suite<br/>(CTEs, Window Functions, Pareto)"]
    E --> F["Python Stats, ABC-XYZ & ML<br/>(02_analytics_and_ml.py)"]
    F --> G["Excel KPI & Safety Stock Workbook<br/>(03_build_excel_workbook.py)"]
    F --> H["Interactive HTML Dashboard<br/>(04_build_html_dashboard.py)"]
    D --> I["Power BI Desktop + DAX<br/>(docs/POWER_BI_SETUP_AND_DAX.md)"]
```

---

## Key Verified Results (2025–2026 · 33,896 Clean Shipments · 150 SKUs · 6 Hubs)

| KPI / Analytical Metric | Observed Result |
| :--- | :--- |
| **Overall OTIF %** (On-Time In-Full) | **69.12%** (`77.77%` On-Time · `88.27%` In-Full) |
| **Total 24M Revenue / SLA Penalties** | **₹773.58 Cr** revenue · **₹97.59 Lakhs** in late SLA penalties |
| **#1 Carrier Bottleneck** | **SwiftHaul Logistics** (`39.49%` SLA breach rate; **₹35.50L** penalties) |
| **Peak Season Impact (Q4 Oct–Dec)** | SLA breach jumps from `18.1%` → `31.6%` (`p = 8.27e-169`, Chi-Square) |
| **Supplier Tier Gap** | Tier-2 fill rate `95.56%` vs Tier-1 `98.30%` (`p = 6.10e-168`, Welch t-test) |
| **ML Early-Warning SLA Classifier** | **Gradient Boosting: 0.9595 ROC-AUC** (`81.1%` Precision, `76.2%` Recall) |
| **Est. Annual Cost Savings Opportunity** | **₹6.55 Cr/yr** (`₹6.42 Cr` carrying cost optimization + `₹13.87L` SLA penalty reduction) |

---

## Repository Structure

```text
supply-chain-sla-analytics/
├── 01_data_generator_and_etl.py       # Generates dirty staging data, cleans & builds Star Schema + SQLite DW
├── 02_analytics_and_ml.py             # Runs SQL suite, SciPy tests, ABC-XYZ Safety Stock & ML classifiers
├── 03_build_excel_workbook.py         # Builds formula-driven Excel workbook with conditional formatting
├── 04_build_html_dashboard.py         # Generates standalone 4-tab interactive Plotly HTML dashboard
├── sql/
│   └── 01_advanced_analytics_queries.sql
├── data/
│   ├── raw/raw_shipments_staging.csv
│   ├── powerbi/                       # 7 Power BI-ready Star Schema CSVs
│   └── supply_chain_dw.db             # Indexed SQLite Data Warehouse
├── outputs/
│   ├── Supply_Chain_Analytics_Dashboard.html
│   ├── Supply_Chain_KPI_and_ABC_XYZ_Workbook.xlsx
│   ├── analytics_summary.json
│   ├── abc_xyz_optimization.csv
│   ├── high_risk_shipments_sample.csv
│   └── sql_results/                   # Verified CSV outputs for all 6 SQL queries
└── docs/
    ├── POWER_BI_SETUP_AND_DAX.md      # Star Schema relationship map & copy-paste DAX measures
    └── RESUME_AND_INTERVIEW_PREP.md   # Tailored CGI resume bullets & interview Q&A
```

---

## How to Run End-to-End

```bash
python 01_data_generator_and_etl.py
python 02_analytics_and_ml.py
python 03_build_excel_workbook.py
python 04_build_html_dashboard.py
```

Open `outputs/Supply_Chain_Analytics_Dashboard.html` in any browser to explore the interactive 4-tab dashboard, or open `outputs/Supply_Chain_KPI_and_ABC_XYZ_Workbook.xlsx` in Excel.
