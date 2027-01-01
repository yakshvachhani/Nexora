-- Idempotent PostgreSQL / Supabase migration for member3-market (auto-verified against SQLAlchemy ORM)
-- Safe to run multiple times: uses IF NOT EXISTS and preserves existing data.

CREATE TABLE IF NOT EXISTS market_data_cache (
	id SERIAL NOT NULL, 
	cache_key VARCHAR(160) NOT NULL, 
	payload_json JSON NOT NULL, 
	source_name VARCHAR(80) NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_market_data_cache_cache_key ON market_data_cache (cache_key);

CREATE INDEX IF NOT EXISTS ix_market_data_cache_expires_at ON market_data_cache (expires_at);

CREATE TABLE IF NOT EXISTS market_economic_events (
	id SERIAL NOT NULL, 
	event_key VARCHAR(80) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	category VARCHAR(40) NOT NULL, 
	country VARCHAR(10) NOT NULL, 
	importance VARCHAR(15) NOT NULL, 
	event_date DATE NOT NULL, 
	event_time_utc TIMESTAMP WITHOUT TIME ZONE, 
	is_date_verified BOOLEAN NOT NULL, 
	previous_value VARCHAR(80), 
	forecast_value VARCHAR(80), 
	actual_value VARCHAR(80), 
	before_scenario TEXT, 
	after_outcome TEXT, 
	description TEXT, 
	related_symbols JSON, 
	related_topic VARCHAR(40), 
	related_article_id INTEGER, 
	source_name VARCHAR(120) NOT NULL, 
	source_url VARCHAR(300), 
	is_demo BOOLEAN NOT NULL, 
	created_by_user_id BIGINT, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_market_economic_events_category ON market_economic_events (category);

CREATE INDEX IF NOT EXISTS ix_market_economic_events_country ON market_economic_events (country);

CREATE INDEX IF NOT EXISTS ix_market_economic_events_event_date ON market_economic_events (event_date);

CREATE UNIQUE INDEX IF NOT EXISTS ix_market_economic_events_event_key ON market_economic_events (event_key);

CREATE INDEX IF NOT EXISTS ix_market_economic_events_importance ON market_economic_events (importance);

CREATE INDEX IF NOT EXISTS ix_market_events_date_cat ON market_economic_events (event_date, category);

CREATE TABLE IF NOT EXISTS market_movement_analysis (
	id SERIAL NOT NULL, 
	symbol VARCHAR(40) NOT NULL, 
	benchmark_symbol VARCHAR(40) NOT NULL, 
	analysis_date DATE NOT NULL, 
	stock_return_pct NUMERIC(10, 4), 
	benchmark_return_pct NUMERIC(10, 4), 
	sector_return_pct NUMERIC(10, 4), 
	relative_to_benchmark_pp NUMERIC(10, 4), 
	relative_to_sector_pp NUMERIC(10, 4), 
	volume_ratio NUMERIC(10, 4), 
	evidence_json JSON NOT NULL, 
	ai_summary_json JSON, 
	data_cut_off_date DATE NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_market_detective_sym_date ON market_movement_analysis (symbol, analysis_date);

CREATE INDEX IF NOT EXISTS ix_market_movement_analysis_symbol ON market_movement_analysis (symbol);

CREATE TABLE IF NOT EXISTS market_portfolios (
	id SERIAL NOT NULL, 
	user_id BIGINT NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	currency VARCHAR(10) NOT NULL, 
	initial_cash NUMERIC(18, 2) NOT NULL, 
	cash_balance NUMERIC(18, 2) NOT NULL, 
	realized_pnl NUMERIC(18, 2) NOT NULL, 
	total_fees_paid NUMERIC(18, 2) NOT NULL, 
	reset_count INTEGER NOT NULL, 
	is_funded_once BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_portfolio_user UNIQUE (user_id)
);

CREATE INDEX IF NOT EXISTS ix_market_portfolios_user_id ON market_portfolios (user_id);

CREATE TABLE IF NOT EXISTS market_saved_screeners (
	id SERIAL NOT NULL, 
	user_id BIGINT NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	filters_json JSON NOT NULL, 
	sort_by VARCHAR(40), 
	sort_dir VARCHAR(10), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_scr_user_name UNIQUE (user_id, name)
);

CREATE INDEX IF NOT EXISTS ix_market_saved_screeners_user_id ON market_saved_screeners (user_id);

CREATE TABLE IF NOT EXISTS market_sectors (
	id SERIAL NOT NULL, 
	code VARCHAR(40) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	benchmark_symbol VARCHAR(40), 
	description TEXT, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_market_sectors_code ON market_sectors (code);

CREATE TABLE IF NOT EXISTS market_watchlists (
	id SERIAL NOT NULL, 
	user_id BIGINT NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	description VARCHAR(240), 
	is_default BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_wl_user_name UNIQUE (user_id, name)
);

CREATE INDEX IF NOT EXISTS ix_market_watchlists_user_id ON market_watchlists (user_id);

CREATE TABLE IF NOT EXISTS market_event_reminders (
	id SERIAL NOT NULL, 
	user_id BIGINT NOT NULL, 
	event_id INTEGER NOT NULL, 
	remind_before_minutes INTEGER NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_rem_user_event UNIQUE (user_id, event_id), 
	FOREIGN KEY(event_id) REFERENCES market_economic_events (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_market_event_reminders_user_id ON market_event_reminders (user_id);

CREATE TABLE IF NOT EXISTS market_instruments (
	id SERIAL NOT NULL, 
	symbol VARCHAR(40) NOT NULL, 
	provider_symbol VARCHAR(60) NOT NULL, 
	name VARCHAR(180) NOT NULL, 
	short_name VARCHAR(80), 
	instrument_type VARCHAR(30) NOT NULL, 
	exchange VARCHAR(20) NOT NULL, 
	exchange_alt_symbol VARCHAR(40), 
	isin VARCHAR(20), 
	currency VARCHAR(10) NOT NULL, 
	unit VARCHAR(40) NOT NULL, 
	timezone VARCHAR(40) NOT NULL, 
	sector_id INTEGER, 
	region VARCHAR(20) NOT NULL, 
	is_benchmark BOOLEAN NOT NULL, 
	is_tradable_paper BOOLEAN NOT NULL, 
	adjustment_basis VARCHAR(60) NOT NULL, 
	data_delay_note VARCHAR(120) NOT NULL, 
	source_name VARCHAR(80) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(sector_id) REFERENCES market_sectors (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_market_instruments_exchange ON market_instruments (exchange);

CREATE INDEX IF NOT EXISTS ix_market_instruments_instrument_type ON market_instruments (instrument_type);

CREATE INDEX IF NOT EXISTS ix_market_instruments_name ON market_instruments (name);

CREATE INDEX IF NOT EXISTS ix_market_instruments_provider_symbol ON market_instruments (provider_symbol);

CREATE UNIQUE INDEX IF NOT EXISTS ix_market_instruments_symbol ON market_instruments (symbol);

CREATE TABLE IF NOT EXISTS market_portfolio_snapshots (
	id SERIAL NOT NULL, 
	portfolio_id INTEGER NOT NULL, 
	snapshot_date DATE NOT NULL, 
	cash_balance NUMERIC(18, 2) NOT NULL, 
	holdings_value NUMERIC(18, 2) NOT NULL, 
	total_value NUMERIC(18, 2) NOT NULL, 
	invested_amount NUMERIC(18, 2) NOT NULL, 
	unrealized_pnl NUMERIC(18, 2) NOT NULL, 
	realized_pnl NUMERIC(18, 2) NOT NULL, 
	nifty_close NUMERIC(18, 4), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_snap_port_date UNIQUE (portfolio_id, snapshot_date), 
	FOREIGN KEY(portfolio_id) REFERENCES market_portfolios (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_market_portfolio_snapshots_portfolio_id ON market_portfolio_snapshots (portfolio_id);

CREATE TABLE IF NOT EXISTS market_companies (
	id SERIAL NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	industry VARCHAR(120) NOT NULL, 
	cap_bracket VARCHAR(20) NOT NULL, 
	market_cap_cr NUMERIC(18, 2), 
	headquarters VARCHAR(120), 
	founded_year INTEGER, 
	website VARCHAR(200), 
	logo_label VARCHAR(12), 
	summary TEXT, 
	business_model TEXT, 
	products JSON, 
	customers JSON, 
	competitors JSON, 
	promoter_holding_pct NUMERIC(8, 2), 
	fii_holding_pct NUMERIC(8, 2), 
	dii_holding_pct NUMERIC(8, 2), 
	public_holding_pct NUMERIC(8, 2), 
	ownership_as_of VARCHAR(40), 
	disclosures JSON, 
	source_name VARCHAR(120) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (instrument_id), 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_market_companies_cap_bracket ON market_companies (cap_bracket);

CREATE INDEX IF NOT EXISTS ix_market_companies_industry ON market_companies (industry);

CREATE TABLE IF NOT EXISTS market_corporate_actions (
	id SERIAL NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	action_type VARCHAR(30) NOT NULL, 
	ex_date DATE NOT NULL, 
	record_date DATE, 
	title VARCHAR(200) NOT NULL, 
	details TEXT, 
	value_text VARCHAR(80), 
	source_name VARCHAR(120) NOT NULL, 
	source_url VARCHAR(300), 
	is_demo BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_market_corp_inst_date ON market_corporate_actions (instrument_id, ex_date);

CREATE TABLE IF NOT EXISTS market_current_quotes (
	id SERIAL NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	last_price NUMERIC(18, 4), 
	previous_close NUMERIC(18, 4), 
	open_price NUMERIC(18, 4), 
	day_high NUMERIC(18, 4), 
	day_low NUMERIC(18, 4), 
	week_52_high NUMERIC(18, 4), 
	week_52_low NUMERIC(18, 4), 
	price_change NUMERIC(18, 4), 
	percent_change NUMERIC(10, 4), 
	volume BIGINT, 
	avg_volume_20d BIGINT, 
	market_status VARCHAR(20) NOT NULL, 
	quote_timestamp TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	freshness_seconds INTEGER NOT NULL, 
	source_name VARCHAR(80) NOT NULL, 
	data_note VARCHAR(200), 
	is_demo BOOLEAN NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (instrument_id), 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS market_financial_statements (
	id SERIAL NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	statement_type VARCHAR(30) NOT NULL, 
	period_type VARCHAR(20) NOT NULL, 
	period_label VARCHAR(30) NOT NULL, 
	period_end_date DATE, 
	currency VARCHAR(10) NOT NULL, 
	unit_scale VARCHAR(30) NOT NULL, 
	line_items JSON NOT NULL, 
	source_name VARCHAR(120) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_fin_stmt UNIQUE (instrument_id, statement_type, period_type, period_label), 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_market_financial_statements_instrument_id ON market_financial_statements (instrument_id);

CREATE TABLE IF NOT EXISTS market_fundamentals (
	id SERIAL NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	pe_ratio NUMERIC(12, 4), 
	pb_ratio NUMERIC(12, 4), 
	eps NUMERIC(14, 4), 
	roe_pct NUMERIC(10, 4), 
	roce_pct NUMERIC(10, 4), 
	debt_to_equity NUMERIC(12, 4), 
	dividend_yield_pct NUMERIC(10, 4), 
	operating_margin_pct NUMERIC(10, 4), 
	net_margin_pct NUMERIC(10, 4), 
	revenue_growth_pct NUMERIC(10, 4), 
	profit_growth_pct NUMERIC(10, 4), 
	free_cash_flow_cr NUMERIC(18, 2), 
	book_value NUMERIC(14, 4), 
	face_value NUMERIC(10, 2), 
	reporting_period VARCHAR(40) NOT NULL, 
	source_name VARCHAR(120) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (instrument_id), 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS market_historical_prices (
	id SERIAL NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	trade_date DATE NOT NULL, 
	open_price NUMERIC(18, 4), 
	high_price NUMERIC(18, 4), 
	low_price NUMERIC(18, 4), 
	close_price NUMERIC(18, 4) NOT NULL, 
	adj_close_price NUMERIC(18, 4), 
	volume BIGINT, 
	source_name VARCHAR(80) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	fetched_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_hist_inst_date UNIQUE (instrument_id, trade_date), 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_market_hist_inst_date_desc ON market_historical_prices (instrument_id, trade_date);

CREATE INDEX IF NOT EXISTS ix_market_historical_prices_trade_date ON market_historical_prices (trade_date);

CREATE TABLE IF NOT EXISTS market_holdings (
	id SERIAL NOT NULL, 
	portfolio_id INTEGER NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	quantity NUMERIC(18, 6) NOT NULL, 
	avg_cost NUMERIC(18, 4) NOT NULL, 
	invested_amount NUMERIC(18, 2) NOT NULL, 
	first_bought_at TIMESTAMP WITHOUT TIME ZONE, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_hold_port_inst UNIQUE (portfolio_id, instrument_id), 
	FOREIGN KEY(portfolio_id) REFERENCES market_portfolios (id) ON DELETE CASCADE, 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS ix_market_holdings_portfolio_id ON market_holdings (portfolio_id);

CREATE TABLE IF NOT EXISTS market_transactions (
	id SERIAL NOT NULL, 
	portfolio_id INTEGER NOT NULL, 
	user_id BIGINT NOT NULL, 
	instrument_id INTEGER, 
	symbol VARCHAR(40), 
	tx_type VARCHAR(20) NOT NULL, 
	quantity NUMERIC(18, 6) NOT NULL, 
	price NUMERIC(18, 4) NOT NULL, 
	gross_amount NUMERIC(18, 2) NOT NULL, 
	fees NUMERIC(18, 2) NOT NULL, 
	net_cash_delta NUMERIC(18, 2) NOT NULL, 
	realized_pnl NUMERIC(18, 2) NOT NULL, 
	idempotency_key VARCHAR(100) NOT NULL, 
	execution_mode VARCHAR(20) NOT NULL, 
	as_of_date DATE, 
	price_source VARCHAR(80) NOT NULL, 
	note VARCHAR(240), 
	executed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_tx_user_idem UNIQUE (user_id, idempotency_key), 
	FOREIGN KEY(portfolio_id) REFERENCES market_portfolios (id) ON DELETE CASCADE, 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS ix_market_transactions_portfolio_id ON market_transactions (portfolio_id);

CREATE INDEX IF NOT EXISTS ix_market_transactions_user_id ON market_transactions (user_id);

CREATE INDEX IF NOT EXISTS ix_market_tx_port_time ON market_transactions (portfolio_id, executed_at);

CREATE TABLE IF NOT EXISTS market_watchlist_items (
	id SERIAL NOT NULL, 
	watchlist_id INTEGER NOT NULL, 
	instrument_id INTEGER NOT NULL, 
	alert_above NUMERIC(18, 4), 
	alert_below NUMERIC(18, 4), 
	notes VARCHAR(240), 
	added_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_market_wli_wl_inst UNIQUE (watchlist_id, instrument_id), 
	FOREIGN KEY(watchlist_id) REFERENCES market_watchlists (id) ON DELETE CASCADE, 
	FOREIGN KEY(instrument_id) REFERENCES market_instruments (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_market_watchlist_items_watchlist_id ON market_watchlist_items (watchlist_id);

CREATE TABLE IF NOT EXISTS market_investment_journal (
	id SERIAL NOT NULL, 
	user_id BIGINT NOT NULL, 
	portfolio_id INTEGER NOT NULL, 
	transaction_id INTEGER, 
	symbol VARCHAR(40) NOT NULL, 
	action VARCHAR(20) NOT NULL, 
	reason_category VARCHAR(40) NOT NULL, 
	confidence_level INTEGER, 
	thesis_note TEXT, 
	outcome_pnl NUMERIC(18, 2), 
	holding_days INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(portfolio_id) REFERENCES market_portfolios (id) ON DELETE CASCADE, 
	FOREIGN KEY(transaction_id) REFERENCES market_transactions (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_market_investment_journal_portfolio_id ON market_investment_journal (portfolio_id);

CREATE INDEX IF NOT EXISTS ix_market_investment_journal_reason_category ON market_investment_journal (reason_category);

CREATE INDEX IF NOT EXISTS ix_market_investment_journal_symbol ON market_investment_journal (symbol);

CREATE INDEX IF NOT EXISTS ix_market_investment_journal_user_id ON market_investment_journal (user_id);
