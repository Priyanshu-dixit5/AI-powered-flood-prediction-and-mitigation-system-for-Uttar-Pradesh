"""
HYDRO-SENTINEL: CrewAI Crew Orchestration
===========================================
Defines the CrewAI Crew that orchestrates the three agents:
1. The Predictor - Rainfall analysis & flood prediction
2. The Mapper - SAR flood extent mapping
3. The Strategist - Impact assessment & mitigation

The crew follows a sequential pipeline where each agent's output
feeds into the next agent's analysis.
"""

import json
import logging
import time
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

# Import agent modules
from agents.predictor import run_predictor, PREDICTOR_CONFIG
from agents.mapper import run_mapper, MAPPER_CONFIG
from agents.strategist import run_strategist, STRATEGIST_CONFIG


class HydroSentinelCrew:
    """
    CrewAI-style crew orchestrator for the Hydro-Sentinel system.
    
    Coordinates three specialized agents in a sequential pipeline:
    Predictor → Mapper → Strategist
    
    Each agent can run independently or as part of the full pipeline.
    """
    
    def __init__(self):
        self.agents = {
            "predictor": PREDICTOR_CONFIG,
            "mapper": MAPPER_CONFIG,
            "strategist": STRATEGIST_CONFIG
        }
        self.execution_log = []
        self.results = {}
    
    def run_full_pipeline(self, district_name, district_info, tiff_path=None):
        """
        Execute the full multi-agent pipeline for a district.
        
        Sequential Flow:
        1. Predictor analyzes rainfall trends and generates forecast
        2. Mapper processes SAR data and creates flood maps
        3. Strategist assesses impact and develops mitigation plan
        
        Parameters:
            district_name: Name of the district to analyze
            district_info: District metadata from config
            tiff_path: Optional path to SAR GeoTIFF
        
        Returns:
            dict: Complete pipeline results from all three agents
        """
        start_time = time.time()
        pipeline_id = f"pipeline_{district_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        logger.info(f"{'='*60}")
        logger.info(f"HYDRO-SENTINEL PIPELINE: {district_name}")
        logger.info(f"Pipeline ID: {pipeline_id}")
        logger.info(f"{'='*60}")
        
        self._log_event("pipeline_start", district_name, 
                        f"Starting full analysis for {district_name}")
        
        # === AGENT 1: THE PREDICTOR ===
        self._log_event("agent_start", "predictor", 
                        "Analyzing rainfall trends and generating predictions")
        try:
            predictor_result = run_predictor(district_name, district_info)
            self._log_event("agent_complete", "predictor", "Prediction analysis complete")
        except Exception as e:
            logger.error(f"Predictor failed: {e}")
            predictor_result = {"error": str(e), "agent": "The Predictor"}
            self._log_event("agent_error", "predictor", str(e))
        
        # === AGENT 2: THE MAPPER ===
        self._log_event("agent_start", "mapper",
                        "Processing SAR imagery for flood extent mapping")
        try:
            mapper_result = run_mapper(district_name, district_info, tiff_path)
            self._log_event("agent_complete", "mapper", "Flood mapping complete")
        except Exception as e:
            logger.error(f"Mapper failed: {e}")
            mapper_result = {"error": str(e), "agent": "The Mapper"}
            self._log_event("agent_error", "mapper", str(e))
        
        # === AGENT 3: THE STRATEGIST ===
        # Pass flood map and predictions from previous agents
        flood_geojson = mapper_result.get("current_flood_map")
        self._log_event("agent_start", "strategist",
                        "Performing impact assessment and generating mitigation plan")
        try:
            strategist_result = run_strategist(
                district_name, district_info,
                flood_geojson=flood_geojson,
                prediction_report=predictor_result
            )
            self._log_event("agent_complete", "strategist", 
                           "Impact assessment and mitigation plan complete")
        except Exception as e:
            logger.error(f"Strategist failed: {e}")
            strategist_result = {"error": str(e), "agent": "The Strategist"}
            self._log_event("agent_error", "strategist", str(e))
        
        elapsed = time.time() - start_time
        
        # Compile final results
        self.results = {
            "pipeline_id": pipeline_id,
            "district": district_name,
            "timestamp": datetime.now().isoformat(),
            "execution_time_seconds": round(elapsed, 2),
            "predictor": predictor_result,
            "mapper": mapper_result,
            "strategist": strategist_result,
            "execution_log": self.execution_log,
            "status": "complete"
        }
        
        self._log_event("pipeline_complete", district_name,
                        f"Pipeline complete in {elapsed:.2f}s")
        
        logger.info(f"Pipeline complete in {elapsed:.2f} seconds")
        
        # Save results to disk
        self._save_results(district_name)
        
        return self.results
    
    def get_agent_status(self):
        """Get current status of all agents."""
        return {
            "agents": [
                {
                    "name": "The Predictor",
                    "role": PREDICTOR_CONFIG["role"],
                    "status": self._get_latest_status("predictor"),
                    "icon": "🌧️"
                },
                {
                    "name": "The Mapper",
                    "role": MAPPER_CONFIG["role"],
                    "status": self._get_latest_status("mapper"),
                    "icon": "🗺️"
                },
                {
                    "name": "The Strategist",
                    "role": STRATEGIST_CONFIG["role"],
                    "status": self._get_latest_status("strategist"),
                    "icon": "🛡️"
                }
            ],
            "pipeline_status": self._get_latest_status("pipeline"),
            "last_execution": self.execution_log[-1] if self.execution_log else None
        }
    
    def _get_latest_status(self, agent_name):
        """Get latest status for an agent from execution log."""
        for entry in reversed(self.execution_log):
            if entry.get("agent") == agent_name:
                return entry.get("event", "idle")
        return "idle"
    
    def _log_event(self, event, agent, message):
        """Log an execution event."""
        entry = {
            "event": event,
            "agent": agent,
            "message": message,
            "timestamp": datetime.now().isoformat()
        }
        self.execution_log.append(entry)
        logger.info(f"[{agent.upper()}] {event}: {message}")
    
    def _save_results(self, district_name):
        """Save pipeline results to disk."""
        output_dir = Path("output/reports")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"{district_name.lower().replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.json"
        output_path = output_dir / filename
        
        # Prepare serializable results 
        serializable = json.loads(json.dumps(self.results, default=str))
        
        with open(output_path, 'w') as f:
            json.dump(serializable, f, indent=2, default=str)
        
        logger.info(f"Results saved to {output_path}")


# Global crew instance
crew = HydroSentinelCrew()


def analyze_district(district_name, district_info, tiff_path=None):
    """
    Convenience function to run the full pipeline for a district.
    
    This is the main entry point called by the Flask API.
    """
    global crew
    crew = HydroSentinelCrew()  # Fresh instance
    return crew.run_full_pipeline(district_name, district_info, tiff_path)
