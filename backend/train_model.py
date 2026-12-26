import json
import os
import time
from datetime import datetime, timedelta

import httpx
import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

START_DATE = "2023-01-01"  # Expanding window: initial download start date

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

# CPCB India Breakpoints: (conc_low, conc_high, aqi_low, aqi_high)
# PM2.5, PM10, NO2, SO2, O3 in µg/m³ | CO in mg/m³ (Open-Meteo gives µg/m³, divided by 1000)
CPCB_BREAKPOINTS = {
    "pm2_5": [(0, 30, 0, 50), (30, 60, 51, 100), (60, 90, 101, 200), (90, 120, 201, 300), (120, 250, 301, 400), (250, 380, 401, 500)],
    "pm10":  [(0, 50, 0, 50), (50, 100, 51, 100), (100, 250, 101, 200), (250, 350, 201, 300), (350, 430, 301, 400), (430, 510, 401, 500)],
    "no2":   [(0, 40, 0, 50), (40, 80, 51, 100), (80, 180, 101, 200), (180, 280, 201, 300), (280, 400, 301, 400), (400, 520, 401, 500)],
    "so2":   [(0, 40, 0, 50), (40, 80, 51, 100), (80, 380, 101, 200), (380, 800, 201, 300), (800, 1600, 301, 400), (1600, 2400, 401, 500)],
    "o3":    [(0, 50, 0, 50), (50, 100, 51, 100), (100, 168, 101, 200), (168, 208, 201, 300), (208, 748, 301, 400), (748, 1000, 401, 500)],
    "co":    [(0, 1.0, 0, 50), (1.0, 2.0, 51, 100), (2.0, 10.0, 101, 200), (10.0, 17.0, 201, 300), (17.0, 34.0, 301, 400), (34.0, 50.0, 401, 500)],
}

FEATURES = [
    # Weather & dispersion drivers
    "temperature",
    "humidity",
    "wind_speed",
    "precipitation",
    "wind_dir_sin",
    "wind_dir_cos",
    "temp_humidity",
    # Cyclical & calendar time
    "hour",
    "sin_hour",
    "cos_hour",
    "sin_month",
    "cos_month",
    "day_of_week",
    "is_weekend",
    # Past AQI lags & rolling stats (strictly shifted)
    "aqi_lag_1",
    "aqi_lag_3",
    "aqi_lag_24",
    "aqi_roll_6h",
    "aqi_roll_24h",
]

LGBM_PARAMS = {
    "objective": "regression",
    "n_estimators": 1000,
    "learning_rate": 0.03,
    "num_leaves": 31,
    "max_depth": 7,
    "min_child_samples": 40,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_alpha": 1.0,
    "reg_lambda": 2.0,
    "random_state": 42,
    "n_jobs": -1,
    "verbosity": -1,
}


def state_to_slug(state: str) -> str:
    return state.lower().replace("&", "and").replace(" ", "_")


def _calc_sub_index(conc: float, pollutant: str) -> float:
    if conc is None or np.isnan(conc) or conc < 0:
        return 0.0
    for c_lo, c_hi, i_lo, i_hi in CPCB_BREAKPOINTS[pollutant]:
        if conc <= c_hi:
            return i_lo + ((conc - c_lo) / (c_hi - c_lo)) * (i_hi - i_lo)
    return 500.0


def calculate_cpcb_aqi(pm25=0, pm10=0, no2=0, so2=0, o3=0, co_ugm3=0):
    """Calculates CPCB-aligned AQI as max of 6 pollutant sub-indices.
    Returns (aqi_value, dominant_pollutant).
    """
    co_mgm3 = (co_ugm3 or 0.0) / 1000.0
    sub_indices = {
        "PM2.5": _calc_sub_index(pm25, "pm2_5"),
        "PM10": _calc_sub_index(pm10, "pm10"),
        "NO2": _calc_sub_index(no2, "no2"),
        "SO2": _calc_sub_index(so2, "so2"),
        "O3": _calc_sub_index(o3, "o3"),
        "CO": _calc_sub_index(co_mgm3, "co"),
    }
    dominant = max(sub_indices, key=sub_indices.get)
    return min(500.0, float(sub_indices[dominant])), dominant


def aqi_to_category(aqi: float) -> str:
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Satisfactory"
    if aqi <= 200:
        return "Moderate"
    if aqi <= 300:
        return "Poor"
    if aqi <= 400:
        return "Very Poor"
    return "Severe"


def fetch_json_with_retry(client: httpx.Client, url: str, retries: int = 3) -> dict:
    for attempt in range(retries):
        resp = client.get(url)
        data = resp.json()
        if resp.status_code == 429 or data.get("error"):
            wait_sec = 65 if resp.status_code == 429 else 10
            print(f"  Rate limited ({data.get('reason', resp.status_code)}). Waiting {wait_sec}s...")
            time.sleep(wait_sec)
            continue
        return data
    return {}


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create leakage-free weather, cyclical time, and lag features."""
    df = df.sort_values("time").reset_index(drop=True)

    wind_rad = np.deg2rad(df["wind_direction"])
    df["wind_dir_sin"] = np.sin(wind_rad)
    df["wind_dir_cos"] = np.cos(wind_rad)
    df["temp_humidity"] = df["temperature"] * (df["humidity"] / 100.0)

    df["hour"] = df["time"].dt.hour
    df["sin_hour"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["cos_hour"] = np.cos(2 * np.pi * df["hour"] / 24)

    month = df["time"].dt.month
    df["sin_month"] = np.sin(2 * np.pi * month / 12)
    df["cos_month"] = np.cos(2 * np.pi * month / 12)

    df["day_of_week"] = df["time"].dt.dayofweek
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    shifted_aqi = df["aqi"].shift(1)
    df["aqi_lag_1"] = shifted_aqi
    df["aqi_lag_3"] = df["aqi"].shift(3)
    df["aqi_lag_24"] = df["aqi"].shift(24)
    df["aqi_roll_6h"] = shifted_aqi.rolling(6).mean()
    df["aqi_roll_24h"] = shifted_aqi.rolling(24).mean()

    return df.dropna().reset_index(drop=True)


def fetch_raw_range(
    client: httpx.Client, item: dict, start_date: str, end_date: str
) -> pd.DataFrame:
    """Fetch raw hourly pollutants + weather for a specific date range."""
    aq_url = (
        f"https://air-quality-api.open-meteo.com/v1/air-quality"
        f"?latitude={item['lat']}&longitude={item['lon']}"
        f"&hourly=pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide"
        f"&start_date={start_date}&end_date={end_date}"
    )
    w_url = (
        f"https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={item['lat']}&longitude={item['lon']}"
        f"&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,precipitation"
        f"&start_date={start_date}&end_date={end_date}"
    )

    aq = fetch_json_with_retry(client, aq_url).get("hourly", {})
    w = fetch_json_with_retry(client, w_url).get("hourly", {})
    if not aq.get("time") or not w.get("time"):
        return pd.DataFrame()

    df_aq = pd.DataFrame({
        "time": pd.to_datetime(aq["time"]),
        "pm2_5": aq.get("pm2_5"),
        "pm10": aq.get("pm10"),
        "no2": aq.get("nitrogen_dioxide"),
        "so2": aq.get("sulphur_dioxide"),
        "o3": aq.get("ozone"),
        "co": aq.get("carbon_monoxide"),
    })
    df_w = pd.DataFrame({
        "time": pd.to_datetime(w["time"]),
        "temperature": w.get("temperature_2m"),
        "humidity": w.get("relative_humidity_2m"),
        "wind_speed": w.get("wind_speed_10m"),
        "wind_direction": w.get("wind_direction_10m"),
        "precipitation": w.get("precipitation"),
    })

    df = pd.merge(df_aq, df_w, on="time", how="inner")
    df = df.dropna(subset=["pm2_5", "temperature", "humidity", "wind_speed", "wind_direction", "precipitation"])
    return df


def load_or_update_state_data(
    client: httpx.Client, item: dict, slug: str, end_date: str
) -> pd.DataFrame:
    """Loads local CSV cache and fetches ONLY new hours strictly after the last checkpoint."""
    csv_path = os.path.join(DATA_DIR, f"{slug}.csv")
    existing_df = pd.DataFrame()
    last_ts = None
    fetch_start = START_DATE

    if os.path.exists(csv_path):
        existing_df = pd.read_csv(csv_path, parse_dates=["time"])
        if not existing_df.empty:
            last_ts = existing_df["time"].max()
            # Open-Meteo accepts YYYY-MM-DD only, so start from last_ts.date()
            # (or next day if 23:00 is already saved)
            if last_ts.hour == 23:
                fetch_start = (last_ts.date() + timedelta(days=1)).strftime("%Y-%m-%d")
            else:
                fetch_start = last_ts.date().strftime("%Y-%m-%d")

    end_dt_date = datetime.strptime(end_date, "%Y-%m-%d").date()
    start_dt_date = datetime.strptime(fetch_start, "%Y-%m-%d").date()

    # Only fetch when end_date is on/after start_date AND strictly ahead of last_ts
    should_fetch = (start_dt_date <= end_dt_date) and (
        last_ts is None or last_ts < pd.Timestamp(end_dt_date) + pd.Timedelta(hours=23)
    )

    if should_fetch:
        print(f"  Fetching new rows: {fetch_start} -> {end_date} (after {last_ts})")
        new_df = fetch_raw_range(client, item, fetch_start, end_date)
        if not new_df.empty and last_ts is not None:
            # Keep ONLY rows strictly newer than last_ts (i.e. >= last_ts + 1 hour)
            new_df = new_df[new_df["time"] > last_ts]

        if not new_df.empty:
            combined = pd.concat([existing_df, new_df], ignore_index=True)
            combined = (
                combined.drop_duplicates(subset=["time"])
                .sort_values("time")
                .reset_index(drop=True)
            )
            combined.to_csv(csv_path, index=False)
            print(f"  Saved +{len(new_df)} new hourly rows to data/{slug}.csv (Total: {len(combined)})")
            time.sleep(1.5)
            df = combined
        else:
            print("  No newer hourly rows available yet.")
            df = existing_df
    else:
        print(f"  Local cache up-to-date (last: {last_ts}) — 0 API calls")
        df = existing_df

    if df.empty:
        return df

    df = df.copy()
    df["aqi"] = [
        calculate_cpcb_aqi(p25, p10, no2, so2, o3, co)[0]
        for p25, p10, no2, so2, o3, co in zip(
            df["pm2_5"], df["pm10"], df["no2"], df["so2"], df["o3"], df["co"]
        )
    ]
    return build_features(df)


def train_and_save_model():
    end_date = (datetime.utcnow() - timedelta(days=2)).strftime("%Y-%m-%d")
    metrics_path = os.path.join(MODELS_DIR, "metrics.json")

    all_metrics = {}
    with httpx.Client(timeout=60.0) as client:
        for idx, item in enumerate(INDIAN_STATES, 1):
            state_name = item["state"]
            slug = state_to_slug(state_name)
            model_path = os.path.join(MODELS_DIR, f"{slug}.pkl")

            try:
                print(f"[{idx}/{len(INDIAN_STATES)}] {state_name}")
                df = load_or_update_state_data(client, item, slug, end_date)
                if len(df) < 500:
                    print(f"  Skipped {state_name} (only {len(df)} rows)")
                    continue

                split_idx = int(len(df) * 0.8)
                train_df, test_df = df.iloc[:split_idx], df.iloc[split_idx:]

                model = lgb.LGBMRegressor(**LGBM_PARAMS)
                model.fit(
                    train_df[FEATURES],
                    train_df["aqi"],
                    eval_X=test_df[FEATURES],
                    eval_y=test_df["aqi"],
                    callbacks=[lgb.early_stopping(40, verbose=False)],
                )

                preds = model.predict(test_df[FEATURES])
                mae = round(float(mean_absolute_error(test_df["aqi"], preds)), 2)
                rmse = round(float(np.sqrt(mean_squared_error(test_df["aqi"], preds))), 2)
                r2 = round(float(r2_score(test_df["aqi"], preds)), 3)

                joblib.dump({"model": model, "features": FEATURES}, model_path)

                all_metrics[slug] = {
                    "state": state_name,
                    "mae": mae,
                    "rmse": rmse,
                    "r2": r2,
                    "rows": len(df),
                    "best_iteration": int(model.best_iteration_ or LGBM_PARAMS["n_estimators"]),
                }
                print(f"  Trained {slug}.pkl | R2: {r2} | MAE: {mae} | RMSE: {rmse} | Rows: {len(df)}")
            except Exception as e:
                print(f"  Error training {state_name}: {e}")

    maes = [m["mae"] for m in all_metrics.values()]
    rmses = [m["rmse"] for m in all_metrics.values()]
    r2s = [m["r2"] for m in all_metrics.values()]
    total_rows = sum(m["rows"] for m in all_metrics.values())

    summary = {
        "mode": "state-specific",
        "model_type": "LightGBM Regressor (Tuned, 6-Pollutant CPCB AQI, Local Cache)",
        "start_date": START_DATE,
        "models_trained": len(all_metrics),
        "rows": total_rows,
        "mae": round(float(np.mean(maes)), 2) if maes else 0,
        "rmse": round(float(np.mean(rmses)), 2) if rmses else 0,
        "r2": round(float(np.mean(r2s)), 3) if r2s else 0,
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "per_state": all_metrics,
    }
    with open(metrics_path, "w") as f:
        json.dump(summary, f, indent=2)

    print(
        f"\nDone! Trained {len(all_metrics)} models | "
        f"Avg R2: {summary['r2']} | Avg MAE: {summary['mae']} | Avg RMSE: {summary['rmse']}"
    )
    return summary


if __name__ == "__main__":
    train_and_save_model()