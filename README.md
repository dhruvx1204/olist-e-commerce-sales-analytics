# Olist E-Commerce Analytics Dashboard

A recruiter-ready Data Analyst portfolio project using the **original Olist Brazilian E-Commerce dataset**.

## What this project demonstrates

- **SQL:** joins, CTEs, aggregations, `COUNT(DISTINCT ...)`, ranking and window functions
- **Python:** pandas, SQLite integration and reusable data-processing logic
- **Visualization:** Plotly interactive charts
- **Dashboarding:** Streamlit layout, KPI cards, filters and business insights
- **Business thinking:** revenue, orders, AOV, customers, category performance, geography and payment behavior
- Dataset: This project uses the public Olist Brazilian E-Commerce dataset. The raw CSV files are not included in this repository due to repository size. Download the dataset and place the CSV files inside the data/ directory before running the dashboard.(dataset link: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)

## Dashboard

The dashboard includes:

1. **KPI cards**
   - Total revenue
   - Delivered orders
   - Average order value
   - Unique customers
2. **Interactive filters**
   - Purchase date range
   - Customer state
   - Payment method
   - Product category
3. **Charts**
   - Monthly revenue trend
   - Top 10 categories by product revenue
   - Top 10 states by revenue
   - Revenue mix by payment method
4. **Business insights**
   - Category leader
   - Geographic leader
   - Payment-method concentration
   - Peak revenue month

### Scope and metric definitions

The dashboard defaults to **delivered orders only**.

- **Total revenue:** sum of `payment_value` from delivered orders
- **Average order value:** total revenue / delivered orders
- **Unique customers:** distinct `customer_unique_id`
- **Category revenue:** sum of item `price`; payment value is not allocated across individual products

This distinction is intentional and is documented in the SQL.

## Verified results on the supplied original dataset

| Metric | Result |
|---|---:|
| Total revenue | R$15,422,461.77 |
| Delivered orders | 96,478 |
| Unique customers | 93,358 |
| Average order value | R$159.85 |
| Top category by product revenue | Health Beauty |
| Top category revenue | R$1,233,131.72 |
| Top state by revenue | SP |
| Top state revenue | R$5,770,266.19 |
| Largest payment method | Credit Card |
| Largest payment share | 78.5% |
| Peak revenue month | 2017-11 |
| Peak monthly revenue | R$1,153,528.05 |

## How to run

From this folder:

```bash
.venv\Scripts\activate
```

Activate the environment:

**Windows**
```bash
.venv\Scripts\activate
```

**macOS/Linux**
```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the dashboard:

```bash
streamlit run dashboard.py
```

The browser will open the local dashboard automatically.

## Files

- `dashboard.py` — interactive Streamlit dashboard
- `queries.sql` — portfolio SQL queries
- `requirements.txt` — Python dependencies
- `data/` — original Olist CSV files used by the project
- `sales_dashboard_preview.png` — portfolio preview generated from the original data

## Portfolio talking points

A strong interview explanation is:

> "I built an e-commerce sales dashboard using the original Olist dataset. I loaded the raw CSVs into SQLite, used SQL joins, CTEs and window functions for the analytical layer, then used Python and Plotly/Streamlit to turn the results into an interactive dashboard. I focused on revenue, order volume, AOV, customer reach, category performance, geographic concentration and payment behavior."

## Data source

Olist Brazilian E-Commerce public dataset.
