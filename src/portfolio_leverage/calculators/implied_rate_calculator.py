#!/usr/bin/env python3
"""
Implied Interest Rate Calculator for Deep ITM LEAPS
Based on put-call parity and academic research

This module calculates the implied financing rate (effective leverage cost) embedded 
in deep in-the-money LEAPS using rigorous financial theory.

Mathematical Foundation:
From put-call parity with dividends: C - P = S*e^(-qT) - K*e^(-rT)
For deep ITM calls where P ≈ 0: C ≈ S*e^(-qT) - K*e^(-rT)
Solving for r: r = -(1/T) * ln((S*e^(-qT) - C) / K)

With discrete dividends: r = -(1/T) * ln((S - C - D) / K)
where D = PV(dividends) = Σ(d_i * e^(-r*t_i))

References:
- Ayres & Nalebuff (2008): "Lifecycle Investing and Leverage"
- Put-call parity theory with dividend adjustments
- Academic literature on LEAPS financing costs
"""

import numpy as np
import pandas as pd
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Tuple, Dict, Any
from ..data_providers import Position, MarketData

logger = logging.getLogger(__name__)


class ImpliedRateAnalysis:
    """Data class for implied rate analysis results"""
    
    def __init__(self, position_symbol: str, method: str, implied_rate: float,
                 confidence: str, time_to_expiry: float, underlying_price: float,
                 strike_price: Optional[float] = None, option_price: Optional[float] = None,
                 dividend_yield: Optional[float] = None, pv_dividends: Optional[float] = None,
                 intrinsic_value: Optional[float] = None, time_value: Optional[float] = None):
        self.position_symbol = position_symbol
        self.method = method
        self.implied_rate = implied_rate
        self.confidence = confidence
        self.time_to_expiry = time_to_expiry
        self.underlying_price = underlying_price
        self.strike_price = strike_price
        self.option_price = option_price
        self.dividend_yield = dividend_yield
        self.pv_dividends = pv_dividends
        self.intrinsic_value = intrinsic_value
        self.time_value = time_value


class DividendYieldCalculator:
    """
    Calculate historical dividend yields for accurate implied rate calculations
    """
    
    @staticmethod
    def get_historical_dividend_yield(symbol: str, years: int = 5) -> float:
        """
        Calculate average dividend yield over the specified number of years.
        
        For this implementation, we'll use known approximate yields for major ETFs/stocks.
        In production, this would fetch actual historical data from a financial API.
        
        Args:
            symbol: Stock/ETF symbol
            years: Number of years to look back (default 5)
            
        Returns:
            Average annual dividend yield as decimal (e.g., 0.018 for 1.8%)
        """
        # Historical 5-year average dividend yields (approximate)
        historical_yields = {
            'SPY': 0.0178,    # SPDR S&P 500 ETF: ~1.78% average
            'QQQ': 0.0068,    # Invesco QQQ Trust: ~0.68% average  
            'IWM': 0.0142,    # iShares Russell 2000: ~1.42% average
            'DIA': 0.0198,    # SPDR Dow Jones: ~1.98% average
            'VTI': 0.0174,    # Vanguard Total Stock: ~1.74% average
            'AAPL': 0.0062,   # Apple: ~0.62% average
            'MSFT': 0.0072,   # Microsoft: ~0.72% average
            'AMZN': 0.0000,   # Amazon: No dividends
            'GOOGL': 0.0000,  # Google: No dividends
            'TSLA': 0.0000,   # Tesla: No dividends
            'BRK.B': 0.0000,  # Berkshire Hathaway: No dividends
            'NVDA': 0.0035,   # NVIDIA: ~0.35% average
            'META': 0.0000,   # Meta: Started dividends recently
            'JPM': 0.0285,    # JPMorgan Chase: ~2.85% average
            'JNJ': 0.0265,    # Johnson & Johnson: ~2.65% average
            'PG': 0.0245,     # Procter & Gamble: ~2.45% average
            'KO': 0.0305,     # Coca-Cola: ~3.05% average
            'PFE': 0.0385,    # Pfizer: ~3.85% average
            'XOM': 0.0565,    # Exxon Mobil: ~5.65% average
            'T': 0.0685,      # AT&T: ~6.85% average (high due to cuts)
            'VZ': 0.0485,     # Verizon: ~4.85% average
        }
        
        # Clean symbol (remove any suffixes)
        clean_symbol = symbol.upper().replace('.B', 'B').replace('-', '.')
        
        if clean_symbol in historical_yields:
            yield_rate = historical_yields[clean_symbol]
            logger.info(f"Using historical 5-year average dividend yield for {symbol}: {yield_rate:.4f} ({yield_rate:.2%})")
            return yield_rate
        else:
            # Default estimate based on asset type
            if any(etf in clean_symbol for etf in ['SPY', 'QQQ', 'IWM', 'DIA', 'VTI', 'VEA', 'VWO']):
                default_yield = 0.015  # 1.5% for ETFs
            else:
                default_yield = 0.020  # 2.0% for individual stocks
            
            logger.warning(f"No historical data for {symbol}, using default yield: {default_yield:.4f} ({default_yield:.2%})")
            return default_yield
    
    @staticmethod
    def calculate_discrete_dividend_pv(dividends: List[Tuple[float, float]], 
                                     risk_free_rate: float = 0.05) -> float:
        """
        Calculate present value of discrete dividend payments.
        
        Args:
            dividends: List of (dividend_amount, time_to_payment_years) tuples
            risk_free_rate: Risk-free rate for discounting
            
        Returns:
            Present value of all dividend payments
        """
        if not dividends:
            return 0.0
            
        pv_total = 0.0
        for dividend_amount, time_to_payment in dividends:
            if time_to_payment > 0:
                pv = dividend_amount * np.exp(-risk_free_rate * time_to_payment)
                pv_total += pv
                
        return pv_total


class ImpliedRateCalculator:
    """
    Calculate implied interest rates from LEAPS using academic financial models.
    
    This calculator implements rigorous put-call parity based formulas to determine
    the effective financing cost embedded in deep ITM LEAPS positions.
    """
    
    def __init__(self, risk_free_rate: float = 0.05):
        """
        Initialize the calculator.
        
        Args:
            risk_free_rate: Current risk-free rate (default 5%)
        """
        self.risk_free_rate = risk_free_rate
        self.dividend_calculator = DividendYieldCalculator()
        
    def calculate_deep_itm_leaps_rate_continuous(self, position: Position, 
                                               underlying_price: float,
                                               dividend_yield: Optional[float] = None) -> Optional[ImpliedRateAnalysis]:
        """
        Calculate implied financing rate using continuous dividend yield model.
        
        Formula: r = -(1/T) * ln((S*e^(-qT) - C) / K)
        
        This is the primary method based on put-call parity with continuous dividends.
        
        Args:
            position: Option position (must be deep ITM call)
            underlying_price: Current underlying asset price
            dividend_yield: Annual dividend yield (if None, will be calculated)
            
        Returns:
            ImpliedRateAnalysis object or None if calculation fails
        """
        if position.sec_type != 'OPT' or not position.strike or not position.expiry:
            return None
            
        try:
            # Calculate time to expiry in years
            if isinstance(position.expiry, str):
                expiry_date = datetime.strptime(position.expiry, '%Y%m%d')
            else:
                expiry_date = position.expiry
                
            time_to_expiry = (expiry_date - datetime.now()).days / 365.25
            
            if time_to_expiry <= 0:
                return None
                
            # Get option price per share
            option_price = position.market_value / abs(position.quantity) / 100
            strike = position.strike
            
            # Get or calculate dividend yield
            if dividend_yield is None:
                dividend_yield = self.dividend_calculator.get_historical_dividend_yield(position.symbol)
            
            # Calculate implied rate using continuous dividend formula
            # r = -(1/T) * ln((S*e^(-qT) - C) / K)
            S_adjusted = underlying_price * np.exp(-dividend_yield * time_to_expiry)
            numerator = S_adjusted - option_price
            
            if numerator <= 0 or strike <= 0:
                logger.warning(f"Invalid calculation parameters for {position.symbol}: numerator={numerator}, strike={strike}")
                return None
                
            implied_rate = -(1/time_to_expiry) * np.log(numerator / strike)
            
            # Calculate additional metrics for analysis
            intrinsic_value = max(0, underlying_price - strike)
            time_value = option_price - intrinsic_value
            
            # Determine confidence based on option characteristics
            moneyness = underlying_price / strike if strike > 0 else 1
            time_value_ratio = time_value / intrinsic_value if intrinsic_value > 0 else float('inf')
            
            # High confidence for deep ITM with low time value
            if moneyness > 1.25 and time_value_ratio < 0.05 and time_to_expiry > 0.5:
                confidence = "High"
            elif moneyness > 1.15 and time_value_ratio < 0.10 and time_to_expiry > 0.25:
                confidence = "Medium"
            else:
                confidence = "Low"
                
            return ImpliedRateAnalysis(
                position_symbol=position.symbol,
                method="Deep ITM LEAPS - Continuous Dividends",
                implied_rate=implied_rate,
                confidence=confidence,
                time_to_expiry=time_to_expiry,
                underlying_price=underlying_price,
                strike_price=strike,
                option_price=option_price,
                dividend_yield=dividend_yield,
                pv_dividends=underlying_price * dividend_yield * time_to_expiry,
                intrinsic_value=intrinsic_value,
                time_value=time_value
            )
            
        except Exception as e:
            logger.warning(f"Failed to calculate continuous dividend rate for {position.symbol}: {e}")
            return None
    
    def calculate_deep_itm_leaps_rate_discrete(self, position: Position,
                                             underlying_price: float,
                                             expected_dividends: Optional[List[Tuple[float, float]]] = None) -> Optional[ImpliedRateAnalysis]:
        """
        Calculate implied financing rate using discrete dividend payments.
        
        Formula: r = -(1/T) * ln((S - C - D) / K)
        where D = PV(dividends) = Σ(d_i * e^(-r*t_i))
        
        Args:
            position: Option position (must be deep ITM call)
            underlying_price: Current underlying asset price
            expected_dividends: List of (dividend_amount, time_to_payment_years) tuples
            
        Returns:
            ImpliedRateAnalysis object or None if calculation fails
        """
        if position.sec_type != 'OPT' or not position.strike or not position.expiry:
            return None
            
        try:
            # Calculate time to expiry in years
            if isinstance(position.expiry, str):
                expiry_date = datetime.strptime(position.expiry, '%Y%m%d')
            else:
                expiry_date = position.expiry
                
            time_to_expiry = (expiry_date - datetime.now()).days / 365.25
            
            if time_to_expiry <= 0:
                return None
                
            # Get option price per share
            option_price = position.market_value / abs(position.quantity) / 100
            strike = position.strike
            
            # Estimate expected dividends if not provided
            if expected_dividends is None:
                dividend_yield = self.dividend_calculator.get_historical_dividend_yield(position.symbol)
                # Assume quarterly dividends
                quarterly_dividend = (underlying_price * dividend_yield) / 4
                expected_dividends = []
                
                # Generate quarterly dividend schedule
                current_time = 0.25  # First dividend in 3 months
                while current_time < time_to_expiry:
                    expected_dividends.append((quarterly_dividend, current_time))
                    current_time += 0.25
            
            # Calculate PV of discrete dividends (iterative solution)
            # Start with risk-free rate as initial guess
            r_guess = self.risk_free_rate
            
            for iteration in range(10):  # Maximum 10 iterations
                pv_dividends = self.dividend_calculator.calculate_discrete_dividend_pv(
                    expected_dividends, r_guess
                )
                
                # Calculate new implied rate
                numerator = underlying_price - option_price - pv_dividends
                
                if numerator <= 0 or strike <= 0:
                    break
                    
                r_new = -(1/time_to_expiry) * np.log(numerator / strike)
                
                # Check for convergence
                if abs(r_new - r_guess) < 0.0001:  # 0.01% tolerance
                    break
                    
                r_guess = r_new
            
            implied_rate = r_guess
            
            # Calculate additional metrics
            intrinsic_value = max(0, underlying_price - strike)
            time_value = option_price - intrinsic_value
            
            # Determine confidence
            moneyness = underlying_price / strike if strike > 0 else 1
            time_value_ratio = time_value / intrinsic_value if intrinsic_value > 0 else float('inf')
            
            if moneyness > 1.25 and time_value_ratio < 0.05 and time_to_expiry > 0.5:
                confidence = "High"
            elif moneyness > 1.15 and time_value_ratio < 0.10 and time_to_expiry > 0.25:
                confidence = "Medium"
            else:
                confidence = "Low"
                
            return ImpliedRateAnalysis(
                position_symbol=position.symbol,
                method="Deep ITM LEAPS - Discrete Dividends",
                implied_rate=implied_rate,
                confidence=confidence,
                time_to_expiry=time_to_expiry,
                underlying_price=underlying_price,
                strike_price=strike,
                option_price=option_price,
                dividend_yield=sum(div[0] for div in expected_dividends) / underlying_price,
                pv_dividends=pv_dividends,
                intrinsic_value=intrinsic_value,
                time_value=time_value
            )
            
        except Exception as e:
            logger.warning(f"Failed to calculate discrete dividend rate for {position.symbol}: {e}")
            return None
    
    def calculate_portfolio_weighted_rate(self, positions: List[Position],
                                        net_liquidation: float,
                                        get_underlying_price_func) -> Optional[ImpliedRateAnalysis]:
        """
        Calculate portfolio-weighted implied financing rate.
        
        Args:
            positions: List of option positions
            net_liquidation: Portfolio net liquidation value
            get_underlying_price_func: Function to get underlying prices
            
        Returns:
            Portfolio-weighted ImpliedRateAnalysis
        """
        try:
            option_positions = [p for p in positions if p.sec_type == 'OPT' and p.expiry and p.strike]
            
            if not option_positions:
                return None
                
            total_notional = 0
            weighted_rate = 0
            
            for position in option_positions:
                # This would need to be async in the real implementation
                # For now, we'll skip the async call and use a placeholder
                notional = abs(position.market_value)
                
                # Calculate rate for this position (using continuous method)
                rate_analysis = self.calculate_deep_itm_leaps_rate_continuous(
                    position, position.strike * 1.5  # Placeholder underlying price
                )
                
                if rate_analysis and rate_analysis.confidence in ['High', 'Medium']:
                    total_notional += notional
                    weighted_rate += rate_analysis.implied_rate * notional
            
            if total_notional == 0:
                return None
                
            portfolio_rate = weighted_rate / total_notional
            
            return ImpliedRateAnalysis(
                position_symbol="PORTFOLIO",
                method="Portfolio Weighted Average",
                implied_rate=portfolio_rate,
                confidence="Medium",
                time_to_expiry=0,  # Not applicable for portfolio
                underlying_price=0,  # Not applicable for portfolio
                strike_price=None,
                option_price=None
            )
            
        except Exception as e:
            logger.warning(f"Failed to calculate portfolio weighted rate: {e}")
            return None
    
    async def calculate_all_implied_rates(self, positions: List[Position],
                                        net_liquidation: float,
                                        get_underlying_price_func) -> List[ImpliedRateAnalysis]:
        """
        Calculate all applicable implied rates using academic models.
        
        Args:
            positions: List of portfolio positions
            net_liquidation: Portfolio net liquidation value
            get_underlying_price_func: Function to get underlying prices
            
        Returns:
            List of ImpliedRateAnalysis objects
        """
        results = []
        
        for position in positions:
            if position.sec_type == 'OPT' and position.strike and position.expiry:
                try:
                    # Get underlying price
                    underlying_data = await get_underlying_price_func(position.symbol)
                    if underlying_data and underlying_data.last_price > 0:
                        underlying_price = underlying_data.last_price
                        
                        # Check if this is a deep ITM call (moneyness > 1.1)
                        moneyness = underlying_price / position.strike if position.strike > 0 else 0
                        
                        if moneyness > 1.1:  # Only calculate for ITM calls
                            # Continuous dividend method (primary)
                            continuous_rate = self.calculate_deep_itm_leaps_rate_continuous(
                                position, underlying_price
                            )
                            if continuous_rate:
                                results.append(continuous_rate)
                            
                            # Discrete dividend method (secondary)
                            discrete_rate = self.calculate_deep_itm_leaps_rate_discrete(
                                position, underlying_price
                            )
                            if discrete_rate:
                                results.append(discrete_rate)
                        else:
                            logger.info(f"Skipping {position.symbol} - not deep ITM (moneyness: {moneyness:.2f})")
                            
                except Exception as e:
                    logger.warning(f"Failed to calculate rates for {position.symbol}: {e}")
        
        return results
    
    def format_rate_analysis(self, analyses: List[ImpliedRateAnalysis]) -> pd.DataFrame:
        """
        Format implied rate analyses into a readable DataFrame.
        
        Args:
            analyses: List of ImpliedRateAnalysis objects
            
        Returns:
            Formatted pandas DataFrame
        """
        if not analyses:
            return pd.DataFrame()
        
        data = []
        for analysis in analyses:
            data.append({
                'Symbol': analysis.position_symbol,
                'Method': analysis.method,
                'Implied Rate': f"{analysis.implied_rate:.2%}",
                'Confidence': analysis.confidence,
                'Time to Expiry': f"{analysis.time_to_expiry:.2f}y" if analysis.time_to_expiry > 0 else "N/A",
                'Underlying Price': f"${analysis.underlying_price:.2f}" if analysis.underlying_price > 0 else "N/A",
                'Strike Price': f"${analysis.strike_price:.2f}" if analysis.strike_price else "N/A",
                'Option Price': f"${analysis.option_price:.2f}" if analysis.option_price else "N/A",
                'Dividend Yield': f"{analysis.dividend_yield:.2%}" if analysis.dividend_yield else "N/A",
                'Intrinsic Value': f"${analysis.intrinsic_value:.2f}" if analysis.intrinsic_value else "N/A",
                'Time Value': f"${analysis.time_value:.2f}" if analysis.time_value else "N/A",
                'vs Risk-Free': f"{(analysis.implied_rate - self.risk_free_rate):.2%}"
            })
        
        return pd.DataFrame(data)
    
    def summarize_funding_costs(self, analyses: List[ImpliedRateAnalysis]) -> Dict[str, Any]:
        """
        Summarize the funding cost implications of the implied rates.
        
        Args:
            analyses: List of ImpliedRateAnalysis objects
            
        Returns:
            Dictionary with funding cost summary
        """
        if not analyses:
            return {"status": "No data available"}
        
        # Filter for high and medium confidence results
        reliable_rates = [a.implied_rate for a in analyses if a.confidence in ['High', 'Medium']]
        
        if not reliable_rates:
            return {"status": "Insufficient reliable data"}
        
        avg_rate = np.mean(reliable_rates)
        min_rate = min(reliable_rates)
        max_rate = max(reliable_rates)
        std_rate = np.std(reliable_rates)
        
        # Categorize funding cost relative to risk-free rate
        premium = avg_rate - self.risk_free_rate
        
        if premium <= -0.01:  # More than 100 bps below risk-free
            cost_category = "Exceptionally Low Cost"
            interpretation = "LEAPS providing below-market financing"
        elif premium <= 0.0:
            cost_category = "Low Cost"
            interpretation = "Favorable financing conditions"
        elif premium <= 0.02:  # Within 200 bps of risk-free
            cost_category = "Moderate Cost"
            interpretation = "Reasonable financing costs"
        else:
            cost_category = "High Cost"
            interpretation = "Premium financing costs"
        
        return {
            "average_implied_rate": avg_rate,
            "rate_range": (min_rate, max_rate),
            "rate_std": std_rate,
            "premium_over_risk_free": premium,
            "cost_category": cost_category,
            "interpretation": interpretation,
            "number_of_estimates": len(reliable_rates),
            "risk_free_rate": self.risk_free_rate
        }