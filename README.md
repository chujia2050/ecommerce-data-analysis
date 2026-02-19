# E-Commerce Data Analysis

A portfolio project demonstrating Python, SQL, data analysis, and financial modeling skills using the **Olist Brazilian E-Commerce** dataset.

## Skills Demonstrated

- **SQL**: Complex queries with joins, aggregations, window functions, CTEs
- **Python**: pandas, data cleaning, ETL pipelines
- **Data Visualization**: matplotlib, seaborn, plotly, Streamlit dashboards
- **Financial Modeling**: Revenue forecasting, Customer Lifetime Value (CLV)
- **Customer Analytics**: RFM segmentation, cohort retention analysis
- **Statistical Analysis**: Correlation analysis, distribution analysis

## Project Structure

```
ecommerce-data-analysis/
├── data/                    # Raw CSVs (download from Kaggle)
├── database/
│   ├── schema.sql           # SQLite table definitions
│   └── ecommerce.db         # Generated database
├── etl/
│   └── pipeline.py          # CSV → SQLite ETL pipeline
├── analysis/
│   ├── rfm.py               # RFM customer segmentation
│   ├── cohort.py            # Cohort retention analysis
│   ├── product.py           # Product & category performance
│   └── geo.py               # Geographic revenue analysis
├── models/
│   ├── forecast.py          # Monthly revenue forecasting
│   └── clv.py               # Customer lifetime value
├── dashboard/
│   └── app.py               # Streamlit dashboard
├── notebooks/
│   └── eda.ipynb            # Exploratory data analysis
├── requirements.txt
└── README.md
```

## Setup

### 1. Download the Dataset

Download the Olist Brazilian E-Commerce dataset from Kaggle:
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Place all CSV files in the `data/` directory.

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run ETL Pipeline

```bash
python etl/pipeline.py
```

This loads all CSVs into a SQLite database at `database/ecommerce.db`.

### 4. Run Analysis Scripts

```bash
python analysis/rfm.py
python analysis/cohort.py
python analysis/product.py
python analysis/geo.py
python models/forecast.py
python models/clv.py
```

### 5. Launch Dashboard

```bash
streamlit run dashboard/app.py
```

### 6. Explore the Notebook

```bash
jupyter notebook notebooks/eda.ipynb
```

## Dashboard Pages

- **Overview**: KPI cards (revenue, orders, customers, AOV), monthly revenue trend, payment analysis
- **Customers**: RFM segmentation, cohort retention heatmap
- **Products**: Category revenue/volume rankings, AOV analysis, review scores, price-review correlation
- **Geography**: Revenue by state, delivery performance, seller concentration
- **Forecasting**: Revenue forecast chart, CLV analysis by segment

## Dataset

The Olist dataset contains ~100K orders from 2016-2018 across Brazilian e-commerce, covering:
- Orders and order items
- Payments (credit card, boleto, voucher, debit)
- Customer reviews
- Product catalog with categories
- Seller information
- Customer geolocation

## Tech Stack

- **Python 3.11+**
- **SQLite** for data storage
- **pandas** for data manipulation
- **matplotlib / seaborn / plotly** for visualization
- **scikit-learn** for forecasting model
- **Streamlit** for interactive dashboard
