"""
Module for fetching and managing yfinance stock price data.

This module:
- Fetches historical stock price data from Yahoo Finance using yfinance API
- Stores data in CSV files organized by stock code
- Supports both full data pull and incremental refresh
- Adds technical indicators (beta, PE ratios, etc.) to the data
- Reads stock codes from the database (stocks_master table)

Author: Trading Application
Date: 2026
"""

import os
import yfinance as yf
import pandas as pd
from datetime import datetime

from util import (
    get_environment_config,
    get_all_stock_codes,
    convert_date_from_datetime_col,
    save_data_to_csv,
    backup_existing_file,
    ensure_directory_exists,
    get_latest_file_date,
)

# Get environment-based configuration
env_config = get_environment_config()
profile = env_config['profile']
data_folder = env_config['data_yfinance_folder']  


# ============================================================================
# Helper Functions
# ============================================================================

def get_last_date_saved(stock_code):
    """
    Get the latest date available in saved stock data file.
    
    Parameters:
    -----------
    stock_code : str
        Stock code (used as filename)
    
    Returns:
    --------
    str
        Latest date from file, or empty string if file doesn't exist or is empty
    """
    filename = os.path.join(data_folder, f"{stock_code}.csv")
    try:
        return get_latest_file_date(filename, 'datetime')
    except Exception:
        return ''

def pull_stock_data(code, pull_data_for):
    """
    Fetch historical stock price data from Yahoo Finance.
    
    Parameters:
    -----------
    code : str
        Stock code
    pull_data_for : str
        Period for data pull (e.g., 'max', '1y', '6mo')
    
    Returns:
    --------
    pandas.DataFrame
        Historical price data with additional technical indicators
    """
    # Adjust ticker code for special indices
    if code in ('SBISENSEX.BO', 'UNITDSPR.BO'):
        ticker_code = code
    else:
        ticker_code = f"{code}.NS"
    
    ticker = yf.Ticker(ticker_code)
    
    # Fetch historical data
    hist = ticker.history(period=pull_data_for)
    hist.reset_index(inplace=True)
    
    # Rename columns to lowercase
    hist = hist.rename(columns={
        'High': 'high',
        'Low': 'low',
        'Open': 'open',
        'Close': 'close',
        'Volume': 'volume',
        'Dividends': 'dividends',
        'Stock Splits': 'stock_splits'
    })
    
    # Convert date to ISO format string
    hist['datetime'] = hist.apply(convert_date_from_datetime_col, axis=1, args=('Date',))
    
    # Reverse to get dates in descending order (latest first)
    hist = hist.iloc[::-1]
    
    '''
    # Initialize technical indicator columns (populated from ticker.info)
    hist['beta'] = ''
    hist['trailingPE'] = ''
    hist['forwardPE'] = ''
    hist['priceToBook'] = ''
    hist['debtToEquity'] = ''
    hist['returnOnEquity'] = ''
    
    # Fetch ticker info and populate latest row with indicators
    info = ticker.info
    ind = len(hist) - 1
    
    if 'beta' in info:
        hist.loc[ind, 'beta'] = str(info['beta'])
    if 'trailingPE' in info:
        hist.loc[ind, 'trailingPE'] = str(info['trailingPE'])
    if 'forwardPE' in info:
        hist.loc[ind, 'forwardPE'] = str(info['forwardPE'])
    if 'priceToBook' in info:
        hist.loc[ind, 'priceToBook'] = str(info['priceToBook'])
    if 'debtToEquity' in info:
        hist.loc[ind, 'debtToEquity'] = str(info['debtToEquity'])
    if 'returnOnEquity' in info:
        hist.loc[ind, 'returnOnEquity'] = str(info['returnOnEquity'])
    
    '''

    return hist    

def get_full_stock_data(code, pull_data_for):
    """
    Fetch full historical data and save to CSV file.
    
    Overwrites existing data with freshly pulled data. Creates backup of old file if exists.
    
    Parameters:
    -----------
    code : str
        Stock code
    pull_data_for : str
        Period for data pull (e.g., 'max', '1y')
    
    Returns:
    --------
    pandas.DataFrame
        Historical price data saved to file
    """
    hist = pull_stock_data(code, pull_data_for)
    hist = hist.drop('Date', axis=1)
    
    filename = os.path.join(data_folder, f"{code}.csv")
    
    # Backup existing file if it exists
    backup_file = backup_existing_file(filename)
    if backup_file:
        print(f"{code}: file {filename} already exists, renamed to {backup_file}")
    
    # Save data to CSV
    save_data_to_csv(hist, filename)
    print(f"{code}: data saved in file {filename}")
    
    return hist  

def refresh_stock_data(code, pull_data_for):
    """
    Incrementally refresh stock data by fetching only new records.
    
    Fetches data for the period, filters to keep only new records (after last saved date),
    and appends to existing file.
    
    Parameters:
    -----------
    code : str
        Stock code
    pull_data_for : str
        Period for data pull (e.g., '1y', '6mo')
    
    Returns:
    --------
    pandas.DataFrame or None
        Merged historical and new data if new records found, None otherwise
    """
    data_available_upto = get_last_date_saved(code)
    
    hist = pull_stock_data(code, pull_data_for)
    
    # Filter to keep only new records
    hist = hist.loc[hist['Date'] > data_available_upto]
    hist = hist.drop('Date', axis=1)
    
    if len(hist) > 0:
        filename = os.path.join(data_folder, f"{code}.csv")
        
        # Load existing records and merge
        existing = pd.read_csv(filename)
        merged = pd.concat([hist, existing], ignore_index=True)
        
        # Save merged data
        save_data_to_csv(merged, filename)
        print(f"{code}: data refreshed in file {filename}")
        
        return merged
    else:
        print(f"{code}: No new records after {data_available_upto}")
        return None
    


# ============================================================================
# main Data Manager
# ============================================================================

class DataManager:
    """
    Manager class for fetching and maintaining stock price data from Yahoo Finance.
    
    Reads stock codes from the database (stocks_master table) and fetches
    historical price data for each stock. Supports both full data pull and
    incremental refresh based on profile setting.
    
    Attributes:
    -----------
    profile : str
        Environment profile ('local' = incremental refresh, other = full pull)
    """

    def get_data(self):
        """
        Fetch price data for all stocks in the database.
        
        Iterates through all stocks in stocks_master table and:
        - In 'local' profile: Incrementally refreshes existing data
        - In other profiles: Pulls full historical data
        
        Handles errors per stock and continues processing.
        """
        print('Getting Data for all stocks')
        
        # Ensure data folder exists
        ensure_directory_exists(data_folder)
        
        # Get all stocks from database
        stocks = get_all_stock_codes()
        
        count = 0

        # Fetch data for each stock
        for stock in stocks:
            code = stock['code']
            pull_data_for = "max"  # Default to max historical data
            
            try:
                if profile != 'local':
                    hist = get_full_stock_data(code, pull_data_for)
                else:
                    hist = refresh_stock_data(code, pull_data_for)
            except Exception as e:
                print(f'Error while getting data for {code}: {str(e)}')

            count += 1
            #if count > 1:
            #    break

        print('Done')


if __name__ == "__main__":
    """
    Main entry point for fetching stock price data.
    
    Usage:
        python get_data_yfinance.py
    
    Environment Variables:
        PROFILE: 'local' for incremental refresh, other values for full pull
        DATA_FOLDER: Base folder for data (useful for AWS Lambda, default '/tmp')
    """
    print("## Getting stock data")
    print('-------------------------------')
    
    dataMgr = DataManager()
    dataMgr.get_data()
    
    print('Done')