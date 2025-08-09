"""
Abstract interfaces for data providers
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional, Dict

from .models import Position, AccountInfo, MarketData


class IDataProvider(ABC):
    """Abstract interface for data providers"""
    
    @abstractmethod
    async def connect(self) -> bool:
        """
        Connect to the data source.
        
        Returns:
            True if connection successful, False otherwise
        """
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Disconnect from the data source"""
        pass
    
    @abstractmethod
    async def get_account_info(self) -> Optional[AccountInfo]:
        """
        Get account information including net liquidation value.
        
        Returns:
            AccountInfo object or None if failed
        """
        pass
    
    @abstractmethod
    async def get_positions(self) -> List[Position]:
        """
        Get current portfolio positions.
        
        Returns:
            List of Position objects
        """
        pass
    
    @abstractmethod
    async def get_market_data(self, symbol: str) -> Optional[MarketData]:
        """
        Get current market data for a symbol.
        
        Args:
            symbol: Trading symbol
            
        Returns:
            MarketData object or None if failed
        """
        pass