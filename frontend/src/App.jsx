import { useCallback, useState } from "react";
import MapView from "./MapView";
import { planTrip } from "./api";
import { COLORS, LEVELS, ROUTE_COLORS, fmtDuration, fmtTime } from "./risk";

function defaultDeparture() {
  const d = new Date(Date.now() + 3600e3);
  d.setMinutes(0, 0, 0);
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:00`;
}

function RiskBar({ miles }) {
  const total = miles.reduce((a, b) => a + b, 0) || 1;
  return (
    <div className="bar">
      {miles.map((m, i) => (
        <span key={i} style={{ width: `${(m / total) * 100}%`, background: COLORS[i] }} title={`${LEVELS[i]}: ${m} mi`} />
      ))}
    </div>
  );
}

function RouteCard({ route, active, onClick }) {
  const s = route.stats;
  return (
    <div className={`card ${active ? "active" : ""}`} onClick={onClick}>
      <div className="card-head">
        <span className="dot" style={{ background: ROUTE_COLORS[route.id % ROUTE_COLORS.length] }} />
        <b>{route.label}</b>
        {route.recommended && <span className="badge">Recommended</span>}
        <span className="rank">#{route.rank}</span>
      </div>
      <div className="meta">
        {route.distance_mi} mi · {fmtDuration(route.duration_s)} · arrive {fmtTime(route.arrival)}
      </div>
      <RiskBar miles={s.miles_by_level} />
      <div className="meta">
        Severe {s.severe_miles} mi · High {s.high_miles} mi · No Travel {s.no_travel_miles} mi · Avg risk {s.avg_risk.toFixed(2)}
      </div>
    </div>
  );
}

function Checkpoints({ route }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Mi</th>
            <th>ETA</th>
            <th>Wind</th>
            <th>Rain</th>
            <th>Snow</th>
            <th>Risk</th>
          </tr>
        </thead>
        <tbody>
          {route.checkpoints.map((c) => (
            <tr key={c.mile}>
              <td>{c.mile}</td>
              <td>{fmtTime(c.eta, { weekday: undefined })}</td>
              <td>{c.wind_mph}</td>
              <td>{c.rain_in_hr}</td>
              <td>{c.snow_in_hr}</td>
              <td>
                <span className="chip" style={{ background: COLORS[c.level] }} title={c.reasons.join(", ")}>
                  {c.label}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function App() {
  const [form, setForm] = useState({
    origin: "Indianapolis, IN",
    destination: "Denver, CO",
    departure: defaultDeparture(),
    load_lbs: 35000,
    interval: 25,
  });
  const [result, setResult] = useState(null);
  const [selected, setSelected] = useState(0);
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const select = useCallback((i) => setSelected(i), []);

  async function submit(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const data = await planTrip({
        origin: form.origin,
        destination: form.destination,
        departure: new Date(form.departure).toISOString(),
        load_lbs: Number(form.load_lbs),
        interval: Number(form.interval),
      });
      setResult(data);
      setSelected(data.recommended);
      setHour(0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <h1>Weather-Aware Truck Routing</h1>
        <form onSubmit={submit}>
          <label>Origin<input value={form.origin} onChange={set("origin")} required /></label>
          <label>Destination<input value={form.destination} onChange={set("destination")} required /></label>
          <label>Departure<input type="datetime-local" value={form.departure} onChange={set("departure")} required /></label>
          <div className="row">
            <label>Load (lb)<input type="number" min="0" max="200000" value={form.load_lbs} onChange={set("load_lbs")} required /></label>
            <label>Checkpoint every
              <select value={form.interval} onChange={set("interval")}>
                <option value="10">10 mi</option>
                <option value="25">25 mi</option>
                <option value="50">50 mi</option>
              </select>
            </label>
          </div>
          <button disabled={loading}>{loading ? "Analyzing routes…" : "Find safest route"}</button>
        </form>
        {error && <div className="error">{error}</div>}
        {result && (
          <>
            {result.warning && <div className="error">{result.warning}</div>}
            <div className="reason"><b>{result.routes[result.recommended].label}</b> recommended. {result.reason}</div>
            {result.routes.map((r) => (
              <RouteCard key={r.id} route={r} active={r.id === selected} onClick={() => select(r.id)} />
            ))}
            <h3>{result.routes[selected].label} checkpoints</h3>
            <Checkpoints route={result.routes[selected]} />
          </>
        )}
      </aside>
      <main className="main">
        <MapView result={result} selected={selected} onSelect={select} hour={hour} showHeat={showHeat} />
        <div className="slider">
          <label className="toggle">
            <input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} /> Weather heatmap
          </label>
          <input
            type="range"
            min="0"
            max="48"
            value={hour}
            disabled={!result || !showHeat}
            onChange={(e) => setHour(Number(e.target.value))}
          />
          <span className="when">
            {result ? `+${hour}h · ${fmtTime(new Date(Date.parse(result.heat_start) + hour * 3600e3).toISOString())}` : "Run a search to enable"}
          </span>
          <div className="legend">
            {LEVELS.slice(1).map((l, i) => (
              <span key={l}><i style={{ background: COLORS[i + 1] }} />{l}</span>
            ))}
          </div>
        </div>
      </main>
    </div>
  );
}
