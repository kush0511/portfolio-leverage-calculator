#!/usr/bin/env python3
"""
Unit tests for the Implied Rate Calculator

Tests the academic formulas and calculations for deep ITM LEAPS implied financing rates.
"""

import unittest
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from portfolio_leverage.calculators.implied_rate_calculator import (
    ImpliedRateCalculator, 
    ImpliedRateAnalysis,
    DividendYieldCalculator
)
from portfolio_leverage.data_providers import Position


class TestDividendYieldCalculator(unittest.TestCase):
    """Test dividend yield calculations"""
    
    def setUp(self):
        self.calc = DividendYieldCalculator()
    
    def test_known_symbol_yields(self):
        """Test that known symbols return expected yields"""
        # Test major ETFs
        spy_yield = self.calc.get_historical_dividend_yield('SPY')
        self.assertAlmostEqual(spy_yield, 0.0178, places=4)
        
        qqq_yield = self.calc.get_historical_dividend_yield('QQQ')
        self.assertAlmostEqual(qqq_yield, 0.0068, places=4)
        
        # Test individual stocks
        aapl_yield = self.calc.get_historical_dividend_yield('AAPL')
        self.assertAlmostEqual(aapl_yield, 0.0062, places=4)
        
        # Test non-dividend paying stocks
        amzn_yield = self.calc.get_historical_dividend_yield('AMZN')
        self.assertEqual(amzn_yield, 0.0000)
    
    def test_unknown_symbol_defaults(self):
        """Test default yields for unknown symbols"""
        # Unknown ETF-like symbol
        unknown_etf_yield = self.calc.get_historical_dividend_yield('UNKNOWNETF')
        self.assertEqual(unknown_etf_yield, 0.015)  # ETF default
        
        # Unknown stock symbol
        unknown_stock_yield = self.calc.get_historical_dividend_yield('UNKNOWNSTOCK')
        self.assertEqual(unknown_stock_yield, 0.020)  # Stock default
    
    def test_discrete_dividend_pv(self):
        """Test present value calculation for discrete dividends"""
        # Test case: $1 dividend in 0.25 years, $1 in 0.5 years, 5% rate
        dividends = [(1.0, 0.25), (1.0, 0.5)]
        pv = self.calc.calculate_discrete_dividend_pv(dividends, 0.05)
        
        expected_pv = 1.0 * np.exp(-0.05 * 0.25) + 1.0 * np.exp(-0.05 * 0.5)
        self.assertAlmostEqual(pv, expected_pv, places=6)
    
    def test_empty_dividends(self):
        """Test PV calculation with no dividends"""
        pv = self.calc.calculate_discrete_dividend_pv([], 0.05)
        self.assertEqual(pv, 0.0)


class TestImpliedRateCalculator(unittest.TestCase):
    """Test implied rate calculations"""
    
    def setUp(self):
        self.calc = ImpliedRateCalculator(risk_free_rate=0.05)
        
        # Create a test position (SPY deep ITM call)
        expiry_date = datetime.now() + timedelta(days=365)  # 1 year
        self.test_position = Position(
            symbol='SPY',
            quantity=2,
            market_value=4400,  # $22 per share * 100 * 2 contracts
            sec_type='OPT',
            delta=0.9,
            strike=400.0,
            expiry=expiry_date
        )
    
    def test_continuous_dividend_formula(self):
        """Test the continuous dividend implied rate formula"""
        # Test parameters based on academic example
        # S=143.81, K=120, C=31.60, T=5.0, q=0.02
        # Expected result: approximately 3.94%
        
        # Create test position
        expiry_date = datetime.now() + timedelta(days=5*365)  # 5 years
        position = Position(
            symbol='SPY',
            quantity=1,
            market_value=3160,  # $31.60 per share * 100
            sec_type='OPT',
            strike=120.0,
            expiry=expiry_date
        )
        
        result = self.calc.calculate_deep_itm_leaps_rate_continuous(
            position, underlying_price=143.81, dividend_yield=0.02
        )
        
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result.implied_rate, 0.0394, places=3)  # ~3.94%
        self.assertEqual(result.method, "Deep ITM LEAPS - Continuous Dividends")
        self.assertEqual(result.confidence, "High")  # Deep ITM with 5 years
    
    def test_deep_itm_confidence_levels(self):
        """Test confidence level assignment based on moneyness and time value"""
        # High confidence: Deep ITM, low time value, long term
        expiry_date = datetime.now() + timedelta(days=730)  # 2 years
        high_conf_position = Position(
            symbol='SPY',
            quantity=1,
            market_value=22100,  # $221 per share * 100, mostly intrinsic
            sec_type='OPT',
            strike=400.0,
            expiry=expiry_date
        )
        
        result = self.calc.calculate_deep_itm_leaps_rate_continuous(
            high_conf_position, underlying_price=620.0  # Deep ITM
        )
        
        self.assertIsNotNone(result)
        self.assertEqual(result.confidence, "High")
        self.assertGreater(result.underlying_price / result.strike_price, 1.25)
    
    def test_discrete_dividend_calculation(self):
        """Test discrete dividend method with iterative solution"""
        result = self.calc.calculate_deep_itm_leaps_rate_discrete(
            self.test_position, underlying_price=620.0
        )
        
        self.assertIsNotNone(result)
        self.assertEqual(result.method, "Deep ITM LEAPS - Discrete Dividends")
        self.assertIsInstance(result.implied_rate, float)
        self.assertGreater(result.pv_dividends, 0)  # Should have some dividend PV
    
    def test_invalid_positions(self):
        """Test handling of invalid positions"""
        # Non-option position
        stock_position = Position(
            symbol='SPY',
            quantity=100,
            market_value=62000,
            sec_type='STK'
        )
        
        result = self.calc.calculate_deep_itm_leaps_rate_continuous(
            stock_position, underlying_price=620.0
        )
        self.assertIsNone(result)
        
        # Option without strike
        invalid_option = Position(
            symbol='SPY',
            quantity=1,
            market_value=2200,
            sec_type='OPT',
            strike=None,
            expiry=datetime.now() + timedelta(days=365)
        )
        
        result = self.calc.calculate_deep_itm_leaps_rate_continuous(
            invalid_option, underlying_price=620.0
        )
        self.assertIsNone(result)
    
    def test_expired_option(self):
        """Test handling of expired options"""
        expired_position = Position(
            symbol='SPY',
            quantity=1,
            market_value=2200,
            sec_type='OPT',
            strike=400.0,
            expiry=datetime.now() - timedelta(days=1)  # Expired
        )
        
        result = self.calc.calculate_deep_itm_leaps_rate_continuous(
            expired_position, underlying_price=620.0
        )
        self.assertIsNone(result)
    
    def test_negative_numerator_handling(self):
        """Test handling when calculation numerator becomes negative/invalid"""
        # Create position where S*e^(-qT) - C would be negative
        expensive_option = Position(
            symbol='SPY',
            quantity=1,
            market_value=25000,  # $250 per share, more than underlying
            sec_type='OPT',
            strike=400.0,
            expiry=datetime.now() + timedelta(days=365)
        )
        
        result = self.calc.calculate_deep_itm_leaps_rate_continuous(
            expensive_option, underlying_price=200.0  # Low underlying price
        )
        self.assertIsNone(result)
    
    def test_format_rate_analysis(self):
        """Test formatting of analysis results"""
        # Create sample analysis
        analysis = ImpliedRateAnalysis(
            position_symbol='SPY',
            method='Test Method',
            implied_rate=0.045,
            confidence='High',
            time_to_expiry=1.5,
            underlying_price=620.0,
            strike_price=400.0,
            option_price=22.0,
            dividend_yield=0.018,
            intrinsic_value=220.0,
            time_value=2.0
        )
        
        df = self.calc.format_rate_analysis([analysis])
        
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['Symbol'], 'SPY')
        self.assertEqual(df.iloc[0]['Implied Rate'], '4.50%')
        self.assertEqual(df.iloc[0]['Confidence'], 'High')
        self.assertEqual(df.iloc[0]['vs Risk-Free'], '-0.50%')  # 4.5% - 5.0%
    
    def test_funding_cost_summary(self):
        """Test funding cost summary calculations"""
        # Create multiple analyses with different rates
        analyses = [
            ImpliedRateAnalysis('SPY', 'Method1', 0.045, 'High', 1.0, 620.0),
            ImpliedRateAnalysis('SPY', 'Method2', 0.040, 'Medium', 1.0, 620.0),
            ImpliedRateAnalysis('SPY', 'Method3', 0.055, 'Low', 1.0, 620.0),  # Should be excluded
        ]
        
        summary = self.calc.summarize_funding_costs(analyses)
        
        self.assertAlmostEqual(summary['average_implied_rate'], 0.0425, places=4)  # (4.5% + 4.0%) / 2
        self.assertEqual(summary['rate_range'], (0.040, 0.045))
        self.assertAlmostEqual(summary['premium_over_risk_free'], -0.0075, places=4)  # 4.25% - 5.0%
        self.assertEqual(summary['cost_category'], 'Low Cost')
        self.assertEqual(summary['number_of_estimates'], 2)  # Only High and Medium confidence
    
    def test_empty_analysis_handling(self):
        """Test handling of empty analysis lists"""
        df = self.calc.format_rate_analysis([])
        self.assertTrue(df.empty)
        
        summary = self.calc.summarize_funding_costs([])
        self.assertEqual(summary['status'], 'No data available')


class TestImpliedRateIntegration(unittest.TestCase):
    """Integration tests for the complete implied rate calculation flow"""
    
    def setUp(self):
        self.calc = ImpliedRateCalculator(risk_free_rate=0.05)
    
    def test_realistic_spy_leaps_scenario(self):
        """Test with realistic SPY LEAPS parameters"""
        # Realistic scenario: SPY at $620, $400 strike call, 1.5 years to expiry
        expiry_date = datetime.now() + timedelta(days=int(1.5 * 365))
        position = Position(
            symbol='SPY',
            quantity=2,
            market_value=4400,  # $22 per share * 100 * 2 contracts
            sec_type='OPT',
            strike=400.0,
            expiry=expiry_date
        )
        
        # Test continuous method
        continuous_result = self.calc.calculate_deep_itm_leaps_rate_continuous(
            position, underlying_price=620.0
        )
        
        self.assertIsNotNone(continuous_result)
        self.assertGreater(continuous_result.implied_rate, -0.05)  # Should be reasonable
        self.assertLess(continuous_result.implied_rate, 0.15)      # Should not be excessive
        
        # Test discrete method
        discrete_result = self.calc.calculate_deep_itm_leaps_rate_discrete(
            position, underlying_price=620.0
        )
        
        self.assertIsNotNone(discrete_result)
        
        # Results should be similar but not identical
        rate_diff = abs(continuous_result.implied_rate - discrete_result.implied_rate)
        self.assertLess(rate_diff, 0.02)  # Within 200 bps of each other
    
    def test_multiple_positions_analysis(self):
        """Test analysis of multiple positions"""
        positions = []
        
        # Create multiple SPY positions with different strikes/expiries
        for i, (strike, days) in enumerate([(380, 365), (400, 730), (420, 1095)]):
            expiry_date = datetime.now() + timedelta(days=days)
            position = Position(
                symbol='SPY',
                quantity=1,
                market_value=2000 + i*100,  # Varying prices
                sec_type='OPT',
                strike=strike,
                expiry=expiry_date
            )
            positions.append(position)
        
        # Mock the async function for testing
        async def mock_get_price(symbol):
            mock_data = Mock()
            mock_data.last_price = 620.0
            return mock_data
        
        # This would need proper async testing in a real scenario
        # For now, test individual calculations
        for position in positions:
            result = self.calc.calculate_deep_itm_leaps_rate_continuous(
                position, underlying_price=620.0
            )
            self.assertIsNotNone(result)
            self.assertIn(result.confidence, ['High', 'Medium', 'Low'])


if __name__ == '__main__':
    # Run with verbose output
    unittest.main(verbosity=2)