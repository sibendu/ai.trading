import streamlit as st
import models


def render():
    st.header("Codes Management")
    st.caption("Manage list-of-values used across the application")

    _render_section("Categories", models.get_all_categories, models.add_category,
                    models.delete_category, models.category_usage_count, "stocks")
    _render_section("Portfolio Names", models.get_all_portfolio_names, models.add_portfolio_name,
                    models.delete_portfolio_name, models.portfolio_name_usage_count, "trades")
    _render_section("Strategies", models.get_all_strategies, models.add_strategy,
                    models.delete_strategy, models.strategy_usage_count, "trades")


def _render_section(title, get_fn, add_fn, delete_fn, usage_fn, usage_label):
    with st.expander(f"**{title}**", expanded=True):
        items = get_fn()

        if items:
            cols = st.columns([4, 2, 1])
            cols[0].markdown("**Name**")
            cols[1].markdown("**Used by**")
            cols[2].markdown("**Action**")

            for item in items:
                usage = usage_fn(item["id"])
                cols = st.columns([4, 2, 1])
                cols[0].write(item["name"])
                cols[1].write(f"{usage} {usage_label}")
                if usage > 0:
                    cols[2].button("🗑️", key=f"del_{title}_{item['id']}", disabled=True,
                                   help=f"Cannot delete: used by {usage} {usage_label}")
                else:
                    if cols[2].button("🗑️", key=f"del_{title}_{item['id']}"):
                        delete_fn(item["id"])
                        st.rerun()
        else:
            st.info(f"No {title.lower()} defined yet.")

        # Add new
        with st.form(key=f"add_{title}_form", clear_on_submit=True):
            col1, col2 = st.columns([4, 1])
            new_name = col1.text_input(f"New {title[:-1] if title.endswith('s') else title}",
                                       label_visibility="collapsed",
                                       placeholder=f"Enter new {title.lower()[:-1]}...")
            submitted = col2.form_submit_button("Add")
            if submitted and new_name.strip():
                existing = [i["name"].upper() for i in items]
                if new_name.strip().upper() in existing:
                    st.error(f"'{new_name.strip()}' already exists.")
                else:
                    try:
                        add_fn(new_name)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
