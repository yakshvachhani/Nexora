-- Migration 001: Initial SmartMoney Member 2 ai_* Schema
-- Idempotent migration script wrapping schema creation for MySQL 8 (utf8mb4).
-- Apply against the `smartmoney` database after Member 1 creates the database.

SOURCE schema.sql;
