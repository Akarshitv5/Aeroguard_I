from datetime import datetime, timedelta
import json
import math
import os
import httpx
import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from train_model import (
    train_and_save_model,
    state_to_slug,
    calculate_cpcb_aqi,
    aqi_to_category,
    MODELS_DIR,
)

# ---------------- 0. PER-STATE MODEL CACHE ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SYNC_COOLDOWN_MINUTES = 60  # Auto-sync if DB is empty or older than 60 mins

STATE_MODELS = {}
METRICS_SUMMARY = None


def load_metrics():
    global METRICS_SUMMARY
    metrics_path = os.path.join(MODELS_DIR, "metrics.json")
    if os.path.exists(metrics_path):
        with open(metrics_path, "r") as f:
            METRICS_SUMMARY = json.load(f)
    else:
        METRICS_SUMMARY = None


def get_state_model(state_name: str):
    """State ka dedicated .pkl model load karke memory mein cache karta hai."""
    slug = state_to_slug(state_name)
    if slug in STATE_MODELS:
        return STATE_MODELS[slug]

    model_path = os.path.join(MODELS_DIR, f"{slug}.pkl")
    if os.path.exists(model_path):
        bundle = joblib.load(model_path)
        STATE_MODELS[slug] = bundle
        return bundle
    return None


load_metrics()

# ---------------- 1. DATABASE SETUP ----------------
DATABASE_URL = f"sqlite:///{os.path.join(BASE_DIR, 'aeroguard.db')}"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class AQIReading(Base):
    __tablename__ = "aqi_readings"

    id = Column(Integer, primary_key=True, index=True)
    state = Column(String, index=True)
    city = Column(String)
    pm2_5 = Column(Float)
    pm10 = Column(Float)
    no2 = Column(Float, default=0.0)
    so2 = Column(Float, default=0.0)
    o3 = Column(Float, default=0.0)
    co = Column(Float, default=0.0)
    temperature = Column(Float)
    humidity = Column(Float)
    wind_speed = Column(Float)
    aqi = Column(Integer)
    category = Column(String)
    dominant_pollutant = Column(String, default="PM2.5")
    timestamp = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- 2. CITIES LIST (31 States & UTs) ----------------
INDIAN_STATES = [
    {"state": "Jammu & Kashmir", "city": "Srinagar", "lat": 34.0837, "lon": 74.7973},
    {"state": "Ladakh", "city": "Leh", "lat": 34.1526, "lon": 77.5771},
    {"state": "Himachal Pradesh", "city": "Shimla", "lat": 31.1048, "lon": 77.1734},
    {"state": "Punjab", "city": "Chandigarh", "lat": 30.7333, "lon": 76.7794},
    {"state": "Uttarakhand", "city": "Dehradun", "lat": 30.3165, "lon": 78.0322},
    {"state": "Haryana", "city": "Gurugram", "lat": 28.4595, "lon": 77.0266},
    {"state": "Delhi", "city": "New Delhi", "lat": 28.6139, "lon": 77.2090},
    {"state": "Uttar Pradesh", "city": "Lucknow", "lat": 26.8467, "lon": 80.9462},
    {"state": "Rajasthan", "city": "Jaipur", "lat": 26.9124, "lon": 75.7873},
    {"state": "Gujarat", "city": "Ahmedabad", "lat": 23.0225, "lon": 72.5714},
    {"state": "Madhya Pradesh", "city": "Bhopal", "lat": 23.2599, "lon": 77.4126},
    {"state": "Bihar", "city": "Patna", "lat": 25.5941, "lon": 85.1376},
    {"state": "Jharkhand", "city": "Ranchi", "lat": 23.3441, "lon": 85.3096},
    {"state": "West Bengal", "city": "Kolkata", "lat": 22.5726, "lon": 88.3639},
    {"state": "Sikkim", "city": "Gangtok", "lat": 27.3389, "lon": 88.6065},
    {"state": "Arunachal Pradesh", "city": "Itanagar", "lat": 27.0844, "lon": 93.6053},
    {"state": "Assam", "city": "Guwahati", "lat": 26.1445, "lon": 91.7362},
    {"state": "Meghalaya", "city": "Shillong", "lat": 25.5788, "lon": 91.8933},
    {"state": "Nagaland", "city": "Kohima", "lat": 25.6751, "lon": 94.1086},
    {"state": "Manipur", "city": "Imphal", "lat": 24.8170, "lon": 93.9368},
    {"state": "Mizoram", "city": "Aizawl", "lat": 23.7271, "lon": 92.7176},
    {"state": "Tripura", "city": "Agartala", "lat": 23.8315, "lon": 91.2868},
    {"state": "Chhattisgarh", "city": "Raipur", "lat": 21.2514, "lon": 81.6296},
    {"state": "Odisha", "city": "Bhubaneswar", "lat": 20.2961, "lon": 85.8245},
    {"state": "Maharashtra", "city": "Mumbai", "lat": 19.0760, "lon": 72.8777},
    {"state": "Goa", "city": "Panaji", "lat": 15.4909, "lon": 73.8278},
    {"state": "Telangana", "city": "Hyderabad", "lat": 17.3850, "lon": 78.4867},
    {"state": "Andhra Pradesh", "city": "Visakhapatnam", "lat": 17.6868, "lon": 83.2185},
    {"state": "Karnataka", "city": "Bengaluru", "lat": 12.9716, "lon": 77.5946},
    {"state": "Tamil Nadu", "city": "Chennai", "lat": 13.0827, "lon": 80.2707},
    {"state": "Kerala", "city": "Kochi", "lat": 9.9312, "lon": 76.2673},
]


# ---------------- 3. FASTAPI APP ----------------
app = FastAPI(title="AeroGuard India")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"message": "AeroGuard backend + 6-pollutant CPCB ML ready!"}


@app.post("/api/sync-live-data")
async def sync_live_data(db: Session = Depends(get_db)):
    """Open-Meteo se 6 pollutants + Weather data laakar CPCB AQI calculate karke DB mein save karta hai."""
    saved = 0
    async with httpx.AsyncClient(timeout=15.0) as client:
        for item in INDIAN_STATES:
            aqi_url = (
                f"https://air-quality-api.open-meteo.com/v1/air-quality"
                f"?latitude={item['lat']}&longitude={item['lon']}"
                f"&current=pm10,pm2_5,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide"
            )
            weather_url = (
                f"https://api.open-meteo.com/v1/forecast"
                f"?latitude={item['lat']}&longitude={item['lon']}"
                f"&current=temperature_2m,relative_humidity_2m,wind_speed_10m"
            )
            try:
                aq = (await client.get(aqi_url)).json().get("current", {})
                w = (await client.get(weather_url)).json().get("current", {})

                pm25 = float(aq.get("pm2_5") or 0.0)
                pm10 = float(aq.get("pm10") or 0.0)
                no2 = float(aq.get("nitrogen_dioxide") or 0.0)
                so2 = float(aq.get("sulphur_dioxide") or 0.0)
                o3 = float(aq.get("ozone") or 0.0)
                co = float(aq.get("carbon_monoxide") or 0.0)

                temp = float(w.get("temperature_2m") or 25.0)
                hum = float(w.get("relative_humidity_2m") or 55.0)
                wind = float(w.get("wind_speed_10m") or 6.0)

                aqi_float, dominant = calculate_cpcb_aqi(pm25, pm10, no2, so2, o3, co)
                aqi_val = int(round(aqi_float))
                category = aqi_to_category(aqi_val)

                reading = AQIReading(
                    state=item["state"],
                    city=item["city"],
                    pm2_5=pm25,
                    pm10=pm10,
                    no2=no2,
                    so2=so2,
                    o3=o3,
                    co=co,
                    temperature=temp,
                    humidity=hum,
                    wind_speed=wind,
                    aqi=aqi_val,
                    category=category,
                    dominant_pollutant=dominant,
                )
                db.add(reading)
                saved += 1
            except Exception as e:
                print(f"Error fetching {item['state']}: {e}")

        db.commit()
    return {"status": "success", "states_saved": saved}


@app.get("/api/states")
async def get_all_states(db: Session = Depends(get_db)):
    """Database se har state ki latest AQI reading deta hai; DB khali ya >60 min purana ho toh auto-sync karta hai."""
    latest_overall = (
        db.query(AQIReading)
        .order_by(AQIReading.timestamp.desc())
        .first()
    )
    if (
        latest_overall is None
        or (datetime.utcnow() - latest_overall.timestamp) > timedelta(minutes=SYNC_COOLDOWN_MINUTES)
    ):
        print("Auto-syncing live data (DB empty or older than 60 minutes)...")
        await sync_live_data(db)

    results = []
    for item in INDIAN_STATES:
        latest = (
            db.query(AQIReading)
            .filter(AQIReading.state == item["state"])
            .order_by(AQIReading.timestamp.desc())
            .first()
        )
        if latest:
            results.append({
                "state": latest.state,
                "city": latest.city,
                "aqi": latest.aqi,
                "category": latest.category,
                "dominant_pollutant": latest.dominant_pollutant or "PM2.5",
                "pm2_5": latest.pm2_5,
                "pm10": latest.pm10,
                "no2": latest.no2 or 0.0,
                "so2": latest.so2 or 0.0,
                "o3": latest.o3 or 0.0,
                "co": latest.co or 0.0,
                "temperature": latest.temperature,
                "wind_speed": latest.wind_speed,
            })
    return results


# ---------------- 4. 24-HOUR FORECAST & BEST WINDOW ----------------
def get_state_meta(state_name: str):
    return next(
        (s for s in INDIAN_STATES if s["state"].lower() == state_name.lower()),
        None,
    )


def fetch_next_24h_weather(state_name: str):
    """Open-Meteo se agle 24 ghante ka forecasted weather (incl. wind direction & rain) laata hai."""
    meta = get_state_meta(state_name)
    if not meta:
        return None
    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={meta['lat']}&longitude={meta['lon']}"
            f"&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,precipitation"
            f"&forecast_days=2"
        )
        with httpx.Client(timeout=10.0) as client:
            return client.get(url).json().get("hourly", {})
    except Exception:
        return None


def fetch_recent_24h_aqis(state_name: str, fallback_aqi: float):
    """Pichle asli 24 ghanton ke 6-pollutant CPCB AQI values laata hai."""
    meta = get_state_meta(state_name)
    if meta:
        try:
            url = (
                f"https://air-quality-api.open-meteo.com/v1/air-quality"
                f"?latitude={meta['lat']}&longitude={meta['lon']}"
                f"&hourly=pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide"
                f"&past_days=2&forecast_days=0"
            )
            with httpx.Client(timeout=10.0) as client:
                h = client.get(url).json().get("hourly", {})

            p25_list = h.get("pm2_5", [])
            p10_list = h.get("pm10", [])
            no2_list = h.get("nitrogen_dioxide", [])
            so2_list = h.get("sulphur_dioxide", [])
            o3_list = h.get("ozone", [])
            co_list = h.get("carbon_monoxide", [])

            valid = []
            for p25, p10, no2, so2, o3, co in zip(
                p25_list, p10_list, no2_list, so2_list, o3_list, co_list
            ):
                if p25 is None:
                    continue
                aqi_val, _ = calculate_cpcb_aqi(p25, p10, no2, so2, o3, co)
                valid.append(float(aqi_val))

            if len(valid) >= 24:
                return valid[-24:]
        except Exception:
            pass
    return [float(fallback_aqi)] * 24


def generate_24h_forecast(latest: AQIReading):
    now = datetime.now()
    forecast = []
    hourly_w = fetch_next_24h_weather(latest.state)
    bundle = get_state_model(latest.state)

    if bundle is not None:
        model = bundle["model"]
        features = bundle["features"]
        recent_aqis = fetch_recent_24h_aqis(latest.state, latest.aqi)

        for h in range(24):
            target_time = now + timedelta(hours=h)
            temp = latest.temperature
            hum = latest.humidity
            wind = latest.wind_speed
            wind_dir = 0.0
            precip = 0.0

            if hourly_w and hourly_w.get("temperature_2m") and h < len(hourly_w["temperature_2m"]):
                temp = float(hourly_w["temperature_2m"][h] or temp)
                hum = float(hourly_w["relative_humidity_2m"][h] or hum)
                wind = float(hourly_w["wind_speed_10m"][h] or wind)
                if hourly_w.get("wind_direction_10m") and h < len(hourly_w["wind_direction_10m"]):
                    wind_dir = float(hourly_w["wind_direction_10m"][h] or 0.0)
                if hourly_w.get("precipitation") and h < len(hourly_w["precipitation"]):
                    precip = float(hourly_w["precipitation"][h] or 0.0)

            wind_rad = np.deg2rad(wind_dir)
            month = target_time.month

            row_data = {
                "temperature": temp,
                "humidity": hum,
                "wind_speed": wind,
                "precipitation": precip,
                "wind_dir_sin": float(np.sin(wind_rad)),
                "wind_dir_cos": float(np.cos(wind_rad)),
                "temp_humidity": temp * (hum / 100.0),
                "hour": target_time.hour,
                "sin_hour": float(np.sin(2 * np.pi * target_time.hour / 24)),
                "cos_hour": float(np.cos(2 * np.pi * target_time.hour / 24)),
                "sin_month": float(np.sin(2 * np.pi * month / 12)),
                "cos_month": float(np.cos(2 * np.pi * month / 12)),
                "month": month,
                "day_of_week": target_time.weekday(),
                "is_weekend": int(target_time.weekday() >= 5),
                "aqi_lag_1": recent_aqis[-1],
                "aqi_lag_3": recent_aqis[-3],
                "aqi_lag_24": recent_aqis[-24],
                "aqi_roll_6h": float(np.mean(recent_aqis[-6:])),
                "aqi_roll_24h": float(np.mean(recent_aqis[-24:])),
            }
            row = pd.DataFrame([row_data])[features]
            pred = float(model.predict(row)[0])
            pred_aqi = max(20, min(500, int(round(pred))))

            forecast.append({
                "time": target_time.strftime("%d %b %H:%M"),
                "hour": target_time.hour,
                "predicted_aqi": pred_aqi,
            })
            recent_aqis.append(float(pred_aqi))
        return forecast

    # Fallback agar us state ki .pkl file abhi train na hui ho
    for h in range(24):
        target_time = now + timedelta(hours=h)
        hour = target_time.hour
        diurnal = 22 * math.cos((hour - 6) * math.pi / 12)
        wind_effect = -3 * max(0, latest.wind_speed - 5)
        pred_aqi = max(20, min(500, int(latest.aqi + diurnal + wind_effect)))
        forecast.append({
            "time": target_time.strftime("%d %b %H:%M"),
            "hour": hour,
            "predicted_aqi": pred_aqi,
        })
    return forecast


@app.get("/api/forecast/{state}")
def get_state_forecast(state: str, db: Session = Depends(get_db)):
    latest = (
        db.query(AQIReading)
        .filter(AQIReading.state.ilike(state))
        .order_by(AQIReading.timestamp.desc())
        .first()
    )
    if not latest:
        raise HTTPException(
            status_code=404,
            detail="State data not found. Pehle POST /api/sync-live-data chalao.",
        )

    forecast = generate_24h_forecast(latest)

    daytime_indices = [
        i for i in range(len(forecast) - 1)
        if 6 <= forecast[i]["hour"] <= 20
    ]
    pool = daytime_indices if daytime_indices else range(len(forecast) - 1)

    best_idx = min(
        pool,
        key=lambda i: forecast[i]["predicted_aqi"] + forecast[i + 1]["predicted_aqi"],
    )
    best_slot = {
        "from": forecast[best_idx]["time"],
        "to": forecast[best_idx + 1]["time"],
        "avg_aqi": int(
            (forecast[best_idx]["predicted_aqi"] + forecast[best_idx + 1]["predicted_aqi"]) / 2
        ),
    }

    driver = (
        "Low wind speed trapping pollutants near the ground"
        if latest.wind_speed < 8
        else "Moderate wind helping disperse pollutants"
    )

    slug = state_to_slug(latest.state)
    state_metrics = (
        METRICS_SUMMARY.get("per_state", {}).get(slug)
        if METRICS_SUMMARY
        else None
    )

    return {
        "state": latest.state,
        "city": latest.city,
        "current_aqi": latest.aqi,
        "category": latest.category,
        "dominant_pollutant": latest.dominant_pollutant or "PM2.5",
        "pm2_5": latest.pm2_5,
        "pm10": latest.pm10,
        "no2": latest.no2 or 0.0,
        "so2": latest.so2 or 0.0,
        "o3": latest.o3 or 0.0,
        "co": latest.co or 0.0,
        "wind_speed": latest.wind_speed,
        "top_driver": driver,
        "best_window": best_slot,
        "model_metrics": state_metrics,
        "forecast_24h": [
            {"time": item["time"], "predicted_aqi": item["predicted_aqi"]}
            for item in forecast
        ],
    }


@app.get("/api/history/{state}")
def get_state_history(state: str, range: str = "7d", db: Session = Depends(get_db)):
    """Open-Meteo se 6 pollutants fetch karke 1d, 7d, 30d, ya 365d ka CPCB AQI trend return karta hai."""
    range_map = {"1d": 1, "7d": 7, "30d": 30}
    meta = get_state_meta(state)
    if meta:
        try:
            end_date = datetime.utcnow().date()
            hourly_vars = "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide"
            if range == "365d":
                start_date = end_date - timedelta(days=365)
                url = (
                    f"https://air-quality-api.open-meteo.com/v1/air-quality"
                    f"?latitude={meta['lat']}&longitude={meta['lon']}"
                    f"&hourly={hourly_vars}&start_date={start_date}&end_date={end_date}"
                )
            else:
                days = range_map.get(range, 7)
                url = (
                    f"https://air-quality-api.open-meteo.com/v1/air-quality"
                    f"?latitude={meta['lat']}&longitude={meta['lon']}"
                    f"&hourly={hourly_vars}&past_days={days}&forecast_days=0"
                )

            with httpx.Client(timeout=20.0) as client:
                data = client.get(url).json().get("hourly", {})

            times = data.get("time", [])
            p25_vals = data.get("pm2_5", [])
            p10_vals = data.get("pm10", [])
            no2_vals = data.get("nitrogen_dioxide", [])
            so2_vals = data.get("sulphur_dioxide", [])
            o3_vals = data.get("ozone", [])
            co_vals = data.get("carbon_monoxide", [])

            history = []
            if range in ("30d", "365d"):
                daily = {}
                for t, p25, p10, no2, so2, o3, co in zip(
                    times, p25_vals, p10_vals, no2_vals, so2_vals, o3_vals, co_vals
                ):
                    if p25 is None:
                        continue
                    day = t[:10]
                    bucket = daily.setdefault(
                        day, {"pm2_5": [], "pm10": [], "no2": [], "so2": [], "o3": [], "co": []}
                    )
                    bucket["pm2_5"].append(p25)
                    bucket["pm10"].append(p10 or 0.0)
                    bucket["no2"].append(no2 or 0.0)
                    bucket["so2"].append(so2 or 0.0)
                    bucket["o3"].append(o3 or 0.0)
                    bucket["co"].append(co or 0.0)

                for day, b in sorted(daily.items()):
                    avg_p25 = sum(b["pm2_5"]) / len(b["pm2_5"])
                    avg_p10 = sum(b["pm10"]) / len(b["pm10"])
                    avg_no2 = sum(b["no2"]) / len(b["no2"])
                    avg_so2 = sum(b["so2"]) / len(b["so2"])
                    avg_o3 = sum(b["o3"]) / len(b["o3"])
                    avg_co = sum(b["co"]) / len(b["co"])

                    dt = datetime.fromisoformat(day)
                    aqi_val, _ = calculate_cpcb_aqi(
                        avg_p25, avg_p10, avg_no2, avg_so2, avg_o3, avg_co
                    )
                    history.append({
                        "time": dt.strftime("%d %b"),
                        "aqi": int(round(aqi_val)),
                        "pm2_5": round(avg_p25, 1),
                    })
            else:
                for t, p25, p10, no2, so2, o3, co in zip(
                    times, p25_vals, p10_vals, no2_vals, so2_vals, o3_vals, co_vals
                ):
                    if p25 is None:
                        continue
                    dt = datetime.fromisoformat(t)
                    aqi_val, _ = calculate_cpcb_aqi(p25, p10, no2, so2, o3, co)
                    history.append({
                        "time": dt.strftime("%H:%M") if range == "1d" else dt.strftime("%d %b %H:%M"),
                        "aqi": int(round(aqi_val)),
                        "pm2_5": round(p25, 1),
                    })

            if history:
                return {
                    "state": meta["state"],
                    "range": range,
                    "source": f"open-meteo-{range}",
                    "history": history,
                }
        except Exception as e:
            print(f"History fetch failed for {state} ({range}): {e}")

    rows = (
        db.query(AQIReading)
        .filter(AQIReading.state.ilike(state))
        .order_by(AQIReading.timestamp.desc())
        .limit(50)
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Is state ka history data nahi mila.")

    rows.reverse()
    return {
        "state": rows[0].state,
        "range": range,
        "source": "sqlite",
        "history": [
            {
                "time": r.timestamp.strftime("%d %b %H:%M"),
                "aqi": r.aqi,
                "pm2_5": r.pm2_5,
            }
            for r in rows
        ],
    }


# ---------------- 5. MODEL STATUS & RETRAIN ----------------
@app.get("/api/model-info")
def get_model_info():
    """State-specific models ka summary aur metrics return karta hai."""
    if METRICS_SUMMARY is None:
        return {"status": "fallback", "message": "models/metrics.json not found"}
    return {"status": "active", **METRICS_SUMMARY}


@app.post("/api/retrain-model")
def retrain_model():
    """31 state-specific models retrain karke cache reload karta hai."""
    global STATE_MODELS, METRICS_SUMMARY
    METRICS_SUMMARY = train_and_save_model()
    STATE_MODELS.clear()
    return {"message": "State-specific models retrained successfully", **METRICS_SUMMARY}