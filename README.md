# Where Did Nepal's Credit Boom Go?

**Part 2 of my Nepal economy series.** [Part 1, the Nepal Debt Cycle Monitor](https://github.com/xnkbv/nepal_economic_model), found that private credit doubled from 46% to 95% of GDP between 2011/12 and its peak. This project asks the next question: **who got that money?**

Using 15 years of Nepal Rastra Bank (NRB) data on bank lending by sector and by loan product, it traces where new credit went, and it checks every NRB definition change so that relabelled loans are not mistaken for real shifts.

![The verdict](screenshots/05_verdict.png)

---

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Households took the biggest slice of new credit.** | Since July 2022, 39% of all new loans went to household consumption (home, personal, education and gold loans), against an 18% share at the start. |
| 2 | **Trade almost stopped borrowing.** | Wholesale and retail trade held 20% of credit in 2022 but took 6% of new loans. Over 2012–2026 its share fell from 20.4% to 17.1%. |
| 3 | **Services gained the most over 15 years.** | Hotels, tourism, transport, communication and utilities rose from 12.1% to 17.8% of credit. |
| 4 | **Loans became longer-term.** | Term loans rose from 16% to 36% of credit (2016–2026); working-capital loans fell from 44% to 31%. |
| 5 | **NRB's 2022 reclassification creates a false boom.** | Consumption loans "grew" 469% in one year because household loans were moved into the category from Construction and Others. |

**The answer:** the credit boom did not go mainly into farms and factories. Productive sectors kept about their share of new credit (28% since 2022), but no more. The growth went to households and services. Together with Part 1, where banks were full of deposits but lending grew slowly, it suggests businesses are borrowing less and households are filling the gap.

---

## Data

**Source:** NRB, *Current Macroeconomic and Financial Situation* (CMEFS), annual statistical tables. Each edition holds three mid-July snapshots, so five editions give a continuous series with no gaps.

| Edition (FY) | File | Sector credit | Product credit |
|---|---|---|---|
| 2013/14 | `.xls` | July 2012, 2013, 2014 | not published yet |
| 2016/17 | `.xlsx` | July 2015, 2016, 2017 | July 2016, 2017 |
| 2019/20 | `.xlsx` | July 2018, 2019, 2020 | July 2018, 2019, 2020 |
| 2022/23 | `.xlsx` | July 2021, 2022, 2023 | July 2021, 2022, 2023 |
| 2025/26 | `.xlsx` | July 2024, 2025, 2026 | July 2024, 2025, 2026 |

- **Sector credit:** 13 sectors (agriculture, manufacturing, trade, consumption…), 15 years, July 2012–2026
- **Product credit:** 11–12 loan types (term loans, overdraft, real estate, margin loans…), 11 years, July 2016–2026
- **Units:** Rs million in the source, converted to Rs billion. Coverage: all banks and financial institutions.

---

## Pipeline

```
NRB website ──► Extract ──► Transform ──► PostgreSQL ──► SQL views ──► Power BI
  5 Excel files   scrape      clean, map,    star schema    analysis      5-page
                              validate                                    report
```

| Step | File | What it does |
|---|---|---|
| Extract | `etl/extract/extract_nrb_history.py` | Searches the NRB site for each edition and downloads the Excel file (retries, skips files already downloaded) |
| Inspect | `etl/extract/inspect_credit_sheets.py` | Finds the credit sheets by name. NRB renumbers its tables in every edition (Table 34, 42, 49, 52) |
| Label list | `etl/extract/list_credit_labels.py` | Lists every category label in every edition into `docs/credit_labels_found.csv` |
| Mapping | `docs/credit_category_mapping.csv` | Maps 111 NRB labels to 25 stable categories and broader groups |
| Mapping check | `etl/transform/check_mapping.py` | Fails if any label has no mapping, so a new NRB category is caught |
| Transform | `etl/transform/transform_credit.py` | Reads three sheet layouts, applies the mapping and runs 6 validation checks; writes 322 rows |
| Break check | `notebooks/check_breaks.py` | Flags any category growing 40+ points faster or slower than total credit in one year |
| Load | `sql/01_schema.sql`, `etl/load/load_postgres.py` | Star schema (`dim_year`, `dim_category`, `fact_credit`) with foreign keys and CHECK constraints |
| Analyze | `sql/02_views.sql` | 5 views: shares and growth, groups, the household bucket, new credit by period, consistent groups |
| Visualize | `powerbi/nepal_credit_allocation.pbix` | 5-page report |

---

## Validation

| Check | Result |
|---|---|
| Every NRB label has a mapping | 111 of 111 |
| No duplicate table / year / category rows | passed |
| No gaps in years | sector 2012–2026, product 2016–2026 |
| Our categories add up to NRB's own total | all 26 table-years, max gap Rs 0.003 bn |
| **Sector total = product total** (two slices of the same loans) | all 11 shared years, difference 0.000% |
| Spot check against the 2025/26 report | consumption Rs 1,357.4 bn, trade Rs 1,020.2 bn, total Rs 5,954.6 bn |
| Totals unchanged after loading into PostgreSQL | Rs 5,954.6 bn in both tables |

The sector = product check is the strongest: the two tables are built independently by NRB, so if the parser had shifted a column or skipped a row, they would not match.

---

## Methodology: definition breaks

NRB changes its categories over time. `notebooks/check_breaks.py` found these, and each one is written up in [`docs/series_breaks.md`](docs/series_breaks.md):

| Year | What changed | How it is handled |
|---|---|---|
| Oct 2017 | Agro-processing moved from Productions to Agriculture | Both are in the "Productive" group |
| **FY 2021/22** | **Home, personal, education and hire-purchase loans moved into Consumable Loan** from Construction and Others | Consumption is only compared **within** 2012–2021 or 2022–2026. For 2012–2026, Consumption + Construction + Others are combined, and that total stays at 30–32% of credit throughout. |
| Feb 2023 | Overdraft and cash credit reclassified (Unified Directives) | Both are in "Working capital" |
| 2017, 2023 | Home-loan limit raised from Rs 10m to 15m, then 20m | Noted in the report |

Not every flag is a reclassification: the 2021 jump in margin loans (+111%) matches the share-market boom, and the 2022 fall in import loans (−62%) matches that year's import restrictions.

---

## Report pages

| Page | Question |
|---|---|
| 1. Where the New Credit Went | Of every new rupee since 2022, who got it? |
| 2. How the Mix Changed | How did each group's share move, 2012–2026? |
| 3. What Kind of Loans | Term loans vs working capital vs housing |
| 4. The 2022 Reclassification | Why consumption is never compared across 2022 |
| 5. The Verdict | Three findings, the answer and the limits |

| | |
|---|---|
| ![Page 1](screenshots/01_new_credit.png) | ![Page 2](screenshots/02_mix_changed.png) |
| ![Page 3](screenshots/03_kind_of_loans.png) | ![Page 4](screenshots/04_reclassification.png) |

---

## Limitations

- **Mid-July snapshots only.** Changes within a year are invisible.
- **Who borrowed, not where the money went.** A loan recorded under "trade" can end up in land.
- **Definition changes.** Handled as described above, but "Others" still holds 5% of credit, and part of the 2023 rise in term loans may be relabelling.
- **July 2026 figures are provisional** and may be revised in the next edition.

---

## Project structure

```
nepal-credit-allocation/
├── data/
│   ├── raw/nrb/            5 NRB Excel files (2013/14–2025/26)
│   └── processed/          credit_by_category.csv
├── docs/
│   ├── credit_category_mapping.csv
│   ├── credit_labels_found.csv
│   └── series_breaks.md
├── etl/
│   ├── extract/            download + inspect + list labels
│   ├── transform/          mapping check + transform
│   └── load/               db connection + loader
├── notebooks/check_breaks.py
├── sql/                    01_schema.sql, 02_views.sql
├── powerbi/                nepal_credit_allocation.pbix
└── screenshots/
```

## Tech stack

Python (requests, BeautifulSoup, pandas, python-calamine, SQLAlchemy) · PostgreSQL 18 · SQL (window functions, CTEs, FILTER) · Power BI (DAX)

---

## How to run

```powershell
# 1. Set up
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
# copy .env.example to .env and fill in your PostgreSQL details (PG_DATABASE=nepal_credit)

# 2. Extract: downloads the 2013/14–2022/23 editions
.venv\Scripts\python.exe etl\extract\extract_nrb_history.py
#    then place the 2025/26 tables file in data\raw\nrb\ as nrb_cmefs_tables_annual_2025-26.xlsx

# 3. Map and transform
.venv\Scripts\python.exe etl\extract\list_credit_labels.py
.venv\Scripts\python.exe etl\transform\check_mapping.py
.venv\Scripts\python.exe etl\transform\transform_credit.py
.venv\Scripts\python.exe notebooks\check_breaks.py

# 4. Load, then build the views (always rerun the views after loading)
.venv\Scripts\python.exe etl\load\load_postgres.py
psql -U postgres -d nepal_credit -f sql\02_views.sql
```

Then open `powerbi/nepal_credit_allocation.pbix` and click **Refresh**.

---

*Data: Nepal Rastra Bank. Analysis, code and charts: my own work, built step by step with AI assistance as a learning project.*