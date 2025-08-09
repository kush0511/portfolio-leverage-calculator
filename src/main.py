#!/usr/bin/env python3
"""
Main application demonstrating the refactored portfolio leverage calculator
Shows clean separation between data access and business logic
"""

import asyncio
import sys
from typing import Optional, Tuple
import pandas as pd

from portfolio_leverage.data_providers import IBeamDataProvider
from portfolio_leverage.calculators.leverage_calculator import LeverageCalculator, LeverageAnalysis

# Import mock data provider from tests
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'tests'))
from test_leverage import MockDataProvider

async def run_with_ibeam_data():
    """Run the leverage calculation with IBeam data"""
    print("🎯 Running Portfolio Leverage Calculator with IBeam")
    print("=" * 60)
    
    # Create IBeam data provider
    print("🔗 Connecting to IBeam API...")
    data_provider = IBeamDataProvider(base_url="https://localhost:5500")
    
    # Create leverage calculator with the data provider
    calculator = LeverageCalculator(data_provider)
    
    # Calculate leverage
    df, leverage = await calculator.calculate_leverage()
    
    if df is not None and leverage is not None:
        print(f"\n✅ Calculation completed successfully!")
        print(f"📊 Final Portfolio Leverage: {leverage:.3f}")
        
        # Additional analysis
        risk_metrics = LeverageAnalysis.calculate_risk_metrics(df, leverage)
        concentration_metrics = LeverageAnalysis.calculate_concentration_risk(df)
        
        print(f"\n📈 Additional Risk Metrics:")
        for metric, value in risk_metrics.items():
            print(f"• {metric}: {value:.2f}")
        
        if concentration_metrics:
            print(f"\n🎯 Concentration Risk:")
            for metric, value in concentration_metrics.items():
                print(f"• {metric}: {value:.1f}%")
        
        return df, leverage
    else:
        print(f"\n❌ Calculation failed")
        return None, None

async def run_with_mock_data():
    """Run the leverage calculation with mock data for testing"""
    print("🎯 Running Portfolio Leverage Calculator with Mock Data")
    print("=" * 60)
    
    # Create mock data provider
    data_provider = MockDataProvider()
    
    # Create leverage calculator with the mock data provider
    calculator = LeverageCalculator(data_provider)
    
    # Calculate leverage
    df, leverage = await calculator.calculate_leverage()
    
    if df is not None and leverage is not None:
        print(f"\n✅ Mock calculation completed successfully!")
        print(f"📊 Final Portfolio Leverage: {leverage:.3f}")
        
        # Additional analysis
        risk_metrics = LeverageAnalysis.calculate_risk_metrics(df, leverage)
        concentration_metrics = LeverageAnalysis.calculate_concentration_risk(df)
        
        print(f"\n📈 Additional Risk Metrics:")
        for metric, value in risk_metrics.items():
            print(f"• {metric}: {value:.2f}")
        
        if concentration_metrics:
            print(f"\n🎯 Concentration Risk:")
            for metric, value in concentration_metrics.items():
                print(f"• {metric}: {value:.1f}%")
        
        return df, leverage
    else:
        print(f"\n❌ Mock calculation failed")
        return None, None

def demonstrate_formulas():
    """Demonstrate the core formulas used in the calculation"""
    print("\n🧮 Formula Demonstration")
    print("=" * 40)
    
    # Example calculations
    S = 200.0  # Stock price
    K = 200.0  # Strike price
    T = 0.25   # Time to expiry (3 months)
    r = 0.05   # Risk-free rate
    q = 0.02   # Dividend yield
    
    # Put-call parity calculation
    C = 10.0   # Call price
    P = 8.0    # Put price
    
    print(f"📊 Example Parameters:")
    print(f"• Stock Price (S): ${S}")
    print(f"• Strike Price (K): ${K}")
    print(f"• Time to Expiry (T): {T:.2f} years")
    print(f"• Risk-free Rate (r): {r:.1%}")
    print(f"• Dividend Yield (q): {q:.1%}")
    print(f"• Call Price (C): ${C}")
    print(f"• Put Price (P): ${P}")
    
    # Calculate implied rate from put-call parity
    try:
        implied_r = -1/T * (S * (1 - q*T) - (C - P)) / K
        print(f"\n📈 Put-Call Parity Rate: {implied_r:.1%}")
    except:
        print(f"\n📈 Put-Call Parity Rate: Calculation error")
    
    # Delta calculation example
    delta_stock = 1.0
    delta_option = 0.6  # Example option delta
    
    print(f"\n📊 Delta Examples:")
    print(f"• Stock Delta: {delta_stock}")
    print(f"• Option Delta: {delta_option}")
    
    # Exposure calculation
    quantity_stock = 100
    quantity_option = 10
    multiplier_option = 100
    
    E_stock = delta_stock * S * quantity_stock
    E_option = delta_option * S * quantity_option * multiplier_option
    
    print(f"\n💰 Exposure Calculations:")
    print(f"• Stock Exposure: ${E_stock:,.2f}")
    print(f"• Option Exposure: ${E_option:,.2f}")
    
    # Portfolio leverage example
    total_exposure = E_stock + E_option
    net_liquidation = 50000
    
    leverage = total_exposure / net_liquidation
    
    print(f"\n🎯 Portfolio Leverage Example:")
    print(f"• Total Exposure: ${total_exposure:,.2f}")
    print(f"• Net Liquidation: ${net_liquidation:,.2f}")
    print(f"• Leverage Ratio: {leverage:.1%}")

async def main():
    """Main function"""
    print("🎯 Portfolio Leverage Calculator - Refactored Architecture")
    print("=" * 70)
    print("This demonstrates clean separation between data access and business logic")
    print()
    
    # Demonstrate the formulas first
    demonstrate_formulas()
    
    # Ask user which mode to run
    print(f"\n🔧 Choose execution mode:")
    print("1. Run with IBeam (requires IBeam authentication)")
    print("2. Run with Mock Data (for testing)")
    print("3. Exit")
    
    try:
        choice = input("\nEnter your choice (1-3): ").strip()
        
        if choice == "1":
            print("\n🚀 Starting with IBeam...")
            df, leverage = await run_with_ibeam_data()
        elif choice == "2":
            print("\n🚀 Starting with Mock Data...")
            df, leverage = await run_with_mock_data()
        elif choice == "3":
            print("👋 Goodbye!")
            return
        else:
            print("❌ Invalid choice. Using mock data...")
            df, leverage = await run_with_mock_data()
        
        if df is not None and leverage is not None:
            print(f"\n✅ Analysis completed successfully!")
            print(f"📊 Final leverage ratio: {leverage:.3f}")
        else:
            print(f"\n❌ Analysis failed")
            
    except KeyboardInterrupt:
        print("\n👋 Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main()) 