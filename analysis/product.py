"""
Product & Category Performance Analysis.

Usage:
    python analysis/product.py
"""

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"


def get_category_revenue(conn: sqlite3.Connection) -> pd.DataFrame:
    """Top categories by revenue and order volume."""
    query = """
    SELECT
        COALESCE(p.product_category_name, 'unknown') AS category,
        COUNT(DISTINCT oi.order_id) AS order_count,
        SUM(oi.price) AS total_revenue,
        SUM(oi.freight_value) AS total_freight,
        ROUND(AVG(oi.price), 2) AS avg_price,
        COUNT(*) AS items_sold
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
    JOIN orders o ON oi.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY category
    ORDER BY total_revenue DESC
    """
    return pd.read_sql_query(query, conn)


def get_category_reviews(conn: sqlite3.Connection) -> pd.DataFrame:
    """Review score distribution by category."""
    query = """
    SELECT
        COALESCE(p.product_category_name, 'unknown') AS category,
        ROUND(AVG(r.review_score), 2) AS avg_score,
        COUNT(r.review_id) AS review_count,
        SUM(CASE WHEN r.review_score >= 4 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) AS pct_positive
    FROM order_reviews r
    JOIN order_items oi ON r.order_id = oi.order_id
    JOIN products p ON oi.product_id = p.product_id
    GROUP BY category
    HAVING review_count >= 50
    ORDER BY avg_score DESC
    """
    return pd.read_sql_query(query, conn)


def get_price_vs_review(conn: sqlite3.Connection) -> pd.DataFrame:
    """Price vs review score data for correlation analysis."""
    query = """
    SELECT
        oi.price,
        r.review_score
    FROM order_items oi
    JOIN order_reviews r ON oi.order_id = r.order_id
    WHERE oi.price > 0
    """
    return pd.read_sql_query(query, conn)


def get_aov_by_category(conn: sqlite3.Connection) -> pd.DataFrame:
    """Average order value by category."""
    query = """
    SELECT
        COALESCE(p.product_category_name, 'unknown') AS category,
        ROUND(SUM(oi.price + oi.freight_value) / COUNT(DISTINCT oi.order_id), 2) AS avg_order_value,
        COUNT(DISTINCT oi.order_id) AS order_count
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
    JOIN orders o ON oi.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY category
    HAVING order_count >= 50
    ORDER BY avg_order_value DESC
    """
    return pd.read_sql_query(query, conn)


def run_product_analysis() -> dict[str, pd.DataFrame]:
    """Run all product analyses and return results."""
    conn = sqlite3.connect(DB_PATH)
    try:
        results = {
            "category_revenue": get_category_revenue(conn),
            "category_reviews": get_category_reviews(conn),
            "price_vs_review": get_price_vs_review(conn),
            "aov_by_category": get_aov_by_category(conn),
        }
    finally:
        conn.close()
    return results


def plot_top_categories(cat_rev: pd.DataFrame, top_n: int = 15) -> plt.Figure:
    """Bar chart of top categories by revenue."""
    data = cat_rev.head(top_n).sort_values("total_revenue")

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    # Revenue
    axes[0].barh(data["category"], data["total_revenue"], color="steelblue")
    axes[0].set_title(f"Top {top_n} Categories by Revenue (R$)")
    axes[0].set_xlabel("Total Revenue (R$)")

    # Volume
    data_vol = cat_rev.head(top_n).sort_values("items_sold")
    axes[1].barh(data_vol["category"], data_vol["items_sold"], color="coral")
    axes[1].set_title(f"Top {top_n} Categories by Items Sold")
    axes[1].set_xlabel("Items Sold")

    plt.tight_layout()
    return fig


def plot_review_analysis(cat_reviews: pd.DataFrame, top_n: int = 20) -> plt.Figure:
    """Review scores by category."""
    best = cat_reviews.head(top_n)
    worst = cat_reviews.tail(top_n).sort_values("avg_score")

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    # Best reviewed
    colors = ["seagreen" if s >= 4 else "gold" if s >= 3 else "salmon" for s in best["avg_score"]]
    axes[0].barh(best["category"], best["avg_score"], color=colors)
    axes[0].set_title(f"Top {top_n} Best Reviewed Categories")
    axes[0].set_xlabel("Average Review Score")
    axes[0].set_xlim(0, 5)

    # Worst reviewed
    colors = ["seagreen" if s >= 4 else "gold" if s >= 3 else "salmon" for s in worst["avg_score"]]
    axes[1].barh(worst["category"], worst["avg_score"], color=colors)
    axes[1].set_title(f"Top {top_n} Lowest Reviewed Categories")
    axes[1].set_xlabel("Average Review Score")
    axes[1].set_xlim(0, 5)

    plt.tight_layout()
    return fig


def plot_price_review_correlation(pvr: pd.DataFrame) -> plt.Figure:
    """Scatter plot of price vs review score."""
    fig, ax = plt.subplots(figsize=(10, 6))

    # Bin prices and compute mean review score per bin
    pvr = pvr[pvr["price"] <= pvr["price"].quantile(0.95)]  # Remove outliers
    pvr["price_bin"] = pd.cut(pvr["price"], bins=20)
    binned = pvr.groupby("price_bin", observed=True)["review_score"].agg(["mean", "count"]).reset_index()
    binned["price_mid"] = binned["price_bin"].apply(lambda x: x.mid)

    ax.scatter(binned["price_mid"], binned["mean"], s=binned["count"] / 10, alpha=0.7, color="steelblue")
    ax.set_title("Price vs. Average Review Score")
    ax.set_xlabel("Price (R$)")
    ax.set_ylabel("Average Review Score")
    ax.set_ylim(1, 5)

    correlation = pvr["price"].corr(pvr["review_score"])
    ax.annotate(f"Correlation: {correlation:.3f}", xy=(0.05, 0.95), xycoords="axes fraction", fontsize=12)

    plt.tight_layout()
    return fig


if __name__ == "__main__":
    results = run_product_analysis()

    print("Top 10 Categories by Revenue:")
    print(results["category_revenue"].head(10).to_string(index=False))
    print(f"\nTop 10 Categories by AOV:")
    print(results["aov_by_category"].head(10).to_string(index=False))
    print(f"\nPrice-Review Correlation: {results['price_vs_review']['price'].corr(results['price_vs_review']['review_score']):.3f}")

    fig1 = plot_top_categories(results["category_revenue"])
    fig2 = plot_review_analysis(results["category_reviews"])
    fig3 = plot_price_review_correlation(results["price_vs_review"])
    plt.show()
