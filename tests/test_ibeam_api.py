#!/usr/bin/env python3
"""
IBeam API Test Script
Tests the IBeam Client Portal Web API
"""

import requests
import json
from urllib3.exceptions import InsecureRequestWarning

# Disable SSL warnings since IBeam uses self-signed certificates
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

def test_ibeam_api():
    """Test IBeam Client Portal Web API connectivity and basic functionality"""
    
    base_url = "https://localhost:5500"
    
    print("🚀 IBeam Client Portal Web API Test")
    print("=" * 50)
    
    try:
        # Test 1: Authentication Status
        print("\n1️⃣ Testing authentication status...")
        response = requests.get(f"{base_url}/v1/api/iserver/auth/status", verify=False)
        if response.status_code == 200:
            auth_data = response.json()
            print(f"✅ Authentication Status: {auth_data.get('authenticated', False)}")
            print(f"✅ Connected: {auth_data.get('connected', False)}")
            print(f"✅ Server: {auth_data.get('serverInfo', {}).get('serverName', 'Unknown')}")
        else:
            print(f"❌ Auth status failed: {response.status_code}")
            return False
            
        # Test 2: Account Information
        print("\n2️⃣ Testing account information...")
        response = requests.get(f"{base_url}/v1/api/iserver/accounts", verify=False)
        if response.status_code == 200:
            accounts_data = response.json()
            accounts = accounts_data.get('accounts', [])
            print(f"✅ Found {len(accounts)} account(s): {accounts}")
            selected_account = accounts_data.get('selectedAccount')
            print(f"✅ Selected account: {selected_account}")
            is_paper = accounts_data.get('isPaper', True)
            print(f"✅ Account type: {'Paper' if is_paper else 'Live'}")
        else:
            print(f"❌ Account info failed: {response.status_code}")
            return False
            
        # Test 3: Portfolio Positions
        print("\n3️⃣ Testing portfolio positions...")
        response = requests.get(f"{base_url}/v1/api/portfolio/accounts", verify=False)
        if response.status_code == 200:
            portfolio_data = response.json()
            print(f"✅ Portfolio data retrieved")
            if isinstance(portfolio_data, list) and len(portfolio_data) > 0:
                account_data = portfolio_data[0]
                account_id = account_data.get('id', 'Unknown')
                print(f"✅ Account ID: {account_id}")
                
                # Get positions for the account
                response = requests.get(f"{base_url}/v1/api/portfolio/{account_id}/positions/0", verify=False)
                if response.status_code == 200:
                    positions = response.json()
                    print(f"✅ Found {len(positions)} position(s)")
                    
                    # Show first few positions
                    for i, position in enumerate(positions[:3]):
                        ticker = position.get('ticker', 'Unknown')
                        quantity = position.get('position', 0)
                        market_value = position.get('mktValue', 0)
                        print(f"   📊 Position {i+1}: {ticker} - Qty: {quantity}, Value: ${market_value}")
                else:
                    print(f"❌ Positions request failed: {response.status_code}")
            else:
                print("ℹ️ No portfolio data available")
        else:
            print(f"❌ Portfolio request failed: {response.status_code}")
            
        # Test 4: Market Data (AAPL as example)
        print("\n4️⃣ Testing market data...")
        # First need to get contract ID for AAPL
        search_payload = {
            "symbol": "AAPL",
            "name": True,
            "secType": "STK"
        }
        response = requests.post(f"{base_url}/v1/api/iserver/secdef/search", 
                               json=search_payload, verify=False)
        
        if response.status_code == 200:
            search_results = response.json()
            if search_results and len(search_results) > 0:
                contract_id = search_results[0].get('conid')
                print(f"✅ Found AAPL contract ID: {contract_id}")
                
                # Get market data
                response = requests.get(f"{base_url}/v1/api/iserver/marketdata/snapshot", 
                                      params={'conids': contract_id, 'fields': '31,55'}, 
                                      verify=False)
                if response.status_code == 200:
                    market_data = response.json()
                    if market_data and len(market_data) > 0:
                        price_data = market_data[0]
                        last_price = price_data.get('31', 'N/A')  # Field 31 is last price
                        bid_price = price_data.get('55', 'N/A')   # Field 55 is bid
                        print(f"✅ AAPL Last Price: ${last_price}")
                        print(f"✅ AAPL Bid: ${bid_price}")
                    else:
                        print("ℹ️ No market data available")
                else:
                    print(f"❌ Market data request failed: {response.status_code}")
            else:
                print("❌ AAPL not found in search")
        else:
            print(f"❌ Symbol search failed: {response.status_code}")
            
        print("\n🎉 IBeam API test completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        return False

if __name__ == "__main__":
    test_ibeam_api()