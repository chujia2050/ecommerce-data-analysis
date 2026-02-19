"""
Customer Lifetime Value (CLV) Model.

Estimates CLV using: CLV = Avg_Revenue x (Retention / (1 - Retention))

Usage:
    python models/clv.py
"""

import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"


def get_customer_revenue(conn: sqlite3.Connection) -> pd.DataFrame:
    """Get revenue per customer per period (month)."""
    query = """
    SELECT
        c.customer_unique_id,
        strftime('%Y-%m', o.order_purchase_timestamp) AS month,
        SUM(p.payment_value) AS revenue
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_purchase_timestamp IS NOT NULL
    GROUP BY c.customer_unique_id, month
    """
    return pd.read_sql_query(query, conn)


def get_customer_summary(conn: sqlite3.Connection) -> pd.DataFrame:
    """Summary statistics per customer for CLV calculation."""
    query = """
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT strftime('%Y-%m', o.order_purchase_timestamp)) AS active_months,
        COUNT(DISTINCT o.order_id) AS total_orders,
        ROUND(SUM(p.payment_value), 2) AS total_revenue,
        ROUND(AVG(p.payment_value), 2) AS avg_order_value
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_purchase_timestamp IS NOT NULL
    GROUP BY c.customer_unique_id
    HAVING total_revenue > 0
    """
    return pd.read_sql_query(query, conn)


def calculate_clv(
    customer_summary: pd.DataFrame,
    retention_rate: float,
    discount_rate: float = 0.01,
) -> pd.DataFrame:
    """
    Calculate CLV for each customer.

    Simple CLV formula: CLV = Avg_Revenue * (Retention / (1 - Retention))
    With discount: CLV = Avg_Revenue * (Retention / (1 + Discount - Retention))
    """
    df = customer_summary.copy()

    avg_revenue_per_period = df["total_revenue"] / df["active_months"]

    if retention_rate >= 1.0:
        retention_rate = 0.99  # Cap to avoid division by zero

    multiplier = retention_rate / (1 + discount_rate - retention_rate)
    df["clv"] = (avg_revenue_per_period * multiplier).round(2)

    # Ensure non-negative
    df["clv"] = df["clv"].clip(lower=0)

    return df


def segment_clv(df: pd.DataFrame) -> pd.DataFrame:
    """Add CLV segment labels."""
    df = df.copy()

    q90 = df["clv"].quantile(0.9)
    q70 = df["clv"].quantile(0.7)
    q40 = df["clv"].quantile(0.4)

    conditions = [
        df["clv"] >= q90,
        df["clv"] >= q70,
        df["clv"] >= q40,
    ]
    choices = ["Platinum", "Gold", "Silver"]
    df["clv_segment"] = np.select(conditions, choices, default="Bronze")

    return df


def compute_retention_rate_sql(conn: sqlite3.Connection) -> float:
    """Compute retention rate directly via SQL (fast alternative to cohort pipeline)."""
    query = """
    SELECT
        COUNT(DISTINCT CASE WHEN order_count > 1 THEN customer_unique_id END) * 1.0
        / COUNT(DISTINCT customer_unique_id) AS retention_rate
    FROM (
        SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS order_count
        FROM customers c
        JOIN orders o ON c.customer_id = o.customer_id
        WHERE o.order_status = 'delivered'
        GROUP BY c.customer_unique_id
    )
    """
    result = pd.read_sql_query(query, conn)
    return result["retention_rate"].iloc[0]


def run_clv_analysis(retention_rate: float = None) -> pd.DataFrame:
    """Run CLV analysis. If retention_rate is None, compute from data."""
    conn = sqlite3.connect(DB_PATH)
    try:
        customer_summary = get_customer_summary(conn)

        if retention_rate is None:
            retention_rate = compute_retention_rate_sql(conn)
    finally:
        conn.close()

    clv_df = calculate_clv(customer_summary, retention_rate)
    clv_df = segment_clv(clv_df)

    return clv_df


def get_clv_summary(clv_df: pd.DataFrame) -> pd.DataFrame:
    """Summary table of CLV by segment."""
    summary = (
        clv_df.groupby("clv_segment")
        .agg(
            customers=("customer_unique_id", "count"),
            avg_clv=("clv", "mean"),
            median_clv=("clv", "median"),
            total_clv=("clv", "sum"),
            avg_orders=("total_orders", "mean"),
            avg_revenue=("total_revenue", "mean"),
        )
        .round(2)
        .sort_values("avg_clv", ascending=False)
        .reset_index()
    )
    return summary


def plot_clv_distribution(clv_df: pd.DataFrame) -> plt.Figure:
    """Plot CLV distribution and segments."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Distribution (capped at 95th percentile for readability)
    cap = clv_df["clv"].quantile(0.95)
    axes[0].hist(clv_df["clv"].clip(upper=cap), bins=50, color="steelblue", edgecolor="white")
    axes[0].set_title("CLV Distribution")
    axes[0].set_xlabel("Customer Lifetime Value (R$)")
    axes[0].set_ylabel("Customers")

    # Segment counts
    seg_order = ["Platinum", "Gold", "Silver", "Bronze"]
    seg_colors = ["#E5E4E2", "#FFD700", "#C0C0C0", "#CD7F32"]
    seg_counts = clv_df["clv_segment"].value_counts().reindex(seg_order).fillna(0)

    axes[1].bar(seg_counts.index, seg_counts.values, color=seg_colors, edgecolor="gray")
    axes[1].set_title("Customers by CLV Segment")
    axes[1].set_ylabel("Number of Customers")

    plt.tight_layout()
    return fig


if __name__ == "__main__":
    clv_df = run_clv_analysis()

    print(f"Total customers: {len(clv_df):,}")
    print(f"Average CLV: R$ {clv_df['clv'].mean():.2f}")
    print(f"Median CLV: R$ {clv_df['clv'].median():.2f}")
    print(f"\nCLV by Segment:")
    print(get_clv_summary(clv_df).to_string(index=False))

    fig = plot_clv_distribution(clv_df)
    plt.show()
