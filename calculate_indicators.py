"""
Module for calculating technical indicators and trading signals.

This module:
- Loads stock price data and calculates technical indicators (RSI, EMA, SMA, MACD, etc.)
- Identifies chart patterns (candlestick patterns, reversals)
- Generates trading signals (Knoxville pattern, MACD crossover, etc.)
- Stores calculated indicators in CSV files for analysis
- Reads stock codes from the database (stocks_master table)

Key Indicators:
- RSI (Relative Strength Index) with EMA smoothing
- SMA (Simple Moving Averages): 20, 50, 200 period
- EMA (Exponential Moving Averages): 20, 50, 200 period
- Stochastic Oscillator
- MACD (Moving Average Convergence Divergence) with crossover detection
- Candlestick patterns (Spinning Top, Doji, Maribozu, Umbrella, Shooting Star)
- Knoxville pattern (reversal signals based on price, momentum, RSI)

Author: Trading Application
Date: 2026
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from ta.momentum import RSIIndicator
import pandas_ta

from util import (
    get_environment_config,
    get_all_stock_codes,
    convert_date_from_string_col,
    get_date_threshold,
    get_latest_file_date,
    load_stock_data_file,
    save_data_to_csv,
    filter_data_by_date_range,
    split_data_by_date_range,
    reverse_dataframe,
    concatenate_dataframes,
)

# Get environment-based configuration
env_config = get_environment_config()
profile = env_config['profile']
data_folder = env_config['data_yfinance_folder']
calculated_data_folder = env_config['calculated_data_folder']

# ============================================================================
# Candlestick Pattern thresholds
# ============================================================================

SPINNING_TOP_BODY_THRESHOLD = 0.005       # 0.5%
SPINNING_TOP_SHADOW_THRESHOLD = 0.015     # 1.5%
SPINNING_TOP_SHADOW_DIFF = 0.001          # 0.1%
DOJI_BODY_THRESHOLD = 0.001               # 0.1%
MARIBOZU_THRESHOLD = 0.0025               # 0.25%
UMBRELLA_THRESHOLD = 0.02                 # 2%



# ============================================================================
# Candlestick Pattern Recognition Functions
# ============================================================================

def check_maribozu(row):
    """
    Identify candlestick patterns in a given row/candle.
    
    Patterns detected:
    - Spinning Top: Small body with small shadows
    - Doji: Very small body with balanced shadows
    - Maribozu: Small shadows on both sides
    - Umbrella: Strong lower shadow, small upper shadow
    - Shooting Star: Strong upper shadow, small lower shadow
    
    Parameters:
    -----------
    row : pandas.Series
        Row containing OHLC data and candle_color (green/red)
    
    Returns:
    --------
    str
        Pattern name or '-' if no pattern matched
    """
    signal = '-'
    open_price = row['open']
    close_price = row['close']
    high_price = row['high']
    low_price = row['low']
    
    if row['candle_color'] == 'green':
        candle_body_pcnt = (close_price - open_price) / close_price
        upper_shadow_pcnt = (high_price - close_price) / close_price
        lower_shadow_pcnt = (open_price - low_price) / close_price
        shadow_diff = abs(upper_shadow_pcnt - lower_shadow_pcnt)
        
        if candle_body_pcnt <= SPINNING_TOP_BODY_THRESHOLD and upper_shadow_pcnt <= SPINNING_TOP_SHADOW_THRESHOLD and lower_shadow_pcnt <= SPINNING_TOP_SHADOW_THRESHOLD and shadow_diff <= SPINNING_TOP_SHADOW_DIFF:
            signal = 'SPINNING_TOP_GREEN'
            if candle_body_pcnt <= DOJI_BODY_THRESHOLD:
                signal = 'DOJI_GREEN'
        elif upper_shadow_pcnt <= MARIBOZU_THRESHOLD and lower_shadow_pcnt <= MARIBOZU_THRESHOLD:
            signal = 'MARIBOZU_BUY'
        elif (lower_shadow_pcnt > 2 * candle_body_pcnt) and lower_shadow_pcnt >= UMBRELLA_THRESHOLD and upper_shadow_pcnt <= MARIBOZU_THRESHOLD:
            signal = 'UMBRELLA_GREEN'
        elif (upper_shadow_pcnt > 2 * candle_body_pcnt) and upper_shadow_pcnt >= UMBRELLA_THRESHOLD and lower_shadow_pcnt <= MARIBOZU_THRESHOLD:
            signal = 'SHOOTING_STAR_GREEN'
    
    elif row['candle_color'] == 'red':
        candle_body_pcnt = (open_price - close_price) / close_price
        upper_shadow_pcnt = (high_price - open_price) / close_price
        lower_shadow_pcnt = (close_price - low_price) / close_price
        shadow_diff = abs(upper_shadow_pcnt - lower_shadow_pcnt)
        
        if candle_body_pcnt <= SPINNING_TOP_BODY_THRESHOLD and upper_shadow_pcnt <= SPINNING_TOP_SHADOW_THRESHOLD and lower_shadow_pcnt <= SPINNING_TOP_SHADOW_THRESHOLD and shadow_diff <= SPINNING_TOP_SHADOW_DIFF:
            signal = 'SPINNING_TOP_RED'
            if candle_body_pcnt <= DOJI_BODY_THRESHOLD:
                signal = 'DOJI_RED'
        elif upper_shadow_pcnt <= MARIBOZU_THRESHOLD and lower_shadow_pcnt <= MARIBOZU_THRESHOLD:
            signal = 'MARIBOZU_RED'
        elif (lower_shadow_pcnt > 2 * candle_body_pcnt) and lower_shadow_pcnt >= UMBRELLA_THRESHOLD and upper_shadow_pcnt <= MARIBOZU_THRESHOLD:
            signal = 'UMBRELLA_RED'
        elif (upper_shadow_pcnt > 2 * candle_body_pcnt) and upper_shadow_pcnt >= UMBRELLA_THRESHOLD and lower_shadow_pcnt <= MARIBOZU_THRESHOLD:
            signal = 'SHOOTING_STAR_RED'
    
    return signal



# ============================================================================
# Reversal Detection Functions
# ============================================================================

def find_reversals_new(df, price_col=None, min_change_threshold=0.0, confirmation_periods=3):
    """
    Identifies price reversal points in a DataFrame with price data.
    Ensures peaks and troughs alternate (no consecutive peaks or troughs).
    
    Parameters:
    -----------
    df : pandas.DataFrame
        DataFrame containing price data
    price_col : str, optional
        Name of the price column. If None, uses the first column
    min_change_threshold : float, default=0.0
        Minimum price change to consider as a valid movement (helps filter noise)
    confirmation_periods : int, default=3
        Number of periods the new direction must continue to confirm a reversal
    
    Returns:
    --------
    pandas.DataFrame
        Original DataFrame with additional columns:
        - 'price_direction': 1 for upward, -1 for downward, 0 for no change
        - 'is_reversal': True for reversal points, False otherwise
        - 'reversal_type': 'peak' for high-to-low, 'trough' for low-to-high
    """
    
    # Create a copy to avoid modifying original DataFrame
    result_df = df.copy()
    
    # Determine price column name
    if price_col is None:
        price_col = df.columns[0]
    
    prices = result_df[price_col].values
    n = len(prices)
    
    # Step 1: Find all potential peaks and troughs with confirmation
    potential_reversals = []
    
    for i in range(1, n - confirmation_periods):
        current_price = prices[i]
        
        # Check for potential peak
        if current_price > prices[i-1]:
            # For a peak, next periods should be declining
            declining_count = 0
            for j in range(1, confirmation_periods + 1):
                if i + j < n and prices[i + j] < prices[i + j - 1] - min_change_threshold:
                    declining_count += 1
            
            if declining_count >= confirmation_periods:
                potential_reversals.append((i, current_price, 'peak'))
                
        # Check for potential trough
        elif current_price < prices[i-1]:
            # For a trough, next periods should be rising
            rising_count = 0
            for j in range(1, confirmation_periods + 1):
                if i + j < n and prices[i + j] > prices[i + j - 1] + min_change_threshold:
                    rising_count += 1
                    
            if rising_count >= confirmation_periods:
                potential_reversals.append((i, current_price, 'trough'))
    
    # Step 2: Filter to ensure alternating peaks and troughs
    confirmed_reversals = []
    last_type = None
    last_peak_idx = -1
    last_trough_idx = -1
    last_peak_price = float('-inf')
    last_trough_price = float('inf')
    
    for idx, price, rev_type in potential_reversals:
        if rev_type == 'peak':
            if last_type != 'peak':
                # First peak or switching from trough to peak
                confirmed_reversals.append((idx, price, rev_type))
                last_type = 'peak'
                last_peak_idx = idx
                last_peak_price = price
            else:
                # Consecutive peak - keep the higher one
                if price > last_peak_price:
                    # Remove the previous peak and add this higher one
                    confirmed_reversals = [r for r in confirmed_reversals if r[0] != last_peak_idx]
                    confirmed_reversals.append((idx, price, rev_type))
                    last_peak_idx = idx
                    last_peak_price = price
                # If current peak is lower, ignore it
                
        elif rev_type == 'trough':
            if last_type != 'trough':
                # First trough or switching from peak to trough
                confirmed_reversals.append((idx, price, rev_type))
                last_type = 'trough'
                last_trough_idx = idx
                last_trough_price = price
            else:
                # Consecutive trough - keep the lower one
                if price < last_trough_price:
                    # Remove the previous trough and add this lower one
                    confirmed_reversals = [r for r in confirmed_reversals if r[0] != last_trough_idx]
                    confirmed_reversals.append((idx, price, rev_type))
                    last_trough_idx = idx
                    last_trough_price = price
                # If current trough is higher, ignore it
    
    # Step 3: Initialize result arrays
    is_reversal = np.zeros(n, dtype=bool)
    reversal_type = np.full(n, None, dtype=object)
    price_direction = np.zeros(n)
    
    # Mark confirmed reversals
    for idx, price, rev_type in confirmed_reversals:
        is_reversal[idx] = True
        reversal_type[idx] = rev_type
    
    # Calculate price direction based on confirmed trends
    for i in range(1, n):
        if prices[i] > prices[i-1] + min_change_threshold:
            price_direction[i] = 1
        elif prices[i] < prices[i-1] - min_change_threshold:
            price_direction[i] = -1
        else:
            price_direction[i] = price_direction[i-1] if i > 0 else 0
    
    # Add results to DataFrame
    result_df['price_direction'] = price_direction
    result_df['is_reversal'] = is_reversal
    result_df['reversal_type'] = reversal_type
    
    return result_df


# ============================================================================
# Main Indicator Calculation Functions
# ============================================================================

def analyze(stock):
    """
    Calculate all technical indicators and trading signals for a stock.
    
    Calculates:
    - RSI with EMA-20 smoothing
    - Moving Averages (SMA & EMA): 20, 50, 200 periods
    - MACD 
    
    Parameters:
    -----------
    stock : str
        Stock code
    
    Returns:
    --------
    pandas.DataFrame
        DataFrame with original OHLC data and all calculated indicators
    """
    bars_back = 40
    rsi_period = 14
    momentum_period = 20
    
    # Load stock data
    df = load_stock_data_file(stock, data_folder)
    
    # Reverse to get oldest record first (dates in ascending order)
    df = reverse_dataframe(df, reset_index=False)
    
    # Calculate RSI and momentum
    df['rsi'] = RSIIndicator(close=df['close'], window=rsi_period).rsi()
    df['rsi_ema20'] = df['rsi'].ewm(span=20, adjust=False).mean()

    ## Calculate Simple Moving Averages (SMA) - 20, 50, 200
    df['sma20'] = df['close'].rolling(20).mean()
    df['sma50'] = df['close'].rolling(50).mean()
    df['sma200'] = df['close'].rolling(200).mean()
    
    ## Calculate Exponential Moving Averages (EMA) - 20, 50, 200
    df['ema20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema50'] = df['close'].ewm(span=50, adjust=False).mean()
    df['ema200'] = df['close'].ewm(span=200, adjust=False).mean()
        
    ## Calculate MACD
    if len(df) > 200:
        macd = pandas_ta.macd(df['close'])
        df = pd.concat([df, macd], axis=1)

    # Reverse to get latest record on top (dates in descending order)
    df = reverse_dataframe(df, reset_index=True)
    
    return df


# ============================================================================
# Calculation Manager
# ============================================================================

class CalculationManager:
    """
    Manager class for calculating and storing technical indicators.
    
    Reads all stocks from database and calculates indicators for each,
    saving results to CSV files in the calculated_data_folder.
    """
    
    def calculate(self):
        """
        Calculate indicators for all stocks in the database.
        
        Processes each stock in stocks_master table, calculates all indicators,
        and saves to CSV file. Handles errors per stock and continues processing.
        """
        print('Calculating indicators for all stocks')
        
        # Ensure output folder exists
        os.makedirs(calculated_data_folder, exist_ok=True)
        
        # Get all stocks from database
        stocks = get_all_stock_codes()
        
        count = 0
        for stock in stocks:
            stock_code = stock['code']
            print(f'Calculating indicators for - {stock_code}')
            
            try:
                df = analyze(stock_code)
                filename = os.path.join(calculated_data_folder, f"{stock_code}.csv")
                save_data_to_csv(df, filename)
                count += 1
            except Exception as e:
                print(f'Error while calculating for {stock_code}: {str(e)}')

            #if count > 1:
            #    break    



if __name__ == "__main__":
    """
    Main entry point for calculating technical indicators.
    
    Usage:
        python calculate_indicators.py
    
    Environment Variables:
        PROFILE: 'local' or other values for deployment behavior
        DATA_FOLDER: Base folder for data (useful for AWS Lambda, default '/tmp')
    """
    print("## Calculating Indicators")
    print('-------------------------------')
    
    calcMgr = CalculationManager()
    calcMgr.calculate()
    
    print('Done')