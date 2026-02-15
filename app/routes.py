"""
HYDRO-SENTINEL: Flask API Routes
==================================
REST API endpoints for the Flood Prediction Dashboard.
Serves the frontend and provides data APIs for map visualization,
rainfall charts, predictions, and impact reports.
"""

import json
import logging
import sys
import math
import random
from pathlib import Path
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, request, send_from_directory
from flask_cors import CORS

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import UP_FLOOD_DISTRICTS, FLASK_SECRET_KEY, get_district_info, get_risk_level

logger = logging.getLogger(__name__)

app = Flask(__name__,
            static_folder='static',
            template_folder='templates')
app.secret_key = FLASK_SECRET_KEY
CORS(app)

# Cache for analysis results
_analysis_cache = {}


# ============================================
# PAGES
# ============================================

@app.route('/')
def index():
    """Serve the main dashboard page."""
    return render_template('index.html', active_page='dashboard')

@app.route('/predictions')
def predictions_page():
    """Serve the predictions page."""
    return render_template('predictions.html', active_page='predictions')

@app.route('/alerts')
def alerts_page():
    """Serve the alerts page."""
    return render_template('alerts.html', active_page='alerts')

@app.route('/risk')
def risk_page():
    """Serve the risk assessment page."""
    return render_template('risk.html', active_page='risk')

@app.route('/about')
def about_page():
    """Serve the about page."""
    return render_template('about.html', active_page='about')


# ============================================
# DISTRICT DATA APIs
# ============================================

@app.route('/api/districts')
def get_districts():
    """Get all flood-prone districts with seasonal-adjusted risk."""
    districts = []
    now = datetime.now()
    
    # Seasonal factors for UP monsoon
    seasonal_factors = {
        1: 0.10, 2: 0.08, 3: 0.12, 4: 0.15, 5: 0.25,
        6: 0.60, 7: 0.95, 8: 1.00, 9: 0.90, 10: 0.50,
        11: 0.20, 12: 0.12
    }
    seasonal = seasonal_factors.get(now.month, 0.3)
    
    for name, info in UP_FLOOD_DISTRICTS.items():
        base_score = info['risk_score']
        current_risk = round(base_score * seasonal, 4)
        
        # Get risk level based on current seasonal risk
        level, level_config = get_risk_level(current_risk)
        
        # Risk label for current season
        if current_risk > 0.80:
            current_label = "Critical"
        elif current_risk > 0.60:
            current_label = "High"
        elif current_risk > 0.40:
            current_label = "Moderate"
        elif current_risk > 0.20:
            current_label = "Low"
        else:
            current_label = "Minimal"
        
        districts.append({
            "name": name,
            "lat": info['lat'],
            "lon": info['lon'],
            "rivers": info['rivers'],
            "flood_risk": info['flood_risk'],
            "risk_score": base_score,
            "current_risk": current_risk,
            "current_risk_label": current_label,
            "risk_color": level_config['color'],
            "population": info['population'],
            "area_km2": info['area_km2'],
            "flood_prone_area_pct": info['flood_prone_area_pct'],
            "primary_cause": info['primary_cause'],
            "elevation_m": info['elevation_m'],
            "avg_annual_rainfall_mm": info['avg_annual_rainfall_mm'],
            "historical_major_floods": info.get('historical_major_floods', [])
        })
    
    return jsonify({
        "status": "success",
        "districts": districts,
        "total": len(districts),
        "season": _get_season_label(now.month),
        "seasonal_factor": seasonal,
        "timestamp": now.isoformat()
    })


@app.route('/api/district-boundaries')
def get_district_boundaries():
    """Get district boundary GeoJSON."""
    from config import VECTOR_DIR
    
    boundary_file = VECTOR_DIR / 'up_districts.geojson'
    
    if boundary_file.exists():
        with open(boundary_file) as f:
            return jsonify(json.load(f))
    
    # Generate if not exists
    from demo.generate_demo_data import _generate_district_boundaries
    geojson = _generate_district_boundaries(UP_FLOOD_DISTRICTS, VECTOR_DIR)
    return jsonify(geojson)


# ============================================
# ANALYSIS APIs
# ============================================

@app.route('/api/analyze/<district_name>')
def analyze_district_api(district_name):
    """
    Run full CrewAI pipeline analysis for a district.
    This is the main endpoint that the user triggers by selecting a district.
    """
    name, info = get_district_info(district_name)
    
    if not info:
        return jsonify({
            "status": "error",
            "message": f"District '{district_name}' not found. Available: {list(UP_FLOOD_DISTRICTS.keys())}"
        }), 404
    
    # Check cache
    cache_key = f"{name}_{datetime.now().strftime('%Y%m%d')}"
    if cache_key in _analysis_cache:
        return jsonify({
            "status": "success",
            "cached": True,
            "data": _analysis_cache[cache_key]
        })
    
    try:
        from agents.crew_config import analyze_district
        result = analyze_district(name, info)
        
        # Cache result
        _analysis_cache[cache_key] = result
        
        return jsonify({
            "status": "success",
            "cached": False,
            "data": result
        })
    except Exception as e:
        logger.error(f"Analysis failed for {name}: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


@app.route('/api/flood-data/<district_name>/<int:year>')
def get_flood_data(district_name, year):
    """Get flood extent GeoJSON for a specific district and year."""
    name, info = get_district_info(district_name)
    
    if not info:
        return jsonify({"status": "error", "message": "District not found"}), 404
    
    try:
        from agents.mapper import _generate_historical_floods
        
        historical = _generate_historical_floods(name, info)
        year_str = str(year)
        
        if year_str in historical:
            return jsonify({
                "status": "success",
                "district": name,
                "year": year,
                "flood_map": historical[year_str]
            })
        else:
            return jsonify({
                "status": "error", 
                "message": f"No data for year {year}"
            }), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/api/flood-history/<district_name>')
def get_flood_history(district_name):
    """Get all historical flood data (2023-2026) for a district."""
    name, info = get_district_info(district_name)
    
    if not info:
        return jsonify({"status": "error", "message": "District not found"}), 404
    
    try:
        from agents.mapper import _generate_historical_floods
        
        historical = _generate_historical_floods(name, info)
        
        # Summary per year
        summary = {}
        for year_str, flood_map in historical.items():
            meta = flood_map.get("metadata", {})
            summary[year_str] = {
                "total_polygons": meta.get("total_flood_polygons", 0),
                "total_area_km2": meta.get("total_flood_area_km2", 0),
                "is_predicted": meta.get("is_predicted", False),
                "severity_multiplier": meta.get("severity_multiplier", 1.0)
            }
        
        return jsonify({
            "status": "success",
            "district": name,
            "years": historical,
            "summary": summary
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ============================================
# RAINFALL & PREDICTION APIs
# ============================================

@app.route('/api/rainfall/<district_name>')
def get_rainfall(district_name):
    """Get rainfall chart data for a district."""
    name, info = get_district_info(district_name)
    
    if not info:
        return jsonify({"status": "error", "message": "District not found"}), 404
    
    try:
        from tools.rainfall_analyzer import generate_rainfall_data, get_rainfall_chart_data
        
        df = generate_rainfall_data(name, info, years=[2023, 2024, 2025, 2026])
        chart_data = get_rainfall_chart_data(df, name)
        
        return jsonify({
            "status": "success",
            "district": name,
            "chart_data": chart_data
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/api/predictions/<district_name>')
def get_predictions(district_name):
    """Get real-time flood predictions for the next 7 days starting from TODAY."""
    name, info = get_district_info(district_name)
    
    if not info:
        return jsonify({"status": "error", "message": "District not found"}), 404
    
    try:
        from tools.rainfall_analyzer import generate_rainfall_data, analyze_rainfall_trends
        from models.lstm_predictor import FloodPredictor
        
        df = generate_rainfall_data(name, info, years=[2023, 2024, 2025, 2026])
        trends = analyze_rainfall_trends(df, name)
        
        predictor = FloodPredictor()
        predictions = predictor.predict(df, days_ahead=7)
        
        # Override dates to start from TODAY (real-time)
        today = datetime.now()
        if 'daily_predictions' in predictions:
            for i, pred in enumerate(predictions['daily_predictions']):
                real_date = today + timedelta(days=i+1)
                pred['date'] = real_date.strftime('%Y-%m-%d')
                pred['day_label'] = real_date.strftime('%a %d %b')
        
        predictions['prediction_date'] = today.isoformat()
        predictions['forecast_start'] = (today + timedelta(days=1)).strftime('%Y-%m-%d')
        predictions['forecast_end'] = (today + timedelta(days=7)).strftime('%Y-%m-%d')
        
        return jsonify({
            "status": "success",
            "district": name,
            "trends": trends,
            "predictions": predictions,
            "current_time": today.isoformat()
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ============================================
# IMPACT & MITIGATION APIs
# ============================================

@app.route('/api/impact/<district_name>')
def get_impact(district_name):
    """Get impact assessment for a district."""
    name, info = get_district_info(district_name)
    
    if not info:
        return jsonify({"status": "error", "message": "District not found"}), 404
    
    try:
        from agents.strategist import run_strategist
        
        result = run_strategist(name, info)
        
        return jsonify({
            "status": "success",
            "district": name,
            "impact": result.get("impact_report", {}),
            "buildings": result.get("buildings_geojson", {}),
            "flood_map": result.get("flood_geojson", {})
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/api/agent-status')
def get_agent_status():
    """Get current status of all CrewAI agents."""
    try:
        from agents.crew_config import crew
        return jsonify(crew.get_agent_status())
    except Exception:
        return jsonify({
            "agents": [
                {"name": "The Predictor", "role": "Hydrological Data Scientist", "status": "idle"},
                {"name": "The Mapper", "role": "SAR Analyst", "status": "idle"},
                {"name": "The Strategist", "role": "Mitigation Strategist", "status": "idle"}
            ],
            "pipeline_status": "idle"
        })


# ============================================
# REAL-TIME ALERT API
# ============================================

def _compute_realtime_risk(info):
    """
    Compute a dynamic risk score that varies with current date/month.
    During monsoon months (Jul-Sep), risk is amplified significantly.
    This makes the dashboard show realistic, time-dependent alerts.
    """
    base = info['risk_score']
    now = datetime.now()
    month = now.month
    day = now.day
    
    # Seasonal multiplier based on UP monsoon pattern
    # Peak monsoon: July-September
    seasonal_factors = {
        1: 0.10, 2: 0.08, 3: 0.12, 4: 0.15, 5: 0.25,
        6: 0.60, 7: 0.95, 8: 1.00, 9: 0.90, 10: 0.50,
        11: 0.20, 12: 0.12
    }
    seasonal = seasonal_factors.get(month, 0.3)
    
    # Add day-level variation so it's not always the same
    random.seed(f"{info.get('lat', 0)}_{now.strftime('%Y%m%d')}")
    daily_jitter = random.uniform(-0.08, 0.08)
    
    # Final dynamic risk
    dynamic = base * seasonal + daily_jitter
    dynamic = max(0.02, min(0.99, dynamic))
    
    return round(dynamic, 4)


def _get_alert_message(name, info, risk, now):
    """Generate contextual alert messages based on current conditions."""
    month = now.month
    rivers = info['rivers']
    main_river = rivers[0] if rivers else "River"
    
    if month in [7, 8, 9]:  # Peak monsoon
        if risk > 0.85:
            return f"CRITICAL: {main_river} water level rising rapidly in {name}. Immediate evacuation advisory issued for low-lying areas."
        elif risk > 0.70:
            return f"WARNING: Heavy rainfall continuing in {name}. {main_river} approaching danger mark. Stay alert."
        elif risk > 0.50:
            return f"CAUTION: Above-normal rainfall in {name} catchment. {main_river} levels being monitored."
        else:
            return f"MONITORING: Normal monsoon conditions in {name}. {main_river} within safe levels."
    elif month in [6, 10]:  # Pre/post monsoon
        if risk > 0.70:
            return f"ALERT: Unseasonal heavy rain in {name}. {main_river} tributaries showing rise."
        elif risk > 0.40:
            return f"WATCH: Pre-monsoon showers active in {name}. Drainage systems under monitoring."
        else:
            return f"NORMAL: Seasonal conditions in {name}. No flood threat at present."
    else:  # Dry season
        if risk > 0.30:
            return f"INFO: Minor waterlogging reported in {name} low-lying areas after recent rain."
        else:
            return f"ALL CLEAR: Dry season in {name}. {main_river} at minimum flow levels."


@app.route('/api/alerts')
def get_all_alerts():
    """Get real-time dynamic alerts for all monitored districts."""
    alerts = []
    now = datetime.now()
    
    for name, info in UP_FLOOD_DISTRICTS.items():
        dynamic_risk = _compute_realtime_risk(info)
        
        if dynamic_risk > 0.80:
            alert_level = "RED"
            icon = "🚨"
        elif dynamic_risk > 0.60:
            alert_level = "ORANGE"
            icon = "⚠️"
        elif dynamic_risk > 0.35:
            alert_level = "YELLOW"
            icon = "⚡"
        else:
            alert_level = "GREEN"
            icon = "✅"
        
        message = _get_alert_message(name, info, dynamic_risk, now)
        
        # Also provide water levels and rainfall (simulated real-time)
        random.seed(f"{name}_{now.strftime('%Y%m%d%H')}")
        recent_rainfall_mm = round(random.uniform(0, 80) * dynamic_risk * 2, 1)
        river_level_m = round(info['elevation_m'] * 0.08 + dynamic_risk * 4 + random.uniform(-0.5, 0.5), 2)
        danger_level_m = round(info['elevation_m'] * 0.08 + 3.5, 2)
        
        alerts.append({
            "district": name,
            "level": alert_level,
            "icon": icon,
            "risk_score": dynamic_risk,
            "base_risk": info['risk_score'],
            "rivers": info['rivers'],
            "message": message,
            "recent_rainfall_mm": recent_rainfall_mm,
            "river_level_m": river_level_m,
            "danger_level_m": danger_level_m,
            "timestamp": now.strftime('%H:%M IST'),
            "last_updated": now.strftime('%d %b %Y, %H:%M IST')
        })
    
    # Sort by dynamic risk score descending
    alerts.sort(key=lambda x: x['risk_score'], reverse=True)
    
    return jsonify({
        "status": "success",
        "alerts": alerts,
        "timestamp": now.isoformat(),
        "season": _get_season_label(now.month),
        "total_red": sum(1 for a in alerts if a['level'] == 'RED'),
        "total_orange": sum(1 for a in alerts if a['level'] == 'ORANGE')
    })


def _get_season_label(month):
    if month in [7, 8, 9]:
        return "Peak Monsoon"
    elif month == 6:
        return "Monsoon Onset"
    elif month == 10:
        return "Post-Monsoon"
    elif month in [11, 12, 1, 2]:
        return "Winter / Dry"
    else:
        return "Pre-Monsoon"


if __name__ == '__main__':
    app.run(debug=True, port=5000)
