from AlgorithmImports import *
import numpy as np
from datetime import datetime, timedelta, time
from jasonthreshold import jasonthreshold
from formulas import *
import pandas as pd
from numpy import sqrt,mean,log,diff
from collections import deque, defaultdict

from QuantConnect.DataSource import *


class Ironshit(QCAlgorithm):

    def Initialize(self):

        #2-18 dives
        self.cash_old = 1000000
        self.SetStartDate(2016, 1, 1)
        self.SetWarmUp(TimeSpan.FromDays(10))
        self.SetEndDate(2017, 1, 13)
        self.SetCash(1000000)
        self.trading_money = 10000
        self.UniverseSettings.Asynchronous = True
        self.expiry_date = self.Time
        self.days_to_expiry = 30

        self.reconstruct_right_event = None
        self.reconstruct_left_event = None

        self.SetBenchmark(self.AddEquity("SPY").Symbol)
        self.dataset_symbol = self.add_data(USTreasuryYieldCurveRate, "USTYCR").symbol

        history = self.History(["SPY"], timedelta(days=365), Resolution.Daily)

        if not history.empty:
            prices = history.close.unstack(level=0)
            self.spy_high = prices.max().max()

        self.close_window = RollingWindow[float](10)

        self.SetSecurityInitializer(lambda security: security.SetMarginModel(SecurityMarginModel.Null))
        self.Portfolio.SetPositions(SecurityPositionGroupModel.Null)
        #self.Portfolio.MarginCallModel = MarginCallModel.Null

        option = self.AddOption("SPY", resolution=Resolution.Minute)
        self.symbol = option.Symbol
        option.SetFilter(lambda universe: universe.Strikes(-100, 100).Expiration(0, 30).IncludeWeeklys())

        self.dividend_provider = DividendYieldProvider(self.symbol.Underlying)

        self.turtle = 0.5
        self.five = 5

        self.days_to_expiry = 30
        self.volatility = 0.24
        self.queue = deque()
        for i in range(19):
            self.update_queue(self.Securities[self.symbol.Underlying].Price)
        #initializer
        self.queue.append(0.12)
        self.threshold = jasonthreshold(self)

        self.shit = Chart("JasonSHit")
        self.AddChart(self.shit)
        self.shit.AddSeries(Series("trading_money", SeriesType.Line, "$", Color.Blue))
        self.shit.AddSeries(Series("queue iv", SeriesType.Line, "%", Color.Blue))

        self.Schedule.On(self.DateRules.EveryDay("SPY"),
                 self.TimeRules.BeforeMarketClose("SPY"),
                 self.EndOfDayUpdate)

        self.Schedule.On(self.DateRules.EveryDay("SPY"),
                 self.TimeRules.Midnight,
                 self.UpdateMidnight)

    #region condor
    def FindIronCondorRight(self, calls, expiry_date: DateTime, days_to_expiry: int, tenpercent = False):

        current_price = self.Securities[self.symbol.Underlying].Price

        (short_call_strike, long_call_strike) = getCallSpread(current_price, days_to_expiry, self.spy_high, tenpercent, self.volatility)

        short_calls = [x for x in calls if x.Strike == short_call_strike and x.Expiry == expiry_date]
        long_calls = [x for x in calls if x.Strike == long_call_strike and x.Expiry == expiry_date]

        if len(short_calls) == 0 or len(long_calls) == 0:
            return None
        
        return (short_calls[0], long_calls[0])
    
    def FindIronCondorLeft(self, puts, expiry_date: DateTime,  days_to_expiry: int):

        current_price = self.Securities[self.symbol.Underlying].Price
        (short_put_strike, long_put_strike) = getPutSpread(current_price, days_to_expiry, self.volatility)

        short_puts = [x for x in puts if x.Strike == short_put_strike and x.Expiry == expiry_date]
        long_puts = [x for x in puts if x.Strike == long_put_strike and x.Expiry == expiry_date]
        
        if len(short_puts) == 0 or len(long_puts) == 0:
            return None
        
        return (short_puts[0], long_puts[0])

    def EnterIronCondor(self):
        #update trading_money
        self.trading_money += (self.portfolio.cash - self.cash_old)*2
        self.cash_old = self.portfolio.cash
        self.Debug(self.trading_money)
        chain = self.CurrentSlice.OptionChains.get(self.symbol)     
        calls = [x for x in chain if x.Right == OptionRight.Call and abs(x.Expiry - self.Time) <= timedelta(weeks=3)]
        puts = [x for x in chain if x.Right == OptionRight.Put and abs(x.Expiry - self.Time) <= timedelta(weeks=3)]

        #find the valid expiry dates less than or equal to 3 weeks
        expiry_dates = sorted(list(set([x.Expiry for x in chain if (x.Right == OptionRight.Call or x.Right == OptionRight.Put) and abs(x.Expiry - self.Time) <= timedelta(weeks=3)])))

        current_price = self.Securities[self.symbol.Underlying].Price
        tenpercent = current_price <= self.spy_high * 0.93

        iron_left = None
        iron_right = None
        expiry_date = None
        days_to_expiry = None
        while iron_left is None or iron_right is None:
            if len(expiry_dates) == 0:
                self.Error("Failed to build Iron Condor")
                return False

            expiry_date = expiry_dates.pop()
            days_to_expiry = len([x for x in list(self.TradingCalendar.GetTradingDays(self.Time, expiry_date)) if x.BusinessDay])

            iron_left = self.FindIronCondorLeft(puts, expiry_date, days_to_expiry)
            iron_right = self.FindIronCondorRight(calls, expiry_date, days_to_expiry, tenpercent)

        (self.short_put, self.long_put) = iron_left
        (self.short_call, self.long_call) = iron_right
        
        self.expiry_date = expiry_date
        #trading_money edit
        #self.trading_money = 2*((self.portfolio.cash - 1000000) - self.trading_money)
        self.quantityBought = (int)((self.trading_money / 100) / self.five * self.turtle)
        self.quantityBoughtLeft = self.quantityBought
        self.quantityBoughtRight = self.quantityBought

        self.Debug(f"Constructing Iron Condor Time: {self.Time} Expiry: {self.expiry_date.date()} @ {self.long_put.Strike} {self.short_put.Strike} {self.short_call.Strike} {self.long_call.Strike} Tenpercent:{tenpercent} iv: {self.volatility}")
        
        iron_condor = OptionStrategies.IronCondor(
            self.symbol,
            self.long_put.Strike,
            self.short_put.Strike,
            self.short_call.Strike,
            self.long_call.Strike,
            self.expiry_date)
        self.Buy(iron_condor, self.quantityBought)
        self.days_to_expiry = days_to_expiry
        return True

    def RebuildIronCondorLeft(self):
        if abs(self.Securities[self.symbol.Underlying].Open - self.Securities[self.symbol.Underlying].Price) / self.Securities[self.symbol.Underlying].Open > 0.01:
            self.reconstruct_left_event = self.Schedule.On(self.DateRules.Tomorrow, self.TimeRules.AfterMarketOpen(self.symbol, minutesAfterOpen=240), self.RebuildIronCondorLeft)
            return False
        
        if self.short_put != None or self.long_put != None:
            self.Error("Tried to rebuild Iron Condor Left when puts still exist")
            return False

        chain = self.CurrentSlice.OptionChains.get(self.symbol)        
        puts = [x for x in chain if x.Right == OptionRight.Put and abs(x.Expiry - self.Time) <= timedelta(weeks=3)]
        days_to_expiry = len([x for x in list(self.TradingCalendar.GetTradingDays(self.Time, self.expiry_date)) if x.BusinessDay])

        iron_left = self.FindIronCondorLeft(puts, self.expiry_date, days_to_expiry)

        if iron_left is None:
            self.Error("Failed to rebuild iron condor left")
            return True
        
        (self.short_put, self.long_put) = iron_left
        
        #trading_money edit
        self.quantityBoughtLeft = (int)((self.trading_money / 100) / self.five * self.turtle)
        self.MarketOrder(self.short_put.Symbol, -self.quantityBoughtLeft)
        self.MarketOrder(self.long_put.Symbol, self.quantityBoughtLeft)
        
        current_price = self.Securities[self.symbol.Underlying].Price
        self.Debug(f"Rebuilt Iron Condor Left @ {self.short_put.Strike} {self.long_put.Strike}")
        self.threshold.OnRebuildIronCondorLeft(self)
        return True

    def RebuildIronCondorRight(self):
        
        if abs(self.Securities[self.symbol.Underlying].Open - self.Securities[self.symbol.Underlying].Price) / self.Securities[self.symbol.Underlying].Open > 0.01:
            self.reconstruct_right_event = self.Schedule.On(self.DateRules.Tomorrow, self.TimeRules.AfterMarketOpen(self.symbol, minutesAfterOpen=240), self.RebuildIronCondorRight)
            return False

        if self.short_call != None or self.long_call != None:
            self.Error("Tried to rebuild Iron Condor Right when calls still exist")
            return False

        chain = self.CurrentSlice.OptionChains.get(self.symbol)  
        calls = [x for x in chain if x.Right == OptionRight.Call and abs(x.Expiry - self.Time) <= timedelta(weeks=3)]
        days_to_expiry = len([x for x in list(self.TradingCalendar.GetTradingDays(self.Time, self.expiry_date)) if x.BusinessDay])
        
        iron_right = self.FindIronCondorRight(calls, self.expiry_date, days_to_expiry)
        
        if iron_right is None:
            self.Error("Failed to rebuild Iron Condor Right, trying again tomorrow")
            return False
        
        (self.short_call, self.long_call) = iron_right
        
        #trading_money edit
        self.quantityBoughtRight = (int)((self.trading_money / 100) / self.five * self.turtle)
        self.MarketOrder(self.short_call.Symbol, -self.quantityBoughtRight)
        self.MarketOrder(self.long_call.Symbol, self.quantityBoughtRight)
        
        current_price = self.Securities[self.symbol.Underlying].Price
        self.Debug(f"Rebuilt Iron Condor Right @ {self.short_call.Strike} {self.long_call.Strike}")
        self.threshold.OnRebuildIronCondorRight(self)
        return True

    #react to the price getting too low
    def DestroyIronCondorRight(self):
        if self.short_call == None or self.long_call == None:
            self.Error("Tried to Destroy Iron Condor Right when calls don't exist")
            return False
        
        self.Liquidate(self.short_call.Symbol)
        self.Liquidate(self.long_call.Symbol)

        self.Debug(f"Destroyed Right Side CASH:{self.Portfolio.Cash}")
        
        self.short_call = None
        self.long_call = None
        return True
        
    #react to the price getting too high
    def DestroyIronCondorLeft(self):
        #self.CalculateVol()
        if self.short_put == None or self.long_put == None:
            self.Error("Tried to Destroy Iron Condor Left when puts don't exist")
            return False

        self.Liquidate(self.short_put.Symbol)
        self.Liquidate(self.long_put.Symbol)

        self.Debug(f"Destroyed Left Side cASH:{self.Portfolio.Cash}")

        self.short_put = None
        self.long_put = None
        return True

    def get_options_by_expiry_and_strike(self, option_chain):
        """
        Generate a 2D array of options, grouped first by expiry date and then by strike price.
        :param option_chain: The list of option objects to organize.=
        :return: A 2D list where each sublist contains options for a given expiry date, sorted by strike price.
        """
        # Filter options within 6 weeks and sort by expiry date, then by strike price.
        filtered_chain = [x for x in option_chain if (x.Right == OptionRight.Call or x.Right == OptionRight.Put) and abs(x.Expiry - self.Time) <= timedelta(weeks=6)]
        sorted_chain = sorted(filtered_chain, key=lambda x: (x.Expiry, x.Strike))

        options_by_date = defaultdict(list)
        for option in sorted_chain:
            options_by_date[option.Expiry].append(option)
        
        return options_by_date

    def get_nearest_options(self, puts, calls, strike_price):
        # Find the closest strike to the target
        closest_put_index = min(range(len(puts)), key=lambda i: abs(puts[i].Strike - strike_price))
        closest_call_index = min(range(len(calls)), key=lambda i: abs(calls[i].Strike - strike_price))

        put_below, call_below, put_above, call_above = None, None, None, None
        # Get options above and below
        if closest_put_index > 0 and closest_call_index > 0:
            put_below = puts[closest_put_index - 1]
            call_below = calls[closest_call_index - 1]
        if closest_put_index < len(puts) - 1 and closest_call_index < len(calls) - 1:
            put_above = puts[closest_put_index + 1]
            call_above = calls[closest_call_index + 1]

        return (put_below, call_below, put_above, call_above)

    #endregion
    def update_queue(self, strike_price):
        '''
        pass in parameters for get_iv() here
        '''
        if self.CurrentSlice is None:
            return

        chain = self.CurrentSlice.OptionChains.get(self.symbol)
        chain = sorted(chain, key=lambda x: x.Strike)
        
        options_2d_array = self.get_options_by_expiry_and_strike(chain)
        sorted_dates = sorted(options_2d_array.keys())

        date_before = None
        date_after = None

        for date in sorted_dates:
            
            calls_before = [x for x in options_2d_array[date] if x.Right == OptionRight.Call]
            puts_before = [x for x in options_2d_array[date] if x.Right == OptionRight.Put]
            
            calls_after = [x for x in options_2d_array[date] if x.Right == OptionRight.Call]
            puts_after = [x for x in options_2d_array[date] if x.Right == OptionRight.Put]

            if date <= self.Time + timedelta(weeks=3) and len(calls_before) > 0 and len(puts_before) > 0:
                date_before = date
            if date >= self.Time + timedelta(weeks=3) and len(calls_after) > 0 and len(puts_after) > 0:
                date_after = date
                break

        #yes this should be calls_before, etc. fix it yourself im too lazy
        calls = [x for x in options_2d_array[date_before] if x.Right == OptionRight.Call]
        puts = [x for x in options_2d_array[date_before] if x.Right == OptionRight.Put]
        if len(calls) <= 0 or len(puts) <= 0:
            return
        (put_below_before, call_below_before, put_above_before, call_above_before) = self.get_nearest_options(puts, calls, strike_price)

        calls = [x for x in options_2d_array[date_after] if x.Right == OptionRight.Call]
        puts = [x for x in options_2d_array[date_after] if x.Right == OptionRight.Put]        
        if len(calls) <= 0 or len(puts) <= 0:
            return
        (put_below_after, call_below_after, put_above_after, call_above_after) = self.get_nearest_options(puts, calls, strike_price)
        
        #current_price: float, below: int, option_price_below_c: float, option_price_below_p: float, above: int, option_price_above_c: float, option_price_above_p: float, days_to_expiry: float, dividends: float, risk_free_rate: float
        
        iv = get_iv(
            self.Securities[self.symbol.Underlying].Price,  # Current price
            (call_below_before.Strike + call_below_after.Strike) / 2,
            (call_below_before.AskPrice + call_below_after.AskPrice) / 2,
            (put_below_before.AskPrice + put_below_after.AskPrice) / 2,
            (call_above_before.Strike + call_above_after.Strike) / 2,
            (call_above_before.AskPrice + call_above_after.AskPrice) / 2,
            (put_above_before.AskPrice + put_above_after.AskPrice) / 2,
            len([x for x in list(self.TradingCalendar.GetTradingDays(self.Time, (date_before + timedelta(days=(date_after - date_before).days // 2)))) if x.BusinessDay]),
            self.dividend_provider.GetDividendYield(self.Time),
            0.005  # Assuming this is a constant like an interest rate
        )
        self.Debug(f"wtff{iv}")
        self.Plot("JasonSHit", "queue iv", iv)

        if len(self.queue) >= 20:
            self.queue.popleft()  # Remove the oldest element
        self.queue.append(iv)  # Enqueue the new element

    def get_largest(self):
        return max(max(self.queue), volatility_const)


    def OnData(self, data: Slice):
        if self.IsWarmingUp:
            return

        chain = data.OptionChains.get(self.symbol)
        if not chain:
            return

        if self.Time > self.expiry_date and self.Time.time() > time(13, 30):
            if self.reconstruct_left_event != None:
                self.Schedule.Remove(self.reconstruct_left_event)
                self.reconstruct_left_event = None
            if self.reconstruct_right_event != None:
                self.Schedule.Remove(self.reconstruct_right_event)
                self.reconstruct_right_event = None
            if self.EnterIronCondor():
                self.days_to_expiry = len([x for x in list(self.TradingCalendar.GetTradingDays(self.Time, self.long_put.Expiry)) if x.BusinessDay])
                self.threshold.OnEnterIronCondor(self)
                

        if self.threshold.GetThresholdRight(self):
            if self.DestroyIronCondorRight():
                self.threshold.OnDestroyIronCondorRight(self)
                self.reconstruct_right_event = self.Schedule.On(self.DateRules.Tomorrow, self.TimeRules.AfterMarketOpen(self.symbol, minutesAfterOpen=240), self.RebuildIronCondorRight)
        elif self.threshold.GetThresholdLeft(self):
            if self.DestroyIronCondorLeft():
                self.threshold.OnDestroyIronCondorLeft(self)
                self.reconstruct_left_event = self.Schedule.On(self.DateRules.Tomorrow, self.TimeRules.AfterMarketOpen(self.symbol, minutesAfterOpen=240), self.RebuildIronCondorLeft)

        self.threshold.OnDataUpdate(self)
    
    def EndOfDayUpdate(self):
        
        # iv attempt
        #give me the striek price
        #self.Debug("q1")
        self.update_queue(self.Securities[self.symbol.Underlying].Price) #should not be updated on weekends
        #self.Debug("q2")
        # historical volatility attempt
        # self.close_window.Add(self.Securities[self.symbol.Underlying].Price)
        # if self.close_window.Count == 10:
        #     self.volatility = getVolatility(self.close_window)

        self.Plot("JasonSHit", "trading_money", self.trading_money)
        self.spy_high = self.spy_high if self.spy_high > self.Securities[self.symbol.Underlying].High else self.Securities[self.symbol.Underlying].High
        self.threshold.EndOfDayUpdate(self)
        self.volatility = self.get_largest()
        self.days_to_expiry = self.days_to_expiry - 1 if self.days_to_expiry - 1 >= 0 else 0

    def UpdateMidnight(self):
        pass
