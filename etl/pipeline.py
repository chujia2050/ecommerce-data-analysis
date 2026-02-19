"""
ETL Pipeline: Load Olist Brazilian E-Commerce CSVs into SQLite.

Usage:
    python etl/pipeline.py
"""

import os
import sqlite3
import pandas as pd
from pathlib import Path

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"
SCHEMA_PATH = PROJECT_ROOT / "database" / "schema.sql"

# Mapping: CSV filename -> table name
CSV_TABLE_MAP = {
    "olist_customers_dataset.csv": "customers",
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "olist_geolocation_dataset.csv": "geolocation",
}

# Date columns that need parsing
DATE_COLUMNS = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "order_reviews": [
        "review_creation_date",
        "review_answer_timestamp",
    ],
    "order_items": [
        "shipping_limit_date",
    ],
}


def create_database(conn: sqlite3.Connection) -> None:
    """Execute schema.sql to create all tables."""
    with open(SCHEMA_PATH, "r") as f:
        schema = f.read()
    conn.executescript(schema)
    print("Database schema created.")


def clean_dataframe(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    """Clean a dataframe before loading into SQLite."""
    # Parse date columns
    if table_name in DATE_COLUMNS:
        for col in DATE_COLUMNS[table_name]:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")
                # Store as ISO format strings for SQLite
                df[col] = df[col].dt.strftime("%Y-%m-%d %H:%M:%S")
                df[col] = df[col].where(df[col].notna(), None)

    # Strip whitespace from string columns
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].str.strip()

    # Drop fully duplicate rows
    df = df.drop_duplicates()

    return df


def load_csv_to_table(
    conn: sqlite3.Connection, csv_path: Path, table_name: str
) -> int:
    """Load a single CSV into a SQLite table. Returns row count."""
    df = pd.read_csv(csv_path, low_memory=False)
    df = clean_dataframe(df, table_name)

    # For geolocation, deduplicate on zip_code prefix (keep first)
    if table_name == "geolocation":
        df = df.drop_duplicates(subset=["geolocation_zip_code_prefix"], keep="first")

    df.to_sql(table_name, conn, if_exists="append", index=False)
    return len(df)


def run_pipeline() -> None:
    """Run the full ETL pipeline."""
    # Check data directory
    if not DATA_DIR.exists():
        print(f"ERROR: Data directory not found: {DATA_DIR}")
        print("Please download the Olist dataset from Kaggle and place CSVs in data/")
        print("https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce")
        return

    csv_files = list(DATA_DIR.glob("*.csv"))
    if not csv_files:
        print(f"ERROR: No CSV files found in {DATA_DIR}")
        print("Please download the Olist dataset from Kaggle and place CSVs in data/")
        return

    # Remove existing database
    if DB_PATH.exists():
        os.remove(DB_PATH)
        print(f"Removed existing database: {DB_PATH}")

    # Create database and load data
    conn = sqlite3.connect(DB_PATH)
    try:
        create_database(conn)

        print("\nLoading CSV files...")
        print("-" * 50)

        total_rows = 0
        for csv_name, table_name in CSV_TABLE_MAP.items():
            csv_path = DATA_DIR / csv_name
            if not csv_path.exists():
                print(f"  SKIP: {csv_name} not found")
                continue

            row_count = load_csv_to_table(conn, csv_path, table_name)
            total_rows += row_count
            print(f"  {table_name:20s} <- {csv_name:45s} ({row_count:,} rows)")

        conn.commit()

        # Print summary
        print("-" * 50)
        print(f"Total rows loaded: {total_rows:,}")
        print(f"Database saved to: {DB_PATH}")

        # Verify counts
        print("\nTable verification:")
        print("-" * 50)
        cursor = conn.cursor()
        for table_name in CSV_TABLE_MAP.values():
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"  {table_name:20s}: {count:,} rows")

    finally:
        conn.close()

    print("\nETL pipeline completed successfully.")


if __name__ == "__main__":
    run_pipeline()
