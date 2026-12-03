"""
Worker-level cluster bootstrap for the headline DiD estimates.

Resamples workers (with replacement) inside each site group, keeping each worker's
whole shift history together, and recomputes:
  * productivity DiD  (% of treated baseline, lines per paid hour)
  * recordable-incident rate DiD (per 200,000 hours)
Output: data/processed/bootstrap_ci.csv

Caveat: with only 2 treated and 2 control sites, site-level clustering is not possible,
so these intervals capture worker-to-worker noise, not site-to-site noise.

Usage:  python scripts/bootstrap_ci.py [--reps 2000]
"""
import argparse
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB, OUT = ROOT / "data" / "warehouse.db", ROOT / "data" / "processed" / "bootstrap_ci.csv"


def load():
    con = sqlite3.connect(DB)
    w = pd.read_sql_query("""
        SELECT worker_id, site_group, is_post,
               SUM(order_lines_picked) AS lines, SUM(paid_hours) AS hours
        FROM v_shift_kpis GROUP BY worker_id, site_group, is_post""", con)
    inc = pd.read_sql_query("""
        SELECT worker_id, CASE WHEN incident_date >= '2025-07-01' THEN 1 ELSE 0 END AS is_post,
               SUM(CASE WHEN severity IN ('recordable','lost_time') THEN 1 ELSE 0 END) AS rec
        FROM incidents GROUP BY 1, 2""", con)
    con.close()
    w = w.merge(inc, on=["worker_id", "is_post"], how="left").fillna({"rec": 0})
    # wide: one row per worker -> arrays of [lines_pre, lines_post, hrs_pre, hrs_post, rec_pre, rec_post]
    wide = w.pivot_table(index=["worker_id", "site_group"], columns="is_post",
                         values=["lines", "hours", "rec"], aggfunc="sum", fill_value=0)
    wide.columns = [f"{a}_{'post' if b else 'pre'}" for a, b in wide.columns]
    return wide.reset_index()


def stats(df):
    t = df.groupby("site_group")[["lines_pre", "lines_post", "hours_pre", "hours_post", "rec_pre", "rec_post"]].sum()
    lph_pre, lph_post = t.lines_pre / t.hours_pre, t.lines_post / t.hours_post
    r_pre, r_post = t.rec_pre * 2e5 / t.hours_pre, t.rec_post * 2e5 / t.hours_post
    c = "control"
    did_p = ((lph_post - lph_pre) - (lph_post[c] - lph_pre[c])) / lph_pre
    did_r = (r_post - r_pre) - (r_post[c] - r_pre[c])
    return did_p.drop(c), did_r.drop(c)


def main(reps: int, seed: int = 7) -> None:
    rng = np.random.default_rng(seed)
    wide = load()
    point_p, point_r = stats(wide)
    groups = {g: d for g, d in wide.groupby("site_group")}
    bp, br = [], []
    for _ in range(reps):
        sample = pd.concat([d.iloc[rng.integers(0, len(d), len(d))] for d in groups.values()])
        p, r = stats(sample)
        bp.append(p); br.append(r)
    bp, br = pd.DataFrame(bp), pd.DataFrame(br)
    out = pd.DataFrame({
        "productivity_did_pct": point_p,
        "productivity_ci_low": bp.quantile(0.025), "productivity_ci_high": bp.quantile(0.975),
        "trir_did": point_r,
        "trir_ci_low": br.quantile(0.025), "trir_ci_high": br.quantile(0.975),
    }).round(4)
    out.index.name = "site_group"
    out.to_csv(OUT)
    print(out.to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2000)
    main(ap.parse_args().reps)
