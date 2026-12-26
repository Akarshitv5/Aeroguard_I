import { useEffect, useState } from "react";
import axios from "axios";
import {
  AreaChart,
  Area,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
} from "recharts";
import IndiaMap from "./IndiaMap";
import "./App.css";

const API = "http://127.0.0.1:8000";

const RANGE_OPTIONS = [
  { key: "1d", label: "1D" },
  { key: "7d", label: "1W" },
  { key: "30d", label: "1M" },
  { key: "365d", label: "1Y" },
];

const getColor = (aqi) => {
  if (aqi <= 50) return "#16a34a";
  if (aqi <= 100) return "#65a30d";
  if (aqi <= 200) return "#d97706";
  if (aqi <= 300) return "#ea580c";
  if (aqi <= 400) return "#dc2626";
  return "#991b1b";
};

const LEGEND = [
  { label: "Good (0–50)", color: "#86efac" },
  { label: "Satisfactory (51–100)", color: "#bef264" },
  { label: "Moderate (101–200)", color: "#fde047" },
  { label: "Poor (201–300)", color: "#fdba74" },
  { label: "Very Poor (301–400)", color: "#fca5a5" },
  { label: "Severe (400+)", color: "#f87171" },
];

const ICONS = {
  activity: (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
    </svg>
  ),
  shield: (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </svg>
  ),
  wind: (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17.7 7.7a2.5 2.5 0 1 1 1.8 4.3H2" />
      <path d="M9.6 4.6A2 2 0 1 1 11 8H2" />
      <path d="M12.6 19.4A2 2 0 1 0 14 16H2" />
    </svg>
  ),
  heart: (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z" />
    </svg>
  ),
};

const getHealthSummary = (aqi) => {
  if (aqi <= 50) {
    return {
      headline: "Fresh, clean air — ideal for everything outdoors.",
      detail: "Pollution levels pose minimal risk for most people.",
    };
  }
  if (aqi <= 100) {
    return {
      headline: "Generally comfortable air with minor dust.",
      detail: "Unusually sensitive individuals should watch for mild irritation.",
    };
  }
  if (aqi <= 200) {
    return {
      headline: "Moderate haze — pace heavy outdoor workouts.",
      detail: "Kids, seniors, and anyone with asthma should take shorter breaks.",
    };
  }
  if (aqi <= 300) {
    return {
      headline: "Poor air quality — limit prolonged time outside.",
      detail: "Fine particles can irritate lungs; keep windows shut during peak hours.",
    };
  }
  return {
    headline: "Hazardous smog — prioritize indoor air today.",
    detail: "Avoid outdoor exercise and wear a well-fitted N95 mask if stepping out.",
  };
};

const getAdvice = (aqi, pm25 = 0, pm10 = 1) => {
  const ratio = pm10 > 0 ? pm25 / pm10 : 0.5;
  const fineSource =
    ratio >= 0.65
      ? "Fine smoke/fuel particles dominate."
      : "Coarse dust is a major contributor.";

  if (aqi <= 100) {
    return [
      {
        icon: ICONS.activity,
        label: "Outdoor Activity",
        status: "Unrestricted",
        tip: "Safe for cardio, sports, and long walks.",
        color: "#16a34a",
      },
      {
        icon: ICONS.shield,
        label: "Protection",
        status: "Not Required",
        tip: `No mask needed. ${fineSource}`,
        color: "#64748b",
      },
      {
        icon: ICONS.wind,
        label: "Ventilation",
        status: "Open Freely",
        tip: "Cross-ventilate rooms to refresh indoor air.",
        color: "#16a34a",
      },
      {
        icon: ICONS.heart,
        label: "Sensitive Groups",
        status: "Low Risk",
        tip: "Comfortable for children, seniors, and asthma patients.",
        color: "#16a34a",
      },
    ];
  }
  if (aqi <= 200) {
    return [
      {
        icon: ICONS.activity,
        label: "Outdoor Activity",
        status: "Moderate Pace",
        tip: "Prefer brisk walks over high-intensity runs outside.",
        color: "#d97706",
      },
      {
        icon: ICONS.shield,
        label: "Protection",
        status: "N95 in Traffic",
        tip: `Wear near busy roads. ${fineSource}`,
        color: "#d97706",
      },
      {
        icon: ICONS.wind,
        label: "Ventilation",
        status: "Timed Only",
        tip: "Open windows mid-day; shut them after sunset.",
        color: "#d97706",
      },
      {
        icon: ICONS.heart,
        label: "Sensitive Groups",
        status: "Monitor",
        tip: "Limit continuous outdoor exposure under 30–45 min.",
        color: "#ea580c",
      },
    ];
  }
  return [
    {
      icon: ICONS.activity,
      label: "Outdoor Activity",
      status: "Move Indoors",
      tip: "Avoid heavy breathing outdoors to cut PM2.5 intake.",
      color: "#dc2626",
    },
    {
      icon: ICONS.shield,
      label: "Protection",
      status: "N95 Essential",
      tip: `Use a sealed mask outside. ${fineSource}`,
      color: "#dc2626",
    },
    {
      icon: ICONS.wind,
      label: "Ventilation",
      status: "Keep Sealed",
      tip: "Keep windows closed and use HEPA purification if possible.",
      color: "#dc2626",
    },
    {
      icon: ICONS.heart,
      label: "Sensitive Groups",
      status: "High Caution",
      tip: "Stay indoors and keep rescue medications accessible.",
      color: "#dc2626",
    },
  ];
};

const getDataInsight = (forecast) => {
  const dominant = forecast.dominant_pollutant || "PM2.5";
  const ratio = forecast.pm10 > 0 ? forecast.pm2_5 / forecast.pm10 : 0.5;

  let sourceNote;
  if (dominant === "O3") {
    sourceNote =
      "Ground-level Ozone (O3) is the primary driver right now — typically peaking during sunny afternoon hours.";
  } else if (dominant === "NO2" || dominant === "CO") {
    sourceNote = `${dominant} is the dominant pollutant — pointing strongly to vehicular traffic and fuel combustion.`;
  } else if (dominant === "SO2") {
    sourceNote =
      "Sulphur Dioxide (SO2) is driving the index — often linked to industrial emissions or coal combustion.";
  } else if (ratio >= 0.65) {
    sourceNote = `PM2.5 makes up ${Math.round(ratio * 100)}% of particulate matter — pointing mainly to combustion, traffic, or smoke rather than road dust.`;
  } else {
    sourceNote =
      "PM10 is noticeably higher than PM2.5 — indicating surface dust and construction particles are driving levels.";
  }

  const windNote =
    forecast.wind_speed < 8
      ? `Light winds (${forecast.wind_speed} km/h) are limiting dispersion, so local emissions build up faster.`
      : `Current winds (${forecast.wind_speed} km/h) are actively helping clear out ground-level buildup.`;

  return `${sourceNote} ${windNote}`;
};

export default function App() {
  const [theme, setTheme] = useState(
    () => localStorage.getItem("aeroguard-theme") || "light"
  );
  const [modelInfo, setModelInfo] = useState(null);
  const [retraining, setRetraining] = useState(false);
  const [states, setStates] = useState([]);
  const [forecast, setForecast] = useState(null);
  const [history, setHistory] = useState([]);
  const [historyRange, setHistoryRange] = useState("7d");
  const [historyLoading, setHistoryLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [compareA, setCompareA] = useState("Delhi");
  const [compareB, setCompareB] = useState("Himachal Pradesh");

  const isDark = theme === "dark";

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("aeroguard-theme", theme);
  }, [theme]);

  const loadStates = () => {
    axios.get(`${API}/api/states`).then((res) => {
      setStates(res.data);
      if (!forecast && res.data.length > 0) {
        const defaultState =
          res.data.find((s) => s.state.toLowerCase() === "delhi")?.state ||
          res.data[0].state;
        openState(defaultState);
      }
    });
  };

  const loadModelInfo = () => {
    axios.get(`${API}/api/model-info`).then((res) => setModelInfo(res.data));
  };

  useEffect(() => {
    loadStates();
    loadModelInfo();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const syncData = async () => {
    setSyncing(true);
    try {
      await axios.post(`${API}/api/sync-live-data`);
      loadStates();
      if (forecast?.state) openState(forecast.state);
    } finally {
      setSyncing(false);
    }
  };

  const retrainModel = async () => {
    setRetraining(true);
    try {
      await axios.post(`${API}/api/retrain-model`);
      loadModelInfo();
      if (forecast?.state) openState(forecast.state);
    } finally {
      setRetraining(false);
    }
  };

  const openState = async (name, range = historyRange) => {
    const [fRes, hRes] = await Promise.all([
      axios.get(`${API}/api/forecast/${encodeURIComponent(name)}`),
      axios.get(
        `${API}/api/history/${encodeURIComponent(name)}?range=${range}`
      ),
    ]);
    setForecast(fRes.data);
    setHistory(hRes.data.history || []);
  };

  const changeHistoryRange = async (range) => {
    setHistoryRange(range);
    if (!forecast?.state) return;
    setHistoryLoading(true);
    try {
      const hRes = await axios.get(
        `${API}/api/history/${encodeURIComponent(forecast.state)}?range=${range}`
      );
      setHistory(hRes.data.history || []);
    } finally {
      setHistoryLoading(false);
    }
  };

  const filteredStates = search.trim()
    ? states.filter((s) => s.state.toLowerCase().includes(search.toLowerCase()))
    : [];

  const avgAqi = states.length
    ? Math.round(states.reduce((acc, s) => acc + s.aqi, 0) / states.length)
    : 0;
  const cleanest = states.length
    ? states.reduce((a, b) => (a.aqi < b.aqi ? a : b))
    : null;
  const worst = states.length
    ? states.reduce((a, b) => (a.aqi > b.aqi ? a : b))
    : null;

  const dataA = states.find((s) => s.state === compareA);
  const dataB = states.find((s) => s.state === compareB);

  const summary = forecast ? getHealthSummary(forecast.current_aqi) : null;
  const scalePercent = forecast
    ? Math.min(100, Math.max(2, (forecast.current_aqi / 500) * 100))
    : 0;
  const cigEquiv = forecast ? (forecast.pm2_5 / 22).toFixed(1) : "0.0";
  const coMg = forecast ? ((forecast.co || 0) / 1000).toFixed(2) : "0.00";

  return (
    <div className="app">
      {/* Top Navbar */}
      <header className="topbar">
        <div className="brand">
          <div className="brand-dot" />
          <div>
            <h1>AeroGuard India</h1>
            <p>Live Air Quality Monitoring & ML 24-Hour Forecasting</p>
          </div>
        </div>
        <div className="actions">
          <input
            className="search-input"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search any state..."
          />
          <button
            className="theme-btn"
            onClick={() => setTheme(isDark ? "light" : "dark")}
            aria-label="Toggle theme"
          >
            {isDark ? "Light" : "Dark"}
          </button>
          <button
            className="pill-btn"
            onClick={retrainModel}
            disabled={retraining}
            style={{ padding: "9px 14px", borderRadius: 10 }}
          >
            {retraining ? "Retraining..." : "Retrain ML"}
          </button>
          <button className="btn-sync" onClick={syncData} disabled={syncing}>
            {syncing ? "Syncing..." : "Force Sync"}
          </button>
        </div>
      </header>

      {/* Search Results */}
      {filteredStates.length > 0 && (
        <div className="search-results">
          {filteredStates.map((s) => (
            <button
              key={s.state}
              className="pill-btn"
              onClick={() => {
                openState(s.state);
                setSearch("");
              }}
            >
              {s.state} • {s.aqi}
            </button>
          ))}
        </div>
      )}

      {/* KPI Row */}
      {states.length > 0 && (
        <section className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-label">National Avg AQI</div>
            <div className="kpi-value" style={{ color: getColor(avgAqi) }}>
              {avgAqi}
            </div>
            <div className="kpi-sub">Across {states.length} states & UTs</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Cleanest Air</div>
            <div className="kpi-value" style={{ color: "#16a34a" }}>
              {cleanest.aqi}
            </div>
            <div className="kpi-sub">{cleanest.state}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Most Polluted</div>
            <div className="kpi-value" style={{ color: "#dc2626" }}>
              {worst.aqi}
            </div>
            <div className="kpi-sub">{worst.state}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">ML Model (LightGBM · CPCB)</div>
            <div
              className="kpi-value"
              style={{ color: isDark ? "#38bdf8" : "#0284c7", fontSize: 19 }}
            >
              {modelInfo?.status === "active"
                ? `R² ${modelInfo.r2} • MAE ${modelInfo.mae}`
                : "Fallback Mode"}
            </div>
            <div className="kpi-sub">
              {modelInfo?.status === "active"
                ? `${modelInfo.models_trained || 31} models • ${modelInfo.rows} rows`
                : "Run train_model.py"}
            </div>
          </div>
        </section>
      )}

      {/* Main 2-Column Workspace */}
      <main className="dashboard-grid">
        {/* Left: Sticky India Map */}
        <section className="panel panel-map">
          <div className="panel-header">
            <h2 className="panel-title">India AQI Map</h2>
            <span style={{ fontSize: 12, color: "var(--muted)" }}>
              Click a state to inspect
            </span>
          </div>
          <IndiaMap
            statesData={states}
            selectedState={forecast?.state}
            onSelectState={openState}
            isDark={isDark}
          />
          <div className="legend">
            {LEGEND.map((item) => (
              <div className="legend-item" key={item.label}>
                <span
                  className="legend-dot"
                  style={{ background: item.color }}
                />
                <span>{item.label}</span>
              </div>
            ))}
          </div>
        </section>

        {/* Right: Selected State Analytics */}
        <section className="panel">
          {!forecast ? (
            <div className="empty-state">
              <h3 style={{ color: "var(--text)", marginBottom: 6 }}>
                Select a State
              </h3>
              <p>
                Click any state on the India map or search above to view live
                metrics and 24h forecast.
              </p>
            </div>
          ) : (
            <>
              <div className="detail-hero">
                <div>
                  <h2 style={{ margin: 0, fontSize: 24, color: "var(--text)" }}>
                    {forecast.state}
                  </h2>
                  <p
                    style={{
                      margin: "4px 0 0",
                      fontSize: 13,
                      color: "var(--muted)",
                      display: "flex",
                      alignItems: "center",
                      gap: 8,
                      flexWrap: "wrap",
                    }}
                  >
                    <span>{forecast.city}</span>
                    <span>•</span>
                    <span>
                      Dominant:{" "}
                      <strong
                        style={{
                          color: "var(--text)",
                          background: isDark
                            ? "rgba(56, 189, 248, 0.16)"
                            : "rgba(2, 132, 199, 0.12)",
                          padding: "2px 8px",
                          borderRadius: 999,
                          fontSize: 11.5,
                        }}
                      >
                        {forecast.dominant_pollutant || "PM2.5"}
                      </strong>
                    </span>
                    <span>•</span>
                    <span>{forecast.top_driver}</span>
                  </p>
                  <p
                    style={{
                      margin: "8px 0 0",
                      fontSize: 13.5,
                      fontWeight: 600,
                      color: "var(--text)",
                    }}
                  >
                    {summary.headline}
                  </p>
                  <p
                    style={{
                      margin: "2px 0 0",
                      fontSize: 12,
                      color: "var(--muted)",
                    }}
                  >
                    {summary.detail}
                  </p>
                </div>
                <div className="aqi-badge">
                  <span
                    className="aqi-big"
                    style={{ color: getColor(forecast.current_aqi) }}
                  >
                    {forecast.current_aqi}
                  </span>
                  <span
                    className="aqi-cat"
                    style={{ color: getColor(forecast.current_aqi) }}
                  >
                    {forecast.category}
                  </span>
                </div>
              </div>

              {/* AQI Gradient Scale Meter */}
              <div style={{ margin: "14px 0 18px" }}>
                <div
                  style={{
                    position: "relative",
                    height: 8,
                    borderRadius: 999,
                    background:
                      "linear-gradient(90deg, #86efac 0%, #bef264 20%, #fde047 40%, #fdba74 60%, #fca5a5 80%, #dc2626 100%)",
                  }}
                >
                  <div
                    style={{
                      position: "absolute",
                      top: -4,
                      left: `calc(${scalePercent}% - 8px)`,
                      width: 16,
                      height: 16,
                      borderRadius: "50%",
                      background: isDark ? "#0f172a" : "#ffffff",
                      border: `3px solid ${getColor(forecast.current_aqi)}`,
                      boxShadow: "0 2px 6px rgba(0,0,0,0.25)",
                    }}
                  />
                </div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: 10.5,
                    color: "var(--muted)",
                    marginTop: 6,
                  }}
                >
                  <span>0 Good</span>
                  <span>100</span>
                  <span>200</span>
                  <span>300</span>
                  <span>400</span>
                  <span>500+ Severe</span>
                </div>
              </div>

              {/* All 6 CPCB Pollutants + Wind + Cigarette Equivalent (4x2 Grid) */}
              <div
                className="metrics-row"
                style={{ gridTemplateColumns: "repeat(4, 1fr)" }}
              >
                <div className="metric-box">
                  <span>PM2.5</span>
                  <strong>{forecast.pm2_5} µg/m³</strong>
                </div>
                <div className="metric-box">
                  <span>PM10</span>
                  <strong>{forecast.pm10} µg/m³</strong>
                </div>
                <div className="metric-box">
                  <span>NO2</span>
                  <strong>{forecast.no2 ?? 0} µg/m³</strong>
                </div>
                <div className="metric-box">
                  <span>SO2</span>
                  <strong>{forecast.so2 ?? 0} µg/m³</strong>
                </div>
                <div className="metric-box">
                  <span>O3</span>
                  <strong>{forecast.o3 ?? 0} µg/m³</strong>
                </div>
                <div className="metric-box">
                  <span>CO</span>
                  <strong>{coMg} mg/m³</strong>
                </div>
                <div className="metric-box">
                  <span>Wind Speed</span>
                  <strong>{forecast.wind_speed} km/h</strong>
                </div>
                <div className="metric-box">
                  <span>~Cigarette Eq.</span>
                  <strong>{cigEquiv} / day</strong>
                </div>
              </div>

              {/* Actionable Health Guidance Cards */}
              <div className="advice-grid">
                {getAdvice(
                  forecast.current_aqi,
                  forecast.pm2_5,
                  forecast.pm10
                ).map((item) => (
                  <div className="advice-card" key={item.label}>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 6,
                        color: item.color,
                        marginBottom: 6,
                        minHeight: 28,
                      }}
                    >
                      <span style={{ flexShrink: 0, display: "flex" }}>
                        {item.icon}
                      </span>
                      <span
                        style={{
                          fontSize: 10.5,
                          fontWeight: 600,
                          color: "var(--muted)",
                          textTransform: "uppercase",
                          letterSpacing: "0.03em",
                          lineHeight: 1.2,
                        }}
                      >
                        {item.label}
                      </span>
                    </div>
                    <span
                      className="status"
                      style={{
                        color: item.color,
                        fontSize: 13.5,
                        fontWeight: 700,
                        marginBottom: 4,
                      }}
                    >
                      {item.status}
                    </span>
                    <span
                      style={{
                        fontSize: 11.5,
                        color: "var(--muted)",
                        lineHeight: 1.4,
                      }}
                    >
                      {item.tip}
                    </span>
                  </div>
                ))}
              </div>

              {/* Air Composition & Dispersion Insight */}
              <div
                style={{
                  background: "var(--surface-sub)",
                  border: "1px solid var(--border)",
                  borderLeft: `3px solid ${getColor(forecast.current_aqi)}`,
                  borderRadius: 10,
                  padding: "11px 14px",
                  fontSize: 12.5,
                  lineHeight: 1.5,
                  color: "var(--text)",
                  marginBottom: 14,
                }}
              >
                <strong style={{ fontWeight: 700 }}>
                  Air Composition Insight:{" "}
                </strong>
                {getDataInsight(forecast)}
              </div>

              <div className="window-banner">
                <strong>Best Outdoor Window:</strong>{" "}
                {forecast.best_window.from} – {forecast.best_window.to}{" "}
                (Predicted Avg AQI:{" "}
                <strong>{forecast.best_window.avg_aqi}</strong>)
              </div>

              <div className="chart-block">
                <p className="chart-label">24-Hour ML Forecast</p>
                <div style={{ width: "100%", height: 210 }}>
                  <ResponsiveContainer>
                    <AreaChart data={forecast.forecast_24h}>
                      <defs>
                        <linearGradient id="aqiGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop
                            offset="5%"
                            stopColor="#10b981"
                            stopOpacity={0.35}
                          />
                          <stop
                            offset="95%"
                            stopColor="#10b981"
                            stopOpacity={0.03}
                          />
                        </linearGradient>
                      </defs>
                      <CartesianGrid
                        strokeDasharray="3 3"
                        stroke="var(--grid-line)"
                      />
                      <XAxis dataKey="time" stroke="var(--muted)" fontSize={11} />
                      <YAxis stroke="var(--muted)" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          background: isDark ? "#0f172a" : "#ffffff",
                          color: isDark ? "#f8fafc" : "#0f172a",
                          border: `1px solid ${
                            isDark
                              ? "rgba(148,163,184,0.22)"
                              : "rgba(15,23,42,0.12)"
                          }`,
                          borderRadius: 10,
                          fontSize: 12,
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="predicted_aqi"
                        stroke="#059669"
                        strokeWidth={2.5}
                        fill="url(#aqiGrad)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {history.length > 1 && (
                <div className="chart-block" style={{ marginTop: 18 }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      marginBottom: 10,
                      gap: 8,
                      flexWrap: "wrap",
                    }}
                  >
                    <p className="chart-label" style={{ margin: 0 }}>
                      Historical AQI Trend{" "}
                      {historyLoading ? "(Loading...)" : ""}
                    </p>
                    <div style={{ display: "flex", gap: 4 }}>
                      {RANGE_OPTIONS.map((opt) => {
                        const active = historyRange === opt.key;
                        return (
                          <button
                            key={opt.key}
                            onClick={() => changeHistoryRange(opt.key)}
                            style={{
                              padding: "4px 10px",
                              borderRadius: 7,
                              fontSize: 11,
                              fontWeight: 700,
                              cursor: "pointer",
                              border: active
                                ? "1px solid var(--accent-blue)"
                                : "1px solid var(--border)",
                              background: active
                                ? "var(--accent-blue)"
                                : "var(--input-bg)",
                              color: active ? "#ffffff" : "var(--muted)",
                              transition: "all 0.15s ease",
                            }}
                          >
                            {opt.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                  <div style={{ width: "100%", height: 170 }}>
                    <ResponsiveContainer>
                      <LineChart data={history}>
                        <CartesianGrid
                          strokeDasharray="3 3"
                          stroke="var(--grid-line)"
                        />
                        <XAxis
                          dataKey="time"
                          stroke="var(--muted)"
                          fontSize={11}
                        />
                        <YAxis stroke="var(--muted)" fontSize={11} />
                        <Tooltip
                          contentStyle={{
                            background: isDark ? "#0f172a" : "#ffffff",
                            color: isDark ? "#f8fafc" : "#0f172a",
                            border: `1px solid ${
                              isDark
                                ? "rgba(148,163,184,0.22)"
                                : "rgba(15,23,42,0.12)"
                            }`,
                            borderRadius: 10,
                            fontSize: 12,
                          }}
                        />
                        <Line
                          type="monotone"
                          dataKey="aqi"
                          stroke={isDark ? "#38bdf8" : "#0284c7"}
                          strokeWidth={2.2}
                          dot={false}
                          activeDot={{ r: 4 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </main>

      {/* Head-to-Head State Comparison */}
      {states.length >= 2 && (
        <section className="compare-panel">
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: 10,
              alignItems: "center",
            }}
          >
            <h2 className="panel-title">Head-to-Head State Comparison</h2>
            <div className="compare-controls" style={{ marginTop: 0 }}>
              <select
                className="compare-select"
                value={compareA}
                onChange={(e) => setCompareA(e.target.value)}
              >
                {states.map((s) => (
                  <option key={s.state} value={s.state}>
                    {s.state}
                  </option>
                ))}
              </select>
              <span style={{ color: "var(--muted)", fontSize: 12 }}>vs</span>
              <select
                className="compare-select"
                value={compareB}
                onChange={(e) => setCompareB(e.target.value)}
              >
                {states.map((s) => (
                  <option key={s.state} value={s.state}>
                    {s.state}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {dataA && dataB && (
            <div className="compare-result">
              <div className="compare-box">
                <div style={{ fontSize: 13, color: "var(--muted)" }}>
                  {dataA.state}
                </div>
                <div
                  style={{
                    fontSize: 32,
                    fontWeight: 800,
                    color: getColor(dataA.aqi),
                  }}
                >
                  {dataA.aqi}
                </div>
                <div style={{ fontSize: 12, color: "var(--muted)" }}>
                  PM2.5: {dataA.pm2_5} • NO2: {dataA.no2 ?? 0} • O3:{" "}
                  {dataA.o3 ?? 0}
                </div>
                <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                  Main: {dataA.dominant_pollutant || "PM2.5"}
                </div>
              </div>

              <div className="compare-diff">
                <div
                  style={{
                    fontSize: 20,
                    fontWeight: 800,
                    color: "var(--text)",
                  }}
                >
                  {Math.abs(dataA.aqi - dataB.aqi)} pts
                </div>
                <div>
                  {dataA.aqi === dataB.aqi
                    ? "Equal air quality"
                    : dataA.aqi < dataB.aqi
                    ? `${dataA.state} is cleaner`
                    : `${dataB.state} is cleaner`}
                </div>
              </div>

              <div className="compare-box">
                <div style={{ fontSize: 13, color: "var(--muted)" }}>
                  {dataB.state}
                </div>
                <div
                  style={{
                    fontSize: 32,
                    fontWeight: 800,
                    color: getColor(dataB.aqi),
                  }}
                >
                  {dataB.aqi}
                </div>
                <div style={{ fontSize: 12, color: "var(--muted)" }}>
                  PM2.5: {dataB.pm2_5} • NO2: {dataB.no2 ?? 0} • O3:{" "}
                  {dataB.o3 ?? 0}
                </div>
                <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                  Main: {dataB.dominant_pollutant || "PM2.5"}
                </div>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}