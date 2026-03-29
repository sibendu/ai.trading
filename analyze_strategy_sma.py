"""
SMA Crossover Trading Strategy Backtest

This module implements a simple SMA crossover strategy using pre-calculated indicators:
- BUY: When 50-day SMA crosses above 200-day SMA (entry at next day open price)
- SELL: When price reaches 10% above buying price (exit at high of the day)
- STOP LOSS: When price hits 5% below buying price (exit at low of the day)

Assumes SMA values (20, 50, 200) are already calculated in the dataframe.
Total investment: ₹100,000 per stock.

Author: Trading Application
Date: 2026
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime

from util import get_environment_config, load_stock_data_file


# Get environment-based configuration
env_config = get_environment_config()
calculated_data_folder = env_config['calculated_data_folder']

# Strategy Parameters
INITIAL_CAPITAL = 100000  # ₹100,000
TAKE_PROFIT_PCT = 0.10    # 10% profit target
STOP_LOSS_PCT = 0.05      # 5% stop loss

# Output folder
RESULTS_FOLDER = 'strategy_results'


class SMACrossoverStrategy:
    """
    SMA Crossover strategy backtest engine.
    
    Uses pre-calculated SMAs (sma_50, sma_200) from the dataframe.
    Backtests strategy and records all trades with P&L details.
    """
    
    def __init__(self, stock):
        """
        Initialize strategy analyzer.
        
        Parameters:
        -----------
        stock : str
            Stock code to analyze
        """
        self.stock = stock
        self.df = None
        self.current_position = None
        self.trades = []
    
    def load_data(self):
        """
        Load stock data with pre-calculated indicators.
        
        Expected columns: datetime, open, high, low, close, sma_20, sma_50, sma_200
        """
        self.df = load_stock_data_file(self.stock, calculated_data_folder)
        
        # Reverse to oldest first (ascending dates)
        self.df = self.df.iloc[::-1].reset_index(drop=True)
        
        # Convert datetime string to datetime object
        self.df['date'] = pd.to_datetime(self.df['datetime'].str[:10])
        
        # Check required columns
        required_cols = ['datetime', 'open', 'high', 'low', 'close', 'sma50', 'sma200']
        missing = [c for c in required_cols if c not in self.df.columns]
        if missing:
            raise ValueError(f"Missing columns: {missing}")
        
        print(f"✓ Loaded {len(self.df)} rows for {self.stock}")
        print(f"  Date range: {self.df['datetime'].iloc[0]} to {self.df['datetime'].iloc[-1]}")
    
    def identify_signals(self):
        """
        Identify buy signals where 50 SMA crosses above 200 SMA.
        
        Adds 'buy_signal' column to dataframe (True where crossover occurs).
        """
        self.df['buy_signal'] = False
        
        for i in range(1, len(self.df)):
            sma50_prev = self.df['sma50'].iloc[i-1]
            sma50_curr = self.df['sma50'].iloc[i]
            sma200_prev = self.df['sma200'].iloc[i-1]
            sma200_curr = self.df['sma200'].iloc[i]
            
            # Check if all values are valid (not NaN)
            if (pd.notna(sma50_prev) and pd.notna(sma50_curr) and 
                pd.notna(sma200_prev) and pd.notna(sma200_curr)):
                
                # Crossover: prev(50 < 200) AND curr(50 > 200)
                if sma50_prev < sma200_prev and sma50_curr > sma200_curr:
                    self.df.loc[i, 'buy_signal'] = True
        
        signal_count = self.df['buy_signal'].sum()
        print(f"✓ Found {signal_count} buy signals (50 SMA crossing above 200 SMA)")
    
    def backtest(self):
        """
        Run backtest by simulating trades.
        
        For each row:
        - If active position: check exit conditions (TP or SL)
        - If buy signal and no position: open new position at next day open
        """
        print("\n--- Running Backtest ---")
        
        for i in range(len(self.df)):
            row = self.df.iloc[i]
            
            # Check exit conditions for active position
            if self.current_position is not None:
                self._check_exit(i, row)
            
            # Open new position on buy signal (at next day open)
            if not self.current_position and row['buy_signal'] and i + 1 < len(self.df):
                self._open_position(i, row)
        
        # Close any open position at end of data
        if self.current_position is not None:
            last_row = self.df.iloc[-1]
            self._close_position(
                len(self.df) - 1,
                last_row['datetime'],
                last_row['close'],
                'END_OF_DATA'
            )
        
        print(f"✓ Backtest complete: {len(self.trades)} trades executed")
    
    def _open_position(self, signal_idx, signal_row):
        """
        Open a position (BUY) at next day's open price.
        
        Parameters:
        -----------
        signal_idx : int
            Index of signal row
        signal_row : pandas.Series
            Row data where signal detected
        """
        next_idx = signal_idx + 1
        next_row = self.df.iloc[next_idx]
        
        entry_price = next_row['open']
        entry_date = next_row['datetime']
        entry_qty = int(INITIAL_CAPITAL / entry_price)
        entry_cost = entry_qty * entry_price
        
        tp_price = entry_price * (1 + TAKE_PROFIT_PCT)
        sl_price = entry_price * (1 - STOP_LOSS_PCT)
        
        self.current_position = {
            'entry_idx': next_idx,
            'entry_date': entry_date,
            'entry_price': round(entry_price, 2),
            'entry_qty': entry_qty,
            'entry_cost': round(entry_cost, 2),
            'tp_price': round(tp_price, 2),
            'sl_price': round(sl_price, 2),
        }
        
        print(f"\n📊 BUY Signal detected @ {signal_row['datetime']}")
        print(f"   Entry: {entry_date} @ ₹{entry_price:.2f} × {entry_qty} = ₹{entry_cost:,.2f}")
        print(f"   TP: ₹{tp_price:.2f} | SL: ₹{sl_price:.2f}")
    
    def _check_exit(self, current_idx, current_row):
        """
        Check if position should exit based on TP or SL.
        
        Stop loss is checked first (to avoid false TP if both triggered).
        """
        high = current_row['high']
        low = current_row['low']
        
        # Check stop loss first (exit at low price)
        if low <= self.current_position['sl_price']:
            self._close_position(
                current_idx,
                current_row['datetime'],
                self.current_position['sl_price'],
                'STOP_LOSS'
            )
        # Check take profit (exit at high price)
        elif high >= self.current_position['tp_price']:
            self._close_position(
                current_idx,
                current_row['datetime'],
                self.current_position['tp_price'],
                'TAKE_PROFIT'
            )
    
    def _close_position(self, exit_idx, exit_date, exit_price, reason):
        """
        Close position (SELL) and record trade.
        
        Calculates holding period, P&L, and stores trade details.
        """
        entry_date = self.current_position['entry_date']
        entry_price = self.current_position['entry_price']
        entry_qty = self.current_position['entry_qty']
        entry_cost = self.current_position['entry_cost']
        
        exit_proceeds = entry_qty * exit_price
        pnl_abs = exit_proceeds - entry_cost
        pnl_pct = (pnl_abs / entry_cost) * 100
        
        # Calculate holding days
        entry_dt = pd.to_datetime(entry_date[:10])
        exit_dt = pd.to_datetime(exit_date[:10])
        holding_days = (exit_dt - entry_dt).days
        
        # Record trade
        trade = {
            'entry_date': entry_date,
            'entry_price': entry_price,
            'entry_qty': entry_qty,
            'entry_cost': entry_cost,
            'exit_date': exit_date,
            'exit_price': round(exit_price, 2),
            'exit_proceeds': round(exit_proceeds, 2),
            'holding_days': holding_days,
            'pnl_absolute': round(pnl_abs, 2),
            'pnl_percentage': round(pnl_pct, 2),
            'reason': reason,
        }
        
        self.trades.append(trade)
        
        # Print trade result
        sign = '+' if pnl_abs >= 0 else ''
        emoji = '✓' if pnl_abs > 0 else '✗' if pnl_abs < 0 else '—'
        print(f"\n{emoji} SELL @ {exit_date}: {entry_qty} units @ ₹{exit_price:.2f} = ₹{exit_proceeds:,.2f}")
        print(f"   Holding: {holding_days} days | P&L: {sign}₹{pnl_abs:,.2f} ({sign}{pnl_pct:.2f}%) [{reason}]")
        
        self.current_position = None
    
    def generate_report(self):
        """
        Generate and display performance report.
        """
        if not self.trades:
            print("\n⚠ No trades executed.")
            return
        
        df_trades = pd.DataFrame(self.trades)
        
        print("\n" + "="*90)
        print(f" BACKTEST REPORT: {self.stock}")
        print("="*90)
        
        # All trades
        print("\nTRADE HISTORY:")
        print("-"*90)
        for idx, trade in enumerate(self.trades, 1):
            print(f"\nTrade #{idx}")
            print(f"  Entry:      {trade['entry_date']} @ ₹{trade['entry_price']:.2f} × {trade['entry_qty']} = ₹{trade['entry_cost']:,}")
            print(f"  Exit:       {trade['exit_date']} @ ₹{trade['exit_price']:.2f} → ₹{trade['exit_proceeds']:,}")
            print(f"  Holding:    {trade['holding_days']} days")
            sign = '+' if trade['pnl_absolute'] >= 0 else ''
            print(f"  P&L:        {sign}₹{trade['pnl_absolute']:,} ({sign}{trade['pnl_percentage']:.2f}%)")
            print(f"  Exit Reason: {trade['reason']}")
        
        # Summary statistics
        print("\n" + "-"*90)
        print("PERFORMANCE SUMMARY:")
        print("-"*90)
        
        total_trades = len(df_trades)
        winning_trades = len(df_trades[df_trades['pnl_absolute'] > 0])
        losing_trades = len(df_trades[df_trades['pnl_absolute'] < 0])
        breakeven_trades = len(df_trades[df_trades['pnl_absolute'] == 0])
        
        total_pnl = df_trades['pnl_absolute'].sum()
        total_return_pct = (total_pnl / INITIAL_CAPITAL) * 100
        
        print(f"\nTotal Trades:           {total_trades}")
        print(f"Winning Trades:         {winning_trades} ({100*winning_trades/total_trades:.1f}%)")
        print(f"Losing Trades:          {losing_trades} ({100*losing_trades/total_trades:.1f}%)")
        print(f"Breakeven Trades:       {breakeven_trades}")
        
        print(f"\nTotal P&L:              ₹{total_pnl:,.2f} ({total_return_pct:.2f}%)")
        print(f"Final Capital:          ₹{INITIAL_CAPITAL + total_pnl:,.2f}")
        
        if total_trades > 0:
            print(f"\nAvg P&L per Trade:      ₹{df_trades['pnl_absolute'].mean():,.2f}")
            print(f"Avg Holding Days:       {df_trades['holding_days'].mean():.1f}")
            
            if winning_trades > 0:
                print(f"Avg Win (P/L):          ₹{df_trades[df_trades['pnl_absolute'] > 0]['pnl_absolute'].mean():,.2f}")
            if losing_trades > 0:
                print(f"Avg Loss (P/L):         ₹{df_trades[df_trades['pnl_absolute'] < 0]['pnl_absolute'].mean():,.2f}")
            
            print(f"Max Profit:             ₹{df_trades['pnl_absolute'].max():,.2f}")
            print(f"Max Loss:               ₹{df_trades['pnl_absolute'].min():,.2f}")
            
            print(f"\nWin Rate:               {100*winning_trades/total_trades:.1f}%")
        
        print("="*90 + "\n")
        
        return df_trades
    
    def save_trades(self):
        """Save trades to CSV file."""
        if not self.trades:
            return None
        
        os.makedirs(RESULTS_FOLDER, exist_ok=True)
        
        df_trades = pd.DataFrame(self.trades)
        output_file = os.path.join(RESULTS_FOLDER, "sma_trades.csv")
        
        df_trades.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"✓ Results saved: {output_file}\n")
        
        return output_file
    
    def analyze(self):
        """Run complete analysis pipeline."""
        print(f"\n{'='*90}")
        print(f" Analyzing Stock: {self.stock}")
        print(f"{'='*90}")
        
        try:
            # Load data
            self.load_data()
            
            # Identify buy signals
            self.identify_signals()
            
            # Run backtest
            self.backtest()
            
            # Generate report
            df_results = self.generate_report()
            
            # Save results
            self.save_trades()
            
            return df_results
        
        except Exception as e:
            print(f"\n✗ Error analyzing {self.stock}: {str(e)}")
            import traceback
            traceback.print_exc()
            return None


if __name__ == "__main__":
    
    print("="*90)
    print(" SMA CROSSOVER STRATEGY BACKTEST")
    print("="*90)
    print(f"\nStrategy Rules:")
    print(f"  • BUY: 50-day SMA crosses above 200-day SMA (entry at next day open)")
    print(f"  • TAKE PROFIT: 10% above entry (exit at high)")
    print(f"  • STOP LOSS: 5% below entry (exit at low)")
    print(f"  • Capital: ₹{INITIAL_CAPITAL:,}")
    
    stocks = ['3MINDIA', '5PAISA']  # Can add more stocks
    
    for stock in stocks:
        strategy = SMACrossoverStrategy(stock)
        df_results = strategy.analyze()
    
    print('Done')