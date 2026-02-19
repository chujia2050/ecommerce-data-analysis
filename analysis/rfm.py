"""
RFM (Recency, Frequency, Monetary) Customer Segmentation Analysis.

Usage:
    python analysis/rfm.py
"""

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"


def get_rfm_data(conn: sqlite3.Connection) -> pd.DataFrame:
    """Calculate RFM metrics per customer using SQL."""
    query = """
    WITH customer_orders AS (
        SELECT
            c.customer_unique_id,
            o.order_purchase_timestamp,
            p.payment_value
        FROM customers c
        JOIN orders o ON c.customer_id = o.customer_id
        JOIN order_payments p ON o.order_id = p.order_id
        WHERE o.order_status = 'delivered'
          AND o.order_purchase_timestamp IS NOT NULL
    ),
    reference_date AS (
        SELECT MAX(order_purchase_timestamp) AS max_date
        FROM customer_orders
    )
    SELECT
        co.customer_unique_id,
        CAST(julianday(rd.max_date) - julianday(MAX(co.order_purchase_timestamp)) AS INTEGER) AS recency,
        COUNT(DISTINCT co.order_purchase_timestamp) AS frequency,
        ROUND(SUM(co.payment_value), 2) AS monetary
    FROM customer_orders co, reference_date rd
    GROUP BY co.customer_unique_id
    HAVING monetary > 0
    """
    return pd.read_sql_query(query, conn)


def assign_rfm_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Assign RFM scores (1-5) using quantile-based binning."""
    df = df.copy()

    # Recency: lower is better -> higher score
    df["r_score"] = pd.qcut(df["recency"], q=5, labels=[5, 4, 3, 2, 1], duplicates="drop")

    # Frequency: higher is better -> higher score
    df["f_score"] = pd.qcut(df["frequency"].rank(method="first"), q=5, labels=[1, 2, 3, 4, 5], duplicates="drop")

    # Monetary: higher is better -> higher score
    df["m_score"] = pd.qcut(df["monetary"], q=5, labels=[1, 2, 3, 4, 5], duplicates="drop")

    # Convert to int
    for col in ["r_score", "f_score", "m_score"]:
        df[col] = df[col].astype(int)

    df["rfm_score"] = df["r_score"] * 100 + df["f_score"] * 10 + df["m_score"]

    return df


def assign_segments(df: pd.DataFrame) -> pd.DataFrame:
    """Map RFM scores to customer segments."""
    df = df.copy()

    def segment(row):
        r, f = row["r_score"], row["f_score"]
        if r >= 4 and f >= 4:
            return "Champions"
        elif r >= 3 and f >= 3:
            return "Loyal Customers"
        elif r >= 4 and f <= 2:
            return "New Customers"
        elif r >= 3 and f <= 2:
            return "Promising"
        elif r <= 2 and f >= 3:
            return "At Risk"
        elif r <= 2 and f >= 4:
            return "Can't Lose Them"
        elif r <= 2 and f <= 2:
            return "Lost"
        else:
            return "Need Attention"

    df["segment"] = df.apply(segment, axis=1)
    return df


def run_rfm_analysis() -> pd.DataFrame:
    """Run full RFM analysis and return results."""
    conn = sqlite3.connect(DB_PATH)
    try:
        rfm = get_rfm_data(conn)
    finally:
        conn.close()

    rfm = assign_rfm_scores(rfm)
    rfm = assign_segments(rfm)
    return rfm


def plot_rfm_segments(rfm: pd.DataFrame) -> plt.Figure:
    """Create segment distribution visualization."""
    segment_counts = rfm["segment"].value_counts()

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Bar chart
    segment_counts.plot(kind="barh", ax=axes[0], color=sns.color_palette("viridis", len(segment_counts)))
    axes[0].set_title("Customer Segments (Count)")
    axes[0].set_xlabel("Number of Customers")

    # Pie chart
    axes[1].pie(
        segment_counts.values,
        labels=segment_counts.index,
        autopct="%1.1f%%",
        colors=sns.color_palette("viridis", len(segment_counts)),
    )
    axes[1].set_title("Customer Segments (Distribution)")

    plt.tight_layout()
    return fig


def plot_rfm_distributions(rfm: pd.DataFrame) -> plt.Figure:
    """Plot distributions of R, F, M values."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    axes[0].hist(rfm["recency"], bins=50, color="steelblue", edgecolor="white")
    axes[0].set_title("Recency Distribution (days)")
    axes[0].set_xlabel("Days Since Last Purchase")

    axes[1].hist(rfm["frequency"], bins=20, color="coral", edgecolor="white")
    axes[1].set_title("Frequency Distribution")
    axes[1].set_xlabel("Number of Purchases")

    axes[2].hist(rfm["monetary"], bins=50, color="seagreen", edgecolor="white")
    axes[2].set_title("Monetary Distribution (R$)")
    axes[2].set_xlabel("Total Spend")

    plt.tight_layout()
    return fig


if __name__ == "__main__":
    rfm = run_rfm_analysis()
    print(f"Total customers analyzed: {len(rfm):,}")
    print(f"\nSegment distribution:\n{rfm['segment'].value_counts()}")
    print(f"\nRFM summary statistics:\n{rfm[['recency', 'frequency', 'monetary']].describe()}")

    fig1 = plot_rfm_segments(rfm)
    fig2 = plot_rfm_distributions(rfm)
    plt.show()
