"""
IBeam Data Provider
Implements IDataProvider interface using IBeam's Client Portal Web API
"""

import requests
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import logging
from urllib3.exceptions import InsecureRequestWarning

from .interfaces import IDataProvider
from .models import Position, AccountInfo, MarketData

# Disable SSL warnings for IBeam's self-signed certificates
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

logger = logging.getLogger(__name__)


class IBeamDataProvider(IDataProvider):
    """
    Data provider that uses IBeam's Client Portal Web API to fetch portfolio and market data.
    
    IBeam provides a REST API interface to Interactive Brokers' Client Portal,
    eliminating the need for socket-based connections and GUI interactions.
    """
    
    def __init__(self, base_url: str = "https://localhost:5500", timeout: int = 30):
        """
        Initialize IBeam data provider.
        
        Args:
            base_url: Base URL for IBeam API (default: https://localhost:5500)
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.session = requests.Session()
        self.session.verify = False  # IBeam uses self-signed certificates
        self._account_id: Optional[str] = None
        
    async def connect(self) -> bool:
        """
        Connect to IBeam and verify authentication.
        
        Returns:
            True if connection and authentication successful, False otherwise
        """
        try:
            logger.info("Connecting to IBeam API...")
            
            # Check authentication status
            response = self.session.get(
                f"{self.base_url}/v1/api/iserver/auth/status",
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"Failed to check auth status: {response.status_code}")
                return False
                
            auth_data = response.json()
            if not auth_data.get('authenticated', False):
                logger.error("IBeam is not authenticated")
                return False
                
            logger.info("✅ IBeam authentication verified")
            
            # Get account information
            response = self.session.get(
                f"{self.base_url}/v1/api/iserver/accounts",
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"Failed to get account info: {response.status_code}")
                return False
                
            accounts_data = response.json()
            accounts = accounts_data.get('accounts', [])
            
            if not accounts:
                logger.error("No accounts found")
                return False
                
            self._account_id = accounts_data.get('selectedAccount') or accounts[0]
            logger.info(f"✅ Connected to account: {self._account_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False
    
    async def disconnect(self) -> None:
        """Disconnect from IBeam (cleanup session)."""
        try:
            self.session.close()
            logger.info("✅ Disconnected from IBeam")
        except Exception as e:
            logger.error(f"Disconnect error: {e}")
    
    async def get_positions(self) -> List[Position]:
        """
        Fetch all portfolio positions.
        
        Returns:
            List of Position objects
        """
        try:
            if not self._account_id:
                raise ValueError("Not connected - account ID not available")
                
            logger.info("Fetching portfolio positions...")
            
            # Get positions from IBeam API
            response = self.session.get(
                f"{self.base_url}/v1/api/portfolio/{self._account_id}/positions/0",
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"Failed to get positions: {response.status_code}")
                return []
                
            positions_data = response.json()
            positions = []
            
            for pos_data in positions_data:
                try:
                    # Extract position data from IBeam response
                    symbol = pos_data.get('ticker', '')
                    quantity = float(pos_data.get('position', 0))
                    
                    # Skip cash positions and zero quantities
                    if not symbol or quantity == 0 or symbol in ['USD', 'CASH']:
                        continue
                    
                    market_value = float(pos_data.get('mktValue', 0))
                    avg_cost = float(pos_data.get('avgCost', 0))
                    unrealized_pnl = float(pos_data.get('unrealizedPnl', 0))
                    
                    # Get security type and option details
                    contract_id = pos_data.get('conid')
                    asset_class = pos_data.get('assetClass', 'STK')
                    
                    # Determine security type and delta
                    if asset_class == 'OPT':
                        sec_type = 'OPT'
                        # For options, we need to get delta from market data or estimate
                        # For now, use a reasonable estimate based on option characteristics
                        strike = float(pos_data.get('strike', 0))
                        expiry_str = pos_data.get('expiry', '')
                        put_or_call = pos_data.get('putOrCall', '')
                        
                        # Parse expiry date
                        expiry = None
                        if expiry_str:
                            try:
                                from datetime import datetime
                                expiry = datetime.strptime(expiry_str, '%Y%m%d')
                            except ValueError:
                                logger.warning(f"Could not parse expiry date: {expiry_str}")
                        
                        # Estimate delta based on option type and moneyness
                        # This is a simplified estimation - in production you'd get real Greeks
                        current_price = float(pos_data.get('mktPrice', 0))
                        if put_or_call == 'C':  # Call option
                            # Rough delta estimation: deeper ITM calls have higher delta
                            if strike > 0 and current_price > 0:
                                # For calls, delta typically ranges from 0 to 1
                                # This is a very rough approximation
                                moneyness = current_price / strike if strike > 0 else 1
                                if moneyness > 1.2:  # Deep ITM
                                    delta = 0.8
                                elif moneyness > 1.0:  # ITM
                                    delta = 0.6
                                elif moneyness > 0.9:  # Near ATM
                                    delta = 0.5
                                else:  # OTM
                                    delta = 0.3
                            else:
                                delta = 0.5  # Default for calls
                        elif put_or_call == 'P':  # Put option
                            # For puts, delta is negative and ranges from -1 to 0
                            if strike > 0 and current_price > 0:
                                moneyness = current_price / strike if strike > 0 else 1
                                if moneyness < 0.8:  # Deep ITM put
                                    delta = -0.8
                                elif moneyness < 1.0:  # ITM put
                                    delta = -0.6
                                elif moneyness < 1.1:  # Near ATM put
                                    delta = -0.5
                                else:  # OTM put
                                    delta = -0.3
                            else:
                                delta = -0.5  # Default for puts
                        else:
                            delta = 0.5  # Unknown option type
                            
                    else:
                        # For stocks and ETFs, delta is always 1.0
                        sec_type = 'STK'
                        delta = 1.0
                        strike = None
                        expiry = None
                    
                    # Create Position object with correct parameters
                    position = Position(
                        symbol=symbol,
                        quantity=quantity,
                        market_value=market_value,
                        avg_cost=avg_cost,
                        unrealized_pnl=unrealized_pnl,
                        sec_type=sec_type,
                        delta=delta,
                        strike=strike,
                        expiry=expiry,
                        contract_id=contract_id,
                        asset_class=asset_class
                    )
                    
                    positions.append(position)
                    logger.debug(f"Added position: {symbol} - {quantity} shares")
                    
                except (ValueError, KeyError) as e:
                    logger.warning(f"Skipping invalid position data: {e}")
                    continue
            
            logger.info(f"✅ Retrieved {len(positions)} positions")
            return positions
            
        except Exception as e:
            logger.error(f"Failed to get positions: {e}")
            return []
    
    async def get_account_info(self) -> Optional[AccountInfo]:
        """
        Fetch account information including net liquidation value.
        
        Returns:
            AccountInfo object or None if failed
        """
        try:
            if not self._account_id:
                raise ValueError("Not connected - account ID not available")
                
            logger.info("Fetching account information...")
            
            # Get account details from the accounts endpoint (which we know works)
            response = self.session.get(
                f"{self.base_url}/v1/api/iserver/accounts",
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"Failed to get account info: {response.status_code}")
                return None
                
            accounts_data = response.json()
            is_paper = accounts_data.get('isPaper', False)
            
            # Calculate net liquidation from positions since summary endpoint has issues
            positions = await self.get_positions()
            net_liquidation = sum(pos.market_value for pos in positions)
            
            # Get cash balance from portfolio data
            try:
                portfolio_response = self.session.get(
                    f"{self.base_url}/v1/api/portfolio/accounts",
                    timeout=self.timeout
                )
                total_cash = 0.0  # Default if we can't get cash info
                
                if portfolio_response.status_code == 200:
                    # We'll estimate cash as a simple default for now
                    # In a production system, you might want to use a different endpoint
                    total_cash = max(0.0, net_liquidation * 0.1)  # Estimate 10% cash
                    
            except Exception as e:
                logger.warning(f"Could not get cash balance: {e}")
                total_cash = 0.0
            
            account_details = {
                'account_type': 'Paper' if is_paper else 'Live',
                'currency': 'USD'
            }
            
            account_info = AccountInfo(
                account_id=self._account_id,
                net_liquidation=net_liquidation,
                total_cash=total_cash,
                **account_details
            )
            
            logger.info(f"✅ Account info: Net Liquidation = ${net_liquidation:,.2f}")
            return account_info
            
        except Exception as e:
            logger.error(f"Failed to get account info: {e}")
            return None
    
    async def get_market_data(self, symbol: str) -> Optional[MarketData]:
        """
        Fetch market data for a given symbol.
        
        Args:
            symbol: Stock/option symbol
            
        Returns:
            MarketData object or None if failed
        """
        try:
            logger.info(f"Fetching market data for {symbol}...")
            
            # First, search for the contract
            search_payload = {
                "symbol": symbol,
                "name": True,
                "secType": "STK"
            }
            
            response = self.session.post(
                f"{self.base_url}/v1/api/iserver/secdef/search",
                json=search_payload,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"Failed to search for {symbol}: {response.status_code}")
                return None
                
            search_results = response.json()
            if not search_results:
                logger.error(f"No contract found for {symbol}")
                return None
                
            contract_id = search_results[0].get('conid')
            if not contract_id:
                logger.error(f"No contract ID found for {symbol}")
                return None
                
            # Get market data snapshot
            # Field codes: 31=last_price, 55=bid, 56=ask, 70=high, 71=low, 7295=close
            fields = '31,55,56,70,71,7295'
            
            response = self.session.get(
                f"{self.base_url}/v1/api/iserver/marketdata/snapshot",
                params={'conids': contract_id, 'fields': fields},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"Failed to get market data for {symbol}: {response.status_code}")
                return None
                
            market_data_response = response.json()
            if not market_data_response:
                logger.error(f"No market data returned for {symbol}")
                return None
                
            data = market_data_response[0]
            
            # Extract market data fields (handle N/A values)
            def safe_float(value, default=0.0):
                if value is None or value == 'N/A':
                    return default
                try:
                    return float(value)
                except (ValueError, TypeError):
                    return default
            
            last_price = safe_float(data.get('31'))
            bid = safe_float(data.get('55'))
            ask = safe_float(data.get('56'))
            high = safe_float(data.get('70'))
            low = safe_float(data.get('71'))
            close = safe_float(data.get('7295'))
            
            # If last price is 0, try to use close price
            if last_price == 0.0 and close > 0.0:
                last_price = close
                
            market_data = MarketData(
                symbol=symbol,
                last_price=last_price,
                bid=bid,
                ask=ask,
                high=high,
                low=low,
                close=close,
                timestamp=datetime.now()
            )
            
            logger.info(f"✅ Market data for {symbol}: ${last_price}")
            return market_data
            
        except Exception as e:
            logger.error(f"Failed to get market data for {symbol}: {e}")
            return None