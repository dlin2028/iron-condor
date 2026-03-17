#region imports
from AlgorithmImports import *
from numpy import sqrt,mean,log,diff,array
import pandas as pd
import scipy.stats as stats
#endregion

def bsm_price(option_type, sigma, s, k, r, T, q):
    # calculate the bsm price of European call and put options
    d1 = (np.log(s / k) + (r - q + sigma ** 2 * 0.5) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    if option_type == 'c':
        return np.exp(-r*T) * (s * np.exp((r - q)*T) * stats.norm.cdf(d1) - k *  stats.norm.cdf(d2))
    if option_type == 'p':
        return np.exp(-r*T) * (k * stats.norm.cdf(-d2) - s * np.exp((r - q)*T) *  stats.norm.cdf(-d1))
    raise Exception(f'No such option type: {option_type}')

def implied_vol(option_type, option_price, s, k, r, T, q):
    # apply bisection method to get the implied volatility by solving the BSM function
    precision = 0.00001
    upper_vol = 500.0
    max_vol = 500.0
    min_vol = 0.0001
    lower_vol = 0.0001
    iteration = 50

    while iteration > 0:
        iteration -= 1
        mid_vol = (upper_vol + lower_vol)/2
        price = bsm_price(option_type, mid_vol, s, k, r, T, q)

        if option_type == 'c':
            lower_price = bsm_price(option_type, lower_vol, s, k, r, T, q)
            if (lower_price - option_price) * (price - option_price) > 0:
                lower_vol = mid_vol
            else:
                upper_vol = mid_vol
            if mid_vol > max_vol - 5 :
                return 0.000001

        if option_type == 'p':
            upper_price = bsm_price(option_type, upper_vol, s, k, r, T, q)
            if (upper_price - option_price) * (price - option_price) > 0:
                upper_vol = mid_vol
            else:
                lower_vol = mid_vol

        if abs(price - option_price) < precision:
            break

    return mid_vol

def get_iv(current_price: float, below: int, option_price_below_c: float, option_price_below_p: float, above: int, option_price_above_c: float, option_price_above_p: float, days_to_expiry: float, dividends: float, risk_free_rate: float):
    T = days_to_expiry/365
    q = dividends
    r = risk_free_rate
    s = current_price
    sum = implied_vol('c', option_price_above_c, s, above, r, T, q) + implied_vol('c', option_price_below_c, s, below, r, T, q) + implied_vol('p', option_price_above_p, s, above, r, T, q) + implied_vol('p', option_price_below_p, s, below, r, T, q)
    avg = sum/4 * 0.9
    return avg

# def calculateVol(daily_prices: RollingWindow[float]):
#     r = diff(log(np.fromiter([i for i in daily_prices], dtype=float, count=daily_prices.Count)))
#     r_mean = mean(r)
#     diff_square = [(r[i]-r_mean)**2 for i in range(0,len(r))]
#     sigma = sqrt(sum(diff_square)*(1.0/(len(r)-1)))
#     vol = sigma*sqrt(252)
#     return vol

volatility_const = 0.12
# def getVolatility(daily_prices) -> float:
#     return max(0.5*volatility_const + 0.5*calculateVol(daily_prices), volatility_const)

def jasonstd(current_price: float, days_to_expiry: int, volatility: float) -> float:
    return (current_price*volatility*np.sqrt(days_to_expiry/252))

def round5(n) -> int:
    return round(n) #5 * round(n / 5)

strike_delta = 5
outside_std = 1.5
def getCallSpread(current_price: float, days_to_expiry: int, spy_high: float, tenpercent: bool, volatility: float) -> (int, int):
    short_call_strike = None
    long_call_strike = None
    if tenpercent:
        short_call_strike = spy_high - (spy_high - current_price) * 0.25
        long_call_strike = round5(short_call_strike + strike_delta)
    else:
        short_call_strike = round5(current_price + jasonstd(current_price, days_to_expiry, volatility) * outside_std)
        long_call_strike = round5(short_call_strike + strike_delta)

    return (short_call_strike, long_call_strike)

def getPutSpread(current_price: float, days_to_expiry: int, volatility: float) -> (int, int):
    short_put_strike = round5(current_price - jasonstd(current_price, days_to_expiry, volatility) * outside_std)
    long_put_strike = round5(short_put_strike - strike_delta)
    return (short_put_strike, long_put_strike)