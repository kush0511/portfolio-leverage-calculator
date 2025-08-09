#!/usr/bin/env python3
"""
Portfolio Leverage Calculator - Business Logic Layer
Pure business logic for calculating portfolio leverage using the provided formulas
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Tuple, Dict
from ..data_providers import IDataProvider, Position, AccountInfo, MarketData
from .implied_rate_calculator import ImpliedRateCalculator

logger = logging.getLogger(__name__)

class LeverageCalculator:
    """Business logic for calculating portfolio leverage"""
    
    def __init__(self, data_provider: IDataProvider):
        """
        Initialize the leverage calculator with a data provider
        
        Args:
            data_provider: Implementation of IDataProvider interface
        """
        self.data_provider = data_provider
        self.implied_rate_calculator = ImpliedRateCalculator()
    
    def calculate_option_greeks(self, S: float, K: float, T: float, r: float = 0.05, 
                              sigma: float = 0.3, option_type: str = 'C') -> Tuple[float, float]:
        """
        Calculate option Greeks using Black-Scholes approximation
        
        Args:
            S: Current stock price
            K: Strike price
            T: Time to expiry (in years)
            r: Risk-free rate
            sigma: Volatility
            option_type: 'C' for call, 'P' for put
            
        Returns:
            Tuple of (delta, implied_volatility)
        """
        try:
            if T <= 0:
                return 0.0, sigma
            
            # Black-Scholes delta calculation
            d1 = (np.log(S/K) + (r + 0.5*sigma**2)*T) / (sigma*np.sqrt(T))
            
            if option_type == 'C':
                delta = np.exp(-r*T) * 0.5 * (1 + np.sign(d1))
            else:  # Put option
                delta = np.exp(-r*T) * -0.5 * (1 - np.sign(d1))
            
            return delta, sigma
            
        except Exception as e:
            print(f"❌ Error calculating Greeks: {e}")
            return 0.0, sigma
    
    def calculate_put_call_parity_rate(self, S: float, C: float, P: float, K: float, 
                                      T: float, q: float = 0.0) -> float:
        """
        Calculate implied risk-free rate from put-call parity
        
        Formula: r = -1/T * ln((S * e^(-qT) - (C - P)) / K)
        
        Args:
            S: Current stock price
            C: Call option price
            P: Put option price
            K: Strike price
            T: Time to expiry (in years)
            q: Dividend yield
            
        Returns:
            Implied risk-free rate
        """
        try:
            if T <= 0:
                return 0.05  # Default rate
            
            # Put-call parity: C - P = S * e^(-qT) - K * e^(-rT)
            # Solving for r: r = -1/T * ln((S * e^(-qT) - (C - P)) / K)
            
            numerator = S * np.exp(-q * T) - (C - P)
            if numerator <= 0 or K <= 0:
                return 0.05  # Default rate
            
            r = -np.log(numerator / K) / T
            return max(0.0, min(0.2, r))  # Clamp between 0% and 20%
            
        except Exception as e:
            print(f"❌ Error calculating put-call parity rate: {e}")
            return 0.05  # Default rate
    
    def calculate_exposure(self, delta: float, S: float, quantity: float, 
                          multiplier: int = 1) -> float:
        """
        Calculate position exposure using delta-adjusted notional
        
        Formula: E = Δ × S × N_contracts × multiplier
        
        Args:
            delta: Position delta
            S: Current price
            quantity: Number of contracts
            multiplier: Contract multiplier (100 for options, 1 for stocks)
            
        Returns:
            Position exposure
        """
        return delta * S * quantity * multiplier
    
    def calculate_portfolio_leverage(self, total_exposure: float, 
                                   net_liquidation: float) -> float:
        """
        Calculate portfolio leverage ratio
        
        Formula: L = (sum E_i) / (net_liquidation_value)
        
        Args:
            total_exposure: Sum of all position exposures
            net_liquidation: Net liquidation value of the account
            
        Returns:
            Portfolio leverage ratio
        """
        if net_liquidation <= 0:
            return 0.0
        
        return total_exposure / net_liquidation
    
    async def process_positions(self, positions: List[Position]) -> pd.DataFrame:
        """
        Process positions and calculate exposure for each
        
        Args:
            positions: List of Position objects
            
        Returns:
            DataFrame with calculated metrics
        """
        position_data = []
        today = datetime.now()
        
        for position in positions:
            quantity = position.quantity
            delta = position.delta
            
            # Initialize variables
            T = 0.0
            r = 0.05  # Default rate
            q = 0.0   # Dividend yield (simplified)
            
            if position.sec_type == 'OPT':
                # For options, we need the UNDERLYING price, not the option price
                # The exposure formula is: E = delta × S_underlying × contracts × 100
                
                # Get the underlying asset price
                try:
                    underlying_symbol = position.symbol  # e.g., 'SPY'
                    underlying_data = await self.data_provider.get_market_data(underlying_symbol)
                    if underlying_data and underlying_data.last_price > 0:
                        S = underlying_data.last_price
                    else:
                        # Fallback estimation for SPY
                        if position.symbol == 'SPY' and position.strike:
                            option_price = position.current_price
                            strike = position.strike
                            # For deep ITM calls: underlying ≈ strike + intrinsic_value + time_value
                            # Rough estimate: underlying = option_price + strike (for deep ITM)
                            S = strike + (option_price - max(0, option_price - strike)) * 2
                        else:
                            S = position.current_price  # Last resort
                except Exception as e:
                    logger.warning(f"Could not get underlying price for {position.symbol}: {e}")
                    S = position.current_price
                
                if position.expiry:
                    if isinstance(position.expiry, str):
                        expiry = datetime.strptime(position.expiry, '%Y%m%d')
                    else:
                        expiry = position.expiry
                    T = (expiry - today).days / 365
                
                K = position.strike if position.strike else S
                
                # Recalculate delta for options if we have proper data
                if T > 0 and K > 0:
                    delta, sigma = self.calculate_option_greeks(S, K, T, r, 0.3, 'C')
                
                # For options, use multiplier of 100
                multiplier = 100
            else:
                # For stocks, use the stock price directly
                S = position.current_price
                delta = 1.0  # Stock delta is 1
                multiplier = 1
            
            # Calculate exposure
            E = self.calculate_exposure(delta, S, quantity, multiplier)
            
            position_data.append({
                'symbol': position.symbol,
                'secType': position.sec_type,
                'quantity': quantity,
                'S': S,  # Current price
                'K': position.strike if position.strike else S,  # Strike price
                'T': T,  # Time to expiry
                'r': r,  # Risk-free rate
                'q': q,  # Dividend yield
                'delta': delta,
                'E': E,  # Exposure
                'multiplier': multiplier
            })
        
        return pd.DataFrame(position_data)
    
    async def calculate_leverage(self) -> Tuple[Optional[pd.DataFrame], Optional[float]]:
        """
        Main method to calculate portfolio leverage
        
        Returns:
            Tuple of (position_dataframe, leverage_ratio)
        """
        print("🚀 Starting Portfolio Leverage Calculation")
        print("=" * 50)
        
        try:
            # Connect to data provider
            if not await self.data_provider.connect():
                return None, None
            
            # Get account information
            account_info = await self.data_provider.get_account_info()
            if not account_info:
                print("❌ Could not retrieve account information")
                return None, None
            
            # Get positions
            positions = await self.data_provider.get_positions()
            if not positions:
                print("📭 No positions found")
                return None, None
            
            # Process positions
            df = await self.process_positions(positions)
            
            if df.empty:
                print("📭 No valid positions to calculate leverage for")
                return None, None
            
            # Calculate total exposure
            total_exposure = df['E'].sum()
            
            # Calculate portfolio leverage
            leverage = self.calculate_portfolio_leverage(total_exposure, account_info.net_liquidation)
            
            # Display results
            await self._display_results(df, account_info, leverage, positions)
            
            return df, leverage
            
        except Exception as e:
            print(f"❌ Error calculating portfolio leverage: {e}")
            import traceback
            traceback.print_exc()
            return None, None
        
        finally:
            # Disconnect
            await self.data_provider.disconnect()
    
    async def _display_results(self, df: pd.DataFrame, account_info: AccountInfo, leverage: float, positions: List[Position]):
        """Display calculation results"""
        print(f"\n📊 Position Summary:")
        print(f"Total Positions: {len(df)}")
        print(f"Total Exposure: ${df['E'].sum():,.2f}")
        print(f"Net Liquidation: ${account_info.net_liquidation:,.2f}")
        
        print(f"\n🎯 Portfolio Leverage: {leverage:.3f}")
        print(f"📈 Leverage Ratio: {leverage:.1%}")
        
        # Display detailed results
        print(f"\n📋 Detailed Position Analysis:")
        print("-" * 80)
        print(f"{'Symbol':<10} {'Type':<6} {'Qty':<8} {'Price':<10} {'Delta':<8} {'Exposure':<12} {'% of Total':<10}")
        print("-" * 80)
        
        for _, row in df.iterrows():
            exposure_pct = (row['E'] / df['E'].sum()) * 100
            print(f"{row['symbol']:<10} {row['secType']:<6} {row['quantity']:<8.0f} "
                  f"${row['S']:<9.2f} {row['delta']:<8.3f} ${row['E']:<11,.0f} {exposure_pct:<9.1f}%")
        
        print("-" * 80)
        print(f"{'TOTAL':<10} {'':<6} {'':<8} {'':<10} {'':<8} ${df['E'].sum():<11,.0f} {'100.0':<9}%")
        
        # Risk analysis
        print(f"\n⚠️ Risk Analysis:")
        print(f"• Total Portfolio Exposure: ${df['E'].sum():,.2f}")
        print(f"• Net Account Value: ${account_info.net_liquidation:,.2f}")
        print(f"• Leverage Ratio: {leverage:.1%}")
        
        if leverage > 2.0:
            print("🚨 HIGH LEVERAGE WARNING: Leverage ratio exceeds 200%")
        elif leverage > 1.5:
            print("⚠️ MODERATE LEVERAGE: Leverage ratio exceeds 150%")
        else:
            print("✅ NORMAL LEVERAGE: Leverage ratio is within normal range")
            
        # Calculate and display implied interest rates
        await self._display_implied_rates(positions, account_info.net_liquidation)
    
    async def _display_implied_rates(self, positions: List[Position], net_liquidation: float) -> None:
        """
        Calculate and display implied interest rate analysis.
        
        Args:
            positions: List of portfolio positions
            net_liquidation: Portfolio net liquidation value
        """
        try:
            print(f"\n💰 Implied Interest Rate Analysis:")
            print("-" * 60)
            
            implied_rates = await self.implied_rate_calculator.calculate_all_implied_rates(
                positions, net_liquidation, self.data_provider.get_market_data
            )
            
            if implied_rates:
                # Display rate analysis table
                rate_df = self.implied_rate_calculator.format_rate_analysis(implied_rates)
                if not rate_df.empty:
                    print(rate_df.to_string(index=False))
                    
                # Display funding cost summary
                funding_summary = self.implied_rate_calculator.summarize_funding_costs(implied_rates)
                if funding_summary:
                    print(f"\n💸 Funding Cost Summary:")
                    print(f"• Average Implied Rate: {funding_summary.get('average_implied_rate', 0):.2%}")
                    if 'rate_range' in funding_summary:
                        min_rate, max_rate = funding_summary['rate_range']
                        print(f"• Rate Range: {min_rate:.2%} - {max_rate:.2%}")
                    print(f"• Premium over Risk-Free: {funding_summary.get('premium_over_risk_free', 0):.2%}")
                    print(f"• Cost Category: {funding_summary.get('cost_category', 'Unknown')}")
                    print(f"• Interpretation: {funding_summary.get('interpretation', 'No interpretation available')}")
                    
                    if funding_summary.get('portfolio_funding_rate'):
                        print(f"• Portfolio Funding Rate: {funding_summary['portfolio_funding_rate']:.2%}")
            else:
                print("⚠️ Unable to calculate implied rates - insufficient option data")
                
        except Exception as e:
            logger.warning(f"Failed to calculate implied rates: {e}")
            print("⚠️ Implied rate calculation unavailable")

class LeverageAnalysis:
    """Additional analysis methods for portfolio leverage"""
    
    @staticmethod
    def calculate_concentration_risk(df: pd.DataFrame) -> Dict[str, float]:
        """Calculate concentration risk metrics"""
        if df.empty:
            return {}
        
        total_exposure = df['E'].sum()
        concentration_metrics = {}
        
        # Largest position concentration
        max_exposure = df['E'].max()
        concentration_metrics['largest_position_pct'] = (max_exposure / total_exposure) * 100
        
        # Top 5 positions concentration
        top_5_exposure = df.nlargest(5, 'E')['E'].sum()
        concentration_metrics['top_5_pct'] = (top_5_exposure / total_exposure) * 100
        
        # Sector concentration (if sector data available)
        if 'sector' in df.columns:
            sector_concentration = df.groupby('sector')['E'].sum() / total_exposure * 100
            concentration_metrics['max_sector_pct'] = sector_concentration.max()
        
        return concentration_metrics
    
    @staticmethod
    def calculate_risk_metrics(df: pd.DataFrame, leverage: float) -> Dict[str, float]:
        """Calculate additional risk metrics"""
        risk_metrics = {
            'leverage_ratio': leverage,
            'total_exposure': df['E'].sum() if not df.empty else 0,
            'position_count': len(df) if not df.empty else 0,
            'avg_position_size': df['E'].mean() if not df.empty else 0,
            'position_size_std': df['E'].std() if not df.empty else 0
        }
        
        return risk_metrics 