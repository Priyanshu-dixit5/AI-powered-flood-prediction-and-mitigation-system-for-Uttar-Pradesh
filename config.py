"""
HYDRO-SENTINEL Configuration Module
====================================
Central configuration for the Flood Prediction & Mitigation System.
Loads environment variables and defines constants for UP flood-prone districts.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env')

# ============================================
# PATHS
# ============================================
DATA_DIR = BASE_DIR / 'data'
SENTINEL_DIR = DATA_DIR / 'sentinel1'
ERA5_DIR = DATA_DIR / 'era5'
VECTOR_DIR = DATA_DIR / 'vector'
HISTORICAL_DIR = DATA_DIR / 'historical'
OUTPUT_DIR = BASE_DIR / 'output'
FLOOD_MASKS_DIR = OUTPUT_DIR / 'flood_masks'
REPORTS_DIR = OUTPUT_DIR / 'reports'
PREDICTIONS_DIR = OUTPUT_DIR / 'predictions'

# Create directories
for d in [SENTINEL_DIR, ERA5_DIR, VECTOR_DIR, HISTORICAL_DIR,
          FLOOD_MASKS_DIR, REPORTS_DIR, PREDICTIONS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ============================================
# COPERNICUS CREDENTIALS
# ============================================
COPERNICUS_CLIENT_ID = os.getenv('COPERNICUS_CLIENT_ID', '')
COPERNICUS_CLIENT_SECRET = os.getenv('COPERNICUS_CLIENT_SECRET', '')
COPERNICUS_USERNAME = os.getenv('COPERNICUS_USERNAME', '')
COPERNICUS_PASSWORD = os.getenv('COPERNICUS_PASSWORD', '')

# ============================================
# CDS API
# ============================================
CDS_API_KEY = os.getenv('CDS_API_KEY', '')
CDS_API_URL = os.getenv('CDS_API_URL', 'https://cds.climate.copernicus.eu/api/v2')

# ============================================
# FLASK
# ============================================
FLASK_SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'hydro-sentinel-dev-key')
FLASK_PORT = int(os.getenv('FLASK_PORT', 5000))
FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'

# ============================================
# ALERT SYSTEM
# ============================================
ALERT_EMAIL_ENABLED = os.getenv('ALERT_EMAIL_ENABLED', 'False').lower() == 'true'
ALERT_EMAIL_SMTP = os.getenv('ALERT_EMAIL_SMTP', 'smtp.gmail.com')
ALERT_EMAIL_PORT = int(os.getenv('ALERT_EMAIL_PORT', 587))
ALERT_EMAIL_USER = os.getenv('ALERT_EMAIL_USER', '')
ALERT_EMAIL_PASSWORD = os.getenv('ALERT_EMAIL_PASSWORD', '')
ALERT_EMAIL_RECIPIENTS = os.getenv('ALERT_EMAIL_RECIPIENTS', '').split(',')

# ============================================
# THRESHOLDS FOR AUTO-TRIGGER
# ============================================
RAINFALL_THRESHOLD_MM = float(os.getenv('RAINFALL_THRESHOLD_MM', 100))
SOIL_MOISTURE_THRESHOLD = float(os.getenv('SOIL_MOISTURE_THRESHOLD', 0.85))
RIVER_LEVEL_THRESHOLD_M = float(os.getenv('RIVER_LEVEL_THRESHOLD_M', 8.5))

# ============================================
# UTTAR PRADESH FLOOD-PRONE DISTRICTS
# ============================================
# Comprehensive database of flood-vulnerable districts with geographic,
# hydrological, and demographic data based on NDMA and UP SDMA records.

UP_FLOOD_DISTRICTS = {
    "Gorakhpur": {
        "lat": 26.7606,
        "lon": 83.3732,
        "rivers": ["Rapti", "Ghaghra", "Rohini"],
        "flood_risk": "Very High",
        "risk_score": 0.95,
        "population": 4440895,
        "area_km2": 3483,
        "flood_prone_area_pct": 65,
        "primary_cause": "River Overflow - Rapti and Ghaghra rivers regularly breach banks during monsoon",
        "avg_annual_rainfall_mm": 1346,
        "historical_major_floods": [2017, 2018, 2019, 2020, 2021, 2023, 2024],
        "elevation_m": 75,
        "bbox": [83.1, 26.5, 83.7, 27.0]
    },
    "Ballia": {
        "lat": 25.7607,
        "lon": 84.1487,
        "rivers": ["Ganga", "Ghaghra", "Tons"],
        "flood_risk": "Very High",
        "risk_score": 0.93,
        "population": 3239774,
        "area_km2": 2981,
        "flood_prone_area_pct": 70,
        "primary_cause": "Confluence flooding - Located at Ganga-Ghaghra confluence, chronic flood zone",
        "avg_annual_rainfall_mm": 1050,
        "historical_major_floods": [2013, 2016, 2017, 2019, 2020, 2023, 2024],
        "elevation_m": 60,
        "bbox": [83.8, 25.5, 84.4, 26.0]
    },
    "Lakhimpur Kheri": {
        "lat": 27.9462,
        "lon": 80.7801,
        "rivers": ["Sharda", "Ghaghra", "Mohana", "Ull"],
        "flood_risk": "Very High",
        "risk_score": 0.92,
        "population": 4021243,
        "area_km2": 7680,
        "flood_prone_area_pct": 55,
        "primary_cause": "Dam water release from Nepal and Sharda river overflow",
        "avg_annual_rainfall_mm": 1150,
        "historical_major_floods": [2014, 2017, 2019, 2021, 2023, 2024],
        "elevation_m": 145,
        "bbox": [80.3, 27.6, 81.3, 28.4]
    },
    "Bahraich": {
        "lat": 27.5745,
        "lon": 81.5958,
        "rivers": ["Ghaghra", "Rapti", "Sharda"],
        "flood_risk": "High",
        "risk_score": 0.88,
        "population": 3487731,
        "area_km2": 4926,
        "flood_prone_area_pct": 50,
        "primary_cause": "Ghaghra and Rapti river overflow intensified by Nepal dam releases",
        "avg_annual_rainfall_mm": 1100,
        "historical_major_floods": [2017, 2019, 2021, 2023, 2024],
        "elevation_m": 120,
        "bbox": [81.1, 27.2, 82.0, 28.0]
    },
    "Shravasti": {
        "lat": 27.5067,
        "lon": 82.0153,
        "rivers": ["Rapti", "Ghaghra"],
        "flood_risk": "High",
        "risk_score": 0.86,
        "population": 1114615,
        "area_km2": 1178,
        "flood_prone_area_pct": 45,
        "primary_cause": "Rapti and Ghaghra overflow; flat Terai terrain impedes drainage",
        "avg_annual_rainfall_mm": 1180,
        "historical_major_floods": [2017, 2019, 2020, 2023, 2024],
        "elevation_m": 125,
        "bbox": [81.7, 27.2, 82.3, 27.8]
    },
    "Varanasi": {
        "lat": 25.3176,
        "lon": 83.0103,
        "rivers": ["Ganga", "Varuna", "Assi"],
        "flood_risk": "High",
        "risk_score": 0.85,
        "population": 3676841,
        "area_km2": 1535,
        "flood_prone_area_pct": 40,
        "primary_cause": "Ganga overflow during peak monsoon; riverine and urban flooding combined",
        "avg_annual_rainfall_mm": 1030,
        "historical_major_floods": [2013, 2016, 2018, 2019, 2023, 2024],
        "elevation_m": 81,
        "bbox": [82.8, 25.1, 83.2, 25.5]
    },
    "Prayagraj": {
        "lat": 25.4358,
        "lon": 81.8463,
        "rivers": ["Ganga", "Yamuna", "Saraswati"],
        "flood_risk": "High",
        "risk_score": 0.84,
        "population": 5954391,
        "area_km2": 5482,
        "flood_prone_area_pct": 35,
        "primary_cause": "Ganga-Yamuna confluence flooding; backwater effect during heavy rains",
        "avg_annual_rainfall_mm": 980,
        "historical_major_floods": [2013, 2016, 2019, 2023, 2024],
        "elevation_m": 98,
        "bbox": [81.4, 25.1, 82.3, 25.8]
    },
    "Barabanki": {
        "lat": 26.9320,
        "lon": 81.1868,
        "rivers": ["Ghaghra", "Gomti", "Kalyani"],
        "flood_risk": "High",
        "risk_score": 0.82,
        "population": 3260699,
        "area_km2": 3825,
        "flood_prone_area_pct": 40,
        "primary_cause": "Ghaghra and Gomti overflow during sustained monsoon rainfall",
        "avg_annual_rainfall_mm": 1000,
        "historical_major_floods": [2017, 2019, 2021, 2023],
        "elevation_m": 120,
        "bbox": [80.8, 26.6, 81.5, 27.2]
    },
    "Gonda": {
        "lat": 27.1340,
        "lon": 81.9619,
        "rivers": ["Ghaghra", "Saryu", "Mana"],
        "flood_risk": "High",
        "risk_score": 0.81,
        "population": 3433919,
        "area_km2": 4003,
        "flood_prone_area_pct": 42,
        "primary_cause": "Ghaghra and Saryu river overflow; low-lying terrain causes waterlogging",
        "avg_annual_rainfall_mm": 1080,
        "historical_major_floods": [2017, 2019, 2021, 2023, 2024],
        "elevation_m": 105,
        "bbox": [81.5, 26.8, 82.4, 27.4]
    },
    "Siddharth Nagar": {
        "lat": 27.2827,
        "lon": 83.0897,
        "rivers": ["Rapti", "Budhi Rapti", "Ami"],
        "flood_risk": "High",
        "risk_score": 0.80,
        "population": 2553526,
        "area_km2": 2895,
        "flood_prone_area_pct": 38,
        "primary_cause": "Rapti river overflow; proximity to Nepal border amplifies flood impact",
        "avg_annual_rainfall_mm": 1200,
        "historical_major_floods": [2017, 2019, 2020, 2023, 2024],
        "elevation_m": 90,
        "bbox": [82.7, 27.0, 83.4, 27.6]
    },
    "Azamgarh": {
        "lat": 26.0735,
        "lon": 83.1862,
        "rivers": ["Tons", "Ghaghra", "Majhui"],
        "flood_risk": "Moderate-High",
        "risk_score": 0.76,
        "population": 4616509,
        "area_km2": 4234,
        "flood_prone_area_pct": 35,
        "primary_cause": "Tons and minor tributary overflow; poor drainage infrastructure",
        "avg_annual_rainfall_mm": 1000,
        "historical_major_floods": [2017, 2019, 2023, 2024],
        "elevation_m": 70,
        "bbox": [82.9, 25.8, 83.5, 26.4]
    },
    "Ghazipur": {
        "lat": 25.5840,
        "lon": 83.5760,
        "rivers": ["Ganga", "Gomti", "Gangi"],
        "flood_risk": "Moderate-High",
        "risk_score": 0.75,
        "population": 3622727,
        "area_km2": 3384,
        "flood_prone_area_pct": 38,
        "primary_cause": "Ganga river overflow; downstream of Varanasi catchment area",
        "avg_annual_rainfall_mm": 1010,
        "historical_major_floods": [2016, 2019, 2023, 2024],
        "elevation_m": 65,
        "bbox": [83.3, 25.3, 83.9, 25.9]
    },
    "Kushinagar": {
        "lat": 26.7397,
        "lon": 83.8888,
        "rivers": ["Gandak", "Little Gandak", "Ami"],
        "flood_risk": "High",
        "risk_score": 0.83,
        "population": 3564544,
        "area_km2": 2909,
        "flood_prone_area_pct": 48,
        "primary_cause": "Gandak river overflow; flat terrain causes prolonged waterlogging",
        "avg_annual_rainfall_mm": 1220,
        "historical_major_floods": [2017, 2019, 2020, 2023, 2024],
        "elevation_m": 72,
        "bbox": [83.6, 26.5, 84.2, 27.0]
    },
    "Deoria": {
        "lat": 26.5024,
        "lon": 83.7814,
        "rivers": ["Ghaghra", "Rapti", "Little Gandak"],
        "flood_risk": "High",
        "risk_score": 0.82,
        "population": 3100946,
        "area_km2": 2535,
        "flood_prone_area_pct": 45,
        "primary_cause": "Multiple river confluence; receives excess water from Gorakhpur basin",
        "avg_annual_rainfall_mm": 1180,
        "historical_major_floods": [2017, 2019, 2021, 2023, 2024],
        "elevation_m": 68,
        "bbox": [83.5, 26.2, 84.1, 26.8]
    },
    "Maharajganj": {
        "lat": 27.1200,
        "lon": 83.5600,
        "rivers": ["Gandak", "Rapti", "Rohini"],
        "flood_risk": "High",
        "risk_score": 0.84,
        "population": 2684703,
        "area_km2": 2952,
        "flood_prone_area_pct": 50,
        "primary_cause": "Terai region flooding; Nepal border rivers and dam releases",
        "avg_annual_rainfall_mm": 1350,
        "historical_major_floods": [2017, 2019, 2020, 2023, 2024, 2025],
        "elevation_m": 88,
        "bbox": [83.2, 26.8, 83.9, 27.4]
    }
}

# ============================================
# FLOOD RISK THRESHOLDS & CLASSIFICATION
# ============================================
RISK_LEVELS = {
    "Critical": {"min_score": 0.90, "color": "#FF0000", "alert_level": 5},
    "Very High": {"min_score": 0.80, "color": "#FF4500", "alert_level": 4},
    "High": {"min_score": 0.70, "color": "#FF8C00", "alert_level": 3},
    "Moderate": {"min_score": 0.50, "color": "#FFD700", "alert_level": 2},
    "Low": {"min_score": 0.30, "color": "#32CD32", "alert_level": 1},
    "Minimal": {"min_score": 0.0, "color": "#00CED1", "alert_level": 0}
}

# Monsoon months (June - October for UP)
MONSOON_MONTHS = [6, 7, 8, 9, 10]

# SAR processing parameters
OTSU_SIGMA = 0.5  # Gaussian blur sigma for noise reduction before Otsu
MIN_FLOOD_AREA_M2 = 10000  # Minimum area to consider as flood (filter noise)
SAR_POLARIZATION = 'VV'  # Sentinel-1 polarization band

# Time-series model parameters
LSTM_LOOKBACK_DAYS = 30  # Days of history for LSTM prediction
PREDICTION_HORIZON_DAYS = 7  # Days ahead to predict
LSTM_EPOCHS = 50
LSTM_BATCH_SIZE = 32

# Map Configuration
MAP_CENTER = [float(os.getenv('DEFAULT_LATITUDE', 26.8)),
              float(os.getenv('DEFAULT_LONGITUDE', 81.0))]
MAP_ZOOM = int(os.getenv('DEFAULT_ZOOM', 7))

def get_risk_level(score):
    """Get risk level classification from numerical score."""
    for level, config in sorted(RISK_LEVELS.items(), 
                                 key=lambda x: x[1]['min_score'], reverse=True):
        if score >= config['min_score']:
            return level, config
    return "Minimal", RISK_LEVELS["Minimal"]

def get_district_info(district_name):
    """Get district information by name (case-insensitive partial match)."""
    for name, info in UP_FLOOD_DISTRICTS.items():
        if district_name.lower() in name.lower():
            return name, info
    return None, None
