import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trading_app.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS portfolio_names (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS strategies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stocks_master (
            code TEXT PRIMARY KEY,
            company_name TEXT NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('LC', 'MC', 'SC', 'ETF'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stock_categories (
            stock_code TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            PRIMARY KEY (stock_code, category_id),
            FOREIGN KEY (stock_code) REFERENCES stocks_master(code) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_type TEXT NOT NULL CHECK(transaction_type IN ('BUY', 'SELL')),
            date TEXT,
            portfolio_name_id INTEGER,
            strategy_id INTEGER,
            code TEXT NOT NULL,
            company_name TEXT,
            quantity INTEGER,
            price REAL,
            target REAL,
            initial_stop_loss REAL,
            stop_loss REAL,
            FOREIGN KEY (portfolio_name_id) REFERENCES portfolio_names(id),
            FOREIGN KEY (strategy_id) REFERENCES strategies(id),
            FOREIGN KEY (code) REFERENCES stocks_master(code)
        )
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
