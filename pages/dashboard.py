"""
Dashboard page for portfolio overview.

Displays open positions with stock details, including type and categories.
Provides export to CSV functionality and interactive grid for analysis.

Author: Trading Application
Date: 2026
"""

import pandas as pd
import streamlit as st
from st_aggrid import AgGrid, GridOptionsBuilder

import portfolio


def render():
    """
    Render the Portfolio dashboard page.
    
    Displays a table of open positions with:
    - Stock Code and Company Name
    - Stock Type (LC, MC, SC, ETF)
    - Categories (comma-separated)
    - Quantity, Average Cost, Total Investment
    - Buy/Sell transaction counts
    
    Features:
    - Sortable, filterable, resizable columns
    - CSV export functionality
    - Summary statistics
    """
    st.header("Portfolio")

    # Keep table width aligned with other large grids in the app.
    st.markdown("""
    <style>
    [class*="stAgGrid"], iframe[title="streamlit_aggrid.agGrid"] { width: 95% !important; }
    h2 { margin-bottom: -0.5rem !important; padding-bottom: 0 !important; }
    </style>
    """, unsafe_allow_html=True)

    # Get portfolio positions with enriched data (type, categories)
    positions = portfolio.get_portfolio_positions()
    if not positions:
        st.info("No open holdings yet. Add BUY trades to build your portfolio.")
        return

    # Prepare data for display
    data = []
    for p in positions:
        qty = float(p.get("net_qty") or 0)
        avg_cost = float(p.get("avg_cost_price") or 0)
        total_buy_cost = float(p.get("total_buy_cost") or 0)
        data.append({
            "Stock Code": p.get("code", ""),
            "Company": p.get("company_name", ""),
            "Type": p.get("stock_type", "-"),
            "Category": p.get("categories", "-"),
            "Quantity": qty,
            "Average Cost": round(avg_cost, 2),
            "Total Investment": round(total_buy_cost, 2),
            "Buy Txns": p.get("buy_count", 0),
            "Sell Txns": p.get("sell_count", 0),
        })

    df = pd.DataFrame(data)
    csv_data = df.to_csv(index=False).encode("utf-8-sig")

    # Summary statistics
    top_left, top_center, top_right = st.columns([2, 2, 1])
    top_left.metric("Open Holdings", len(df))
    total_invested = float(df["Total Investment"].sum())
    top_center.metric("Total Invested", f"₹{total_invested:,.2f}")
    top_right.download_button(
        label="⬇ Export CSV",
        data=csv_data,
        file_name="portfolio_holdings.csv",
        mime="text/csv",
        key="portfolio_export_csv",
        use_container_width=True,
    )

    # Configure grid
    gb = GridOptionsBuilder.from_dataframe(df)
    gb.configure_default_column(sortable=True, resizable=True, filter=True)
    
    # Column configurations
    gb.configure_column("Stock Code", width=110)
    gb.configure_column("Company", width=240)
    gb.configure_column("Type", width=80)
    gb.configure_column("Category", width=180)
    gb.configure_column("Quantity", type=["numericColumn"], width=110)
    gb.configure_column("Average Cost", type=["numericColumn"], width=130)
    gb.configure_column("Total Investment", type=["numericColumn"], width=150)
    gb.configure_column("Buy Txns", type=["numericColumn"], width=90)
    gb.configure_column("Sell Txns", type=["numericColumn"], width=95)

    grid_options = gb.build()

    AgGrid(
        df,
        gridOptions=grid_options,
        fit_columns_on_grid_load=True,
        theme="streamlit",
        height=700,
        key="portfolio_grid",
    )
    
    # Portfolio summary section
    st.subheader("Portfolio Statistics")
    
    col1, col2 = st.columns(2)
    
    # Type statistics
    with col1:
        st.write("**By Stock Type:**")
        type_stats = portfolio.get_type_stats()
        if type_stats:
            type_data = []
            for stat in type_stats:
                type_data.append({
                    "Type": stat["stock_type"],
                    "Count": stat["count"],
                    "Total Invested": f"₹{stat['total_invested']:,.2f}",
                    "Avg Cost": f"₹{stat['avg_cost']:.2f}",
                })
            type_df = pd.DataFrame(type_data)
            st.dataframe(type_df, use_container_width=True, hide_index=True)
    
    # Category statistics
    with col2:
        st.write("**By Category:**")
        cat_stats = portfolio.get_category_stats()
        if cat_stats:
            cat_data = []
            for stat in cat_stats:
                cat_data.append({
                    "Category": stat["category"],
                    "Count": stat["count"],
                    "Total Invested": f"₹{stat['total_invested']:,.2f}",
                    "Avg Cost": f"₹{stat['avg_cost']:.2f}",
                })
            cat_df = pd.DataFrame(cat_data)
            st.dataframe(cat_df, use_container_width=True, hide_index=True)
