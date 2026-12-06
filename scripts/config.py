"""
config.py - shared settings and helpers used by every script.

Reads the PostgreSQL connection from the .env file in the project root, so your
password never has to be written inside the code.
"""
from pathlib import Path
import os
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text

# ---------------------------------------------------------------- paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
CHART_DIR = PROJECT_ROOT / "outputs" / "charts"
for folder in (RAW_DIR, PROCESSED_DIR, CHART_DIR):
    folder.mkdir(parents=True, exist_ok=True)

load_dotenv(PROJECT_ROOT / ".env")

# Name of the Volve file you download (put it in data/raw/)
RAW_FILE = RAW_DIR / os.getenv("RAW_FILE", "Volve production data.xlsx")
RAW_SHEET = os.getenv("RAW_SHEET", "Daily Production Data")

# 1 standard cubic metre (Sm3) of oil = 6.2898 barrels
SM3_TO_BBL = 6.2898


def get_engine():
    """Build a SQLAlchemy engine from the .env settings.

    You can either set DB_URL directly, or the separate PG_* values.
    """
    url = os.getenv("DB_URL")
    if not url:
        user = os.getenv("PG_USER", "postgres")
        password = quote_plus(os.getenv("PG_PASSWORD", ""))  # handles @ # etc.
        host = os.getenv("PG_HOST", "localhost")
        port = os.getenv("PG_PORT", "5432")
        db = os.getenv("PG_DB", "volve")
        url = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"
    return create_engine(url)


def write_table(df, table, engine):
    """Replace the rows of `table` with `df`.

    Column names are lower-cased first: PostgreSQL treats unquoted names as
    lower case, so this keeps Python and SQL names identical.

    If the table already exists (created by sql/01_create_schema.sql) we keep its
    structure, keys and types and only swap the data. If it doesn't exist yet,
    pandas creates it.
    """
    df = df.rename(columns=str.lower)
    if inspect(engine).has_table(table):
        with engine.begin() as conn:
            conn.execute(text(f"DELETE FROM {table}"))
        df.to_sql(table, engine, if_exists="append", index=False, chunksize=2000)
    else:
        df.to_sql(table, engine, if_exists="replace", index=False, chunksize=2000)
    print(f"  -> {len(df):,} rows written to table `{table}`")
