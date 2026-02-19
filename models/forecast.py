"""
Monthly Revenue Forecasting.

Uses linear regression with seasonal features to forecast future revenue.

Usage:
    python models/forecast.py
"""

import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import PolynomialFeatures
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "ecommerce.db"


def get_monthly_revenue(conn: sqlite3.Connection) -> pd.DataFrame:
    """Aggregate monthly revenue from SQL."""
    query = """
    SELECT
        strftime('%Y-%m', o.order_purchase_timestamp) AS month,
        ROUND(SUM(p.payment_value), 2) AS revenue,
        COUNT(DISTINCT o.order_id) AS order_count,
        COUNT(DISTINCT o.customer_id) AS customer_count
    FROM orders o
    JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_purchase_timestamp IS NOT NULL
    GROUP BY month
    HAVING order_count >= 10
    ORDER BY month
    """
    df = pd.read_sql_query(query, conn)
    df["month"] = pd.to_datetime(df["month"])
    return df


def prepare_features(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Create features for regression: trend + seasonal components."""
    n = len(df)
    t = np.arange(n).reshape(-1, 1)

    # Month-of-year for seasonality (sin/cos encoding)
    months = df["month"].dt.month.values
    sin_month = np.sin(2 * np.pi * months / 12).reshape(-1, 1)
    cos_month = np.cos(2 * np.pi * months / 12).reshape(-1, 1)

    X = np.hstack([t, sin_month, cos_month])
    y = df["revenue"].values

    return X, y


def train_forecast_model(df: pd.DataFrame) -> tuple[LinearRegression, np.ndarray]:
    """Train the forecasting model and return (model, feature_matrix)."""
    X, y = prepare_features(df)
    model = LinearRegression()
    model.fit(X, y)
    return model, X


def forecast_future(
    model: LinearRegression,
    df: pd.DataFrame,
    periods: int = 6,
) -> pd.DataFrame:
    """Generate future predictions."""
    n = len(df)
    last_month = df["month"].iloc[-1]

    future_months = pd.date_range(start=last_month + pd.DateOffset(months=1), periods=periods, freq="MS")
    t_future = np.arange(n, n + periods).reshape(-1, 1)
    sin_future = np.sin(2 * np.pi * future_months.month.to_numpy() / 12).reshape(-1, 1)
    cos_future = np.cos(2 * np.pi * future_months.month.to_numpy() / 12).reshape(-1, 1)

    X_future = np.hstack([t_future, sin_future, cos_future])
    predictions = model.predict(X_future)

    # Ensure non-negative
    predictions = np.maximum(predictions, 0)

    return pd.DataFrame({
        "month": future_months,
        "predicted_revenue": predictions.round(2),
    })


def run_forecast(forecast_periods: int = 6) -> tuple[pd.DataFrame, pd.DataFrame, LinearRegression]:
    """Run full forecast and return (historical, predictions, model)."""
    conn = sqlite3.connect(DB_PATH)
    try:
        monthly = get_monthly_revenue(conn)
    finally:
        conn.close()

    model, X = train_forecast_model(monthly)

    # In-sample predictions
    monthly["predicted"] = model.predict(X).round(2)

    # R-squared
    ss_res = np.sum((monthly["revenue"] - monthly["predicted"]) ** 2)
    ss_tot = np.sum((monthly["revenue"] - monthly["revenue"].mean()) ** 2)
    r_squared = 1 - (ss_res / ss_tot)
    print(f"Model R-squared: {r_squared:.3f}")

    # Future forecast
    future = forecast_future(model, monthly, periods=forecast_periods)

    return monthly, future, model


def plot_forecast(
    historical: pd.DataFrame,
    future: pd.DataFrame,
) -> plt.Figure:
    """Plot historical vs predicted revenue with forecast."""
    fig, ax = plt.subplots(figsize=(14, 6))

    # Historical
    ax.plot(historical["month"], historical["revenue"], "o-", color="steelblue", label="Actual Revenue", markersize=4)
    ax.plot(historical["month"], historical["predicted"], "--", color="coral", label="Model Fit", alpha=0.8)

    # Forecast
    ax.plot(future["month"], future["predicted_revenue"], "s--", color="seagreen", label="Forecast", markersize=6)

    # Shade forecast region
    ax.axvspan(future["month"].iloc[0], future["month"].iloc[-1], alpha=0.1, color="seagreen")

    ax.set_title("Monthly Revenue: Historical & Forecast")
    ax.set_xlabel("Month")
    ax.set_ylabel("Revenue (R$)")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    return fig


if __name__ == "__main__":
    historical, future, model = run_forecast()

    print(f"\nHistorical monthly revenue (last 6 months):")
    print(historical[["month", "revenue", "predicted"]].tail(6).to_string(index=False))
    print(f"\nForecast (next 6 months):")
    print(future.to_string(index=False))

    fig = plot_forecast(historical, future)
    plt.show()
