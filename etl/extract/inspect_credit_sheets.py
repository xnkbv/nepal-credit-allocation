from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw/nrb")

# NRB renumbers its tables every edition, so we find sheets by NAME, not by number
SHEET_KEYWORDS = {
    "sector": ["sectorwise", "sect credit"],
    "product": ["product credit"],
}


def find_sheet(sheet_names, keywords):
    """Return the first sheet whose name contains one of the keywords."""
    for name in sheet_names:
        if any(word in name.lower() for word in keywords):
            return name
    return None


for path in sorted(RAW_DIR.glob("*.xls*")):
    workbook = pd.ExcelFile(path, engine="calamine")
    print("\n" + "=" * 70)
    print(path.name, "-", len(workbook.sheet_names), "sheets")

    for table, keywords in SHEET_KEYWORDS.items():
        sheet = find_sheet(workbook.sheet_names, keywords)
        if sheet is None:
            print(f"  {table:8} -> not in this edition")
            continue

        # header=None: read every row as plain data, we decide what the headers are
        df = pd.read_excel(workbook, sheet_name=sheet, header=None)

        # The years (2012, 2013, ...) sit somewhere in the first 6 rows
        years = [v for v in df.iloc[:6].to_numpy().ravel()
                 if isinstance(v, (int, float)) and 2000 < v < 2100]
        print(f"  {table:8} -> sheet '{sheet}', {df.shape[0]} rows x {df.shape[1]} columns,"
              f" July of {sorted(set(int(y) for y in years))}")

        # Row labels: older editions split the table into a left half (column 0)
        # and a right half (column 9)
        label_columns = [0, 9] if df.shape[1] > 10 else [0]
        labels = []
        for col in label_columns:
            labels += df[col].dropna().astype(str).str.strip().tolist()

        # Category rows start with a number ("1. Agriculture", "1.1 Tea") or "Total"
        categories = [l for l in labels if l[:1].isdigit() or l.lower().startswith("total")]
        print(f"             {len(categories)} category rows, e.g. {categories[:3]} ... {categories[-1]}")