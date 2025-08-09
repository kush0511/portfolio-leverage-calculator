"""
Data models for portfolio leverage calculator
"""

from datetime import datetime
from typing import Optional, Any


class Position:
    """Data class representing a trading position"""
    
    def __init__(self, symbol: str, quantity: float, market_value: float = 0.0,
                 avg_cost: float = 0.0, unrealized_pnl: float = 0.0,
                 sec_type: str = 'STK', delta: float = 0.0, 
                 strike: Optional[float] = None, expiry: Optional[datetime] = None,
                 contract_id: Optional[Any] = None, asset_class: str = 'STK'):
        """
        Initialize a Position.
        
        Args:
            symbol: Trading symbol (e.g., 'AAPL', 'SPY')
            quantity: Number of shares/contracts held
            market_value: Current market value of the position
            avg_cost: Average cost per share/contract
            unrealized_pnl: Unrealized profit/loss
            sec_type: Security type ('STK', 'OPT', 'FUT', etc.)
            delta: Option delta (for options positions)
            strike: Option strike price (for options)
            expiry: Option expiry date (for options)
            contract_id: Broker-specific contract identifier
            asset_class: Asset class classification
        """
        self.symbol = symbol
        self.quantity = quantity
        self.market_value = market_value
        self.avg_cost = avg_cost
        self.unrealized_pnl = unrealized_pnl
        self.sec_type = sec_type
        self.delta = delta
        self.strike = strike
        self.expiry = expiry
        self.contract_id = contract_id
        self.asset_class = asset_class
    
    @property
    def current_price(self) -> float:
        """Calculate current price per share/contract"""
        if self.quantity == 0:
            return 0.0
        return abs(self.market_value / self.quantity)
    
    def __repr__(self) -> str:
        return (f"Position(symbol='{self.symbol}', quantity={self.quantity}, "
                f"market_value=${self.market_value:.2f}, current_price=${self.current_price:.2f})")


class AccountInfo:
    """Data class representing account information"""
    
    def __init__(self, account_id: str, net_liquidation: float, 
                 total_cash: float = 0.0, buying_power: float = 0.0, **kwargs):
        """
        Initialize AccountInfo.
        
        Args:
            account_id: Broker account identifier
            net_liquidation: Total account net liquidation value
            total_cash: Available cash balance
            buying_power: Available buying power
            **kwargs: Additional account properties
        """
        self.account_id = account_id
        self.net_liquidation = net_liquidation
        self.total_cash = total_cash
        self.buying_power = buying_power
        
        # Store additional properties
        for key, value in kwargs.items():
            setattr(self, key, value)
    
    def __repr__(self) -> str:
        return (f"AccountInfo(account_id='{self.account_id}', "
                f"net_liquidation=${self.net_liquidation:.2f})")


class MarketData:
    """Data class representing market data"""
    
    def __init__(self, symbol: str, last_price: float = 0.0, 
                 bid: Optional[float] = None, ask: Optional[float] = None,
                 high: Optional[float] = None, low: Optional[float] = None,
                 close: Optional[float] = None, volume: Optional[int] = None,
                 timestamp: Optional[datetime] = None):
        """
        Initialize MarketData.
        
        Args:
            symbol: Trading symbol
            last_price: Last traded price
            bid: Current bid price
            ask: Current ask price
            high: Day's high price
            low: Day's low price
            close: Previous close price
            volume: Trading volume
            timestamp: Data timestamp
        """
        self.symbol = symbol
        self.last_price = last_price
        self.bid = bid
        self.ask = ask
        self.high = high
        self.low = low
        self.close = close
        self.volume = volume
        self.timestamp = timestamp or datetime.now()
        
        # Backward compatibility
        self.price = last_price
    
    def __repr__(self) -> str:
        return (f"MarketData(symbol='{self.symbol}', last_price=${self.last_price:.2f}, "
                f"timestamp={self.timestamp.strftime('%H:%M:%S')})")