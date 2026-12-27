-- Migration 002: Minimal reference seed note for MySQL 8.
-- Full deterministic OHLCV history (310 sessions x 44 instruments = 13,640 bars),
-- 26 Indian company profiles, fundamentals, statements, corporate actions, and
-- 18 economic events are seeded idempotently via Python:
--   python database/seed_demo.py

INSERT IGNORE INTO market_sectors (code, name, benchmark_symbol, description) VALUES
  ('ENERGY',  'Energy & Conglomerates', '^NSEI',      'Oil-to-chemicals, refining, power, and diversified conglomerates.'),
  ('BANKING', 'Banking & Financials',   '^NSEBANK',   'Private and public sector scheduled commercial banks.'),
  ('IT',      'Information Technology', '^CNXIT',     'Software services, digital engineering, and consulting exporters.'),
  ('AUTO',    'Automobiles',            '^CNXAUTO',   'Passenger vehicles, commercial vehicles, and two-wheelers.'),
  ('PHARMA',  'Pharmaceuticals',        '^CNXPHARMA', 'Formulations, specialty medicines, APIs, and generics.'),
  ('FMCG',    'FMCG',                   '^CNXFMCG',   'Staples, packaged foods, personal care, and household products.'),
  ('METAL',   'Metals & Mining',        '^CNXMETAL',  'Integrated steel, aluminium, zinc, and industrial metals.'),
  ('TELECOM', 'Telecom & Digital',      '^NSEI',      'Mobile connectivity, broadband, and enterprise network services.');
