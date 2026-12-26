import { useState } from "react";
import India from "@svg-maps/india";

const NAME_MAP = {
  "jammu and kashmir": "Jammu & Kashmir",
  "nct of delhi": "Delhi",
  delhi: "Delhi",
  orissa: "Odisha",
  uttaranchal: "Uttarakhand",
  pondicherry: "Puducherry",
};

const normalizeName = (name) => {
  const lower = (name || "").toLowerCase().trim();
  return NAME_MAP[lower] || name;
};

// Soft, positive pastel palette (light & dark mode dono par clean)
const getMapColor = (aqi, isDark) => {
  if (aqi == null) return isDark ? "#1e293b" : "#e2e8f0";
  if (aqi <= 50) return "#86efac";   // Soft Mint (Good)
  if (aqi <= 100) return "#bef264";  // Soft Lime (Satisfactory)
  if (aqi <= 200) return "#fde047";  // Warm Soft Amber (Moderate)
  if (aqi <= 300) return "#fdba74";  // Soft Peach/Orange (Poor)
  if (aqi <= 400) return "#fca5a5";  // Soft Coral/Rose (Very Poor)
  return "#f87171";                  // Muted Red (Severe)
};

const getBadgeColor = (aqi, isDark) => {
  if (aqi == null) return isDark ? "#94a3b8" : "#64748b";
  if (isDark) return getMapColor(aqi, true);
  if (aqi <= 50) return "#15803d";
  if (aqi <= 100) return "#4d7c0f";
  if (aqi <= 200) return "#b45309";
  if (aqi <= 300) return "#c2410c";
  if (aqi <= 400) return "#b91c1c";
  return "#991b1b";
};

export default function IndiaMap({
  statesData = [],
  selectedState,
  onSelectState,
  isDark = false,
}) {
  const [hovered, setHovered] = useState(null);
  const lookup = Object.fromEntries(
    statesData.map((d) => [d.state.toLowerCase(), d])
  );

  return (
    <div style={{ position: "relative", width: "100%", paddingTop: 32 }}>
      <span
        style={{
          position: "absolute",
          top: 4,
          left: 0,
          fontSize: 12,
          color: "var(--muted)",
        }}
      >
        Hover or click any state
      </span>

      {hovered && (
        <div
          style={{
            position: "absolute",
            top: 0,
            right: 0,
            background: isDark ? "#0f172a" : "#ffffff",
            border: `1.5px solid ${getMapColor(hovered.aqi, isDark)}`,
            borderRadius: 999,
            padding: "4px 12px",
            fontSize: 12,
            fontWeight: 600,
            color: getBadgeColor(hovered.aqi, isDark),
            boxShadow: isDark
              ? "0 6px 18px rgba(0, 0, 0, 0.45)"
              : "0 4px 14px rgba(15, 23, 42, 0.08)",
            pointerEvents: "none",
            whiteSpace: "nowrap",
            zIndex: 10,
          }}
        >
          {hovered.name}: {hovered.aqi ?? "No Data"}
          {hovered.dominant ? ` • Main: ${hovered.dominant}` : ""}
          {hovered.pm2_5 != null ? ` • PM2.5 ${hovered.pm2_5}` : ""}
        </div>
      )}

      <svg
        viewBox={India.viewBox}
        style={{
          width: "100%",
          maxHeight: 620,
          height: "auto",
          display: "block",
          margin: "0 auto",
          filter: isDark
            ? "drop-shadow(0 12px 24px rgba(0, 0, 0, 0.45))"
            : "drop-shadow(0 10px 22px rgba(15, 23, 42, 0.07))",
        }}
        aria-label="Interactive India AQI Map"
      >
        {India.locations.map((loc) => {
          const cleanName = normalizeName(loc.name);
          const data = lookup[cleanName.toLowerCase()];
          const fill = getMapColor(data?.aqi, isDark);
          const isSelected =
            selectedState?.toLowerCase() === cleanName.toLowerCase();
          const isHovered = hovered?.id === loc.id;

          return (
            <path
              key={loc.id}
              id={loc.id}
              name={cleanName}
              d={loc.path}
              fill={fill}
              stroke={
                isSelected
                  ? isDark
                    ? "#f8fafc"
                    : "#0f172a"
                  : isHovered
                  ? isDark
                    ? "#cbd5e1"
                    : "#475569"
                  : isDark
                  ? "#0f172a"
                  : "#ffffff"
              }
              strokeWidth={isSelected ? 2 : isHovered ? 1.5 : 1.1}
              strokeLinejoin="round"
              style={{
                cursor: data ? "pointer" : "default",
                transition: "stroke 0.15s ease, fill 0.2s ease",
              }}
              onMouseEnter={() =>
                setHovered({
                  id: loc.id,
                  name: cleanName,
                  aqi: data?.aqi,
                  dominant: data?.dominant_pollutant,
                  pm2_5: data?.pm2_5,
                })
              }
              onMouseLeave={() => setHovered(null)}
              onClick={() => {
                if (data) onSelectState(data.state);
              }}
            />
          );
        })}
      </svg>
    </div>
  );
}