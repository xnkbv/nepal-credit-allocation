import pandas as pd
from pathlib import Path
from sqlalchemy import text

from db import get_engine

DATA = Path("data/processed/credit_by_category.csv")
MAPPING = Path("docs/credit_category_mapping.csv")
SCHEMA_FILE = Path("sql/01_schema.sql")

# ---------- 1. Read the cleaned data and the mapping ----------
credit = pd.read_csv(DATA)
mapping = pd.read_csv(MAPPING)

# ---------- 2. dim_year: one row per mid-July snapshot ----------
dim_year = credit[["july_year", "fy_ad"]].drop_duplicates().sort_values("july_year")
# The Nepali (BS) fiscal year is 57 years ahead: 2025/26 AD = 2082/83 BS
start_bs = dim_year["july_year"] - 1 + 57
dim_year["fy_bs"] = start_bs.astype(str) + "/" + ((start_bs + 1) % 100).astype(str).str.zfill(2)

# ---------- 3. dim_category: one row per stable category ----------
# The mapping has two rows for some codes (old and new NRB label); keep one per code
dim_cat = (mapping.rename(columns={"table": "credit_table"})
           .drop_duplicates(["credit_table", "category_code"])
           [["credit_table", "category_code", "category_name", "group_name", "note"]]
           .reset_index(drop=True))
dim_cat["category_id"] = dim_cat.index + 1
dim_cat = dim_cat[["category_id", "credit_table", "category_code", "category_name", "group_name", "note"]]

# ---------- 4. fact_credit: swap text labels for ids ----------
# Look up each row's (table, category_code) pair in dim_category to get its id
cat_id = dim_cat.set_index(["credit_table", "category_code"])["category_id"]
keys = pd.MultiIndex.from_frame(credit[["table", "category_code"]])
fact = pd.DataFrame({
    "july_year": credit["july_year"],
    "category_id": cat_id.reindex(keys).to_numpy(),
    "value_npr_bn": credit["value_npr_bn"],
    "status": credit["status"],
    "edition": credit["edition"],
    "source_sheet": credit["source_sheet"],
})
assert fact["category_id"].notna().all(), "Some rows have no category"

# ---------- 5. Load: rebuild the schema, then insert, all in one transaction ----------
engine = get_engine()
tables = [("dim_year", dim_year), ("dim_category", dim_cat), ("fact_credit", fact)]

with engine.begin() as conn:
    # Run the schema file through the plain driver cursor (same trick as Part 1)
    conn.connection.cursor().execute(SCHEMA_FILE.read_text(encoding="utf-8"))
    for name, df in tables:
        df.to_sql(name, conn, if_exists="append", index=False, method="multi", chunksize=1000)

# ---------- 6. Verify what is now in the database ----------
with engine.connect() as conn:
    for name, df in tables:
        in_db = conn.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar()
        print(f"{name:13} {in_db:4} rows")
        assert in_db == len(df), f"{name}: expected {len(df)}, found {in_db}"

    totals = conn.execute(text("""
        SELECT c.credit_table, SUM(f.value_npr_bn)
        FROM fact_credit f
        JOIN dim_category c ON c.category_id = f.category_id
        WHERE f.july_year = 2026
        GROUP BY c.credit_table
    """)).all()
    for table, total in totals:
        print(f"Total {table} credit, July 2026: Rs {total:,.1f} bn")
        assert abs(float(total) - 5954.6) < 0.1, "Total changed during loading!"

print("Load complete. All checks passed.")