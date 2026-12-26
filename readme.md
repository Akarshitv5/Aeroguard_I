# AeroGuard India

Real-time air quality monitoring and 24-hour ML forecasting dashboard covering **31 Indian states and UTs**. Unlike dashboards that rely only on PM2.5, AeroGuard India calculates **CPCB-aligned AQI** from all **6 core pollutants** (`PM2.5`, `PM10`, `NO2`, `SO2`, `O3`, `CO`) and highlights the dominant pollutant driving air quality.

> **Status:** Active & working locally. Docker setup and cloud deployment are to be added.

## Key Features
- **6-Pollutant CPCB AQI Engine:** Sub-index calculation for PM2.5, PM10, NO2, SO2, O3, and CO with automatic dominant-pollutant detection.
- **Interactive India Choropleth Map:** Pastel AQI color-coding, click-to-inspect states, and hover badges showing AQI, main pollutant, and PM2.5.
- **24-Hour ML Forecasting:** 31 state-specific LightGBM regressors using recursive multi-step forecasting with 19 weather, cyclical time, and lag features.
- **Smart Caching & Rate-Limit Protection:** Incremental CSV checkpoint cache for training (`2023-01-01` onwards) and SQLite snapshot caching with a 60-minute auto-sync cooldown.
- **Actionable Insights:** Historical trends (`1D`/`1W`/`1M`/`1Y`), head-to-head state comparison, health guidance cards, and *"Best Outdoor Window"* recommendations.

## Tech Stack
- **Backend:** Python, FastAPI, SQLAlchemy, SQLite, httpx
- **ML Pipeline:** LightGBM, Scikit-learn, Pandas, NumPy, Joblib
- **Frontend:** React (Vite), Axios, Recharts, `@svg-maps/india`
- **Data Source:** Open-Meteo Air Quality & Weather APIs

## Architecture Overview
```text
React Frontend (Vite)
        │  axios (REST requests)
        ▼
FastAPI Backend (main.py)
   ├── SQLite Cache (aeroguard.db, 60-min auto-sync)
   ├── LightGBM Models (backend/models/*.pkl)
   └── httpx ──► Open-Meteo APIs (Live, Forecast & History)
   