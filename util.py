"""
Shared utility module for trading data analysis and indicator calculation.

This module provides common utilities used across multiple trading modules:
- Environment and path configuration
- Data file I/O operations
- Date/time conversions
- File backup and management utilities
- Database operations helpers

Author: Trading Application
Date: 2026
"""

import os
import pandas as pd
from datetime import datetime, timedelta

from db import get_connection

# ============================================================================
# Environment Configuration
# ============================================================================

def get_environment_config():
    """
    Get environment-based configuration for profile and data folders.
    
    Returns:
    --------
    dict
        Configuration dictionary with keys:
        - 'profile': 'local' or environment value
        - 'base_data_folder': Base path for data files
        - 'data_yfinance_folder': Path for yfinance data
        - 'calculated_data_folder': Path for calculated indicators
    """
    profile = 'local'
    base_data_folder = ''
    
    if 'PROFILE' in os.environ and os.environ['PROFILE'] != 'local':
        profile = os.environ['PROFILE']
        if 'DATA_FOLDER' in os.environ and os.environ['DATA_FOLDER']:
            base_data_folder = os.environ['DATA_FOLDER']
    
    data_yfinance_folder = os.path.join(base_data_folder, 'data_yfinance') if base_data_folder else 'data_yfinance'
    calculated_data_folder = os.path.join(base_data_folder, 'data_calculated') if base_data_folder else 'data_calculated'
    
    return {
        'profile': profile,
        'base_data_folder': base_data_folder,
        'data_yfinance_folder': data_yfinance_folder,
        'calculated_data_folder': calculated_data_folder,
    }

# ============================================================================
# Get All Stock Code
# ============================================================================
def get_all_stock_codes():
    # Get all stocks from database
    conn = get_connection()
    stocks = conn.execute("SELECT code FROM stocks_master ORDER BY code").fetchall()
    conn.close()
    return stocks

# ============================================================================
# Date/Time Conversion Utilities
# ============================================================================

def convert_date_from_datetime_col(row, col_name='Date'):
    """
    Convert datetime column to ISO format string (YYYY-MM-DD HH:MM:SS).
    Used for yfinance data conversion.
    
    Parameters:
    -----------
    row : pandas.Series
        Row containing datetime column
    col_name : str, default='Date'
        Name of the datetime column
    
    Returns:
    --------
    str
        ISO format string (first 19 chars: YYYY-MM-DD HH:MM:SS)
    """
    return str(row[col_name])[:19]


def convert_date_from_string_col(row, col_name='datetime'):
    """
    Convert string datetime column (YYYY-MM-DD format) to datetime object.
    Used for calculated indicators data.
    
    Parameters:
    -----------
    row : pandas.Series
        Row containing datetime string column
    col_name : str, default='datetime'
        Name of the datetime string column
    
    Returns:
    --------
    datetime
        Parsed datetime object
    """
    try:
        return datetime.strptime(row[col_name][:10], '%Y-%m-%d')
    except (ValueError, TypeError):
        return None


def get_date_threshold(num_of_years=1):
    """
    Calculate a date threshold (from_date) based on number of years back from today.
    
    Parameters:
    -----------
    num_of_years : int, default=1
        Number of years to go back from today
    
    Returns:
    --------
    datetime
        Date threshold (today - num_of_years)
    """
    today = datetime.now()
    return today - timedelta(days=365 * num_of_years)


# ============================================================================
# File I/O Utilities
# ============================================================================

def load_csv_file(filepath):
    """
    Load CSV file with proper encoding and error handling.
    
    Parameters:
    -----------
    filepath : str
        Full path to CSV file
    
    Returns:
    --------
    pandas.DataFrame
        Loaded DataFrame
    
    Raises:
    -------
    FileNotFoundError
        If file does not exist
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")
    
    return pd.read_csv(filepath, encoding='utf-8')


def load_stock_data_file(stock_code, data_folder):
    """
    Load stock price data CSV file by stock code.
    
    Parameters:
    -----------
    stock_code : str
        Stock code (used as filename base)
    data_folder : str
        Folder containing stock data files
    
    Returns:
    --------
    pandas.DataFrame
        Stock data DataFrame
    
    Raises:
    -------
    FileNotFoundError
        If stock data file does not exist
    """
    filename = os.path.join(data_folder, f"{stock_code}.csv")
    return load_csv_file(filename)


def save_data_to_csv(df, filepath, index=False, encoding='utf-8'):
    """
    Save DataFrame to CSV file.
    
    Parameters:
    -----------
    df : pandas.DataFrame
        DataFrame to save
    filepath : str
        Full path where to save the file
    index : bool, default=False
        Whether to write index
    encoding : str, default='utf-8'
        Encoding for the file
    
    Returns:
    --------
    None
    """
    # Ensure directory exists
    directory = os.path.dirname(filepath)
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)
    
    df.to_csv(filepath, sep=',', index=index, encoding=encoding)


# ============================================================================
# File Management Utilities
# ============================================================================

def backup_existing_file(filepath):
    """
    Create backup of existing file by renaming with timestamp.
    
    Parameters:
    -----------
    filepath : str
        Full path to file to backup
    
    Returns:
    --------
    str or None
        Path to backup file if created, None if file doesn't exist
    
    Example:
    --------
    >>> backup_file = backup_existing_file('data/stock.csv')
    >>> # Creates 'data/stock_backup_20260329.csv'
    """
    if not os.path.exists(filepath):
        return None
    
    directory = os.path.dirname(filepath)
    basename = os.path.basename(filepath)
    name_parts = os.path.splitext(basename)
    
    timestamp = datetime.now().strftime('%Y%m%d')
    backup_filename = f"{name_parts[0]}_backup_{timestamp}{name_parts[1]}"
    backup_filepath = os.path.join(directory, backup_filename)
    
    # Remove old backup if exists
    if os.path.exists(backup_filepath):
        os.remove(backup_filepath)
    
    # Rename current file to backup
    os.rename(filepath, backup_filepath)
    
    return backup_filepath


def ensure_directory_exists(directory):
    """
    Ensure directory exists, create if it doesn't.
    
    Parameters:
    -----------
    directory : str
        Directory path
    
    Returns:
    --------
    bool
        True if directory exists or was created
    """
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)
    return True


def get_latest_file_date(filepath, date_column='datetime'):
    """
    Get the most recent date from a data file.
    
    Parameters:
    -----------
    filepath : str
        Path to data file
    date_column : str, default='datetime'
        Name of datetime column
    
    Returns:
    --------
    str or None
        Latest date string if found, empty string if file is empty
    
    Raises:
    -------
    FileNotFoundError
        If file does not exist
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")
    
    try:
        df = pd.read_csv(filepath)
        if len(df) > 0 and date_column in df.columns:
            return df[date_column].iloc[0]
        return ''
    except Exception as e:
        return ''


# ============================================================================
# Data Filtering Utilities
# ============================================================================

def filter_data_by_date_range(df, date_column, num_of_years=1):
    """
    Filter DataFrame to keep only records from last N years.
    
    Parameters:
    -----------
    df : pandas.DataFrame
        DataFrame with datetime column
    date_column : str
        Name of the datetime/date column
    num_of_years : int, default=1
        Number of years to keep data for
    
    Returns:
    --------
    pandas.DataFrame
        Filtered DataFrame with records >= from_date
    """
    df = df.copy()
    from_date = get_date_threshold(num_of_years)
    
    # Convert date column to datetime if it's string
    if pd.api.types.is_string_dtype(df[date_column]):
        df['_parsed_date'] = df.apply(
            lambda row: convert_date_from_string_col(row, date_column),
            axis=1
        )
        df = df.loc[df['_parsed_date'] > from_date]
        df = df.drop('_parsed_date', axis=1)
    else:
        df = df.loc[df[date_column] > from_date]
    
    return df


def split_data_by_date_range(df, date_column, num_of_years=1):
    """
    Split DataFrame into recent and older records based on date range.
    
    Parameters:
    -----------
    df : pandas.DataFrame
        DataFrame with datetime column
    date_column : str
        Name of the datetime/date column
    num_of_years : int, default=1
        Number of years to use as split threshold
    
    Returns:
    --------
    tuple
        (recent_df, older_df) - DataFrames split by date threshold
    """
    df = df.copy()
    from_date = get_date_threshold(num_of_years)
    
    # Convert date column to datetime if it's string
    if pd.api.types.is_string_dtype(df[date_column]):
        df['_parsed_date'] = df.apply(
            lambda row: convert_date_from_string_col(row, date_column),
            axis=1
        )
        recent = df.loc[df['_parsed_date'] > from_date]
        older = df.loc[df['_parsed_date'] <= from_date]
        recent = recent.drop('_parsed_date', axis=1)
        older = older.drop('_parsed_date', axis=1)
    else:
        recent = df.loc[df[date_column] > from_date]
        older = df.loc[df[date_column] <= from_date]
    
    return recent, older


# ============================================================================
# Data Transformation Utilities
# ============================================================================

def reverse_dataframe(df, reset_index=False):
    """
    Reverse row order of DataFrame.
    
    Parameters:
    -----------
    df : pandas.DataFrame
        DataFrame to reverse
    reset_index : bool, default=False
        Whether to reset index after reversing
    
    Returns:
    --------
    pandas.DataFrame
        Reversed DataFrame
    """
    result = df.iloc[::-1]
    if reset_index:
        result = result.reset_index(drop=True)
    return result


def concatenate_dataframes(df_list, ignore_index=True):
    """
    Concatenate multiple DataFrames with proper handling.
    
    Parameters:
    -----------
    df_list : list
        List of DataFrames to concatenate
    ignore_index : bool, default=True
        Whether to ignore and reset index
    
    Returns:
    --------
    pandas.DataFrame
        Concatenated DataFrame
    """
    return pd.concat(df_list, ignore_index=ignore_index)


def convert_date(row):
    return datetime.strptime(row['datetime'][:10], '%Y-%m-%d')

def filter_records(df, numOfYears):
    today = datetime.now()
    from_date = today - timedelta(days=365 * numOfYears)
    # print(from_date)
    df['day'] = df.apply(convert_date, axis=1)
    df = df.loc[df['day'] > from_date]
    return df



# ============================================================================
# Summarize trades into a consolidated summary DataFrame
# ============================================================================

def get_trade_summary(stock, stock_type, paired_df):    
    if paired_df.empty:
        return {
            'stock': stock,
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'win_rate_pct': 0,
            'total_profit_loss': 0,
            'avg_profit_loss': 0,
            'avg_profit_loss_pct': 0,
            'max_profit': 0,
            'max_loss': 0,
            'avg_holding_days': 0,
            'max_dip': 0
        }
    
    total_trades = len(paired_df)
    winning_trades = len(paired_df[paired_df['profit_loss'] > 0])
    losing_trades = len(paired_df[paired_df['profit_loss'] < 0])
    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
    
    summary = {
        'stock': stock,
        'total_trades': total_trades,
        'winning_trades': winning_trades,
        'losing_trades': losing_trades,
        'win_rate_pct': round(win_rate, 2),
        'total_profit_loss': round(paired_df['profit_loss'].sum(), 2),
        'avg_profit_loss': round(paired_df['profit_loss'].mean(), 2),
        'avg_profit_loss_pct': round(paired_df['profit_loss_pct'].mean(), 2),
        'max_profit': round(paired_df['profit_loss'].max(), 2),
        'min_profit': round(paired_df['profit_loss'].min(), 2),
        'max_dip': round(paired_df['max_dip'].min(), 2)
    }
    
    # Add holding days summary if available
    if 'holding_days' in paired_df.columns and not paired_df.empty:
        valid_holding_days = paired_df['holding_days'].dropna()
        if not valid_holding_days.empty:
            summary['avg_holding_days'] = round(valid_holding_days.mean(), 1)
            summary['max_holding_days'] = round(valid_holding_days.max(), 1)
        else:
            summary['avg_holding_days'] = None
            summary['max_holding_days'] = None
            
    else:
        summary['avg_holding_days'] = None
        summary['max_holding_days'] = None

    df_trade_summary = pd.DataFrame(summary, index=[0])
    return df_trade_summary    

