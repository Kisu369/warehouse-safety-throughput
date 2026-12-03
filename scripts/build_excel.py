"""
Build excel/safety_throughput_model.xlsx from the SQL outputs in data/processed/.
Every KPI in the workbook is a live Excel formula on top of the SQL extracts, so
reviewers can change an assumption (blue cells) and watch the model update.

Usage:  python scripts/build_excel.py
"""
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.comments import Comment
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "excel" / "safety_throughput_model.xlsx"

F = "Arial"
BLUE, GREEN, BLACK = "0000FF", "008000", "000000"
HDR_FILL = PatternFill("solid", fgColor="1F3A5F")
KEY_FILL = PatternFill("solid", fgColor="FFFF00")
OUT_FILL = PatternFill("solid", fgColor="E8F1E4")
thin = Side(style="thin", color="BFBFBF")
BOX = Border(top=thin, bottom=thin, left=thin, right=thin)
GROUPS = ["ergonomic", "micro_breaks", "forklift_zoning", "control"]
LABEL = {"ergonomic": "Ergonomic workflow", "micro_breaks": "Micro-breaks",
         "forklift_zoning": "Forklift zoning", "control": "Control"}


def font(color=BLACK, bold=False, size=10, italic=False):
    return Font(name=F, color=color, bold=bold, size=size, italic=italic)


def header(ws, row, values, col=1):
    for i, v in enumerate(values):
        c = ws.cell(row=row, column=col + i, value=v)
        c.font = Font(name=F, bold=True, color="FFFFFF", size=10)
        c.fill = HDR_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BOX


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = font(bold=True, size=14)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = font(italic=True, color="595959")
    ws.sheet_view.showGridLines = False


def widths(ws, w):
    for i, x in enumerate(w, 1):
        ws.column_dimensions[get_column_letter(i)].width = x


def main() -> None:
    monthly = pd.read_csv(PROC / "monthly_trend.csv")
    safety = pd.read_csv(PROC / "safety_outcomes.csv")
    wb = Workbook()

    # ------------------------------------------------------------------ README
    ws = wb.active
    ws.title = "README"
    title(ws, "Warehouse Safety vs Fulfilment Throughput — Trade-off Model",
          "Synthetic data (6 sites, Jan–Dec 2025). Interventions go live 1 Jul 2025.")
    rows = [
        ("Question", "Do safety interventions slow fulfilment down, and if so, does reduced downtime pay it back?"),
        ("Method", "Difference-in-differences (DiD): change at treated sites minus change at control sites (S3, S4) over the same months."),
        ("Productivity", "Order lines picked per PAID labour hour (downtime stays in the denominator, so lost time is penalised)."),
        ("Sheets", "Assumptions → Monthly_Data (SQL extract) → DiD_Model → Cost_Impact → Sensitivity → Safety → Charts"),
        ("", ""),
        ("Colour legend", ""),
        ("Blue text", "Hard-coded input or SQL extract — safe to edit"),
        ("Black text", "Formula — do not overwrite"),
        ("Green text", "Formula pulling from another sheet"),
        ("Yellow fill", "Key assumption"),
        ("Green fill", "Headline output"),
        ("", ""),
        ("Data note", "All figures are simulated with scripts/generate_data.py; they illustrate the method, not a real company."),
    ]
    for i, (a, b) in enumerate(rows, 4):
        ws.cell(row=i, column=1, value=a).font = font(bold=True)
        ws.cell(row=i, column=2, value=b).font = font()
    ws["A10"].font = font(BLUE, bold=True)
    ws["A12"].font = font(GREEN, bold=True)
    ws["A13"].fill = KEY_FILL
    ws["A14"].fill = OUT_FILL
    widths(ws, [16, 110])

    # ------------------------------------------------------------- Assumptions
    wa = wb.create_sheet("Assumptions")
    title(wa, "Assumptions", "Edit blue cells; everything downstream recalculates.")
    header(wa, 4, ["Assumption", "Value", "Unit", "Source / note"])
    assumptions = [
        ("Go-live month", "2025-07", "YYYY-MM", "Intervention start date (interventions table)"),
        ("Paid shift length", 480, "minutes", "8-hour shift"),
        ("Overtime pay multiplier", 2.0, "x base", "Factories Act, 1948, s.59 — overtime at twice the ordinary rate"),
        ("Ergonomic capex (S1 + S2)", 3_550_000, "INR", "interventions table: 18.5 lakh + 17.0 lakh"),
        ("Forklift zoning capex (S6)", 950_000, "INR", "interventions table"),
        ("Months of post-period data", 6, "months", "Jul–Dec 2025; used to annualise"),
    ]
    for i, (a, v, u, s) in enumerate(assumptions, 5):
        wa.cell(row=i, column=1, value=a).font = font()
        c = wa.cell(row=i, column=2, value=v)
        c.font = font(BLUE)
        c.fill = KEY_FILL
        wa.cell(row=i, column=3, value=u).font = font()
        wa.cell(row=i, column=4, value=s).font = font(italic=True, color="595959")
    wa["B7"].number_format = "0.0x"
    wa["B8"].number_format = "#,##0"
    wa["B9"].number_format = "#,##0"
    widths(wa, [30, 14, 10, 70])
    GO, SHIFT, OTM, CAPEX_E, CAPEX_F, MONTHS = ("Assumptions!$B$5", "Assumptions!$B$6", "Assumptions!$B$7",
                                                "Assumptions!$B$8", "Assumptions!$B$9", "Assumptions!$B$10")

    # ------------------------------------------------------------ Monthly_Data
    wm = wb.create_sheet("Monthly_Data")
    title(wm, "Monthly extract (sql/08_monthly_trend.sql)", "Blue = SQL output; black = derived formulas.")
    cols = ["Month", "Group", "Order lines", "Good lines", "Paid hours", "Overtime hours",
            "Downtime hours", "Wtd cycle (sec)", "Labour cost (INR)", "Period", "Lines / paid hr", "Availability"]
    header(wm, 4, cols)
    r0 = 5
    for i, row in enumerate(monthly.itertuples(index=False)):
        r = r0 + i
        vals = [row.month, row.site_group, row.lines, row.good_lines, row.paid_hours, row.overtime_hours,
                row.downtime_hours, row.wtd_cycle_sec, row.labour_cost_inr]
        for j, v in enumerate(vals, 1):
            c = wm.cell(row=r, column=j, value=v)
            c.font = font(BLUE)
        wm.cell(row=r, column=10, value=f'=IF(A{r}>={GO},"post","pre")').font = font(GREEN)
        wm.cell(row=r, column=11, value=f"=IF(E{r}=0,0,C{r}/E{r})").font = font()
        wm.cell(row=r, column=12, value=f"=IF(E{r}=0,0,1-G{r}/E{r})").font = font()
        for j, fmt in zip(range(3, 13), ["#,##0", "#,##0", "#,##0", "#,##0", "#,##0", "0.00",
                                         "#,##0", None, "0.00", "0.0%"]):
            if fmt:
                wm.cell(row=r, column=j).number_format = fmt
    rN = r0 + len(monthly) - 1
    widths(wm, [10, 16, 12, 12, 11, 11, 11, 11, 14, 8, 12, 12])
    wm.freeze_panes = "A5"
    rng = lambda col: f"Monthly_Data!${col}${r0}:${col}${rN}"  # noqa: E731
    M, G, L, GL, PH, OT, DH, CY, LC, P = (rng(c) for c in "ABCDEFGHIJ")

    # --------------------------------------------------------------- DiD_Model
    wd = wb.create_sheet("DiD_Model")
    title(wd, "Difference-in-differences: lines per paid labour hour",
          "DiD = (treated post − treated pre) − (control post − control pre). Control = sites S3, S4.")
    header(wd, 4, ["Group", "LPH pre", "LPH post", "Δ treated", "Δ control", "DiD (lines/hr)",
                   "DiD % of baseline"])
    did_row = {}
    for i, g in enumerate(GROUPS):
        r = 5 + i
        did_row[g] = r
        wd.cell(row=r, column=1, value=g).font = font(BLUE)
        wd.cell(row=r, column=2, value=f'=SUMIFS({L},{G},$A{r},{P},"pre")/SUMIFS({PH},{G},$A{r},{P},"pre")').font = font(GREEN)
        wd.cell(row=r, column=3, value=f'=SUMIFS({L},{G},$A{r},{P},"post")/SUMIFS({PH},{G},$A{r},{P},"post")').font = font(GREEN)
        wd.cell(row=r, column=4, value=f"=C{r}-B{r}").font = font()
        wd.cell(row=r, column=5, value="=$C$8-$B$8").font = font()
        wd.cell(row=r, column=6, value=f"=D{r}-E{r}").font = font()
        wd.cell(row=r, column=7, value=f"=F{r}/B{r}").font = font(bold=(g == "ergonomic"))
        for c in range(2, 7):
            wd.cell(row=r, column=c).number_format = "0.00;(0.00);-"
        wd.cell(row=r, column=7).number_format = "0.0%;(0.0%);-"
    wd["G5"].fill = OUT_FILL
    wd["G5"].comment = Comment("Headline: net productivity gain from ergonomic workflows after netting out "
                               "the network-wide trend seen at control sites.", "model")

    # Bridge: availability x speed
    wd["A11"] = "Productivity bridge — LPH = availability × lines per productive hour"
    wd["A11"].font = font(bold=True, size=11)
    wd["A12"] = "ln(LPH) splits additively, so the DiD in logs separates the downtime lever from the cycle-time lever."
    wd["A12"].font = font(italic=True, color="595959")
    header(wd, 13, ["Group", "Avail. pre", "Avail. post", "Cycle pre (s)", "Cycle post (s)",
                    "Δ downtime/shift pre (min)", "Δ downtime/shift post (min)",
                    "ln Δ avail.", "ln Δ speed", "DiD avail. (log)", "DiD speed (log)", "Net change"])
    br_row = {}
    for i, g in enumerate(GROUPS):
        r = 14 + i
        br_row[g] = r
        wd.cell(row=r, column=1, value=g).font = font(BLUE)
        for col, per in ((2, "pre"), (3, "post")):
            wd.cell(row=r, column=col, value=f'=1-SUMIFS({DH},{G},$A{r},{P},"{per}")/SUMIFS({PH},{G},$A{r},{P},"{per}")').font = font(GREEN)
        for col, per in ((4, "pre"), (5, "post")):
            wd.cell(row=r, column=col, value=(f'=SUMPRODUCT(({G}=$A{r})*({P}="{per}")*{CY}*{L})'
                                              f'/SUMIFS({L},{G},$A{r},{P},"{per}")')).font = font(GREEN)
        wd.cell(row=r, column=6, value=f"=(1-B{r})*{SHIFT}").font = font(GREEN)
        wd.cell(row=r, column=7, value=f"=(1-C{r})*{SHIFT}").font = font(GREEN)
        wd.cell(row=r, column=8, value=f"=LN(C{r}/B{r})").font = font()
        wd.cell(row=r, column=9, value=f"=LN(($C{did_row[g]}/C{r})/($B{did_row[g]}/B{r}))").font = font()
        wd.cell(row=r, column=10, value=f"=H{r}-$H$17").font = font()
        wd.cell(row=r, column=11, value=f"=I{r}-$I$17").font = font()
        wd.cell(row=r, column=12, value=f"=EXP(J{r}+K{r})-1").font = font()
        for c in (2, 3):
            wd.cell(row=r, column=c).number_format = "0.0%"
        for c in (4, 5, 6, 7):
            wd.cell(row=r, column=c).number_format = "0.0"
        for c in (8, 9, 10, 11):
            wd.cell(row=r, column=c).number_format = "0.000;(0.000);-"
        wd.cell(row=r, column=12).number_format = "0.0%;(0.0%);-"
    wd["F13"].value, wd["G13"].value = "Downtime / shift pre (min)", "Downtime / shift post (min)"
    wd["L14"].fill = OUT_FILL
    wd["A19"] = "Reading: for ergonomic sites the speed lever is negative (slower cycles) but the availability lever is far larger."
    wd["A19"].font = font(italic=True, color="595959")
    widths(wd, [18, 11, 11, 12, 12, 14, 14, 11, 11, 12, 12, 11])

    # ------------------------------------------------------------- Cost_Impact
    wc = wb.create_sheet("Cost_Impact")
    title(wc, "Ergonomic workflow — annualised cost impact",
          "Counterfactual LPH = treated baseline + control trend. Savings = labour hours not needed for the same volume.")
    header(wc, 4, ["Line item", "Value", "Unit", "Formula logic"])
    E = did_row["ergonomic"]
    items = [
        ("Post-period order lines (ergonomic)", f'=SUMIFS({L},{G},"ergonomic",{P},"post")', "#,##0", "lines", "SQL extract"),
        ("Annualised order lines", f"=B5*12/{MONTHS}", "#,##0", "lines/yr", "post run-rate × 12"),
        ("Actual LPH (post)", f"=DiD_Model!C{E}", "0.00", "lines/hr", "DiD_Model"),
        ("Counterfactual LPH (no intervention)", f"=DiD_Model!B{E}+DiD_Model!E{E}", "0.00", "lines/hr", "baseline + control trend"),
        ("Paid hours needed — counterfactual", "=B6/B8", "#,##0", "hrs/yr", "volume ÷ counterfactual LPH"),
        ("Paid hours needed — actual", "=B6/B7", "#,##0", "hrs/yr", "volume ÷ actual LPH"),
        ("Labour hours freed", "=B9-B10", "#,##0", "hrs/yr", ""),
        ("FTE equivalent", "=B11/(2496)", "0.0", "FTE", "2,496 hrs = 8 h × 312 days"),
        ("Loaded cost per paid hour", (f'=SUMIFS({LC},{G},"ergonomic",{P},"post")'
                                       f'/SUMIFS({PH},{G},"ergonomic",{P},"post")'), "#,##0.00", "INR/hr", "incl. overtime premium"),
        ("Labour cost avoided", "=B11*B13", "#,##0", "INR/yr", "hours freed × cost/hr"),
        ("Injury cost per 1,000 hrs — ergonomic pre", "=Safety!K5", "#,##0", "INR", "Safety sheet"),
        ("Injury cost per 1,000 hrs — ergonomic post", "=Safety!K6", "#,##0", "INR", "Safety sheet"),
        ("Control-site change in injury cost per 1,000 hrs", "=Safety!K4-Safety!K3", "#,##0;(#,##0)", "INR", "trend adjustment"),
        ("Injury cost avoided", "=((B15-B16)+B17)*B10/1000", "#,##0;(#,##0)", "INR/yr", "DiD × annual hours"),
        ("Total annual benefit", "=B14+B18", "#,##0", "INR/yr", ""),
        ("Capex", f"={CAPEX_E}", "#,##0", "INR", "Assumptions"),
        ("Payback period", "=IF(B19<=0,\"n/a\",B20/(B19/12))", "0.0", "months", "capex ÷ monthly benefit"),
        ("First-year ROI", "=IF(B20=0,0,(B19-B20)/B20)", "0%", "", "(benefit − capex) ÷ capex"),
    ]
    for i, (lab, f, fmt, unit, note) in enumerate(items, 5):
        wc.cell(row=i, column=1, value=lab).font = font(bold=lab in ("Total annual benefit", "Payback period"))
        c = wc.cell(row=i, column=2, value=f)
        c.font = font(GREEN if "!" in f else BLACK)
        c.number_format = fmt
        wc.cell(row=i, column=3, value=unit).font = font()
        wc.cell(row=i, column=4, value=note).font = font(italic=True, color="595959")
    wc["B12"].comment = Comment("Hard-coded: 2,496 annual hours per FTE = 8 h × 312 working days (Mon–Sat).", "model")
    for ref in ("B19", "B21"):
        wc[ref].fill = OUT_FILL
    widths(wc, [44, 16, 10, 40])

    # ------------------------------------------------------------- Sensitivity
    wsn = wb.create_sheet("Sensitivity")
    title(wsn, "Sensitivity — net productivity change vs cycle delay and downtime recovered",
          "Net = [(1 − (D₀ − x)/S) ÷ (1 − D₀/S)] ÷ (1 + c) − 1, with D₀ = baseline downtime, S = shift length.")
    wsn["A4"], wsn["B4"] = "Baseline downtime D₀ (min/shift)", f"=DiD_Model!F{br_row['ergonomic']}"
    wsn["A4"].font, wsn["B4"].font = font(bold=True), font(GREEN)
    wsn["B4"].number_format = "0.0"
    wsn["A5"], wsn["B5"] = "Observed point (control-adjusted)", "Cycle ≈ +3% slower, downtime ≈ −64 min/shift → ≈ +14% net"
    wsn["A5"].font, wsn["B5"].font = font(bold=True), font(italic=True, color="595959")
    wsn["A7"] = "Cycle-time penalty ↓  /  Downtime recovered (min/shift) →"
    wsn["A7"].font = font(bold=True)
    mins = list(range(0, 91, 10))
    pens = [i / 100 for i in range(0, 9)]
    for j, m in enumerate(mins, 2):
        c = wsn.cell(row=8, column=j, value=m)
        c.font, c.fill, c.alignment = Font(name=F, bold=True, color=BLUE), PatternFill("solid", fgColor="DDE6F0"), Alignment(horizontal="center")
    for i, p in enumerate(pens, 9):
        c = wsn.cell(row=i, column=1, value=p)
        c.font, c.number_format, c.fill = Font(name=F, bold=True, color=BLUE), "0.0%", PatternFill("solid", fgColor="DDE6F0")
        for j in range(2, 2 + len(mins)):
            col = get_column_letter(j)
            cell = wsn.cell(row=i, column=j,
                            value=f"=((1-($B$4-{col}$8)/{SHIFT})/(1-$B$4/{SHIFT}))/(1+$A{i})-1")
            cell.font, cell.number_format, cell.border = font(), "0.0%;[Red](0.0%);-", BOX
    last = f"{get_column_letter(1 + len(mins))}{8 + len(pens)}"
    wsn.conditional_formatting.add(f"B9:{last}", ColorScaleRule(start_type="min", start_color="F8696B",
                                                                 mid_type="num", mid_value=0, mid_color="FFFFFF",
                                                                 end_type="max", end_color="63BE7B"))
    wsn["A19"] = "Break-even: roughly every 4 minutes of downtime recovered per shift offsets 1% of cycle-time penalty."
    wsn["A19"].font = font(italic=True, color="595959")
    widths(wsn, [34] + [9] * len(mins))

    # ------------------------------------------------------------------ Safety
    wsf = wb.create_sheet("Safety")
    title(wsf, "Safety outcomes (sql/06_safety_outcomes.sql)  —  TRIR = recordables × 200,000 ÷ hours; "
               "simulated rates are deliberately elevated so a ~230-worker sample yields enough events")
    wsf["A1"].font = font(bold=True, size=11)
    scols = ["Group", "Period", "Hours worked", "All incidents", "Recordables", "Lost-time cases",
             "Lost days", "Injury cost (INR)", "TRIR", "LTIFR", "Injury cost / 1,000 hrs"]
    header(wsf, 2, scols)
    # Rows 3..10; control pre = 3, control post = 4, ergonomic pre = 5, ergonomic post = 6 (used by Cost_Impact)
    order = [("control", "pre"), ("control", "post"), ("ergonomic", "pre"), ("ergonomic", "post"),
             ("micro_breaks", "pre"), ("micro_breaks", "post"), ("forklift_zoning", "pre"), ("forklift_zoning", "post")]
    sidx = safety.set_index(["site_group", "period"])
    for i, (g, p) in enumerate(order, 3):
        s = sidx.loc[(g, p)]
        vals = [g, p, s.hours_worked, s.all_incidents, s.recordables, s.lost_time_cases, s.lost_days, s.injury_cost_inr]
        for j, v in enumerate(vals, 1):
            c = wsf.cell(row=i, column=j, value=v.item() if hasattr(v, "item") else v)
            c.font = font(BLUE)
        wsf.cell(row=i, column=9, value=f"=E{i}*200000/C{i}").font = font()
        wsf.cell(row=i, column=10, value=f"=F{i}*1000000/C{i}").font = font()
        wsf.cell(row=i, column=11, value=f"=H{i}/C{i}*1000").font = font()
        for c, fmt in zip(range(3, 12), ["#,##0", "0", "0", "0", "0", "#,##0", "0.0", "0.0", "#,##0"]):
            wsf.cell(row=i, column=c).number_format = fmt
    widths(wsf, [16, 8, 12, 11, 11, 12, 10, 14, 8, 8, 14])

    # ------------------------------------------------------------------ Charts
    wch = wb.create_sheet("Charts")
    title(wch, "Charts", "Monthly lines per paid hour by group (pivoted with SUMIFS from Monthly_Data).")
    months = sorted(monthly.month.unique())
    header(wch, 4, ["Month"] + [LABEL[g] for g in GROUPS])
    for i, m in enumerate(months, 5):
        wch.cell(row=i, column=1, value=m).font = font(BLUE)
        for j, g in enumerate(GROUPS, 2):
            c = wch.cell(row=i, column=j, value=f'=SUMIFS({L},{M},$A{i},{G},"{g}")/SUMIFS({PH},{M},$A{i},{G},"{g}")')
            c.font, c.number_format = font(GREEN), "0.0"
    last_r = 4 + len(months)
    lc = LineChart()
    lc.title = "Lines per paid labour hour — go-live Jul 2025"
    lc.y_axis.title = "Lines / paid hr"
    lc.x_axis.title = "Month"
    lc.add_data(Reference(wch, min_col=2, max_col=5, min_row=4, max_row=last_r), titles_from_data=True)
    lc.set_categories(Reference(wch, min_col=1, min_row=5, max_row=last_r))
    lc.y_axis.scaling.min = 40
    lc.height, lc.width = 9, 20
    for ch in (lc,):
        ch.roundedCorners = False
        ch.legend.overlay = False
        ch.x_axis.delete = False
        ch.y_axis.delete = False
    wch.add_chart(lc, "G4")

    # Bridge bar chart (availability vs speed levers)
    header(wch, 20, ["Group", "Availability lever", "Speed lever"])
    for i, g in enumerate(GROUPS[:3], 21):
        wch.cell(row=i, column=1, value=LABEL[g]).font = font(BLUE)
        r = br_row[g]
        for col, src in ((2, "J"), (3, "K")):
            c = wch.cell(row=i, column=col, value=f"=EXP(DiD_Model!{src}{r})-1")
            c.font, c.number_format = font(GREEN), "0.0%"
    bc = BarChart()
    bc.type = "col"
    bc.grouping = "clustered"
    bc.title = "Where the net gain comes from (control-adjusted)"
    bc.y_axis.title = "Effect on lines / paid hr"
    bc.y_axis.number_format = "0%"
    bc.add_data(Reference(wch, min_col=2, max_col=3, min_row=20, max_row=23), titles_from_data=True)
    bc.set_categories(Reference(wch, min_col=1, min_row=21, max_row=23))
    bc.height, bc.width = 9, 20
    bc.roundedCorners = False
    bc.legend.overlay = False
    bc.x_axis.delete = False
    bc.y_axis.delete = False
    wch.add_chart(bc, "G24")
    widths(wch, [18, 18, 14, 16, 12])

    for ws_ in wb.worksheets:
        for row in ws_.iter_rows():
            for c in row:
                if c.font and c.font.name != F:
                    c.font = Font(name=F, size=c.font.size, bold=c.font.bold, color=c.font.color)
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
