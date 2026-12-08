"""Plain pandas calculations for the OPS HR dashboard. No AI in here: every number comes from this file."""
import re
import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
NEEDED = ["Employee ID", "Department", "Grade", "Location", "Join Date", "Leaving Date", "Leaving Type", "Status"]


def load_data(file):
    """Read the cleaned table from an Excel file. Looks for a sheet called Clean or Clean_Data."""
    xl = pd.ExcelFile(file)
    sheet = next((s for s in xl.sheet_names if s.strip().lower() in ("clean", "clean_data")), None)
    if sheet is None:
        raise ValueError("I could not find a sheet called Clean or Clean_Data in this file.")
    df = xl.parse(sheet)
    df.columns = [str(c).strip() for c in df.columns]
    # accept names like "Department New" for "Department"
    df = df.rename(columns={c: c[:-4].strip() for c in df.columns if c.endswith(" New") and c[:-4].strip() in NEEDED})
    missing = [c for c in NEEDED if c not in df.columns]
    if missing:
        raise ValueError("These columns are missing from the sheet: " + ", ".join(missing))
    df = df[NEEDED].copy()
    for c in ("Join Date", "Leaving Date"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    for c in ("Department", "Grade", "Location", "Leaving Type"):
        df[c] = df[c].astype("string").str.strip()
    return df


def month_bounds(label):
    """'Nov 2026' -> (2026-11-01, 2026-11-30)."""
    m = re.match(r"^\s*([A-Za-z]{3})\w*\s+(\d{4})\s*$", str(label))
    if not m or m.group(1).title() not in MONTHS:
        raise ValueError(f"Month must look like 'Nov 2026', not '{label}'.")
    start = pd.Timestamp(int(m.group(2)), MONTHS.index(m.group(1).title()) + 1, 1)
    return start, start + pd.offsets.MonthEnd(0)


def _filter(df, department=None, grade=None, location=None):
    for col, val in (("Department", department), ("Grade", grade), ("Location", location)):
        if val and str(val).lower() != "all":
            df = df[df[col].str.lower() == str(val).lower()]
    return df


def kpis(df, start, end, department=None, grade=None, location=None):
    """The five KPIs for the period start..end (inclusive) and the numbers behind them."""
    d = _filter(df, department, grade, location)
    j, l = d["Join Date"], d["Leaving Date"]
    opening = int(((j < start) & (l.isna() | (l >= start))).sum())
    closing = int(((j <= end) & (l.isna() | (l > end))).sum())
    leavers = d[(l >= start) & (l <= end)]
    resignations = int((leavers["Leaving Type"] == "Resignation").sum())
    avg_head = (opening + closing) / 2
    retained = opening - int(((j < start) & (l >= start) & (l <= end)).sum())
    early = int((leavers["Leaving Date"] < leavers["Join Date"] + pd.DateOffset(years=1)).sum())
    employed = d[(j <= end) & (l.isna() | (l > end))]
    tenure = float(((end - employed["Join Date"]).dt.days / 365.25).mean()) if len(employed) else 0.0
    return {
        "opening_headcount": opening,
        "closing_headcount": closing,
        "average_headcount": avg_head,
        "leavers": len(leavers),
        "resignations": resignations,
        "turnover_rate_pct": round(100 * len(leavers) / avg_head, 1) if avg_head else 0.0,
        "retained_from_opening": retained,
        "retention_rate_pct": round(100 * retained / opening, 1) if opening else 0.0,
        "average_tenure_years": round(tenure, 1),
        "early_leavers": early,
    }


def leavers_by_month(df, year=2026, department=None, grade=None, location=None):
    d = _filter(df, department, grade, location)
    out = {}
    for m in range(1, 13):
        s = pd.Timestamp(year, m, 1); e = s + pd.offsets.MonthEnd(0)
        n = int(((d["Leaving Date"] >= s) & (d["Leaving Date"] <= e)).sum())
        if s <= d["Leaving Date"].max():
            out[f"{MONTHS[m-1]} {year}"] = n
    return out


def leavers_by_department(df, start, end, grade=None, location=None):
    d = _filter(df, None, grade, location)
    d = d[(d["Leaving Date"] >= start) & (d["Leaving Date"] <= end)]
    return {k: int(v) for k, v in d["Department"].value_counts().items()}


def leavers_by_type(df, start, end, department=None, grade=None, location=None):
    d = _filter(df, department, grade, location)
    d = d[(d["Leaving Date"] >= start) & (d["Leaving Date"] <= end)]
    return {k: int(v) for k, v in d["Leaving Type"].fillna("Not recorded").value_counts().items()}


DEFINITIONS = {
    "monthly_resignations": "Leavers in the month whose Leaving Type is Resignation.",
    "turnover_rate": "Leavers in the period divided by average headcount, where average headcount = (opening + closing) / 2.",
    "retention_rate": "Employees who were here at the start of the period and are still here at the end, divided by employees at the start.",
    "average_tenure": "Average years of service, up to the last day of the month, of everyone employed on that day.",
    "early_leavers": "Leavers whose Leaving Date is less than 12 months after their Join Date.",
    "leaver": "Anyone with a Leaving Date. Opening headcount = joined before the period and not left before it. Closing headcount = joined by the last day and not left by then.",
    "not_recorded": "Leavers with no Leaving Type. They are not counted as resignations and should be fixed by HR Operations.",
}
