import os 
import datetime
import pandas as pd
from datetime import date, datetime, timedelta
#import numpy as np
from util import get_portfolio_record, load_data_from_file, get_high_low, percent_diff, filter_records, one_year_return, convert_date, write_recommendations

from strategy_macd import check_macd_divergence

porfilio_name = 'RSI'
AVERAGE_OUT_THRESHOLD = 0.7 # Average Out if further falls by
PROFIT_TARGET = 1.1

def check_buy_average_out(record, stock, name, type, category, price1, buydate_1, target1, price2, buydate_2, target2, fiveyear_high, fiveyear_low, year_high, year_low):

    json = {}

    last_close = record['close'][0]
    last_close_date = record['datetime'][0]
    #print(str(price1)+ '  '+ str(last_close)+ '  '+ str(AVERAGE_OUT_THRESHOLD * price1 >= last_close)+ '   '+ str(price2 == 0))

    if ((AVERAGE_OUT_THRESHOLD * price1 >= last_close) and (price2 == 0)) : # There is only one buy
        #print('Here')
        signal = 'AVG_OUT_RSI'
        oneyr_return = one_year_return(last_close, year_low, year_high)
        json_rsi_buy = {"stock": stock, "name": name, "type": type, "category": category,
                #"signal": signal, 
                "last_close_date": last_close_date[:10], "last_close": '%.2f' % last_close, 
                "signal_summary": '',
                "RSI": '', "oneyr_return": oneyr_return, 
                "year_high": year_high, "year_low": year_low, 
                "fiveyear_high": fiveyear_high, "fiveyear_low": fiveyear_low }

    return json

def check_rsi_divergence(records, stock, name, stock_type, category):
    DAYS_TO_CHECK = 5
    LOOKBACK_PERIOD = 22
    RSI_GAP = 5
    PRICE_GAP_PERCENT = 2
    
    json_rsi_buy = {}

    if len(records) < LOOKBACK_PERIOD + DAYS_TO_CHECK:
        return json_rsi_buy

    ## Strategy. Check RSI Divergence signals in Daily timeframe
    for idx, row in records.iterrows(): 
        
        if idx < DAYS_TO_CHECK and 'signal' not in json_rsi_buy :
            #print(f"{stock} {idx} {row['day']}")
            for k in range(1, LOOKBACK_PERIOD) :
                prev_idx = idx +  k
                prev_row =  records.iloc[prev_idx] 

                #print(f"{idx}-{prev_idx} {prev_row['day']}-{row['day']} {prev_row['close']}-{row['close']} {prev_row['day']}-{row['rsi']} ")
                rsi_diff =  row['rsi'] - prev_row['rsi'] 
                price_diff =  row['close'] - prev_row['close'] 
                price_diff_pct =  price_diff * 100 /  prev_row['close']

                if rsi_diff > RSI_GAP and price_diff_pct < -1 * PRICE_GAP_PERCENT :
                    signal = 'RSI_BULLISH_DIVERGENCE'
                    signal_summary = f"{str(prev_row['day'])[:10]} to {str(row['day'])[:10]}/rsi {'%.2f' % prev_row['rsi']}-{'%.2f' % row['rsi']}/close {'%.2f' % prev_row['close']}-{'%.2f' % row['close']}" 
                    
                    json_rsi_buy = {"stock": stock, "name": stock, "type": stock_type, "category": category,
                        "signal": signal, "signal_summary": signal_summary, 
                        "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % records['close'][0]
                        } 
                    break
                
                if rsi_diff < -1 * RSI_GAP and price_diff_pct > PRICE_GAP_PERCENT :
                    signal = 'RSI_BEARISH_DIVERGENCE'
                    signal_summary = f"{str(prev_row['day'])[:10]} to {str(row['day'])[:10]}/rsi {'%.2f' % prev_row['rsi']}-{'%.2f' % row['rsi']}/close {'%.2f' % prev_row['close']}-{'%.2f' % row['close']}" 
                    
                    json_rsi_buy = {"stock": stock, "name": stock, "type": stock_type, "category": category,
                        "signal": signal, "signal_summary": signal_summary, 
                        "last_close_date": str(records['day'][0])[:10], "last_close": '%.2f' % records['close'][0]
                        }   
                    break

    return json_rsi_buy

def check_rsi(records, stock, name, type, category):

    RSI_DIP = 10
    PERIOD_TO_CHECK = 5

    json_rsi_buy = {}
    json_rsi_sell = {}

    if len(records) < PERIOD_TO_CHECK + 2:
        return json_rsi_buy, json_rsi_sell

    records['rsi_gap'] =  records['rsi_ema'] - records['rsi']

    last_close = records['close'][0]
    last_close_day = str(records['day'][0])[:10]

    for idx, row in records.iterrows():
        
        if idx < PERIOD_TO_CHECK:  # Looks within last 8 days
            #print(str(idx)+ ' ' + str(row['day']) + ' '+last_close_day+ '  '+ str(last_close) )
            prev_row = records.iloc[idx + 1]
            prev_prev_row = records.iloc[idx + 2] 
        
            if (prev_row['rsi_gap'] > RSI_DIP) and (prev_row['rsi_gap'] > row['rsi_gap']) and (prev_row['rsi_gap'] > prev_prev_row['rsi_gap']):
                #print('Buy-'+str(idx)+ ' ' + str(row['day']))
                signal = 'RSI_MA_DIFF_BUY'
                if idx == 0:
                    signal = 'RSI_MA_DIFF_BUY_TODAY'

                signal_summary = str(prev_row['day'])[:10] + ' RSI/ EMA '+ str('%.2f' % prev_row['rsi']) + '/ ' + str('%.2f' % prev_row['rsi_ema'])+' close '+ str('%.2f' % prev_row['close'])     
                json_rsi_buy = {"stock": stock,"name": name, "type": type, "category": category,
                    "signal": signal, 
                    "signal_summary": signal_summary,
                    "last_close_date": last_close_day, "last_close": '%.2f' % last_close
                }
                break
            

    for idx, row in records.iterrows():

        if idx < PERIOD_TO_CHECK:  # Looks within last 8 days
            #print(idx)
            prev_row = records.iloc[idx + 1]
            prev_prev_row = records.iloc[idx + 2] 
        
            if (row['rsi_gap'] < 0) and (prev_row['rsi_gap'] < 0) and (prev_prev_row['rsi_gap'] < 0) and (row['rsi_gap'] > prev_row['rsi_gap']) and (prev_row['rsi_gap'] < prev_prev_row['rsi_gap']) : 
                signal = 'RSI_MA_DIFF_SELL'
                if idx == 0:
                    signal = 'RSI_MA_DIFF_SELL_TODAY'
                    
                signal_summary = str(prev_row['day'])[:10] + ' RSI/ EMA '+ str('%.2f' % prev_row['rsi']) + '/ ' + str('%.2f' % prev_row['rsi_ema'])+' close '+ str('%.2f' % prev_row['close'])     
                json_rsi_sell = {"stock": stock,"name": name, "type": type, "category": category,
                    "signal": signal, 
                    "signal_summary": signal_summary,
                    "last_close_date": last_close_day, "last_close": '%.2f' % last_close    
                }
                break    

    return json_rsi_buy, json_rsi_sell


### Start: method to check buy signals ###
def check_buy_conditions_rsi(stock, name, type, category, portfolio, calculated_data_folder):
    print('Checking Buy conditions for '+stock+ '  '+str(type)+ '  '+str(category))
    buy_signals = []

    invested, strategy, price1, buydate_1, target1, price2, buydate_2, target2 = get_portfolio_record(portfolio, porfilio_name, stock,invested='Y')
    #print(stock+ ' - '+ invested+ '  '+ str(price1)+ '  '+str(price2))

    stock_data_calculated = calculated_data_folder + stock + '.csv'
    records = load_data_from_file(stock_data_calculated)

    year_high, year_low, fiveyear_high, fiveyear_low = get_high_low(records)
     
    numOfYears = 1
    records =  filter_records(records, numOfYears)
    #print(len(records))

    ## If already invested and price dropped, is there an opportunity to average out?
    if invested == 'Y':
        json = check_buy_average_out(records, stock, name, type, category, price1, buydate_1, target1, price2, buydate_2, target2, fiveyear_high, fiveyear_low, year_high, year_low)
        if 'signal' in json :
            buy_signals.append(json)
    else:

        json_rsi_buy, json_rsi_sell = check_rsi (records, stock, name, type, category)
        if 'signal' in json_rsi_buy :
            buy_signals.append(json_rsi_buy)

        json_rsi_divergence_buy = check_rsi_divergence (records, stock, name, type, category)
        if 'signal' in json_rsi_divergence_buy :
            buy_signals.append(json_rsi_divergence_buy)    

        json_macd_divergence_buy = check_macd_divergence(records, stock, name, type, category)
        if 'signal' in json_macd_divergence_buy :
            buy_signals.append(json_macd_divergence_buy) 

	
    return buy_signals

### Start: methods to check sell signals ###
def check_sell_conditions_rsi(stock, name, type, category, portfolio, calculated_data_folder):

    print('Checking Sell conditions for '+stock+ '  '+str(type)+ '  '+str(category))
    sell_sigals = []

    #master_record = get_stock_master_record(stock, type)
    category = ''

    invested, strategy, price1, buydate_1, target1, price2, buydate_2, target2 = get_portfolio_record(portfolio, porfilio_name, stock,invested='Y')

    stock_data_calculated = calculated_data_folder + stock + '.csv'
    records = load_data_from_file(stock_data_calculated)

    last_close = records['close'][0]
    last_close_date = records['datetime'][0]
    #year_high, year_low, fiveyear_high, fiveyear_low = get_high_low(records)
    
    ## If there was an avg_out, and price reached back first buy level
    if price2 != 0 and  last_close >= price1 : 
        signal = 'SELL_RSI_AVG_OUT'
        json = {"stock": stock, "type": type, "category": category, "signal": signal,
                "last_close": last_close, "last_close_date": last_close_date,
                "price1": price1, "buydate_1": buydate_1, "target1": target1, "price2": price2, "buydate_2": buydate_2, "target2": target2}
        sell_sigals.append(json)

    ## For original buy, check if there is a peak signal for exit
    json_rsi_buy, json_rsi_sell = check_rsi (records, stock, name, type, category)
    if 'signal' in json_rsi_sell: 
        sell_sigals.append(json_rsi_sell) 

    ## For original buy, check if price reached target
    if last_close >= price1 * PROFIT_TARGET : 
        signal = 'SELL_RSI_PROFIT_TARGET'
        json = {"stock": stock, "type": type, "category": category, "signal": signal,
                "last_close": last_close, "last_close_date": last_close_date,
                "price1": price1, "buydate_1": buydate_1, "target1": target1, "price2": price2, "buydate_2": buydate_2, "target2": target2}
        sell_sigals.append(json)

    return sell_sigals
### End: methods to check sell signals ###
