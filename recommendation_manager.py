import pandas as pd
import os
from util import get_portfolio_record, load_data_from_file, get_high_low, filter_records, write_recommendations

#from strategy_sma import check_buy_conditions_sma, check_sell_conditions_sma
#from strategy_knox import check_buy_conditions_knox, check_sell_conditions_knox
#from strategy_macd import check_buy_conditions_macd, check_sell_conditions_macd
#from strategy_stochastic import check_buy_conditions_stochastic, check_sell_conditions_stochastic
#from strategy_rsi import check_buy_conditions_rsi, check_sell_conditions_rsi
#from strategy_52weekslow import check_buy_conditions_yrlow, check_sell_conditions_yrlow
from strategy_etf import check_buy_conditions_etf, check_sell_conditions_etf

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

## Set this value for running
portfolio_file = 'portfolio.csv'
calculated_data_folder = './data_calculated/'

profile = 'local'
if 'PROFILE' in os.environ and os.environ['PROFILE'] != 'local' :
    profile = os.environ['PROFILE']  
    codes_master = '/tmp/codes_master.csv'
    portfolio_file = '/tmp/'+ portfolio_file
    calculated_data_folder = '/tmp/data_calculated/'


all_stock_codes = get_all_stock_codes() #pd.read_csv(codes_master)
portfolio = pd.read_csv(portfolio_file)  


class RecommendationManager:
    def __init__(self, strategy_name, check_buy_method, check_sell_method):
        self.strategy_name = strategy_name
        self.check_buy_method = check_buy_method
        self.check_sell_method = check_sell_method

    def generate_recommendation(self, all_codes):
        buy = []
        
        for ind in all_codes.index:
            type = all_codes['TYPE'][ind]
            stock = all_codes['ICICI_CODE'][ind]
            category = all_codes['CATEGORY'][ind]
            name = all_codes['COMPANY_NAME'][ind]

            buy_signals = self.check_buy_method(stock, name, type, category, portfolio, calculated_data_folder)
            for signal in buy_signals:
                buy.append(signal)
        stocks_to_buy = pd.DataFrame(buy)
        print(f'{self.strategy_name} buy signals = {len(stocks_to_buy)}')
        print(' ')
        print(' ******************** ')
        print(' ')
        sell = []
        data = pd.read_csv(portfolio_file)
        codes = data.loc[(data['PORTFOLIO_NAME'] == self.strategy_name) & (data['INVESTED'] == 'Y')]
        for ind in codes.index:
            stock = codes['ICICI_CODE'][ind]
            name = codes['COMPANY_NAME'][ind]
            type = codes['TYPE'][ind]
            category = codes['CATEGORY'][ind]
            sell_signals = self.check_sell_method(stock, name, type, category, portfolio, calculated_data_folder)
            for signal in sell_signals:
                sell.append(signal)
        stocks_to_sell = pd.DataFrame(sell)
        print(f'{self.strategy_name} sell signals = {len(stocks_to_sell)}')
        print(' ')
        print(' ******************** ')
        print(' ')
        write_recommendations(self.strategy_name, stocks_to_buy, stocks_to_sell)
        print('Signals saved in output file')

def generate_recommendation_sma():
    strategy = 'SMA'
    print('## Generating '+ strategy + ' based recommendations')
    print('-------------------------------')
    recoMgr = RecommendationManager(strategy, check_buy_conditions_sma, check_sell_conditions_sma)
    
    codes_to_filter = ['V40', 'V40, MONOPOLY', 'V40NEXT', 'V40NEXT, MONOPOLY', 'V200, MONOPOLY', 'MONOPOLY', 'ETF']
    all_codes = all_stock_codes[all_stock_codes['CATEGORY'].isin(codes_to_filter)]
    #all_codes = all_stock_codes.loc[ (all_stock_codes['CATEGORY'] == 'V40') | (all_stock_codes['CATEGORY'] == 'V40NEXT') ]

    recoMgr.generate_recommendation(all_codes)
    print('-------------------------------')
    print('## Generated '+ strategy + ' based recommendations')

def generate_recommendation_knoxville():
    strategy = 'KNOXVILLE'
    print("## Generating '+ strategy + ' based recommendations")
    print('-------------------------------')
    recoMgr = RecommendationManager(strategy, check_buy_conditions_knox, check_sell_conditions_knox)

    codes_to_filter = ['V40', 'V40, MONOPOLY', 'V40NEXT', 'V40NEXT, MONOPOLY', 'V200, MONOPOLY', 'MONOPOLY', 'ETF']
    all_codes = all_stock_codes[all_stock_codes['CATEGORY'].isin(codes_to_filter)]
    #all_codes = all_stock_codes.loc[ (all_stock_codes['CATEGORY'] == 'V40') | (all_stock_codes['CATEGORY'] == 'V40NEXT') ]
    
    recoMgr.generate_recommendation(all_codes)
    print('-------------------------------')
    print('## Generated '+ strategy + ' based recommendations')

def generate_recommendation_macd():
    strategy = 'MACD'
    print("## Generating '+ strategy + ' based recommendations")
    print('-------------------------------')
    recoMgr = RecommendationManager(strategy, check_buy_conditions_macd, check_sell_conditions_macd)
    
    all_codes = all_stock_codes
    codes_to_filter = ['V40', 'V40, MONOPOLY', 'V40NEXT', 'V40NEXT, MONOPOLY', 'V200, MONOPOLY', 'MONOPOLY']
    all_codes = all_stock_codes[all_stock_codes['CATEGORY'].isin(codes_to_filter)]
    #all_codes = all_stock_codes.loc[ (all_stock_codes['CATEGORY'] == 'V40') | (all_stock_codes['CATEGORY'] == 'V40NEXT') ]
    
    recoMgr.generate_recommendation(all_codes)
    print('-------------------------------')
    print('## Generated '+ strategy + ' based recommendations')

def generate_recommendation_stochastic():
    strategy = 'STOCHASTIC'
    print("## Generating '+ strategy + ' based recommendations")
    print('-------------------------------')
    recoMgr = RecommendationManager(strategy, check_buy_conditions_stochastic, check_sell_conditions_stochastic)
    
    codes_to_filter = ['V40', 'V40, MONOPOLY', 'V40NEXT', 'V40NEXT, MONOPOLY', 'V200, MONOPOLY', 'MONOPOLY', 'ETF']
    all_codes = all_stock_codes[all_stock_codes['CATEGORY'].isin(codes_to_filter)]
    #all_codes = all_stock_codes.loc[ (all_stock_codes['CATEGORY'] == 'V40') | (all_stock_codes['CATEGORY'] == 'V40NEXT') ]
    recoMgr.generate_recommendation(all_codes)
    print('-------------------------------')
    print('## Generated '+ strategy + ' based recommendations')

def generate_recommendation_rsi():
    strategy = 'RSI'
    print("## Generating {strategy} based recommendations")
    print('-------------------------------')
    recoMgr = RecommendationManager(strategy, check_buy_conditions_rsi, check_sell_conditions_rsi)
    
    all_codes = all_stock_codes
    codes_to_filter = ['V40', 'V40, MONOPOLY', 'V40NEXT', 'V40NEXT, MONOPOLY', 'V200, MONOPOLY', 'MONOPOLY']
    all_codes = all_stock_codes[all_stock_codes['CATEGORY'].isin(codes_to_filter)]
    
    recoMgr.generate_recommendation(all_codes)
    print('-------------------------------')
    print('## Generated {strategy} based recommendations')  

def generate_recommendation_yrlow():
    strategy = 'YEAR_LOW'
    print("## Generating '+ strategy + ' based recommendations")
    print('-------------------------------')
    recoMgr = RecommendationManager(strategy, check_buy_conditions_yrlow, check_sell_conditions_yrlow)
    all_codes = all_stock_codes
    recoMgr.generate_recommendation(all_codes)
    print('-------------------------------')
    print('## Generated '+ strategy + ' based recommendations')            

def generate_recommendation_etf():
    strategy = 'ETF'
    print(f"## Generating {strategy} based recommendations")
    print('-------------------------------')
    recoMgr = RecommendationManager(strategy, check_buy_conditions_etf, check_sell_conditions_etf)
    codes_to_filter = ['ETF']
    all_codes = all_stock_codes[all_stock_codes['CATEGORY'].isin(codes_to_filter)]

    #all_codes = all_codes[all_codes['ICICI_CODE']=='SETFGOLD']

    recoMgr.generate_recommendation(all_codes)
    print('-------------------------------')
    print(f"## Generated {strategy} based recommendations")  

if __name__ == "__main__":
    
    generate_recommendation_etf()
    
    generate_recommendation_rsi()

    #generate_recommendation_macd()
    
    #generate_recommendation_sma()
    #generate_recommendation_knoxville()
    #generate_recommendation_stochastic()
    #generate_recommendation_yrlow()
    

