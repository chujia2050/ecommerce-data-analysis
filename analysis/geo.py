"""
Geographic Revenue & Delivery Analysis.

Usage:
    python analysis/geo.py
"""

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"


def get_revenue_by_state(conn: sqlite3.Connection) -> pd.DataFrame:
    """Revenue and order counts by customer state."""
    query = """
    SELECT
        c.customer_state AS state,
        COUNT(DISTINCT o.order_id) AS order_count,
        COUNT(DISTINCT c.customer_unique_id) AS customer_count,
        ROUND(SUM(p.payment_value), 2) AS total_revenue,
        ROUND(AVG(p.payment_value), 2) AS avg_order_value
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_state
    ORDER BY total_revenue DESC
    """
    return pd.read_sql_query(query, conn)


def get_delivery_time_by_state(conn: sqlite3.Connection) -> pd.DataFrame:
    """Average delivery time by customer state."""
    query = """
    SELECT
        c.customer_state AS state,
        ROUND(AVG(
            julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp)
        ), 1) AS avg_delivery_days,
        ROUND(AVG(
            julianday(o.order_estimated_delivery_date) - julianday(o.order_purchase_timestamp)
        ), 1) AS avg_estimated_days,
        COUNT(DISTINCT o.order_id) AS order_count
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_purchase_timestamp IS NOT NULL
    GROUP BY c.customer_state
    HAVING order_count >= 10
    ORDER BY avg_delivery_days ASC
    """
    return pd.read_sql_query(query, conn)


def get_seller_concentration(conn: sqlite3.Connection) -> pd.DataFrame:
    """Seller count and revenue by state."""
    query = """
    SELECT
        s.seller_state AS state,
        COUNT(DISTINCT s.seller_id) AS seller_count,
        ROUND(SUM(oi.price), 2) AS total_revenue,
        COUNT(DISTINCT oi.order_id) AS orders_fulfilled
    FROM sellers s
    JOIN order_items oi ON s.seller_id = oi.seller_id
    JOIN orders o ON oi.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY s.seller_state
    ORDER BY seller_count DESC
    """
    return pd.read_sql_query(query, conn)


def run_geo_analysis() -> dict[str, pd.DataFrame]:
    """Run all geographic analyses and return results."""
    conn = sqlite3.connect(DB_PATH)
    try:
        results = {
            "revenue_by_state": get_revenue_by_state(conn),
            "delivery_time": get_delivery_time_by_state(conn),
            "seller_concentration": get_seller_concentration(conn),
        }
    finally:
        conn.close()
    return results


def plot_revenue_by_state(rev: pd.DataFrame) -> plt.Figure:
    """Bar chart of revenue by state."""
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    data = rev.sort_values("total_revenue", ascending=True)

    axes[0].barh(data["state"], data["total_revenue"], color="steelblue")
    axes[0].set_title("Total Revenue by State (R$)")
    axes[0].set_xlabel("Revenue (R$)")

    axes[1].barh(data["state"], data["customer_count"], color="coral")
    axes[1].set_title("Customer Count by State")
    axes[1].set_xlabel("Customers")

    plt.tight_layout()
    return fig


def plot_delivery_times(delivery: pd.DataFrame) -> plt.Figure:
    """Delivery time by state."""
    data = delivery.sort_values("avg_delivery_days")

    fig, ax = plt.subplots(figsize=(12, 8))

    colors = ["seagreen" if d <= 10 else "gold" if d <= 15 else "salmon" for d in data["avg_delivery_days"]]
    bars = ax.barh(data["state"], data["avg_delivery_days"], color=colors, label="Actual")
    ax.barh(data["state"], data["avg_estimated_days"], color="none", edgecolor="gray", linestyle="--", label="Estimated")

    ax.set_title("Average Delivery Time by State (Days)")
    ax.set_xlabel("Days")
    ax.legend()

    plt.tight_layout()
    return fig


def plot_seller_map(sellers: pd.DataFrame) -> plt.Figure:
    """Seller concentration by state."""
    data = sellers.sort_values("seller_count", ascending=True)

    fig, ax = plt.subplots(figsize=(12, 7))
    ax.barh(data["state"], data["seller_count"], color="mediumpurple")
    ax.set_title("Seller Concentration by State")
    ax.set_xlabel("Number of Sellers")

    plt.tight_layout()
    return fig


if __name__ == "__main__":
    results = run_geo_analysis()

    print("Revenue by State (Top 10):")
    print(results["revenue_by_state"].head(10).to_string(index=False))
    print(f"\nDelivery Times (Fastest 5):")
    print(results["delivery_time"].head(5).to_string(index=False))
    print(f"\nSeller Concentration (Top 5):")
    print(results["seller_concentration"].head(5).to_string(index=False))

    fig1 = plot_revenue_by_state(results["revenue_by_state"])
    fig2 = plot_delivery_times(results["delivery_time"])
    fig3 = plot_seller_map(results["seller_concentration"])
    plt.show()
