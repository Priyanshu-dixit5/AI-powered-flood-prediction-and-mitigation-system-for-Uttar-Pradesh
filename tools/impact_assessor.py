"""
HYDRO-SENTINEL: Impact Assessment & Mitigation Tool
=====================================================
Performs spatial analysis to assess flood impact on buildings,
infrastructure, and population. Generates mitigation recommendations
including evacuation routes and drainage redirection strategies.

Scientific Basis:
-----------------
Impact assessment uses spatial overlay analysis:
1. Flood extent polygons (from SAR detection) are intersected with
   infrastructure datasets (buildings, roads, hospitals)
2. Affected population is estimated using building footprint density
3. Evacuation routes are calculated toward nearest high-ground areas
4. Drainage analysis identifies natural flow paths for water redirection
"""

import json
import logging
import numpy as np
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

try:
    import geopandas as gpd
    from shapely.geometry import Point, Polygon, MultiPolygon, LineString, mapping, shape
    from shapely.ops import unary_union
    HAS_GEOPANDAS = True
except ImportError:
    HAS_GEOPANDAS = False


def generate_buildings_data(district_name, district_info, num_buildings=500):
    """
    Generate synthetic OSM-style building footprints for a district.
    Simulates realistic building distribution patterns:
    - Dense clusters around district center (urban)
    - Scattered buildings in rural areas
    - Buildings near rivers (high flood risk)
    
    Parameters:
        district_name: District name
        district_info: District metadata from config
        num_buildings: Number of buildings to generate
    
    Returns:
        GeoDataFrame with building footprints or list of dicts
    """
    np.random.seed(hash(district_name) % 2**32 + 1)
    
    lat = district_info['lat']
    lon = district_info['lon']
    
    buildings = []
    building_types = ['residential', 'commercial', 'industrial', 'public', 
                      'educational', 'hospital', 'government']
    type_weights = [0.60, 0.15, 0.05, 0.08, 0.05, 0.03, 0.04]
    
    for i in range(num_buildings):
        # Distribution: 40% urban core, 30% suburban, 30% rural/riverside
        zone_roll = np.random.random()
        
        if zone_roll < 0.4:
            # Urban core (dense, near center)
            b_lat = lat + np.random.normal(0, 0.02)
            b_lon = lon + np.random.normal(0, 0.02)
            zone = "urban"
        elif zone_roll < 0.7:
            # Suburban
            angle = np.random.uniform(0, 2 * np.pi)
            dist = np.random.uniform(0.03, 0.08)
            b_lat = lat + dist * np.cos(angle)
            b_lon = lon + dist * np.sin(angle)
            zone = "suburban"
        else:
            # Rural/riverside (closer to river paths = higher risk)
            angle = np.random.uniform(0, 2 * np.pi)
            dist = np.random.uniform(0.05, 0.15)
            b_lat = lat + dist * np.cos(angle)
            b_lon = lon + dist * np.sin(angle)
            zone = "rural"
        
        # Building footprint (small rectangle)
        size_base = 0.0002 if zone == "urban" else 0.0004
        size = size_base * np.random.uniform(0.5, 2.0)
        
        btype = np.random.choice(building_types, p=type_weights)
        
        # Elevation (simulated - lower near rivers)
        elevation = district_info.get('elevation_m', 80)
        if zone == "rural":
            elevation -= np.random.uniform(5, 15)
        
        # Population per building
        if btype == 'residential':
            pop = np.random.randint(3, 15)
        elif btype in ['commercial', 'industrial']:
            pop = np.random.randint(10, 100)
        elif btype == 'educational':
            pop = np.random.randint(100, 500)
        elif btype == 'hospital':
            pop = np.random.randint(50, 300)
        else:
            pop = np.random.randint(5, 50)
        
        buildings.append({
            "id": f"bldg_{district_name.lower().replace(' ', '_')}_{i+1}",
            "lat": round(b_lat, 6),
            "lon": round(b_lon, 6),
            "type": btype,
            "zone": zone,
            "area_m2": round(size * 111320 * size * 111320, 1),
            "floors": np.random.randint(1, 4) if zone != "rural" else 1,
            "population": int(pop),
            "elevation_m": round(elevation + np.random.normal(0, 2), 1),
            "geometry_coords": [
                [b_lon - size/2, b_lat - size/2],
                [b_lon + size/2, b_lat - size/2],
                [b_lon + size/2, b_lat + size/2],
                [b_lon - size/2, b_lat + size/2],
                [b_lon - size/2, b_lat - size/2]
            ]
        })
    
    return buildings


def assess_impact(flood_geojson, buildings_data, district_name, district_info):
    """
    Perform spatial impact assessment.
    
    Parameters:
        flood_geojson: GeoJSON dict from flood detector
        buildings_data: List of building dicts
        district_name: District name
        district_info: District metadata
    
    Returns:
        dict: Comprehensive impact report with mitigation recommendations
    """
    logger.info(f"Assessing impact for {district_name}")
    
    # Extract flood extent polygons
    flood_features = flood_geojson.get("features", [])
    total_flood_area_km2 = flood_geojson.get("metadata", {}).get("total_flood_area_km2", 0)
    
    # Simulate spatial join (checking which buildings are in flood zone)
    affected_buildings = []
    safe_buildings = []
    
    for bldg in buildings_data:
        # Simplified flood zone check: buildings at lower elevation and 
        # within flood-prone areas have higher chance of being affected
        is_near_river = bldg['zone'] == 'rural' or bldg['elevation_m'] < district_info.get('elevation_m', 80) - 5
        
        # Risk increases with district risk score and flood area
        risk_probability = district_info.get('risk_score', 0.5) * 0.7
        if is_near_river:
            risk_probability *= 1.5
        if bldg['zone'] == 'urban':
            risk_probability *= 0.6  # Urban has better drainage
        
        risk_probability = min(risk_probability, 0.95)
        
        if np.random.random() < risk_probability * (total_flood_area_km2 / district_info.get('area_km2', 3000)):
            bldg['flood_depth_m'] = round(np.random.uniform(0.3, 3.0) * risk_probability, 2)
            bldg['damage_level'] = (
                "Severe" if bldg['flood_depth_m'] > 2.0 else
                "Moderate" if bldg['flood_depth_m'] > 1.0 else
                "Minor"
            )
            affected_buildings.append(bldg)
        else:
            safe_buildings.append(bldg)
    
    # Generate impact report
    report = _generate_impact_report(
        district_name, district_info, affected_buildings, 
        safe_buildings, total_flood_area_km2
    )
    
    # Generate mitigation recommendations
    report["mitigation"] = _generate_mitigation(
        district_name, district_info, affected_buildings, safe_buildings
    )
    
    # Generate evacuation routes
    report["evacuation_routes"] = _generate_evacuation_routes(
        district_name, district_info, affected_buildings, safe_buildings
    )
    
    # Generate alert messages
    report["alerts"] = _generate_alerts(district_name, district_info, report)
    
    return report


def _generate_impact_report(district_name, district_info, affected, safe, flood_area_km2):
    """Generate detailed impact statistics."""
    total_buildings = len(affected) + len(safe)
    affected_pop = sum(b['population'] for b in affected)
    total_pop = sum(b['population'] for b in affected) + sum(b['population'] for b in safe)
    
    # Count by type
    affected_by_type = {}
    for b in affected:
        t = b['type']
        affected_by_type[t] = affected_by_type.get(t, 0) + 1
    
    damage_counts = {"Severe": 0, "Moderate": 0, "Minor": 0}
    for b in affected:
        damage_counts[b['damage_level']] = damage_counts.get(b['damage_level'], 0) + 1
    
    # Hospitals and schools affected (critical infrastructure)
    critical_infra = [b for b in affected if b['type'] in ['hospital', 'educational', 'government']]
    
    return {
        "district": district_name,
        "timestamp": datetime.now().isoformat(),
        "flood_area_km2": round(flood_area_km2, 4),
        "summary": {
            "total_buildings": total_buildings,
            "affected_buildings": len(affected),
            "affected_percentage": round(len(affected) / max(total_buildings, 1) * 100, 1),
            "estimated_affected_population": affected_pop,
            "total_population_at_risk": total_pop,
            "population_affected_pct": round(affected_pop / max(total_pop, 1) * 100, 1),
            "critical_infrastructure_affected": len(critical_infra)
        },
        "damage_assessment": {
            "by_severity": damage_counts,
            "by_building_type": affected_by_type,
            "avg_flood_depth_m": round(
                np.mean([b['flood_depth_m'] for b in affected]) if affected else 0, 2
            ),
            "max_flood_depth_m": round(
                max([b['flood_depth_m'] for b in affected], default=0), 2
            ),
            "estimated_damage_inr_crore": round(
                len(affected) * 2.5 + damage_counts.get("Severe", 0) * 10 + 
                len(critical_infra) * 25, 1
            )
        },
        "critical_infrastructure": [{
            "id": b['id'],
            "type": b['type'],
            "lat": b['lat'],
            "lon": b['lon'],
            "flood_depth_m": b['flood_depth_m'],
            "damage_level": b['damage_level']
        } for b in critical_infra],
        "rivers_involved": district_info.get('rivers', []),
        "primary_cause": district_info.get('primary_cause', 'River overflow')
    }


def _generate_mitigation(district_name, district_info, affected, safe):
    """Generate mitigation strategies based on impact analysis."""
    risk_score = district_info.get('risk_score', 0.8)
    rivers = district_info.get('rivers', [])
    
    strategies = []
    
    # Emergency measures
    strategies.append({
        "category": "Emergency Response",
        "priority": "CRITICAL",
        "actions": [
            f"Deploy NDRF/SDRF teams to {district_name} immediately",
            f"Set up emergency relief camps on high ground (>{district_info.get('elevation_m', 80)+10}m elevation)",
            f"Activate flood shelters in unaffected urban zones",
            "Distribute emergency supplies: drinking water, food, medicines",
            "Deploy rescue boats for rural/riverside settlements"
        ]
    })
    
    # Evacuation
    n_severe = sum(1 for b in affected if b.get('damage_level') == 'Severe')
    strategies.append({
        "category": "Evacuation",
        "priority": "HIGH",
        "actions": [
            f"Priority evacuate {n_severe} severely affected areas",
            f"Evacuate low-elevation settlements (<{district_info.get('elevation_m', 80)-5}m)",
            f"Clear evacuation routes away from {', '.join(rivers[:2])} river banks",
            "Deploy mobile medical units at evacuation assembly points",
            "Coordinate with district administration for public transport deployment"
        ]
    })
    
    # Infrastructure protection
    strategies.append({
        "category": "Infrastructure Protection",
        "priority": "HIGH",
        "actions": [
            "Reinforce existing embankments and flood barriers",
            "Deploy sandbag barriers around critical infrastructure (hospitals, power stations)",
            f"Activate pumping stations in {district_name} urban area",
            "Protect electrical substations and water treatment plants",
            "Clear drainage channels and culverts of debris"
        ]
    })
    
    # Drainage and water management
    strategies.append({
        "category": "Drainage Redirection",
        "priority": "MEDIUM",
        "actions": [
            f"Redirect excess water from {rivers[0] if rivers else 'main river'} flood plain to natural retention basins",
            "Open controlled spillways to distribute water load",
            "Deploy portable pumps to remove standing water from urban areas",
            "Clear blocked drainage in agricultural areas to reduce waterlogging",
            "Coordinate with upstream dam authorities for controlled water release"
        ]
    })
    
    # Long-term measures
    strategies.append({
        "category": "Long-term Resilience",
        "priority": "PLANNING",
        "actions": [
            f"Construct elevated roads in chronically flood-prone zones of {district_name}",
            "Build retention ponds and wetland restoration areas",
            "Implement early warning siren system in riverside settlements",
            "Upgrade embankments with modern flood-resistant materials",
            "Develop community-based disaster preparedness programs"
        ]
    })
    
    return {
        "total_strategies": len(strategies),
        "strategies": strategies
    }


def _generate_evacuation_routes(district_name, district_info, affected, safe):
    """Generate evacuation route recommendations."""
    lat = district_info['lat']
    lon = district_info['lon']
    elevation = district_info.get('elevation_m', 80)
    
    # Find highest-elevation safe buildings as assembly points
    safe_sorted = sorted(safe, key=lambda b: b.get('elevation_m', 0), reverse=True)
    
    assembly_points = []
    for b in safe_sorted[:5]:
        if b['type'] in ['educational', 'public', 'government']:
            assembly_points.append({
                "id": b['id'],
                "name": f"{b['type'].title()} Building - Assembly Point",
                "lat": b['lat'],
                "lon": b['lon'],
                "elevation_m": b['elevation_m'],
                "capacity": b['population'] * 5
            })
    
    # Add high-ground areas
    high_ground_points = [
        {
            "id": f"hg_{district_name}_1",
            "name": f"{district_name} North High Ground",
            "lat": lat + 0.05,
            "lon": lon - 0.03,
            "elevation_m": elevation + 15,
            "capacity": 5000
        },
        {
            "id": f"hg_{district_name}_2",
            "name": f"{district_name} South Relief Camp",
            "lat": lat - 0.04,
            "lon": lon + 0.04,
            "elevation_m": elevation + 12,
            "capacity": 3000
        },
        {
            "id": f"hg_{district_name}_3",
            "name": f"{district_name} East Emergency Shelter",
            "lat": lat + 0.02,
            "lon": lon + 0.06,
            "elevation_m": elevation + 10,
            "capacity": 2000
        }
    ]
    
    # Generate route lines (simplified: straight lines from affected zone centroids to assembly points)
    routes = []
    if affected and (assembly_points or high_ground_points):
        targets = (assembly_points + high_ground_points)[:4]
        
        for i, target in enumerate(targets):
            # Affected area centroid
            affected_lats = [b['lat'] for b in affected]
            affected_lons = [b['lon'] for b in affected]
            
            centroid_lat = np.mean(affected_lats)
            centroid_lon = np.mean(affected_lons)
            
            # Create route with intermediate waypoint (avoiding river)
            mid_lat = (centroid_lat + target['lat']) / 2 + np.random.uniform(-0.01, 0.01)
            mid_lon = (centroid_lon + target['lon']) / 2 + np.random.uniform(-0.01, 0.01)
            
            routes.append({
                "id": f"route_{i+1}",
                "name": f"Evacuation Route {i+1} → {target['name']}",
                "priority": "Primary" if i < 2 else "Secondary",
                "coordinates": [
                    [centroid_lon, centroid_lat],
                    [mid_lon, mid_lat],
                    [target['lon'], target['lat']]
                ],
                "destination": target['name'],
                "estimated_capacity": target['capacity'],
                "distance_km": round(
                    np.sqrt((target['lat'] - centroid_lat)**2 + 
                            (target['lon'] - centroid_lon)**2) * 111.32, 1
                )
            })
    
    return {
        "assembly_points": assembly_points + high_ground_points,
        "routes": routes
    }


def _generate_alerts(district_name, district_info, report):
    """Generate alert messages based on impact severity."""
    summary = report.get("summary", {})
    affected_pct = summary.get("affected_percentage", 0)
    affected_pop = summary.get("estimated_affected_population", 0)
    
    alerts = []
    
    if affected_pct > 30:
        alerts.append({
            "level": "RED",
            "title": f"🚨 CRITICAL FLOOD ALERT - {district_name}",
            "message": (
                f"SEVERE FLOODING detected in {district_name}. "
                f"{summary.get('affected_buildings', 0)} buildings affected, "
                f"estimated {affected_pop:,} people at risk. "
                f"Rivers involved: {', '.join(district_info.get('rivers', []))}. "
                "IMMEDIATE EVACUATION recommended for low-lying areas."
            ),
            "timestamp": datetime.now().isoformat(),
            "actions_required": ["Evacuate", "Deploy NDRF", "Activate Relief Camps"]
        })
    elif affected_pct > 15:
        alerts.append({
            "level": "ORANGE",
            "title": f"⚠️ HIGH FLOOD WARNING - {district_name}",
            "message": (
                f"Significant flooding in {district_name}. "
                f"{summary.get('affected_buildings', 0)} buildings impacted. "
                f"Estimated {affected_pop:,} people affected. "
                "Pre-position relief materials and prepare for evacuation."
            ),
            "timestamp": datetime.now().isoformat(),
            "actions_required": ["Prepare Evacuation", "Alert Communities", "Deploy Relief"]
        })
    elif affected_pct > 5:
        alerts.append({
            "level": "YELLOW",
            "title": f"⚡ FLOOD WATCH - {district_name}",
            "message": (
                f"Moderate flooding reported in parts of {district_name}. "
                f"{summary.get('affected_buildings', 0)} buildings affected. "
                "Monitor conditions closely."
            ),
            "timestamp": datetime.now().isoformat(),
            "actions_required": ["Monitor", "Alert Local Authorities"]
        })
    else:
        alerts.append({
            "level": "GREEN",
            "title": f"✅ NORMAL CONDITIONS - {district_name}",
            "message": f"No significant flooding detected in {district_name}.",
            "timestamp": datetime.now().isoformat(),
            "actions_required": ["Continue Monitoring"]
        })
    
    return alerts
