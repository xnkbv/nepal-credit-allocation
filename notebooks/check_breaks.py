from pathlib import Path

import pandas as pd

DATA = Path("data/processed/credit_by_category.csv")
pd.set_option("display.width", 200)

credit = pd.read_csv(DATA)

for table in ["sector", "product"]:
    df = credit[credit["table"] == table]
    # One row per year, one column per category
    wide = df.pivot_table(index="july_year", columns="category_code", values="value_npr_bn")

    growth = wide.pct_change() * 100                       # each category's growth
    total_growth = wide.sum(axis=1).pct_change() * 100     # growth of all credit
    gap = growth.sub(total_growth, axis=0)                 # how far from normal?

    # A "break" = a category growing 40+ points faster or slower than total credit,
    # in a year when it is big enough to matter (over Rs 50 bn before or after)
    big = (wide > 50) | (wide.shift(1) > 50)
    flags = gap.abs().gt(40) & big

    print(f"\n===== {table.upper()} credit: suspicious year-on-year changes =====")
    flagged = flags.stack()
    for year, code in flagged[flagged].index:
        before, after = wide.loc[year - 1, code], wide.loc[year, code]
        print(f"  July {year}  {code:24} Rs {before:7.1f} bn -> {after:7.1f} bn"
              f"  ({growth.loc[year, code]:+.0f}%, total credit {total_growth[year]:+.0f}%)")