import re
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw/nrb")
OUTPUT = Path("docs/credit_labels_found.csv")

SHEET_KEYWORDS = {
    "sector": ["sectorwise", "sect credit"],
    "product": ["product credit"],
}

# A main heading is a whole number, an optional dot, then text: "1. Agriculture", "6 Transport"
# Sub-headings like "1.1 Tea" or "a. Industrial" do not match.
TOP_LEVEL = re.compile(r"^(\d+)\.?\s+([A-Za-z].*)$")


def find_sheet(sheet_names, keywords):
    """Return the first sheet whose name contains one of the keywords."""
    for name in sheet_names:
        if any(word in name.lower() for word in keywords):
            return name
    return None


def clean(label):
    """Make labels comparable across editions: drop footnote marks, '&' -> 'and', single spaces."""
    label = re.sub(r"[*$#]", "", label)
    label = label.replace("&", "and")
    label = re.sub(r"\s+", " ", label)
    return label.strip()


rows = []
for path in sorted(RAW_DIR.glob("*.xls*")):
    edition = path.stem.split("_")[-1]                  # e.g. 2016-17
    workbook = pd.ExcelFile(path, engine="calamine")

    for table, keywords in SHEET_KEYWORDS.items():
        sheet = find_sheet(workbook.sheet_names, keywords)
        if sheet is None:
            continue
        df = pd.read_excel(workbook, sheet_name=sheet, header=None)
        label_columns = [0, 9] if df.shape[1] > 10 else [0]

        for col in label_columns:
            for label in df[col].dropna().astype(str):
                match = TOP_LEVEL.match(label.strip())
                if match:
                    rows.append({
                        "table": table,
                        "edition": edition,
                        "number": int(match.group(1)),
                        "label_raw": label.strip(),
                        "label_clean": clean(match.group(2)),
                    })

labels = pd.DataFrame(rows)
labels.to_csv(OUTPUT, index=False)
print(f"Saved {len(labels)} labels to {OUTPUT}\n")

# One row per category, one column per edition: which number does each label have in each file?
overview = labels.pivot_table(index=["table", "label_clean"], columns="edition",
                              values="number", aggfunc="first")
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 60)
print(overview.to_string())