"""
Trading Application - Module Architecture & Documentation

This document describes the refactored trading data analysis modules and their shared utilities.

================================================================================
ARCHITECTURE OVERVIEW
================================================================================

The trading application consists of the following layers:

    Database Layer (db.py)
         ↓
    Shared Utilities (util.py)
         ↓
    ┌─────────────────────────────────┬─────────────────────────────────┐
    ↓                                 ↓                                 ↓
Data Fetching               Indicator Calculation           Application Layer
(get_data_yfinance.py)    (calculate_indicators.py)          (app.py)


================================================================================
MODULES DOCUMENTATION
================================================================================

1. UTIL.PY - Shared Utility Module
================================================================================

Purpose: Centralized utilities for file I/O, environment config, date handling,
and data transformation used across multiple modules.

Key Functions:

  Environment Configuration:
  ├─ get_environment_config()
  │  Returns: dict with profile, base_data_folder, data_yfinance_folder, 
  │           calculated_data_folder
  │  Used by: All modules to configure paths based on environment

  Date/Time Conversion:
  ├─ convert_date_from_datetime_col(row, col_name='Date')
  │  Converts yfinance datetime to ISO string format (YYYY-MM-DD HH:MM:SS)
  │
  ├─ convert_date_from_string_col(row, col_name='datetime')
  │  Converts string datetime (YYYY-MM-DD) to datetime object
  │
  ├─ get_date_threshold(num_of_years=1)
  │  Returns: datetime threshold for N years back from today

  File I/O Operations:
  ├─ load_csv_file(filepath)
  │  Load CSV with proper encoding and error handling
  │
  ├─ load_stock_data_file(stock_code, data_folder)
  │  Load stock price data file by code
  │
  ├─ save_data_to_csv(df, filepath, index=False, encoding='utf-8')
  │  Save DataFrame to CSV, creates directory if needed

  File Management:
  ├─ backup_existing_file(filepath)
  │  Creates timestamped backup of existing file
  │  Returns: backup file path or None if file doesn't exist
  │
  ├─ ensure_directory_exists(directory)
  │  Creates directory if it doesn't exist
  │
  ├─ get_latest_file_date(filepath, date_column='datetime')
  │  Returns: Latest date from data file

  Data Filtering:
  ├─ filter_data_by_date_range(df, date_column, num_of_years=1)
  │  Filters DataFrame to keep records from last N years
  │
  ├─ split_data_by_date_range(df, date_column, num_of_years=1)
  │  Returns: (recent_df, older_df) split by date threshold

  Data Transformation:
  ├─ reverse_dataframe(df, reset_index=False)
  │  Reverses row order, optionally resets index
  │
  └─ concatenate_dataframes(df_list, ignore_index=True)
     Safely concatenates multiple DataFrames


2. GET_DATA_YFINANCE.PY - Stock Price Data Fetching
================================================================================

Purpose: Fetch historical stock price data from Yahoo Finance API and manage
local CSV storage.

Data Flow:
    Database (stocks_master.code) 
         ↓
    get_data_yfinance.py
         ├─ pull_stock_data() → fetches from yfinance
         ├─ get_full_stock_data() → overwrites local file
         └─ refresh_stock_data() → incrementally updates
         ↓
    CSV Files: data_yfinance/{code}.csv

Key Functions:

  get_last_date_saved(stock_code)
  └─ Gets latest date from saved stock data file
  
  pull_stock_data(code, pull_data_for)
  ├─ Fetches historical OHLC data from Yahoo Finance
  ├─ Renames columns to lowercase
  ├─ Adds technical indicators (beta, PE ratios, etc.)
  └─ Returns: DataFrame with data + indicators
  
  get_full_stock_data(code, pull_data_for)
  ├─ Fetches full historical data
  ├─ Creates backup of existing file
  ├─ Overwrites with new data
  └─ Returns: DataFrame
  
  refresh_stock_data(code, pull_data_for)
  ├─ Incremental refresh (only new records)
  ├─ Filters to keep only records after last saved date
  ├─ Merges with existing file
  └─ Returns: Merged DataFrame or None

  class DataManager:
  └─ get_data() - Main entry point
     Iterates all stocks, calls appropriate function based on profile

Usage:
    python get_data_yfinance.py

Environment Variables:
    PROFILE
    ├─ 'local' → incremental refresh (refresh_stock_data)
    └─ other → full pull (get_full_stock_data)
    
    DATA_FOLDER
    └─ Base folder for data (used for AWS Lambda)


3. CALCULATE_INDICATORS.PY - Technical Indicator Calculation
================================================================================

Purpose: Calculate comprehensive set of technical indicators and trading signals
from price data.

Data Flow:
    CSV Files: data_yfinance/{code}.csv
         ↓
    calculate_indicators.py
         ├─ analyze() → calculates all indicators
         └─ Generates trading signals
         ↓
    CSV Files: data_calculated/{code}.csv

Key Functions & Components:

  Candlestick Pattern Thresholds:
  ├─ SPINNING_TOP_BODY_THRESHOLD = 0.005 (0.5%)
  ├─ SPINNING_TOP_SHADOW_THRESHOLD = 0.015 (1.5%)
  ├─ DOJI_BODY_THRESHOLD = 0.001 (0.1%)
  ├─ MARIBOZU_THRESHOLD = 0.0025 (0.25%)
  └─ UMBRELLA_THRESHOLD = 0.02 (2%)

  check_maribozu(row)
  ├─ Identifies candlestick patterns:
  │  ├─ Spinning Top (small body, small shadows)
  │  ├─ Doji (very small body, balanced shadows)
  │  ├─ Maribozu (small shadows on both sides)
  │  ├─ Umbrella (strong lower shadow)
  │  └─ Shooting Star (strong upper shadow)
  └─ Returns: Pattern name or '-'

  find_reversals_new(df, price_col=None, min_change_threshold=0.0, 
                     confirmation_periods=3)
  ├─ Identifies peaks and troughs in price/MACD
  ├─ Ensures alternate peaks/troughs (no consecutive)
  └─ Returns: DataFrame with reversal columns

  analyze(stock)
  ├─ Main calculation function for all indicators:
  │
  │  1. RSI (14-period) with EMA smoothing (20-period)
  │
  │  2. Moving Averages:
  │     ├─ SMA: 20, 50, 200 period
  │     └─ EMA: 20, 50, 200 period
  │
  │  3. Stochastic Oscillator:
  │     ├─ %K with smoothing
  │     ├─ %D (smoothed %K)
  │     └─ Signals when both < 20 (oversold) or > 80 (overbought)
  │
  │  4. MACD (12, 26, 9):
  │     ├─ MACD line, signal line, histogram
  │     └─ Crossover detection (trough/peak)
  │
  │  5. Combined Signals:
  │     ├─ SMA downtrend + stochastic oversold
  │     └─ SMA uptrend + MACD above signal
  │
  │  6. Knoxville Pattern (last 1 year):
  │     ├─ Bullish: Price falling, momentum rising, RSI < min_rsi
  │     ├─ Bearish: Price rising, momentum falling, RSI > max_rsi
  │     └─ Splits data into recent (1 yr) and older
  │
  │  7. MACD Peaks/Troughs Detection:
  │     └─ Finds reversals in MACD for recent data
  │
  └─ Returns: DataFrame with all calculated indicators

  class CalculationManager:
  └─ calculate() - Main entry point
     Iterates all stocks, calls analyze(), saves results

Output Columns (examples):
    ├─ Standard OHLCV: open, high, low, close, volume, datetime
    ├─ All indicators: rsi, rsi_ema, momentum, sma20-200, ema20-200
    ├─ Stochastic: %K, %K Smoothed, %D, stochastic_low, stochastic_high
    ├─ MACD: MACD_12_26_9, MACDs_12_26_9, MACDh_12_26_9, crossover
    ├─ Signals: uptrend, downtrend, sma_down_stochastic_low, sma_up_macd_high
    ├─ Patterns: MARIBOZU, is_reversal, reversal_type, price_direction
    └─ Combined: candle_color

Usage:
    python calculate_indicators.py

Output:
    Saves to: data_calculated/{code}.csv


================================================================================
COMMON CODE PATTERNS EXTRACTED TO UTIL.PY
================================================================================

1. ENVIRONMENT CONFIGURATION
   Before: Duplicate code in both files with separate env checks
   After:  Single get_environment_config() function
   Files affected: get_data_yfinance.py, calculate_indicators.py

2. DATE CONVERSION
   Before: Separate convert_date() functions with different logic
   After:  Dedicated functions for each use case
           - convert_date_from_datetime_col() for yfinance data
           - convert_date_from_string_col() for calculated data
   Files affected: get_data_yfinance.py, calculate_indicators.py

3. FILE I/O
   Before: Inline pd.read_csv(), DataFrame.to_csv() calls
   After:  Centralized load_csv_file(), save_data_to_csv()
           - Proper encoding handling
           - Directory creation
           - Path handling
   Files affected: get_data_yfinance.py, calculate_indicators.py

4. FILE MANAGEMENT
   Before: Backup logic only in get_data_yfinance.py
   After:  Reusable backup_existing_file() function
   Files affected: get_data_yfinance.py

5. DATA FILTERING
   Before: Duplicate date range filtering logic
   After:  filter_data_by_date_range(), split_data_by_date_range()
   Files affected: calculate_indicators.py (Knoxville calculation)

6. DATA TRANSFORMATION
   Before: Inline df.iloc[::-1] operations
   After:  reverse_dataframe(), concatenate_dataframes()
   Files affected: get_data_yfinance.py, calculate_indicators.py


================================================================================
BENEFITS OF REFACTORING
================================================================================

1. Code Reusability
   - Utility functions can be used by new modules without duplication
   - Single source of truth for common operations

2. Maintainability
   - Changes to file I/O logic only need to be made in one place
   - Environment configuration centralized
   - Date conversion logic easy to update

3. Testing
   - Utility functions can be unit tested independently
   - Core business logic (analyze, DataManager) separated from utilities

4. Documentation
   - Each function has clear docstrings with parameters and returns
   - Module-level documentation in each file
   - This architectural overview document

5. Consistency
   - All modules use same date handling
   - Consistent error handling and directory creation
   - Uniform file I/O patterns

6. Scalability
   - Easy to add new modules that use same utilities
   - Environment configuration works for local, AWS Lambda, Docker, etc.


================================================================================
DATA FILES & DIRECTORY STRUCTURE
================================================================================

Local Development:
    data_yfinance/               # Stock price data from yfinance
        ├─ AAPL.csv
        ├─ GOOGL.csv
        └─ ...
    
    data_calculated/             # Calculated indicators
        ├─ AAPL.csv
        ├─ GOOGL.csv
        └─ ...
    
    backup/                      # Original source CSVs (reference only)
        ├─ codes_master.csv
        ├─ portfolio.csv
        ├─ trades.csv
        └─ ...

AWS Lambda / Docker:
    DATA_FOLDER=/tmp/
        ├─ data_yfinance/
        └─ data_calculated/


================================================================================
USAGE EXAMPLES
================================================================================

1. Fetch Latest Stock Price Data:
    python get_data_yfinance.py

2. Calculate Indicators:
    python calculate_indicators.py

3. Use in Other Modules:
    from util import load_stock_data_file, save_data_to_csv, get_environment_config
    from get_data_yfinance import DataManager as PriceDataManager
    from calculate_indicators import CalculationManager


================================================================================
MIGRATION NOTES
================================================================================

If adding new modules to the application:

1. Import utilities from util.py:
    from util import (
        get_environment_config,
        load_stock_data_file,
        save_data_to_csv,
        # ... other functions as needed
    )

2. Use get_environment_config() for paths:
    env_config = get_environment_config()
    data_folder = env_config['data_yfinance_folder']

3. Use utility functions for common operations:
    - File I/O: load_csv_file(), save_data_to_csv()
    - Date handling: convert_date_from_string_col(), get_date_threshold()
    - Data transformation: reverse_dataframe(), filter_data_by_date_range()

4. Store stock codes in database (stocks_master table):
    conn = get_connection()
    stocks = conn.execute("SELECT code FROM stocks_master").fetchall()
    
5. Add module-level docstring explaining:
    - Purpose of the module
    - Data flow (inputs/outputs)
    - Key functions
    - Dependencies
    - Usage examples


================================================================================
END OF DOCUMENTATION
================================================================================
"""

# This file serves as architecture documentation.
# For functional code, see: util.py, get_data_yfinance.py, calculate_indicators.py
