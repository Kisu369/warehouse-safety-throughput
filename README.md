# Warehouse Safety vs Fulfilment Throughput: Trade-off Analysis

**Do safety interventions slow a warehouse down? This project measures what three of them really cost and return.**

Ergonomic workflows make each pick slightly slower (~3% longer cycle time). They also remove about an hour of fatigue and injury downtime per worker-shift. The net result is a **+14.2% gain in order lines per paid labour hour**, measured against control sites with difference-in-differences. That works out to about 12 FTE of labour capacity a year and a **~5-month payback** on capex.

`SQL (SQLite)` · `Excel (live-formula model)` · `Python (pandas, matplotlib)` · `Difference-in-differences` · `Bootstrap CIs`

> **Data note:** the dataset is synthetic. `scripts/generate_data.py` simulates 6 fulfilment centres, 227 workers and ~71k worker-shifts for 2025. The effect sizes are modelling assumptions, not measurements from a real company. The point of the project is the analytical method, which carries over unchanged to real WMS/HRMS data.

![Productivity trend](reports/figures/productivity_trend.png)

---

## Business question

Operations leaders often treat safety and speed as a zero-sum trade. Slower, safer processes are assumed to cost throughput. This project tests that assumption by asking three things:

1. What is the **net** effect of each intervention on labour productivity once cycle-time penalties *and* downtime savings are counted?
2. **Where** does the change come from: pick speed, or time recovered?
3. Does it pay back, in both labour cost and injury cost?

## Study design

| Site | Group | Intervention (go-live 1 Jul 2025) |
|---|---|---|
| S1, S2 | **Ergonomic workflow** | Golden-zone slotting, lift-assist tables, 2-hour job rotation |
| S5 | Micro-breaks | Two mandatory 10-min stretch breaks per shift |
| S6 | Forklift zoning | 8 km/h speed cap and segregated pedestrian walkways |
| S3, S4 | Control | No change |

- **Metric:** order lines per **paid** labour hour. Downtime stays in the denominator, so time lost to fatigue or injury counts against productivity.
- **Estimator:** difference-in-differences, `(treated post − treated pre) − (control post − control pre)`. The control sites absorb the Oct–Nov festive peak and other network-wide drift.
- **Realism built in:** a 6-week adoption ramp after go-live, seasonal congestion, overtime in peak months, lost-time injuries that remove workers for days, and pick-error rework.

## Key findings

### 1. Ergonomic workflows: +14.2% net productivity

| | Pre (Jan–Jun) | Post (Jul–Dec) | Δ |
|---|---|---|---|
| Ergonomic sites: lines / paid hr | 48.10 | 53.88 | +5.78 |
| Control sites: lines / paid hr | 46.94 | 45.88 | −1.05 |
| **DiD** | | | **+6.83 lines/hr = +14.2%** (95% CI 13.9–14.5%)\* |

### 2. The gain comes from recovered time, not faster picking

Productivity splits exactly into `availability × pick speed`. In logs the DiD separates into two levers:

![Productivity bridge](reports/figures/productivity_bridge.png)

- **Pick speed −2.9%:** cycle time rose from 57.7 s to 59.0 s per line (lift-assist and rotation add handling steps).
- **Availability +18.1%:** productive share of the shift rose from 77% to 88%.
- Downtime fell by **64 minutes per worker-shift** against control. Fatigue recovery accounts for −52 min and injury/first-aid for −15 min.

![Downtime by cause](reports/figures/downtime_by_cause.png)

### 3. Not every safety intervention pays for itself in throughput

| Intervention | Net productivity (DiD) | Mechanism | Recordable rate (TRIR) DiD |
|---|---|---|---|
| **Ergonomic workflow** | **+14.2%** | Large downtime cut outweighs small cycle penalty | **−43.9** (CI −77.9 to −11.6) |
| Micro-breaks | +3.5% | Fatigue −24 min, but planned breaks add +18 min | inconclusive |
| Forklift zoning | −4.7% | Speed cap adds travel time (+4.5% cycle) and saves little downtime | −22.7 (CI crosses 0) |

Forklift zoning still cut lost-time cases (5 → 1). Its case rests on safety, not throughput, and the model makes that trade-off explicit.

### 4. Economics (ergonomic sites, annualised, `excel/` → Cost_Impact)

| Item | Value |
|---|---|
| Labour hours freed for the same volume | ~30,200 hrs/yr (≈ 12 FTE) |
| Labour cost avoided | ₹54.4 lakh/yr |
| Injury cost avoided (control-adjusted) | ₹29.8 lakh/yr (noisy; small incident counts) |
| Capex | ₹35.5 lakh |
| **Payback** | **~5 months** |
| Labour cost per good order line | ₹3.73 → ₹3.40 (control: ₹3.79 → ₹3.99) |

\*Worker-level cluster bootstrap, 2,000 reps (`scripts/bootstrap_ci.py`). With only 2 treated and 2 control sites, site-level uncertainty is not captured, so real-world intervals would be wider.

---

## Excel model

`excel/safety_throughput_model.xlsx` contains **399 live formulas and no hard-coded results**. Change a blue input cell and everything downstream recalculates.

| Sheet | What it does |
|---|---|
| Assumptions | Go-live month, shift length, overtime multiplier (2×, Factories Act s.59), capex |
| Monthly_Data | SQL extract plus derived lines/hr and availability |
| DiD_Model | `SUMIFS` DiD per group, plus the log availability/speed bridge |
| Cost_Impact | Counterfactual hours, FTE freed, labour and injury savings, payback, ROI |
| Sensitivity | Grid of cycle-time penalty (0–8%) × downtime recovered (0–90 min) → net productivity, colour-scaled |
| Safety | TRIR, LTIFR, injury cost per 1,000 hrs |
| Charts | Native Excel line and bar charts |

Rule of thumb from the sensitivity grid: **each ~4 minutes of downtime recovered per shift offsets ~1% of cycle-time penalty.**

## SQL layer

| File | Purpose |
|---|---|
| `00_schema.sql` | 6-table schema with keys, checks and indexes |
| `01_view_shift_kpis.sql` | Shift-grain view: downtime pivoted with conditional aggregation, period flags |
| `02_baseline_kpis.sql` | Pre-period comparability check across sites |
| `03_did_productivity.sql` | Difference-in-differences on lines per paid hour |
| `04_productivity_bridge.sql` | Log decomposition into availability vs speed levers |
| `05_downtime_decomposition.sql` | Unpivot (`UNION ALL`) + DiD by downtime cause |
| `06_safety_outcomes.sql` | TRIR / LTIFR (OSHA 200k-hour convention), lost days, injury cost |
| `07_cost_per_order.sql` | Fully loaded labour + injury cost per good order line |
| `08_monthly_trend.sql` | Monthly series feeding the Excel model |

### Data model

```mermaid
erDiagram
    sites ||--o{ workers : employs
    sites ||--o| interventions : receives
    workers ||--o{ shifts : works
    shifts ||--o{ downtime_events : logs
    workers ||--o{ incidents : involved_in
```

## Reproduce

```bash
pip install -r requirements.txt
python scripts/run_all.py        # generate data → SQL → bootstrap → figures → Excel  (~30 s)
```

Steps can also be run one at a time: `generate_data.py` · `run_sql.py` · `bootstrap_ci.py` · `make_figures.py` · `build_excel.py`. All randomness is seeded (`--seed 42`), so results are identical on every run.

```
├── data/
│   ├── raw/            # simulated source tables (CSV)
│   └── processed/      # SQL query outputs (CSV)
├── sql/                # schema + 8 analysis queries
├── scripts/            # Python pipeline
├── excel/              # live-formula decision model
└── reports/figures/    # charts used above
```

## Limitations and next steps

- **Synthetic data.** Effect sizes are assumptions. The next step is to apply the same pipeline to real WMS pick logs and HR incident records.
- **Few sites.** Two treated and two control sites; a real rollout should stagger go-live across more sites (event-study design).
- **Parallel trends** is assumed. The pre-period lines in the trend chart move together, which supports it, but a formal pre-trend test would strengthen the result.
- **Incident counts are small** (~280 in total). Simulated incident rates are deliberately higher than industry norms so the safety effects are detectable; treat the safety findings as directional.

---

**Author:** Kshitij Kumar · [@Kisu369](https://github.com/Kisu369)  
