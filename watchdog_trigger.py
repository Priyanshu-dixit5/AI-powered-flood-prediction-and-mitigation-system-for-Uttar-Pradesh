"""
HYDRO-SENTINEL: Automated Watchdog & Scheduler
================================================
Monitors data directories and weather thresholds to automatically
trigger the CrewAI analysis pipeline without manual intervention.

Monitoring Triggers:
1. New SAR file dropped in data/sentinel1/ directory
2. Rainfall threshold exceeded (>100mm 72-hour cumulative)
3. Soil moisture beyond saturation (>85%)
4. Scheduled periodic checks (configurable interval)
"""

import os
import sys
import json
import time
import logging
import schedule
from pathlib import Path
from datetime import datetime, timedelta
from threading import Thread

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))

logger = logging.getLogger(__name__)


class HydroSentinelWatchdog:
    """
    Automated monitoring system that triggers flood analysis
    when configurable thresholds are exceeded.
    """
    
    def __init__(self):
        from config import (
            SENTINEL_DIR, ERA5_DIR, 
            RAINFALL_THRESHOLD_MM, SOIL_MOISTURE_THRESHOLD,
            UP_FLOOD_DISTRICTS
        )
        
        self.sentinel_dir = SENTINEL_DIR
        self.era5_dir = ERA5_DIR
        self.rainfall_threshold = RAINFALL_THRESHOLD_MM
        self.soil_moisture_threshold = SOIL_MOISTURE_THRESHOLD
        self.districts = UP_FLOOD_DISTRICTS
        self.processed_files = set()
        self.is_running = False
        self.trigger_log = []
    
    def start(self, interval_minutes=30):
        """Start the watchdog monitoring loop."""
        self.is_running = True
        
        logger.info(f"Watchdog started. Checking every {interval_minutes} minutes.")
        logger.info(f"Rainfall threshold: {self.rainfall_threshold}mm")
        logger.info(f"Soil moisture threshold: {self.soil_moisture_threshold}")
        
        # Schedule periodic checks
        schedule.every(interval_minutes).minutes.do(self._check_thresholds)
        schedule.every(5).minutes.do(self._check_new_files)
        
        # Run initial check
        self._check_new_files()
        self._check_thresholds()
        
        while self.is_running:
            schedule.run_pending()
            time.sleep(10)
    
    def stop(self):
        """Stop the watchdog."""
        self.is_running = False
        logger.info("Watchdog stopped.")
    
    def _check_new_files(self):
        """Check for new SAR files in the sentinel1 directory."""
        sar_extensions = {'.tiff', '.tif', '.npy'}
        
        for f in self.sentinel_dir.iterdir():
            if f.suffix.lower() in sar_extensions and f.name not in self.processed_files:
                logger.info(f"New SAR file detected: {f.name}")
                self.processed_files.add(f.name)
                
                # Determine district from filename
                district = self._match_district(f.stem)
                if district:
                    self._trigger_analysis(district, str(f), "new_sar_file")
    
    def _check_thresholds(self):
        """Check rainfall and soil moisture thresholds."""
        import pandas as pd
        
        for csv_file in self.era5_dir.glob('*_rainfall.csv'):
            try:
                df = pd.read_csv(csv_file, parse_dates=['date'])
                
                if len(df) == 0:
                    continue
                
                district_name = df['district'].iloc[0]
                
                # Check 72-hour cumulative rainfall
                recent = df.tail(3)
                rain_72h = recent['rainfall_mm'].sum()
                
                if rain_72h > self.rainfall_threshold:
                    logger.warning(
                        f"THRESHOLD EXCEEDED: {district_name} - "
                        f"72h rainfall: {rain_72h:.1f}mm > {self.rainfall_threshold}mm"
                    )
                    self._trigger_analysis(
                        district_name, None,
                        f"rainfall_threshold_exceeded_{rain_72h:.0f}mm"
                    )
                
                # Check soil moisture
                current_sm = df['soil_moisture'].iloc[-1]
                if current_sm > self.soil_moisture_threshold:
                    logger.warning(
                        f"THRESHOLD EXCEEDED: {district_name} - "
                        f"Soil moisture: {current_sm:.2f} > {self.soil_moisture_threshold}"
                    )
                
            except Exception as e:
                logger.error(f"Error processing {csv_file}: {e}")
    
    def _match_district(self, filename):
        """Try to match a filename to a district."""
        filename_lower = filename.lower().replace('_', ' ')
        for name in self.districts:
            if name.lower() in filename_lower:
                return name
        return None
    
    def _trigger_analysis(self, district_name, tiff_path, trigger_reason):
        """Trigger the CrewAI pipeline for a district."""
        from agents.crew_config import analyze_district
        
        if district_name not in self.districts:
            logger.warning(f"Unknown district: {district_name}")
            return
        
        district_info = self.districts[district_name]
        
        logger.info(f"TRIGGERING ANALYSIS: {district_name} (reason: {trigger_reason})")
        
        self.trigger_log.append({
            "district": district_name,
            "trigger": trigger_reason,
            "timestamp": datetime.now().isoformat()
        })
        
        try:
            result = analyze_district(district_name, district_info, tiff_path)
            logger.info(f"Analysis complete for {district_name}")
        except Exception as e:
            logger.error(f"Analysis failed for {district_name}: {e}")


def start_watchdog_background():
    """Start the watchdog in a background thread."""
    watchdog = HydroSentinelWatchdog()
    thread = Thread(target=watchdog.start, daemon=True)
    thread.start()
    return watchdog, thread


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
    )
    
    watchdog = HydroSentinelWatchdog()
    try:
        watchdog.start(interval_minutes=10)
    except KeyboardInterrupt:
        watchdog.stop()
