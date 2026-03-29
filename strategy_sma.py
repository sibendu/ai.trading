import os 
import datetime
import pandas as pd
from datetime import date, datetime, timedelta
#import numpy as np
from util import get_portfolio_record, load_data_from_file, get_high_low, percent_diff, filter_records, one_year_return, convert_date, write_recommendations

porfilio_name = 'SMA'
AVERAGE_OUT_THRESHOLD = 0.7 # Average Out if further falls by
SMA_PROFIT_TARGET = 1.2

def check_buy_average_out(record, stock, name, type, category, price1, buydate_1, target1, price2, buydate_2, target2, fiveyear_high, fiveyear_low, year_high, year_low):

    json = {}

    last_close = record['close'][0]
    last_close_date = record['datetime'][0]
    #print(str(price1)+ '  '+ str(last_close)+ '  '+ str(AVERAGE_OUT_THRESHOLD * price1 >= last_close)+ '   '+ str(price2 == 0))

    if ((AVERAGE_OUT_THRESHOLD * price1 >= last_close) and (price2 == 0)) : # There is only one buy
        #print('Here')
        signal = 'AVG_OUT_MACD'
        oneyr_return = one_year_return(last_close, year_low, year_high)

        json = {"stock": stock, "name": name, "type": type, "category": category,
                    "signal": signal, "signal_summary": '', 
                    "last_close_date": last_close_date[:10], "last_close": '%.2f' % last_close,  
                    "RSI": '', "oneyr_return": oneyr_return, 
                    "sma20_50_200": '',
                    "year_high": year_high, "year_low": year_low, "fiveyear_high": fiveyear_high, "fiveyear_low": fiveyear_low }
        
    return json


def check_buy_sma(record, stock, name, type, category, fiveyear_high, fiveyear_low, year_high, year_low):

    json = {}

    sma200 = record['sma200'][0]
    sma50 = record['sma50'][0]
    sma20 = record['sma20'][0]

    sma200_prev = record['sma200'][1]
    sma50_prev = record['sma50'][1]
    sma20_prev = record['sma20'][1]

    sma_high_ind_prev = sma20_prev > sma50_prev and sma50_prev > sma200_prev

    ind_k_smoothed = record['%K Smoothed'][0]
    ind_d= record['%D'][0]
    last_rsi = record['rsi'][0]
    macd_histogram = record['MACDh_12_26_9'][0]

    last_close = record['close'][0]
    last_close_date = record['datetime'][0]

    #if record['sma_down_stochastic_low'][0] == 1:
    if sma20 > sma50 and sma50 > sma200 and not sma_high_ind_prev:
     
        signal = 'SMA_UP'  # 'SMA_DOWN_STOCH_LOW'
        signal_summary = '%K-Smoothed='+str('%.2f' % ind_k_smoothed)+', %D='+str('%.2f' % ind_d) + ', MACD_Histogram='+ str('%.2f' % macd_histogram)
        oneyr_return = one_year_return(last_close, year_low, year_high)
        sma20_50_200 = '%.2f' % sma20 + ', ' + '%.2f' % sma50 + ', ' + '%.2f' % sma200
        json = {"stock": stock, "name": name, "type": type, "category": category,
                    "signal": signal, "signal_summary": signal_summary, 
                    "last_close_date": last_close_date[:10], "last_close": '%.2f' % last_close,  
                    "RSI": '%.2f' % last_rsi, "oneyr_return": oneyr_return, 
                    "sma20_50_200": sma20_50_200,
                    "year_high": year_high, "year_low": year_low, "fiveyear_high": fiveyear_high, "fiveyear_low": fiveyear_low }

    return json


### Start: method to check buy signals ###
def check_buy_conditions_sma(stock, name, type, category, portfolio, calculated_data_folder):
    print('Checking Buy conditions for '+stock+ '  '+str(type)+ '  '+str(category))
    buy_signals = []

    invested, strategy, price1, buydate_1, target1, price2, buydate_2, target2 = get_portfolio_record(portfolio, porfilio_name, stock,invested='Y')
    #print(stock+ ' - '+ invested+ '  '+ str(price1)+ '  '+str(price2))

    stock_data_calculated = calculated_data_folder + stock + '.csv'
    records = load_data_from_file(stock_data_calculated)

    year_high, year_low, fiveyear_high, fiveyear_low = get_high_low(records)
    #print(stock+ ' - '+ str(year_low)+ '  '+ str(year_high))

    numOfYears = 1
    records =  filter_records(records, numOfYears)
    #print(len(records))

    ## If already invested and price dropped, is there an opportunity to average out?
    if invested == 'Y':
        json = check_buy_average_out(records, stock, name, type, category, price1, buydate_1, target1, price2, buydate_2, target2, fiveyear_high, fiveyear_low, year_high, year_low)
        if 'signal' in json :
            buy_signals.append(json)
    else:

        sma_buy = check_buy_sma(records, stock, name, type, category, fiveyear_high, fiveyear_low, year_high, year_low)
        if 'signal' in sma_buy :
            buy_signals.append(sma_buy)
	
    return buy_signals

### Start: methods to check sell signals ###
def check_sell_conditions_sma(stock, name, type, category, portfolio, calculated_data_folder):

    print('Checking Sell conditions for '+stock+ '  '+str(type)+ '  '+str(category))
    sell_sigals = []

    #master_record = get_stock_master_record(stock, type)
    category = ''

    invested, strategy, price1, buydate_1, target1, price2, buydate_2, target2 = get_portfolio_record(portfolio, porfilio_name, stock,invested='Y')

    stock_data_calculated = calculated_data_folder + stock + '.csv'
    records = load_data_from_file(stock_data_calculated)

    last_close = records['close'][0]
    last_close_date = records['datetime'][0]
    year_high, year_low, fiveyear_high, fiveyear_low = get_high_low(records)
    
    ## If there was an avg_out, and price reached back first buy level
    if price2 != 0 and  last_close >= price1 : 
        signal = 'SELL_SMA_AVG_OUT'
        json = {"stock": stock, "type": type, "category": category, 
                "signal": signal,
                "last_close": last_close, "last_close_date": last_close_date,
                "price1": price1, "buydate_1": buydate_1, "target1": target1, "price2": price2, "buydate_2": buydate_2, "target2": target2}
        sell_sigals.append(json)

    ## For original buy, check if price reached target
    if last_close >= price1 * SMA_PROFIT_TARGET : 
        signal = 'SELL_SMA'
        json = {"stock": stock, "type": type, "category": category, 
                "signal": signal,
                "last_close": last_close, "last_close_date": last_close_date,
                "price1": price1, "buydate_1": buydate_1, "target1": target1, "price2": price2, "buydate_2": buydate_2, "target2": target2}
        sell_sigals.append(json)

    return sell_sigals
### End: methods to check sell signals ###