"""
Reads portfolio.csv and generates trades.csv with separate BUY and SELL rows.

- Each portfolio row produces a BUY record.
- If sold_price is present and non-zero, it also produces a SELL record.
- PORTFOLIO_NAME and STRATEGY are only populated on BUY rows.
"""

import csv
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PORTFOLIO_CSV = os.path.join(BASE_DIR, "portfolio.csv")
TRADES_CSV = os.path.join(BASE_DIR, "trades.csv")

OUTPUT_COLUMNS = [
    "TRANSACTION_TYPE", "DATE", "PORTFOLIO_NAME", "STRATEGY",
    "CODE", "COMPANY_NAME", "QUANTITY", "PRICE",
    "TARGET", "INITIAL_STOP_LOSS", "STOP_LOSS",
]


def strip_row(row):
    return {k.strip(): v.strip() if isinstance(v, str) else v for k, v in row.items()}


def is_valid_price(val):
    if not val:
        return False
    val = val.replace(",", "")
    try:
        return float(val) > 0
    except ValueError:
        return False


def main():
    with open(PORTFOLIO_CSV, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = [strip_row(r) for r in reader]

    output_rows = []

    for row in rows:
        code = row.get("CODE", "").strip()
        if not code:
            continue

        company = row.get("COMPANY_NAME", "")
        quantity = row.get("QUANTITY", "")
        buy_date = row.get("BUYDATE", "")
        buy_price = row.get("PRICE", "")
        target = row.get("TARGET", "")
        stop_loss = row.get("STOP_LOSS", "")
        initial_stop_loss = row.get("Initial Stop Loss", "")
        portfolio_name = row.get("PORTFOLIO_NAME", "")
        strategy = row.get("STRATEGY", "")
        sold_price = row.get("SOLDPRICE", "")
        sold_date = row.get("SOLDDATE", "")

        if target and target.upper() == "NA":
            target = ""

        # BUY record
        buy_row = {
            "TRANSACTION_TYPE": "BUY",
            "DATE": buy_date,
            "PORTFOLIO_NAME": portfolio_name,
            "STRATEGY": strategy,
            "CODE": code,
            "COMPANY_NAME": company,
            "QUANTITY": quantity,
            "PRICE": buy_price,
            "TARGET": target,
            "INITIAL_STOP_LOSS": initial_stop_loss,
            "STOP_LOSS": stop_loss,
        }
        output_rows.append(buy_row)

        # SELL record (only if sold_price is present and non-zero)
        if is_valid_price(sold_price):
            sell_row = {
                "TRANSACTION_TYPE": "SELL",
                "DATE": sold_date,
                "PORTFOLIO_NAME": "",
                "STRATEGY": "",
                "CODE": code,
                "COMPANY_NAME": company,
                "QUANTITY": quantity,
                "PRICE": sold_price,
                "TARGET": "",
                "INITIAL_STOP_LOSS": "",
                "STOP_LOSS": "",
            }
            output_rows.append(sell_row)

    with open(TRADES_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(output_rows)

    buy_count = sum(1 for r in output_rows if r["TRANSACTION_TYPE"] == "BUY")
    sell_count = sum(1 for r in output_rows if r["TRANSACTION_TYPE"] == "SELL")
    print(f"Generated {TRADES_CSV}")
    print(f"  BUY records:  {buy_count}")
    print(f"  SELL records: {sell_count}")
    print(f"  Total:        {len(output_rows)}")


if __name__ == "__main__":
    main()
