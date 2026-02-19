# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# ETL: load CSVs into SQLite (must run first, requires CSVs in data/)
python etl/pipeline.py

# Run individual analysis/model scripts (each produces matplotlib plots)
python analysis/rfm.py
python analysis/cohort.py
python analysis/product.py
python analysis/geo.py
python models/forecast.py
python models/clv.py

# Launch Streamlit dashboard
streamlit run dashboard/app.py

# EDA notebook
jupyter notebook notebooks/eda.ipynb
```

## Architecture

This is a data analysis portfolio project using the Olist Brazilian E-Commerce dataset (~100K orders, 8 CSV files). Data flows through three layers:

**ETL** (`etl/pipeline.py`) → reads CSVs from `data/`, cleans, loads into **SQLite** (`database/ecommerce.db`) → consumed by **analysis/model modules** → rendered in **Streamlit dashboard**.

### Module Pattern

Every module in `analysis/` and `models/` follows the same structure:
- Defines `PROJECT_ROOT` and `DB_PATH` independently (no shared config)
- Opens its own `sqlite3.connect(DB_PATH)` connection
- Heavy lifting done in SQL (CTEs, julianday, strftime), pandas for transforms
- Exposes a `run_*()` entry point returning DataFrame(s)
- Has `plot_*()` functions for matplotlib and a `__main__` block for standalone use

The dashboard (`dashboard/app.py`) imports `run_*()` functions lazily inside page functions and renders with Plotly. It uses `@st.cache_data` / `@st.cache_resource` for performance.

### Key Dependencies Between Modules

- All `analysis/` modules are independent of each other
- All `models/` modules are independent of each other
- `models/clv.py` computes retention via its own SQL (`compute_retention_rate_sql`) rather than importing from `analysis/cohort.py`
- Only `dashboard/app.py` imports from both `analysis/` and `models/`
- The dashboard adds `PROJECT_ROOT` to `sys.path` to enable these imports

### Database

SQLite with 8 tables matching the Olist CSVs. Schema in `database/schema.sql`. Date columns stored as ISO strings (not native datetime). Uses `julianday()` for date arithmetic and `strftime('%Y-%m', ...)` for monthly grouping in SQL queries.

## Streamlit Notes

- Use `width="stretch"` instead of deprecated `use_container_width=True`
- Dashboard caches expensive computations with `@st.cache_data(ttl=...)` — always cache analysis/model calls that hit the DB
- The dashboard holds a persistent cached DB connection via `@st.cache_resource` (`check_same_thread=False`)
