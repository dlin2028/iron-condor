#region imports
import numpy as np
from AlgorithmImports import *
from traitlets import Int
from threshold import threshold
from formulas import *
#endregion

class jasonthreshold(threshold):

    def __init__(self, algo: QCAlgorithm) -> None:
        self.threshold_min = -1
        self.threshold_min_2 = -1
        self.threshold_max = 999999999999
        self.threshold_max_2 = 999999999999
        self.last_valid_threshold_min = algo.Securities[algo.symbol.Underlying].Price
        self.last_valid_threshold_max = algo.Securities[algo.symbol.Underlying].Price
        self.last_valid_threshold_min_2 = algo.Securities[algo.symbol.Underlying].Price
        self.last_valid_threshold_max_2 = algo.Securities[algo.symbol.Underlying].Price

        self.one = 1.0
        self.onepointfive = 1.5

        super().__init__(algo)
        self.chart.AddSeries(Series("Threshold Min", SeriesType.Line, "$", Color.Yellow))
        self.chart.AddSeries(Series("Threshold Max", SeriesType.Line, "$", Color.Yellow))
        self.chart.AddSeries(Series("Threshold Min 2", SeriesType.Line, "$", Color.DeepPink))
        self.chart.AddSeries(Series("Threshold Max 2", SeriesType.Line, "$", Color.DeepPink))

    def SetThresholdMin(self, algo, days_to_expiry: int) -> None:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        self.threshold_min = current_price - jasonstd(current_price, days_to_expiry, algo.volatility) * self.one
        self.threshold_min_2 = current_price - jasonstd(current_price, days_to_expiry, algo.volatility) * self.onepointfive

    def SetThresholdMax(self, algo, days_to_expiry) -> None:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        self.threshold_max = current_price + jasonstd(current_price, days_to_expiry, algo.volatility) * self.one
        self.threshold_max_2 = current_price + jasonstd(current_price, days_to_expiry, algo.volatility) * self.onepointfive
    
    def OnEnterIronCondor(self, algo: QCAlgorithm):
        self.SetThresholdMin(algo, algo.days_to_expiry)
        self.SetThresholdMax(algo, algo.days_to_expiry)
        super().OnEnterIronCondor(algo)
    
    def OnDestroyIronCondorLeft(self, algo: QCAlgorithm):
        self.threshold_min = -1
        super().OnDestroyIronCondorLeft(algo)
    
    def OnDestroyIronCondorRight(self, algo: QCAlgorithm):
        self.threshold_max = 99999
        super().OnDestroyIronCondorRight(algo)

    def OnRebuildIronCondorLeft(self, algo: QCAlgorithm):
        self.SetThresholdMin(algo, algo.days_to_expiry)
        super().OnRebuildIronCondorLeft(algo)

    
    def OnRebuildIronCondorRight(self, algo: QCAlgorithm):
        self.SetThresholdMax(algo, algo.days_to_expiry)
        super().OnRebuildIronCondorRight(algo)
        
    def GetThresholdLeft(self, algo: QCAlgorithm) -> bool:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        return current_price <= self.threshold_min and current_price - jasonstd(current_price, algo.days_to_expiry, algo.volatility) <= self.threshold_min_2
    
    def GetThresholdRight(self, algo: QCAlgorithm) -> bool:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        return current_price >= self.threshold_max and current_price + jasonstd(current_price, algo.days_to_expiry, algo.volatility) >= self.threshold_max_2

    def OnDataUpdate(self, algo: QCAlgorithm ):
        super().OnDataUpdate(algo)

    def EndOfDayUpdate(self, algo: QCAlgorithm ):

        current_price = algo.Securities[algo.symbol.Underlying].Price

        self.last_valid_threshold_min = self.threshold_min if self.threshold_min > 0 else self.last_valid_threshold_min
        self.last_valid_threshold_max = self.threshold_max if self.threshold_max < 10000 else self.last_valid_threshold_max
        self.last_valid_threshold_min_2 = self.threshold_min_2 if self.threshold_min_2 > 0 else self.last_valid_threshold_min_2
        self.last_valid_threshold_max_2 = self.threshold_max_2 if self.threshold_max_2 < 10000 else self.last_valid_threshold_max_2
        #algo.Plot("Summary", "Threshold Min", self.last_valid_threshold_min)
        #algo.Plot("Summary", "Threshold Max", self.last_valid_threshold_max)
        #algo.Plot("Summary", "Threshold Min 2", self.last_valid_threshold_min_2 + jasonstd(current_price, algo.days_to_expiry, algo.volatility))
        #algo.Plot("Summary", "Threshold Max 2", self.last_valid_threshold_max_2 - jasonstd(current_price, algo.days_to_expiry, algo.volatility))
        #self.Plot("Summary", "ret", self.trading_money)
        super().EndOfDayUpdate(algo)
