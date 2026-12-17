#!/usr/bin/env bash
# PostgreSQL sources this non-executable init file only for a brand-new DB volume.
(
  set -euo pipefail
  psql -X -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv migration_password LOCONOMY_MIGRATION_PASSWORD
\getenv api_password LOCONOMY_API_PASSWORD
\getenv tracking_password LOCONOMY_MLFLOW_DB_PASSWORD
CREATE ROLE loconomy_migrator LOGIN PASSWORD :'migration_password';
CREATE ROLE loconomy_web LOGIN PASSWORD :'api_password';
CREATE ROLE loconomy_tracking LOGIN PASSWORD :'tracking_password';
CREATE DATABASE loconomy OWNER loconomy_migrator;
CREATE DATABASE loconomy_mlflow OWNER loconomy_tracking;
REVOKE ALL ON DATABASE loconomy FROM PUBLIC;
REVOKE ALL ON DATABASE loconomy_mlflow FROM PUBLIC;
GRANT CONNECT ON DATABASE loconomy TO loconomy_web;
\connect loconomy
CREATE EXTENSION IF NOT EXISTS postgis;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO loconomy_web;
\connect loconomy_mlflow
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
)
