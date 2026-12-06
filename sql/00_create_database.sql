-- =====================================================================
-- 00_create_database.sql
-- Run this ONCE while connected to the default "postgres" database
-- (pgAdmin: right-click "postgres" database > Query Tool > paste > F5).
--
-- PostgreSQL cannot create a database and switch into it in the same
-- script, so tables are created in the next file (01_create_schema.sql)
-- AFTER you connect to the new "volve" database.
-- =====================================================================

CREATE DATABASE volve
    WITH ENCODING = 'UTF8'
    TEMPLATE = template0;
