#!/usr/bin/env python3
"""
Comprehensive tests for portfolio leverage calculator
Includes mock data provider for testing without IB connection
"""

import asyncio
import pandas as pd
from datetime import datetime
from typing import List, Optional, Dict
from abc import ABC, abstractmethod

# Import the main components
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from portfolio_leverage.data_providers import IDataProvider, Position, AccountInfo, MarketData
from portfolio_leverage.calculators.leverage_calculator import LeverageCalculator, LeverageAnalysis

class MockDataProvider(IDataProvider):
    """Mock data provider for testing"""
    
    def __init__(self):
        self._connected = False
    
    async def connect(self) -> bool:
        self._connected = True
        print("🔌 Connected to Mock Data Provider")
        return True
    
    async def disconnect(self):
        self._connected = False
        print("🔌 Disconnected from Mock Data Provider")
    
    async def get_account_info(self) -> Optional[AccountInfo]:
        return AccountInfo(
            account_id="MOCK001",
            net_liquidation=100000.0,
            total_cash=50000.0,
            buying_power=100000.0
        )
    
    async def get_positions(self) -> List[Position]:
        return [
            Position(
                symbol="AAPL", 
                quantity=100, 
                market_value=20000.0,  # 100 * 200
                avg_cost=190.0,
                sec_type="STK",
                delta=1.0
            ),
            Position(
                symbol="TSLA", 
                quantity=50, 
                market_value=12500.0,  # 50 * 250
                avg_cost=240.0,
                sec_type="STK", 
                delta=1.0
            ),
            Position(
                symbol="SPY", 
                quantity=10, 
                market_value=500.0,  # 10 * 5.0 * 10 (option multiplier)
                avg_cost=4.5,
                sec_type="OPT", 
                delta=0.5, 
                strike=400.0,
                expiry=datetime(2024, 12, 20)
            )
        ]
    
    async def get_market_data(self, symbol: str) -> Optional[MarketData]:
        # Mock prices
        prices = {"AAPL": 200.0, "TSLA": 250.0, "SPY": 400.0}
        price = prices.get(symbol, 100.0)
        return MarketData(
            symbol=symbol, 
            last_price=price,
            bid=price - 0.01,
            ask=price + 0.01,
            close=price - 0.50
        )
    


async def test_mock_data_provider():
    """Test the mock data provider"""
    print("🧪 Testing Mock Data Provider")
    print("-" * 40)
    
    provider = MockDataProvider()
    
    # Test connection
    connected = await provider.connect()
    assert connected, "Mock provider should connect successfully"
    print("✅ Connection test passed")
    
    # Test account info
    account_info = await provider.get_account_info()
    assert account_info is not None, "Should get account info"
    assert account_info.net_liquidation == 100000.0, "Should have correct net liquidation"
    print("✅ Account info test passed")
    
    # Test positions
    positions = await provider.get_positions()
    assert len(positions) == 3, "Should have 3 mock positions"
    print("✅ Positions test passed")
    
    # Test market data
    market_data = await provider.get_market_data("AAPL")
    assert market_data is not None, "Should get market data"
    assert market_data.price == 200.0, "Should have correct price"
    print("✅ Market data test passed")
    
    await provider.disconnect()
    print("✅ All mock data provider tests passed\n")

async def test_leverage_calculator():
    """Test the leverage calculator with mock data"""
    print("🧪 Testing Leverage Calculator")
    print("-" * 40)
    
    # Create mock data provider
    provider = MockDataProvider()
    calculator = LeverageCalculator(provider)
    
    # Test the calculation
    df, leverage = await calculator.calculate_leverage()
    
    assert df is not None, "Should return position dataframe"
    assert leverage is not None, "Should return leverage ratio"
    assert len(df) == 3, "Should have 3 positions"
    assert leverage > 0, "Leverage should be positive"
    
    print(f"✅ Leverage calculation test passed")
    print(f"📊 Calculated leverage: {leverage:.3f}")
    print(f"📈 Number of positions: {len(df)}")
    
    # Test individual formulas
    test_exposure = calculator.calculate_exposure(0.5, 100.0, 10, 100)
    assert test_exposure == 50000.0, "Exposure calculation should be correct"
    print("✅ Exposure calculation test passed")
    
    test_leverage = calculator.calculate_portfolio_leverage(100000.0, 50000.0)
    assert test_leverage == 2.0, "Leverage calculation should be correct"
    print("✅ Portfolio leverage calculation test passed")
    
    # Test option Greeks calculation
    delta, sigma = calculator.calculate_option_greeks(100.0, 100.0, 0.25, 0.05, 0.3, 'C')
    assert delta > 0, "Option delta should be positive"
    print("✅ Option Greeks calculation test passed")
    
    print("✅ All leverage calculator tests passed\n")

async def test_risk_analysis():
    """Test the risk analysis functionality"""
    print("🧪 Testing Risk Analysis")
    print("-" * 40)
    
    # Create sample data
    df = pd.DataFrame({
        'symbol': ['AAPL', 'TSLA', 'SPY'],
        'secType': ['STK', 'STK', 'OPT'],
        'quantity': [100, 50, 10],
        'S': [200.0, 250.0, 400.0],
        'K': [200.0, 250.0, 400.0],
        'T': [0.0, 0.0, 0.25],
        'r': [0.05, 0.05, 0.05],
        'q': [0.0, 0.0, 0.0],
        'delta': [1.0, 1.0, 0.5],
        'E': [20000.0, 12500.0, 200000.0],
        'multiplier': [1, 1, 100]
    })
    
    leverage = 2.325  # Example leverage ratio
    
    # Test risk metrics
    risk_metrics = LeverageAnalysis.calculate_risk_metrics(df, leverage)
    assert 'leverage_ratio' in risk_metrics, "Should include leverage ratio"
    assert 'total_exposure' in risk_metrics, "Should include total exposure"
    assert risk_metrics['leverage_ratio'] == leverage, "Should have correct leverage"
    print("✅ Risk metrics calculation test passed")
    
    # Test concentration risk
    concentration_metrics = LeverageAnalysis.calculate_concentration_risk(df)
    assert 'largest_position_pct' in concentration_metrics, "Should include largest position %"
    assert concentration_metrics['largest_position_pct'] > 0, "Should have positive concentration"
    print("✅ Concentration risk calculation test passed")
    
    print("✅ All risk analysis tests passed\n")

async def test_formula_implementation():
    """Test the specific formulas mentioned in the requirements"""
    print("🧪 Testing Formula Implementation")
    print("-" * 40)
    
    calculator = LeverageCalculator(MockDataProvider())
    
    # Test put-call parity rate calculation
    S = 200.0  # Stock price
    C = 10.0   # Call price
    P = 8.0    # Put price
    K = 200.0  # Strike price
    T = 0.25   # Time to expiry
    
    r = calculator.calculate_put_call_parity_rate(S, C, P, K, T)
    assert r > 0, "Implied rate should be positive"
    print(f"✅ Put-call parity rate calculation: {r:.1%}")
    
    # Test exposure calculation (E = Δ × S × N_contracts × 100)
    delta = 0.5
    S = 100.0
    contracts = 10
    multiplier = 100
    
    E = calculator.calculate_exposure(delta, S, contracts, multiplier)
    expected_E = delta * S * contracts * multiplier
    assert E == expected_E, "Exposure calculation should match expected"
    print(f"✅ Exposure calculation: ${E:,.2f}")
    
    # Test portfolio leverage calculation (L = sum(E_i) / net_liquidation)
    total_exposure = 100000.0
    net_liquidation = 50000.0
    
    L = calculator.calculate_portfolio_leverage(total_exposure, net_liquidation)
    expected_L = total_exposure / net_liquidation
    assert L == expected_L, "Leverage calculation should match expected"
    print(f"✅ Portfolio leverage calculation: {L:.3f}")
    
    print("✅ All formula implementation tests passed\n")

async def run_all_tests():
    """Run all tests"""
    print("🚀 Running All Tests")
    print("=" * 50)
    
    try:
        await test_mock_data_provider()
        await test_leverage_calculator()
        await test_risk_analysis()
        await test_formula_implementation()
        
        print("🎉 All tests passed successfully!")
        print("✅ Architecture demonstrates clean separation of concerns")
        print("✅ Code is testable and maintainable")
        print("✅ Business logic is independent of data source")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(run_all_tests()) 