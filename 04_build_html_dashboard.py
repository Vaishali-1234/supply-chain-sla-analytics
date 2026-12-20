"""
04_build_html_dashboard.py
--------------------------
Builds a standalone, interactive, executive HTML dashboard powered by Plotly.js
(`outputs/Supply_Chain_Analytics_Dashboard.html`) with 4 interactive tabs:
  1. Executive Overview & OTIF Trend
  2. Carrier & Lane SLA Bottlenecks
  3. ABC-XYZ Inventory & Safety Stock Optimization
  4. Predictive SLA Breach Risk (ML) & Hypothesis Tests
"""

import json
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "outputs"
SQL_OUT = OUT_DIR / "sql_results"
HTML_PATH = OUT_DIR / "Supply_Chain_Analytics_Dashboard.html"


def fmt_inr_cr_lakh(val: float) -> str:
    if val >= 1e7:
        return f"₹{val / 1e7:.2f} Cr"
    if val >= 1e5:
        return f"₹{val / 1e5:.2f} L"
    return f"₹{val:,.0f}"


def build_dashboard() -> None:
    summary = json.loads((OUT_DIR / "analytics_summary.json").read_text(encoding="utf-8"))
    kpis = summary["executive_kpis"]
    hyp_tests = summary["hypothesis_tests"]
    abc_summary = summary["abc_xyz_summary"]
    ml = summary["ml_summary"]

    monthly = pd.read_csv(SQL_OUT / "01_monthly_otif_trend.csv")
    carriers = pd.read_csv(SQL_OUT / "02_carrier_scorecard.csv")
    lanes = pd.read_csv(SQL_OUT / "03_lane_bottlenecks.csv")
    suppliers = pd.read_csv(SQL_OUT / "04_supplier_reliability.csv")
    seasonal = pd.read_csv(SQL_OUT / "06_seasonal_stress_test.csv")
    abc_df = pd.read_csv(OUT_DIR / "abc_xyz_optimization.csv")
    watchlist = pd.read_csv(OUT_DIR / "high_risk_shipments_sample.csv").head(25)

    # Prepare 3x3 ABC-XYZ Matrix values
    abc_order = ["A", "B", "C"]
    xyz_order = ["X", "Y", "Z"]
    mat_lookup = {row["abc_xyz_segment"]: row for row in abc_summary["matrix"]}
    z_matrix = []
    text_matrix = []
    for a in abc_order:
        z_row, t_row = [], []
        for x in xyz_order:
            seg = f"{a}{x}"
            item = mat_lookup.get(seg, {})
            cnt = int(item.get("sku_count", 0))
            sav = float(item.get("potential_annual_savings_inr", 0.0))
            rev = float(item.get("total_revenue_inr", 0.0))
            z_row.append(round(sav / 1e5, 2))
            t_row.append(f"{seg}<br>{cnt} SKUs<br>Rev: {fmt_inr_cr_lakh(rev)}<br>Save: {fmt_inr_cr_lakh(sav)}")
        z_matrix.append(z_row)
        text_matrix.append(t_row)

    # Prepare Warehouse x Carrier Heatmap
    wh_cities = sorted(lanes["warehouse_city"].unique().tolist())
    cr_names = sorted(lanes["carrier_name"].unique().tolist())
    pivot_lane = lanes.pivot(index="warehouse_city", columns="carrier_name", values="sla_breach_pct").loc[wh_cities, cr_names]

    # Top 12 excess carrying-cost SKUs
    top_excess = abc_df.sort_values("potential_annual_carrying_savings_inr", ascending=False).head(12)

    payload = {
        "monthly": monthly.to_dict(orient="list"),
        "carriers": carriers.to_dict(orient="list"),
        "suppliers": suppliers.to_dict(orient="list"),
        "seasonal": seasonal.to_dict(orient="list"),
        "heatmap": {
            "x": cr_names,
            "y": wh_cities,
            "z": pivot_lane.values.round(2).tolist(),
        },
        "abc_matrix": {
            "x": ["X (Low Volatility)", "Y (Seasonal)", "Z (Erratic)"],
            "y": ["A (Top 70% Rev)", "B (Next 20% Rev)", "C (Bottom 10% Rev)"],
            "z": z_matrix,
            "text": text_matrix,
        },
        "top_excess": {
            "sku": top_excess["sku_code"].tolist(),
            "savings_lakh": (top_excess["potential_annual_carrying_savings_inr"] / 1e5).round(2).tolist(),
            "segment": top_excess["abc_xyz_segment"].tolist(),
        },
        "ml": ml,
        "watchlist": watchlist.to_dict(orient="records"),
    }

    hyp_rows_html = "\n".join(
        f"""
        <tr>
          <td><strong>{t['test_name']}</strong></td>
          <td>{t['metric_compared']}</td>
          <td>{t['statistic']}</td>
          <td><code>{t['p_value']:.2e}</code></td>
          <td><span class="badge {'badge-ok' if t['significant_at_0_01'] else 'badge-warn'}">{'Significant (p < 0.01)' if t['significant_at_0_01'] else 'Not Sig.'}</span></td>
          <td>{t['insight']}</td>
        </tr>
        """
        for t in hyp_tests
    )

    ml_bench_html = "\n".join(
        f"""
        <tr class="{'highlight-row' if b['model'] == ml['best_model'] else ''}">
          <td><strong>{b['model']}</strong> {'⭐' if b['model'] == ml['best_model'] else ''}</td>
          <td>{b['roc_auc']:.4f}</td>
          <td>{b['accuracy']*100:.1f}%</td>
          <td>{b['precision']*100:.1f}%</td>
          <td>{b['recall']*100:.1f}%</td>
          <td>{b['f1']*100:.1f}%</td>
        </tr>
        """
        for b in ml["benchmarks"]
    )

    watchlist_html = "\n".join(
        f"""
        <tr>
          <td><code>{r['shipment_id']}</code></td>
          <td>{r['warehouse_city']}</td>
          <td>{r['carrier_name']}</td>
          <td>{r['priority_level']}</td>
          <td>{r['distance_km']:,} km</td>
          <td><span class="badge {'badge-danger' if r['predicted_breach_prob'] >= 70 else 'badge-warn'}">{r['predicted_breach_prob']}%</span></td>
          <td>{'Breached' if r['is_late'] == 1 else 'On-Time'}</td>
        </tr>
        """
        for r in watchlist.to_dict(orient="records")
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Supply Chain OTIF, ABC-XYZ & Carrier SLA Analytics</title>
  <script src="https://cdn.plot.ly/plotly-2.32.0.min.js"></script>
  <style>
    :root {{
      --navy: #0f172a;
      --slate: #1e293b;
      --teal: #0d9488;
      --blue: #2563eb;
      --amber: #d97706;
      --red: #dc2626;
      --bg: #f1f5f9;
      --card: #ffffff;
      --border: #e2e8f0;
      --muted: #64748b;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--navy);
    }}
    header {{
      background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 60%, #0f766e 100%);
      color: #fff;
      padding: 24px 36px;
      box-shadow: 0 4px 18px rgba(15, 23, 42, 0.18);
    }}
    header h1 {{ margin: 0 0 6px 0; font-size: 24px; font-weight: 700; letter-spacing: -0.3px; }}
    header p {{ margin: 0; font-size: 13.5px; color: #cbd5e1; }}
    .header-meta {{
      display: flex; flex-wrap: wrap; gap: 10px; margin-top: 12px;
    }}
    .pill {{
      background: rgba(255,255,255,0.13);
      border: 1px solid rgba(255,255,255,0.22);
      padding: 4px 12px; border-radius: 999px; font-size: 12px; color: #f8fafc;
    }}
    .nav-tabs {{
      display: flex; gap: 8px; padding: 14px 36px 0 36px; background: #fff;
      border-bottom: 1px solid var(--border); flex-wrap: wrap;
    }}
    .tab-btn {{
      padding: 11px 18px; border: none; background: transparent; cursor: pointer;
      font-size: 14px; font-weight: 600; color: var(--muted);
      border-bottom: 3px solid transparent; transition: all 0.2s;
    }}
    .tab-btn:hover {{ color: var(--navy); }}
    .tab-btn.active {{ color: var(--blue); border-bottom-color: var(--blue); }}
    .container {{ max-width: 1400px; margin: 24px auto; padding: 0 28px 40px 28px; }}
    .kpi-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(205px, 1fr));
      gap: 16px; margin-bottom: 22px;
    }}
    .kpi-card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 14px;
      padding: 16px 18px; box-shadow: 0 2px 8px rgba(15,23,42,0.04);
      border-top: 4px solid var(--blue);
    }}
    .kpi-card.teal {{ border-top-color: var(--teal); }}
    .kpi-card.amber {{ border-top-color: var(--amber); }}
    .kpi-card.red {{ border-top-color: var(--red); }}
    .kpi-label {{ font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.4px; }}
    .kpi-value {{ font-size: 26px; font-weight: 700; margin: 6px 0 4px 0; color: var(--navy); }}
    .kpi-sub {{ font-size: 12px; color: var(--muted); }}
    .tab-panel {{ display: none; }}
    .tab-panel.active {{ display: block; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 20px; margin-bottom: 20px; }}
    .card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 14px;
      padding: 18px 20px; box-shadow: 0 2px 10px rgba(15,23,42,0.04); margin-bottom: 20px;
    }}
    .card h3 {{ margin: 0 0 4px 0; font-size: 16px; color: var(--navy); }}
    .card .sub {{ font-size: 12.5px; color: var(--muted); margin-bottom: 12px; }}
    .chart-box {{ width: 100%; height: 370px; }}
    .insight-banner {{
      background: #eff6ff; border-left: 4px solid var(--blue);
      padding: 12px 16px; border-radius: 8px; font-size: 13.5px; color: #1e3a8a; margin-bottom: 18px;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ padding: 9px 10px; text-align: left; border-bottom: 1px solid var(--border); }}
    th {{ background: #f8fafc; font-weight: 600; color: var(--slate); }}
    .highlight-row {{ background: #ecfdf5; }}
    .badge {{ padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 600; }}
    .badge-ok {{ background: #dcfce7; color: #166534; }}
    .badge-warn {{ background: #fef3c7; color: #92400e; }}
    .badge-danger {{ background: #fee2e2; color: #991b1b; }}
    @media (max-width: 768px) {{
      .grid-2 {{ grid-template-columns: 1fr; }}
      header, .nav-tabs, .container {{ padding-left: 16px; padding-right: 16px; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Enterprise Supply Chain, ABC-XYZ Inventory & Carrier SLA Analytics</h1>
    <p>End-to-End Star Schema Warehouse (SQLite + Power BI Ready) | Statistical Testing | Safety Stock Optimization | Predictive SLA Risk</p>
    <div class="header-meta">
      <span class="pill">33,896 Clean Shipments (2025–2026)</span>
      <span class="pill">6 Regional Hubs · 5 Carriers · 150 SKUs</span>
      <span class="pill">ML Best ROC-AUC: {ml['best_roc_auc']:.3f} ({ml['best_model']})</span>
      <span class="pill">Est. Annual Savings: {fmt_inr_cr_lakh(kpis['est_total_annual_savings_inr'])}</span>
    </div>
  </header>

  <div class="nav-tabs">
    <button class="tab-btn active" onclick="switchTab('overview', this)">1. Executive OTIF Overview</button>
    <button class="tab-btn" onclick="switchTab('bottlenecks', this)">2. Carrier & Lane Bottlenecks</button>
    <button class="tab-btn" onclick="switchTab('inventory', this)">3. ABC-XYZ & Safety Stock</button>
    <button class="tab-btn" onclick="switchTab('predictive', this)">4. ML SLA Risk & Statistics</button>
  </div>

  <div class="container">
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Total Shipments</div>
        <div class="kpi-value">{kpis['total_shipments']:,}</div>
        <div class="kpi-sub">Revenue: {fmt_inr_cr_lakh(kpis['total_revenue_inr'])}</div>
      </div>
      <div class="kpi-card teal">
        <div class="kpi-label">Overall OTIF %</div>
        <div class="kpi-value">{kpis['otif_pct']}%</div>
        <div class="kpi-sub">On-Time: {kpis['on_time_pct']}% · In-Full: {kpis['in_full_pct']}%</div>
      </div>
      <div class="kpi-card red">
        <div class="kpi-label">Total SLA Penalties (24M)</div>
        <div class="kpi-value">{fmt_inr_cr_lakh(kpis['total_sla_penalty_inr'])}</div>
        <div class="kpi-sub">Avg Late Delay: {kpis['avg_delay_days_when_late']} days</div>
      </div>
      <div class="kpi-card amber">
        <div class="kpi-label">Est. Annual Savings</div>
        <div class="kpi-value">{fmt_inr_cr_lakh(kpis['est_total_annual_savings_inr'])}</div>
        <div class="kpi-sub">SLA: {fmt_inr_cr_lakh(kpis['est_annual_sla_penalty_savings_inr'])} + Inv: {fmt_inr_cr_lakh(kpis['est_annual_carrying_savings_inr'])}</div>
      </div>
    </div>

    <!-- TAB 1 -->
    <div id="tab-overview" class="tab-panel active">
      <div class="insight-banner">
        <strong>Executive Takeaway:</strong> OTIF drops sharply during <strong>Q4 Peak (Oct–Dec)</strong> and <strong>Monsoon (Jul–Sep)</strong>. Fixing two congested carrier lanes and Tier-2 supplier short-ships unlocks <strong>{fmt_inr_cr_lakh(kpis['est_total_annual_savings_inr'])}/year</strong> in combined SLA penalty & carrying cost savings.
      </div>
      <div class="card">
        <h3>Monthly OTIF %, On-Time %, In-Full % & SLA Penalty Leakage</h3>
        <div class="sub">24-month trend with 3-month rolling OTIF average (SQL Window Function output)</div>
        <div id="chart-monthly-otif" class="chart-box"></div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Seasonal & Weather Regime Stress-Test</h3>
          <div class="sub">OTIF % vs. SLA Penalties across Q4 Peak, Monsoon, and Normal months</div>
          <div id="chart-seasonal" class="chart-box"></div>
        </div>
        <div class="card">
          <h3>Supplier Reliability vs. In-Full Fill Rate</h3>
          <div class="sub">Tier-2 suppliers exhibit significant lead-time slippage and partial fills</div>
          <div id="chart-suppliers" class="chart-box"></div>
        </div>
      </div>
    </div>

    <!-- TAB 2 -->
    <div id="tab-bottlenecks" class="tab-panel">
      <div class="insight-banner">
        <strong>Bottleneck Root Cause:</strong> <strong>SwiftHaul Logistics</strong> on the <strong>Delhi-NCR</strong> and <strong>Mumbai</strong> hubs drives disproportionate SLA breaches. Re-allocating 55% of Priority/Critical volume on those two lanes cuts annual penalty leakage substantially.
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Warehouse × Carrier SLA Breach % Heatmap</h3>
          <div class="sub">Darker red cells indicate severe lane congestion bottlenecks</div>
          <div id="chart-lane-heatmap" class="chart-box"></div>
        </div>
        <div class="card">
          <h3>Carrier Volume vs. SLA Breach % & Penalty Cost</h3>
          <div class="sub">Bubble size represents total SLA penalty INR incurred</div>
          <div id="chart-carrier-bubble" class="chart-box"></div>
        </div>
      </div>
    </div>

    <!-- TAB 3 -->
    <div id="tab-inventory" class="tab-panel">
      <div class="insight-banner">
        <strong>Inventory Optimization:</strong> Applying Pareto <strong>ABC (70/20/10 revenue)</strong> + demand volatility <strong>XYZ</strong> safety stock formulas identifies <strong>{fmt_inr_cr_lakh(kpis['est_annual_carrying_savings_inr'])}/year</strong> in excess carrying cost reduction across 150 SKUs.
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>9-Box ABC-XYZ Inventory Optimization Matrix</h3>
          <div class="sub">Color intensity = Annual Carrying Cost Savings Opportunity (₹ Lakhs)</div>
          <div id="chart-abc-matrix" class="chart-box"></div>
        </div>
        <div class="card">
          <h3>Top 12 SKUs by Excess Carrying Cost Savings</h3>
          <div class="sub">Right-sizing safety stock & reorder points eliminates overstocked hubs</div>
          <div id="chart-top-excess" class="chart-box"></div>
        </div>
      </div>
    </div>

    <!-- TAB 4 -->
    <div id="tab-predictive" class="tab-panel">
      <div class="grid-2">
        <div class="card">
          <h3>ROC Curve — Early-Warning SLA Breach Classifier</h3>
          <div class="sub">Predicts late delivery risk at dispatch time (zero post-dispatch data leakage)</div>
          <div id="chart-roc" class="chart-box"></div>
        </div>
        <div class="card">
          <h3>Top Dispatch-Time Drivers of SLA Breach (Permutation Importance)</h3>
          <div class="sub">Features with highest predictive contribution to ROC-AUC</div>
          <div id="chart-feat-imp" class="chart-box"></div>
        </div>
      </div>

      <div class="card">
        <h3>ML Model Benchmark Comparison</h3>
        <table>
          <thead><tr><th>Model</th><th>ROC-AUC</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1 Score</th></tr></thead>
          <tbody>{ml_bench_html}</tbody>
        </table>
      </div>

      <div class="card">
        <h3>Statistical Hypothesis Testing Summary</h3>
        <table>
          <thead><tr><th>Hypothesis Test</th><th>Comparison</th><th>Statistic</th><th>p-value</th><th>Result</th><th>Consulting Insight</th></tr></thead>
          <tbody>{hyp_rows_html}</tbody>
        </table>
      </div>

      <div class="card">
        <h3>Top 25 High-Risk Dispatch Watchlist (Sample Test Predictions)</h3>
        <table>
          <thead><tr><th>Shipment ID</th><th>Hub</th><th>Carrier</th><th>Priority</th><th>Distance</th><th>Predicted Breach Risk</th><th>Actual Outcome</th></tr></thead>
          <tbody>{watchlist_html}</tbody>
        </table>
      </div>
    </div>
  </div>

  <script>
    const DATA = {json.dumps(payload)};

    function switchTab(name, btn) {{
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.getElementById('tab-' + name).classList.add('active');
      btn.classList.add('active');
      window.dispatchEvent(new Event('resize'));
    }}

    // 1. Monthly OTIF Trend
    Plotly.newPlot('chart-monthly-otif', [
      {{ x: DATA.monthly.year_month, y: DATA.monthly.otif_pct, name: 'OTIF %', type: 'scatter', mode: 'lines+markers', line: {{ color: '#0d9488', width: 3 }} }},
      {{ x: DATA.monthly.year_month, y: DATA.monthly.rolling_3m_otif_pct, name: '3M Rolling OTIF %', type: 'scatter', mode: 'lines', line: {{ color: '#0f172a', width: 2, dash: 'dot' }} }},
      {{ x: DATA.monthly.year_month, y: DATA.monthly.on_time_pct, name: 'On-Time %', type: 'scatter', mode: 'lines', line: {{ color: '#2563eb', width: 2 }} }},
      {{ x: DATA.monthly.year_month, y: DATA.monthly.in_full_pct, name: 'In-Full %', type: 'scatter', mode: 'lines', line: {{ color: '#d97706', width: 2 }} }},
      {{ x: DATA.monthly.year_month, y: DATA.monthly.total_sla_penalty_inr.map(v => +(v/100000).toFixed(2)), name: 'SLA Penalty (₹ Lakhs)', type: 'bar', yaxis: 'y2', opacity: 0.25, marker: {{ color: '#dc2626' }} }}
    ], {{
      margin: {{ t: 20, r: 60, b: 45, l: 55 }},
      yaxis: {{ title: 'Performance (%)', range: [45, 100] }},
      yaxis2: {{ title: 'SLA Penalty (₹ Lakhs)', overlaying: 'y', side: 'right', showgrid: false }},
      legend: {{ orientation: 'h', y: -0.18 }},
      hovermode: 'x unified'
    }}, {{ responsive: true }});

    // 2. Seasonal Stress Test
    Plotly.newPlot('chart-seasonal', [
      {{ x: DATA.seasonal.season_regime, y: DATA.seasonal.otif_pct, name: 'OTIF %', type: 'bar', marker: {{ color: ['#dc2626', '#d97706', '#0d9488'] }} }},
      {{ x: DATA.seasonal.season_regime, y: DATA.seasonal.on_time_pct, name: 'On-Time %', type: 'bar', marker: {{ color: '#2563eb', opacity: 0.7 }} }}
    ], {{
      barmode: 'group', margin: {{ t: 20, r: 20, b: 50, l: 50 }},
      yaxis: {{ title: 'Rate (%)', range: [0, 100] }}, legend: {{ orientation: 'h', y: -0.2 }}
    }}, {{ responsive: true }});

    // 3. Supplier In-Full Rate
    Plotly.newPlot('chart-suppliers', [{{
      y: DATA.suppliers.supplier_name,
      x: DATA.suppliers.in_full_pct,
      type: 'bar',
      orientation: 'h',
      marker: {{ color: DATA.suppliers.supplier_tier.map(t => t === 'Tier-2' ? '#dc2626' : '#0d9488') }},
      text: DATA.suppliers.in_full_pct.map(v => v + '%'),
      textposition: 'outside'
    }}], {{
      margin: {{ t: 10, r: 45, b: 40, l: 190 }},
      xaxis: {{ title: 'In-Full Fulfillment %', range: [60, 105] }}
    }}, {{ responsive: true }});

    // 4. Lane Heatmap
    Plotly.newPlot('chart-lane-heatmap', [{{
      z: DATA.heatmap.z,
      x: DATA.heatmap.x,
      y: DATA.heatmap.y,
      type: 'heatmap',
      colorscale: [[0, '#10b981'], [0.5, '#fbbf24'], [1, '#dc2626']],
      text: DATA.heatmap.z.map(r => r.map(v => v + '%')),
      texttemplate: '%{{text}}',
      hovertemplate: 'Hub: %{{y}}<br>Carrier: %{{x}}<br>SLA Breach: %{{z}}%<extra></extra>'
    }}], {{ margin: {{ t: 20, r: 20, b: 70, l: 100 }} }}, {{ responsive: true }});

    // 5. Carrier Bubble
    Plotly.newPlot('chart-carrier-bubble', [{{
      x: DATA.carriers.total_shipments,
      y: DATA.carriers.sla_breach_pct,
      text: DATA.carriers.carrier_name,
      mode: 'markers+text',
      textposition: 'top center',
      marker: {{
        size: DATA.carriers.total_sla_penalty_inr.map(v => Math.sqrt(v) / 45),
        color: DATA.carriers.sla_breach_pct,
        colorscale: 'RdYlGn',
        reversescale: true,
        showscale: false
      }},
      hovertemplate: '%{{text}}<br>Shipments: %{{x:,}}<br>Breach Rate: %{{y}}%<extra></extra>'
    }}], {{
      margin: {{ t: 20, r: 20, b: 50, l: 55 }},
      xaxis: {{ title: 'Total Shipments Handled' }},
      yaxis: {{ title: 'SLA Breach Rate (%)' }}
    }}, {{ responsive: true }});

    // 6. ABC-XYZ Matrix
    Plotly.newPlot('chart-abc-matrix', [{{
      z: DATA.abc_matrix.z,
      x: DATA.abc_matrix.x,
      y: DATA.abc_matrix.y,
      type: 'heatmap',
      colorscale: 'YlGnBu',
      text: DATA.abc_matrix.text,
      texttemplate: '%{{text}}',
      hoverinfo: 'text'
    }}], {{ margin: {{ t: 20, r: 20, b: 60, l: 130 }} }}, {{ responsive: true }});

    // 7. Top Excess Carrying Cost SKUs
    Plotly.newPlot('chart-top-excess', [{{
      x: DATA.top_excess.sku,
      y: DATA.top_excess.savings_lakh,
      type: 'bar',
      marker: {{ color: '#0d9488' }},
      text: DATA.top_excess.segment,
      textposition: 'outside'
    }}], {{
      margin: {{ t: 20, r: 20, b: 85, l: 55 }},
      yaxis: {{ title: 'Annual Carrying Savings (₹ Lakhs)' }}
    }}, {{ responsive: true }});

    // 8. ROC Curve
    Plotly.newPlot('chart-roc', [
      {{ x: DATA.ml.roc_curve.fpr, y: DATA.ml.roc_curve.tpr, name: DATA.ml.best_model + ' (AUC=' + DATA.ml.best_roc_auc + ')', type: 'scatter', mode: 'lines', line: {{ color: '#2563eb', width: 3 }} }},
      {{ x: [0, 1], y: [0, 1], name: 'Random Baseline', type: 'scatter', mode: 'lines', line: {{ color: '#94a3b8', dash: 'dash' }} }}
    ], {{
      margin: {{ t: 20, r: 20, b: 50, l: 55 }},
      xaxis: {{ title: 'False Positive Rate' }},
      yaxis: {{ title: 'True Positive Rate' }},
      legend: {{ x: 0.45, y: 0.1 }}
    }}, {{ responsive: true }});

    // 9. Feature Importance
    const imp = [...DATA.ml.feature_importance].reverse();
    Plotly.newPlot('chart-feat-imp', [{{
      y: imp.map(d => d.feature),
      x: imp.map(d => d.importance),
      type: 'bar',
      orientation: 'h',
      marker: {{ color: '#1e3a5f' }}
    }}], {{
      margin: {{ t: 10, r: 25, b: 45, l: 155 }},
      xaxis: {{ title: 'Mean ROC-AUC Drop on Permutation' }}
    }}, {{ responsive: true }});
  </script>
</body>
</html>
"""
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"Saved Interactive HTML Dashboard to: {HTML_PATH}")


if __name__ == "__main__":
    build_dashboard()
