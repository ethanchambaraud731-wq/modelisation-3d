"""
Analyseur Combiné 3D - Order Flow Pressure + Volatilité
========================================================

Combine l'analyse de pression de flux d'ordres et la volatilité dans un seul export HTML.
Génère QUATRE visualisations 3D interactives pour le même actif et période.

Installation:
    pip install yfinance pandas numpy matplotlib plotly scipy

Usage:
    python merged_analysis.py --yf AAPL --period 1d --interval 5m
    python merged_analysis.py --yf BTC-USD --period 5d --interval 15m
    python merged_analysis.py --yf TSLA --period 1mo --interval 1h --output tesla_analysis.html
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import argparse
import sys
from datetime import datetime, timedelta
from scipy.ndimage import gaussian_filter
from scipy.interpolate import RectBivariateSpline, griddata
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import warnings
warnings.filterwarnings('ignore')

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    print("⚠ yfinance not installed. Install with: pip install yfinance")


@dataclass
class AnalysisConfig:
    """Configuration pour les analyses"""
    # Pressure map config
    bucket_size_ms: int = 1000
    k_levels: int = 5
    alpha_decay: float = 0.1
    epsilon: float = 1e-8
    price_bins: int = 70
    smooth_sigma: float = 0.3
    interpolation_factor: int = 2
    
    # Volatility config
    volatility_window: int = 20


class FastOrderFlowMetrics:
    """Moteur de calcul pour pressure map"""
    
    def __init__(self, config: AnalysisConfig = None):
        self.config = config or AnalysisConfig()
        
    def calculate_signed_volume(self, trades_df: pd.DataFrame) -> float:
        if trades_df.empty:
            return 0.0
        signs = trades_df['side'].map({'buy': 1, 'sell': -1}).values
        volumes = trades_df['volume'].values
        return float(np.dot(volumes, signs))
    
    def calculate_flow_aggressivity(self, trades_df: pd.DataFrame, mid_price: float) -> float:
        if trades_df.empty:
            return 0.0
        distances = np.abs(trades_df['price'].values - mid_price)
        volumes = trades_df['volume'].values
        return np.dot(volumes, distances) / (volumes.sum() + self.config.epsilon)
    
    def calculate_local_price_pressure(self, trades_df: pd.DataFrame, order_book: Dict,
                                      price_bin: float, mid_price: float, delta: float) -> float:
        price_mask = np.abs(trades_df['price'].values - price_bin) < delta
        local_trades = trades_df[price_mask]
        
        if local_trades.empty:
            return 0.0
        
        sv_local = self.calculate_signed_volume(local_trades)
        agg_local = self.calculate_flow_aggressivity(local_trades, price_bin)
        
        local_liq = 0.0
        for price, volume in order_book.get('bids', []):
            if abs(price - price_bin) < delta:
                local_liq += volume
        for price, volume in order_book.get('asks', []):
            if abs(price - price_bin) < delta:
                local_liq += volume
        
        pressure = (sv_local * agg_local) / (local_liq + self.config.epsilon)
        return np.tanh(pressure)


class PressureSurfaceBuilder:
    """Construction de la surface de pression"""
    
    def __init__(self, config: AnalysisConfig = None):
        self.config = config or AnalysisConfig()
        self.metrics = FastOrderFlowMetrics(config)
        
    def build_time_price_grid(self, trades_df: pd.DataFrame, 
                             order_books: List[Dict], start_time: pd.Timestamp = None):
        bucket_size = self.config.bucket_size_ms
        
        trades_df = trades_df.copy()
        trades_df['bucket'] = (trades_df['timestamp'] // bucket_size).astype(int)
        buckets = sorted(trades_df['bucket'].unique())
        
        if start_time is not None:
            bucket_timestamps = [start_time + pd.Timedelta(milliseconds=int(b * bucket_size)) 
                                for b in buckets]
        else:
            bucket_timestamps = None
        
        all_prices = trades_df['price'].values
        price_min = np.percentile(all_prices, 5)
        price_max = np.percentile(all_prices, 95)
        
        price_range = price_max - price_min
        if price_range < 0.5:
            avg_price = np.mean(all_prices)
            price_min = avg_price - 0.5
            price_max = avg_price + 0.5
        
        price_bins = np.linspace(price_min, price_max, self.config.price_bins)
        pressure_matrix = np.zeros((len(buckets), len(price_bins)), dtype=np.float32)
        
        delta = (price_bins[-1] - price_bins[0]) / self.config.price_bins
        grouped = trades_df.groupby('bucket')
        
        print(f"   Building pressure surface: {len(buckets)} × {len(price_bins)}...")
        
        for i, bucket in enumerate(buckets):
            bucket_trades = grouped.get_group(bucket)
            book_idx = min(i, len(order_books) - 1)
            order_book = order_books[book_idx]
            
            if order_book.get('bids') and order_book.get('asks'):
                mid = (order_book['bids'][0][0] + order_book['asks'][0][0]) / 2
            else:
                mid = bucket_trades['price'].mean() if not bucket_trades.empty else price_bins[len(price_bins)//2]
            
            for j, price_bin in enumerate(price_bins):
                pressure_matrix[i, j] = self.metrics.calculate_local_price_pressure(
                    bucket_trades, order_book, price_bin, mid, delta
                )
        
        time_axis = np.array(buckets, dtype=np.float32) * bucket_size / 1000
        
        return time_axis, price_bins, pressure_matrix, bucket_timestamps


class VolatilityAnalyzer:
    """Analyseur de volatilité"""
    
    def __init__(self, config: AnalysisConfig = None):
        self.config = config or AnalysisConfig()
    
    def calculate_volatility(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calcule les indicateurs de volatilité"""
        df = df.copy()
        
        # Rendements logarithmiques
        df['returns'] = np.log(df['close'] / df['close'].shift(1))
        
        # Volatilité historique (écart-type des rendements)
        df['volatility'] = df['returns'].rolling(window=self.config.volatility_window).std() * np.sqrt(252)
        
        # Average True Range (ATR)
        df['high_low'] = df['high'] - df['low']
        df['high_close'] = abs(df['high'] - df['close'].shift(1))
        df['low_close'] = abs(df['low'] - df['close'].shift(1))
        df['true_range'] = df[['high_low', 'high_close', 'low_close']].max(axis=1)
        df['atr'] = df['true_range'].rolling(window=self.config.volatility_window).mean()
        df['atr_pct'] = (df['atr'] / df['close']) * 100
        
        return df


def fetch_yfinance_data(ticker: str, period: str = "1d", interval: str = "5m"):
    """Téléchargement des données Yahoo Finance"""
    if not YFINANCE_AVAILABLE:
        raise ImportError("yfinance not installed")
    
    print(f"\n📡 Fetching market data...")
    print(f"   Asset: {ticker}")
    print(f"   Period: {period} | Interval: {interval}")
    
    stock = yf.Ticker(ticker)
    df = stock.history(period=period, interval=interval)
    
    if df.empty:
        raise ValueError(f"No data for {ticker}")
    
    # Normaliser les colonnes
    df.columns = df.columns.str.lower()
    
    print(f"✓ Retrieved {len(df)} data points")
    
    start_time = df.index[0]
    trades_list = []
    order_books = []
    base_timestamp = int(df.index[0].timestamp() * 1000)
    
    # Générer les données de trades synthétiques
    for i, (timestamp, row) in enumerate(df.iterrows()):
        ts_ms = int(timestamp.timestamp() * 1000) - base_timestamp
        
        n_trades = max(3, min(8, int(row['volume'] / 15000)))
        prices = np.linspace(row['open'], row['close'], n_trades)
        volumes = np.random.exponential(row['volume'] / n_trades, n_trades)
        
        bias = 'buy' if row['close'] > row['open'] else 'sell'
        
        for price, volume in zip(prices, volumes):
            side = bias if np.random.random() > 0.3 else ('sell' if bias == 'buy' else 'buy')
            trades_list.append({
                'timestamp': ts_ms,
                'price': float(price),
                'volume': float(volume),
                'side': side
            })
        
        mid = (row['high'] + row['low']) / 2
        spread = (row['high'] - row['low']) * 0.1
        
        bids = [(mid - spread * (j+1) * 0.1, row['volume'] * (1 - j*0.1)) for j in range(5)]
        asks = [(mid + spread * (j+1) * 0.1, row['volume'] * (1 - j*0.1)) for j in range(5)]
        
        order_books.append({'bids': bids, 'asks': asks})
    
    trades_df = pd.DataFrame(trades_list)
    asset_name = f"{ticker} ({period})"
    
    return trades_df, order_books, asset_name, start_time, df


def apply_smoothing(time_axis, price_axis, pressure_matrix, config):
    """Lissage minimal de la surface de pression pour préserver les détails"""
    # Lissage gaussien très léger (seulement si sigma > 0.5)
    if config.smooth_sigma > 0.5:
        smoothed = gaussian_filter(pressure_matrix, sigma=config.smooth_sigma)
    else:
        smoothed = pressure_matrix.copy()
    
    # Upsampling avec interpolation linéaire pour préserver les détails
    factor = config.interpolation_factor
    new_time = np.linspace(time_axis[0], time_axis[-1], len(time_axis) * factor)
    new_price = np.linspace(price_axis[0], price_axis[-1], len(price_axis) * factor)
    
    # Utilisation de kx=1, ky=1 pour interpolation linéaire (au lieu de cubique kx=3, ky=3)
    # Cela préserve mieux les variations brusques et détails
    spline = RectBivariateSpline(time_axis, price_axis, smoothed, kx=1, ky=1)
    upsampled = spline(new_time, new_price)
    
    return new_time, new_price, upsampled


def calculate_pressure_volatility_relationship(pressure_matrix, volatility_df, time_axis, price_axis):
    """
    Calcule la relation entre pression et volatilité pour chaque point temporel
    Retourne des données pour un scatter 3D : x=pression, y=horizon temporel, z=volatilité
    """
    print(f"   Computing pressure-volatility relationship...")
    
    # Nettoyer les données de volatilité
    vol_clean = volatility_df.dropna(subset=['volatility']).copy()
    
    # Créer des indices temporels alignés
    n_time_points = min(len(vol_clean), pressure_matrix.shape[0])
    
    pressure_values = []
    time_horizons = []
    volatility_values = []
    
    for i in range(n_time_points):
        # Pression moyenne à ce point temporel
        pressure_at_time = np.mean(pressure_matrix[i, :])
        
        # Volatilité à ce point temporel
        if i < len(vol_clean):
            vol_at_time = vol_clean.iloc[i]['volatility']
            
            if not np.isnan(vol_at_time) and not np.isnan(pressure_at_time):
                pressure_values.append(pressure_at_time)
                time_horizons.append(i)
                volatility_values.append(vol_at_time)
    
    return np.array(pressure_values), np.array(time_horizons), np.array(volatility_values)


def create_combined_visualization(
    # Pressure map data
    time_axis, price_axis, pressure_matrix, timestamps,
    # Volatility data
    volatility_df,
    # Metadata
    asset_name, output_file
):
    """Crée une visualisation combinée avec 4 graphiques"""
    
    try:
        print(f"\n🎨 Creating combined visualization...")
        
        # Utilisation de la palette Viridis
        colorscale = 'Viridis'
        
        # Créer une figure avec 4 sous-graphiques (2x2)
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=(
                '<b>1. Order Flow Pressure Map</b>',
                '<b>2. Volatility Trajectory</b>',
                '<b>3. Volatility Surface</b>',
                '<b>4. Pressure-Conditioned Volatility</b>'
            ),
            specs=[
                [{'type': 'scatter3d'}, {'type': 'scatter3d'}],
                [{'type': 'scatter3d'}, {'type': 'scatter3d'}]
            ],
            horizontal_spacing=0.08,
            vertical_spacing=0.12
        )
        
        # === GRAPHIQUE 1: PRESSURE MAP (ligne 1, col 1) ===
        
        X, Y = np.meshgrid(time_axis, price_axis)
        Z = pressure_matrix.T
        
        if timestamps is not None:
            sample_rate = max(1, len(timestamps) // 8)
            time_labels = [ts.strftime('%H:%M') if ts.hour or ts.minute 
                          else ts.strftime('%m/%d') for ts in timestamps]
        else:
            time_labels = None
        
        pressure_surface = go.Surface(
            x=X, y=Y, z=Z,
            colorscale=colorscale,
            name='Pressure',
            showscale=True,
            colorbar=dict(
                title=dict(text="Pressure", font=dict(color='white', size=11)),
                x=0.46,
                y=0.77,
                len=0.35,
                thickness=10,
                tickfont=dict(color='white', size=9),
                bgcolor='rgba(0,0,0,0.5)',
                bordercolor='white',
                borderwidth=1
            ),
            lighting=dict(
                ambient=0.9,
                diffuse=0.5,
                specular=0.1,
                roughness=0.9,
                fresnel=0.0
            ),
            lightposition=dict(x=0, y=0, z=10000),
            opacity=0.95
        )
        
        fig.add_trace(pressure_surface, row=1, col=1)
        
        # === GRAPHIQUE 2: VOLATILITY SCATTER PLOT (ligne 1, col 2) ===
        
        vol_clean = volatility_df.dropna(subset=['close', 'volatility']).copy()
        vol_clean['date_num'] = np.arange(len(vol_clean))
        dates = vol_clean.index.strftime('%Y-%m-%d')
        
        vol_scatter = go.Scatter3d(
            x=vol_clean['date_num'],
            y=vol_clean['close'],
            z=vol_clean['volatility'],
            mode='lines+markers',
            name='Volatility Data',
            line=dict(
                color=vol_clean['volatility'], 
                colorscale=colorscale,
                width=4
            ),
            marker=dict(
                size=4,
                color=vol_clean['volatility'],
                colorscale=colorscale,
                showscale=True,
                colorbar=dict(
                    title=dict(text="Volatility", font=dict(color='white', size=11)),
                    x=1.0,
                    y=0.77,
                    len=0.35,
                    thickness=10,
                    tickfont=dict(color='white', size=9),
                    bgcolor='rgba(0,0,0,0.5)',
                    bordercolor='white',
                    borderwidth=1
                ),
                line=dict(color='white', width=0.5)
            ),
            text=[f"Date: {d}<br>Prix: ${p:.2f}<br>Vol: {v:.2%}" 
                  for d, p, v in zip(dates, vol_clean['close'], vol_clean['volatility'])],
            hovertemplate='%{text}<extra></extra>',
            showlegend=False
        )
        
        fig.add_trace(vol_scatter, row=1, col=2)
        
        # === GRAPHIQUE 3: VOLATILITY SURFACE (ligne 2, col 1) ===
        
        date_range = np.linspace(vol_clean['date_num'].min(), vol_clean['date_num'].max(), 50)
        price_range = np.linspace(vol_clean['close'].min(), vol_clean['close'].max(), 50)
        date_grid, price_grid = np.meshgrid(date_range, price_range)
        
        points = np.column_stack((vol_clean['date_num'], vol_clean['close']))
        vol_grid = griddata(points, vol_clean['volatility'], (date_grid, price_grid), method='linear')
        
        vol_surface = go.Surface(
            x=date_grid,
            y=price_grid,
            z=vol_grid,
            colorscale=colorscale,
            name='Volatility Surface',
            showscale=True,
            colorbar=dict(
                title=dict(text="Volatility", font=dict(color='white', size=11)),
                x=0.46,
                y=0.23,
                len=0.35,
                thickness=10,
                tickfont=dict(color='white', size=9),
                bgcolor='rgba(0,0,0,0.5)',
                bordercolor='white',
                borderwidth=1
            ),
            contours=dict(
                z=dict(show=True, usecolormap=True, highlightcolor="#FDE724", project=dict(z=True))
            ),
            opacity=0.95,
            lighting=dict(
                ambient=0.9,
                diffuse=0.5,
                specular=0.1,
                roughness=0.9,
                fresnel=0.0
            ),
            lightposition=dict(x=0, y=0, z=10000)
        )
        
        fig.add_trace(vol_surface, row=2, col=1)
        
        # === GRAPHIQUE 4: PRESSURE-CONDITIONED VOLATILITY (ligne 2, col 2) ===
        
        # Calculer la relation pression-volatilité
        pressure_vals, time_horizons, vol_vals = calculate_pressure_volatility_relationship(
            pressure_matrix, volatility_df, time_axis, price_axis
        )
        
        print(f"   Pressure-volatility points: {len(pressure_vals)}")
        
        # Scatter 3D : x=pression, y=horizon, z=volatilité
        pressure_vol_scatter = go.Scatter3d(
            x=pressure_vals,
            y=time_horizons,
            z=vol_vals,
            mode='markers',
            name='Pressure-Volatility',
            marker=dict(
                size=5,
                color=vol_vals,
                colorscale=colorscale,
                showscale=True,
                colorbar=dict(
                    title=dict(text="Volatility", font=dict(color='white', size=11)),
                    x=1.0,
                    y=0.23,
                    len=0.35,
                    thickness=10,
                    tickfont=dict(color='white', size=9),
                    bgcolor='rgba(0,0,0,0.5)',
                    bordercolor='white',
                    borderwidth=1
                ),
                line=dict(color='white', width=0.3),
                opacity=0.8
            ),
            text=[f"Pressure: {p:.3f}<br>Horizon: {int(h)}<br>Vol: {v:.2%}" 
                  for p, h, v in zip(pressure_vals, time_horizons, vol_vals)],
            hovertemplate='%{text}<extra></extra>',
            showlegend=False
        )
        
        fig.add_trace(pressure_vol_scatter, row=2, col=2)
        
        # === MISE EN PAGE GLOBALE ===
        
        fig.update_layout(
            title={
                'text': f'<b>Combined Market Analysis: {asset_name}</b>',
                'x': 0.5,
                'xanchor': 'center',
                'font': {'size': 24, 'family': 'Arial', 'color': 'white', 'weight': 700}
            },
            width=2200,
            height=1400,
            paper_bgcolor='#000000',
            plot_bgcolor='#000000',
            font=dict(color='white', family='Arial', size=11),
            margin=dict(l=10, r=10, t=100, b=50),
            showlegend=False
        )
        
        # Style des sous-titres
        for annotation in fig['layout']['annotations']:
            annotation['font'] = dict(color='white', size=13, family='Arial')
        
        # Configuration des axes
        if timestamps is not None:
            tick_indices = list(range(0, len(timestamps), sample_rate))
            if tick_indices[-1] != len(timestamps) - 1:
                tick_indices.append(len(timestamps) - 1)
            tickvals = tick_indices
            ticktext = [time_labels[i] for i in tick_indices]
        else:
            tickvals = None
            ticktext = None
        
        axis_style = dict(
            backgroundcolor='#1a1a1a',
            gridcolor='#404040',
            showbackground=True,
            gridwidth=1,
            tickfont=dict(size=9, color='white')
        )
        
        # Graphique 1 (Pressure) - row 1, col 1
        fig.update_scenes(
            dict(
                xaxis=dict(
                    title=dict(text='Trading Time', font=dict(size=11, color='white')),
                    tickmode='array' if timestamps else 'auto',
                    tickvals=tickvals,
                    ticktext=ticktext,
                    **axis_style
                ),
                yaxis=dict(
                    title=dict(text='Price (USD)', font=dict(size=11, color='white')),
                    **axis_style
                ),
                zaxis=dict(
                    title=dict(text='Pressure Index', font=dict(size=11, color='white')),
                    **axis_style
                ),
                camera=dict(
                    eye=dict(x=1.6, y=1.6, z=1.3),
                    center=dict(x=0, y=0, z=-0.05)
                ),
                aspectmode='auto',
                bgcolor='#000000'
            ),
            row=1, col=1
        )
        
        # Graphique 2 (Volatility Scatter) - row 1, col 2
        fig.update_scenes(
            dict(
                xaxis=dict(
                    title=dict(text='Time Index', font=dict(size=11, color='white')),
                    **axis_style
                ),
                yaxis=dict(
                    title=dict(text='Price (USD)', font=dict(size=11, color='white')),
                    **axis_style
                ),
                zaxis=dict(
                    title=dict(text='Volatility', font=dict(size=11, color='white')),
                    **axis_style
                ),
                camera=dict(
                    eye=dict(x=1.5, y=1.5, z=1.3),
                    center=dict(x=0, y=0, z=0)
                ),
                aspectmode='auto',
                bgcolor='#000000'
            ),
            row=1, col=2
        )
        
        # Graphique 3 (Volatility Surface) - row 2, col 1
        fig.update_scenes(
            dict(
                xaxis=dict(
                    title=dict(text='Time Index', font=dict(size=11, color='white')),
                    **axis_style
                ),
                yaxis=dict(
                    title=dict(text='Price (USD)', font=dict(size=11, color='white')),
                    **axis_style
                ),
                zaxis=dict(
                    title=dict(text='Volatility', font=dict(size=11, color='white')),
                    **axis_style
                ),
                camera=dict(
                    eye=dict(x=1.5, y=1.5, z=1.3),
                    center=dict(x=0, y=0, z=0)
                ),
                aspectmode='auto',
                bgcolor='#000000'
            ),
            row=2, col=1
        )
        
        # Graphique 4 (Pressure-Conditioned Volatility) - row 2, col 2
        fig.update_scenes(
            dict(
                xaxis=dict(
                    title=dict(text='Pressure Index', font=dict(size=11, color='white')),
                    **axis_style
                ),
                yaxis=dict(
                    title=dict(text='Time Horizon', font=dict(size=11, color='white')),
                    **axis_style
                ),
                zaxis=dict(
                    title=dict(text='Volatility', font=dict(size=11, color='white')),
                    **axis_style
                ),
                camera=dict(
                    eye=dict(x=1.5, y=1.5, z=1.3),
                    center=dict(x=0, y=0, z=0)
                ),
                aspectmode='auto',
                bgcolor='#000000'
            ),
            row=2, col=2
        )
        
        # Annotation
        fig.add_annotation(
            text=f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} | 4-Graph Combined Analysis",
            xref="paper", yref="paper",
            x=0.5, y=-0.02,
            showarrow=False,
            font=dict(size=10, color='#888888', family='Arial'),
            xanchor='center'
        )
        
        # Sauvegarder
        fig.write_html(output_file, config={
            'displayModeBar': True,
            'displaylogo': False,
            'modeBarButtonsToRemove': ['sendDataToCloud'],
            'toImageButtonOptions': {
                'format': 'png',
                'filename': 'combined_analysis_4graphs',
                'height': 1400,
                'width': 2200,
                'scale': 2
            }
        })
        
        print(f"✓ Combined visualization created: {output_file}")
        return fig
        
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    parser = argparse.ArgumentParser(
        description='Combined Analysis: Order Flow Pressure + Volatility (4 Graphs)',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('--yf', type=str, dest='ticker', required=True,
                       help='Ticker symbol (AAPL, BTC-USD, TSLA, etc.)')
    parser.add_argument('--period', type=str, default='1d',
                       choices=['1d', '5d', '1mo', '3mo', '6mo', '1y'],
                       help='Analysis period (default: 1d)')
    parser.add_argument('--interval', type=str, default='5m',
                       choices=['1m', '2m', '5m', '15m', '30m', '1h', '1d'],
                       help='Data interval (default: 5m)')
    parser.add_argument('--output', '-o', type=str, default='combined_analysis.html',
                       help='Output filename')
    parser.add_argument('--smooth', type=float, default=0.3,
                       help='Gaussian smoothing sigma (0=no smoothing, 0.3=minimal, 0.8=light, 2.5=heavy). Default: 0.3')
    
    args = parser.parse_args()
    
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                      ║
║           COMBINED MARKET ANALYSIS (4 GRAPHS)                       ║
║           Pressure + Volatility + Pressure-Conditioned Vol          ║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝
    """)
    
    if not YFINANCE_AVAILABLE:
        print("\n❌ yfinance not installed")
        print("Install: pip install yfinance")
        sys.exit(1)
    
    # Fetch data
    try:
        trades_df, order_books, asset_name, start_time, market_df = fetch_yfinance_data(
            args.ticker, args.period, args.interval
        )
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
    
    print(f"\n✓ Analysis scope:")
    print(f"  Asset: {asset_name}")
    print(f"  Data points: {len(market_df):,}")
    print(f"  Price range: ${market_df['close'].min():.2f} - ${market_df['close'].max():.2f}")
    
    # Configuration
    config = AnalysisConfig()
    config.smooth_sigma = args.smooth
    
    print(f"  Smoothing level: {args.smooth} (0=none, 0.3=minimal, 0.8=light, 2.5=heavy)")
    
    # === BUILD PRESSURE SURFACE ===
    print(f"\n🔨 Building pressure surface...")
    pressure_builder = PressureSurfaceBuilder(config)
    
    time_axis, price_axis, pressure_matrix, timestamps = pressure_builder.build_time_price_grid(
        trades_df, order_books, start_time
    )
    
    print(f"✓ Pressure surface: {pressure_matrix.shape[0]} × {pressure_matrix.shape[1]}")
    
    # Apply smoothing
    time_smooth, price_smooth, pressure_smooth = apply_smoothing(
        time_axis, price_axis, pressure_matrix, config
    )
    
    print(f"  Final resolution: {pressure_smooth.shape[0]} × {pressure_smooth.shape[1]}")
    
    # === CALCULATE VOLATILITY ===
    print(f"\n📊 Calculating volatility metrics...")
    vol_analyzer = VolatilityAnalyzer(config)
    volatility_df = vol_analyzer.calculate_volatility(market_df)
    
    print(f"✓ Volatility calculated")
    if 'volatility' in volatility_df.columns:
        vol_mean = volatility_df['volatility'].mean()
        vol_max = volatility_df['volatility'].max()
        print(f"  Average volatility: {vol_mean:.2%}")
        print(f"  Max volatility: {vol_max:.2%}")
    
    # === CREATE COMBINED VISUALIZATION ===
    fig = create_combined_visualization(
        time_smooth, price_smooth, pressure_smooth, timestamps,
        volatility_df,
        asset_name, args.output
    )
    
    if fig is None:
        print("\n❌ Visualization failed")
        sys.exit(1)
    
    print("\n" + "=" * 70)
    print("✅ COMBINED ANALYSIS COMPLETE")
    print("=" * 70)
    print(f"\n📊 Output: {args.output}")
    print(f"📈 Asset: {asset_name}")
    print(f"🎯 Pressure resolution: {pressure_smooth.shape[0]} × {pressure_smooth.shape[1]}")
    print(f"📉 Volatility data points: {len(volatility_df)}")
    print(f"🎨 Visualizations: 4 graphs")
    print(f"   1. Order Flow Pressure Map")
    print(f"   2. Volatility Trajectory (Scatter)")
    print(f"   3. Volatility Surface")
    print(f"   4. Pressure-Conditioned Volatility (NEW)")
    
    print("\n💡 Usage tips:")
    print("   - Open in fullscreen for best experience")
    print("   - Dark theme optimized for presentations")
    print("   - Viridis colorscale (Purple → Blue → Green → Yellow)")
    print("   - Rotate and zoom each 3D view independently")
    print("   - Export as high-resolution PNG from toolbar")
    
    print("\n" + "=" * 70)


if __name__ == "__main__":
    main()