-- =====================================================================
-- 01_create_schema.sql   (PostgreSQL)
-- Volve Oil Well Production Analysis - tables
-- Run while connected to the "volve" database
-- (pgAdmin: right-click "volve" > Query Tool > open this file > F5)
--
-- Note: all names are lower-case without quotes. PostgreSQL folds
-- unquoted names to lower case, so lower-case avoids "column does not
-- exist" errors.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. RAW table: the Excel sheet loaded exactly as it is (no cleaning).
--    Keeping an untouched copy lets you re-run cleaning at any time.
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS raw_daily_production;
CREATE TABLE raw_daily_production (
    dateprd                  TIMESTAMP,
    well_bore_code           VARCHAR(30),
    npd_well_bore_code       INTEGER,
    npd_well_bore_name       VARCHAR(30),
    npd_field_code           INTEGER,
    npd_field_name           VARCHAR(30),
    npd_facility_code        INTEGER,
    npd_facility_name        VARCHAR(50),
    on_stream_hrs            DOUBLE PRECISION,
    avg_downhole_pressure    DOUBLE PRECISION,
    avg_downhole_temperature DOUBLE PRECISION,
    avg_dp_tubing            DOUBLE PRECISION,
    avg_annulus_press        DOUBLE PRECISION,
    avg_choke_size_p         DOUBLE PRECISION,
    avg_choke_uom            VARCHAR(10),
    avg_whp_p                DOUBLE PRECISION,
    avg_wht_p                DOUBLE PRECISION,
    dp_choke_size            DOUBLE PRECISION,
    bore_oil_vol             DOUBLE PRECISION,
    bore_gas_vol             DOUBLE PRECISION,
    bore_wat_vol             DOUBLE PRECISION,
    bore_wi_vol              DOUBLE PRECISION,
    flow_kind                VARCHAR(20),
    well_type                VARCHAR(10)
);

-- ---------------------------------------------------------------------
-- 2. CLEAN daily table (one row per well per day) - filled by 02_clean_data.py
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS well_daily;
CREATE TABLE well_daily (
    prod_date            DATE         NOT NULL,
    well                 VARCHAR(20)  NOT NULL,   -- short name e.g. 'F-12'
    well_type            VARCHAR(10),             -- OP = producer, WI = water injector
    on_stream_hrs        DOUBLE PRECISION,
    downtime_hrs         DOUBLE PRECISION,
    is_online            SMALLINT,                -- 1 if the well flowed that day
    oil_sm3              DOUBLE PRECISION,
    gas_sm3              DOUBLE PRECISION,
    water_sm3            DOUBLE PRECISION,
    water_inj_sm3        DOUBLE PRECISION,
    oil_bbl              DOUBLE PRECISION,
    liquid_sm3           DOUBLE PRECISION,        -- oil + water
    water_cut_pct        DOUBLE PRECISION,        -- water / (oil + water) * 100
    gor_sm3_sm3          DOUBLE PRECISION,        -- gas / oil
    oil_rate_sm3_per_day DOUBLE PRECISION,        -- oil scaled to a full 24 h day
    downhole_pressure    DOUBLE PRECISION,
    downhole_temperature DOUBLE PRECISION,
    wellhead_pressure    DOUBLE PRECISION,
    wellhead_temperature DOUBLE PRECISION,
    choke_size_pct       DOUBLE PRECISION,
    PRIMARY KEY (prod_date, well)
);

-- ---------------------------------------------------------------------
-- 3. MONTHLY summary per well - filled by 02_clean_data.py
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS well_monthly;
CREATE TABLE well_monthly (
    month_start      DATE        NOT NULL,
    well             VARCHAR(20) NOT NULL,
    well_type        VARCHAR(10),
    days_in_data     INTEGER,
    days_online      INTEGER,
    on_stream_hrs    DOUBLE PRECISION,
    downtime_hrs     DOUBLE PRECISION,
    uptime_pct       DOUBLE PRECISION,
    oil_sm3          DOUBLE PRECISION,
    gas_sm3          DOUBLE PRECISION,
    water_sm3        DOUBLE PRECISION,
    water_inj_sm3    DOUBLE PRECISION,
    water_cut_pct    DOUBLE PRECISION,
    gor_sm3_sm3      DOUBLE PRECISION,
    PRIMARY KEY (month_start, well)
);

-- ---------------------------------------------------------------------
-- 4. Lifetime summary per well - filled by 03_analysis.py
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS well_summary;
CREATE TABLE well_summary (
    well                    VARCHAR(20) PRIMARY KEY,
    well_type               VARCHAR(10),
    first_date              DATE,
    last_date               DATE,
    days_in_data            INTEGER,
    days_online             INTEGER,
    total_on_stream_hrs     DOUBLE PRECISION,
    total_downtime_hrs      DOUBLE PRECISION,
    cum_oil_sm3             DOUBLE PRECISION,
    cum_gas_sm3             DOUBLE PRECISION,
    cum_water_sm3           DOUBLE PRECISION,
    cum_water_inj_sm3       DOUBLE PRECISION,
    peak_oil_rate_sm3_day   DOUBLE PRECISION,
    uptime_pct              DOUBLE PRECISION,
    share_of_field_oil_pct  DOUBLE PRECISION,
    lifetime_water_cut_pct  DOUBLE PRECISION,
    final_water_cut_pct     DOUBLE PRECISION
);

-- ---------------------------------------------------------------------
-- 5. Forecast results - filled by 04_forecast_decline.py
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS decline_forecast;
CREATE TABLE decline_forecast (
    well                 VARCHAR(20) NOT NULL,
    month_start          DATE        NOT NULL,
    actual_oil_rate      DOUBLE PRECISION,  -- Sm3 per producing day (NULL in the future)
    fitted_oil_rate      DOUBLE PRECISION,  -- model value
    period               VARCHAR(10),       -- 'pre_peak', 'train', 'test' or 'forecast'
    PRIMARY KEY (well, month_start)
);

DROP TABLE IF EXISTS decline_parameters;
CREATE TABLE decline_parameters (
    well             VARCHAR(20) PRIMARY KEY,
    model            VARCHAR(20),       -- exponential / hyperbolic
    qi               DOUBLE PRECISION,  -- initial rate at start of decline
    di_per_month     DOUBLE PRECISION,  -- initial decline rate
    b_factor         DOUBLE PRECISION,
    decline_start    DATE,
    test_mape_pct    DOUBLE PRECISION,  -- error on the held-out months
    eur_oil_sm3      DOUBLE PRECISION   -- estimated ultimate recovery
);
