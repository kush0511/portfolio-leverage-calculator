# Portfolio Leverage Calculator - Refactored Architecture

## 🎯 Overview

This project demonstrates a **clean architecture** approach to calculating portfolio leverage using the Interactive Brokers API. The code has been refactored to separate **data access concerns** from **business logic**, making it more maintainable, testable, and focused on the core leverage calculation formulas.

## 🏗️ Architecture Design

### Design Principles Applied

1. **Separation of Concerns**: Data access is completely separated from business logic
2. **Dependency Inversion**: High-level modules don't depend on low-level modules
3. **Single Responsibility**: Each class has one clear purpose
4. **Open/Closed Principle**: Easy to extend without modifying existing code
5. **Testability**: Business logic can be tested independently of data sources

### Architecture Layers

```
┌─────────────────────────────────────────────────────────────┐
│                    Main Application                        │
│  (main.py, test_leverage.py)                             │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                Business Logic Layer                        │
│  (leverage_calculator.py)                                 │
│  • LeverageCalculator                                     │
│  • LeverageAnalysis                                       │
│  • Pure mathematical formulas                             │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                Data Access Layer                           │
│  (ib_data_provider.py)                                    │
│  • IDataProvider (Interface)                              │
│  • IBDataProvider (IB Implementation)                     │
│  • MockDataProvider (Testing)                             │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                External Data Sources                       │
│  • Interactive Brokers API                                │
│  • Mock Data (for testing)                                │
│  • Future: Other brokers, CSV files, etc.                │
└─────────────────────────────────────────────────────────────┘
```

## 📁 File Structure

```
├── ib_data_provider.py      # Data access abstraction layer
├── leverage_calculator.py    # Business logic and formulas
├── main.py                  # Main application
├── test_leverage.py         # Comprehensive tests
├── portfolio_leverage.py     # Original monolithic version
└── README_REFACTORED.md     # This file
```

## 🔧 Key Components

### 1. Data Access Layer (`ib_data_provider.py`)

**Purpose**: Abstract away all IB API calls and provide a clean interface for data access.

**Key Classes**:
- `IDataProvider`: Abstract interface defining data access methods
- `IBDataProvider`: IB-specific implementation
- `MockDataProvider`: Mock implementation for testing
- `Position`, `AccountInfo`, `MarketData`: Data transfer objects

**Benefits**:
- ✅ Easy to swap data sources (IB, CSV, other brokers)
- ✅ Easy to test business logic with mock data
- ✅ Clear separation of data access from business logic

### 2. Business Logic Layer (`leverage_calculator.py`)

**Purpose**: Pure business logic focused on the mathematical formulas for leverage calculation.

**Key Classes**:
- `LeverageCalculator`: Main business logic class
- `LeverageAnalysis`: Additional risk analysis methods

**Core Formulas Implemented**:
```python
# Put-Call Parity Rate
r = -1/T * ln((S * e^(-qT) - (C - P)) / K)

# Delta-Adjusted Notional Exposure
E = Δ × S × N_contracts × multiplier

# Portfolio Leverage
L = (sum E_i) / (net_liquidation_value)
```

**Benefits**:
- ✅ Pure mathematical logic, no API dependencies
- ✅ Easy to test with any data source
- ✅ Focused on the core business problem

### 3. Main Application (`main.py`)

**Purpose**: Orchestrates the components and provides user interface.

**Features**:
- Choose between IB data or mock data
- Demonstrates formula calculations
- Shows risk analysis
- Clean user interface

## 🧪 Testing Strategy

### Test Architecture

The refactored code is highly testable:

1. **Unit Tests**: Test individual formulas and calculations
2. **Integration Tests**: Test with mock data provider
3. **End-to-End Tests**: Test with real IB data

### Running Tests

```bash
# Run comprehensive tests
python test_leverage.py

# Run main application
python main.py
```

### Test Results

```
🎉 All tests passed successfully!
✅ Architecture demonstrates clean separation of concerns
✅ Code is testable and maintainable
✅ Business logic is independent of data source
```

## 🔄 Comparison: Before vs After

### Before (Monolithic Approach)
```python
# Original portfolio_leverage.py
class PortfolioLeverageCalculator:
    def __init__(self, host='127.0.0.1', port=4002):
        self.ib = IB()  # Direct IB dependency
    
    async def calculate_leverage(self):
        # Mixed concerns:
        # - IB API calls
        # - Data processing
        # - Business logic
        # - Display logic
```

**Problems**:
- ❌ Hard to test (requires IB connection)
- ❌ Mixed concerns (API + business logic)
- ❌ Hard to maintain
- ❌ Not reusable

### After (Clean Architecture)
```python
# Data Provider (ib_data_provider.py)
class IDataProvider(ABC):
    @abstractmethod
    async def get_positions(self) -> List[Position]:
        pass

# Business Logic (leverage_calculator.py)
class LeverageCalculator:
    def __init__(self, data_provider: IDataProvider):
        self.data_provider = data_provider
    
    def calculate_exposure(self, delta, S, quantity, multiplier):
        return delta * S * quantity * multiplier

# Main Application (main.py)
data_provider = IBDataProvider()  # or MockDataProvider()
calculator = LeverageCalculator(data_provider)
```

**Benefits**:
- ✅ Easy to test (use MockDataProvider)
- ✅ Clear separation of concerns
- ✅ Easy to maintain and extend
- ✅ Highly reusable

## 🚀 Usage Examples

### 1. Using with IB Data
```python
from ib_data_provider import IBDataProvider
from leverage_calculator import LeverageCalculator

# Create IB data provider
data_provider = IBDataProvider(host='127.0.0.1', port=4002)

# Create calculator
calculator = LeverageCalculator(data_provider)

# Calculate leverage
df, leverage = await calculator.calculate_leverage()
```

### 2. Using with Mock Data (Testing)
```python
from ib_data_provider import MockDataProvider
from leverage_calculator import LeverageCalculator

# Create mock data provider
data_provider = MockDataProvider()

# Create calculator
calculator = LeverageCalculator(data_provider)

# Calculate leverage (no IB connection needed)
df, leverage = await calculator.calculate_leverage()
```

### 3. Testing Individual Formulas
```python
calculator = LeverageCalculator(MockDataProvider())

# Test exposure calculation
exposure = calculator.calculate_exposure(0.5, 100.0, 10, 100)
assert exposure == 50000.0

# Test leverage calculation
leverage = calculator.calculate_portfolio_leverage(100000.0, 50000.0)
assert leverage == 2.0
```

## 🎯 Key Benefits of Refactoring

### 1. **Testability**
- Business logic can be tested without IB connection
- Mock data provider enables fast, reliable tests
- Individual formulas can be unit tested

### 2. **Maintainability**
- Clear separation of concerns
- Easy to understand and modify
- Reduced coupling between components

### 3. **Extensibility**
- Easy to add new data sources (CSV, other brokers)
- Easy to add new analysis methods
- Easy to add new risk metrics

### 4. **Reusability**
- Business logic can be used with any data source
- Data providers can be used with different business logic
- Components can be mixed and matched

### 5. **Focus**
- Business logic focuses purely on mathematical formulas
- Data access focuses purely on API interactions
- Main application focuses purely on orchestration

## 🔮 Future Enhancements

The clean architecture makes it easy to add new features:

1. **Additional Data Sources**:
   - CSV file data provider
   - Other broker APIs (TD Ameritrade, E*TRADE)
   - Database data provider

2. **Enhanced Analysis**:
   - VaR calculations
   - Stress testing
   - Scenario analysis

3. **Real-time Monitoring**:
   - WebSocket data providers
   - Real-time risk alerts
   - Dashboard integration

## 📊 Formula Implementation

The refactored code implements all the requested formulas:

### 1. Put-Call Parity Rate
```python
r = -1/T * ln((S * e^(-qT) - (C - P)) / K)
```

### 2. Delta-Adjusted Notional Exposure
```python
E = Δ × S × N_contracts × multiplier
```

### 3. Portfolio Leverage
```python
L = (sum E_i) / (net_liquidation_value)
```

All formulas are implemented in pure business logic, independent of data sources.

## 🎉 Conclusion

The refactored architecture demonstrates:

- **Clean separation of concerns**
- **High testability**
- **Easy maintenance**
- **Clear focus on business logic**
- **Flexible data access**

This approach makes the code more professional, maintainable, and suitable for production use while keeping the core mathematical formulas at the center of the business logic. 