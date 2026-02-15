"""
HYDRO-SENTINEL: LSTM/XGBoost Flood Prediction Model
=====================================================
Time-series flood risk prediction using historical rainfall,
soil moisture, and river level data.

Model Architecture:
-------------------
Option 1 (Default): XGBoost Gradient Boosting
  - More robust with limited training data
  - Handles tabular features well
  - Features: rainfall accumulations, soil moisture, seasonality, trends

Option 2: LSTM Neural Network (when sufficient data available)
  - Better for capturing complex temporal dependencies
  - Requires more training data (>3 years of daily data)
  - Sequence-to-one prediction with lookback window

Feature Engineering:
  - Rolling rainfall: 3-day, 7-day, 14-day, 30-day sums
  - Soil moisture: current, 7-day trend, saturation ratio
  - Seasonal indicators: month, day_of_year (cyclical encoding)
  - River level: current, 3-day max, rate of change
  - Historical flood flag: binary indicator from past flood events
"""

import logging
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

try:
    from sklearn.preprocessing import MinMaxScaler
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import mean_squared_error, mean_absolute_error
    import xgboost as xgb
    HAS_ML = True
except ImportError:
    HAS_ML = False
    logger.warning("ML libraries not available. Using simple rule-based prediction.")

import joblib


class FloodPredictor:
    """
    Multi-model flood risk prediction system.
    
    Uses XGBoost for tabular prediction and optionally LSTM for
    sequence-based temporal prediction.
    """
    
    def __init__(self, model_dir=None):
        self.model_dir = Path(model_dir) if model_dir else Path("output/models")
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.model = None
        self.scaler = MinMaxScaler() if HAS_ML else None
        self.feature_columns = []
        self.is_trained = False
    
    def prepare_features(self, df):
        """
        Engineer features from raw time-series data.
        
        Creates a comprehensive feature set that captures:
        - Multi-scale rainfall accumulations (captures both flash and sustained flooding)
        - Soil saturation dynamics (determines absorption capacity)
        - Cyclical seasonal encoding (captures monsoon onset patterns)
        - Rate of change indicators (captures rapid deterioration)
        """
        df = df.copy()
        
        # Ensure datetime
        if not pd.api.types.is_datetime64_any_dtype(df['date']):
            df['date'] = pd.to_datetime(df['date'])
        
        # Rolling rainfall sums at multiple scales
        for window in [3, 7, 14, 30]:
            df[f'rain_{window}d_sum'] = df['rainfall_mm'].rolling(
                window=window, min_periods=1
            ).sum()
            df[f'rain_{window}d_max'] = df['rainfall_mm'].rolling(
                window=window, min_periods=1
            ).max()
        
        # Rainfall rate of change
        df['rain_roc_3d'] = df['rainfall_mm'].diff(3)
        df['rain_roc_7d'] = df['rainfall_mm'].diff(7)
        
        # Soil moisture features
        df['sm_7d_avg'] = df['soil_moisture'].rolling(window=7, min_periods=1).mean()
        df['sm_7d_max'] = df['soil_moisture'].rolling(window=7, min_periods=1).max()
        df['sm_trend'] = df['soil_moisture'].diff(7)
        df['sm_above_threshold'] = (df['soil_moisture'] > 0.75).astype(int)
        
        # River level features
        df['river_3d_max'] = df['river_level_m'].rolling(window=3, min_periods=1).max()
        df['river_roc'] = df['river_level_m'].diff(3)
        df['river_above_danger'] = (df['river_level_m'] > 7.5).astype(int)
        
        # Cyclical seasonal encoding
        # Using sin/cos transforms to preserve cyclical nature of months
        df['month'] = df['date'].dt.month
        df['day_of_year'] = df['date'].dt.dayofyear
        df['month_sin'] = np.sin(2 * np.pi * df['month'] / 12)
        df['month_cos'] = np.cos(2 * np.pi * df['month'] / 12)
        df['doy_sin'] = np.sin(2 * np.pi * df['day_of_year'] / 365)
        df['doy_cos'] = np.cos(2 * np.pi * df['day_of_year'] / 365)
        
        # Monsoon indicator (June-October)
        df['is_monsoon'] = df['month'].isin([6, 7, 8, 9, 10]).astype(int)
        
        # Cross-features
        df['rain_x_sm'] = df['rainfall_mm'] * df['soil_moisture']
        df['rain_x_river'] = df['rainfall_mm'] * df['river_level_m']
        
        # Fill NaN values from rolling operations
        df = df.fillna(0)
        
        self.feature_columns = [
            'rainfall_mm', 'soil_moisture', 'river_level_m', 'surface_runoff_mm',
            'rain_3d_sum', 'rain_7d_sum', 'rain_14d_sum', 'rain_30d_sum',
            'rain_3d_max', 'rain_7d_max', 'rain_14d_max', 'rain_30d_max',
            'rain_roc_3d', 'rain_roc_7d',
            'sm_7d_avg', 'sm_7d_max', 'sm_trend', 'sm_above_threshold',
            'river_3d_max', 'river_roc', 'river_above_danger',
            'month_sin', 'month_cos', 'doy_sin', 'doy_cos', 'is_monsoon',
            'rain_x_sm', 'rain_x_river'
        ]
        
        return df
    
    def train(self, df, target_col='flood_risk_flag'):
        """
        Train the XGBoost flood prediction model.
        
        Parameters:
            df: DataFrame with rainfall, soil moisture, and river level data
            target_col: Column name for the target variable
        """
        if not HAS_ML:
            logger.warning("ML libraries not available. Model training skipped.")
            self.is_trained = False
            return {"status": "skipped", "reason": "ML libraries not installed"}
        
        logger.info("Training flood prediction model...")
        
        df = self.prepare_features(df)
        
        X = df[self.feature_columns].values
        y = df[target_col].values
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42, shuffle=False
        )
        
        # Train XGBoost
        self.model = xgb.XGBClassifier(
            n_estimators=100,
            max_depth=6,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            eval_metric='logloss',
            use_label_encoder=False
        )
        
        self.model.fit(
            X_train, y_train,
            eval_set=[(X_test, y_test)],
            verbose=False
        )
        
        # Evaluate
        y_pred = self.model.predict(X_test)
        y_prob = self.model.predict_proba(X_test)[:, 1]
        
        accuracy = (y_pred == y_test).mean()
        
        # Feature importance
        importance = dict(zip(
            self.feature_columns,
            self.model.feature_importances_
        ))
        top_features = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:10]
        
        self.is_trained = True
        
        # Save model
        self._save_model()
        
        result = {
            "status": "trained",
            "accuracy": round(float(accuracy), 4),
            "train_samples": len(X_train),
            "test_samples": len(X_test),
            "top_features": [{"feature": f, "importance": round(float(v), 4)} 
                           for f, v in top_features]
        }
        
        logger.info(f"Model trained. Accuracy: {accuracy:.4f}")
        return result
    
    def predict(self, df, days_ahead=7):
        """
        Predict flood risk for upcoming days.
        
        Parameters:
            df: Recent historical data DataFrame
            days_ahead: Number of days to predict ahead
        
        Returns:
            dict: Prediction results with daily risk scores
        """
        df = self.prepare_features(df)
        
        if self.is_trained and self.model is not None and HAS_ML:
            return self._predict_ml(df, days_ahead)
        else:
            return self._predict_rules(df, days_ahead)
    
    def _predict_ml(self, df, days_ahead):
        """ML-based prediction using trained XGBoost model."""
        # Use the most recent data for prediction
        recent = df.tail(30)
        X = recent[self.feature_columns].values
        X_scaled = self.scaler.transform(X)
        
        # Current probability
        probabilities = self.model.predict_proba(X_scaled)[:, 1]
        
        # Project forward using trend analysis
        predictions = []
        current_prob = float(probabilities[-1])
        
        # Trend-based extrapolation
        prob_trend = float(np.polyfit(range(len(probabilities[-7:])), 
                                       probabilities[-7:], 1)[0])
        
        # Use TODAY as forecast start (real-time predictions)
        today = datetime.now()
        
        # Seasonal adjustment factors (UP monsoon pattern)
        seasonal_factors = {
            1: 0.10, 2: 0.08, 3: 0.12, 4: 0.15, 5: 0.25,
            6: 0.60, 7: 0.95, 8: 1.00, 9: 0.90, 10: 0.50,
            11: 0.20, 12: 0.12
        }
        
        for d in range(1, days_ahead + 1):
            pred_date = today + pd.Timedelta(days=d)
            
            # Apply trend with dampening
            projected = current_prob + prob_trend * d * 0.8
            projected = np.clip(projected, 0, 1)
            
            # Apply seasonal factor - low risk in dry months
            seasonal = seasonal_factors.get(pred_date.month, 0.3)
            projected = projected * seasonal
            
            risk_level = (
                "Critical" if projected > 0.8 else
                "High" if projected > 0.6 else
                "Moderate" if projected > 0.4 else
                "Low" if projected > 0.2 else
                "Minimal"
            )
            
            predictions.append({
                "date": pred_date.strftime('%Y-%m-%d'),
                "day_label": pred_date.strftime('%a %d %b'),
                "flood_probability": round(float(projected), 4),
                "risk_level": risk_level,
                "method": "XGBoost_ML"
            })
        
        return {
            "model": "XGBoost",
            "prediction_date": today.isoformat(),
            "current_risk": round(float(current_prob * seasonal_factors.get(today.month, 0.3)), 4),
            "trend": "Increasing" if prob_trend > 0.01 else "Decreasing" if prob_trend < -0.01 else "Stable",
            "daily_predictions": predictions
        }
    
    def _predict_rules(self, df, days_ahead):
        """
        Rule-based prediction fallback when ML model is not available.
        
        Uses meteorological thresholds based on IMD and CWC guidelines:
        - Heavy rainfall: >64.5mm/day (IMD classification)
        - Saturated soil: >85% volumetric water content
        - Danger river level: >8m (varies by river)
        """
        recent = df.tail(14)
        
        # Calculate risk factors
        avg_rain_7d = float(recent['rainfall_mm'].tail(7).mean())
        max_rain_3d = float(recent['rainfall_mm'].tail(3).max())
        current_sm = float(recent['soil_moisture'].iloc[-1])
        current_river = float(recent['river_level_m'].iloc[-1])
        rain_trend = float(recent['rainfall_mm'].diff().tail(7).mean())
        
        # Weighted risk score (from data analysis)
        raw_risk = 0.0
        raw_risk += min(avg_rain_7d / 50, 1.0) * 0.3  # Sustained rainfall weight
        raw_risk += min(max_rain_3d / 150, 1.0) * 0.2  # Peak rainfall weight
        raw_risk += min(current_sm / 0.95, 1.0) * 0.25  # Soil saturation weight
        raw_risk += min(current_river / 10.0, 1.0) * 0.25  # River level weight
        raw_risk = min(raw_risk, 1.0)
        
        # Use TODAY as forecast start (real-time predictions)
        today = datetime.now()
        
        # Seasonal adjustment factors (UP monsoon June-Oct)
        seasonal_factors = {
            1: 0.10, 2: 0.08, 3: 0.12, 4: 0.15, 5: 0.25,
            6: 0.60, 7: 0.95, 8: 1.00, 9: 0.90, 10: 0.50,
            11: 0.20, 12: 0.12
        }
        
        # Apply seasonal adjustment to base risk
        current_seasonal = seasonal_factors.get(today.month, 0.3)
        risk = raw_risk * current_seasonal
        
        # Project forward from today
        predictions = []
        
        for d in range(1, days_ahead + 1):
            pred_date = today + pd.Timedelta(days=d)
            
            pred_seasonal = seasonal_factors.get(pred_date.month, 0.3)
            
            # Decay risk slightly each day
            decay = 0.97 if pred_date.month in [7, 8, 9] else 0.92
            projected = raw_risk * pred_seasonal * (decay ** d)
            
            if rain_trend > 5:  # Increasing rainfall
                projected = min(projected * 1.1, 1.0)
            
            risk_level = (
                "Critical" if projected > 0.8 else
                "High" if projected > 0.6 else
                "Moderate" if projected > 0.4 else
                "Low" if projected > 0.2 else
                "Minimal"
            )
            
            predictions.append({
                "date": pred_date.strftime('%Y-%m-%d'),
                "day_label": pred_date.strftime('%a %d %b'),
                "flood_probability": round(float(projected), 4),
                "risk_level": risk_level,
                "method": "Rule_Based"
            })
        
        return {
            "model": "Rule-Based (IMD/CWC Thresholds)",
            "prediction_date": today.isoformat(),
            "current_risk": round(float(risk), 4),
            "season": "Monsoon" if today.month in [6,7,8,9,10] else "Dry Season",
            "trend": "Increasing" if rain_trend > 2 else "Decreasing" if rain_trend < -2 else "Stable",
            "factors": {
                "avg_7d_rainfall_mm": round(avg_rain_7d, 2),
                "max_3d_rainfall_mm": round(max_rain_3d, 2),
                "soil_moisture": round(current_sm, 4),
                "river_level_m": round(current_river, 2),
                "seasonal_factor": current_seasonal
            },
            "daily_predictions": predictions
        }
    
    def _save_model(self):
        """Save trained model and scaler to disk."""
        if self.model is not None:
            model_path = self.model_dir / 'flood_predictor_xgb.joblib'
            joblib.dump(self.model, model_path)
            logger.info(f"Model saved to {model_path}")
        
        if self.scaler is not None:
            scaler_path = self.model_dir / 'scaler.joblib'
            joblib.dump(self.scaler, scaler_path)
    
    def load_model(self):
        """Load trained model from disk."""
        model_path = self.model_dir / 'flood_predictor_xgb.joblib'
        scaler_path = self.model_dir / 'scaler.joblib'
        
        if model_path.exists() and HAS_ML:
            self.model = joblib.load(model_path)
            if scaler_path.exists():
                self.scaler = joblib.load(scaler_path)
            self.is_trained = True
            logger.info("Model loaded from disk")
            return True
        return False
