#  Market Analysis Dashboard

<div align="center">

![Version](https://img.shields.io/badge/version-2.1-blue.svg)
![Python](https://img.shields.io/badge/python-3.8+-green.svg)
![License](https://img.shields.io/badge/license-MIT-orange.svg)
![Status](https://img.shields.io/badge/status-production--ready-brightgreen.svg)

**Professional-grade 3D visualization tool for order flow pressure analysis and volatility regime detection**

[Features](#-features) •
[Installation](#-installation) •
[Quick Start](#-quick-start) •
[Documentation](#-documentation) •
[Methodology](#-methodology)

</div>

---

##  Overview

Market Analysis Dashboard is a professional web-based application that provides **regime-aware visualization** of market microstructure dynamics. Built for quantitative analysts, professional traders, and researchers who need to understand order flow pressure patterns and volatility regimes.

###  What This Tool Does

- ✅ **Visualizes** order flow pressure and volatility dynamics in 3D
- ✅ **Identifies** market regimes (low/moderate/high volatility)
- ✅ **Analyzes** pressure-volatility correlation structures
- ✅ **Detects** regime transitions (compression → expansion)

### ⚠️ What This Tool Does NOT Do

- ❌ **Does NOT generate trading signals**
- ❌ **Does NOT predict price movements**
- ❌ **Does NOT provide buy/sell recommendations**

> **Critical:** This dashboard provides **context and regime analysis**. Trading decisions require independent confirmation, risk management rules, and additional analysis frameworks.

---

## ✨ Features

###  4 Interactive 3D Visualizations

1. **Order Flow Pressure Map** - 3D surface showing buy/sell pressure across time and price
2. **Price-Volatility Scatter** - 3D relationship between price movements and realized volatility
3. **Volatility Surface** - Smooth interpolated surface of volatility dynamics
4. **Pressure-Conditioned Volatility** - How volatility behaves under different pressure regimes

###  AI-Powered Insights

- **Regime-aware interpretation** - Context-dependent analysis, not causal claims
- **Multi-scenario explanations** - Same metric, multiple possible interpretations
- **Transition detection** - Identifies early-stage regime changes (e.g., Low → Rising)
- **Professional vocabulary** - "Flow dominance" not "bullish signals"

###  Technical Capabilities

- **Real-time data** via Yahoo Finance API
- **Configurable smoothing** - Adjustable from raw data to heavily smoothed
- **Multiple timeframes** - From 1-minute intraday to 1-year historical
- **Export functionality** - Save analyses as standalone HTML files
- **Responsive design** - Works on desktop, tablet, and mobile

---

## 🚀 Installation

### Prerequisites

- Python 3.8 or higher
- pip package manager
- Modern web browser (Chrome, Firefox, Safari, Edge)

### Quick Install

```bash
# Clone the repository
git clone https://github.com/yourusername/market-analysis-dashboard.git
cd market-analysis-dashboard

# Install dependencies
pip install -r requirements.txt

# Launch the application
python app.py
```

The dashboard will be available at `http://localhost:5008`

### Dependencies

```txt
Flask==3.0.0
numpy==1.26.2
pandas==2.1.4
scipy==1.11.4
plotly==5.18.0
yfinance==0.2.33
```

---

## 🎮 Quick Start

### 1. Launch the Application

```bash
cd market-analysis-dashboard
python app.py
```

You should see:
```
╔══════════════════════════════════════════════════════════════════════╗
║           INTERFACE WEB - ANALYSEUR DE MARCHÉ (4 GRAPHS)            ║
╚══════════════════════════════════════════════════════════════════════╝

🚀 Démarrage du serveur...
📊 Interface disponible sur: http://localhost:5008
```

### 2. Open Your Browser

Navigate to: **http://localhost:5008**

### 3. Run Your First Analysis

1. **Enter a symbol**: `AAPL` (or `TSLA`, `BTC-USD`, `^GSPC`)
2. **Select period**: `1d` (1 day for intraday analysis)
3. **Choose interval**: `5m` (5-minute bars)
4. **Adjust smoothing**: Keep default `0.3` for balanced view
5. **Click "Run Analysis"** 🎯

### 4. Explore the Results

- **4 interactive 3D charts** will render
- **Drag to rotate** each chart independently
- **Scroll to zoom** in/out
- **Read AI insights** below the charts
- **Click "Show Interpretation Guide"** for methodology

---

##  Documentation

### Core Concepts

#### Order Flow Pressure

**Definition:** Normalized measure [-1, +1] of directional flow intensity combining:
- Signed volume (buy vs sell initiated)
- Flow aggressivity (distance from mid-price)
- Local liquidity availability

**Interpretation:** 
- `+0.5 to +1.0`: Extreme buy-side flow
- `-0.5 to -1.0`: Extreme sell-side flow
- `-0.2 to +0.2`: Neutral/balanced

**Critical:** High pressure can indicate continuation, exhaustion, OR absorption depending on regime.

#### Volatility Regimes

**Classification:**
- **Low (<15%)**: Stable, compressed volatility
- **Moderate (15-30%)**: Normal conditions
- **High (>30%)**: Elevated uncertainty

**Trend Detection:**
- **Rising**: Early-stage regime transition
- **Stable**: Regime persistence
- **Declining**: Mean reversion in progress

#### Regime Transitions

**Key Pattern: Low → Rising**

The dashboard detects when volatility is:
- Currently low (absolute level)
- BUT trending upward (direction)

This identifies **compression → expansion** transitions before they fully develop.

### Supported Assets

#### Stocks
```
AAPL, TSLA, MSFT, GOOGL, AMZN, NVDA, META, etc.
```

#### Crypto
```
BTC-USD, ETH-USD, DOGE-USD, ADA-USD, SOL-USD
```

#### Indices
```
^GSPC (S&P 500), ^DJI (Dow Jones), ^IXIC (NASDAQ)
```

#### Forex
```
EURUSD=X, GBPUSD=X, USDJPY=X
```

---

##  Architecture

### Technology Stack

**Backend:**
- Flask - Web framework
- NumPy - Numerical computations
- Pandas - Data manipulation
- SciPy - Signal processing & interpolation
- Plotly - 3D visualizations

**Frontend:**
- Vanilla JavaScript (ES6+)
- Modern CSS (Grid, Flexbox)
- Plotly.js - Interactive charts

**Data Source:**
- yfinance - Yahoo Finance API wrapper

### Project Structure

```
market-analysis-dashboard/
├── app.py                          # Flask backend + analysis engine
├── requirements.txt                # Python dependencies
├── templates/
│   └── index.html                  # Main web interface
├── static/
│   ├── css/
│   │   └── style.css              # Styling
│   └── js/
│       └── app.js                 # Frontend logic
├── docs/
│   ├── PROFESSIONAL_METHODOLOGY.md
│   ├── VOLATILITY_TRANSITION_FIX.md
│   └── BEFORE_AFTER_COMPARISON.md
└── README.md                       # This file
```

---

## 🔬 Methodology

### Pressure Calculation

1. **Bucket trades** into time windows (default 1s)
2. **Calculate signed volume**: ∑(volume × side) where side ∈ {+1, -1}
3. **Measure aggressivity**: Volume-weighted distance from mid-price
4. **Normalize by liquidity**: Local order book depth
5. **Apply tanh**: Bound to [-1, +1] range

### Volatility Estimation

1. **Rolling returns**: Log returns over configurable window
2. **Annualization**: Scale by √252 for annual volatility
3. **ATR calculation**: Average True Range as alternative measure
4. **Trend detection**: Compare first-half vs second-half means

### Correlation Analysis

1. **Align series**: Match pressure matrix rows with volatility dataframe
2. **Calculate Pearson r**: Correlation between pressure means and volatility
3. **Classify significance**: Weak (<0.2), Moderate (0.2-0.5), Strong (>0.5)
4. **Interpret contextually**: Same correlation, different regimes, different meanings

---

## 📖 Professional Interpretation Framework

### Critical Principles

1. **No Causal Claims**: Describe states, not predictions
2. **Regime Awareness**: Context determines interpretation
3. **Multi-Scenario Thinking**: Same data, multiple explanations
4. **Confirmation Required**: Never act on single metric
5. **Separation of Layers**: Visualization ≠ Interpretation ≠ Trading Decision

### Analysis Workflow

```
Step 1: Identify current volatility regime
Step 2: Assess order flow pressure magnitude
Step 3: Examine correlation structure
Step 4: Contextualize with price/volume
Step 5: Formulate regime hypothesis
Step 6: Seek independent confirmation
```

### Common Interpretation Errors to Avoid

❌ **Error 1**: "High buying pressure = price will go up"  
✅ **Correct**: "High buying pressure indicates strong demand flow. Outcome depends on liquidity regime and absorption capacity."

❌ **Error 2**: "High pressure causes volatility"  
✅ **Correct**: "High pressure and volatility co-occur in certain regimes. Relationship is conditional on market structure."

❌ **Error 3**: "Low volatility = safe environment"  
✅ **Correct**: "Low volatility indicates current regime. Regime shifts can be abrupt."

For complete methodology, see [PROFESSIONAL_METHODOLOGY.md](docs/PROFESSIONAL_METHODOLOGY.md)

---

## 🛠️ Configuration

### Analysis Parameters

Modify `app.py` to customize:

```python
@dataclass
class AnalysisConfig:
    bucket_size_ms: int = 1000        # Time bucket size
    k_levels: int = 5                 # Order book depth
    price_bins: int = 70              # Price resolution
    smooth_sigma: float = 0.3         # Smoothing parameter
    volatility_window: int = 20       # Rolling window
```

### Timeframe Recommendations

| Period | Recommended Interval |
|--------|---------------------|
| 1d     | 1m, 2m, 5m         |
| 5d     | 5m, 15m            |
| 1mo    | 30m, 1h            |
| 3mo+   | 1h, 1d             |

### Smoothing Guidelines

| Value | Effect |
|-------|--------|
| 0.0 - 0.5 | Raw data, all details |
| 0.5 - 1.5 | Balanced (recommended) |
| 1.5 - 2.5 | Heavy smoothing, main trends |

---

##  Troubleshooting

### Common Issues

**Port Already in Use**
```python
# Change port in app.py (line 931)
app.run(debug=True, host='0.0.0.0', port=5009)
```

**No Data for Ticker**
- Check symbol format (crypto needs `-USD` suffix)
- Verify ticker exists on Yahoo Finance
- Try longer period (`5d` instead of `1d`)

**Charts Not Rendering**
- Check browser console (F12) for errors
- Ensure internet connection (Plotly CDN required)
- Clear cache and refresh

**Slow Analysis**
- Reduce period or increase interval
- Lower smoothing parameter
- Use more recent data

---

##  Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing`
3. Commit changes: `git commit -m "Add feature"`
4. Push: `git push origin feature/amazing`
5. Open Pull Request

### Code Style
- Follow PEP 8
- Use type hints
- Add docstrings
- Test thoroughly

---

## 📄 License

MIT License - see [LICENSE](LICENSE) file

**DISCLAIMER:** This software is for educational purposes only. No investment advice provided. Market trading involves substantial risk of loss.

---

##  Acknowledgments

Built with:
- [Flask](https://flask.palletsprojects.com/)
- [NumPy](https://numpy.org/)
- [Pandas](https://pandas.pydata.org/)
- [Plotly](https://plotly.com/python/)
- [yfinance](https://github.com/ranaroussi/yfinance)

Inspired by market microstructure research and quantitative finance literature.

---

##  Support

- **Documentation**: See `/docs` folder
- **Issues**: [GitHub Issues](https://github.com/yourusername/market-analysis-dashboard/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/market-analysis-dashboard/discussions)

---

<div align="center">

[⬆ Back to Top](#-market-analysis-dashboard)

</div>
