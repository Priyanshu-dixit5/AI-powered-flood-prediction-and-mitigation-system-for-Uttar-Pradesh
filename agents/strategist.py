"""
HYDRO-SENTINEL: The Strategist Agent
=======================================
CrewAI Agent that performs spatial impact analysis, calculates affected
infrastructure, and suggests mitigation measures including evacuation
routes and drainage redirection strategies.

Role: Senior Disaster Mitigation & GIS Strategist
Goal: Assess flood impact and develop actionable mitigation strategies
Backstory: A disaster management expert who has coordinated flood relief
           operations across India's most flood-prone states.
"""

import json
import logging
import numpy as np
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

# Agent Configuration for CrewAI
STRATEGIST_CONFIG = {
    "role": "Senior Disaster Mitigation & GIS Strategist",
    "goal": (
        "Perform comprehensive spatial impact analysis by overlaying flood "
        "extent maps with building footprints and infrastructure data. "
        "Calculate the number of affected buildings, estimate displaced "
        "population, identify critical infrastructure at risk (hospitals, "
        "schools, power stations), and develop actionable mitigation strategies "
        "including evacuation routes, emergency shelter locations, drainage "
        "redirection plans, and long-term flood resilience recommendations."
    ),
    "backstory": (
        "You are Commander Shield, a senior disaster management strategist "
        "who has led flood relief operations across UP, Bihar, and Assam. "
        "You understand the ground reality of flood response — from deploying "
        "NDRF teams and setting up relief camps to coordinating with district "
        "magistrates and dam authorities. Your spatial analysis combines GIS "
        "overlay techniques with practical field experience. You know that "
        "in UP's Terai region, flat terrain means water spreads quickly but "
        "drains slowly, requiring long-term waterlogging strategies. You "
        "factor in Nepal dam releases, embankment breach risks, and the "
        "vulnerability of riverside settlements. Your mitigation plans are "
        "actionable, prioritized by urgency, and include cost estimates "
        "for resource deployment."
    ),
    "verbose": True,
    "allow_delegation": False
}


def run_strategist(district_name, district_info, flood_geojson=None, 
                   prediction_report=None):
    """
    Execute the Strategist agent's impact analysis pipeline.
    
    Pipeline:
    1. Load or generate building data for the district
    2. Perform spatial impact assessment
    3. Generate mitigation strategies
    4. Create evacuation route recommendations
    5. Produce alert messages
    6. Compile comprehensive mitigation report
    
    Parameters:
        district_name: Name of the district
        district_info: District metadata from config
        flood_geojson: Optional flood extent GeoJSON from Mapper
        prediction_report: Optional prediction report from Predictor
    
    Returns:
        dict: Complete mitigation report
    """
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from tools.impact_assessor import (
        generate_buildings_data, assess_impact
    )
    
    logger.info(f"[STRATEGIST] Starting impact assessment for {district_name}")
    
    # Step 1: Generate building data
    logger.info("[STRATEGIST] Generating infrastructure data...")
    buildings = generate_buildings_data(district_name, district_info, num_buildings=500)
    
    # Step 2: Get or generate flood data
    if flood_geojson is None:
        from agents.mapper import _generate_synthetic_flood_map
        flood_geojson = _generate_synthetic_flood_map(district_name, district_info)
    
    # Step 3: Assess impact
    logger.info("[STRATEGIST] Performing spatial impact analysis...")
    impact_report = assess_impact(flood_geojson, buildings, district_name, district_info)
    
    # Step 4: Generate buildings GeoJSON for map visualization
    buildings_geojson = _buildings_to_geojson(buildings, impact_report)
    
    # Step 5: Integrate prediction data if available
    if prediction_report:
        impact_report["prediction_context"] = {
            "current_risk": prediction_report.get("predictions", {}).get("current_risk", 0),
            "trend": prediction_report.get("predictions", {}).get("trend", "Unknown"),
            "model_used": prediction_report.get("predictions", {}).get("model", "Unknown")
        }
    
    # Step 6: Compile report
    report = {
        "agent": "The Strategist",
        "district": district_name,
        "timestamp": datetime.now().isoformat(),
        "impact_report": impact_report,
        "buildings_geojson": buildings_geojson,
        "flood_geojson": flood_geojson,
        "summary": _generate_summary(district_name, impact_report)
    }
    
    logger.info(f"[STRATEGIST] Assessment complete for {district_name}")
    return report


def _buildings_to_geojson(buildings, impact_report):
    """Convert building data to GeoJSON for map visualization."""
    affected_ids = set()
    for b in impact_report.get("critical_infrastructure", []):
        affected_ids.add(b['id'])
    
    features = []
    for bldg in buildings:
        is_affected = bldg.get('damage_level') is not None
        
        feature = {
            "type": "Feature",
            "properties": {
                "id": bldg['id'],
                "type": bldg['type'],
                "zone": bldg['zone'],
                "population": bldg['population'],
                "elevation_m": bldg['elevation_m'],
                "is_affected": is_affected,
                "damage_level": bldg.get('damage_level', 'None'),
                "flood_depth_m": bldg.get('flood_depth_m', 0)
            },
            "geometry": {
                "type": "Point",
                "coordinates": [bldg['lon'], bldg['lat']]
            }
        }
        features.append(feature)
    
    return {
        "type": "FeatureCollection",
        "features": features
    }


def _generate_summary(district_name, impact):
    """Generate strategist report summary."""
    summary = impact.get("summary", {})
    damage = impact.get("damage_assessment", {})
    mitigation = impact.get("mitigation", {})
    alerts = impact.get("alerts", [])
    
    alert_text = ""
    if alerts:
        alert = alerts[0]
        alert_text = f"\nALERT LEVEL: {alert['level']}\n{alert['title']}\n"
    
    text = (
        f"IMPACT ASSESSMENT & MITIGATION REPORT - {district_name.upper()}\n"
        f"{'='*60}\n\n"
        f"{alert_text}\n"
        f"IMPACT SUMMARY:\n"
        f"  Buildings Affected: {summary.get('affected_buildings', 0)} / "
        f"{summary.get('total_buildings', 0)} ({summary.get('affected_percentage', 0):.1f}%)\n"
        f"  Population at Risk: ~{summary.get('estimated_affected_population', 0):,}\n"
        f"  Critical Infrastructure: {summary.get('critical_infrastructure_affected', 0)} facilities\n"
        f"  Est. Damage: ₹{damage.get('estimated_damage_inr_crore', 0):.1f} Crore\n\n"
        f"DAMAGE BREAKDOWN:\n"
        f"  Severe: {damage.get('by_severity', {}).get('Severe', 0)} structures\n"
        f"  Moderate: {damage.get('by_severity', {}).get('Moderate', 0)} structures\n"
        f"  Minor: {damage.get('by_severity', {}).get('Minor', 0)} structures\n"
        f"  Max Flood Depth: {damage.get('max_flood_depth_m', 0):.2f}m\n\n"
        f"MITIGATION STRATEGIES: {mitigation.get('total_strategies', 0)} strategies defined\n"
        f"EVACUATION ROUTES: {len(impact.get('evacuation_routes', {}).get('routes', []))} routes identified\n"
        f"RIVERS: {', '.join(impact.get('rivers_involved', []))}\n"
        f"PRIMARY CAUSE: {impact.get('primary_cause', 'N/A')}\n"
    )
    
    return text
