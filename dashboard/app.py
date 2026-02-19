"""
Streamlit Dashboard for Olist E-Commerce Data Analysis.

Usage:
    streamlit run dashboard/app.py
"""

import sys
from pathlib import Path

# Add project root to path so we can import analysis/models modules
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@st.cache_resource
def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


@st.cache_data(ttl=300)
def run_query(query: str) -> pd.DataFrame:
    conn = get_connection()
    return pd.read_sql_query(query, conn)


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Olist E-Commerce Analytics",
    page_icon="📊",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

st.sidebar.title("Navigation")
page = st.sidebar.radio(
    "Go to",
    ["Overview", "Customers", "Products", "Geography", "Forecasting"],
)


# ===================================================================
# OVERVIEW PAGE
# ===================================================================

def page_overview():
    st.title("E-Commerce Analytics Overview")

    # KPI metrics
    kpi = run_query("""
        SELECT
            ROUND(SUM(p.payment_value), 2) AS total_revenue,
            COUNT(DISTINCT o.order_id) AS total_orders,
            COUNT(DISTINCT c.customer_unique_id) AS total_customers,
            ROUND(SUM(p.payment_value) / COUNT(DISTINCT o.order_id), 2) AS avg_order_value
        FROM orders o
        JOIN order_payments p ON o.order_id = p.order_id
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'delivered'
    """)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Revenue", f"R$ {kpi['total_revenue'].iloc[0]:,.2f}")
    c2.metric("Total Orders", f"{kpi['total_orders'].iloc[0]:,}")
    c3.metric("Unique Customers", f"{kpi['total_customers'].iloc[0]:,}")
    c4.metric("Avg Order Value", f"R$ {kpi['avg_order_value'].iloc[0]:,.2f}")

    st.markdown("---")

    # Monthly revenue trend
    monthly = run_query("""
        SELECT
            strftime('%Y-%m', o.order_purchase_timestamp) AS month,
            ROUND(SUM(p.payment_value), 2) AS revenue,
            COUNT(DISTINCT o.order_id) AS orders
        FROM orders o
        JOIN order_payments p ON o.order_id = p.order_id
        WHERE o.order_status = 'delivered'
          AND o.order_purchase_timestamp IS NOT NULL
        GROUP BY month
        HAVING orders >= 10
        ORDER BY month
    """)
    monthly["month"] = pd.to_datetime(monthly["month"])

    fig = px.line(
        monthly, x="month", y="revenue",
        title="Monthly Revenue Trend",
        labels={"month": "Month", "revenue": "Revenue (R$)"},
    )
    fig.update_traces(mode="lines+markers")
    st.plotly_chart(fig, width="stretch")

    # Order status breakdown
    col1, col2 = st.columns(2)

    with col1:
        status = run_query("""
            SELECT order_status, COUNT(*) AS count
            FROM orders
            GROUP BY order_status
            ORDER BY count DESC
        """)
        fig = px.pie(status, names="order_status", values="count", title="Order Status Distribution")
        st.plotly_chart(fig, width="stretch")

    with col2:
        payment = run_query("""
            SELECT payment_type, COUNT(*) AS count, ROUND(SUM(payment_value), 2) AS total
            FROM order_payments
            GROUP BY payment_type
            ORDER BY total DESC
        """)
        fig = px.bar(payment, x="payment_type", y="total", title="Revenue by Payment Type",
                     labels={"payment_type": "Payment Type", "total": "Revenue (R$)"})
        st.plotly_chart(fig, width="stretch")


# ===================================================================
# CUSTOMERS PAGE
# ===================================================================

def page_customers():
    st.title("Customer Analysis")

    # RFM Segmentation
    st.header("RFM Segmentation")

    from analysis.rfm import run_rfm_analysis
    rfm = run_rfm_analysis()

    seg_counts = rfm["segment"].value_counts().reset_index()
    seg_counts.columns = ["segment", "count"]

    col1, col2 = st.columns(2)

    with col1:
        fig = px.bar(
            seg_counts, x="count", y="segment", orientation="h",
            title="Customer Segments",
            labels={"count": "Customers", "segment": "Segment"},
            color="segment",
        )
        st.plotly_chart(fig, width="stretch")

    with col2:
        fig = px.pie(
            seg_counts, names="segment", values="count",
            title="Segment Distribution",
        )
        st.plotly_chart(fig, width="stretch")

    # Segment summary table
    seg_summary = (
        rfm.groupby("segment")
        .agg(
            customers=("customer_unique_id", "count"),
            avg_recency=("recency", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
        )
        .round(1)
        .sort_values("avg_monetary", ascending=False)
        .reset_index()
    )
    st.dataframe(seg_summary, width="stretch")

    # Cohort Analysis
    st.markdown("---")
    st.header("Cohort Retention Analysis")

    from analysis.cohort import run_cohort_analysis

    cohort_counts, retention = run_cohort_analysis()

    # Limit to 12 periods for display
    max_periods = 12
    cols = [c for c in retention.columns if c <= max_periods]
    ret_display = retention[cols].dropna(how="all")
    ret_display.index = ret_display.index.astype(str)

    fig = px.imshow(
        ret_display.values,
        x=[str(c) for c in ret_display.columns],
        y=list(ret_display.index),
        color_continuous_scale="YlOrRd",
        aspect="auto",
        title="Cohort Retention Heatmap (% Returning)",
        labels={"x": "Months After First Purchase", "y": "Cohort", "color": "Retention %"},
        zmin=0, zmax=100,
    )
    fig.update_layout(height=max(400, len(ret_display) * 25))
    st.plotly_chart(fig, width="stretch")


# ===================================================================
# PRODUCTS PAGE
# ===================================================================

def page_products():
    st.title("Product & Category Performance")

    from analysis.product import run_product_analysis
    results = run_product_analysis()

    # Top categories
    st.header("Top Categories by Revenue")
    top_n = st.slider("Number of categories to show", 5, 30, 15)
    cat_rev = results["category_revenue"].head(top_n)

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(
            cat_rev, x="total_revenue", y="category", orientation="h",
            title=f"Top {top_n} Categories by Revenue",
            labels={"total_revenue": "Revenue (R$)", "category": "Category"},
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")

    with col2:
        fig = px.bar(
            cat_rev, x="items_sold", y="category", orientation="h",
            title=f"Top {top_n} Categories by Volume",
            labels={"items_sold": "Items Sold", "category": "Category"},
            color_discrete_sequence=["coral"],
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")

    # AOV by category
    st.markdown("---")
    st.header("Average Order Value by Category")
    aov = results["aov_by_category"].head(top_n)
    fig = px.bar(
        aov, x="avg_order_value", y="category", orientation="h",
        title=f"Top {top_n} Categories by AOV",
        labels={"avg_order_value": "Avg Order Value (R$)", "category": "Category"},
        color_discrete_sequence=["seagreen"],
    )
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, width="stretch")

    # Review analysis
    st.markdown("---")
    st.header("Review Analysis")

    cat_reviews = results["category_reviews"]

    col1, col2 = st.columns(2)
    with col1:
        best = cat_reviews.head(15)
        fig = px.bar(
            best, x="avg_score", y="category", orientation="h",
            title="Best Reviewed Categories",
            labels={"avg_score": "Avg Score", "category": "Category"},
            color="avg_score", color_continuous_scale="RdYlGn",
            range_color=[1, 5],
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")

    with col2:
        worst = cat_reviews.tail(15).sort_values("avg_score", ascending=False)
        fig = px.bar(
            worst, x="avg_score", y="category", orientation="h",
            title="Lowest Reviewed Categories",
            labels={"avg_score": "Avg Score", "category": "Category"},
            color="avg_score", color_continuous_scale="RdYlGn",
            range_color=[1, 5],
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")

    # Price vs review
    st.markdown("---")
    st.header("Price vs Review Score")
    pvr = results["price_vs_review"]
    correlation = pvr["price"].corr(pvr["review_score"])
    st.metric("Price-Review Correlation", f"{correlation:.3f}")

    pvr_capped = pvr[pvr["price"] <= pvr["price"].quantile(0.95)]
    fig = px.scatter(
        pvr_capped.sample(min(5000, len(pvr_capped)), random_state=42),
        x="price", y="review_score",
        title="Price vs Review Score (sampled)",
        labels={"price": "Price (R$)", "review_score": "Review Score"},
        opacity=0.3,
    )
    st.plotly_chart(fig, width="stretch")


# ===================================================================
# GEOGRAPHY PAGE
# ===================================================================

def page_geography():
    st.title("Geographic Analysis")

    from analysis.geo import run_geo_analysis
    results = run_geo_analysis()

    # Revenue by state
    st.header("Revenue by State")
    rev = results["revenue_by_state"]

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(
            rev, x="total_revenue", y="state", orientation="h",
            title="Total Revenue by State",
            labels={"total_revenue": "Revenue (R$)", "state": "State"},
            color="total_revenue", color_continuous_scale="Blues",
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")

    with col2:
        fig = px.bar(
            rev, x="customer_count", y="state", orientation="h",
            title="Customer Count by State",
            labels={"customer_count": "Customers", "state": "State"},
            color_discrete_sequence=["coral"],
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, width="stretch")

    # Revenue summary table
    st.dataframe(rev, width="stretch")

    # Delivery times
    st.markdown("---")
    st.header("Delivery Performance by State")
    delivery = results["delivery_time"]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=delivery["state"], x=delivery["avg_delivery_days"],
        name="Actual", orientation="h", marker_color="steelblue",
    ))
    fig.add_trace(go.Bar(
        y=delivery["state"], x=delivery["avg_estimated_days"],
        name="Estimated", orientation="h", marker_color="lightcoral",
    ))
    fig.update_layout(
        title="Avg Delivery Time: Actual vs Estimated",
        barmode="group",
        xaxis_title="Days",
        yaxis={"categoryorder": "total ascending"},
    )
    st.plotly_chart(fig, width="stretch")

    # Seller concentration
    st.markdown("---")
    st.header("Seller Concentration")
    sellers = results["seller_concentration"]

    fig = px.bar(
        sellers, x="seller_count", y="state", orientation="h",
        title="Number of Sellers by State",
        labels={"seller_count": "Sellers", "state": "State"},
        color_discrete_sequence=["mediumpurple"],
    )
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, width="stretch")


# ===================================================================
# FORECASTING PAGE
# ===================================================================

@st.cache_data(ttl=600)
def _cached_forecast(periods: int):
    from models.forecast import run_forecast
    historical, future, _model = run_forecast(periods)
    return historical, future


@st.cache_data(ttl=600)
def _cached_clv():
    from models.clv import run_clv_analysis, get_clv_summary
    clv_df = run_clv_analysis()
    summary = get_clv_summary(clv_df)
    return clv_df, summary


def page_forecasting():
    st.title("Revenue Forecasting & CLV")

    # Revenue Forecast
    st.header("Monthly Revenue Forecast")

    forecast_periods = st.slider("Forecast periods (months)", 3, 12, 6)

    with st.spinner("Computing revenue forecast..."):
        historical, future = _cached_forecast(forecast_periods)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=historical["month"], y=historical["revenue"],
        mode="lines+markers", name="Actual",
        line=dict(color="steelblue"),
    ))
    fig.add_trace(go.Scatter(
        x=historical["month"], y=historical["predicted"],
        mode="lines", name="Model Fit",
        line=dict(color="coral", dash="dash"),
    ))
    fig.add_trace(go.Scatter(
        x=future["month"], y=future["predicted_revenue"],
        mode="lines+markers", name="Forecast",
        line=dict(color="seagreen", dash="dash"),
        marker=dict(symbol="square"),
    ))
    fig.update_layout(
        title="Revenue: Historical & Forecast",
        xaxis_title="Month",
        yaxis_title="Revenue (R$)",
    )
    st.plotly_chart(fig, width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Historical (Last 6 Months)")
        st.dataframe(
            historical[["month", "revenue", "order_count"]].tail(6),
            width="stretch",
        )
    with col2:
        st.subheader("Forecast")
        st.dataframe(future, width="stretch")

    # CLV
    st.markdown("---")
    st.header("Customer Lifetime Value")

    with st.spinner("Computing CLV..."):
        clv_df, clv_summary = _cached_clv()

    col1, col2, col3 = st.columns(3)
    col1.metric("Avg CLV", f"R$ {clv_df['clv'].mean():.2f}")
    col2.metric("Median CLV", f"R$ {clv_df['clv'].median():.2f}")
    col3.metric("Total Customer Value", f"R$ {clv_df['clv'].sum():,.2f}")

    st.subheader("CLV by Segment")
    st.dataframe(clv_summary, width="stretch")

    fig = px.bar(
        clv_summary, x="clv_segment", y="avg_clv",
        title="Average CLV by Segment",
        labels={"clv_segment": "Segment", "avg_clv": "Average CLV (R$)"},
        color="clv_segment",
        color_discrete_map={"Platinum": "#E5E4E2", "Gold": "#FFD700", "Silver": "#C0C0C0", "Bronze": "#CD7F32"},
    )
    st.plotly_chart(fig, width="stretch")

    # CLV distribution
    cap = clv_df["clv"].quantile(0.95)
    fig = px.histogram(
        clv_df[clv_df["clv"] <= cap], x="clv", nbins=50,
        title="CLV Distribution (capped at 95th percentile)",
        labels={"clv": "CLV (R$)"},
    )
    st.plotly_chart(fig, width="stretch")


# ===================================================================
# Router
# ===================================================================

if page == "Overview":
    page_overview()
elif page == "Customers":
    page_customers()
elif page == "Products":
    page_products()
elif page == "Geography":
    page_geography()
elif page == "Forecasting":
    page_forecasting()
