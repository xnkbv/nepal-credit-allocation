-- =====================================================================
-- Where Did Nepal's Credit Boom Go?  Analysis views
-- Run AFTER loading. Re-running the loader drops these views (CASCADE),
-- so run this file again after every load.
-- =====================================================================

DROP VIEW IF EXISTS v_sector_consistent_groups, v_new_credit_by_period, v_household_bucket,
                    v_credit_by_group, v_credit_by_category CASCADE;

-- ---------- 1. Every category, every year: level, share, growth ----------
CREATE VIEW v_credit_by_category AS
SELECT
    f.july_year,
    y.fy_ad,
    c.credit_table,
    c.group_name,
    c.category_code,
    c.category_name,
    f.value_npr_bn,
    f.status,
    -- share of all credit in that table and year
    f.value_npr_bn * 100.0
        / SUM(f.value_npr_bn) OVER (PARTITION BY c.credit_table, f.july_year)       AS share_pct,
    -- growth on the previous mid-July
    (f.value_npr_bn / NULLIF(LAG(f.value_npr_bn) OVER w, 0) - 1) * 100              AS growth_pct,
    -- sector table: NRB moved household loans into Consumable Loan in FY 2021/22
    CASE WHEN c.credit_table = 'sector' AND f.july_year <= 2021 THEN 'old definition (2012-2021)'
         WHEN c.credit_table = 'sector'                         THEN 'new definition (2022-2026)'
         ELSE 'single definition' END                                                AS definition_period
FROM fact_credit f
JOIN dim_category c ON c.category_id = f.category_id
JOIN dim_year     y ON y.july_year   = f.july_year
WINDOW w AS (PARTITION BY c.category_id ORDER BY f.july_year);

-- ---------- 2. The same, summed to our broader groups ----------
-- Groups absorb NRB's smaller reclassifications (agro-processing 2017, overdraft/cash credit 2023)
CREATE VIEW v_credit_by_group AS
WITH g AS (
    SELECT july_year, fy_ad, credit_table, group_name, SUM(value_npr_bn) AS value_npr_bn
    FROM v_credit_by_category
    GROUP BY july_year, fy_ad, credit_table, group_name
)
SELECT
    g.*,
    value_npr_bn * 100.0 / SUM(value_npr_bn) OVER (PARTITION BY credit_table, july_year) AS share_pct,
    (value_npr_bn / NULLIF(LAG(value_npr_bn) OVER (PARTITION BY credit_table, group_name
                                                    ORDER BY july_year), 0) - 1) * 100   AS growth_pct
FROM g;

-- ---------- 3. A bucket that is comparable across the 2022 break ----------
-- Household loans left Construction and Others and joined Consumption in 2022.
-- Added together, the three are on one definition for the whole 2012-2026 period.
CREATE VIEW v_household_bucket AS
SELECT
    july_year,
    fy_ad,
    SUM(value_npr_bn) FILTER (WHERE category_code IN ('consumption', 'construction', 'sector_other'))
                                                                                     AS bucket_npr_bn,
    SUM(value_npr_bn)                                                                AS total_npr_bn,
    SUM(value_npr_bn) FILTER (WHERE category_code IN ('consumption', 'construction', 'sector_other'))
        * 100.0 / SUM(value_npr_bn)                                                  AS bucket_share_pct
FROM v_credit_by_category
WHERE credit_table = 'sector'
GROUP BY july_year, fy_ad;

-- ---------- 4. Where did each NEW rupee of credit go? ----------
-- Change in outstanding credit from the start to the end of a period, by group,
-- and that change as a share of all new credit. Periods never cross a definition break.
CREATE VIEW v_new_credit_by_period AS
WITH periods (credit_table, period, start_year, end_year) AS (
    VALUES ('sector',  '2012-2021', 2012, 2021),
           ('sector',  '2022-2026', 2022, 2026),
           ('product', '2016-2026', 2016, 2026)
),
change AS (
    SELECT
        p.credit_table, p.period, g.group_name,
        SUM(g.value_npr_bn) FILTER (WHERE g.july_year = p.start_year) AS start_npr_bn,
        SUM(g.value_npr_bn) FILTER (WHERE g.july_year = p.end_year)   AS end_npr_bn
    FROM periods p
    JOIN v_credit_by_group g ON g.credit_table = p.credit_table
    GROUP BY p.credit_table, p.period, g.group_name
)
SELECT
    credit_table, period, group_name, start_npr_bn, end_npr_bn,
    end_npr_bn - start_npr_bn                                                        AS new_credit_npr_bn,
    (end_npr_bn - start_npr_bn) * 100.0
        / SUM(end_npr_bn - start_npr_bn) OVER (PARTITION BY credit_table, period)    AS share_of_new_credit_pct,
    start_npr_bn * 100.0 / SUM(start_npr_bn) OVER (PARTITION BY credit_table, period) AS share_at_start_pct
FROM change;

-- ---------- 5. Sector groups that are comparable for the whole 2012-2026 period ----------
-- In 2022 NRB moved household loans out of Construction and Others into Consumable Loan.
-- Putting those three (plus tiny Local Government) in one bucket, and keeping Construction
-- out of Productive, gives groups whose definition does not change in 2022.
CREATE VIEW v_sector_consistent_groups AS
WITH g AS (
    SELECT
        july_year,
        fy_ad,
        CASE WHEN category_code IN ('consumption', 'construction', 'sector_other', 'local_government')
                  THEN 'Households, construction and other'
             WHEN group_name = 'Productive'
                  THEN 'Productive (excl. construction)'
             ELSE group_name END                                                     AS consistent_group,
        SUM(value_npr_bn)                                                            AS value_npr_bn
    FROM v_credit_by_category
    WHERE credit_table = 'sector'
    GROUP BY 1, 2, 3
)
SELECT
    g.*,
    value_npr_bn * 100.0 / SUM(value_npr_bn) OVER (PARTITION BY july_year)          AS share_pct
FROM g;
