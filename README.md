# 🌊 HYDRO-SENTINEL: Flood Prediction & Mitigation System

> AI-powered flood prediction and mitigation system for **Uttar Pradesh, India** using Sentinel-1 SAR imagery, ERA5 climate data, and multi-agent AI orchestration.

---

## 📋 What This Project Does

Hydro-Sentinel monitors **15 flood-prone districts** in Uttar Pradesh and provides:

1. **Real-time Flood Risk Assessment** — Seasonal-adjusted risk scores that reflect actual current conditions (e.g., LOW risk in Feb dry season, HIGH during Jul-Sep monsoon)
2. **7-Day Flood Forecast** — Predicts flood probability for the next 7 days from the current date using XGBoost ML model with rule-based fallback
3. **Interactive Map Dashboard** — Leaflet.js map showing district boundaries, flood zones, buildings, and evacuation routes
4. **Multi-Agent AI Pipeline** — Three CrewAI agents work sequentially:
   - **The Predictor** — Analyzes rainfall trends, soil moisture, and river levels
   - **The Mapper** — Processes SAR satellite imagery for flood extent mapping using Otsu thresholding
   - **The Strategist** — Assesses impact on buildings/population and recommends mitigation strategies
5. **Historical Flood Data** — Year-wise flood data (2023-2026) with year tab switching
6. **Dynamic Alerts** — Contextual alerts that change based on current season, rainfall, and river levels

---

## 🗂️ Project Structure

```
Flood Prediction/
├── run.py                     # Main entry point
├── config.py                  # Configuration, district data, thresholds
├── .env                       # Copernicus/CDS credentials (create manually)
│
├── app/                       # Flask web application
│   ├── routes.py              # REST API (12 endpoints)
│   ├── templates/index.html   # Dashboard HTML
│   └── static/
│       ├── css/style.css      # Premium dark theme with glassmorphism
│       └── js/dashboard.js    # Interactive map, charts, year tabs
│
├── agents/                    # CrewAI multi-agent system
│   ├── crew_config.py         # Pipeline: Predictor → Mapper → Strategist
│   ├── predictor.py           # Hydrological analysis agent
│   ├── mapper.py              # SAR flood detection agent
│   └── strategist.py          # Impact assessment & mitigation agent
│
├── models/
│   └── lstm_predictor.py      # XGBoost flood prediction with seasonal factors
│
├── tools/                     # Processing tools
│   ├── flood_detector.py      # Otsu thresholding on SAR data
│   ├── rainfall_analyzer.py   # Rainfall data generation & analysis
│   └── impact_assessor.py     # Building damage, evacuation route planning
│
├── demo/
│   └── generate_demo_data.py  # Generates synthetic demo data for all districts
│
├── watchdog_trigger.py        # Auto-trigger analysis on new SAR files
│
├── data/                      # Data directories (auto-created)
│   ├── sentinel1/             # SAR satellite data
│   ├── era5/                  # ERA5 climate reanalysis data
│   ├── vector/                # District boundary GeoJSON
│   └── historical/            # Historical flood records
│
└── output/                    # Generated outputs
    ├── flood_masks/           # Flood detection results
    ├── predictions/           # Prediction JSON files
    └── reports/               # Impact assessment reports
```

---

## 🚀 How to Run

### Prerequisites
- Python 3.9+
- pip

### Installation

```bash
# Install dependencies
pip install flask flask-cors numpy pandas scikit-learn xgboost rasterio geopandas crewai python-dotenv joblib

# Optional: for Copernicus data fetching
pip install sentinelsat cdsapi
```

### Configure Credentials (`.env` file)

Create a `.env` file in the project root:

```env
COPERNICUS_CLIENT_ID=your_client_id
COPERNICUS_CLIENT_SECRET=your_client_secret
COPERNICUS_USERNAME=your_username
COPERNICUS_PASSWORD=your_password
CDS_API_KEY=your_cds_api_key
CDS_API_URL=https://cds.climate.copernicus.eu/api/v2
FLASK_PORT=5000
FLASK_DEBUG=True
```

> **Note:** The system works fully offline with synthetic demo data. Copernicus credentials are only needed for downloading real satellite imagery.

### Run the Server

```bash
python run.py
```

Then open **http://localhost:5000** in your browser.

### Command-line Options

```bash
python run.py                  # Start server (auto-generates demo data on first run)
python run.py --port 8080      # Use custom port
python run.py --watchdog       # Start with background SAR file watcher
python run.py --generate       # Only generate demo data (no server)
```

---

## 📊 API Endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Dashboard page |
| `GET /api/districts` | All districts with seasonal-adjusted risk |
| `GET /api/district-boundaries` | GeoJSON boundaries |
| `GET /api/flood-data/<district>/<year>` | Flood extent map for year |
| `GET /api/flood-history/<district>` | All years (2023-2026) |
| `GET /api/rainfall/<district>` | Monthly rainfall chart data |
| `GET /api/predictions/<district>` | 7-day flood forecast from today |
| `GET /api/analyze/<district>` | Full CrewAI pipeline analysis |
| `GET /api/impact/<district>` | Building impact assessment |
| `GET /api/agent-status` | CrewAI agent status |
| `GET /api/alerts` | Dynamic alerts for all districts |

---

## 🌤️ Seasonal Risk System

Risk scores are **seasonally adjusted** based on UP's monsoon cycle:

| Month | Season | Factor | Example (Base 0.95) |
|---|---|---|---|
| Jan-Feb | Winter/Dry | 0.08-0.10 | 7.6% - 9.5% |
| Mar-May | Pre-Monsoon | 0.12-0.25 | 11.4% - 23.8% |
| Jun | Monsoon Onset | 0.60 | 57.0% |
| **Jul-Sep** | **Peak Monsoon** | **0.90-1.00** | **85.5% - 95.0%** |
| Oct | Post-Monsoon | 0.50 | 47.5% |
| Nov-Dec | Retreating | 0.12-0.20 | 11.4% - 19.0% |

This ensures that in February, district risk shows ~8% instead of the misleading 95% base score.

---

## 🗺️ Monitored Districts (15)

| District | Rivers | Monsoon Risk | Primary Cause |
|---|---|---|---|
| Gorakhpur | Rapti, Ghaghra | Very High (95%) | Rapti & Ghaghra overflow |
| Ballia | Ganga, Ghaghra | Very High (93%) | Ganga-Ghaghra confluence |
| Lakhimpur Kheri | Sharda, Ghaghra | Very High (92%) | Nepal dam releases |
| Bahraich | Ghaghra, Rapti | High (88%) | Ghaghra overflow |
| Varanasi | Ganga, Varuna | High (85%) | Ganga overflow |
| Prayagraj | Ganga, Yamuna | High (84%) | Confluence flooding |
| Maharajganj | Gandak, Rapti | High (84%) | Terai flooding |
| Kushinagar | Gandak | High (83%) | Flat terrain waterlogging |
| Barabanki | Ghaghra, Gomti | High (82%) | Dual river overflow |
| Deoria | Ghaghra, Rapti | High (82%) | Multi-river confluence |
| Gonda | Ghaghra, Saryu | High (81%) | Low-lying waterlogging |
| Siddharth Nagar | Rapti | High (80%) | Nepal border rivers |
| Azamgarh | Tons, Ghaghra | Moderate-High (76%) | Poor drainage |
| Ghazipur | Ganga, Gomti | Moderate-High (75%) | Downstream flooding |
| Shravasti | Rapti, Ghaghra | High (86%) | Flat Terai terrain |

---

## 🔧 Technology Stack

| Component | Technology |
|---|---|
| Backend | Flask (Python) |
| Frontend | HTML5, CSS3, Vanilla JS |
| Map | Leaflet.js |
| Charts | Chart.js |
| ML Model | XGBoost with rule-based fallback |
| AI Agents | CrewAI (multi-agent orchestration) |
| Data | Copernicus Sentinel-1 SAR, ERA5 Climate |
| SAR Processing | Otsu thresholding, morphological ops |

---

## 📝 Data Sources

- **Sentinel-1 SAR** — C-band synthetic aperture radar for flood extent mapping
- **ERA5 Reanalysis** — European Centre for Medium-Range Weather Forecasts climate data
- **IMD Guidelines** — India Meteorological Department rainfall classification thresholds
- **CWC Data** — Central Water Commission river level danger marks
- **NDMA/SDMA Records** — National/State Disaster Management Authority flood records

---

## ⚠️ Important Notes

1. **Demo Data**: On first run, synthetic demo data is auto-generated. This simulates realistic monsoon patterns for all 15 districts.
2. **Real Data**: To use real satellite data, configure Copernicus credentials in `.env`.
3. **Seasonal Accuracy**: Risk scores automatically adjust to the current month — low in winter, high during monsoon.
4. **Forecast Dates**: The 7-day forecast always starts from **today's date**, showing predictions for the next week.

---

*Built with ❤️ for flood-prone communities of Uttar Pradesh*
