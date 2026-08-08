
"""
Olist E-Commerce Analytics Dashboard
=====================================
Portfolio-ready Streamlit dashboard using the original Olist Brazilian
E-Commerce dataset.

Run:
    pip install -r requirements.txt
    streamlit run dashboard.py
"""

from pathlib import Path
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "olist.db"

CSV_TABLE_MAP = {
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_customers_dataset.csv": "customers",
    "olist_products_dataset.csv": "products",
    "product_category_name_translation.csv": "product_category_name_translation",
}

st.set_page_config(
    page_title="Olist E-Commerce Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1450px;}
    .hero {padding: 0.3rem 0 0.8rem 0;}
    .hero h1 {font-size: 2.25rem; margin-bottom: 0.15rem;}
    .hero p {color: #667085; font-size: 1rem; margin-top: 0;}
    .section-title {font-size: 1.15rem; font-weight: 700; margin: 1rem 0 0.4rem 0;}
    .insight {padding: 0.8rem 1rem; border: 1px solid #eaecf0; border-radius: 12px;
              background: #ffffff; min-height: 90px; margin-bottom: 0.5rem;}
    .muted {color:#667085; font-size:0.86rem;}
    footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)


def load_csvs_to_sqlite(conn):
    """Load the original CSVs into SQLite for SQL-based analysis."""
    for csv_file, table_name in CSV_TABLE_MAP.items():
        path = DATA_DIR / csv_file
        if not path.exists():
            raise FileNotFoundError(
                f"Missing {path.name}. Put the Olist CSV files inside {DATA_DIR}."
            )
        pd.read_csv(path).to_sql(table_name, conn, if_exists="replace", index=False)


def get_connection():
    """Create/reuse a local SQLite database built from the supplied CSVs."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    required = set(CSV_TABLE_MAP.values())
    existing = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if not required.issubset(existing):
        load_csvs_to_sqlite(conn)
    return conn


@st.cache_resource
def cached_connection():
    return get_connection()


def read_df(conn, query, params=()):
    return pd.read_sql_query(query, conn, params=params)


def get_filter_options(conn):
    dates = read_df(
        conn,
        """
        SELECT MIN(date(order_purchase_timestamp)) AS min_date,
               MAX(date(order_purchase_timestamp)) AS max_date
        FROM orders
        WHERE order_status = 'delivered'
        """,
    ).iloc[0]

    states = read_df(
        conn,
        """
        SELECT DISTINCT customer_state
        FROM customers
        ORDER BY customer_state
        """,
    )["customer_state"].tolist()

    payments = read_df(
        conn,
        """
        SELECT DISTINCT payment_type
        FROM order_payments
        ORDER BY payment_type
        """,
    )["payment_type"].tolist()

    categories = read_df(
        conn,
        """
        SELECT DISTINCT
            COALESCE(
                NULLIF(t.product_category_name_english, ''),
                REPLACE(pr.product_category_name, '_', ' ')
            ) AS category
        FROM products pr
        LEFT JOIN product_category_name_translation t
          ON pr.product_category_name = t.product_category_name
        WHERE COALESCE(t.product_category_name_english, pr.product_category_name) IS NOT NULL
        ORDER BY category
        """,
    )["category"].dropna().tolist()

    return dates["min_date"], dates["max_date"], states, payments, categories


def build_filtered_orders(conn, start_date, end_date, states, payments, categories):
    """Create a temporary order cohort from the sidebar selections."""
    conn.execute("DROP TABLE IF EXISTS temp.filtered_orders")
    conn.execute(
        """
        CREATE TEMP TABLE filtered_orders AS
        SELECT DISTINCT o.order_id
        FROM orders o
        LEFT JOIN customers c ON o.customer_id = c.customer_id
        LEFT JOIN order_payments p ON o.order_id = p.order_id
        LEFT JOIN order_items oi ON o.order_id = oi.order_id
        LEFT JOIN products pr ON oi.product_id = pr.product_id
        LEFT JOIN product_category_name_translation t
          ON pr.product_category_name = t.product_category_name
        WHERE o.order_status = 'delivered'
          AND date(o.order_purchase_timestamp) BETWEEN ? AND ?
        """,
        (str(start_date), str(end_date)),
    )

    if states:
        marks = ",".join("?" * len(states))
        conn.execute(
            f"""
            DELETE FROM temp.filtered_orders
            WHERE order_id NOT IN (
                SELECT DISTINCT o.order_id
                FROM orders o
                JOIN customers c ON o.customer_id = c.customer_id
                WHERE c.customer_state IN ({marks})
            )
            """,
            tuple(states),
        )

    if payments:
        marks = ",".join("?" * len(payments))
        conn.execute(
            f"""
            DELETE FROM temp.filtered_orders
            WHERE order_id NOT IN (
                SELECT DISTINCT order_id
                FROM order_payments
                WHERE payment_type IN ({marks})
            )
            """,
            tuple(payments),
        )

    if categories:
        marks = ",".join("?" * len(categories))
        conn.execute(
            f"""
            DELETE FROM temp.filtered_orders
            WHERE order_id NOT IN (
                SELECT DISTINCT oi.order_id
                FROM order_items oi
                JOIN products pr ON oi.product_id = pr.product_id
                LEFT JOIN product_category_name_translation t
                  ON pr.product_category_name = t.product_category_name
                WHERE COALESCE(
                    NULLIF(t.product_category_name_english, ''),
                    REPLACE(pr.product_category_name, '_', ' ')
                ) IN ({marks})
            )
            """,
            tuple(categories),
        )

    conn.commit()


def get_dashboard_data(conn):
    """Run the main KPI and visualization queries against the filtered cohort."""
    kpis = read_df(
        conn,
        """
        SELECT
            ROUND(COALESCE(SUM(p.payment_value), 0), 2) AS revenue,
            COUNT(DISTINCT f.order_id) AS orders,
            COUNT(DISTINCT c.customer_unique_id) AS customers
        FROM filtered_orders f
        JOIN orders o ON f.order_id = o.order_id
        LEFT JOIN order_payments p ON f.order_id = p.order_id
        LEFT JOIN customers c ON o.customer_id = c.customer_id
        """,
    ).iloc[0]

    revenue = float(kpis["revenue"])
    orders = int(kpis["orders"])
    customers = int(kpis["customers"])
    aov = revenue / orders if orders else 0.0

    monthly = read_df(
        conn,
        """
        SELECT strftime('%Y-%m', o.order_purchase_timestamp) AS month,
               ROUND(SUM(p.payment_value), 2) AS revenue
        FROM filtered_orders f
        JOIN orders o ON f.order_id = o.order_id
        JOIN order_payments p ON f.order_id = p.order_id
        GROUP BY month
        ORDER BY month
        """,
    )

    categories = read_df(
        conn,
        """
        SELECT
            COALESCE(
                NULLIF(t.product_category_name_english, ''),
                REPLACE(pr.product_category_name, '_', ' ')
            ) AS category,
            ROUND(SUM(oi.price), 2) AS revenue
        FROM filtered_orders f
        JOIN order_items oi ON f.order_id = oi.order_id
        JOIN products pr ON oi.product_id = pr.product_id
        LEFT JOIN product_category_name_translation t
          ON pr.product_category_name = t.product_category_name
        GROUP BY category
        ORDER BY revenue DESC
        LIMIT 10
        """,
    )

    states = read_df(
        conn,
        """
        SELECT c.customer_state AS state,
               ROUND(SUM(p.payment_value), 2) AS revenue
        FROM filtered_orders f
        JOIN orders o ON f.order_id = o.order_id
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN order_payments p ON f.order_id = p.order_id
        GROUP BY state
        ORDER BY revenue DESC
        LIMIT 10
        """,
    )

    payment_mix = read_df(
        conn,
        """
        SELECT payment_type,
               ROUND(SUM(payment_value), 2) AS revenue
        FROM filtered_orders f
        JOIN order_payments p ON f.order_id = p.order_id
        GROUP BY payment_type
        ORDER BY revenue DESC
        """,
    )

    return kpis, aov, monthly, categories, states, payment_mix


def money(value):
    if value >= 1_000_000:
        return f"R${value/1_000_000:.2f}M"
    if value >= 1_000:
        return f"R${value/1_000:.1f}K"
    return f"R${value:,.0f}"


def clean_label(value):
    return str(value).replace("_", " ").title()


def main():
    conn = cached_connection()
    min_date, max_date, states, payments, categories = get_filter_options(conn)

    st.markdown(
        """
        <div class="hero">
            <h1>Olist E-Commerce Analytics</h1>
            <p>Sales performance, customer reach and payment behavior across delivered orders.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("Dashboard filters")
        st.caption("All KPIs and charts update with the selected filters.")

        date_value = st.date_input(
            "Order purchase date",
            value=(pd.to_datetime(min_date).date(), pd.to_datetime(max_date).date()),
            min_value=pd.to_datetime(min_date).date(),
            max_value=pd.to_datetime(max_date).date(),
        )
        if isinstance(date_value, tuple) and len(date_value) == 2:
            start_date, end_date = date_value
        else:
            start_date = end_date = date_value

        state_filter = st.multiselect("Customer state", states, default=[])
        payment_filter = st.multiselect("Payment method", payments, default=[])
        category_filter = st.multiselect(
            "Product category",
            categories,
            default=[],
            format_func=clean_label,
        )

        st.divider()
        st.caption("Scope: delivered orders only")
        st.caption("Revenue = total payment value; category revenue = item price.")

    build_filtered_orders(
        conn,
        start_date,
        end_date,
        state_filter,
        payment_filter,
        category_filter,
    )
    kpis, aov, monthly, categories_df, states_df, payment_mix = get_dashboard_data(conn)

    if int(kpis["orders"]) == 0:
        st.warning("No delivered orders match the selected filters. Try widening your selection.")
        return

    total_revenue = float(kpis["revenue"])
    total_orders = int(kpis["orders"])
    customers = int(kpis["customers"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total revenue", money(total_revenue))
    c2.metric("Delivered orders", f"{total_orders:,}")
    c3.metric("Average order value", f"R${aov:,.2f}")
    c4.metric("Unique customers", f"{customers:,}")

    st.markdown('<div class="section-title">Performance overview</div>', unsafe_allow_html=True)

    monthly["month"] = pd.to_datetime(monthly["month"])
    categories_df["category"] = categories_df["category"].map(clean_label)
    states_df["state"] = states_df["state"].astype(str)
    payment_mix["payment_type"] = payment_mix["payment_type"].map(clean_label)

    col1, col2 = st.columns(2)

    with col1:
        fig = px.line(
            monthly,
            x="month",
            y="revenue",
            markers=True,
            title="Monthly revenue trend",
            labels={"month": "Month", "revenue": "Revenue"},
        )
        fig.update_traces(line_width=3)
        fig.update_layout(height=390, margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    with col2:
        fig = px.bar(
            categories_df.sort_values("revenue"),
            x="revenue",
            y="category",
            orientation="h",
            title="Top 10 categories by product revenue",
            labels={"revenue": "Revenue", "category": ""},
        )
        fig.update_layout(height=390, margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    col3, col4 = st.columns(2)

    with col3:
        fig = px.bar(
            states_df.sort_values("revenue"),
            x="revenue",
            y="state",
            orientation="h",
            title="Top 10 states by revenue",
            labels={"revenue": "Revenue", "state": "State"},
        )
        fig.update_layout(height=390, margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    with col4:
        fig = px.pie(
            payment_mix,
            names="payment_type",
            values="revenue",
            hole=0.52,
            title="Revenue mix by payment method",
        )
        fig.update_layout(height=390, margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown('<div class="section-title">Business insights</div>', unsafe_allow_html=True)

    top_category = categories_df.iloc[0]
    top_state = states_df.iloc[0]
    top_payment = payment_mix.iloc[0]
    peak_month = monthly.loc[monthly["revenue"].idxmax()]

    payment_share = float(top_payment["revenue"]) / payment_mix["revenue"].sum() * 100

    i1, i2, i3 = st.columns(3)
    i1.markdown(
        f'<div class="insight"><b>Category leader</b><br>'
        f'{top_category["category"]} leads the displayed categories with '
        f'{money(float(top_category["revenue"]))} in product revenue.</div>',
        unsafe_allow_html=True,
    )
    i2.markdown(
        f'<div class="insight"><b>Geographic leader</b><br>'
        f'{top_state["state"]} is the top state, generating '
        f'{money(float(top_state["revenue"]))} of selected revenue.</div>',
        unsafe_allow_html=True,
    )
    i3.markdown(
        f'<div class="insight"><b>Payment behavior</b><br>'
        f'{top_payment["payment_type"]} represents {payment_share:.1f}% of selected payment value.</div>',
        unsafe_allow_html=True,
    )

    i4, i5 = st.columns(2)
    i4.markdown(
        f'<div class="insight"><b>Peak month</b><br>'
        f'{peak_month["month"].strftime("%b %Y")} recorded the highest selected monthly revenue '
        f'at {money(float(peak_month["revenue"]))}.</div>',
        unsafe_allow_html=True,
    )
    i5.markdown(
        f'<div class="insight"><b>Portfolio note</b><br>'
        f'This dashboard uses SQL aggregations, Python, SQLite and Plotly with the original Olist dataset.</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="muted">Data source: Olist Brazilian E-Commerce dataset. '
        'Figures are based on delivered orders in the selected scope.</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
