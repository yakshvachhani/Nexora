"""Deterministic offline demo fixtures for SmartMoney Member 3.

ALL PRICES, FUNDAMENTALS, AND EVENTS IN THIS FILE ARE SIMULATED DEMONSTRATION DATA.
Never present these numbers as live market quotes. Every record carries is_demo=True
and source_name='SmartMoney Demo Fixture (Simulated)'.
"""
from __future__ import annotations

import hashlib
import math
import random
from datetime import date, datetime, timedelta
from typing import Any

DEMO_SOURCE = "SmartMoney Demo Fixture (Simulated)"
ANCHOR_TRADE_DATE = date(2026, 12, 24)  # Last weekday before Christmas holiday 2026-12-25
DEMO_QUOTE_TIMESTAMP = datetime(2026, 12, 24, 10, 0, 0)  # 15:30 IST in UTC

# Fictional shared scenario events injected into deterministic price paths
SHARED_SCENARIO_DATE = date(2026, 12, 4)   # Article 123: fictional RBI +25 bps hike
SHARP_DECLINE_DATE = date(2026, 11, 12)    # Fictional sharp decline on TECHM.NS

NSE_HOLIDAYS_2025_2026 = {
    date(2025, 11, 5),
    date(2025, 12, 25),
    date(2026, 1, 26),
    date(2026, 3, 4),
    date(2026, 3, 31),
    date(2026, 4, 14),
    date(2026, 5, 1),
    date(2026, 8, 15),
    date(2026, 10, 2),
    date(2026, 10, 20),
    date(2026, 11, 9),
    date(2026, 12, 25),
}

SECTORS: list[dict[str, Any]] = [
    {"code": "ENERGY", "name": "Energy & Conglomerates", "benchmark_symbol": "^NSEI", "description": "Oil-to-chemicals, refining, power, and diversified conglomerates."},
    {"code": "BANKING", "name": "Banking & Financials", "benchmark_symbol": "^NSEBANK", "description": "Private and public sector scheduled commercial banks."},
    {"code": "IT", "name": "Information Technology", "benchmark_symbol": "^CNXIT", "description": "Software services, digital engineering, and consulting exporters."},
    {"code": "AUTO", "name": "Automobiles", "benchmark_symbol": "^CNXAUTO", "description": "Passenger vehicles, commercial vehicles, and two-wheelers."},
    {"code": "PHARMA", "name": "Pharmaceuticals", "benchmark_symbol": "^CNXPHARMA", "description": "Formulations, specialty medicines, APIs, and generics."},
    {"code": "FMCG", "name": "FMCG", "benchmark_symbol": "^CNXFMCG", "description": "Staples, packaged foods, personal care, and household products."},
    {"code": "METAL", "name": "Metals & Mining", "benchmark_symbol": "^CNXMETAL", "description": "Integrated steel, aluminium, zinc, and industrial metals."},
    {"code": "TELECOM", "name": "Telecom & Digital", "benchmark_symbol": "^NSEI", "description": "Mobile connectivity, broadband, and enterprise network services."},
]

INDICES_AND_MACRO: list[dict[str, Any]] = [
    # 8 Indian benchmarks / sector indices
    {"symbol": "^NSEI", "provider_symbol": "^NSEI", "name": "NIFTY 50", "short_name": "NIFTY 50", "instrument_type": "index", "exchange": "NSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "base_price": 23850.0, "vol": 0.0085, "drift": 0.00025, "avg_vol": 280000000, "delay": "Demo fixture (simulated close)"},
    {"symbol": "^BSESN", "provider_symbol": "^BSESN", "name": "S&P BSE SENSEX", "short_name": "SENSEX", "instrument_type": "index", "exchange": "BSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "base_price": 78600.0, "vol": 0.0082, "drift": 0.00024, "avg_vol": 14000000, "delay": "Demo fixture (simulated close)"},
    {"symbol": "^NSEBANK", "provider_symbol": "^NSEBANK", "name": "NIFTY Bank", "short_name": "BANK NIFTY", "instrument_type": "index", "exchange": "NSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "sector_code": "BANKING", "base_price": 51400.0, "vol": 0.0105, "drift": 0.00020, "avg_vol": 195000000, "delay": "Demo fixture (simulated close)"},
    {"symbol": "^CNXIT", "provider_symbol": "^CNXIT", "name": "NIFTY IT", "short_name": "NIFTY IT", "instrument_type": "index", "exchange": "NSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "sector_code": "IT", "base_price": 41900.0, "vol": 0.0115, "drift": 0.00028, "avg_vol": 42000000, "delay": "Demo fixture (simulated close)"},
    {"symbol": "^CNXAUTO", "provider_symbol": "^CNXAUTO", "name": "NIFTY Auto", "short_name": "NIFTY AUTO", "instrument_type": "index", "exchange": "NSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "sector_code": "AUTO", "base_price": 23600.0, "vol": 0.0102, "drift": 0.00022, "avg_vol": 58000000, "delay": "Demo fixture (simulated close)"},
    {"symbol": "^CNXPHARMA", "provider_symbol": "^CNXPHARMA", "name": "NIFTY Pharma", "short_name": "NIFTY PHARMA", "instrument_type": "index", "exchange": "NSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "sector_code": "PHARMA", "base_price": 22150.0, "vol": 0.0092, "drift": 0.00030, "avg_vol": 31000000, "delay": "Demo fixture (simulated close)"},
    {"symbol": "^CNXFMCG", "provider_symbol": "^CNXFMCG", "name": "NIFTY FMCG", "short_name": "NIFTY FMCG", "instrument_type": "index", "exchange": "NSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "sector_code": "FMCG", "base_price": 57800.0, "vol": 0.0072, "drift": 0.00018, "avg_vol": 27000000, "delay": "Demo fixture (simulated close)"},
    {"symbol": "^CNXMETAL", "provider_symbol": "^CNXMETAL", "name": "NIFTY Metal", "short_name": "NIFTY METAL", "instrument_type": "index", "exchange": "NSE_IDX", "currency": "INR", "unit": "index points", "timezone": "Asia/Kolkata", "region": "IN", "is_benchmark": True, "sector_code": "METAL", "base_price": 9120.0, "vol": 0.0135, "drift": 0.00020, "avg_vol": 76000000, "delay": "Demo fixture (simulated close)"},
    # 4 Global indices
    {"symbol": "^IXIC", "provider_symbol": "^IXIC", "name": "NASDAQ Composite", "short_name": "NASDAQ", "instrument_type": "global_index", "exchange": "US_IDX", "currency": "USD", "unit": "index points", "timezone": "America/New_York", "region": "US", "is_benchmark": True, "base_price": 19650.0, "vol": 0.0120, "drift": 0.00032, "avg_vol": 5200000000, "delay": "Demo fixture (US session close)"},
    {"symbol": "^DJI", "provider_symbol": "^DJI", "name": "Dow Jones Industrial Avg", "short_name": "Dow Jones", "instrument_type": "global_index", "exchange": "US_IDX", "currency": "USD", "unit": "index points", "timezone": "America/New_York", "region": "US", "is_benchmark": True, "base_price": 43120.0, "vol": 0.0082, "drift": 0.00019, "avg_vol": 390000000, "delay": "Demo fixture (US session close)"},
    {"symbol": "^GSPC", "provider_symbol": "^GSPC", "name": "S&P 500", "short_name": "S&P 500", "instrument_type": "global_index", "exchange": "US_IDX", "currency": "USD", "unit": "index points", "timezone": "America/New_York", "region": "US", "is_benchmark": True, "base_price": 5980.0, "vol": 0.0090, "drift": 0.00026, "avg_vol": 3100000000, "delay": "Demo fixture (US session close)"},
    {"symbol": "^N225", "provider_symbol": "^N225", "name": "Nikkei 225", "short_name": "Nikkei 225", "instrument_type": "global_index", "exchange": "JP_IDX", "currency": "JPY", "unit": "index points", "timezone": "Asia/Tokyo", "region": "JP", "is_benchmark": True, "base_price": 39280.0, "vol": 0.0110, "drift": 0.00016, "avg_vol": 1450000000, "delay": "Demo fixture (Tokyo session close)"},
    # 3 International commodity futures (NOT Indian retail prices)
    {"symbol": "GC=F", "provider_symbol": "GC=F", "name": "Gold Futures (International Benchmark)", "short_name": "Gold (Intl Futures)", "instrument_type": "commodity", "exchange": "COMMODITY", "currency": "USD", "unit": "USD / troy oz (COMEX, not Indian retail)", "timezone": "UTC", "region": "GLOBAL", "is_benchmark": False, "base_price": 2645.0, "vol": 0.0080, "drift": 0.00030, "avg_vol": 180000, "delay": "Demo fixture — Intl futures, excl. Indian import duty/GST"},
    {"symbol": "SI=F", "provider_symbol": "SI=F", "name": "Silver Futures (International Benchmark)", "short_name": "Silver (Intl Futures)", "instrument_type": "commodity", "exchange": "COMMODITY", "currency": "USD", "unit": "USD / troy oz (COMEX, not Indian retail)", "timezone": "UTC", "region": "GLOBAL", "is_benchmark": False, "base_price": 31.20, "vol": 0.0155, "drift": 0.00025, "avg_vol": 72000, "delay": "Demo fixture — Intl futures, excl. Indian import duty/GST"},
    {"symbol": "BZ=F", "provider_symbol": "BZ=F", "name": "Brent Crude Oil Futures (ICE)", "short_name": "Brent Crude", "instrument_type": "commodity", "exchange": "COMMODITY", "currency": "USD", "unit": "USD / barrel (international benchmark)", "timezone": "UTC", "region": "GLOBAL", "is_benchmark": False, "base_price": 74.10, "vol": 0.0165, "drift": -0.00010, "avg_vol": 260000, "delay": "Demo fixture — International benchmark futures"},
    # 3 FX pairs
    {"symbol": "INR=X", "provider_symbol": "INR=X", "name": "USD / INR", "short_name": "USD/INR", "instrument_type": "currency", "exchange": "FX", "currency": "INR", "unit": "INR per 1 USD", "timezone": "UTC", "region": "IN", "is_benchmark": False, "base_price": 84.65, "vol": 0.0022, "drift": 0.00008, "avg_vol": 0, "delay": "Demo fixture (indicative interbank rate)"},
    {"symbol": "EURINR=X", "provider_symbol": "EURINR=X", "name": "EUR / INR", "short_name": "EUR/INR", "instrument_type": "currency", "exchange": "FX", "currency": "INR", "unit": "INR per 1 EUR", "timezone": "UTC", "region": "IN", "is_benchmark": False, "base_price": 89.40, "vol": 0.0035, "drift": 0.00005, "avg_vol": 0, "delay": "Demo fixture (indicative interbank rate)"},
    {"symbol": "GBPINR=X", "provider_symbol": "GBPINR=X", "name": "GBP / INR", "short_name": "GBP/INR", "instrument_type": "currency", "exchange": "FX", "currency": "INR", "unit": "INR per 1 GBP", "timezone": "UTC", "region": "IN", "is_benchmark": False, "base_price": 106.85, "vol": 0.0038, "drift": 0.00006, "avg_vol": 0, "delay": "Demo fixture (indicative interbank rate)"},
]

# 26 Indian Companies (stable NSE symbols + BSE alt codes)
# Some fields are intentionally None to verify UI renders unavailable values distinctly from 0.
COMPANIES: list[dict[str, Any]] = [
    {"symbol": "RELIANCE.NS", "bse": "500325", "name": "Reliance Industries Limited", "short_name": "Reliance Ind.", "sector": "ENERGY", "industry": "Integrated Oil, Gas & Digital", "cap": "large", "mcap_cr": 1712000, "base": 1278.0, "vol": 0.014, "drift": 0.00025, "avg_vol": 11500000, "pe": 24.8, "pb": 2.1, "eps": 51.5, "roe": 9.2, "roce": 10.4, "de": 0.42, "dy": 0.39, "opm": 17.8, "npm": 8.4, "rev_g": 7.6, "prof_g": 6.2, "fcf_cr": 48200, "bv": 608.0, "fv": 10, "hq": "Mumbai, Maharashtra", "founded": 1973, "prom": 50.3, "fii": 21.8, "dii": 17.1, "pub": 10.8, "bm": "Diversified conglomerate operating oil-to-chemicals refining (Jamnagar), digital services (Jio), and organized retail (Reliance Retail).", "products": ["Jio Telecom & Fiber", "Refining & Petrochemicals", "Reliance Retail", "New Energy Solar"], "customers": ["Indian retail consumers", "Enterprise telecom clients", "Global fuel importers"], "competitors": ["BHARTIARTL.NS", "ONGC.NS", "IOC.NS"]},
    {"symbol": "HDFCBANK.NS", "bse": "500180", "name": "HDFC Bank Limited", "short_name": "HDFC Bank", "sector": "BANKING", "industry": "Private Sector Bank", "cap": "large", "mcap_cr": 1345000, "base": 1762.0, "vol": 0.013, "drift": 0.00022, "avg_vol": 14800000, "pe": 19.6, "pb": 2.8, "eps": 89.9, "roe": 15.1, "roce": None, "de": None, "dy": 1.11, "opm": 32.4, "npm": 21.8, "rev_g": 14.2, "prof_g": 11.8, "fcf_cr": None, "bv": 629.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1994, "prom": 0.0, "fii": 48.2, "dii": 34.6, "pub": 17.2, "bm": "India's largest private sector bank offering retail deposits, home loans, corporate credit, cards, and wealth management.", "products": ["Home & Auto Loans", "Savings & Term Deposits", "Credit Cards", "Wholesale Banking"], "customers": ["Salaried households", "SMEs", "Large Indian corporates"], "competitors": ["ICICIBANK.NS", "KOTAKBANK.NS", "SBIN.NS", "AXISBANK.NS"]},
    {"symbol": "ICICIBANK.NS", "bse": "532174", "name": "ICICI Bank Limited", "short_name": "ICICI Bank", "sector": "BANKING", "industry": "Private Sector Bank", "cap": "large", "mcap_cr": 904000, "base": 1284.0, "vol": 0.014, "drift": 0.00032, "avg_vol": 12400000, "pe": 18.9, "pb": 3.3, "eps": 67.9, "roe": 18.2, "roce": None, "de": None, "dy": 0.78, "opm": 35.1, "npm": 23.6, "rev_g": 16.5, "prof_g": 18.4, "fcf_cr": None, "bv": 389.0, "fv": 2, "hq": "Mumbai, Maharashtra", "founded": 1994, "prom": 0.0, "fii": 45.4, "dii": 44.1, "pub": 10.5, "bm": "Universal private bank focused on granular retail lending, digital banking platforms, and risk-calibrated corporate credit.", "products": ["Retail Mortgages", "Personal & Business Loans", "iMobile Digital Banking", "Treasury Services"], "customers": ["Retail borrowers", "NRIs", "Mid-market & large corporates"], "competitors": ["HDFCBANK.NS", "AXISBANK.NS", "KOTAKBANK.NS"]},
    {"symbol": "SBIN.NS", "bse": "500112", "name": "State Bank of India", "short_name": "SBI", "sector": "BANKING", "industry": "Public Sector Bank", "cap": "large", "mcap_cr": 742000, "base": 832.0, "vol": 0.016, "drift": 0.00030, "avg_vol": 16200000, "pe": 10.8, "pb": 1.7, "eps": 77.0, "roe": 17.4, "roce": None, "de": None, "dy": 1.65, "opm": 28.5, "npm": 16.2, "rev_g": 12.1, "prof_g": 14.8, "fcf_cr": None, "bv": 489.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1955, "prom": 57.5, "fii": 11.2, "dii": 24.4, "pub": 6.9, "bm": "India's largest public sector bank with nationwide branch reach, strong CASA deposit base, and infrastructure/retail lending scale.", "products": ["YONO Digital Banking", "Home & Agri Loans", "Government Banking", "Corporate Credit"], "customers": ["Mass retail India", "Government agencies", "Public & private enterprises"], "competitors": ["HDFCBANK.NS", "ICICIBANK.NS", "BANKBARODA.NS"]},
    {"symbol": "KOTAKBANK.NS", "bse": "500247", "name": "Kotak Mahindra Bank Limited", "short_name": "Kotak Bank", "sector": "BANKING", "industry": "Private Sector Bank", "cap": "large", "mcap_cr": 356000, "base": 1790.0, "vol": 0.014, "drift": 0.00018, "avg_vol": 5200000, "pe": 20.1, "pb": 2.5, "eps": 89.0, "roe": 13.8, "roce": None, "de": None, "dy": 0.11, "opm": 31.2, "npm": 20.5, "rev_g": 11.4, "prof_g": 9.8, "fcf_cr": None, "bv": 716.0, "fv": 5, "hq": "Mumbai, Maharashtra", "founded": 1985, "prom": 25.9, "fii": 35.1, "dii": 24.3, "pub": 14.7, "bm": "Full-service banking and financial services group spanning commercial banking, asset management, broking, and life insurance.", "products": ["Kotak 811 Savings", "Commercial Vehicle Loans", "Wealth Management", "Securities Broking"], "customers": ["Affluent urban families", "SMEs", "Institutional investors"], "competitors": ["HDFCBANK.NS", "ICICIBANK.NS", "AXISBANK.NS"]},
    {"symbol": "AXISBANK.NS", "bse": "532215", "name": "Axis Bank Limited", "short_name": "Axis Bank", "sector": "BANKING", "industry": "Private Sector Bank", "cap": "large", "mcap_cr": 358000, "base": 1158.0, "vol": 0.016, "drift": 0.00024, "avg_vol": 9100000, "pe": 13.4, "pb": 2.1, "eps": 86.4, "roe": 16.5, "roce": None, "de": None, "dy": 0.09, "opm": 30.8, "npm": 19.8, "rev_g": 13.7, "prof_g": 12.6, "fcf_cr": None, "bv": 551.0, "fv": 2, "hq": "Mumbai, Maharashtra", "founded": 1993, "prom": 8.2, "fii": 51.8, "dii": 31.9, "pub": 8.1, "bm": "Private sector lender with growing retail cards, UPI merchant payments, and disciplined corporate banking operations.", "products": ["Credit Cards", "Home Loans", "UPI & Merchant Payments", "Corporate Loans"], "customers": ["Urban salaried consumers", "Merchants", "Large corporations"], "competitors": ["ICICIBANK.NS", "HDFCBANK.NS", "KOTAKBANK.NS"]},
    {"symbol": "TCS.NS", "bse": "532540", "name": "Tata Consultancy Services Limited", "short_name": "TCS", "sector": "IT", "industry": "IT Services & Consulting", "cap": "large", "mcap_cr": 1528000, "base": 4225.0, "vol": 0.012, "drift": 0.00028, "avg_vol": 2800000, "pe": 31.4, "pb": 15.8, "eps": 134.5, "roe": 51.4, "roce": 63.2, "de": 0.08, "dy": 1.38, "opm": 25.1, "npm": 19.4, "rev_g": 6.4, "prof_g": 8.1, "fcf_cr": 44600, "bv": 267.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1968, "prom": 71.8, "fii": 12.7, "dii": 10.6, "pub": 4.9, "bm": "Global IT consulting and managed services exporter serving BFSI, retail, manufacturing, and telecom clients across North America and Europe.", "products": ["Cloud Transformation", "Application Maintenance", "AI & Data Engineering", "BaNCS Core Banking"], "customers": ["Fortune 500 banks", "Global retailers", "Telecom operators"], "competitors": ["INFY.NS", "HCLTECH.NS", "WIPRO.NS"]},
    {"symbol": "INFY.NS", "bse": "500209", "name": "Infosys Limited", "short_name": "Infosys", "sector": "IT", "industry": "IT Services & Consulting", "cap": "large", "mcap_cr": 798000, "base": 1922.0, "vol": 0.014, "drift": 0.00030, "avg_vol": 6900000, "pe": 29.2, "pb": 8.9, "eps": 65.8, "roe": 31.8, "roce": 40.5, "de": 0.09, "dy": 2.08, "opm": 21.3, "npm": 16.9, "rev_g": 5.8, "prof_g": 7.4, "fcf_cr": 24800, "bv": 216.0, "fv": 5, "hq": "Bengaluru, Karnataka", "founded": 1981, "prom": 14.6, "fii": 33.4, "dii": 38.2, "pub": 13.8, "bm": "Digital engineering, cloud migration, and enterprise AI services provider with strong recurring global enterprise contracts.", "products": ["Cobalt Cloud Suite", "Topaz AI Platform", "Finacle Banking", "ERP Modernization"], "customers": ["Global financial firms", "Energy majors", "Healthcare enterprises"], "competitors": ["TCS.NS", "HCLTECH.NS", "TECHM.NS"]},
    {"symbol": "HCLTECH.NS", "bse": "532281", "name": "HCL Technologies Limited", "short_name": "HCLTech", "sector": "IT", "industry": "IT Services & Software", "cap": "large", "mcap_cr": 512000, "base": 1888.0, "vol": 0.015, "drift": 0.00034, "avg_vol": 3100000, "pe": 29.8, "pb": 7.4, "eps": 63.3, "roe": 24.9, "roce": 31.1, "de": 0.08, "dy": 2.75, "opm": 18.9, "npm": 14.8, "rev_g": 8.2, "prof_g": 9.6, "fcf_cr": 18900, "bv": 255.0, "fv": 2, "hq": "Noida, Uttar Pradesh", "founded": 1991, "prom": 60.8, "fii": 19.4, "dii": 15.1, "pub": 4.7, "bm": "Combines IT infrastructure services, engineering R&D, and proprietary enterprise software products.", "products": ["Digital Foundation", "Engineering R&D", "HCLSoftware Products"], "customers": ["Industrial manufacturers", "Global banks", "Semiconductor firms"], "competitors": ["TCS.NS", "INFY.NS", "WIPRO.NS"]},
    {"symbol": "WIPRO.NS", "bse": "507685", "name": "Wipro Limited", "short_name": "Wipro", "sector": "IT", "industry": "IT Services & Consulting", "cap": "large", "mcap_cr": 316000, "base": 302.0, "vol": 0.016, "drift": 0.00020, "avg_vol": 14200000, "pe": 25.4, "pb": 4.0, "eps": 11.9, "roe": 15.9, "roce": 19.4, "de": 0.21, "dy": 0.33, "opm": 16.5, "npm": 13.1, "rev_g": 1.8, "prof_g": 4.9, "fcf_cr": 13200, "bv": 75.5, "fv": 2, "hq": "Bengaluru, Karnataka", "founded": 1945, "prom": 72.8, "fii": 7.6, "dii": 8.9, "pub": 10.7, "bm": "Global consulting, cloud, and managed IT operations firm serving healthcare, BFSI, and consumer industries.", "products": ["Wipro FullStride Cloud", "Cybersecurity", "Engineering Services"], "customers": ["Healthcare networks", "US regional banks", "Consumer goods firms"], "competitors": ["INFY.NS", "TCS.NS", "TECHM.NS"]},
    {"symbol": "TECHM.NS", "bse": "532755", "name": "Tech Mahindra Limited", "short_name": "Tech Mahindra", "sector": "IT", "industry": "Telecom IT Services", "cap": "large", "mcap_cr": 168000, "base": 1715.0, "vol": 0.018, "drift": 0.00012, "avg_vol": 3600000, "pe": 41.2, "pb": 6.1, "eps": 41.6, "roe": 14.2, "roce": 18.6, "de": 0.07, "dy": 2.33, "opm": 10.8, "npm": 7.6, "rev_g": -1.4, "prof_g": 12.5, "fcf_cr": 5840, "bv": 281.0, "fv": 5, "hq": "Pune, Maharashtra", "founded": 1986, "prom": 35.1, "fii": 24.4, "dii": 29.8, "pub": 10.7, "bm": "IT services specialist with high exposure to global telecom operators and enterprise digital transformation. Includes a clearly labeled fictional sharp-decline demo event on 2026-11-12.", "products": ["5G Network Services", "Telecom OSS/BSS", "Enterprise Cloud"], "customers": ["Global telecom carriers", "Automotive OEMs"], "competitors": ["INFY.NS", "HCLTECH.NS", "WIPRO.NS"]},
    {"symbol": "TATAMOTORS.NS", "bse": "500570", "name": "Tata Motors Limited", "short_name": "Tata Motors", "sector": "AUTO", "industry": "Automobiles & EV", "cap": "large", "mcap_cr": 282000, "base": 768.0, "vol": 0.020, "drift": 0.00016, "avg_vol": 14600000, "pe": 9.8, "pb": 3.0, "eps": 78.3, "roe": 34.2, "roce": 22.8, "de": 1.15, "dy": 0.78, "opm": 13.4, "npm": 6.9, "rev_g": 10.2, "prof_g": 21.4, "fcf_cr": 16400, "bv": 256.0, "fv": 2, "hq": "Mumbai, Maharashtra", "founded": 1945, "prom": 42.6, "fii": 19.2, "dii": 16.4, "pub": 21.8, "bm": "Global automaker spanning Indian passenger EVs/ICE, commercial trucks/buses, and luxury brand Jaguar Land Rover (JLR).", "products": ["Nexon & Punch EV", "Commercial Trucks", "JLR Luxury SUVs"], "customers": ["Indian families", "Fleet logistics firms", "Global luxury buyers"], "competitors": ["M&M.NS", "MARUTI.NS", "ASHOKLEY.NS"]},
    {"symbol": "MARUTI.NS", "bse": "532500", "name": "Maruti Suzuki India Limited", "short_name": "Maruti Suzuki", "sector": "AUTO", "industry": "Passenger Vehicles", "cap": "large", "mcap_cr": 352000, "base": 11190.0, "vol": 0.013, "drift": 0.00020, "avg_vol": 580000, "pe": 25.6, "pb": 4.1, "eps": 437.1, "roe": 16.8, "roce": 21.4, "de": 0.02, "dy": 1.12, "opm": 12.1, "npm": 9.4, "rev_g": 9.8, "prof_g": 15.2, "fcf_cr": 10900, "bv": 2729.0, "fv": 5, "hq": "New Delhi", "founded": 1981, "prom": 58.2, "fii": 19.5, "dii": 18.6, "pub": 3.7, "bm": "India's largest passenger car manufacturer with dominant dealership and service network across urban and rural India.", "products": ["Hatchbacks & Sedans", "Hybrid & CNG SUVs", "Export Models"], "customers": ["First-time car buyers", "Indian middle-class families"], "competitors": ["TATAMOTORS.NS", "M&M.NS"]},
    {"symbol": "M&M.NS", "bse": "500520", "name": "Mahindra & Mahindra Limited", "short_name": "M&M", "sector": "AUTO", "industry": "SUVs & Farm Equipment", "cap": "large", "mcap_cr": 374000, "base": 3008.0, "vol": 0.016, "drift": 0.00038, "avg_vol": 2900000, "pe": 30.2, "pb": 5.4, "eps": 99.6, "roe": 18.9, "roce": 16.5, "de": 1.42, "dy": 0.70, "opm": 14.8, "npm": 8.9, "rev_g": 14.6, "prof_g": 17.8, "fcf_cr": 8200, "bv": 557.0, "fv": 5, "hq": "Mumbai, Maharashtra", "founded": 1945, "prom": 18.6, "fii": 41.2, "dii": 27.9, "pub": 12.3, "bm": "Leader in Indian utility SUVs and farm tractors, with diversified financial services and IT holdings.", "products": ["XUV & Scorpio SUVs", "Electric SUVs", "Farm Tractors"], "customers": ["Urban SUV buyers", "Rural agricultural customers"], "competitors": ["TATAMOTORS.NS", "MARUTI.NS"]},
    {"symbol": "BAJAJ-AUTO.NS", "bse": "532977", "name": "Bajaj Auto Limited", "short_name": "Bajaj Auto", "sector": "AUTO", "industry": "Two & Three Wheelers", "cap": "large", "mcap_cr": 258000, "base": 9240.0, "vol": 0.015, "drift": 0.00024, "avg_vol": 510000, "pe": 32.1, "pb": 9.4, "eps": 287.8, "roe": 29.5, "roce": 36.2, "de": 0.04, "dy": 0.87, "opm": 20.1, "npm": 16.4, "rev_g": 12.4, "prof_g": 14.1, "fcf_cr": 6400, "bv": 982.0, "fv": 10, "hq": "Pune, Maharashtra", "founded": 1945, "prom": 55.1, "fii": 14.8, "dii": 8.6, "pub": 21.5, "bm": "High-margin motorcycle, electric scooter (Chetak), and commercial three-wheeler manufacturer with strong export footprint.", "products": ["Pulsar Motorcycles", "Chetak EV", "Three-Wheelers"], "customers": ["Indian commuters", "Latin America & Africa importers"], "competitors": ["TATAMOTORS.NS", "HEROMOTOCO.NS"]},
    {"symbol": "SUNPHARMA.NS", "bse": "524715", "name": "Sun Pharmaceutical Industries Ltd.", "short_name": "Sun Pharma", "sector": "PHARMA", "industry": "Specialty Pharmaceuticals", "cap": "large", "mcap_cr": 438000, "base": 1826.0, "vol": 0.012, "drift": 0.00033, "avg_vol": 2100000, "pe": 39.4, "pb": 6.6, "eps": 46.3, "roe": 17.6, "roce": 21.2, "de": 0.05, "dy": 0.74, "opm": 27.6, "npm": 21.1, "rev_g": 10.8, "prof_g": 19.2, "fcf_cr": 11400, "bv": 276.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1983, "prom": 54.5, "fii": 17.8, "dii": 18.6, "pub": 9.1, "bm": "India's largest pharma company building a global specialty dermatology/ophthalmology portfolio alongside domestic branded generics.", "products": ["Specialty Dermatology", "Chronic Branded Generics", "US Formulations"], "customers": ["Hospitals", "Pharmacies", "US healthcare distributors"], "competitors": ["DRREDDY.NS", "CIPLA.NS"]},
    {"symbol": "DRREDDY.NS", "bse": "500124", "name": "Dr. Reddy's Laboratories Limited", "short_name": "Dr. Reddy's", "sector": "PHARMA", "industry": "Pharmaceuticals & API", "cap": "large", "mcap_cr": 112000, "base": 1344.0, "vol": 0.014, "drift": 0.00022, "avg_vol": 1650000, "pe": 20.4, "pb": 3.8, "eps": 65.8, "roe": 19.8, "roce": 24.4, "de": 0.08, "dy": 0.60, "opm": 26.2, "npm": 18.5, "rev_g": 9.4, "prof_g": 11.2, "fcf_cr": 4120, "bv": 353.0, "fv": 1, "hq": "Hyderabad, Telangana", "founded": 1984, "prom": 26.7, "fii": 28.4, "dii": 24.1, "pub": 20.8, "bm": "Integrated pharmaceutical exporter focused on complex generics, biosimilars, and active pharmaceutical ingredients (APIs).", "products": ["Complex Generics", "Biosimilars", "APIs"], "customers": ["US & EU pharma wholesalers", "Indian clinics"], "competitors": ["SUNPHARMA.NS", "CIPLA.NS"]},
    {"symbol": "CIPLA.NS", "bse": "500087", "name": "Cipla Limited", "short_name": "Cipla", "sector": "PHARMA", "industry": "Respiratory & Generics", "cap": "large", "mcap_cr": 121000, "base": 1498.0, "vol": 0.013, "drift": 0.00026, "avg_vol": 1800000, "pe": 26.8, "pb": 4.2, "eps": 55.9, "roe": 16.4, "roce": 21.8, "de": 0.03, "dy": 0.87, "opm": 24.9, "npm": 16.8, "rev_g": 7.9, "prof_g": 14.3, "fcf_cr": 3950, "bv": 356.0, "fv": 2, "hq": "Mumbai, Maharashtra", "founded": 1935, "prom": 31.7, "fii": 26.5, "dii": 24.8, "pub": 17.0, "bm": "Global leader in respiratory inhalers and branded chronic therapies across India, South Africa, and North America.", "products": ["Respiratory Inhalers", "Chronic Care", "OTC Consumer Health"], "customers": ["Patients", "Hospital pharmacies", "Export partners"], "competitors": ["SUNPHARMA.NS", "DRREDDY.NS"]},
    {"symbol": "HINDUNILVR.NS", "bse": "500696", "name": "Hindustan Unilever Limited", "short_name": "HUL", "sector": "FMCG", "industry": "Personal & Home Care", "cap": "large", "mcap_cr": 564000, "base": 2402.0, "vol": 0.011, "drift": 0.00014, "avg_vol": 1850000, "pe": 54.8, "pb": 11.2, "eps": 43.8, "roe": 20.6, "roce": 26.8, "de": 0.03, "dy": 1.75, "opm": 23.6, "npm": 16.9, "rev_g": 3.4, "prof_g": 2.9, "fcf_cr": 9800, "bv": 214.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1933, "prom": 61.9, "fii": 12.1, "dii": 14.2, "pub": 11.8, "bm": "Consumer staples giant distributing home care, beauty, and packaged food brands through millions of Indian kirana stores.", "products": ["Home Care Detergents", "Beauty & Wellbeing", "Foods & Refreshment"], "customers": ["Urban & rural Indian households"], "competitors": ["ITC.NS", "NESTLEIND.NS", "BRITANNIA.NS"]},
    {"symbol": "ITC.NS", "bse": "500875", "name": "ITC Limited", "short_name": "ITC", "sector": "FMCG", "industry": "Diversified FMCG", "cap": "large", "mcap_cr": 594000, "base": 475.0, "vol": 0.011, "drift": 0.00024, "avg_vol": 13500000, "pe": 28.4, "pb": 8.1, "eps": 16.7, "roe": 28.9, "roce": 37.1, "de": 0.01, "dy": 2.92, "opm": 36.2, "npm": 27.8, "rev_g": 6.8, "prof_g": 5.4, "fcf_cr": 16200, "bv": 58.6, "fv": 1, "hq": "Kolkata, West Bengal", "founded": 1910, "prom": 0.0, "fii": 40.6, "dii": 44.2, "pub": 15.2, "bm": "Diversified enterprise across branded packaged foods (Aashirvaad, Sunfeast), personal care, agri-business, paperboards, and legacy tobacco.", "products": ["Aashirvaad Atta", "Sunfeast Biscuits", "Paperboards", "Agri Exports"], "customers": ["Indian households", "Retailers", "Food processors"], "competitors": ["HINDUNILVR.NS", "NESTLEIND.NS", "BRITANNIA.NS"]},
    {"symbol": "NESTLEIND.NS", "bse": "500790", "name": "Nestle India Limited", "short_name": "Nestle India", "sector": "FMCG", "industry": "Packaged Foods", "cap": "large", "mcap_cr": 216000, "base": 2242.0, "vol": 0.011, "drift": 0.00016, "avg_vol": 720000, "pe": 68.5, "pb": 54.0, "eps": 32.7, "roe": 88.2, "roce": 112.4, "de": 0.09, "dy": 1.21, "opm": 24.1, "npm": 16.2, "rev_g": 5.2, "prof_g": 4.1, "fcf_cr": 3210, "bv": 41.5, "fv": 1, "hq": "Gurugram, Haryana", "founded": 1959, "prom": 62.8, "fii": 12.1, "dii": 9.4, "pub": 15.7, "bm": "Market leader in instant noodles, infant nutrition, dairy, and coffee brands with high capital efficiency.", "products": ["Maggi Noodles", "Nescafe Coffee", "Milk & Nutrition", "Confectionery"], "customers": ["Families", "Young consumers", "Retail chains"], "competitors": ["BRITANNIA.NS", "HINDUNILVR.NS", "ITC.NS"]},
    {"symbol": "BRITANNIA.NS", "bse": "500825", "name": "Britannia Industries Limited", "short_name": "Britannia", "sector": "FMCG", "industry": "Bakery & Dairy", "cap": "mid", "mcap_cr": 118000, "base": 4910.0, "vol": 0.012, "drift": 0.00019, "avg_vol": 420000, "pe": 54.2, "pb": 29.4, "eps": 90.6, "roe": 56.1, "roce": 46.8, "de": 0.52, "dy": 1.49, "opm": 18.2, "npm": 12.5, "rev_g": 4.6, "prof_g": 6.2, "fcf_cr": 1980, "bv": 167.0, "fv": 1, "hq": "Kolkata, West Bengal", "founded": 1918, "prom": 50.6, "fii": 17.9, "dii": 16.4, "pub": 15.1, "bm": "Iconic bakery and dairy company producing biscuits, cakes, breads, and cheese across Indian retail outlets.", "products": ["Good Day & Marie Gold", "Bakery Cakes", "Dairy Cheese"], "customers": ["Indian households", "Institutional caterers"], "competitors": ["NESTLEIND.NS", "ITC.NS", "HINDUNILVR.NS"]},
    {"symbol": "TATASTEEL.NS", "bse": "500470", "name": "Tata Steel Limited", "short_name": "Tata Steel", "sector": "METAL", "industry": "Integrated Steel", "cap": "large", "mcap_cr": 182000, "base": 146.0, "vol": 0.020, "drift": 0.00014, "avg_vol": 36500000, "pe": 48.2, "pb": 2.0, "eps": 3.0, "roe": 4.2, "roce": 7.6, "de": 0.96, "dy": 2.47, "opm": 10.6, "npm": 2.1, "rev_g": -2.4, "prof_g": -18.5, "fcf_cr": 3200, "bv": 73.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1907, "prom": 33.2, "fii": 19.6, "dii": 24.1, "pub": 23.1, "bm": "One of the world's most geographically diversified steelmakers serving construction, automotive, and infrastructure demand.", "products": ["Flat & Long Steel", "Automotive Steel", "Construction Rebars"], "customers": ["Infrastructure contractors", "Automakers", "Engineering firms"], "competitors": ["JSWSTEEL.NS", "HINDALCO.NS"]},
    {"symbol": "HINDALCO.NS", "bse": "500440", "name": "Hindalco Industries Limited", "short_name": "Hindalco", "sector": "METAL", "industry": "Aluminium & Copper", "cap": "mid", "mcap_cr": 144000, "base": 642.0, "vol": 0.019, "drift": 0.00028, "avg_vol": 7200000, "pe": 12.1, "pb": 1.3, "eps": 53.0, "roe": 11.8, "roce": 12.9, "de": 0.56, "dy": 0.55, "opm": 12.8, "npm": 5.6, "rev_g": 6.4, "prof_g": 16.9, "fcf_cr": 7400, "bv": 493.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1958, "prom": 34.6, "fii": 25.8, "dii": 27.6, "pub": 12.0, "bm": "Integrated aluminium and copper producer with global downstream rolling operations through subsidiary Novelis.", "products": ["Aluminium Sheets", "Beverage Can Stock", "Copper Rods"], "customers": ["Beverage packagers", "EV automakers", "Power cable firms"], "competitors": ["TATASTEEL.NS", "JSWSTEEL.NS"]},
    {"symbol": "JSWSTEEL.NS", "bse": "500228", "name": "JSW Steel Limited", "short_name": "JSW Steel", "sector": "METAL", "industry": "Integrated Steel", "cap": "large", "mcap_cr": 228000, "base": 932.0, "vol": 0.017, "drift": 0.00021, "avg_vol": 2100000, "pe": 32.8, "pb": 2.9, "eps": 28.4, "roe": 8.9, "roce": 11.2, "de": 1.12, "dy": 0.78, "opm": 14.5, "npm": 4.2, "rev_g": 3.8, "prof_g": -6.2, "fcf_cr": None, "bv": 321.0, "fv": 1, "hq": "Mumbai, Maharashtra", "founded": 1982, "prom": 44.8, "fii": 25.4, "dii": 10.2, "pub": 19.6, "bm": "India's largest steel producer by domestic capacity supplying flat and long steel products to infrastructure and manufacturing.", "products": ["Hot-Rolled Coils", "Galvanized Steel", "Wire Rods"], "customers": ["Real estate & infra", "Auto OEMs", "Appliance makers"], "competitors": ["TATASTEEL.NS", "HINDALCO.NS"]},
    {"symbol": "BHARTIARTL.NS", "bse": "532454", "name": "Bharti Airtel Limited", "short_name": "Bharti Airtel", "sector": "TELECOM", "industry": "Telecom Services", "cap": "large", "mcap_cr": 934000, "base": 1598.0, "vol": 0.014, "drift": 0.00040, "avg_vol": 5900000, "pe": 58.6, "pb": 10.8, "eps": 27.2, "roe": 19.4, "roce": 14.2, "de": 1.78, "dy": 0.50, "opm": 52.4, "npm": 9.8, "rev_g": 12.9, "prof_g": 34.2, "fcf_cr": 28500, "bv": 148.0, "fv": 5, "hq": "New Delhi", "founded": 1995, "prom": 53.1, "fii": 24.8, "dii": 18.6, "pub": 3.5, "bm": "Leading telecom operator across India and Africa offering 4G/5G mobility, fiber broadband, DTH, and enterprise cloud networks.", "products": ["5G Mobile Plans", "Xstream Fiber", "Airtel Business", "Payments Bank"], "customers": ["Indian mobile subscribers", "Home broadband users", "Enterprises"], "competitors": ["RELIANCE.NS"]},
]


def generate_trading_dates(count: int = 310, end_date: date = ANCHOR_TRADE_DATE) -> list[date]:
    """Generate `count` trading dates ending at `end_date`, skipping weekends and NSE holidays."""
    dates: list[date] = []
    cur = end_date
    while len(dates) < count:
        if cur.weekday() < 5 and cur not in NSE_HOLIDAYS_2025_2026:
            dates.append(cur)
        cur -= timedelta(days=1)
    dates.reverse()
    return dates


def _seed_rng(key: str) -> random.Random:
    digest = hashlib.sha256(f"smartmoney-v1:{key}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def generate_ohlcv_series(
    symbol: str,
    dates: list[date],
    end_target_price: float,
    volatility: float,
    drift: float,
    avg_volume: int,
    shock_map: dict[date, tuple[float, float]] | None = None,
) -> list[dict[str, Any]]:
    """Generate deterministic OHLCV series ending near `end_target_price`.

    `shock_map` maps a trade date -> (return_override, volume_multiplier).
    """
    rng = _seed_rng(symbol)
    n = len(dates)
    returns: list[float] = []
    vol_mults: list[float] = []

    for dt in dates:
        if shock_map and dt in shock_map:
            r, vm = shock_map[dt]
        else:
            r = rng.gauss(drift, volatility)
            r = max(min(r, 0.065), -0.065)
            vm = max(0.45, rng.lognormvariate(0.0, 0.28))
        returns.append(r)
        vol_mults.append(vm)

    # Walk backward from target end close so final price aligns neatly with fixture metadata
    closes: list[float] = [0.0] * n
    closes[-1] = end_target_price
    for i in range(n - 2, -1, -1):
        denom = max(0.2, 1.0 + returns[i + 1])
        closes[i] = max(0.5, closes[i + 1] / denom)

    rows: list[dict[str, Any]] = []
    for i, dt in enumerate(dates):
        c = round(closes[i], 2)
        prev_c = closes[i - 1] if i > 0 else c / (1.0 + returns[i])
        gap = rng.gauss(0.0, volatility * 0.28)
        o = round(max(0.5, prev_c * (1.0 + gap)), 2)
        spread = abs(rng.gauss(0.0, volatility * 0.65)) + 0.002
        h = round(max(o, c) * (1.0 + spread * 0.6), 2)
        l = round(max(0.5, min(o, c) * (1.0 - spread * 0.6)), 2)
        vol = int(round(avg_volume * vol_mults[i])) if avg_volume > 0 else None
        rows.append(
            {
                "trade_date": dt,
                "open_price": o,
                "high_price": h,
                "low_price": l,
                "close_price": c,
                "adj_close_price": c,
                "volume": vol,
            }
        )
    return rows


def get_shock_map_for_symbol(symbol: str) -> dict[date, tuple[float, float]]:
    """Explicit fictional events embedded in demo history for Market Movement Detective."""
    if symbol == "TECHM.NS":
        return {
            SHARP_DECLINE_DATE: (-0.094, 4.2),  # Fictional sharp decline event
            date(2026, 11, 13): (-0.018, 2.3),
        }
    if symbol == "HDFCBANK.NS":
        return {
            SHARED_SCENARIO_DATE: (-0.036, 3.1),  # Fictional RBI +25 bps hike reaction
            date(2026, 10, 16): (0.031, 2.4),     # Fictional earnings beat
        }
    if symbol == "ICICIBANK.NS":
        return {
            SHARED_SCENARIO_DATE: (-0.024, 2.2),
        }
    if symbol == "SBIN.NS":
        return {
            SHARED_SCENARIO_DATE: (-0.029, 2.6),
        }
    if symbol == "^NSEBANK":
        return {
            SHARED_SCENARIO_DATE: (-0.025, 2.7),
        }
    if symbol == "^NSEI":
        return {
            SHARED_SCENARIO_DATE: (-0.011, 1.8),
        }
    if symbol == "^CNXIT":
        return {
            SHARP_DECLINE_DATE: (-0.032, 2.1),
        }
    if symbol == "RELIANCE.NS":
        return {
            date(2026, 10, 21): (0.041, 2.9),  # Fictional refining margin beat
            SHARED_SCENARIO_DATE: (-0.008, 1.4),
        }
    return {}


def build_financial_statements(company: dict[str, Any]) -> list[dict[str, Any]]:
    """Build deterministic annual (FY23–FY26) and quarterly (Q1–Q4 FY26) P&L, balance sheet, and cash flow."""
    mcap = float(company["mcap_cr"])
    pe = float(company["pe"]) if company.get("pe") else 22.0
    npm = float(company["npm"]) / 100.0 if company.get("npm") else 0.12
    opm = float(company["opm"]) / 100.0 if company.get("opm") else 0.18
    rev_g = (float(company["rev_g"]) / 100.0) if company.get("rev_g") is not None else 0.08
    pat_fy26 = round(mcap / max(pe, 5.0), 1)
    rev_fy26 = round(pat_fy26 / max(npm, 0.02), 1)
    fcf_fy26 = company.get("fcf_cr")

    statements: list[dict[str, Any]] = []
    annual_years = [("FY23", 3, date(2023, 3, 31)), ("FY24", 2, date(2024, 3, 31)), ("FY25", 1, date(2025, 3, 31)), ("FY26", 0, date(2026, 3, 31))]
    growth_factor = max(0.95, 1.0 + rev_g)

    for label, back, end_dt in annual_years:
        scale = 1.0 / (growth_factor ** back)
        rev = round(rev_fy26 * scale, 1)
        op_profit = round(rev * opm, 1)
        net_profit = round(pat_fy26 * scale, 1)
        ebitda = round(op_profit * 1.12, 1)
        eps_est = round(float(company["eps"]) * scale, 2) if company.get("eps") else None
        statements.append({
            "statement_type": "pnl", "period_type": "annual", "period_label": label, "period_end_date": end_dt,
            "line_items": {"revenue": rev, "operating_profit": op_profit, "ebitda": ebitda, "net_profit": net_profit, "opm_pct": round(opm * 100, 2), "eps": eps_est},
        })
        equity = round(rev * 0.85, 1)
        debt = round(equity * float(company["de"]), 1) if company.get("de") is not None else None
        assets = round(equity + (debt if debt is not None else equity * 4.5), 1)
        statements.append({
            "statement_type": "balance_sheet", "period_type": "annual", "period_label": label, "period_end_date": end_dt,
            "line_items": {"total_assets": assets, "shareholders_equity": equity, "total_debt": debt, "cash_and_equivalents": round(equity * 0.18, 1)},
        })
        ocf = round(net_profit * 1.15, 1)
        capex = round(-abs(ocf) * 0.35, 1)
        fcf = round(float(fcf_fy26) * scale, 1) if fcf_fy26 is not None else None
        statements.append({
            "statement_type": "cash_flow", "period_type": "annual", "period_label": label, "period_end_date": end_dt,
            "line_items": {"operating_cash_flow": ocf, "capex": capex, "free_cash_flow": fcf, "financing_cash_flow": round(-abs(net_profit) * 0.25, 1)},
        })

    quarters = [("Q1 FY26", 0.23, date(2025, 6, 30)), ("Q2 FY26", 0.245, date(2025, 9, 30)), ("Q3 FY26", 0.255, date(2025, 12, 31)), ("Q4 FY26", 0.27, date(2026, 3, 31))]
    for qlabel, share, qend in quarters:
        qrev = round(rev_fy26 * share, 1)
        qop = round(qrev * opm, 1)
        qpat = round(pat_fy26 * share, 1)
        statements.append({
            "statement_type": "pnl", "period_type": "quarterly", "period_label": qlabel, "period_end_date": qend,
            "line_items": {"revenue": qrev, "operating_profit": qop, "net_profit": qpat, "opm_pct": round(opm * 100, 2), "eps": round(float(company["eps"]) * share, 2) if company.get("eps") else None},
        })
    return statements


def build_corporate_actions(symbol: str) -> list[dict[str, Any]]:
    actions = [
        {"action_type": "dividend", "ex_date": date(2026, 8, 19), "record_date": date(2026, 8, 20), "title": "Final Dividend (FY26) — Demo Entry", "details": "Simulated annual final dividend record for educational display.", "value_text": "Illustrative cash dividend"},
        {"action_type": "results", "ex_date": date(2026, 10, 16), "record_date": None, "title": "Q2 FY27 Financial Results Announcement", "details": "Quarterly earnings disclosure (simulated fixture date).", "value_text": "Quarterly Results"},
    ]
    if symbol == "RELIANCE.NS":
        actions.append({"action_type": "bonus", "ex_date": date(2024, 10, 28), "record_date": date(2024, 10, 28), "title": "1:1 Bonus Issue (Historical Reference)", "details": "Historical 1:1 bonus reference example shown for corporate action literacy.", "value_text": "1:1 Bonus"})
        actions.append({"action_type": "announcement", "ex_date": date(2026, 10, 21), "record_date": None, "title": "Quarterly Refining Margin Update (Demo)", "details": "Simulated operational update accompanying strong demo volume.", "value_text": "Filing"})
    elif symbol == "HDFCBANK.NS":
        actions.append({"action_type": "announcement", "ex_date": SHARED_SCENARIO_DATE, "record_date": None, "title": "Interest Rate Sensitivity Disclosure (Shared Demo Scenario)", "details": "Simulated banking sector note referencing Article 123 (+25 bps RBI repo rate scenario).", "value_text": "Article 123"})
    elif symbol == "TECHM.NS":
        actions.append({"action_type": "announcement", "ex_date": SHARP_DECLINE_DATE, "record_date": None, "title": "Fictional Client Contract Deferral Notice (Demo)", "details": "Clearly fictional demonstration filing illustrating a sharp single-day decline in Market Detective.", "value_text": "Fictional Demo"})
    elif symbol in {"TCS.NS", "INFY.NS"}:
        actions.append({"action_type": "dividend", "ex_date": date(2026, 11, 4), "record_date": date(2026, 11, 5), "title": "Interim Dividend — Demo Entry", "details": "Simulated interim dividend distribution for IT exporter.", "value_text": "Interim Dividend"})
    elif symbol == "TATASTEEL.NS":
        actions.append({"action_type": "split", "ex_date": date(2022, 7, 28), "record_date": date(2022, 7, 29), "title": "10:1 Face Value Split (Historical Reference)", "details": "Face value reduced from ₹10 to ₹1 (historical reference).", "value_text": "10:1 Split"})
    return actions


ECONOMIC_EVENTS: list[dict[str, Any]] = [
    {
        "event_key": "rbi-mpc-2026-12-article-123",
        "title": "RBI Monetary Policy Decision — Fictional +25 bps Hike Scenario (Article 123)",
        "category": "rbi", "country": "IN", "importance": "high",
        "event_date": SHARED_SCENARIO_DATE, "event_time_utc": datetime(2026, 12, 4, 4, 30, 0),
        "is_date_verified": False,
        "previous_value": "6.50%", "forecast_value": "6.50%", "actual_value": "6.75% (Fictional)",
        "before_scenario": "Consensus expected a pause at 6.50%. Learners can test how a +0.25% rate change alters a ₹5,00,000 loan over 60 months (8.50% vs 8.75%) in the EMI calculator.",
        "after_outcome": "Fictional +25 bps hike triggered higher simulated selling pressure across NIFTY Bank (-2.5%) and rate-sensitive lenders (HDFCBANK.NS -3.6%) on elevated volume.",
        "description": "Shared SmartMoney demo scenario linked to Article 123. Illustrates the chain from monetary policy to loan EMIs and bank stock volatility.",
        "related_symbols": ["HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "^NSEBANK", "^NSEI"],
        "related_topic": "interest_rates", "related_article_id": 123,
        "source_name": "SmartMoney Shared Demo Scenario (Fictional)", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "techm-fictional-sharp-decline-2026-11",
        "title": "Tech Mahindra Fictional Client Deferral Event (Detective Case Study)",
        "category": "results", "country": "IN", "importance": "high",
        "event_date": SHARP_DECLINE_DATE, "event_time_utc": datetime(2026, 11, 12, 3, 45, 0),
        "is_date_verified": False,
        "previous_value": "Stable guidance", "forecast_value": "+2% QoQ", "actual_value": "Contract pause (Fictional)",
        "before_scenario": "Demo scenario testing Market Detective evidence ranking during a single-day sharp decline.",
        "after_outcome": "Simulated -9.4% price move on 4.2x average volume; NIFTY IT declined -3.2% while broader NIFTY stayed relatively contained.",
        "description": "Explicitly fictional market movement event for learning how to separate stock-specific news from sector-wide moves.",
        "related_symbols": ["TECHM.NS", "^CNXIT", "INFY.NS"],
        "related_topic": "stock_market", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture (Fictional)", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "in-cpi-2026-12",
        "title": "India CPI Retail Inflation Print (Simulated Example)",
        "category": "cpi_wpi", "country": "IN", "importance": "high",
        "event_date": date(2026, 12, 12), "event_time_utc": datetime(2026, 12, 12, 12, 0, 0),
        "is_date_verified": False,
        "previous_value": "5.12%", "forecast_value": "5.05%", "actual_value": "5.31% (Demo)",
        "before_scenario": "Vegetable and food prices were closely tracked ahead of the monthly CPI release.",
        "after_outcome": "Higher-than-forecast reading kept bond yields firm and consumer staples stocks range-bound.",
        "description": "Monthly Consumer Price Index measuring household inflation across India.",
        "related_symbols": ["HINDUNILVR.NS", "ITC.NS", "^NSEI"],
        "related_topic": "inflation", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture (Ref: MoSPI schedule)", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "us-fomc-2026-12",
        "title": "US Federal Reserve FOMC Rate Decision (Demo Schedule)",
        "category": "us_fed", "country": "US", "importance": "high",
        "event_date": date(2026, 12, 16), "event_time_utc": datetime(2026, 12, 16, 19, 0, 0),
        "is_date_verified": False,
        "previous_value": "4.25%-4.50%", "forecast_value": "4.25%-4.50%", "actual_value": "4.25%-4.50% (Demo)",
        "before_scenario": "Global markets focused on dot-plot guidance for 2027 US rate cuts and USD strength.",
        "after_outcome": "Steady guidance supported global equities; remember US announcements occur overnight in IST.",
        "description": "Federal Open Market Committee monetary policy announcement affecting global liquidity, USD/INR, and IT exporters.",
        "related_symbols": ["^IXIC", "^GSPC", "INR=X", "TCS.NS", "INFY.NS"],
        "related_topic": "global_economy", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture (Ref: Federal Reserve)", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "nse-holiday-christmas-2026",
        "title": "NSE & BSE Holiday — Christmas",
        "category": "holiday", "country": "IN", "importance": "low",
        "event_date": date(2026, 12, 25), "event_time_utc": None,
        "is_date_verified": True,
        "previous_value": None, "forecast_value": None, "actual_value": "Market Closed",
        "before_scenario": "Equity, equity derivatives, and currency markets remain closed for the session.",
        "after_outcome": None,
        "description": "Official recurring exchange trading holiday on December 25.",
        "related_symbols": ["^NSEI", "^BSESN"],
        "related_topic": "stock_market", "related_article_id": None,
        "source_name": "Exchange Holiday Calendar (Recurring)", "source_url": None, "is_demo": False,
    },
    {
        "event_key": "in-wpi-2026-12",
        "title": "India WPI Wholesale Inflation (Demo)",
        "category": "cpi_wpi", "country": "IN", "importance": "medium",
        "event_date": date(2026, 12, 14), "event_time_utc": datetime(2026, 12, 14, 6, 30, 0),
        "is_date_verified": False,
        "previous_value": "2.36%", "forecast_value": "2.20%", "actual_value": "2.18% (Demo)",
        "before_scenario": "Track input-cost relief for manufacturers and metal producers.",
        "after_outcome": "Mild wholesale cooling eased raw material margin concerns.",
        "description": "Wholesale Price Index tracking producer-level price trends.",
        "related_symbols": ["TATASTEEL.NS", "MARUTI.NS"],
        "related_topic": "inflation", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "in-gdp-q2-fy27",
        "title": "India Quarterly GDP Growth Estimate (Demo)",
        "category": "gdp", "country": "IN", "importance": "high",
        "event_date": date(2026, 11, 30), "event_time_utc": datetime(2026, 11, 30, 12, 0, 0),
        "is_date_verified": False,
        "previous_value": "6.7%", "forecast_value": "6.6%", "actual_value": "6.8% (Demo)",
        "before_scenario": "Investors monitored manufacturing and services momentum alongside monsoon recovery.",
        "after_outcome": "Resilient print supported domestic cyclical sectors.",
        "description": "Gross Domestic Product year-on-year real growth release.",
        "related_symbols": ["^NSEI", "SBIN.NS", "M&M.NS"],
        "related_topic": "global_economy", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "us-nfp-2027-01",
        "title": "US Non-Farm Payrolls (Employment Report) — Upcoming Demo",
        "category": "employment", "country": "US", "importance": "high",
        "event_date": date(2027, 1, 8), "event_time_utc": datetime(2027, 1, 8, 13, 30, 0),
        "is_date_verified": False,
        "previous_value": "195K", "forecast_value": "180K", "actual_value": None,
        "before_scenario": "Stronger jobs growth may keep US bond yields elevated and influence global risk appetite.",
        "after_outcome": None,
        "description": "Key US labor market report released monthly by BLS (illustrative scheduled date).",
        "related_symbols": ["^GSPC", "^IXIC", "INR=X"],
        "related_topic": "global_economy", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "ipo-demo-open-2026-12",
        "title": "Demo Renewables India IPO — Subscription Opens (Fictional)",
        "category": "ipo", "country": "IN", "importance": "medium",
        "event_date": date(2026, 12, 28), "event_time_utc": datetime(2026, 12, 28, 4, 30, 0),
        "is_date_verified": False,
        "previous_value": None, "forecast_value": "Price band ₹310–₹325 (Fictional)", "actual_value": None,
        "before_scenario": "Review Draft Red Herring Prospectus (DRHP), valuation multiples, and use of proceeds before applying.",
        "after_outcome": None,
        "description": "Fictional IPO calendar entry for demonstrating IPO Open/Close/Listing workflow.",
        "related_symbols": ["RELIANCE.NS", "^NSEI"],
        "related_topic": "ipo", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture (Fictional)", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "ipo-demo-close-2026-12",
        "title": "Demo Renewables India IPO — Subscription Closes (Fictional)",
        "category": "ipo", "country": "IN", "importance": "medium",
        "event_date": date(2026, 12, 30), "event_time_utc": datetime(2026, 12, 30, 11, 30, 0),
        "is_date_verified": False,
        "previous_value": None, "forecast_value": None, "actual_value": None,
        "before_scenario": "Check QIB, NII, and Retail subscription ratios (avoid hype-driven decisions).",
        "after_outcome": None,
        "description": "Fictional closing date for the Demo Renewables India IPO.",
        "related_symbols": ["^NSEI"],
        "related_topic": "ipo", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture (Fictional)", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "ipo-demo-listing-2027-01",
        "title": "Demo Renewables India IPO — Listing Date (Fictional)",
        "category": "ipo", "country": "IN", "importance": "medium",
        "event_date": date(2027, 1, 4), "event_time_utc": datetime(2027, 1, 4, 4, 30, 0),
        "is_date_verified": False,
        "previous_value": "Issue Price ₹325 (Fictional)", "forecast_value": None, "actual_value": None,
        "before_scenario": "Listing-day volatility can be elevated; separate long-term fundamentals from debut price swings.",
        "after_outcome": None,
        "description": "Fictional listing date illustrating the IPO lifecycle.",
        "related_symbols": ["^NSEI"],
        "related_topic": "ipo", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture (Fictional)", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "tcs-q3-results-2027-01",
        "title": "TCS Q3 FY27 Results (Illustrative Date)",
        "category": "results", "country": "IN", "importance": "high",
        "event_date": date(2027, 1, 11), "event_time_utc": datetime(2027, 1, 11, 10, 30, 0),
        "is_date_verified": False,
        "previous_value": "OPM 25.1%", "forecast_value": "OPM 25.3%", "actual_value": None,
        "before_scenario": "Watch constant-currency revenue growth, deal TCV, and North America BFSI commentary.",
        "after_outcome": None,
        "description": "Illustrative earnings kickoff for Indian IT sector.",
        "related_symbols": ["TCS.NS", "INFY.NS", "HCLTECH.NS", "^CNXIT"],
        "related_topic": "stock_market", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "hdfcbank-q3-results-2027-01",
        "title": "HDFC Bank Q3 FY27 Results (Illustrative Date)",
        "category": "results", "country": "IN", "importance": "high",
        "event_date": date(2027, 1, 18), "event_time_utc": datetime(2027, 1, 18, 9, 30, 0),
        "is_date_verified": False,
        "previous_value": "Deposit growth 14.2%", "forecast_value": "NIM ~3.5%", "actual_value": None,
        "before_scenario": "Key focus areas: net interest margins (NIM), deposit growth, and credit-deposit ratio.",
        "after_outcome": None,
        "description": "Major private banking quarterly earnings release (demo placeholder date).",
        "related_symbols": ["HDFCBANK.NS", "^NSEBANK"],
        "related_topic": "banking", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "union-budget-2027-02",
        "title": "India Union Budget 2027–28 (Annual Reference Date)",
        "category": "union_budget", "country": "IN", "importance": "high",
        "event_date": date(2027, 2, 1), "event_time_utc": datetime(2027, 2, 1, 5, 30, 0),
        "is_date_verified": True,
        "previous_value": "Fiscal Deficit Target (Prior)", "forecast_value": "Fiscal consolidation path", "actual_value": None,
        "before_scenario": "Markets monitor capex allocations, tax slabs, capital gains rules, and fiscal deficit guidance.",
        "after_outcome": None,
        "description": "Annual presentation of the Union Budget in Parliament (traditionally February 1).",
        "related_symbols": ["^NSEI", "^BSESN", "SBIN.NS", "RELIANCE.NS", "TATASTEEL.NS"],
        "related_topic": "taxation", "related_article_id": None,
        "source_name": "Government Budget Convention (Annual)", "source_url": None, "is_demo": False,
    },
    {
        "event_key": "nse-holiday-republic-day-2027",
        "title": "NSE & BSE Holiday — Republic Day",
        "category": "holiday", "country": "IN", "importance": "low",
        "event_date": date(2027, 1, 26), "event_time_utc": None,
        "is_date_verified": True,
        "previous_value": None, "forecast_value": None, "actual_value": "Market Closed",
        "before_scenario": "Indian equity, derivatives, and currency exchanges closed.",
        "after_outcome": None,
        "description": "National holiday observed annually on January 26.",
        "related_symbols": ["^NSEI", "^BSESN"],
        "related_topic": "stock_market", "related_article_id": None,
        "source_name": "Exchange Holiday Calendar (Recurring)", "source_url": None, "is_demo": False,
    },
    {
        "event_key": "demo-dividend-itc-2027-01",
        "title": "ITC Interim Dividend Ex-Date (Demo)",
        "category": "dividend", "country": "IN", "importance": "low",
        "event_date": date(2027, 1, 22), "event_time_utc": None,
        "is_date_verified": False,
        "previous_value": "₹6.25/share (Ref)", "forecast_value": "₹6.50/share (Demo)", "actual_value": None,
        "before_scenario": "Share price typically adjusts downward near the ex-date by roughly the dividend amount.",
        "after_outcome": None,
        "description": "Illustrative dividend event demonstrating ex-date corporate action literacy.",
        "related_symbols": ["ITC.NS"],
        "related_topic": "personal_finance", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "demo-split-event-2027-01",
        "title": "Stock Split Educational Example (Demo)",
        "category": "split", "country": "IN", "importance": "low",
        "event_date": date(2027, 1, 15), "event_time_utc": None,
        "is_date_verified": False,
        "previous_value": "FV ₹10", "forecast_value": "2:1 Split (FV ₹5)", "actual_value": None,
        "before_scenario": "A stock split increases share count and reduces price proportionally — total value stays unchanged.",
        "after_outcome": None,
        "description": "Educational calendar marker explaining stock splits.",
        "related_symbols": ["RELIANCE.NS"],
        "related_topic": "stock_market", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
    {
        "event_key": "demo-bonus-event-2027-01",
        "title": "Bonus Issue Educational Example (Demo)",
        "category": "bonus", "country": "IN", "importance": "low",
        "event_date": date(2027, 1, 29), "event_time_utc": None,
        "is_date_verified": False,
        "previous_value": "Pre-bonus", "forecast_value": "1:1 Bonus (Demo)", "actual_value": None,
        "before_scenario": "Bonus shares capitalize free reserves; investors own more shares at half the adjusted price.",
        "after_outcome": None,
        "description": "Educational calendar marker explaining bonus issues.",
        "related_symbols": ["INFY.NS"],
        "related_topic": "stock_market", "related_article_id": None,
        "source_name": "SmartMoney Demo Fixture", "source_url": None, "is_demo": True,
    },
]
