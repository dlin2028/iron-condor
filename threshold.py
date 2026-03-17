#region imports
from abc import ABC, abstractmethod
from xml.dom.expatbuilder import parseString
from AlgorithmImports import *
#endregion

class threshold(ABC):

    @abstractmethod
    def __init__(self, algo: QCAlgorithm) -> None:
        
        chart = Chart("Summary")
        algo.AddChart(chart)

        chart.AddSeries(Series("Underlying", SeriesType.Line, "$", Color.Blue))

        chart.AddSeries(Series("Create Iron Condor", SeriesType.Scatter, "$", Color.Green, ScatterMarkerSymbol.Circle))

        chart.AddSeries(Series("Destroy Right", SeriesType.Scatter, "$", Color.Red, ScatterMarkerSymbol.Triangle))
        chart.AddSeries(Series("Destroy Left", SeriesType.Scatter, "$", Color.Red, ScatterMarkerSymbol.TriangleDown))

        chart.AddSeries(Series("Rebuild Right", SeriesType.Scatter, "$", Color.Orange, ScatterMarkerSymbol.Triangle))
        chart.AddSeries(Series("Rebuild Left", SeriesType.Scatter, "$", Color.Orange, ScatterMarkerSymbol.TriangleDown))

        self.chart = chart

        super().__init__()

    @abstractmethod
    def OnEnterIronCondor(self, algo: QCAlgorithm) -> None:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        algo.Plot("Summary", "Create Iron Condor", current_price)

    @abstractmethod
    def OnDestroyIronCondorLeft(self, algo: QCAlgorithm) -> None:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        algo.Plot("Summary", "Destroy Left", current_price)

    @abstractmethod
    def OnDestroyIronCondorRight(self, algo: QCAlgorithm) -> None:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        algo.Plot("Summary", "Destroy Right", current_price)
    
    @abstractmethod
    def OnRebuildIronCondorLeft(self, algo: QCAlgorithm) -> None:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        algo.Plot("Summary", "Rebuild Left", current_price)

    @abstractmethod
    def OnRebuildIronCondorRight(self, algo: QCAlgorithm) -> None:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        algo.Plot("Summary", "Rebuild Right", current_price)

    @abstractmethod
    def GetThresholdLeft(self, algo: QCAlgorithm) -> bool:
        pass

    @abstractmethod
    def GetThresholdRight(self, algo: QCAlgorithm) -> bool:
        pass

    @abstractmethod
    def EndOfDayUpdate(self, algo: QCAlgorithm) -> bool:
        current_price = algo.Securities[algo.symbol.Underlying].Price
        algo.Plot("Summary", "Underlying", current_price)

    @abstractmethod
    def OnDataUpdate(self, algo: QCAlgorithm) -> None:
        pass