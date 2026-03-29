# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run the web app
streamlit run app.py

# One-time data import (CSV -> SQLite)
python import_data.py

# Generate trades.csv from portfolio.csv (splits buy/sell into separate rows)
python generate_trades.py

# Initialize empty database schema only
python db.py
```

## Architecture

Streamlit web app for managing stock trading data, backed by SQLite (`trading_app.db`).

**Layered structure:**
- `app.py` — Entry point. Sidebar navigation routing to page modules. Hides default Streamlit header via CSS.
- `db.py` — Schema creation (`init_db()`) and connection factory (`get_connection()`). All tables use `PRAGMA foreign_keys = ON`.
- `models.py` — All CRUD functions organized by entity: categories, portfolio_names, strategies, stocks_master, trades. No ORM; plain `sqlite3` with `Row` factory returning dicts.
- `pages/` — One module per screen, each exposing a `render()` function called by `app.py`.

**Database schema (6 tables):**
- `categories`, `portfolio_names`, `strategies` — List-of-values (LOV) tables with id/name.
- `stocks_master` — Stock catalog keyed by yfinance CODE. Type constrained to LC/MC/SC/ETF.
- `stock_categories` — Junction table enabling one stock to have multiple categories.
- `trades` — BUY/SELL transaction records. `portfolio_name_id` and `strategy_id` are only populated for BUY rows. FK references to `portfolio_names`, `strategies`, and `stocks_master`.

**Data flow:**
- `portfolio.csv` (combined buy+sell per row) -> `generate_trades.py` -> `trades.csv` (separate BUY/SELL rows)
- `codes_master.csv` + `trades.csv` -> `import_data.py` -> `trading_app.db`
- `import_data.py` auto-adds stock codes found in trades but missing from master.

**Key model functions:**
- `get_open_positions()` — Aggregates trades by stock code, returns net quantity (BUY - SELL), avg cost price, buy/sell counts.
- `get_trades_for_stock(code)` — All BUY/SELL records for one stock.
- Usage count functions (`category_usage_count`, etc.) gate LOV deletion in the UI.

## Pages

| Page | Status | Module |
|------|--------|--------|
| Dashboard | Placeholder | `pages/dashboard.py` |
| Trades | Implemented | `pages/trades.py` |
| Analytics | Placeholder | `pages/analytics.py` |
| Stock Master | Implemented | `pages/stock_master.py` |
| Codes | Implemented | `pages/codes.py` |

## Conventions

- Dates stored as YYYY-MM-DD in SQLite; imported from DD-MM-YYYY format in CSVs.
- CSV files use UTF-8 with BOM (`utf-8-sig` encoding on read).
- Trade amounts with commas (e.g., "6,256.90") are cleaned during import.
- `NOT_DEFINED` date values and `NA` targets become NULL.

## IMPORTANT NOTE

Ignore all files inside ./backup folder, never read them. These are files for manual reference only, not for use by Claude code  