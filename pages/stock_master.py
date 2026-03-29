import streamlit as st
import pandas as pd
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, JsCode
import models


def _parse_categories(cat_text, cat_id_map, cat_names):
    """Parse comma-separated category text. Returns (cat_ids, error_msg or None)."""
    cat_text = str(cat_text).strip()
    if not cat_text:
        return [], None
    cat_ids = []
    bad_cats = []
    for c in cat_text.split(","):
        c = c.strip()
        if c in cat_id_map:
            cat_ids.append(cat_id_map[c])
        elif c:
            bad_cats.append(c)
    if bad_cats:
        return [], (f"Unknown categories: {', '.join(bad_cats)}. "
                    f"Available: {', '.join(cat_names)}")
    return cat_ids, None


def _build_multiselect_editor(cat_names):
    """Build a JsCode custom cell editor with checkboxes rendered as a body-level popup."""
    options_js = str(cat_names)
    return JsCode(f"""
    class MultiSelectEditor {{
        init(params) {{
            this.params = params;
            this.selectedValues = params.value
                ? params.value.split(',').map(s => s.trim()).filter(s => s)
                : [];
            this.options = {options_js};

            this.eGui = document.createElement('div');
            this.eGui.style.cssText = 'background:#fff; padding:12px 14px; min-width:200px; '
                + 'max-height:280px; overflow-y:auto; font-family:sans-serif;';

            const title = document.createElement('div');
            title.style.cssText = 'font-weight:600; font-size:13px; color:#333; margin-bottom:8px; '
                + 'padding-bottom:6px; border-bottom:1px solid #eee;';
            title.textContent = 'Select Categories';
            this.eGui.appendChild(title);

            this.options.forEach(opt => {{
                const label = document.createElement('label');
                label.style.cssText = 'display:flex; align-items:center; padding:5px 4px; '
                    + 'cursor:pointer; font-size:14px; color:#222; border-radius:3px;';
                label.onmouseenter = () => label.style.background = '#f0f0f0';
                label.onmouseleave = () => label.style.background = 'transparent';

                const cb = document.createElement('input');
                cb.type = 'checkbox';
                cb.value = opt;
                cb.checked = this.selectedValues.includes(opt);
                cb.style.cssText = 'margin-right:10px; width:16px; height:16px; cursor:pointer;';
                cb.addEventListener('change', (e) => {{
                    e.stopPropagation();
                    if (cb.checked) {{
                        if (!this.selectedValues.includes(opt)) this.selectedValues.push(opt);
                    }} else {{
                        this.selectedValues = this.selectedValues.filter(v => v !== opt);
                    }}
                }});
                label.appendChild(cb);
                label.appendChild(document.createTextNode(opt));
                this.eGui.appendChild(label);
            }});

            // Done button to close editor
            const btnWrap = document.createElement('div');
            btnWrap.style.cssText = 'margin-top:10px; padding-top:8px; border-top:1px solid #eee; text-align:right;';
            const btn = document.createElement('button');
            btn.textContent = 'Done';
            btn.style.cssText = 'background:#4CAF50; color:#fff; border:none; padding:6px 18px; '
                + 'border-radius:4px; cursor:pointer; font-size:13px; font-weight:500;';
            btn.onmouseenter = () => btn.style.background = '#45a049';
            btn.onmouseleave = () => btn.style.background = '#4CAF50';
            btn.addEventListener('click', (e) => {{
                e.stopPropagation();
                this.params.stopEditing();
            }});
            btnWrap.appendChild(btn);
            this.eGui.appendChild(btnWrap);
        }}
        getGui() {{ return this.eGui; }}
        getValue() {{ return this.selectedValues.join(', '); }}
        isPopup() {{ return true; }}
    }}
    """)


def render():
    st.header("Stock Master")

    # CSS fix: readable selected rows in dark theme + popup editors not clipped
    st.markdown("""
    <style>
    .ag-theme-streamlit .ag-row-selected { background-color: #1a3a5c !important; }
    .ag-theme-streamlit .ag-row-selected .ag-cell { color: #fff !important; }
    .ag-popup { overflow: visible !important; }
    .ag-popup-editor { overflow: visible !important; box-shadow: 0 4px 16px rgba(0,0,0,0.2); border-radius: 6px; }
    [class*="stAgGrid"], iframe[title="streamlit_aggrid.agGrid"] { width: 95% !important; }
    h2 { margin-bottom: -1rem !important; padding-bottom: 0 !important; }
    </style>
    """, unsafe_allow_html=True)

    categories = models.get_all_categories()
    cat_names = [c["name"] for c in categories]
    cat_id_map = {c["name"]: c["id"] for c in categories}

    stocks = models.get_all_stocks()

    # --- Session state ---
    if "sm_adding_row" not in st.session_state:
        st.session_state.sm_adding_row = False

    # --- Top row: stock count (left) + add button (right) ---
    adding = st.session_state.sm_adding_row
    top_left, top_mid, top_right = st.columns([2, 6, 2])
    top_left.caption(f"Showing {len(stocks)} stocks")
    if not adding:
        if top_right.button("➕ Add New Row", key="sm_add_row_btn"):
            st.session_state.sm_adding_row = True
            st.rerun()
            return

    # --- Build DataFrame ---
    if stocks:
        df = pd.DataFrame(stocks)
        df.columns = ["Code", "Company Name", "Type", "Categories"]
        df["Categories"] = df["Categories"].fillna("")
    else:
        df = pd.DataFrame(columns=["Code", "Company Name", "Type", "Categories"])

    adding = st.session_state.sm_adding_row
    if adding:
        new_row = pd.DataFrame([{
            "Code": "", "Company Name": "",
            "Type": "LC", "Categories": ""
        }])
        df = pd.concat([new_row, df], ignore_index=True)

    # --- Grid ---
    if len(df) > 0:
        gb = GridOptionsBuilder.from_dataframe(df)
        gb.configure_default_column(sortable=True, resizable=True)

        multi_editor = _build_multiselect_editor(cat_names)

        if adding:
            gb.configure_column("Code", filter="agTextColumnFilter", width=120, editable=True)
            gb.configure_column("Company Name", filter="agTextColumnFilter", width=300, editable=True)
            gb.configure_column("Type", filter="agTextColumnFilter", width=80, editable=True,
                                cellEditor="agSelectCellEditor",
                                cellEditorParams={"values": ["LC", "MC", "SC", "ETF"]})
            gb.configure_column("Categories", filter="agTextColumnFilter", width=200, editable=True,
                                cellEditor=multi_editor, cellEditorPopup=True)
            update_mode = GridUpdateMode.MODEL_CHANGED | GridUpdateMode.VALUE_CHANGED
            gb.configure_grid_options(getRowStyle=JsCode(
                "function(params) { if (params.rowIndex === 0) return {backgroundColor: '#e6f3ff'}; }"
            ))
        else:
            gb.configure_column("Code", filter="agTextColumnFilter", width=120, editable=False)
            gb.configure_column("Company Name", filter="agTextColumnFilter", width=300, editable=True)
            gb.configure_column("Type", filter="agTextColumnFilter", width=80, editable=True,
                                cellEditor="agSelectCellEditor",
                                cellEditorParams={"values": ["LC", "MC", "SC", "ETF"]})
            gb.configure_column("Categories", filter="agTextColumnFilter", width=200, editable=True,
                                cellEditor=multi_editor, cellEditorPopup=True)
            update_mode = GridUpdateMode.SELECTION_CHANGED | GridUpdateMode.VALUE_CHANGED

        gb.configure_selection(selection_mode="single", use_checkbox=False)
        grid_options = gb.build()

        grid_response = AgGrid(
            df,
            gridOptions=grid_options,
            update_mode=update_mode,
            fit_columns_on_grid_load=True,
            allow_unsafe_jscode=True,
            theme="streamlit",
            height=700,
            key="sm_grid_adding" if adding else "sm_grid",
        )

        # ===================== ADD MODE =====================
        if adding:
            col_save, col_cancel, _ = st.columns([1, 1, 4])
            save_new = col_save.button("💾 Save New Stock", key="sm_save_new")
            cancel_new = col_cancel.button("Cancel", key="sm_cancel_new")

            if cancel_new:
                st.session_state.sm_adding_row = False
                st.rerun()

            if save_new:
                edited_df = grid_response["data"]
                new = edited_df.iloc[0]
                code = str(new["Code"]).strip()
                company_name = str(new["Company Name"]).strip()
                stock_type = str(new["Type"]).strip()

                if not code or not company_name:
                    st.error("Code and Company Name are required.")
                elif stock_type not in ("LC", "MC", "SC", "ETF"):
                    st.error("Type must be one of: LC, MC, SC, ETF.")
                elif models.get_stock(code):
                    st.error(f"Stock '{code}' already exists.")
                else:
                    cat_ids, error = _parse_categories(str(new["Categories"]), cat_id_map, cat_names)
                    if error:
                        st.error(error)
                    else:
                        try:
                            models.add_stock(code, company_name, stock_type, cat_ids)
                            st.success(f"Stock '{code}' added.")
                            st.session_state.sm_adding_row = False
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")

        # ===================== EDIT / DELETE MODE =====================
        if not adding:
            selected = grid_response.selected_rows
            if selected is not None and len(selected) > 0:
                sel_code = str(selected.iloc[0]["Code"]).strip()
                stock = models.get_stock(sel_code)
                if stock:
                    edited_df = grid_response["data"]
                    edited_row = edited_df[edited_df["Code"] == sel_code]

                    col_save, col_del, _ = st.columns([1, 1, 4])
                    save_clicked = col_save.button("💾 Save Changes", key="sm_save_edit")
                    del_clicked = col_del.button("🗑️ Delete Stock", key="sm_delete",
                                                  type="secondary")

                    if save_clicked and len(edited_row) > 0:
                        row = edited_row.iloc[0]
                        new_name = str(row["Company Name"]).strip()
                        new_type = str(row["Type"]).strip()
                        cat_text = str(row["Categories"]).strip()

                        if not new_name:
                            st.error("Company Name cannot be empty.")
                        elif new_type not in ("LC", "MC", "SC", "ETF"):
                            st.error("Type must be one of: LC, MC, SC, ETF.")
                        else:
                            cat_ids, error = _parse_categories(cat_text, cat_id_map, cat_names)
                            if error:
                                st.error(error)
                            else:
                                models.update_stock(sel_code, new_name, new_type, cat_ids)
                                st.success(f"Stock '{sel_code}' updated.")
                                st.rerun()

                    if del_clicked:
                        trade_count = models.stock_trade_count(sel_code)
                        if trade_count > 0:
                            st.error(f"Cannot delete: {trade_count} trades reference this stock.")
                        else:
                            models.delete_stock(sel_code)
                            st.success(f"Stock '{sel_code}' deleted.")
                            st.rerun()
    else:
        st.info("No stocks found.")
