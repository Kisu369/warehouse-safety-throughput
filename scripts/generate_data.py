"""
Generate a synthetic warehouse-operations dataset (Jan-Dec 2025).

Six fulfillment centres; three safety interventions roll out on 1 Jul 2025:
  S1, S2  Ergonomic workflow redesign  (golden-zone slotting, lift-assist, job rotation)
  S5      Mandatory micro-breaks       (2 x 10-min stretch breaks per shift)
  S6      Forklift pedestrian zoning   (speed limits + segregated walkways)
  S3, S4  Control sites (no change)

Every number here is SIMULATED. Effect sizes are assumptions chosen to be
plausible, not measurements from a real warehouse.

Usage:  python scripts/generate_data.py  [--seed 42]
Output: data/raw/*.csv
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

GO_LIVE = pd.Timestamp("2025-07-01")
RAMP_DAYS = 42  # six-week adoption / learning curve
START, END = "2025-01-01", "2025-12-31"
SHIFT_MIN = 480  # 8 paid hours

SITES = pd.DataFrame({
    "site_id":   ["S1", "S2", "S3", "S4", "S5", "S6"],
    "site_name": ["Gurugram FC", "Bhiwandi FC", "Hosur FC", "Kolkata FC", "Jaipur FC", "Lucknow FC"],
    "group":     ["ergonomic", "ergonomic", "control", "control", "micro_breaks", "forklift_zoning"],
    "headcount": [42, 38, 40, 36, 34, 37],
    "base_cycle_sec": [58, 61, 59, 62, 60, 57],  # seconds per order line while actively picking
})

INTERVENTIONS = pd.DataFrame({
    "site_id":      ["S1", "S2", "S5", "S6"],
    "intervention": ["ergonomic_workflow", "ergonomic_workflow", "micro_breaks", "forklift_zoning"],
    "start_date":   [GO_LIVE.date()] * 4,
    "capex_inr":    [1_850_000, 1_700_000, 0, 950_000],
    "description": [
        "Golden-zone slotting, lift-assist tables, 2-hour job rotation",
        "Golden-zone slotting, lift-assist tables, 2-hour job rotation",
        "Two mandatory 10-minute stretch breaks per shift",
        "Forklift speed cap 8 km/h and segregated pedestrian walkways",
    ],
})

# Downtime model: mean minutes lost per worker-shift, by category.
BASE_DT = {"fatigue_recovery": 62, "injury_first_aid": 22, "equipment": 16, "congestion": 14, "planned_break": 0}

# Post-go-live multipliers / additions per intervention (assumptions)
EFFECTS = {
    "ergonomic_workflow": dict(cycle=1.035, dt_mult={"fatigue_recovery": 0.17, "injury_first_aid": 0.27},
                               dt_add={}, inj_mult=0.38, err_mult=0.70),
    "micro_breaks":       dict(cycle=0.99, dt_mult={"fatigue_recovery": 0.62, "injury_first_aid": 0.80},
                               dt_add={"planned_break": 20}, inj_mult=0.75, err_mult=0.90),
    "forklift_zoning":    dict(cycle=1.060, dt_mult={"injury_first_aid": 0.85, "congestion": 1.15},
                               dt_add={}, inj_mult=0.55, err_mult=1.00),
}

INCIDENT_TYPES = ["strain_sprain", "slip_trip", "struck_by", "forklift_contact"]
BASE_INC_RATE = 0.0045  # recordable incidents per worker-shift (pre-intervention)
SEVERITY = {"first_aid": (0.55, 0, 3_000), "recordable": (0.30, 0, 18_000), "lost_time": (0.15, None, 65_000)}


def main(seed: int) -> None:
    rng = np.random.default_rng(seed)
    rng_inc = np.random.default_rng(seed + 1)  # separate stream so incident draws don't shift operations data
    RAW.mkdir(parents=True, exist_ok=True)
    site_group = dict(zip(SITES.site_id, SITES.group))
    site_int = dict(zip(INTERVENTIONS.site_id, INTERVENTIONS.intervention))

    # ---- workers ---------------------------------------------------------
    workers = []
    wid = 1
    for s in SITES.itertuples():
        for _ in range(s.headcount):
            tenure = int(rng.gamma(2.0, 9.0)) + 1
            workers.append(dict(
                worker_id=f"W{wid:04d}", site_id=s.site_id, tenure_months=tenure,
                hourly_wage_inr=round(float(rng.normal(165, 15)) + 0.6 * min(tenure, 48), 2),
                skill_factor=round(float(np.clip(rng.normal(1.0, 0.06) - 0.001 * min(tenure, 60), 0.85, 1.15)), 3),
            ))
            wid += 1
    workers = pd.DataFrame(workers)

    # ---- calendar --------------------------------------------------------
    days = pd.date_range(START, END, freq="D")
    days = days[days.dayofweek < 6]  # Mon-Sat operations
    # Demand seasonality: festive peak Oct-Nov
    season = {1: 0.95, 2: 0.93, 3: 0.97, 4: 0.98, 5: 1.00, 6: 0.99,
              7: 1.00, 8: 1.02, 9: 1.05, 10: 1.12, 11: 1.15, 12: 1.04}

    shifts, downtime, incidents = [], [], []
    absent_until = {}  # worker -> date they return after lost-time injury
    shift_id = inc_id = ev_id = 0

    for d in days:
        post = d >= GO_LIVE
        for w in workers.itertuples():
            if absent_until.get(w.worker_id, d) > d:
                continue
            grp = site_group[w.site_id]
            eff = EFFECTS.get(site_int.get(w.site_id)) if post and grp != "control" else None
            # Adoption ramp: effects phase in linearly over the first RAMP_DAYS after go-live
            ramp = min(1.0, ((d - GO_LIVE).days + 1) / RAMP_DAYS) if eff else 0.0
            base_cycle = SITES.set_index("site_id").at[w.site_id, "base_cycle_sec"]

            # Peak season adds congestion + fatigue at every site (common shock)
            peak = season[d.month]
            dt = {}
            for cat, mu in BASE_DT.items():
                m = mu * (peak ** 2 if cat in ("fatigue_recovery", "congestion") else 1.0)
                if eff:
                    m = m * (1 + (eff["dt_mult"].get(cat, 1.0) - 1) * ramp) + eff["dt_add"].get(cat, 0) * ramp
                dt[cat] = max(0, int(round(rng.gamma(4.0, m / 4.0)))) if m > 0 else 0
            total_dt = min(sum(dt.values()), 300)

            overtime = 120 if (peak >= 1.10 and rng.random() < 0.35) else 0
            paid_min = SHIFT_MIN + overtime
            productive_min = max(paid_min - total_dt, 60)

            cycle = base_cycle * w.skill_factor * (1 + (eff["cycle"] - 1) * ramp if eff else 1.0) * rng.normal(1.0, 0.04)
            # Small common drift (process learning across the network): -1.5% over the year
            cycle *= 1 - 0.015 * (d.dayofyear / 365)
            lines = int(productive_min * 60 / cycle)
            err_rate = 0.022 * (1 + (eff["err_mult"] - 1) * ramp if eff else 1.0)
            errors = int(rng.binomial(lines, err_rate))

            shift_id += 1
            shifts.append((shift_id, w.site_id, w.worker_id, d.date(), paid_min / 60, overtime / 60,
                           round(cycle, 2), lines, errors))
            for cat, mins in dt.items():
                if mins > 0:
                    ev_id += 1
                    downtime.append((ev_id, shift_id, cat, mins))

            # ---- incidents ----------------------------------------------
            rate = BASE_INC_RATE * peak * (1 + (eff["inj_mult"] - 1) * ramp if eff else 1.0)
            if rng_inc.random() < rate:
                inc_id += 1
                if grp == "forklift_zoning":
                    p = [0.40, 0.20, 0.15, 0.25] if not post else [0.55, 0.27, 0.13, 0.05]
                else:
                    p = [0.55, 0.25, 0.12, 0.08] if not (post and grp == "ergonomic") else [0.35, 0.35, 0.18, 0.12]
                itype = rng_inc.choice(INCIDENT_TYPES, p=p)
                sev = rng_inc.choice(list(SEVERITY), p=[v[0] for v in SEVERITY.values()])
                lost = int(rng_inc.integers(2, 15)) if sev == "lost_time" else 0
                cost = SEVERITY[sev][2] * float(rng_inc.lognormal(0, 0.35)) + lost * 1_500
                incidents.append((inc_id, w.site_id, w.worker_id, d.date(), itype, sev, lost, round(cost, 0)))
                if lost:
                    absent_until[w.worker_id] = d + pd.Timedelta(days=lost)

    pd.DataFrame(shifts, columns=["shift_id", "site_id", "worker_id", "shift_date", "paid_hours",
                                  "overtime_hours", "avg_cycle_sec", "order_lines_picked", "pick_errors"]
                 ).to_csv(RAW / "shifts.csv", index=False)
    pd.DataFrame(downtime, columns=["event_id", "shift_id", "category", "minutes"]).to_csv(RAW / "downtime_events.csv", index=False)
    pd.DataFrame(incidents, columns=["incident_id", "site_id", "worker_id", "incident_date", "incident_type",
                                     "severity", "lost_days", "direct_cost_inr"]).to_csv(RAW / "incidents.csv", index=False)
    workers.drop(columns="skill_factor").to_csv(RAW / "workers.csv", index=False)
    SITES.drop(columns="base_cycle_sec").to_csv(RAW / "sites.csv", index=False)
    INTERVENTIONS.to_csv(RAW / "interventions.csv", index=False)
    print(f"shifts={len(shifts):,}  downtime_events={len(downtime):,}  incidents={len(incidents):,}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    main(ap.parse_args().seed)
