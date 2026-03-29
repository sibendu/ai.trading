import streamlit as st
import pandas as pd
import json
from datetime import date, datetime
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, JsCode
import models


def _build_autocomplete_editor(values):
    """Build a JsCode cell editor with a text input that filters a dropdown list."""
    values_js = json.dumps(values)
    return JsCode(f"""
    class AutocompleteEditor {{
        init(params) {{
            this.params = params;
            this.allValues = {values_js};
            this.value = params.value || '';

            this.eGui = document.createElement('div');
            this.eGui.style.cssText = 'background:#fff; color:#222; padding:8px; min-width:220px; '
                + 'max-height:300px; font-family:sans-serif; display:flex; flex-direction:column;';

            // Search input
            this.input = document.createElement('input');
            this.input.type = 'text';
            this.input.value = this.value;
            this.input.placeholder = 'Type to search...';
            this.input.style.cssText = 'width:100%; padding:6px 8px; border:1px solid #ccc; '
                + 'border-radius:4px; font-size:14px; margin-bottom:6px; box-sizing:border-box; '
                + 'outline:none; color:#222; background:#fff;';
            this.input.addEventListener('input', () => this._filterList());
            this.input.addEventListener('keydown', (e) => {{
                if (e.key === 'Enter') {{
                    e.stopPropagation();
                    const items = this.listEl.querySelectorAll('div[data-val]');
                    if (items.length === 1) {{
                        this.value = items[0].dataset.val;
                        this.params.stopEditing();
                    }}
                }}
            }});
            this.eGui.appendChild(this.input);

            // List container
            this.listEl = document.createElement('div');
            this.listEl.style.cssText = 'overflow-y:auto; max-height:220px;';
            this.eGui.appendChild(this.listEl);

            this._renderList(this.allValues);
        }}
        _filterList() {{
            const q = this.input.value.toLowerCase();
            const filtered = this.allValues.filter(v => v.toLowerCase().includes(q));
            this._renderList(filtered);
        }}
        _renderList(values) {{
            this.listEl.innerHTML = '';
            values.forEach(val => {{
                const item = document.createElement('div');
                item.dataset.val = val;
                item.textContent = val;
                item.style.cssText = 'padding:5px 8px; cursor:pointer; font-size:13px; '
                    + 'border-radius:3px; color:#222;';
                item.onmouseenter = () => item.style.background = '#e8f0fe';
                item.onmouseleave = () => item.style.background = 'transparent';
                item.addEventListener('click', (e) => {{
                    e.stopPropagation();
                    this.value = val;
                    this.params.stopEditing();
                }});
                this.listEl.appendChild(item);
            }});
        }}
        getGui() {{ return this.eGui; }}
        getValue() {{ return this.value; }}
        isPopup() {{ return true; }}
        afterGuiAttached() {{ this.input.focus(); }}
    }}
    """)


def _build_code_changed_handler(stock_lookup):
    """Build a JsCode onCellValueChanged handler that populates Company and Type from Code."""
    lookup_js = json.dumps(stock_lookup)
    return JsCode(f"""
    function(params) {{
        if (params.column.colId === 'Code') {{
            var lookup = {lookup_js};
            var info = lookup[params.newValue];
            if (info) {{
                params.node.setDataValue('Company', info.company_name);
                params.node.setDataValue('Type', info.type);
            }}
        }}
    }}
    """)


def render():
    st.header("Trades")

    # CSS fix: readable selected/focused cells in dark theme + reduce header spacing
    st.markdown("""
    <style>
        .ag-theme-streamlit .ag-row-selected { background-color: #2a4a6b !important; color: #ffffff !important; }
        .ag-theme-streamlit .ag-row-selected .ag-cell { color: #ffffff !important; }
        .ag-row-hover {background-color: #1e3a52 !important}
        .ag-row-selected.ag-row-hover { background-color: #2e5480 !important; }
        h2 { margin-bottom: -1rem !important; padding-bottom: 0 !important; }
        [class*="stAgGrid"], iframe[title="streamlit_aggrid.agGrid"] { width: 95% !important; }
    </style>
    """, unsafe_allow_html=True)

    portfolio_names = models.get_all_portfolio_names()
    strategies = models.get_all_strategies()
    pn_map = {p["name"]: p["id"] for p in portfolio_names}
    pn_id_map = {p["id"]: p["name"] for p in portfolio_names}
    s_map = {s["name"]: s["id"] for s in strategies}
    s_id_map = {s["id"]: s["name"] for s in strategies}

    stocks = models.get_all_stocks()
    stock_codes = [s["code"] for s in stocks]
    stock_map = {s["code"]: s for s in stocks}
    pn_names = list(pn_map.keys())
    s_names = list(s_map.keys())

    # --- Session state for inline add ---
    if "tr_adding_row" not in st.session_state:
        st.session_state.tr_adding_row = False
    adding = st.session_state.tr_adding_row

    # --- Date Filters + Add button (compact single line) ---
    col_label, col_from, col_to, col_spacer, col_btn = st.columns([1, 1.5, 1.5, 3, 1.5])
    col_label.markdown("**Date Filter**")
    date_from = col_from.date_input("From", value=None, label_visibility="collapsed")
    date_to = col_to.date_input("To", value=None, label_visibility="collapsed")
    if not adding:
        if col_btn.button("➕ Add New Row", key="tr_add_row_btn"):
            st.session_state.tr_adding_row = True
            st.rerun()
            return

    d_from = date_from.isoformat() if date_from else None
    d_to = date_to.isoformat() if date_to else None

    trades = models.get_all_trades(date_from=d_from, date_to=d_to)

    # --- Build DataFrame ---
    if trades:
        display_cols = ["id", "transaction_type", "date", "code", "company_name",
                        "stock_type", "portfolio_name", "strategy",
                        "quantity", "price", "target", "initial_stop_loss", "stop_loss"]
        df = pd.DataFrame(trades)[display_cols]
        df.columns = ["ID", "Txn", "Date", "Code", "Company",
                       "Type", "Portfolio", "Strategy",
                       "Qty", "Price", "Target", "Init SL", "Stop Loss"]
    else:
        df = pd.DataFrame(columns=["ID", "Txn", "Date", "Code", "Company",
                                    "Type", "Portfolio", "Strategy",
                                    "Qty", "Price", "Target", "Init SL", "Stop Loss"])

    adding = st.session_state.tr_adding_row
    if adding:
        new_row = pd.DataFrame([{
            "ID": "", "Txn": "BUY", "Date": date.today().isoformat(),
            "Code": stock_codes[0] if stock_codes else "",
            "Company": stock_map[stock_codes[0]]["company_name"] if stock_codes else "",
            "Type": "", "Portfolio": "", "Strategy": "",
            "Qty": 0, "Price": 0.0, "Target": 0.0, "Init SL": 0.0, "Stop Loss": 0.0
        }])
        df = pd.concat([new_row, df], ignore_index=True)

    # --- Grid ---
    if len(df) > 0:
        gb = GridOptionsBuilder.from_dataframe(df)
        gb.configure_default_column(sortable=True, resizable=True)

        # Custom editors
        code_editor = _build_autocomplete_editor(stock_codes)
        stock_lookup = {s["code"]: {"company_name": s["company_name"], "type": s.get("type", "")}
                        for s in stocks}
        code_changed = _build_code_changed_handler(stock_lookup)

        txn_style = JsCode("""
            function(params) {
                if (params.value === 'BUY') return {color: 'green', fontWeight: 'bold'};
                if (params.value === 'SELL') return {color: 'red', fontWeight: 'bold'};
                return {};
            }
        """)

        # Common column config (shared between add and edit modes)
        gb.configure_column("ID", filter=False, width=60, editable=False)
        gb.configure_column("Txn", filter="agTextColumnFilter", width=80, editable=True,
                            cellEditor="agSelectCellEditor",
                            cellEditorParams={"values": ["BUY", "SELL"]},
                            cellStyle=txn_style)
        gb.configure_column("Date", filter=False, width=110, editable=True)
        gb.configure_column("Code", filter="agTextColumnFilter", width=120, editable=True,
                            cellEditor=code_editor, cellEditorPopup=True)
        gb.configure_column("Company", filter="agTextColumnFilter", width=200, editable=False)
        gb.configure_column("Type", filter="agTextColumnFilter", width=80, editable=False)
        gb.configure_column("Portfolio", filter="agTextColumnFilter", width=130, editable=True,
                            cellEditor="agSelectCellEditor",
                            cellEditorParams={"values": [""] + pn_names})
        gb.configure_column("Strategy", filter="agTextColumnFilter", width=130, editable=True,
                            cellEditor="agSelectCellEditor",
                            cellEditorParams={"values": [""] + s_names})
        gb.configure_column("Qty", filter="agNumberColumnFilter", width=80, editable=True)
        gb.configure_column("Price", filter="agNumberColumnFilter", width=100, editable=True)
        gb.configure_column("Target", filter="agNumberColumnFilter", width=100, editable=True)
        gb.configure_column("Init SL", filter="agNumberColumnFilter", width=100, editable=True)
        gb.configure_column("Stop Loss", filter="agNumberColumnFilter", width=100, editable=True)

        if adding:
            update_mode = GridUpdateMode.MODEL_CHANGED | GridUpdateMode.VALUE_CHANGED
            gb.configure_grid_options(
                getRowStyle=JsCode(
                    "function(params) { if (params.rowIndex === 0) return {backgroundColor: '#B3BFFF'}; }"
                ),
                onCellValueChanged=code_changed,
            )
        else:
            update_mode = GridUpdateMode.SELECTION_CHANGED | GridUpdateMode.VALUE_CHANGED
            gb.configure_grid_options(onCellValueChanged=code_changed)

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
            key="tr_grid_adding" if adding else "tr_grid",
        )

        # ===================== ADD MODE =====================
        if adding:
            col_save, col_cancel, _ = st.columns([1, 1, 4])
            save_new = col_save.button("💾 Save New Trade", key="tr_save_new")
            cancel_new = col_cancel.button("Cancel", key="tr_cancel_new")

            if cancel_new:
                st.session_state.tr_adding_row = False
                st.rerun()

            if save_new:
                edited_df = grid_response["data"]
                row = edited_df.iloc[0]
                _save_new_trade(row, stock_map, pn_map, s_map)

        # ===================== EDIT / DELETE MODE =====================
        if not adding:
            selected = grid_response.selected_rows
            if selected is not None and len(selected) > 0:
                sel_id_raw = selected.iloc[0]["ID"]
                try:
                    sel_id = int(sel_id_raw)
                except (ValueError, TypeError):
                    sel_id = None

                if sel_id:
                    edited_df = grid_response["data"]
                    edited_row = edited_df[edited_df["ID"] == sel_id]

                    col_save, col_del, _ = st.columns([1, 1, 4])
                    save_clicked = col_save.button("💾 Save Changes", key="tr_save_edit")
                    del_clicked = col_del.button("🗑️ Delete Trade", key="tr_delete",
                                                  type="secondary")

                    if save_clicked and len(edited_row) > 0:
                        row = edited_row.iloc[0]
                        _save_edit_trade(sel_id, row, stock_map, pn_map, s_map)

                    if del_clicked:
                        models.delete_trade(sel_id)
                        st.success("Trade deleted.")
                        st.rerun()
    else:
        st.info("No trades found matching your filters.")


def _save_new_trade(row, stock_map, pn_map, s_map):
    """Validate and save a new trade from the grid's first row."""
    txn = str(row["Txn"]).strip()
    trade_date = str(row["Date"]).strip()
    code = str(row["Code"]).strip()
    qty = row["Qty"]
    price = row["Price"]

    if txn not in ("BUY", "SELL"):
        st.error("Txn must be BUY or SELL.")
        return
    if not code or code not in stock_map:
        st.error("Please select a valid stock Code.")
        return
    try:
        qty = int(float(qty))
        price = float(price)
    except (ValueError, TypeError):
        st.error("Qty and Price must be valid numbers.")
        return
    if qty <= 0 or price <= 0:
        st.error("Qty and Price must be greater than zero.")
        return

    # Validate date
    try:
        datetime.strptime(trade_date, "%Y-%m-%d")
    except ValueError:
        st.error("Date must be in YYYY-MM-DD format.")
        return

    stock = stock_map[code]
    is_buy = txn == "BUY"
    portfolio = str(row["Portfolio"]).strip()
    strategy = str(row["Strategy"]).strip()

    target = _safe_float(row["Target"])
    init_sl = _safe_float(row["Init SL"])
    stop_loss = _safe_float(row["Stop Loss"])

    data = {
        "transaction_type": txn,
        "date": trade_date,
        "portfolio_name_id": pn_map.get(portfolio) if is_buy and portfolio else None,
        "strategy_id": s_map.get(strategy) if is_buy and strategy else None,
        "code": code,
        "company_name": stock["company_name"],
        "quantity": qty,
        "price": price,
        "target": target if is_buy and target and target > 0 else None,
        "initial_stop_loss": init_sl if is_buy and init_sl and init_sl > 0 else None,
        "stop_loss": stop_loss if is_buy and stop_loss and stop_loss > 0 else None,
    }
    models.add_trade(data)
    st.success(f"{txn} trade added for {code}.")
    st.session_state.tr_adding_row = False
    st.rerun()


def _save_edit_trade(trade_id, row, stock_map, pn_map, s_map):
    """Validate and save edits to an existing trade."""
    txn = str(row["Txn"]).strip()
    trade_date = str(row["Date"]).strip()
    code = str(row["Code"]).strip()
    qty = row["Qty"]
    price = row["Price"]

    if txn not in ("BUY", "SELL"):
        st.error("Txn must be BUY or SELL.")
        return
    if not code or code not in stock_map:
        st.error("Please select a valid stock Code.")
        return
    try:
        qty = int(float(qty))
        price = float(price)
    except (ValueError, TypeError):
        st.error("Qty and Price must be valid numbers.")
        return
    if qty <= 0 or price <= 0:
        st.error("Qty and Price must be greater than zero.")
        return

    try:
        datetime.strptime(trade_date, "%Y-%m-%d")
    except ValueError:
        st.error("Date must be in YYYY-MM-DD format.")
        return

    stock = stock_map[code]
    is_buy = txn == "BUY"
    portfolio = str(row["Portfolio"]).strip()
    strategy = str(row["Strategy"]).strip()

    target = _safe_float(row["Target"])
    init_sl = _safe_float(row["Init SL"])
    stop_loss = _safe_float(row["Stop Loss"])

    data = {
        "transaction_type": txn,
        "date": trade_date,
        "portfolio_name_id": pn_map.get(portfolio) if is_buy and portfolio else None,
        "strategy_id": s_map.get(strategy) if is_buy and strategy else None,
        "code": code,
        "company_name": stock["company_name"],
        "quantity": qty if qty > 0 else None,
        "price": price if price > 0 else None,
        "target": target if is_buy and target and target > 0 else None,
        "initial_stop_loss": init_sl if is_buy and init_sl and init_sl > 0 else None,
        "stop_loss": stop_loss if is_buy and stop_loss and stop_loss > 0 else None,
    }
    models.update_trade(trade_id, data)
    st.success("Trade updated.")
    st.rerun()


def _safe_float(val):
    """Safely convert a value to float, returning None on failure."""
    try:
        return float(val)
    except (ValueError, TypeError):
        return None
