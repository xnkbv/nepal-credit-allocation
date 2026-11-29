-- =====================================================================
-- Where Did Nepal's Credit Boom Go?  Star schema
-- One fact table (credit outstanding each mid-July) and two dimensions.
-- Running this file deletes and rebuilds all tables.
-- =====================================================================

DROP TABLE IF EXISTS fact_credit, dim_category, dim_year CASCADE;

-- One row per mid-July snapshot (= end of a Nepali fiscal year)
CREATE TABLE dim_year (
    july_year      SMALLINT PRIMARY KEY,          -- 2026
    fy_ad          VARCHAR(7) NOT NULL UNIQUE,    -- 2025/26
    fy_bs          VARCHAR(7) NOT NULL UNIQUE     -- 2082/83
);

-- One row per stable category from docs/credit_category_mapping.csv
CREATE TABLE dim_category (
    category_id    SMALLINT PRIMARY KEY,
    credit_table   VARCHAR(10) NOT NULL CHECK (credit_table IN ('sector', 'product')),
    category_code  VARCHAR(40) NOT NULL,
    category_name  VARCHAR(80) NOT NULL,
    group_name     VARCHAR(40) NOT NULL,
    note           TEXT,
    UNIQUE (credit_table, category_code)
);

-- Credit outstanding of banks and financial institutions, Rs billion
CREATE TABLE fact_credit (
    july_year      SMALLINT NOT NULL REFERENCES dim_year (july_year),
    category_id    SMALLINT NOT NULL REFERENCES dim_category (category_id),
    value_npr_bn   NUMERIC(12, 3) NOT NULL CHECK (value_npr_bn >= 0),
    status         VARCHAR(12) NOT NULL CHECK (status IN ('final', 'revised', 'provisional', 'estimate')),
    edition        VARCHAR(7) NOT NULL,           -- which NRB report the value came from
    source_sheet   VARCHAR(40) NOT NULL,
    PRIMARY KEY (july_year, category_id)
);