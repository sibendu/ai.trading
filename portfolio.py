"""
Portfolio management module for the trading application.

This module provides functions to retrieve and format portfolio data with
stock details (type, categories) for display in the dashboard and other pages.

Author: Trading Application
Date: 2026
"""

from db import get_connection
import models


def get_portfolio_positions():
    """
    Get all open portfolio positions with enriched stock information.
    
    Retrieves open positions from models and enriches each with:
    - Stock type (LC, MC, SC, ETF)
    - Stock categories (as comma-separated string)
    
    Returns:
    --------
    list
        List of dicts with portfolio positions, each containing:
        - code: Stock code
        - company_name: Full company name
        - stock_type: Type (LC, MC, SC, ETF)
        - categories: Comma-separated list of categories
        - quantity (net_qty): Net quantity held
        - avg_cost_price: Average cost per share
        - total_buy_cost: Total investment amount
        - buy_qty: Total bought quantity
        - sell_qty: Total sold quantity
        - buy_count: Number of buy transactions
        - sell_count: Number of sell transactions
    
    Example:
    --------
    >>> positions = get_portfolio_positions()
    >>> for pos in positions:
    ...     print(f"{pos['code']}: {pos['stock_type']} - {pos['categories']}")
    """
    # Get base positions from models
    positions = models.get_open_positions()
    
    if not positions:
        return []
    
    # Get stock details (type, categories) from database
    conn = get_connection()
    
    enriched_positions = []
    for pos in positions:
        code = pos.get("code", "")
        
        # Get categories for this stock
        categories_rows = conn.execute(
            """
            SELECT c.name FROM categories c
            JOIN stock_categories sc ON c.id = sc.category_id
            WHERE sc.stock_code = ?
            ORDER BY c.name
            """,
            (code,),
        ).fetchall()
        
        categories = ", ".join([row["name"] for row in categories_rows]) if categories_rows else "-"
        
        # Add categories to position
        enriched_pos = pos.copy()
        enriched_pos["categories"] = categories
        enriched_positions.append(enriched_pos)
    
    conn.close()
    
    return enriched_positions


def get_portfolio_summary():
    """
    Get summary statistics for the portfolio.
    
    Returns:
    --------
    dict
        Summary statistics with keys:
        - total_positions: Total number of stocks in portfolio
        - total_invested: Total amount invested (net)
        - total_units: Total units held across all stocks
        - by_type: Dict with counts by stock type (LC, MC, SC, ETF)
        - by_category: Dict with counts by category
    
    Example:
    --------
    >>> summary = get_portfolio_summary()
    >>> print(f"Total positions: {summary['total_positions']}")
    >>> print(f"By type: {summary['by_type']}")
    """
    positions = get_portfolio_positions()
    
    if not positions:
        return {
            "total_positions": 0,
            "total_invested": 0,
            "total_units": 0,
            "by_type": {},
            "by_category": {},
        }
    
    total_invested = sum(float(p.get("total_buy_cost", 0)) for p in positions)
    total_units = sum(float(p.get("net_qty", 0)) for p in positions)
    
    # Count by type
    by_type = {}
    for pos in positions:
        stock_type = pos.get("stock_type", "Unknown")
        by_type[stock_type] = by_type.get(stock_type, 0) + 1
    
    # Count by category
    by_category = {}
    for pos in positions:
        categories = pos.get("categories", "-")
        if categories != "-":
            for cat in [c.strip() for c in categories.split(",")]:
                by_category[cat] = by_category.get(cat, 0) + 1
    
    return {
        "total_positions": len(positions),
        "total_invested": round(total_invested, 2),
        "total_units": int(total_units),
        "by_type": by_type,
        "by_category": by_category,
    }


def get_positions_by_type(stock_type):
    """
    Get all portfolio positions for a specific stock type.
    
    Parameters:
    -----------
    stock_type : str
        Stock type filter (LC, MC, SC, ETF)
    
    Returns:
    --------
    list
        List of positions matching the type
    
    Example:
    --------
    >>> large_cap = get_positions_by_type("LC")
    """
    positions = get_portfolio_positions()
    return [p for p in positions if p.get("stock_type") == stock_type]


def get_positions_by_category(category):
    """
    Get all portfolio positions in a specific category.
    
    Parameters:
    -----------
    category : str
        Category name to filter by
    
    Returns:
    --------
    list
        List of positions in the specified category
    
    Example:
    --------
    >>> tech_stocks = get_positions_by_category("Technology")
    """
    positions = get_portfolio_positions()
    matches = []
    for p in positions:
        categories = p.get("categories", "")
        if categories != "-" and category in [c.strip() for c in categories.split(",")]:
            matches.append(p)
    return matches


def get_category_stats():
    """
    Get statistics grouped by category.
    
    Returns:
    --------
    list
        List of dicts with category statistics:
        - category: Category name
        - count: Number of stocks in category
        - total_invested: Total investment in category
        - total_units: Total units in category
        - avg_cost: Average cost per unit in category
    
    Example:
    --------
    >>> stats = get_category_stats()
    >>> for stat in stats:
    ...     print(f"{stat['category']}: {stat['count']} stocks")
    """
    positions = get_portfolio_positions()
    
    if not positions:
        return []
    
    category_stats = {}
    
    for pos in positions:
        categories = pos.get("categories", "")
        if categories == "-":
            continue
        
        for cat in [c.strip() for c in categories.split(",")]:
            if cat not in category_stats:
                category_stats[cat] = {
                    "category": cat,
                    "count": 0,
                    "total_invested": 0,
                    "total_units": 0,
                }
            
            category_stats[cat]["count"] += 1
            category_stats[cat]["total_invested"] += float(pos.get("total_buy_cost", 0))
            category_stats[cat]["total_units"] += float(pos.get("net_qty", 0))
    
    # Calculate average cost per unit
    for cat, stats in category_stats.items():
        if stats["total_units"] > 0:
            stats["avg_cost"] = round(stats["total_invested"] / stats["total_units"], 2)
        else:
            stats["avg_cost"] = 0
        stats["total_invested"] = round(stats["total_invested"], 2)
        stats["total_units"] = int(stats["total_units"])
    
    return sorted(category_stats.values(), key=lambda x: x["total_invested"], reverse=True)


def get_type_stats():
    """
    Get statistics grouped by stock type.
    
    Returns:
    --------
    list
        List of dicts with type statistics:
        - stock_type: Type (LC, MC, SC, ETF)
        - count: Number of stocks of this type
        - total_invested: Total investment in this type
        - total_units: Total units in this type
        - avg_cost: Average cost per unit in this type
    
    Example:
    --------
    >>> stats = get_type_stats()
    >>> for stat in stats:
    ...     print(f"{stat['stock_type']}: {stat['count']} stocks")
    """
    positions = get_portfolio_positions()
    
    if not positions:
        return []
    
    type_stats = {}
    
    for pos in positions:
        stock_type = pos.get("stock_type", "Unknown")
        
        if stock_type not in type_stats:
            type_stats[stock_type] = {
                "stock_type": stock_type,
                "count": 0,
                "total_invested": 0,
                "total_units": 0,
            }
        
        type_stats[stock_type]["count"] += 1
        type_stats[stock_type]["total_invested"] += float(pos.get("total_buy_cost", 0))
        type_stats[stock_type]["total_units"] += float(pos.get("net_qty", 0))
    
    # Calculate average cost per unit
    for st, stats in type_stats.items():
        if stats["total_units"] > 0:
            stats["avg_cost"] = round(stats["total_invested"] / stats["total_units"], 2)
        else:
            stats["avg_cost"] = 0
        stats["total_invested"] = round(stats["total_invested"], 2)
        stats["total_units"] = int(stats["total_units"])
    
    # Sort by type
    type_order = {"LC": 1, "MC": 2, "SC": 3, "ETF": 4}
    return sorted(type_stats.values(), key=lambda x: type_order.get(x["stock_type"], 99))
