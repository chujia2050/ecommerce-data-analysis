"""
Cohort Retention Analysis.

Groups customers by their first purchase month and tracks
retention rates over subsequent months.

Usage:
    python analysis/cohort.py
"""

import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"


def get_cohort_data(conn: sqlite3.Connection) -> pd.DataFrame:
    """Fetch order data with customer cohort month."""
    query = """
    SELECT
        c.customer_unique_id,
        o.order_purchase_timestamp
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
      AND o.order_purchase_timestamp IS NOT NULL
    ORDER BY o.order_purchase_timestamp
    """
    df = pd.read_sql_query(query, conn)
    df["order_purchase_timestamp"] = pd.to_datetime(df["order_purchase_timestamp"])
    return df


def build_cohort_table(df: pd.DataFrame) -> pd.DataFrame:
    """Build a cohort retention table."""
    # Assign order month
    df["order_month"] = df["order_purchase_timestamp"].dt.to_period("M")

    # Get first purchase month per customer (cohort)
    cohorts = df.groupby("customer_unique_id")["order_month"].min().rename("cohort_month")
    df = df.merge(cohorts, on="customer_unique_id")

    # Compute period number (months since cohort)
    df["period_number"] = (df["order_month"] - df["cohort_month"]).apply(lambda x: x.n)

    # Cohort table: unique customers per (cohort_month, period_number)
    cohort_table = (
        df.groupby(["cohort_month", "period_number"])["customer_unique_id"]
        .nunique()
        .reset_index()
        .rename(columns={"customer_unique_id": "customers"})
    )

    # Pivot
    cohort_pivot = cohort_table.pivot(
        index="cohort_month", columns="period_number", values="customers"
    )

    return cohort_pivot


def compute_retention_rates(cohort_pivot: pd.DataFrame) -> pd.DataFrame:
    """Convert cohort counts to retention percentages."""
    cohort_sizes = cohort_pivot[0]  # Period 0 = cohort size
    retention = cohort_pivot.divide(cohort_sizes, axis=0) * 100
    return retention


def get_retention_rate(conn: sqlite3.Connection = None) -> float:
    """Calculate overall average retention rate (period 1) for use in CLV model."""
    if conn is None:
        conn = sqlite3.connect(DB_PATH)
        close = True
    else:
        close = False

    try:
        df = get_cohort_data(conn)
    finally:
        if close:
            conn.close()

    cohort_pivot = build_cohort_table(df)
    retention = compute_retention_rates(cohort_pivot)

    # Average retention at period 1 (i.e., customers who came back after their first month)
    if 1 in retention.columns:
        avg_retention = retention[1].dropna().mean() / 100
    else:
        avg_retention = 0.0

    return avg_retention


def run_cohort_analysis() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run cohort analysis and return (cohort_counts, retention_pct)."""
    conn = sqlite3.connect(DB_PATH)
    try:
        df = get_cohort_data(conn)
    finally:
        conn.close()

    cohort_pivot = build_cohort_table(df)
    retention = compute_retention_rates(cohort_pivot)

    return cohort_pivot, retention


def plot_cohort_heatmap(retention: pd.DataFrame, max_periods: int = 12) -> plt.Figure:
    """Create a cohort retention heatmap."""
    # Limit to first N periods for readability
    cols = [c for c in retention.columns if c <= max_periods]
    data = retention[cols].copy()

    # Only show cohorts with enough data
    data = data.dropna(how="all")

    # Format index as string
    data.index = data.index.astype(str)

    fig, ax = plt.subplots(figsize=(14, max(6, len(data) * 0.4)))
    sns.heatmap(
        data,
        annot=True,
        fmt=".1f",
        cmap="YlOrRd",
        linewidths=0.5,
        ax=ax,
        vmin=0,
        vmax=100,
        cbar_kws={"label": "Retention %"},
    )
    ax.set_title("Cohort Retention Analysis (% of Customers Returning)")
    ax.set_xlabel("Months After First Purchase")
    ax.set_ylabel("Cohort (First Purchase Month)")

    plt.tight_layout()
    return fig


if __name__ == "__main__":
    cohort_counts, retention = run_cohort_analysis()

    print("Cohort sizes (period 0):")
    print(cohort_counts[0].to_string())
    print(f"\nAverage retention (period 1): {retention[1].dropna().mean():.1f}%")

    fig = plot_cohort_heatmap(retention)
    plt.show()
