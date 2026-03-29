import csv
import os
from collections import deque

from db import get_connection


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOLDINGS_CSV = os.path.join(BASE_DIR, "holdings.csv")


def _to_float(value):
    if value is None:
        return 0.0
    text = str(value).strip().replace(",", "")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def _to_int(value):
    return int(_to_float(value))


def _read_holdings_snapshot():
    """Read Zerodha holdings snapshot if available."""
    if not os.path.exists(HOLDINGS_CSV):
        return {}

    holdings = {}
    with open(HOLDINGS_CSV, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            code = (row.get("Instrument") or "").strip().upper()
            qty = _to_int(row.get("Qty."))
            avg_cost = _to_float(row.get("Avg. cost"))
            invested = _to_float(row.get("Invested"))

            if code and qty > 0:
                holdings[code] = {
                    "qty": qty,
                    "avg_cost": avg_cost,
                    "invested": invested,
                }

    return holdings


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

def get_all_categories():
    conn = get_connection()
    rows = conn.execute("SELECT id, name FROM categories ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_category(name):
    conn = get_connection()
    conn.execute("INSERT INTO categories (name) VALUES (?)", (name.strip(),))
    conn.commit()
    conn.close()


def delete_category(category_id):
    conn = get_connection()
    conn.execute("DELETE FROM stock_categories WHERE category_id = ?", (category_id,))
    conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    conn.commit()
    conn.close()


def category_usage_count(category_id):
    conn = get_connection()
    count = conn.execute(
        "SELECT COUNT(*) FROM stock_categories WHERE category_id = ?", (category_id,)
    ).fetchone()[0]
    conn.close()
    return count


# ---------------------------------------------------------------------------
# Portfolio Names
# ---------------------------------------------------------------------------

def get_all_portfolio_names():
    conn = get_connection()
    rows = conn.execute("SELECT id, name FROM portfolio_names ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_portfolio_name(name):
    conn = get_connection()
    conn.execute("INSERT INTO portfolio_names (name) VALUES (?)", (name.strip(),))
    conn.commit()
    conn.close()


def delete_portfolio_name(pn_id):
    conn = get_connection()
    conn.execute("DELETE FROM portfolio_names WHERE id = ?", (pn_id,))
    conn.commit()
    conn.close()


def portfolio_name_usage_count(pn_id):
    conn = get_connection()
    count = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE portfolio_name_id = ?", (pn_id,)
    ).fetchone()[0]
    conn.close()
    return count


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

def get_all_strategies():
    conn = get_connection()
    rows = conn.execute("SELECT id, name FROM strategies ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_strategy(name):
    conn = get_connection()
    conn.execute("INSERT INTO strategies (name) VALUES (?)", (name.strip(),))
    conn.commit()
    conn.close()


def delete_strategy(strategy_id):
    conn = get_connection()
    conn.execute("DELETE FROM strategies WHERE id = ?", (strategy_id,))
    conn.commit()
    conn.close()


def strategy_usage_count(strategy_id):
    conn = get_connection()
    count = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE strategy_id = ?", (strategy_id,)
    ).fetchone()[0]
    conn.close()
    return count


# ---------------------------------------------------------------------------
# Stocks Master
# ---------------------------------------------------------------------------

def get_all_stocks(search=None, type_filter=None, category_filter=None):
    conn = get_connection()
    query = """
        SELECT DISTINCT sm.code, sm.company_name, sm.type,
               GROUP_CONCAT(c.name, ', ') AS categories
        FROM stocks_master sm
        LEFT JOIN stock_categories sc ON sm.code = sc.stock_code
        LEFT JOIN categories c ON sc.category_id = c.id
    """
    conditions = []
    params = []

    if search:
        conditions.append(
            "(sm.code LIKE ? OR sm.company_name LIKE ?)"
        )
        like = f"%{search}%"
        params.extend([like, like])

    if type_filter:
        conditions.append("sm.type = ?")
        params.append(type_filter)

    if category_filter:
        conditions.append(
            "sm.code IN (SELECT sc2.stock_code FROM stock_categories sc2 "
            "JOIN categories c2 ON sc2.category_id = c2.id WHERE c2.name = ?)"
        )
        params.append(category_filter)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " GROUP BY sm.code ORDER BY sm.code"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stock(code):
    conn = get_connection()
    stock = conn.execute(
        "SELECT code, company_name, type FROM stocks_master WHERE code = ?",
        (code,),
    ).fetchone()
    if stock is None:
        conn.close()
        return None
    stock = dict(stock)
    cats = conn.execute(
        "SELECT c.id, c.name FROM categories c "
        "JOIN stock_categories sc ON c.id = sc.category_id "
        "WHERE sc.stock_code = ?",
        (code,),
    ).fetchall()
    stock["categories"] = [dict(c) for c in cats]
    conn.close()
    return stock


def add_stock(code, company_name, stock_type, category_ids):
    conn = get_connection()
    conn.execute(
        "INSERT INTO stocks_master (code, company_name, type) VALUES (?, ?, ?)",
        (code.strip(), company_name.strip(), stock_type),
    )
    for cid in category_ids:
        conn.execute(
            "INSERT INTO stock_categories (stock_code, category_id) VALUES (?, ?)",
            (code.strip(), cid),
        )
    conn.commit()
    conn.close()


def update_stock(code, company_name, stock_type, category_ids):
    conn = get_connection()
    conn.execute(
        "UPDATE stocks_master SET company_name = ?, type = ? WHERE code = ?",
        (company_name.strip(), stock_type, code),
    )
    conn.execute("DELETE FROM stock_categories WHERE stock_code = ?", (code,))
    for cid in category_ids:
        conn.execute(
            "INSERT INTO stock_categories (stock_code, category_id) VALUES (?, ?)",
            (code, cid),
        )
    conn.commit()
    conn.close()


def delete_stock(code):
    conn = get_connection()
    conn.execute("DELETE FROM stock_categories WHERE stock_code = ?", (code,))
    conn.execute("DELETE FROM stocks_master WHERE code = ?", (code,))
    conn.commit()
    conn.close()


def stock_trade_count(code):
    conn = get_connection()
    count = conn.execute(
        "SELECT COUNT(*) FROM trades WHERE code = ?", (code,)
    ).fetchone()[0]
    conn.close()
    return count


# ---------------------------------------------------------------------------
# Trades
# ---------------------------------------------------------------------------

def get_all_trades(transaction_type=None, portfolio_name_ids=None,
                   type_filter=None, strategy_ids=None,
                   date_from=None, date_to=None):
    conn = get_connection()
    query = """
        SELECT t.id, t.transaction_type, t.date,
               pn.name AS portfolio_name, s.name AS strategy,
               t.code, t.company_name,
               sm.type AS stock_type,
               t.quantity, t.price, t.target,
               t.initial_stop_loss, t.stop_loss,
               t.portfolio_name_id, t.strategy_id
        FROM trades t
        LEFT JOIN portfolio_names pn ON t.portfolio_name_id = pn.id
        LEFT JOIN strategies s ON t.strategy_id = s.id
        LEFT JOIN stocks_master sm ON t.code = sm.code
    """
    conditions = []
    params = []

    if transaction_type:
        conditions.append("t.transaction_type = ?")
        params.append(transaction_type)

    if portfolio_name_ids:
        placeholders = ",".join("?" * len(portfolio_name_ids))
        conditions.append(f"t.portfolio_name_id IN ({placeholders})")
        params.extend(portfolio_name_ids)

    if type_filter:
        conditions.append("sm.type = ?")
        params.append(type_filter)

    if strategy_ids:
        placeholders = ",".join("?" * len(strategy_ids))
        conditions.append(f"t.strategy_id IN ({placeholders})")
        params.extend(strategy_ids)

    if date_from:
        conditions.append("t.date >= ?")
        params.append(date_from)

    if date_to:
        conditions.append("t.date <= ?")
        params.append(date_to)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY t.date DESC, t.id DESC"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_trade(trade_id):
    conn = get_connection()
    row = conn.execute(
        """SELECT t.*, pn.name AS portfolio_name_str, s.name AS strategy_str
           FROM trades t
           LEFT JOIN portfolio_names pn ON t.portfolio_name_id = pn.id
           LEFT JOIN strategies s ON t.strategy_id = s.id
           WHERE t.id = ?""",
        (trade_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def add_trade(data):
    conn = get_connection()
    conn.execute(
        """INSERT INTO trades (
            transaction_type, date, portfolio_name_id, strategy_id,
            code, company_name, quantity, price,
            target, initial_stop_loss, stop_loss
        ) VALUES (
            :transaction_type, :date, :portfolio_name_id, :strategy_id,
            :code, :company_name, :quantity, :price,
            :target, :initial_stop_loss, :stop_loss
        )""",
        data,
    )
    conn.commit()
    conn.close()


def update_trade(trade_id, data):
    conn = get_connection()
    data["id"] = trade_id
    conn.execute(
        """UPDATE trades SET
            transaction_type = :transaction_type,
            date = :date,
            portfolio_name_id = :portfolio_name_id,
            strategy_id = :strategy_id,
            code = :code,
            company_name = :company_name,
            quantity = :quantity,
            price = :price,
            target = :target,
            initial_stop_loss = :initial_stop_loss,
            stop_loss = :stop_loss
        WHERE id = :id""",
        data,
    )
    conn.commit()
    conn.close()


def delete_trade(trade_id):
    conn = get_connection()
    conn.execute("DELETE FROM trades WHERE id = ?", (trade_id,))
    conn.commit()
    conn.close()


def get_open_positions():
    """Get open positions using FIFO remaining-lot cost basis."""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            t.id,
            t.code,
            t.company_name,
            sm.type AS stock_type,
            t.transaction_type,
            t.quantity,
            t.price
        FROM trades t
        LEFT JOIN stocks_master sm ON t.code = sm.code
        ORDER BY t.code, t.date, t.id
        """
    ).fetchall()
    conn.close()

    positions = {}

    for r in rows:
        code = r["code"]
        if code not in positions:
            positions[code] = {
                "code": code,
                "company_name": r["company_name"],
                "stock_type": r["stock_type"],
                "buy_qty": 0,
                "sell_qty": 0,
                "buy_count": 0,
                "sell_count": 0,
                "lots": deque(),
            }

        p = positions[code]
        tx_type = (r["transaction_type"] or "").upper()
        qty = int(r["quantity"] or 0)
        price = float(r["price"] or 0)

        if qty <= 0:
            continue

        if tx_type == "BUY":
            p["buy_qty"] += qty
            p["buy_count"] += 1
            p["lots"].append([qty, price])
        elif tx_type == "SELL":
            p["sell_qty"] += qty
            p["sell_count"] += 1
            to_sell = qty

            while to_sell > 0 and p["lots"]:
                lot_qty, lot_price = p["lots"][0]
                if lot_qty <= to_sell:
                    to_sell -= lot_qty
                    p["lots"].popleft()
                else:
                    p["lots"][0][0] = lot_qty - to_sell
                    to_sell = 0

    result = []
    for code, p in sorted(positions.items(), key=lambda item: item[0]):
        net_qty = sum(q for q, _ in p["lots"])
        if net_qty <= 0:
            continue

        total_buy_cost = sum(q * pr for q, pr in p["lots"])
        avg_cost_price = (total_buy_cost / net_qty) if net_qty else 0

        result.append(
            {
                "code": p["code"],
                "company_name": p["company_name"],
                "stock_type": p["stock_type"],
                "buy_qty": p["buy_qty"],
                "sell_qty": p["sell_qty"],
                "net_qty": net_qty,
                "total_buy_cost": round(total_buy_cost, 2),
                "avg_cost_price": round(avg_cost_price, 2),
                "buy_count": p["buy_count"],
                "sell_count": p["sell_count"],
            }
        )

    # Overlay with Zerodha holdings snapshot values when available.
    # This captures broker-adjusted invested values after corporate actions.
    holdings = _read_holdings_snapshot()
    if not holdings:
        return result

    result_by_code = {r["code"]: r for r in result}
    for code, h in holdings.items():
        invested = round(h["invested"], 2)
        avg_cost = round(h["avg_cost"], 2) if h["avg_cost"] else round((invested / h["qty"]) if h["qty"] else 0, 2)

        if code in result_by_code:
            result_by_code[code]["net_qty"] = h["qty"]
            result_by_code[code]["avg_cost_price"] = avg_cost
            result_by_code[code]["total_buy_cost"] = invested
        else:
            result_by_code[code] = {
                "code": code,
                "company_name": code,
                "stock_type": "",
                "buy_qty": h["qty"],
                "sell_qty": 0,
                "net_qty": h["qty"],
                "total_buy_cost": invested,
                "avg_cost_price": avg_cost,
                "buy_count": 0,
                "sell_count": 0,
            }

    return sorted(result_by_code.values(), key=lambda x: x["code"])


def get_trades_for_stock(code):
    """Get all BUY and SELL records for a given stock, newest first."""
    conn = get_connection()
    rows = conn.execute(
        """SELECT t.id, t.transaction_type, t.date,
                  pn.name AS portfolio_name, s.name AS strategy,
                  t.quantity, t.price, t.target,
                  t.initial_stop_loss, t.stop_loss,
                  t.portfolio_name_id, t.strategy_id
           FROM trades t
           LEFT JOIN portfolio_names pn ON t.portfolio_name_id = pn.id
           LEFT JOIN strategies s ON t.strategy_id = s.id
           WHERE t.code = ?
           ORDER BY t.date DESC, t.id DESC""",
        (code,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
