"""
One-time migration script: imports codes_master.csv, portfolio.csv (for LOVs),
and trades.csv into SQLite.

Usage:
    python import_data.py
"""

import csv
import os
from datetime import datetime

from db import get_connection, init_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CODES_MASTER_CSV = os.path.join(BASE_DIR, "codes_master.csv")
PORTFOLIO_CSV = os.path.join(BASE_DIR, "portfolio.csv")
TRADES_CSV = os.path.join(BASE_DIR, "trades.csv")


def strip_row(row):
    return {k.strip(): v.strip() if isinstance(v, str) else v for k, v in row.items()}


def parse_date(date_str):
    """Convert DD-MM-YYYY to YYYY-MM-DD. Returns None for empty/NOT_DEFINED."""
    if not date_str or date_str.upper() == "NOT_DEFINED":
        return None
    try:
        return datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def parse_float(val):
    if val is None:
        return None
    val = str(val).strip()
    if not val or val.upper() == "NA":
        return None
    val = val.replace(",", "")
    try:
        return float(val)
    except ValueError:
        return None


def parse_int(val):
    f = parse_float(val)
    return int(f) if f is not None else None


def read_csv(filepath):
    with open(filepath, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return [strip_row(row) for row in reader]


def import_categories(conn, master_rows, portfolio_rows):
    cats = set()
    for row in master_rows:
        raw = row.get("CATEGORY", "")
        for part in raw.split(","):
            part = part.strip()
            if part:
                cats.add(part)
    for row in portfolio_rows:
        raw = row.get("CATEGORY", "")
        for part in raw.split(","):
            part = part.strip()
            if part and part.upper() != "NA":
                cats.add(part)
    for name in sorted(cats):
        try:
            conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        except Exception:
            pass
    conn.commit()
    cat_map = {}
    for r in conn.execute("SELECT id, name FROM categories").fetchall():
        cat_map[r["name"]] = r["id"]
    return cat_map


def import_portfolio_names(conn, portfolio_rows, trades_rows):
    names = set()
    for row in portfolio_rows:
        name = row.get("PORTFOLIO_NAME", "").strip()
        if name:
            names.add(name)
    for row in trades_rows:
        name = row.get("PORTFOLIO_NAME", "").strip()
        if name:
            names.add(name)
    for name in sorted(names):
        try:
            conn.execute("INSERT INTO portfolio_names (name) VALUES (?)", (name,))
        except Exception:
            pass
    conn.commit()
    pn_map = {}
    for r in conn.execute("SELECT id, name FROM portfolio_names").fetchall():
        pn_map[r["name"]] = r["id"]
    return pn_map


def import_strategies(conn, portfolio_rows, trades_rows):
    strats = set()
    for row in portfolio_rows:
        name = row.get("STRATEGY", "").strip()
        if name:
            strats.add(name)
    for row in trades_rows:
        name = row.get("STRATEGY", "").strip()
        if name:
            strats.add(name)
    for name in sorted(strats):
        try:
            conn.execute("INSERT INTO strategies (name) VALUES (?)", (name,))
        except Exception:
            pass
    conn.commit()
    s_map = {}
    for r in conn.execute("SELECT id, name FROM strategies").fetchall():
        s_map[r["name"]] = r["id"]
    return s_map


def import_stocks(conn, master_rows, cat_map):
    valid_types = {"LC", "MC", "SC", "ETF"}
    imported = 0
    warnings = []
    for row in master_rows:
        code = row.get("CODE", "").strip()
        company_name = row.get("COMPANY_NAME", "").strip()
        stock_type = row.get("TYPE", "").strip().upper()

        if not code:
            continue
        if stock_type not in valid_types:
            if stock_type == "":
                stock_type = "LC"
                warnings.append(f"  Stock {code}: empty type, defaulted to LC")
            else:
                warnings.append(f"  Stock {code}: invalid type '{stock_type}', defaulted to LC")
                stock_type = "LC"

        try:
            conn.execute(
                "INSERT INTO stocks_master (code, company_name, type) VALUES (?, ?, ?)",
                (code, company_name or code, stock_type),
            )
        except Exception as e:
            warnings.append(f"  Stock {code}: {e}")
            continue

        raw_cats = row.get("CATEGORY", "")
        for part in raw_cats.split(","):
            part = part.strip()
            if part and part in cat_map:
                try:
                    conn.execute(
                        "INSERT INTO stock_categories (stock_code, category_id) VALUES (?, ?)",
                        (code, cat_map[part]),
                    )
                except Exception:
                    pass
        imported += 1

    conn.commit()
    return imported, warnings


def import_trades(conn, trades_rows, pn_map, s_map):
    """Import from trades.csv (BUY/SELL rows)."""
    imported = 0
    warnings = []
    known_codes = {r[0] for r in conn.execute("SELECT code FROM stocks_master").fetchall()}

    for i, row in enumerate(trades_rows, start=2):
        txn_type = row.get("TRANSACTION_TYPE", "").strip().upper()
        if txn_type not in ("BUY", "SELL"):
            continue  # skip empty rows

        code = row.get("CODE", "").strip()
        if not code:
            continue

        company_name = row.get("COMPANY_NAME", "").strip()

        # Auto-add missing codes to stocks_master
        if code not in known_codes:
            try:
                conn.execute(
                    "INSERT INTO stocks_master (code, company_name, type) VALUES (?, ?, ?)",
                    (code, company_name or code, "LC"),
                )
                known_codes.add(code)
                warnings.append(f"  Row {i}: auto-added stock '{code}' to master")
            except Exception as e:
                warnings.append(f"  Row {i}: failed to auto-add stock '{code}': {e}")
                continue

        # Portfolio name and strategy only for BUY
        pn_name = row.get("PORTFOLIO_NAME", "").strip()
        pn_id = pn_map.get(pn_name) if pn_name else None

        strategy_name = row.get("STRATEGY", "").strip()
        strategy_id = s_map.get(strategy_name) if strategy_name else None

        trade_date = parse_date(row.get("DATE", ""))

        conn.execute(
            """INSERT INTO trades (
                transaction_type, date, portfolio_name_id, strategy_id,
                code, company_name, quantity, price,
                target, initial_stop_loss, stop_loss
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                txn_type,
                trade_date,
                pn_id,
                strategy_id,
                code,
                company_name or None,
                parse_int(row.get("QUANTITY")),
                parse_float(row.get("PRICE")),
                parse_float(row.get("TARGET")),
                parse_float(row.get("INITIAL_STOP_LOSS")),
                parse_float(row.get("STOP_LOSS")),
            ),
        )
        imported += 1

    conn.commit()
    return imported, warnings


def main():
    print("=" * 60)
    print("Trading Manager - Data Import")
    print("=" * 60)

    # Initialize schema
    init_db()
    conn = get_connection()

    # Clear existing data (for re-import)
    for table in ["trades", "stock_categories", "stocks_master", "strategies", "portfolio_names", "categories"]:
        conn.execute(f"DELETE FROM {table}")
    conn.commit()

    # Read CSVs
    print("\nReading CSV files...")
    master_rows = read_csv(CODES_MASTER_CSV)
    portfolio_rows = read_csv(PORTFOLIO_CSV)
    trades_rows = read_csv(TRADES_CSV)
    print(f"  codes_master.csv: {len(master_rows)} rows")
    print(f"  portfolio.csv:    {len(portfolio_rows)} rows (for LOV extraction)")
    print(f"  trades.csv:       {len(trades_rows)} rows")

    # Import LOV tables
    print("\nImporting categories...")
    cat_map = import_categories(conn, master_rows, portfolio_rows)
    print(f"  {len(cat_map)} categories imported")

    print("\nImporting portfolio names...")
    pn_map = import_portfolio_names(conn, portfolio_rows, trades_rows)
    print(f"  {len(pn_map)} portfolio names imported")

    print("\nImporting strategies...")
    s_map = import_strategies(conn, portfolio_rows, trades_rows)
    print(f"  {len(s_map)} strategies imported")

    # Import stocks
    print("\nImporting stocks master...")
    stock_count, stock_warnings = import_stocks(conn, master_rows, cat_map)
    print(f"  {stock_count} stocks imported")
    for w in stock_warnings:
        print(w)

    # Import trades from trades.csv
    print("\nImporting trades...")
    trade_count, trade_warnings = import_trades(conn, trades_rows, pn_map, s_map)
    print(f"  {trade_count} trades imported")
    for w in trade_warnings:
        print(w)

    conn.close()

    print("\n" + "=" * 60)
    print("Import complete!")
    print(f"  Categories:      {len(cat_map)}")
    print(f"  Portfolio Names:  {len(pn_map)}")
    print(f"  Strategies:       {len(s_map)}")
    print(f"  Stocks:           {stock_count}")
    print(f"  Trades:           {trade_count}")
    print("=" * 60)


if __name__ == "__main__":
    main()
