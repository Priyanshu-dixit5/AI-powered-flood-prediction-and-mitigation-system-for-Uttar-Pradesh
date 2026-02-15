"""
HYDRO-SENTINEL: Main Entry Point
==================================
Starts the Flood Prediction & Mitigation System.

Usage:
    python run.py              # Start Flask server
    python run.py --watchdog   # Start with background watchdog
    python run.py --generate   # Generate demo data only
"""

import sys
import logging
import argparse
from pathlib import Path

# Setup logging - use UTF-8 for file handler and safe ASCII for console
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
file_handler = logging.FileHandler('hydro_sentinel.log', encoding='utf-8')
file_handler.setLevel(logging.INFO)

formatter = logging.Formatter('%(asctime)s [%(name)s] %(levelname)s: %(message)s')
console_handler.setFormatter(formatter)
file_handler.setFormatter(formatter)

logging.basicConfig(
    level=logging.INFO,
    handlers=[console_handler, file_handler]
)
logger = logging.getLogger('HydroSentinel')

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


def generate_demo_data():
    """Generate all demo data for the system."""
    logger.info("=" * 60)
    logger.info("GENERATING DEMO DATA")
    logger.info("=" * 60)
    
    from demo.generate_demo_data import generate_all
    generate_all()
    
    logger.info("Demo data generation complete!")


def start_server(watchdog=False, port=5000):
    """Start the Flask server and optionally the watchdog."""
    from config import FLASK_PORT, FLASK_DEBUG
    
    port = port or FLASK_PORT
    
    logger.info("=" * 60)
    logger.info("  HYDRO-SENTINEL v1.0")
    logger.info("  Flood Prediction & Mitigation System")
    logger.info("  Monitoring 15 Districts in Uttar Pradesh")
    logger.info("=" * 60)
    
    # Generate demo data if not present
    from config import VECTOR_DIR
    if not (VECTOR_DIR / 'up_districts.geojson').exists():
        logger.info("First run detected. Generating demo data...")
        generate_demo_data()
    
    # Start watchdog in background if requested
    if watchdog:
        logger.info("Starting background watchdog...")
        from watchdog_trigger import start_watchdog_background
        watchdog_instance, watchdog_thread = start_watchdog_background()
        logger.info("Watchdog started in background thread")
    
    # Start Flask
    logger.info(f"Starting Flask server on http://localhost:{port}")
    logger.info("Open your browser and navigate to the URL above")
    logger.info("-" * 60)
    
    from app.routes import app
    app.run(
        host='0.0.0.0',
        port=port,
        debug=FLASK_DEBUG,
        use_reloader=False  # Disable reloader when watchdog is running
    )


def main():
    parser = argparse.ArgumentParser(
        description='Hydro-Sentinel: Flood Prediction & Mitigation System'
    )
    parser.add_argument(
        '--watchdog', action='store_true',
        help='Start with background watchdog monitoring'
    )
    parser.add_argument(
        '--generate', action='store_true',
        help='Generate demo data only (no server)'
    )
    parser.add_argument(
        '--port', type=int, default=5000,
        help='Flask server port (default: 5000)'
    )
    
    args = parser.parse_args()
    
    if args.generate:
        generate_demo_data()
    else:
        start_server(watchdog=args.watchdog, port=args.port)


if __name__ == '__main__':
    main()
