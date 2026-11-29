import re
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw/nrb")
MAPPING = Path("docs/credit_category_mapping.csv")
OUTPUT = Path("data/processed/credit_by_category.csv")

SHEET_KEYWORDS = {
    "sector": ["sectorwise", "sect credit"],
    "product": ["product credit"],
}
TOP_LEVEL = re.compile(r"^(\d+)\.?\s+([A-Za-z].*)$")
STATUS_LETTERS = {"r": "revised", "p": "provisional", "e": "estimate"}


def find_sheet(sheet_names, keywords):
    """Return the first sheet whose name contains one of the keywords."""
    for name in sheet_names:
        if any(word in name.lower() for word in keywords):
            return name
    return None


def clean(label):
    """Same cleaning as list_credit_labels.py, so labels match the mapping file."""
    label = re.sub(r"[*$#]", "", label)
    label = label.replace("&", "and")
    label = re.sub(r"\s+", " ", label)
    return label.strip()


def read_status(text):
    """'Jul (R)' -> revised, 'Jul(p)' -> provisional, 'Jul' -> final."""
    match = re.search(r"\(\s*([A-Za-z])\s*\)", str(text))
    return STATUS_LETTERS[match.group(1).lower()] if match else "final"


def find_year_columns(df):
    """Find the header row with the years, and the column + status of each year.

    Returns a list of (label_column, year_column, year, status).
    Each year belongs to the nearest label column on its left
    (older sector sheets have two halves side by side: labels in column 0 and 9).
    """
    label_columns = [0, 9] if df.shape[1] > 10 else [0]
    for row in range(8):
        cells = df.iloc[row]
        years = {col: int(v) for col, v in cells.items()
                 if isinstance(v, (int, float)) and not pd.isna(v) and 2000 < v < 2100}
        if years:
            result = []
            for col, year in years.items():
                label_col = max(c for c in label_columns if c < col)
                status = read_status(df.iloc[row + 1, col])   # status sits one row below
                result.append((label_col, col, year, status))
            return result
    raise ValueError("No year row found")


# ---------- 1. Read every top-level row from every edition ----------
rows = []
for path in sorted(RAW_DIR.glob("*.xls*")):
    edition = path.stem.split("_")[-1]
    workbook = pd.ExcelFile(path, engine="calamine")

    for table, keywords in SHEET_KEYWORDS.items():
        sheet = find_sheet(workbook.sheet_names, keywords)
        if sheet is None:
            continue
        df = pd.read_excel(workbook, sheet_name=sheet, header=None)

        for label_col, year_col, year, status in find_year_columns(df):
            for i in range(len(df)):
                label = str(df.iloc[i, label_col]).strip()
                match = TOP_LEVEL.match(label)
                is_total = label.lower().startswith("total")
                if not (match or is_total):
                    continue
                rows.append({
                    "table": table,
                    "edition": edition,
                    "source_sheet": sheet,
                    "july_year": year,
                    "label_clean": "TOTAL" if is_total else clean(match.group(2)),
                    "value_npr_mn": df.iloc[i, year_col],
                    "status": status,
                })

raw = pd.DataFrame(rows)
# NRB writes "-" for a category that did not exist yet (Cash Credit before 2023): that is zero
raw["value_npr_mn"] = raw["value_npr_mn"].replace("-", 0)
raw["value_npr_mn"] = pd.to_numeric(raw["value_npr_mn"], errors="coerce")
print(f"Read {len(raw)} values from {raw['edition'].nunique()} editions")

# ---------- 2. Split off the NRB totals (kept only for checking) ----------
totals = raw[raw["label_clean"] == "TOTAL"]
credit = raw[raw["label_clean"] != "TOTAL"]

# ---------- 3. Attach our stable categories from the mapping file ----------
mapping = pd.read_csv(MAPPING)
credit = credit.merge(mapping, on=["table", "label_clean"], how="left", validate="many_to_one")
assert credit["category_code"].notna().all(), "Unmapped labels, run check_mapping.py"

# ---------- 4. Tidy columns and units ----------
# A mid-July snapshot is the END of a fiscal year: July 2026 -> 2025/26
credit["fy_ad"] = (credit["july_year"] - 1).astype(str) + "/" + (credit["july_year"] % 100).astype(str).str.zfill(2)
credit["value_npr_bn"] = (credit["value_npr_mn"] / 1000).round(3)
credit = credit[["table", "july_year", "fy_ad", "category_code", "category_name", "group_name",
                 "value_npr_bn", "status", "edition", "source_sheet"]]
credit = credit.sort_values(["table", "category_code", "july_year"]).reset_index(drop=True)

# ---------- 5. Validation ----------
print("\nChecks")

# 5.1 one value per table, year and category
dupes = credit.duplicated(["table", "july_year", "category_code"]).sum()
assert dupes == 0, f"{dupes} duplicate rows"
print("  1. no duplicate table/year/category rows")

# 5.2 no gaps in the years
for table, expected in {"sector": range(2012, 2027), "product": range(2016, 2027)}.items():
    years = sorted(credit.loc[credit["table"] == table, "july_year"].unique())
    assert years == list(expected), f"{table}: years {years}"
print("  2. sector covers July 2012-2026, product July 2016-2026, no gaps")

# 5.3 no missing values
assert credit["value_npr_bn"].notna().all(), credit[credit["value_npr_bn"].isna()]
print("  3. every value is a number")

# 5.4 our categories add up to NRB's own total
ours = credit.groupby(["table", "july_year"])["value_npr_bn"].sum()
nrb = totals.groupby(["table", "july_year"])["value_npr_mn"].first() / 1000
gap = (ours - nrb).abs()
assert (gap < 0.5).all(), gap[gap >= 0.5]
print(f"  4. categories sum to NRB total in all {len(gap)} table-years (max gap Rs {gap.max():.3f} bn)")

# 5.5 sector and product tables describe the same loans, so their totals must match
both = nrb.unstack("table").dropna()
diff = (both["sector"] - both["product"]).abs() / both["sector"] * 100
assert (diff < 1).all(), "Sector and product totals differ by more than 1%"
print(f"  5. sector total = product total in all {len(diff)} shared years (max diff {diff.max():.3f}%)")

# 5.6 spot check against the 2025/26 report
july_2026 = credit[credit["july_year"] == 2026].set_index(["table", "category_code"])["value_npr_bn"]
assert abs(july_2026[("sector", "consumption")] - 1357.4) < 0.1
assert abs(july_2026[("sector", "wholesale_retail")] - 1020.2) < 0.1
print("  6. July 2026 spot checks match the NRB report")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
credit.to_csv(OUTPUT, index=False)
print(f"\nSaved {len(credit)} rows to {OUTPUT}")
print(credit.groupby("table").size().to_string())