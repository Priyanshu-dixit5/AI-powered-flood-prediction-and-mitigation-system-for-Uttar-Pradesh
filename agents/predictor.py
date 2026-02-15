"""
HYDRO-SENTINEL: The Predictor Agent
=====================================
CrewAI Agent that analyzes rainfall trends and predicts flood risk
using time-series models (XGBoost/LSTM).

Role: Senior Hydrological Data Scientist
Goal: Analyze rainfall trends and predict flood events 72 hours in advance
Backstory: A veteran hydrologist with 15 years of experience monitoring
           the Ganga basin river systems, specializing in monsoon dynamics
           and flood early warning systems for UP and Bihar.
"""

import json
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

# Agent Configuration for CrewAI
PREDICTOR_CONFIG = {
    "role": "Senior Hydrological Data Scientist",
    "goal": (
        "Analyze historical and real-time rainfall data from ERA5-Land, "
        "monitor soil moisture saturation levels, and predict flood events "
        "for Uttar Pradesh districts with at least 72-hour lead time. "
        "Output a flood probability score (0-1) and risk classification "
        "for each monitored district."
    ),
    "backstory": (
        "You are Dr. Hydro, a veteran hydrologist with 15 years of experience "
        "monitoring the Ganga basin river systems. You specialize in monsoon "
        "dynamics and have developed early warning systems that have saved "
        "thousands of lives in Uttar Pradesh and Bihar. You understand the "
        "complex interplay between Himalayan snowmelt, monsoon rainfall patterns, "
        "Nepal dam releases, and downstream flooding in the Terai and Eastern UP "
        "plains. Your models account for antecedent soil moisture (ASM), cumulative "
        "rainfall indices (CRI), and river discharge patterns from the Ghaghra, "
        "Rapti, Sharda, and Gandak rivers. You follow IMD and CWC classification "
        "standards for rainfall intensity and flood warning levels."
    ),
    "verbose": True,
    "allow_delegation": True
}


def run_predictor(district_name, district_info, rainfall_data=None):
    """
    Execute the Predictor agent's analysis pipeline.
    
    Pipeline:
    1. Load/generate rainfall data for the district
    2. Analyze historical trends
    3. Train prediction model (if not already trained)
    4. Generate 7-day flood risk forecast
    5. Produce structured prediction report
    
    Parameters:
        district_name: Name of the district to analyze
        district_info: District metadata from config
        rainfall_data: Optional pre-loaded DataFrame
    
    Returns:
        dict: Complete prediction report
    """
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    from tools.rainfall_analyzer import (
        generate_rainfall_data, analyze_rainfall_trends, get_rainfall_chart_data
    )
    from models.lstm_predictor import FloodPredictor
    
    logger.info(f"[PREDICTOR] Starting analysis for {district_name}")
    
    # Step 1: Load or generate rainfall data
    if rainfall_data is None:
        logger.info("[PREDICTOR] Generating rainfall time-series...")
        rainfall_data = generate_rainfall_data(
            district_name, district_info, 
            years=[2023, 2024, 2025, 2026]
        )
    
    # Step 2: Analyze trends
    logger.info("[PREDICTOR] Analyzing rainfall trends...")
    trend_analysis = analyze_rainfall_trends(rainfall_data, district_name)
    
    # Step 3: Train model
    logger.info("[PREDICTOR] Training prediction model...")
    predictor = FloodPredictor()
    
    # Use data up to 2025 for training, 2026 for prediction
    train_data = rainfall_data[rainfall_data['date'].dt.year < 2026].copy()
    
    if len(train_data) > 100:
        training_result = predictor.train(train_data)
    else:
        training_result = {"status": "insufficient_data"}
    
    # Step 4: Generate predictions
    logger.info("[PREDICTOR] Generating flood risk forecast...")
    predictions = predictor.predict(rainfall_data, days_ahead=7)
    
    # Step 5: Get chart data for visualization
    chart_data = get_rainfall_chart_data(rainfall_data, district_name)
    
    # Step 6: Compile report
    report = {
        "agent": "The Predictor",
        "district": district_name,
        "timestamp": datetime.now().isoformat(),
        "trend_analysis": trend_analysis,
        "model_training": training_result,
        "predictions": predictions,
        "chart_data": chart_data,
        "summary": _generate_summary(district_name, district_info, 
                                      trend_analysis, predictions)
    }
    
    logger.info(f"[PREDICTOR] Analysis complete for {district_name}")
    return report


def _generate_summary(district_name, district_info, trends, predictions):
    """Generate human-readable prediction summary."""
    risk_assessment = trends.get("risk_assessment", {})
    current_risk = predictions.get("current_risk", 0)
    trend = predictions.get("trend", "Stable")
    
    # Count monsoon analysis
    monsoon_years = trends.get("monsoon_analysis", {})
    worst_year = max(monsoon_years.items(), 
                     key=lambda x: x[1].get("total_mm", 0),
                     default=("N/A", {})
    ) if monsoon_years else ("N/A", {})
    
    summary = (
        f"FLOOD RISK PREDICTION REPORT - {district_name.upper()}\n"
        f"{'='*50}\n\n"
        f"District: {district_name}\n"
        f"Rivers Monitored: {', '.join(district_info.get('rivers', []))}\n"
        f"Base Risk Score: {district_info.get('risk_score', 0):.2f}\n\n"
        f"CURRENT STATUS:\n"
        f"  Risk Level: {risk_assessment.get('risk_level', 'Unknown')}\n"
        f"  Risk Score: {current_risk:.4f}\n"
        f"  Trend: {trend}\n\n"
        f"HISTORICAL ANALYSIS:\n"
        f"  Extreme Rainfall Events: {len(trends.get('extreme_events', []))}\n"
        f"  Worst Monsoon Year: {worst_year[0]} "
        f"({worst_year[1].get('total_mm', 0):.0f}mm total)\n\n"
        f"RECOMMENDATION:\n"
        f"  {risk_assessment.get('recommendation', 'Continue monitoring')}\n"
    )
    
    return summary
