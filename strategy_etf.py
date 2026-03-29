import os 
import datetime
import pandas as pd
from datetime import date, datetime, timedelta
#import numpy as np
from util import get_portfolio_record, load_data_from_file, get_high_low, percent_diff, filter_records, one_year_return, convert_date, write_recommendations

from strategy_rsi import check_rsi_divergence

porfilio_name = 'ETF'

def add_last_high(df, n, period):
    last_high = []
    last_high_date = []
    for i in range(len(df)):
        if i + period > len(df):
            last_high.append(None)
            last_high_date.append(None)
        else:
            window = df.iloc[i+1:i+1+period]
            sorted_window = window.sort_values('close', ascending=False)
            if n <= len(sorted_window):
                nth_high_value = sorted_window.iloc[n-1]['close']
                nth_high_date = sorted_window.iloc[n-1]['day']
                last_high.append(nth_high_value)
                last_high_date.append(nth_high_date)
            else:
                last_high.append(None)
                last_high_date.append(None)
    df['last_high'] = last_high
    df['last_high_date'] = last_high_date
    return df

### Start: method to check buy signals ###
def check_buy_conditions_etf(stock, name, stock_type, category, portfolio, calculated_data_folder):
    print('Checking Buy conditions for '+stock+ '  '+str(stock_type)+ '  '+str(category))

    numOfYears = 1
    PERIOD_TO_CHECK = 5 # How many days to check for i.e. looks within last 5 days
    RSI_DIP = 10        # Difference between RSI and RSI_EMA
    TARGET_DROP = 0.95  # What should be drop from latest high 
    period=22           # period (days) to look for latest high 
    n=2                 # n-th highest value within last 'period' days should be taken as latest_high

    investments = portfolio[(portfolio['PORTFOLIO_NAME'] == 'ETF') & (portfolio['CODE']==stock) & (portfolio['INVESTED']=='Y')]
    #print(investments)

    stock_data_calculated = calculated_data_folder + stock + '.csv'
    records = load_data_from_file(stock_data_calculated)

    buy_signals = []

    records['rsi_gap'] =  records['rsi_ema'] - records['rsi']
    
    #last_close = records['close'][0]
    #print(len(investments))
    
    if len(investments) > 0:
        #print(f"Already invested in {stock}")
        #print(investments)
        
        ## Sort the investments records in Ascending order, so that the first BUY is at top
        investments = investments.sort_values('BUYDATE', ascending=True)
        investments = investments.reset_index(drop=True)

        original_strategy = investments['STRATEGY'][0]    
        original_buy_price = float(investments['PRICE'][0])    
        original_buy_date = investments['BUYDATE'][0]    
        #print(type(original_buy_price))
        DROP_AVG_BUY = 1 - len(investments) * 0.05  ## For each buy, buy again when price falls further 5%
        #print(type(DROP_AVG_BUY) )
        for idx, row in records.iterrows():
            if idx < PERIOD_TO_CHECK:  
                #print(f"{row['close'] <= original_buy_price * DROP_AVG_BUY}")
                if (row['close'] <= original_buy_price * DROP_AVG_BUY) :
                    signal = 'AVG_' + str(DROP_AVG_BUY) + '_' + original_strategy
                    if idx == 0:
                        signal = signal + '_TODAY'    
                    signal_summary =  f"Bought @ {'%.2f' % original_buy_price} on {original_buy_date}"     
                    buy_signals.append(
                        {"stock": stock, "name": stock, "type": stock_type, "category": category,
                        "signal": signal, "signal_summary": signal_summary,
                        "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % records['close'][0] 
                        })
                    break;
            
    else:
        #print(f"No investment in {stock}")
        
        ## Strategy 1. Check if price fell more than 5% from last high 
        # Last hihgh = second highest close in the preceeding 22 days (i.e. 1 month)
        records = add_last_high(records, n, period) 
        
        for idx, row in records.iterrows():
            if idx < PERIOD_TO_CHECK: 
                #print(str(idx)+ ' ' + str(row['day'])+'  '+ str(row['last_high'])+'  '+ str(row['last_high_date'])[:10])
                 
                if (row['close'] <= row['last_high'] * TARGET_DROP):
                    
                    signal = '5%_DROP_BUY'
                    if idx == 0:
                        signal = signal + '_TODAY'    
                    signal_summary = f"last_high {'%.2f' % row['last_high']} on {str(row['last_high_date'])[:10]}"      
                    buy_signals.append(
                        {"stock": stock, "name": stock, "type": stock_type, "category": category,
                        "signal": signal, "signal_summary": signal_summary,
                        "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % records['close'][0] 
                        })
                    break;

        ## Strategy 2. Check if price fell below SMA or EMA 200
        # Check if price is below SMA200/EMA200 or SMA20/EMA20 is below SMA200/EMA200        
        for idx, row in records.iterrows():
            signal = None
            if idx < PERIOD_TO_CHECK:  
                #print(str(idx)+ ' ' + str(row['day'])+'  '+ str(row['last_high'])+'  '+ str(row['last_high_date'])[:10])
                if (row['close'] < row['sma200']):
                    signal = 'BELOW_SMA200'
                elif (row['close'] < row['ema200']):
                    signal = 'BELOW_SMA200'
                elif (row['sma20'] < row['sma200']):
                    signal = 'SMA20_BELOW_200'
                elif (row['ema20'] <= row['ema200']):
                    signal = 'EMA20_BELOW_200'
                
                if signal is not None:
                    if idx == 0:
                        signal = signal + '_TODAY'    
                    signal_summary = f"close {'%.2f' % row['sma20']} on {str(row['day'])[:10]} :: sma20/200/ema20/200: {'%.2f' % row['sma20']} / {'%.2f' % row['sma200']} / {'%.2f' % row['ema20']} / {'%.2f' % row['ema200']}"      
                    buy_signals.append(
                        {"stock": stock, "name": stock, "type": stock_type, "category": category,
                        "signal": signal, "signal_summary": signal_summary,
                        "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % records['close'][0] 
                        })
                    break;
                
        ## Strategy 3. Check RSI and RSI_EMA gap
        # If RSI is significantly (10 points) below RSI_EMA and starts to rise, then it's a buy signal         
        for idx, row in records.iterrows():       
            if idx < PERIOD_TO_CHECK:  
                prev_row = records.iloc[idx - 1]
                prev_prev_row = records.iloc[idx - 2] 
                #print(str(idx)+ ' ' + str(row['day'])+'  '+ str(prev_row['rsi_gap'])+ '  '+ str(row['last_high'])+'  '+ str(row['last_high_date']))
                
                if (prev_row['rsi_gap'] > RSI_DIP) and (prev_row['rsi_gap'] > row['rsi_gap']) and (prev_row['rsi_gap'] > prev_prev_row['rsi_gap']):
                    signal = 'RSI_MA_DIFF_BUY'
                    print(signal)
                    if idx == 0:
                        signal = signal + '_TODAY'    
                    signal_summary = 'RSIEMA '+ str('%.2f' % prev_row['rsi_ema'])+', RSI '+  str('%.2f' % prev_row['rsi']) + 'close '+ str('%.2f' % prev_row['close']) + ' on '+ str(prev_row['day'])[:10]     
                    buy_signals.append(
                        {"stock": stock, "name": stock, "type": stock_type, "category": category,
                        "signal": signal, "signal_summary": signal_summary, 
                        "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % records['close'][0]
                        })
                    break;
    
    ## Strategy 4. Check RSI Divergence signals in Daily timeframe
    
    json_rsi_divergence =  check_rsi_divergence(records, stock, name, stock_type, category)
    #print(json_rsi_divergence)
    if 'signal' in json_rsi_divergence :
        buy_signals.append(json_rsi_divergence)

    return buy_signals

### Start: methods to check sell signals ###
def check_sell_conditions_etf(stock, name, stock_type, category, portfolio, calculated_data_folder):

    print('Checking Sell conditions for '+stock+ '  '+str(stock_type)+ '  '+str(category))

    numOfYears = 1
    PERIOD_TO_CHECK = 5 # How many days to check for i.e. looks within last 5 days
    RSI_DIP = 10        # Difference between RSI and RSI_EMA
    TARGET_DROP = 0.95  # What shouldmbe drop from latest high 
    period=22           # period (days) to look for latest high 
    n=2                 # n-th highest value within last 'period' days should be taken as latest_high

    investments = portfolio[(portfolio['PORTFOLIO_NAME'] == 'ETF') & (portfolio['CODE']==stock) & (portfolio['INVESTED']=='Y')]
    #print(f"Found {len(investments)} investments in {stock}")

    stock_data_calculated = calculated_data_folder + stock + '.csv'
    records = load_data_from_file(stock_data_calculated)
    
    last_close = records['close'][0]

    sell_sigals = []

    records['rsi_gap'] =  records['rsi_ema'] - records['rsi']
           
    ### CHECK SELL SIGNALS
    for idx, inv in investments.iterrows():
        #print(inv)
        if inv['STRATEGY'] == 'RSI_MA_DIFF':

            for idx, row in records.iterrows():  
                if idx < PERIOD_TO_CHECK:
                    #print(str(idx)+ ' ' + str(row['day']))
                    prev_row = records.iloc[idx - 1]
                    prev_prev_row = records.iloc[idx - 2] 
                
                    if (row['rsi_gap'] < 0) and (prev_row['rsi_gap'] < 0) and (prev_prev_row['rsi_gap'] < 0) and (row['rsi_gap'] > prev_row['rsi_gap']) and (prev_row['rsi_gap'] < prev_prev_row['rsi_gap']) : 
                        signal = 'RSI_MA_DIFF_SELL'
                        if idx == 0:
                            signal = signal + '_TODAY' 
                        signal_summary = 'RSIEMA '+ str('%.2f' % prev_row['rsi_ema'])+', RSI '+  str('%.2f' % prev_row['rsi']) +' on '+ str(prev_row['day'])[:10]     
                        sell_sigals.append(
                            {"stock": stock, "name": stock, "type": stock_type, "category": category,
                            "signal": signal, "signal_summary": signal_summary,
                            "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % records['close'][0]
                            })
                        break;    
        

        if  inv['TARGET'] is not None and isinstance(inv['TARGET'], float) and last_close >= inv['TARGET']:
            signal = inv['STRATEGY'] + '_SELL'
            signal_summary = f"Bought {inv['QUANTITY']} @ {'%.2f' % inv['PRICE']} on {inv['BUYDATE']}"
            sell_sigals.append(
                    {"stock": stock, "name": stock, "type": stock_type, "category": category,
                    "signal": signal, "signal_summary": signal_summary,
                    "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % last_close
                    })
              	
    return sell_sigals
### End: methods to check sell signals ###