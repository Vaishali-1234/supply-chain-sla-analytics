"""
03_build_excel_workbook.py
--------------------------
Generates an executive, formula-driven Excel workbook
(`outputs/Supply_Chain_KPI_and_ABC_XYZ_Workbook.xlsx`) featuring:
1. Executive_KPI_Summary (KPI cards + Monthly OTIF trend)
2. Carrier_SLA_Scorecard (Breach rates, Penalties, dynamic Excel formulas)
3. ABC_XYZ_Safety_Stock (150 SKUs with Excel Safety Stock / Reorder Point formulas)
4. Lane_Bottleneck_Matrix (Warehouse x Carrier severity ranking)
5. PowerBI_Data_Dictionary (Star Schema table & relationship guide)
"""

import json
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "outputs"
SQL_OUT = OUT_DIR / "sql_results"
PBI_DIR = BASE_DIR / "data" / "powerbi"
WORKBOOK_PATH = OUT_DIR / "Supply_Chain_KPI_and_ABC_XYZ_Workbook.xlsx"

NAVY_FILL = PatternFill("solid", fgColor="1B365D")
TEAL_FILL = PatternFill("solid", fgColor="0F766E")
LIGHT_FILL = PatternFill("solid", fgColor="F1F5F9")
ALT_ROW_FILL = PatternFill("solid", fgColor="F8FAFC")
ACCENT_FILL = PatternFill("solid", fgColor="FEF3C7")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="1B365D")
SUB_FONT = Font(name="Calibri", size=10, italic=True, color="475569")
BOLD_FONT = Font(name="Calibri", size=11, bold=True, color="0F172A")
BODY_FONT = Font(name="Calibri", size=10, color="1E293B")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def style_table(ws, start_row: int, end_row: int, max_col: int, num_formats: dict[int, str] | None = None) -> None:
    num_formats = num_formats or {}
    for col in range(1, max_col + 1):
        cell = ws.cell(row=start_row, column=col)
        cell.fill = NAVY_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[start_row].height = 26

    for r in range(start_row + 1, end_row + 1):
        for c in range(1, max_col + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if (r - start_row) % 2 == 0:
                cell.fill = ALT_ROW_FILL
            if c in num_formats:
                cell.number_format = num_formats[c]
            cell.alignment = Alignment(
                horizontal="right" if isinstance(cell.value, (int, float)) or (isinstance(cell.value, str) and cell.value.startswith("=")) else "left",
                vertical="center",
            )


def auto_fit_columns(ws, max_col: int, min_width: int = 12, max_width: int = 34) -> None:
    for col in range(1, max_col + 1):
        letter = get_column_letter(col)
        longest = min_width
        for cell in ws[letter]:
            if cell.value is not None:
                val_str = str(cell.value)
                if not val_str.startswith("="):
                    longest = max(longest, len(val_str) + 3)
        ws.column_dimensions[letter].width = min(max_width, longest)


def build_workbook() -> None:
    summary = json.loads((OUT_DIR / "analytics_summary.json").read_text(encoding="utf-8"))
    kpis = summary["executive_kpis"]

    monthly_df = pd.read_csv(SQL_OUT / "01_monthly_otif_trend.csv")
    carrier_df = pd.read_csv(SQL_OUT / "02_carrier_scorecard.csv")
    lane_df = pd.read_csv(SQL_OUT / "03_lane_bottlenecks.csv")
    abc_df = pd.read_csv(OUT_DIR / "abc_xyz_optimization.csv")

    wb = Workbook()

    # ---------------- Sheet 1: Executive_KPI_Summary ----------------
    ws1 = wb.active
    ws1.title = "Executive_KPI_Summary"
    ws1.views.sheetView[0].showGridLines = True

    ws1["A1"] = "Supply Chain, Inventory (ABC-XYZ) & Carrier SLA Optimization"
    ws1["A1"].font = TITLE_FONT
    ws1["A2"] = "Executive KPI Summary & 24-Month OTIF Performance (2025–2026)"
    ws1["A2"].font = SUB_FONT

    cards = [
        ("Total Shipments", kpis["total_shipments"], "#,##0"),
        ("Total Revenue (INR)", kpis["total_revenue_inr"], "₹#,##0"),
        ("Overall OTIF %", kpis["otif_pct"] / 100.0, "0.0%"),
        ("On-Time Delivery %", kpis["on_time_pct"] / 100.0, "0.0%"),
        ("In-Full Delivery %", kpis["in_full_pct"] / 100.0, "0.0%"),
        ("Total SLA Penalties (INR)", kpis["total_sla_penalty_inr"], "₹#,##0"),
        ("Est. Annual Savings Opportunity", kpis["est_total_annual_savings_inr"], "₹#,##0"),
    ]
    ws1["A4"] = "Metric"
    ws1["B4"] = "Value"
    ws1["A4"].fill = TEAL_FILL
    ws1["B4"].fill = TEAL_FILL
    ws1["A4"].font = HEADER_FONT
    ws1["B4"].font = HEADER_FONT
    for idx, (label, val, fmt) in enumerate(cards, start=5):
        ws1[f"A{idx}"] = label
        ws1[f"B{idx}"] = val
        ws1[f"A{idx}"].font = BOLD_FONT
        ws1[f"B{idx}"].font = BOLD_FONT
        ws1[f"B{idx}"].number_format = fmt
        ws1[f"A{idx}"].fill = LIGHT_FILL
        ws1[f"B{idx}"].fill = ACCENT_FILL
        ws1[f"A{idx}"].border = THIN_BORDER
        ws1[f"B{idx}"].border = THIN_BORDER

    start_r = 14
    headers = list(monthly_df.columns)
    for c_idx, h in enumerate(headers, start=1):
        ws1.cell(row=start_r, column=c_idx, value=h)
    for r_offset, row in monthly_df.iterrows():
        r_num = start_r + 1 + r_offset
        for c_idx, h in enumerate(headers, start=1):
            val = row[h]
            ws1.cell(row=r_num, column=c_idx, value=None if pd.isna(val) else val)

    # Add Totals / Average summary row using live Excel formulas
    tot_r = start_r + 1 + len(monthly_df)
    ws1.cell(row=tot_r, column=1, value="24M Summary / Avg").font = BOLD_FONT
    ws1.cell(row=tot_r, column=2, value=f"=SUM(B{start_r+1}:B{tot_r-1})").font = BOLD_FONT
    ws1.cell(row=tot_r, column=3, value=f"=SUM(C{start_r+1}:C{tot_r-1})").font = BOLD_FONT
    ws1.cell(row=tot_r, column=4, value=f"=AVERAGE(D{start_r+1}:D{tot_r-1})").font = BOLD_FONT
    ws1.cell(row=tot_r, column=5, value=f"=AVERAGE(E{start_r+1}:E{tot_r-1})").font = BOLD_FONT
    ws1.cell(row=tot_r, column=6, value=f"=AVERAGE(F{start_r+1}:F{tot_r-1})").font = BOLD_FONT
    ws1.cell(row=tot_r, column=9, value=f"=SUM(I{start_r+1}:I{tot_r-1})").font = BOLD_FONT
    ws1.cell(row=tot_r, column=10, value=f"=AVERAGE(J{start_r+1}:J{tot_r-1})").font = BOLD_FONT

    style_table(
        ws1,
        start_r,
        tot_r,
        len(headers),
        {2: "#,##0", 3: "#,##0.00", 4: "0.00", 5: "0.00", 6: "0.00", 7: "+0.00;-0.00;0.00", 8: "0.00", 9: "₹#,##0", 10: "0.00"},
    )
    auto_fit_columns(ws1, len(headers))

    # ---------------- Sheet 2: Carrier_SLA_Scorecard ----------------
    ws2 = wb.create_sheet("Carrier_SLA_Scorecard")
    ws2["A1"] = "Carrier SLA Performance & Penalty Leakage Scorecard"
    ws2["A1"].font = TITLE_FONT
    ws2["A2"] = "Includes dynamic Excel formulas for Penalty Share % & Freight Cost per Shipment"
    ws2["A2"].font = SUB_FONT

    c_headers = list(carrier_df.columns) + ["penalty_share_pct", "freight_per_shipment_inr"]
    c_start = 4
    for c_idx, h in enumerate(c_headers, start=1):
        ws2.cell(row=c_start, column=c_idx, value=h)
    c_end = c_start + len(carrier_df)
    for r_offset, row in carrier_df.iterrows():
        r_num = c_start + 1 + r_offset
        for c_idx, h in enumerate(carrier_df.columns, start=1):
            ws2.cell(row=r_num, column=c_idx, value=row[h])
        ws2.cell(row=r_num, column=len(carrier_df.columns) + 1, value=f"=K{r_num}/SUM($K${c_start+1}:$K${c_end})")
        ws2.cell(row=r_num, column=len(carrier_df.columns) + 2, value=f"=J{r_num}/E{r_num}")

    style_table(
        ws2,
        c_start,
        c_end,
        len(c_headers),
        {5: "#,##0", 6: "0.00", 7: "0.00", 8: "0.00", 9: "0.00", 10: "₹#,##0", 11: "₹#,##0", 13: "0.0%", 14: "₹#,##0"},
    )
    ws2.conditional_formatting.add(
        f"H{c_start+1}:H{c_end}",
        ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"),
    )
    auto_fit_columns(ws2, len(c_headers))

    # ---------------- Sheet 3: ABC_XYZ_Safety_Stock ----------------
    ws3 = wb.create_sheet("ABC_XYZ_Safety_Stock")
    ws3["A1"] = "SKU-Level ABC-XYZ Classification & Safety Stock Calculator"
    ws3["A1"].font = TITLE_FONT
    ws3["A2"] = "Formula-driven Reorder Point & Annual Carrying Cost Optimization (Top 150 SKUs)"
    ws3["A2"].font = SUB_FONT

    keep_cols = [
        "product_id",
        "sku_code",
        "category",
        "demand_profile",
        "abc_class",
        "xyz_class",
        "abc_xyz_segment",
        "unit_cost_inr",
        "holding_cost_rate_annual",
        "total_revenue_inr",
        "avg_monthly_demand",
        "cv_demand",
        "avg_lead_days",
        "optimal_safety_stock_units",
        "avg_on_hand_qty",
        "excess_wh_units",
        "potential_annual_carrying_savings_inr",
    ]
    sub_abc = abc_df[keep_cols].copy()
    s3_headers = keep_cols + ["excel_reorder_point_units"]
    s3_start = 4
    for c_idx, h in enumerate(s3_headers, start=1):
        ws3.cell(row=s3_start, column=c_idx, value=h)
    s3_end = s3_start + len(sub_abc)
    for r_offset, row in sub_abc.iterrows():
        r_num = s3_start + 1 + r_offset
        for c_idx, h in enumerate(keep_cols, start=1):
            ws3.cell(row=r_num, column=c_idx, value=round(float(row[h]), 2) if isinstance(row[h], float) else row[h])
        # Excel formula for Reorder Point: ROUNDUP((avg_monthly_demand/30)*avg_lead_days + safety_stock, 0)
        ws3.cell(row=r_num, column=len(keep_cols) + 1, value=f"=ROUNDUP((K{r_num}/30)*M{r_num}+N{r_num}, 0)")

    style_table(
        ws3,
        s3_start,
        s3_end,
        len(s3_headers),
        {8: "₹#,##0.00", 9: "0.0%", 10: "₹#,##0", 11: "0.0", 12: "0.00", 13: "0.0", 14: "#,##0", 15: "0.0", 16: "0.0", 17: "₹#,##0", 18: "#,##0"},
    )
    auto_fit_columns(ws3, len(s3_headers))

    # ---------------- Sheet 4: Lane_Bottleneck_Matrix ----------------
    ws4 = wb.create_sheet("Lane_Bottleneck_Matrix")
    ws4["A1"] = "Warehouse x Carrier Lane Congestion & SLA Breach Matrix"
    ws4["A1"].font = TITLE_FONT
    l_start = 3
    for c_idx, h in enumerate(lane_df.columns, start=1):
        ws4.cell(row=l_start, column=c_idx, value=h)
    l_end = l_start + len(lane_df)
    for r_offset, row in lane_df.iterrows():
        r_num = l_start + 1 + r_offset
        for c_idx, h in enumerate(lane_df.columns, start=1):
            ws4.cell(row=r_num, column=c_idx, value=row[h])
    style_table(ws4, l_start, l_end, len(lane_df.columns), {6: "#,##0", 7: "0.00", 8: "0.00", 9: "#,##0"})
    ws4.conditional_formatting.add(
        f"G{l_start+1}:G{l_end}",
        ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"),
    )
    auto_fit_columns(ws4, len(lane_df.columns))

    # ---------------- Sheet 5: PowerBI_Data_Dictionary ----------------
    ws5 = wb.create_sheet("PowerBI_Data_Dictionary")
    ws5["A1"] = "Power BI Star Schema Data Dictionary & Model Relationships"
    ws5["A1"].font = TITLE_FONT
    dict_rows = [
        ("fact_shipments", "Fact Table", "shipment_id", "33,896", "Order/shipment granularity with OTIF, delay, freight & SLA penalties"),
        ("fact_inventory_monthly", "Fact Table", "year_month + warehouse_id + product_id", "12,312", "Monthly SKU-Hub inventory levels, carrying cost, stockout days & dead stock"),
        ("dim_calendar", "Dimension", "date_key", "731", "2025-2026 calendar with Q4 peak & monsoon flags; link to order_date_key (1:*)"),
        ("dim_warehouses", "Dimension", "warehouse_id", "6", "6 Indian enterprise regional hubs; link to warehouse_id (1:*)"),
        ("dim_carriers", "Dimension", "carrier_id", "5", "5 freight/express/rail partners with SLA days & penalty rates; link to carrier_id (1:*)"),
        ("dim_suppliers", "Dimension", "supplier_id", "12", "12 Tier-1/Tier-2 suppliers with contracted lead times; link to supplier_id (1:*)"),
        ("dim_products", "Dimension", "product_id", "150", "150 SKUs across 5 categories with cost, margin, weight & demand profile; link to product_id (1:*)"),
    ]
    d_headers = ["Table Name", "Role", "Primary Key", "Row Count", "Description & Power BI Relationship"]
    for c_idx, h in enumerate(d_headers, start=1):
        ws5.cell(row=3, column=c_idx, value=h)
    for r_offset, row_vals in enumerate(dict_rows):
        for c_idx, val in enumerate(row_vals, start=1):
            ws5.cell(row=4 + r_offset, column=c_idx, value=val)
    style_table(ws5, 3, 3 + len(dict_rows), len(d_headers))
    auto_fit_columns(ws5, len(d_headers), max_width=65)

    wb.save(WORKBOOK_PATH)
    print(f"Saved Excel workbook to: {WORKBOOK_PATH}")


if __name__ == "__main__":
    build_workbook()
