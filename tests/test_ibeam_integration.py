#!/usr/bin/env python3
"""
Integration tests for IBeam data provider
Tests the complete workflow with IBeam API
"""

import asyncio
import sys
import os
from datetime import datetime

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from portfolio_leverage.data_providers import IBeamDataProvider
from portfolio_leverage.calculators.leverage_calculator import LeverageCalculator


async def test_ibeam_connection():
    """Test IBeam connection and basic functionality"""
    print("🧪 Testing IBeam Connection")
    print("-" * 40)
    
    provider = IBeamDataProvider()
    
    try:
        # Test connection
        print("🔌 Testing connection...")
        connected = await provider.connect()
        
        if not connected:
            print("❌ Connection failed - IBeam may not be running or authenticated")
            return False
            
        print("✅ Connection successful")
        
        # Test account info
        print("💰 Testing account info...")
        account_info = await provider.get_account_info()
        
        if account_info:
            print(f"✅ Account: {account_info.account_id}")
            print(f"✅ Net Liquidation: ${account_info.net_liquidation:,.2f}")
        else:
            print("❌ Failed to get account info")
            return False
        
        # Test positions
        print("📊 Testing positions...")
        positions = await provider.get_positions()
        
        print(f"✅ Found {len(positions)} positions")
        for i, pos in enumerate(positions[:3]):  # Show first 3
            print(f"   📈 {pos.symbol}: {pos.quantity} shares, ${pos.market_value:,.2f}")
        
        # Test market data
        print("💹 Testing market data...")
        if positions:
            symbol = positions[0].symbol
            market_data = await provider.get_market_data(symbol)
            
            if market_data:
                print(f"✅ {symbol} price: ${market_data.last_price:.2f}")
            else:
                print(f"⚠️ No market data for {symbol}")
        
        await provider.disconnect()
        print("✅ All tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        await provider.disconnect()
        return False


async def test_ibeam_leverage_calculation():
    """Test complete leverage calculation with IBeam"""
    print("\n🧪 Testing IBeam Leverage Calculation")
    print("-" * 50)
    
    provider = IBeamDataProvider()
    calculator = LeverageCalculator(provider)
    
    try:
        print("🔌 Connecting to IBeam...")
        connected = await provider.connect()
        
        if not connected:
            print("❌ Connection failed - skipping leverage test")
            return False
        
        print("📊 Calculating portfolio leverage...")
        df, leverage = await calculator.calculate_leverage()
        
        if df is not None and leverage is not None:
            print(f"✅ Leverage calculation successful!")
            print(f"📈 Portfolio Leverage: {leverage:.3f}")
            print(f"📊 Analyzed {len(df)} positions")
            
            # Show summary
            total_exposure = df['exposure'].sum() if 'exposure' in df.columns else 0
            print(f"💰 Total Exposure: ${total_exposure:,.2f}")
            
            await provider.disconnect()
            return True
        else:
            print("❌ Leverage calculation failed")
            await provider.disconnect()
            return False
            
    except Exception as e:
        print(f"❌ Leverage test failed: {e}")
        await provider.disconnect()
        return False


async def run_integration_tests():
    """Run all integration tests"""
    print("🚀 IBeam Integration Tests")
    print("=" * 60)
    print("Note: These tests require IBeam to be running and authenticated")
    print()
    
    tests_passed = 0
    total_tests = 2
    
    # Test 1: Basic connection and data retrieval
    if await test_ibeam_connection():
        tests_passed += 1
    
    # Test 2: Complete leverage calculation
    if await test_ibeam_leverage_calculation():
        tests_passed += 1
    
    print(f"\n🏁 Integration Tests Complete")
    print(f"✅ Passed: {tests_passed}/{total_tests}")
    
    if tests_passed == total_tests:
        print("🎉 All integration tests passed!")
        return True
    else:
        print("❌ Some integration tests failed")
        return False


if __name__ == "__main__":
    # Run integration tests
    success = asyncio.run(run_integration_tests())
    sys.exit(0 if success else 1)