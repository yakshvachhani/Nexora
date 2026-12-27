-- SmartMoney — Member 3 Market Intelligence Schema (MySQL 8, utf8mb4)
-- Owns ONLY tables prefixed with `market_`. Never alters core_, ai_, or learn_ tables.
-- Database: smartmoney

SET NAMES utf8mb4;
SET time_zone = '+00:00';

CREATE TABLE IF NOT EXISTS market_sectors (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    benchmark_symbol VARCHAR(40) NULL,
    description TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_instruments (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    symbol VARCHAR(40) NOT NULL UNIQUE,
    provider_symbol VARCHAR(60) NOT NULL,
    name VARCHAR(180) NOT NULL,
    short_name VARCHAR(80) NULL,
    instrument_type VARCHAR(30) NOT NULL,
    exchange VARCHAR(20) NOT NULL,
    exchange_alt_symbol VARCHAR(40) NULL,
    isin VARCHAR(20) NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'INR',
    unit VARCHAR(40) NOT NULL DEFAULT 'share',
    timezone VARCHAR(40) NOT NULL DEFAULT 'Asia/Kolkata',
    sector_id BIGINT NULL,
    region VARCHAR(20) NOT NULL DEFAULT 'IN',
    is_benchmark TINYINT(1) NOT NULL DEFAULT 0,
    is_tradable_paper TINYINT(1) NOT NULL DEFAULT 0,
    adjustment_basis VARCHAR(60) NOT NULL DEFAULT 'split_adjusted_close',
    data_delay_note VARCHAR(120) NOT NULL DEFAULT 'Delayed / Demo fixture',
    source_name VARCHAR(80) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_market_inst_type (instrument_type),
    INDEX ix_market_inst_exchange (exchange),
    INDEX ix_market_inst_provider (provider_symbol),
    INDEX ix_market_inst_name (name),
    CONSTRAINT fk_market_inst_sector FOREIGN KEY (sector_id) REFERENCES market_sectors(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_companies (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    instrument_id BIGINT NOT NULL UNIQUE,
    industry VARCHAR(120) NOT NULL,
    cap_bracket VARCHAR(20) NOT NULL,
    market_cap_cr DECIMAL(18,2) NULL,
    headquarters VARCHAR(120) NULL,
    founded_year INT NULL,
    website VARCHAR(200) NULL,
    logo_label VARCHAR(12) NULL,
    summary TEXT NULL,
    business_model TEXT NULL,
    products JSON NULL,
    customers JSON NULL,
    competitors JSON NULL,
    promoter_holding_pct DECIMAL(8,2) NULL,
    fii_holding_pct DECIMAL(8,2) NULL,
    dii_holding_pct DECIMAL(8,2) NULL,
    public_holding_pct DECIMAL(8,2) NULL,
    ownership_as_of VARCHAR(40) NULL,
    disclosures JSON NULL,
    source_name VARCHAR(120) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_market_comp_industry (industry),
    INDEX ix_market_comp_cap (cap_bracket),
    CONSTRAINT fk_market_comp_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_historical_prices (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    instrument_id BIGINT NOT NULL,
    trade_date DATE NOT NULL,
    open_price DECIMAL(18,4) NULL,
    high_price DECIMAL(18,4) NULL,
    low_price DECIMAL(18,4) NULL,
    close_price DECIMAL(18,4) NOT NULL,
    adj_close_price DECIMAL(18,4) NULL,
    volume BIGINT NULL,
    source_name VARCHAR(80) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    fetched_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_hist_inst_date (instrument_id, trade_date),
    INDEX ix_market_hist_inst_date_desc (instrument_id, trade_date),
    INDEX ix_market_hist_date (trade_date),
    CONSTRAINT fk_market_hist_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_current_quotes (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    instrument_id BIGINT NOT NULL UNIQUE,
    last_price DECIMAL(18,4) NULL,
    previous_close DECIMAL(18,4) NULL,
    open_price DECIMAL(18,4) NULL,
    day_high DECIMAL(18,4) NULL,
    day_low DECIMAL(18,4) NULL,
    week_52_high DECIMAL(18,4) NULL,
    week_52_low DECIMAL(18,4) NULL,
    price_change DECIMAL(18,4) NULL,
    percent_change DECIMAL(10,4) NULL,
    volume BIGINT NULL,
    avg_volume_20d BIGINT NULL,
    market_status VARCHAR(20) NOT NULL DEFAULT 'CLOSED',
    quote_timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    freshness_seconds INT NOT NULL DEFAULT 0,
    source_name VARCHAR(80) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    data_note VARCHAR(200) NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_market_quote_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_fundamentals (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    instrument_id BIGINT NOT NULL UNIQUE,
    pe_ratio DECIMAL(12,4) NULL,
    pb_ratio DECIMAL(12,4) NULL,
    eps DECIMAL(14,4) NULL,
    roe_pct DECIMAL(10,4) NULL,
    roce_pct DECIMAL(10,4) NULL,
    debt_to_equity DECIMAL(12,4) NULL,
    dividend_yield_pct DECIMAL(10,4) NULL,
    operating_margin_pct DECIMAL(10,4) NULL,
    net_margin_pct DECIMAL(10,4) NULL,
    revenue_growth_pct DECIMAL(10,4) NULL,
    profit_growth_pct DECIMAL(10,4) NULL,
    free_cash_flow_cr DECIMAL(18,2) NULL,
    book_value DECIMAL(14,4) NULL,
    face_value DECIMAL(10,2) NULL,
    reporting_period VARCHAR(40) NOT NULL DEFAULT 'TTM FY26',
    source_name VARCHAR(120) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_market_fund_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_financial_statements (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    instrument_id BIGINT NOT NULL,
    statement_type VARCHAR(30) NOT NULL,
    period_type VARCHAR(20) NOT NULL,
    period_label VARCHAR(30) NOT NULL,
    period_end_date DATE NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'INR',
    unit_scale VARCHAR(30) NOT NULL DEFAULT 'INR Crore',
    line_items JSON NOT NULL,
    source_name VARCHAR(120) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_fin_stmt (instrument_id, statement_type, period_type, period_label),
    INDEX ix_market_fin_inst (instrument_id),
    CONSTRAINT fk_market_fin_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_corporate_actions (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    instrument_id BIGINT NOT NULL,
    action_type VARCHAR(30) NOT NULL,
    ex_date DATE NOT NULL,
    record_date DATE NULL,
    title VARCHAR(200) NOT NULL,
    details TEXT NULL,
    value_text VARCHAR(80) NULL,
    source_name VARCHAR(120) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    source_url VARCHAR(300) NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_market_corp_inst_date (instrument_id, ex_date),
    CONSTRAINT fk_market_corp_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_watchlists (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    name VARCHAR(80) NOT NULL,
    description VARCHAR(240) NULL,
    is_default TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_wl_user_name (user_id, name),
    INDEX ix_market_wl_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_watchlist_items (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    watchlist_id BIGINT NOT NULL,
    instrument_id BIGINT NOT NULL,
    alert_above DECIMAL(18,4) NULL,
    alert_below DECIMAL(18,4) NULL,
    notes VARCHAR(240) NULL,
    added_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_wli_wl_inst (watchlist_id, instrument_id),
    INDEX ix_market_wli_wl (watchlist_id),
    CONSTRAINT fk_market_wli_wl FOREIGN KEY (watchlist_id) REFERENCES market_watchlists(id) ON DELETE CASCADE,
    CONSTRAINT fk_market_wli_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_saved_screeners (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    name VARCHAR(100) NOT NULL,
    filters_json JSON NOT NULL,
    sort_by VARCHAR(40) NULL,
    sort_dir VARCHAR(10) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_scr_user_name (user_id, name),
    INDEX ix_market_scr_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_portfolios (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    name VARCHAR(100) NOT NULL DEFAULT 'Virtual Portfolio',
    currency VARCHAR(10) NOT NULL DEFAULT 'INR',
    initial_cash DECIMAL(18,2) NOT NULL DEFAULT 100000.00,
    cash_balance DECIMAL(18,2) NOT NULL DEFAULT 100000.00,
    realized_pnl DECIMAL(18,2) NOT NULL DEFAULT 0.00,
    total_fees_paid DECIMAL(18,2) NOT NULL DEFAULT 0.00,
    reset_count INT NOT NULL DEFAULT 0,
    is_funded_once TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_portfolio_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_holdings (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    portfolio_id BIGINT NOT NULL,
    instrument_id BIGINT NOT NULL,
    quantity DECIMAL(18,6) NOT NULL DEFAULT 0,
    avg_cost DECIMAL(18,4) NOT NULL DEFAULT 0,
    invested_amount DECIMAL(18,2) NOT NULL DEFAULT 0.00,
    first_bought_at DATETIME NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_hold_port_inst (portfolio_id, instrument_id),
    INDEX ix_market_hold_port (portfolio_id),
    CONSTRAINT fk_market_hold_port FOREIGN KEY (portfolio_id) REFERENCES market_portfolios(id) ON DELETE CASCADE,
    CONSTRAINT fk_market_hold_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_transactions (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    portfolio_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    instrument_id BIGINT NULL,
    symbol VARCHAR(40) NULL,
    tx_type VARCHAR(20) NOT NULL,
    quantity DECIMAL(18,6) NOT NULL DEFAULT 0,
    price DECIMAL(18,4) NOT NULL DEFAULT 0,
    gross_amount DECIMAL(18,2) NOT NULL DEFAULT 0.00,
    fees DECIMAL(18,2) NOT NULL DEFAULT 0.00,
    net_cash_delta DECIMAL(18,2) NOT NULL DEFAULT 0.00,
    realized_pnl DECIMAL(18,2) NOT NULL DEFAULT 0.00,
    idempotency_key VARCHAR(100) NOT NULL,
    execution_mode VARCHAR(20) NOT NULL DEFAULT 'SIMULATED',
    as_of_date DATE NULL,
    price_source VARCHAR(80) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    note VARCHAR(240) NULL,
    executed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_tx_user_idem (user_id, idempotency_key),
    INDEX ix_market_tx_port_time (portfolio_id, executed_at),
    INDEX ix_market_tx_user (user_id),
    CONSTRAINT fk_market_tx_port FOREIGN KEY (portfolio_id) REFERENCES market_portfolios(id) ON DELETE CASCADE,
    CONSTRAINT fk_market_tx_inst FOREIGN KEY (instrument_id) REFERENCES market_instruments(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_portfolio_snapshots (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    portfolio_id BIGINT NOT NULL,
    snapshot_date DATE NOT NULL,
    cash_balance DECIMAL(18,2) NOT NULL,
    holdings_value DECIMAL(18,2) NOT NULL,
    total_value DECIMAL(18,2) NOT NULL,
    invested_amount DECIMAL(18,2) NOT NULL,
    unrealized_pnl DECIMAL(18,2) NOT NULL,
    realized_pnl DECIMAL(18,2) NOT NULL,
    nifty_close DECIMAL(18,4) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_snap_port_date (portfolio_id, snapshot_date),
    CONSTRAINT fk_market_snap_port FOREIGN KEY (portfolio_id) REFERENCES market_portfolios(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_investment_journal (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    portfolio_id BIGINT NOT NULL,
    transaction_id BIGINT NULL,
    symbol VARCHAR(40) NOT NULL,
    action VARCHAR(20) NOT NULL,
    reason_category VARCHAR(40) NOT NULL,
    confidence_level INT NULL,
    thesis_note TEXT NULL,
    outcome_pnl DECIMAL(18,2) NULL,
    holding_days INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_market_jrn_user (user_id),
    INDEX ix_market_jrn_reason (reason_category),
    CONSTRAINT fk_market_jrn_port FOREIGN KEY (portfolio_id) REFERENCES market_portfolios(id) ON DELETE CASCADE,
    CONSTRAINT fk_market_jrn_tx FOREIGN KEY (transaction_id) REFERENCES market_transactions(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_economic_events (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_key VARCHAR(80) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    category VARCHAR(40) NOT NULL,
    country VARCHAR(10) NOT NULL,
    importance VARCHAR(15) NOT NULL DEFAULT 'medium',
    event_date DATE NOT NULL,
    event_time_utc DATETIME NULL,
    is_date_verified TINYINT(1) NOT NULL DEFAULT 0,
    previous_value VARCHAR(80) NULL,
    forecast_value VARCHAR(80) NULL,
    actual_value VARCHAR(80) NULL,
    before_scenario TEXT NULL,
    after_outcome TEXT NULL,
    description TEXT NULL,
    related_symbols JSON NULL,
    related_topic VARCHAR(40) NULL,
    related_article_id INT NULL,
    source_name VARCHAR(120) NOT NULL DEFAULT 'SmartMoney Demo Fixture',
    source_url VARCHAR(300) NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    created_by_user_id BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_market_events_date_cat (event_date, category),
    INDEX ix_market_events_country (country),
    INDEX ix_market_events_importance (importance)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_event_reminders (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    event_id BIGINT NOT NULL,
    remind_before_minutes INT NOT NULL DEFAULT 60,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_rem_user_event (user_id, event_id),
    CONSTRAINT fk_market_rem_event FOREIGN KEY (event_id) REFERENCES market_economic_events(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_movement_analysis (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    symbol VARCHAR(40) NOT NULL,
    benchmark_symbol VARCHAR(40) NOT NULL,
    analysis_date DATE NOT NULL,
    stock_return_pct DECIMAL(10,4) NULL,
    benchmark_return_pct DECIMAL(10,4) NULL,
    sector_return_pct DECIMAL(10,4) NULL,
    relative_to_benchmark_pp DECIMAL(10,4) NULL,
    relative_to_sector_pp DECIMAL(10,4) NULL,
    volume_ratio DECIMAL(10,4) NULL,
    evidence_json JSON NOT NULL,
    ai_summary_json JSON NULL,
    data_cut_off_date DATE NOT NULL,
    is_demo TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_market_detective_sym_date (symbol, analysis_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_data_cache (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    cache_key VARCHAR(160) NOT NULL UNIQUE,
    payload_json JSON NOT NULL,
    source_name VARCHAR(80) NOT NULL DEFAULT 'SmartMoney Cache',
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_market_cache_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
