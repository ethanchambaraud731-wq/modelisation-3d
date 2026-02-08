from flask import Flask, render_template, request, jsonify, send_file
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
from scipy.ndimage import gaussian_filter
from scipy.interpolate import griddata, RectBivariateSpline
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import yfinance as yf
import json
import io
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)


# Helper function to convert NumPy types to native Python types
def convert_to_native_types(obj):
    """Convertit récursivement les types NumPy en types Python natifs pour JSON"""
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {key: convert_to_native_types(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_native_types(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(convert_to_native_types(item) for item in obj)
    return obj


# Import des classes du programme original
@dataclass
class AnalysisConfig:
    bucket_size_ms: int = 1000
    k_levels: int = 5
    alpha_decay: float = 0.1
    epsilon: float = 1e-8
    price_bins: int = 70
    smooth_sigma: float = 0.3
    interpolation_factor: int = 2
    volatility_window: int = 20


class FastOrderFlowMetrics:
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
    def __init__(self, config: AnalysisConfig = None):
        self.config = config or AnalysisConfig()
    
    def calculate_volatility(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df['returns'] = np.log(df['close'] / df['close'].shift(1))
        df['volatility'] = df['returns'].rolling(window=self.config.volatility_window).std() * np.sqrt(252)
        df['high_low'] = df['high'] - df['low']
        df['high_close'] = abs(df['high'] - df['close'].shift(1))
        df['low_close'] = abs(df['low'] - df['close'].shift(1))
        df['true_range'] = df[['high_low', 'high_close', 'low_close']].max(axis=1)
        df['atr'] = df['true_range'].rolling(window=self.config.volatility_window).mean()
        df['atr_pct'] = (df['atr'] / df['close']) * 100
        return df


class MarketInsightsAnalyzer:
    """Analyse les données et génère des insights intelligents"""
    
    def __init__(self):
        pass
    
    def analyze_pressure_distribution(self, pressure_matrix):
        """Analyse la distribution de la pression"""
        pressure_flat = pressure_matrix.flatten()
        pressure_flat = pressure_flat[~np.isnan(pressure_flat)]
        
        if len(pressure_flat) == 0:
            return {}
        
        mean_pressure = np.mean(pressure_flat)
        std_pressure = np.std(pressure_flat)
        max_pressure = np.max(pressure_flat)
        min_pressure = np.min(pressure_flat)
        
        # Zones de pression
        positive_ratio = np.sum(pressure_flat > 0) / len(pressure_flat)
        negative_ratio = np.sum(pressure_flat < 0) / len(pressure_flat)
        neutral_ratio = np.sum(np.abs(pressure_flat) < 0.1) / len(pressure_flat)
        
        # Intensité
        extreme_buy_ratio = np.sum(pressure_flat > 0.5) / len(pressure_flat)
        extreme_sell_ratio = np.sum(pressure_flat < -0.5) / len(pressure_flat)
        
        return {
            'mean': mean_pressure,
            'std': std_pressure,
            'max': max_pressure,
            'min': min_pressure,
            'positive_ratio': positive_ratio,
            'negative_ratio': negative_ratio,
            'neutral_ratio': neutral_ratio,
            'extreme_buy_ratio': extreme_buy_ratio,
            'extreme_sell_ratio': extreme_sell_ratio,
            'dominant_sentiment': 'bullish' if mean_pressure > 0.1 else ('bearish' if mean_pressure < -0.1 else 'neutral')
        }
    
    def analyze_volatility_regime(self, volatility_df):
        """Identifie le régime de volatilité"""
        vol_clean = volatility_df.dropna(subset=['volatility'])
        
        if len(vol_clean) == 0:
            return {}
        
        vol_values = vol_clean['volatility'].values
        mean_vol = np.mean(vol_values)
        std_vol = np.std(vol_values)
        current_vol = vol_values[-1] if len(vol_values) > 0 else 0
        
        # Classification du régime
        if mean_vol < 0.15:
            regime = 'low'
            regime_label = 'Low Volatility'
        elif mean_vol < 0.30:
            regime = 'moderate'
            regime_label = 'Moderate Volatility'
        else:
            regime = 'high'
            regime_label = 'High Volatility'
        
        # Tendance
        if len(vol_values) >= 10:
            recent_vol = np.mean(vol_values[-10:])
            older_vol = np.mean(vol_values[:10])
            trend = 'increasing' if recent_vol > older_vol * 1.1 else ('decreasing' if recent_vol < older_vol * 0.9 else 'stable')
        else:
            trend = 'insufficient_data'
        
        return {
            'mean': mean_vol,
            'std': std_vol,
            'current': current_vol,
            'regime': regime,
            'regime_label': regime_label,
            'trend': trend,
            'coefficient_variation': std_vol / mean_vol if mean_vol > 0 else 0
        }
    
    def analyze_pressure_volatility_correlation(self, pressure_matrix, volatility_df):
        """Analyse la corrélation entre pression et volatilité"""
        vol_clean = volatility_df.dropna(subset=['volatility'])
        
        n_points = min(len(vol_clean), pressure_matrix.shape[0])
        if n_points < 10:
            return {'correlation': 0, 'significance': 'insufficient_data'}
        
        pressure_means = []
        vol_values = []
        
        for i in range(n_points):
            p_mean = np.mean(pressure_matrix[i, :])
            if i < len(vol_clean):
                v = vol_clean.iloc[i]['volatility']
                if not np.isnan(p_mean) and not np.isnan(v):
                    pressure_means.append(p_mean)
                    vol_values.append(v)
        
        if len(pressure_means) < 10:
            return {'correlation': 0, 'significance': 'insufficient_data'}
        
        correlation = np.corrcoef(pressure_means, vol_values)[0, 1]
        
        # Interprétation
        if abs(correlation) < 0.2:
            significance = 'weak'
            interpretation = 'weak_correlation'
        elif abs(correlation) < 0.5:
            significance = 'moderate'
            interpretation = 'moderate_correlation'
        else:
            significance = 'strong'
            interpretation = 'strong_correlation'
        
        return {
            'correlation': correlation,
            'significance': significance,
            'interpretation': interpretation,
            'direction': 'positive' if correlation > 0 else 'negative'
        }
    
    def generate_insights(self, pressure_stats, vol_stats, correlation_stats):
        """Génère des insights textuels basés sur les analyses"""
        insights = []
        
        # Insight 1: Sentiment du marché
        if pressure_stats.get('dominant_sentiment') == 'bullish':
            if pressure_stats.get('extreme_buy_ratio', 0) > 0.3:
                insights.append({
                    'type': 'bullish_strong',
                    'title': ' Strong Buying Pressure',
                    'description': f"The market shows strong bullish sentiment with {pressure_stats.get('positive_ratio', 0)*100:.1f}% positive pressure zones. Over {pressure_stats.get('extreme_buy_ratio', 0)*100:.1f}% of areas show extreme buying activity.",
                    'severity': 'high',
                    'category': 'sentiment'
                })
            else:
                insights.append({
                    'type': 'bullish_moderate',
                    'title': ' Moderate Buying Pressure',
                    'description': f"The market displays moderate bullish sentiment with {pressure_stats.get('positive_ratio', 0)*100:.1f}% positive pressure zones.",
                    'severity': 'medium',
                    'category': 'sentiment'
                })
        elif pressure_stats.get('dominant_sentiment') == 'bearish':
            if pressure_stats.get('extreme_sell_ratio', 0) > 0.3:
                insights.append({
                    'type': 'bearish_strong',
                    'title': ' Strong Selling Pressure',
                    'description': f"The market shows strong bearish sentiment with {pressure_stats.get('negative_ratio', 0)*100:.1f}% negative pressure zones. Over {pressure_stats.get('extreme_sell_ratio', 0)*100:.1f}% of areas show extreme selling activity.",
                    'severity': 'high',
                    'category': 'sentiment'
                })
            else:
                insights.append({
                    'type': 'bearish_moderate',
                    'title': ' Moderate Selling Pressure',
                    'description': f"The market displays moderate bearish sentiment with {pressure_stats.get('negative_ratio', 0)*100:.1f}% negative pressure zones.",
                    'severity': 'medium',
                    'category': 'sentiment'
                })
        else:
            insights.append({
                'type': 'neutral',
                'title': ' Neutral Market Pressure',
                'description': f"The market shows balanced pressure with {pressure_stats.get('neutral_ratio', 0)*100:.1f}% neutral zones. Buy and sell pressures are relatively equilibrated.",
                'severity': 'low',
                'category': 'sentiment'
            })
        
        # Insight 2: Régime de volatilité
        regime = vol_stats.get('regime', 'moderate')
        trend = vol_stats.get('trend', 'stable')
        
        if regime == 'high':
            insights.append({
                'type': 'volatility_high',
                'title': ' High Volatility Regime',
                'description': f"Current volatility ({vol_stats.get('mean', 0)*100:.1f}%) indicates increased market uncertainty. Expect larger price swings and higher risk.",
                'severity': 'high',
                'category': 'volatility'
            })
        elif regime == 'low':
            insights.append({
                'type': 'volatility_low',
                'title': ' Low Volatility Regime',
                'description': f"Current volatility ({vol_stats.get('mean', 0)*100:.1f}%) suggests a calm market with predictable price movements.",
                'severity': 'low',
                'category': 'volatility'
            })
        
        if trend == 'increasing':
            insights.append({
                'type': 'volatility_increasing',
                'title': ' Rising Volatility',
                'description': "Volatility is increasing over time. The market is becoming less predictable. Consider adjusting risk management strategies.",
                'severity': 'medium',
                'category': 'volatility_trend'
            })
        elif trend == 'decreasing':
            insights.append({
                'type': 'volatility_decreasing',
                'title': ' Declining Volatility',
                'description': "Volatility is decreasing. The market is stabilizing, which may indicate consolidation or reduced trading activity.",
                'severity': 'low',
                'category': 'volatility_trend'
            })
        
        # Insight 3: Corrélation pression-volatilité
        corr = correlation_stats.get('correlation', 0)
        significance = correlation_stats.get('significance', 'weak')
        
        if significance == 'strong':
            if corr > 0:
                insights.append({
                    'type': 'correlation_positive_strong',
                    'title': ' Strong Positive Correlation',
                    'description': f"Pressure and volatility are strongly correlated (r={corr:.2f}). High buying/selling pressure directly increases market volatility. Aggressive trading creates uncertainty.",
                    'severity': 'high',
                    'category': 'correlation'
                })
            else:
                insights.append({
                    'type': 'correlation_negative_strong',
                    'title': ' Strong Negative Correlation',
                    'description': f"Pressure and volatility show inverse relationship (r={corr:.2f}). High pressure zones correspond to low volatility, suggesting confident directional moves.",
                    'severity': 'high',
                    'category': 'correlation'
                })
        elif significance == 'weak':
            insights.append({
                'type': 'correlation_weak',
                'title': ' Weak Correlation',
                'description': f"Pressure and volatility show minimal correlation (r={corr:.2f}). Market volatility is driven by factors other than order flow pressure. External events or macroeconomic factors may be dominant.",
                'severity': 'medium',
                'category': 'correlation'
            })
        
        # Insight 4: Variabilité de la volatilité
        cv = vol_stats.get('coefficient_variation', 0)
        if cv > 0.5:
            insights.append({
                'type': 'volatility_unstable',
                'title': ' Volatile Volatility',
                'description': "Volatility itself is highly variable (regime shifts). The market alternates between calm and turbulent periods unpredictably.",
                'severity': 'high',
                'category': 'volatility_pattern'
            })
        
        return insights


def fetch_yfinance_data(ticker: str, period: str = "1d", interval: str = "5m"):
    stock = yf.Ticker(ticker)
    df = stock.history(period=period, interval=interval)
    
    if df.empty:
        raise ValueError(f"No data for {ticker}")
    
    df.columns = df.columns.str.lower()
    
    start_time = df.index[0]
    trades_list = []
    order_books = []
    base_timestamp = int(df.index[0].timestamp() * 1000)
    
    for i, (timestamp, row) in enumerate(df.iterrows()):
        ts_ms = int(timestamp.timestamp() * 1000) - base_timestamp
        n_trades = max(3, min(8, int(row['volume'] / 15000)))
        prices = np.linspace(row['open'], row['close'], n_trades)
        
        for price in prices:
            side = 'buy' if price >= row['open'] else 'sell'
            trades_list.append({
                'timestamp': ts_ms,
                'price': price,
                'volume': row['volume'] / n_trades,
                'side': side
            })
        
        spread = (row['high'] - row['low']) * 0.01
        mid = (row['high'] + row['low']) / 2
        
        bids = [(mid - spread * (i + 1), row['volume'] / 10) for i in range(5)]
        asks = [(mid + spread * (i + 1), row['volume'] / 10) for i in range(5)]
        
        order_books.append({'bids': bids, 'asks': asks, 'timestamp': ts_ms})
    
    trades_df = pd.DataFrame(trades_list)
    asset_name = ticker
    
    return trades_df, order_books, asset_name, start_time, df


def apply_smoothing(time_axis, price_axis, pressure_matrix, config):
    """Lissage minimal de la surface de pression pour préserver les détails"""
    if config.smooth_sigma > 0.5:
        smoothed = gaussian_filter(pressure_matrix, sigma=config.smooth_sigma)
    else:
        smoothed = pressure_matrix.copy()
    
    factor = config.interpolation_factor
    new_time = np.linspace(time_axis[0], time_axis[-1], len(time_axis) * factor)
    new_price = np.linspace(price_axis[0], price_axis[-1], len(price_axis) * factor)
    
    spline = RectBivariateSpline(time_axis, price_axis, smoothed, kx=1, ky=1)
    upsampled = spline(new_time, new_price)
    
    return new_time, new_price, upsampled


def apply_surface_smoothing(surface_data, sigma):
    """Applique le lissage gaussien à une surface 2D"""
    if sigma > 0.5:
        return gaussian_filter(surface_data, sigma=sigma)
    else:
        return surface_data.copy()


def calculate_pressure_volatility_relationship(pressure_matrix, volatility_df, time_axis, price_axis):
    """
    Calcule la relation entre pression et volatilité pour chaque point temporel
    Retourne des données pour une surface 3D : x=pression, y=horizon temporel, z=volatilité
    """
    # Nettoyer les données de volatilité
    vol_clean = volatility_df.dropna(subset=['volatility']).copy()
    
    # Créer des indices temporels alignés
    n_time_points = min(len(vol_clean), pressure_matrix.shape[0])
    
    # Collecter les points pour interpolation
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
    
    # Convertir en arrays numpy
    pressure_values = np.array(pressure_values)
    time_horizons = np.array(time_horizons)
    volatility_values = np.array(volatility_values)
    
    # Créer une grille régulière pour la surface
    pressure_min = pressure_values.min() if len(pressure_values) > 0 else -1
    pressure_max = pressure_values.max() if len(pressure_values) > 0 else 1
    time_min = time_horizons.min() if len(time_horizons) > 0 else 0
    time_max = time_horizons.max() if len(time_horizons) > 0 else 100
    
    # Créer la grille
    n_pressure_bins = 40
    n_time_bins = 40
    
    pressure_grid_axis = np.linspace(pressure_min, pressure_max, n_pressure_bins)
    time_grid_axis = np.linspace(time_min, time_max, n_time_bins)
    
    pressure_grid, time_grid = np.meshgrid(pressure_grid_axis, time_grid_axis)
    
    # Interpoler la volatilité sur la grille
    if len(pressure_values) > 3:  # Besoin d'au moins 4 points pour l'interpolation
        points = np.column_stack((pressure_values, time_horizons))
        vol_grid = griddata(points, volatility_values, (pressure_grid, time_grid), method='linear')
        
        # Remplacer les NaN par interpolation nearest neighbor
        if np.isnan(vol_grid).any():
            mask = np.isnan(vol_grid)
            vol_grid_nearest = griddata(points, volatility_values, (pressure_grid, time_grid), method='nearest')
            vol_grid[mask] = vol_grid_nearest[mask]
    else:
        # Pas assez de points, créer une grille plate
        vol_grid = np.full_like(pressure_grid, volatility_values.mean() if len(volatility_values) > 0 else 0)
    
    return pressure_grid, time_grid, vol_grid


def create_visualization_json(time_smooth, price_smooth, pressure_smooth, timestamps,
                              volatility_df, asset_name, config):
    """Crée les données de visualisation en JSON pour le frontend - avec 4 graphiques"""
    
    # === GRAPHIQUE 1: PRESSURE SURFACE ===
    X, Y = np.meshgrid(time_smooth, price_smooth)
    Z = pressure_smooth.T
    
    # Remplacer NaN et Inf par 0
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    Y = np.nan_to_num(Y, nan=0.0, posinf=0.0, neginf=0.0)
    Z = np.nan_to_num(Z, nan=0.0, posinf=0.0, neginf=0.0)
    
    # Normaliser l'axe du temps
    time_normalized = np.arange(len(time_smooth))
    X_normalized, Y_normalized = np.meshgrid(time_normalized, price_smooth)
    
    # Préparer les labels temporels
    if timestamps is not None and len(timestamps) > 0:
        sample_rate = max(1, len(timestamps) // 8)
        time_labels = [ts.strftime('%H:%M') if ts.hour or ts.minute 
                      else ts.strftime('%m/%d') for ts in timestamps]
        tick_indices = list(range(0, len(time_normalized), max(1, len(time_normalized) // 8)))
        if tick_indices[-1] != len(time_normalized) - 1:
            tick_indices.append(len(time_normalized) - 1)
        tick_labels = []
        for idx in tick_indices:
            ts_idx = int(idx * len(timestamps) / len(time_normalized))
            ts_idx = min(ts_idx, len(timestamps) - 1)
            tick_labels.append(time_labels[ts_idx])
    else:
        tick_indices = None
        tick_labels = None
    
    pressure_data = {
        'x': X_normalized.tolist(),
        'y': Y_normalized.tolist(),
        'z': Z.tolist(),
        'type': 'surface',
        'colorscale': 'Viridis',
        'name': 'Pressure',
        'tick_indices': tick_indices,
        'tick_labels': tick_labels
    }
    
    # === GRAPHIQUE 2: VOLATILITY SCATTER ===
    vol_clean = volatility_df.dropna(subset=['close', 'volatility']).copy()
    vol_clean['date_num'] = np.arange(len(vol_clean))
    dates = vol_clean.index.strftime('%Y-%m-%d').tolist()
    
    x_vals = np.nan_to_num(vol_clean['date_num'].values, nan=0.0)
    y_vals = np.nan_to_num(vol_clean['close'].values, nan=0.0)
    z_vals = np.nan_to_num(vol_clean['volatility'].values, nan=0.0)
    
    scatter_data = {
        'x': x_vals.tolist(),
        'y': y_vals.tolist(),
        'z': z_vals.tolist(),
        'type': 'scatter3d',
        'mode': 'lines+markers',
        'name': 'Volatility Data',
        'dates': dates,
        'colorscale': 'Viridis'
    }
    
    # === GRAPHIQUE 3: VOLATILITY SURFACE ===
    date_range = np.linspace(vol_clean['date_num'].min(), vol_clean['date_num'].max(), 50)
    price_range = np.linspace(vol_clean['close'].min(), vol_clean['close'].max(), 50)
    date_grid, price_grid = np.meshgrid(date_range, price_range)
    
    points = np.column_stack((vol_clean['date_num'], vol_clean['close']))
    vol_grid = griddata(points, vol_clean['volatility'], (date_grid, price_grid), method='linear')
    
    # Appliquer le smoothing à la surface de volatilité
    vol_grid_smoothed = apply_surface_smoothing(vol_grid, config.smooth_sigma)
    
    vol_grid_smoothed = np.nan_to_num(vol_grid_smoothed, nan=0.0, posinf=0.0, neginf=0.0)
    date_grid = np.nan_to_num(date_grid, nan=0.0, posinf=0.0, neginf=0.0)
    price_grid = np.nan_to_num(price_grid, nan=0.0, posinf=0.0, neginf=0.0)
    
    surface_data = {
        'x': date_grid.tolist(),
        'y': price_grid.tolist(),
        'z': vol_grid_smoothed.tolist(),
        'type': 'surface',
        'colorscale': 'Viridis',
        'name': 'Volatility Surface'
    }
    
    # === GRAPHIQUE 4: PRESSURE-CONDITIONED VOLATILITY ===
    pressure_grid, time_grid, vol_grid = calculate_pressure_volatility_relationship(
        pressure_smooth, volatility_df, time_smooth, price_smooth
    )
    
    # Appliquer le smoothing à la surface pressure-volatility
    vol_grid_smoothed = apply_surface_smoothing(vol_grid, config.smooth_sigma)
    
    # Nettoyer les données
    pressure_grid = np.nan_to_num(pressure_grid, nan=0.0, posinf=0.0, neginf=0.0)
    time_grid = np.nan_to_num(time_grid, nan=0.0, posinf=0.0, neginf=0.0)
    vol_grid_smoothed = np.nan_to_num(vol_grid_smoothed, nan=0.0, posinf=0.0, neginf=0.0)
    
    pressure_vol_data = {
        'x': pressure_grid.tolist(),
        'y': time_grid.tolist(),
        'z': vol_grid_smoothed.tolist(),
        'type': 'surface',
        'name': 'Pressure-Volatility',
        'colorscale': 'Viridis'
    }
    
    return {
        'pressure': pressure_data,
        'scatter': scatter_data,
        'surface': surface_data,
        'pressure_vol': pressure_vol_data,
        'asset_name': asset_name,
        'timestamp': datetime.now().isoformat()
    }


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/analyze', methods=['POST'])
def analyze():
    try:
        data = request.json
        ticker = data.get('ticker', 'AAPL')
        period = data.get('period', '1d')
        interval = data.get('interval', '5m')
        smooth = float(data.get('smooth', 0.3))
        
        # Fetch data
        trades_df, order_books, asset_name, start_time, market_df = fetch_yfinance_data(
            ticker, period, interval
        )
        
        # Configuration
        config = AnalysisConfig()
        config.smooth_sigma = smooth
        
        # Build pressure surface
        pressure_builder = PressureSurfaceBuilder(config)
        time_axis, price_axis, pressure_matrix, timestamps = pressure_builder.build_time_price_grid(
            trades_df, order_books, start_time
        )
        
        # Apply smoothing
        time_smooth, price_smooth, pressure_smooth = apply_smoothing(
            time_axis, price_axis, pressure_matrix, config
        )
        
        # Calculate volatility
        vol_analyzer = VolatilityAnalyzer(config)
        volatility_df = vol_analyzer.calculate_volatility(market_df)
        
        # Generate insights
        insights_analyzer = MarketInsightsAnalyzer()
        pressure_stats = insights_analyzer.analyze_pressure_distribution(pressure_matrix)
        vol_stats = insights_analyzer.analyze_volatility_regime(volatility_df)
        correlation_stats = insights_analyzer.analyze_pressure_volatility_correlation(pressure_matrix, volatility_df)
        insights = insights_analyzer.generate_insights(pressure_stats, vol_stats, correlation_stats)
        
        # Create visualization data
        viz_data = create_visualization_json(
            time_smooth, price_smooth, pressure_smooth, timestamps,
            volatility_df, asset_name, config
        )
        
        # Add statistics
        stats = {
            'data_points': len(market_df),
            'price_min': float(market_df['close'].min()),
            'price_max': float(market_df['close'].max()),
            'vol_mean': float(volatility_df['volatility'].mean()) if 'volatility' in volatility_df.columns else 0,
            'vol_max': float(volatility_df['volatility'].max()) if 'volatility' in volatility_df.columns else 0,
            'pressure_resolution': f"{pressure_smooth.shape[0]} × {pressure_smooth.shape[1]}"
        }
        
        return jsonify({
            'success': True,
            'data': convert_to_native_types(viz_data),
            'stats': convert_to_native_types(stats),
            'insights': convert_to_native_types(insights),
            'analysis': {
                'pressure': convert_to_native_types(pressure_stats),
                'volatility': convert_to_native_types(vol_stats),
                'correlation': convert_to_native_types(correlation_stats)
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@app.route('/export', methods=['POST'])
def export():
    """Exporte l'analyse au format HTML"""
    try:
        data = request.json
        ticker = data.get('ticker', 'AAPL')
        period = data.get('period', '1d')
        interval = data.get('interval', '5m')
        smooth = float(data.get('smooth', 0.3))
        
        # Réutiliser la logique d'analyse
        trades_df, order_books, asset_name, start_time, market_df = fetch_yfinance_data(
            ticker, period, interval
        )
        
        config = AnalysisConfig()
        config.smooth_sigma = smooth
        
        pressure_builder = PressureSurfaceBuilder(config)
        time_axis, price_axis, pressure_matrix, timestamps = pressure_builder.build_time_price_grid(
            trades_df, order_books, start_time
        )
        
        time_smooth, price_smooth, pressure_smooth = apply_smoothing(
            time_axis, price_axis, pressure_matrix, config
        )
        
        vol_analyzer = VolatilityAnalyzer(config)
        volatility_df = vol_analyzer.calculate_volatility(market_df)
        
        # Créer le graphique Plotly complet avec 4 graphiques
        fig = make_subplots(
            rows=2, cols=2,
            specs=[
                [{'type': 'surface'}, {'type': 'scatter3d'}],
                [{'type': 'surface'}, {'type': 'surface'}]
            ],
            subplot_titles=('Order Flow Pressure Map', 'Price-Volatility Scatter', 
                          'Volatility Surface', 'Pressure-Conditioned Volatility'),
            horizontal_spacing=0.08,
            vertical_spacing=0.12
        )
        
        # Ajouter les traces
        T, P = np.meshgrid(time_smooth, price_smooth, indexing='ij')
        
        # Graphique 1: Pressure
        fig.add_trace(
            go.Surface(x=T, y=P, z=pressure_smooth, colorscale='Viridis', name='Pressure'),
            row=1, col=1
        )
        
        # Graphique 2: Volatility Scatter
        vol_clean = volatility_df.dropna(subset=['close', 'volatility']).copy()
        vol_clean['date_num'] = np.arange(len(vol_clean))
        
        fig.add_trace(
            go.Scatter3d(
                x=vol_clean['date_num'],
                y=vol_clean['close'],
                z=vol_clean['volatility'],
                mode='lines+markers',
                marker=dict(size=4, color=vol_clean['volatility'], colorscale='Viridis'),
                line=dict(color=vol_clean['volatility'], colorscale='Viridis', width=4)
            ),
            row=1, col=2
        )
        
        # Graphique 3: Volatility Surface
        date_range = np.linspace(vol_clean['date_num'].min(), vol_clean['date_num'].max(), 50)
        price_range = np.linspace(vol_clean['close'].min(), vol_clean['close'].max(), 50)
        date_grid, price_grid = np.meshgrid(date_range, price_range)
        points = np.column_stack((vol_clean['date_num'], vol_clean['close']))
        vol_grid = griddata(points, vol_clean['volatility'], (date_grid, price_grid), method='linear')
        
        # Appliquer le smoothing
        vol_grid_smoothed = apply_surface_smoothing(vol_grid, config.smooth_sigma)
        
        fig.add_trace(
            go.Surface(x=date_grid, y=price_grid, z=vol_grid_smoothed, colorscale='Viridis', name='Volatility Surface',
                      contours=dict(z=dict(show=True, usecolormap=True, highlightcolor='#FDE724', project=dict(z=True))),
                      opacity=0.95,
                      lighting=dict(ambient=0.9, diffuse=0.5, specular=0.1, roughness=0.9, fresnel=0.0),
                      lightposition=dict(x=0, y=0, z=10000)),
            row=2, col=1
        )
        
        # Graphique 4: Pressure-Conditioned Volatility (Surface)
        pressure_grid, time_grid, vol_grid_4 = calculate_pressure_volatility_relationship(
            pressure_smooth, volatility_df, time_smooth, price_smooth
        )
        
        # Appliquer le smoothing
        vol_grid_4_smoothed = apply_surface_smoothing(vol_grid_4, config.smooth_sigma)
        
        fig.add_trace(
            go.Surface(
                x=pressure_grid,
                y=time_grid,
                z=vol_grid_4_smoothed,
                colorscale='Viridis',
                name='Pressure-Volatility Surface',
                contours=dict(z=dict(show=True, usecolormap=True, highlightcolor='#FDE724', project=dict(z=True))),
                opacity=0.95,
                lighting=dict(
                    ambient=0.9,
                    diffuse=0.5,
                    specular=0.1,
                    roughness=0.9,
                    fresnel=0.0
                ),
                lightposition=dict(x=0, y=0, z=10000)
            ),
            row=2, col=2
        )
        
        # Configuration du layout
        fig.update_layout(
            title=f"{asset_name} - Combined Analysis (4 Graphs)",
            height=1200,
            showlegend=False,
            paper_bgcolor='#0a0a0a',
            plot_bgcolor='#000000',
            font=dict(color='white', family='Arial', size=12)
        )
        
        # Convertir en HTML
        html_str = fig.to_html(config={'displayModeBar': True, 'displaylogo': False})
        
        # Retourner le fichier
        return send_file(
            io.BytesIO(html_str.encode()),
            mimetype='text/html',
            as_attachment=True,
            download_name=f'{ticker}_analysis_{datetime.now().strftime("%Y%m%d_%H%M%S")}.html'
        )
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


if __name__ == '__main__':
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                      ║
║           INTERFACE WEB - ANALYSEUR DE MARCHÉ (4 GRAPHS)            ║
║           Pressure + Volatility + Pressure-Conditioned Vol          ║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝

🚀 Démarrage du serveur...
📊 Interface disponible sur: http://localhost:5008
    """)
    app.run(debug=True, host='0.0.0.0', port=5008)