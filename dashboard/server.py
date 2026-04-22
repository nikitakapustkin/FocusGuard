import json
import os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI()

_SESSIONS_FILE = os.path.join(os.path.dirname(__file__), "..", "sessions.json")


def _load_file() -> list:
    if not os.path.exists(_SESSIONS_FILE):
        return []
    try:
        with open(_SESSIONS_FILE) as f:
            return json.load(f)
    except Exception:
        return []


# In-memory store — starts with file data, accepts new POSTs at runtime
_sessions: list = _load_file()


class SessionRecord(BaseModel):
    date: str
    name: str
    distractions: int
    free_limit: int
    charged: float


@app.get("/api/sessions")
def get_sessions():
    return _sessions


@app.post("/api/sessions")
def add_session(record: SessionRecord):
    _sessions.append(record.model_dump())
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTML


HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FocusGuard Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #0d0d0d; color: #fff; font-family: -apple-system, Helvetica, sans-serif; min-height: 100vh; }

  header { padding: 32px 40px 24px; border-bottom: 1px solid #1f1f1f; display: flex; align-items: center; justify-content: space-between; }
  header h1 { color: #cc2200; font-size: 28px; font-weight: 700; letter-spacing: -0.5px; }
  header p  { color: #666; font-size: 13px; margin-top: 4px; font-style: italic; }
  .live-dot { width: 8px; height: 8px; background: #44cc88; border-radius: 50%; display: inline-block; margin-right: 6px; animation: pulse 2s infinite; }
  .live-label { color: #44cc88; font-size: 12px; display: flex; align-items: center; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }

  main { max-width: 1100px; margin: 0 auto; padding: 36px 40px; }

  .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 36px; }
  .stat-card { background: #1a1a1a; border-radius: 12px; padding: 22px 24px; }
  .stat-card .label { color: #666; font-size: 11px; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 8px; }
  .stat-card .value { font-size: 32px; font-weight: 700; }
  .red   { color: #cc2200; }
  .green { color: #44cc88; }
  .white { color: #fff; }

  .charts { display: grid; grid-template-columns: 2fr 1fr; gap: 20px; margin-bottom: 36px; }
  .chart-card { background: #1a1a1a; border-radius: 12px; padding: 24px; }
  .chart-card h2 { font-size: 12px; color: #666; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 20px; }

  .table-card { background: #1a1a1a; border-radius: 12px; padding: 24px; }
  .table-card h2 { font-size: 12px; color: #666; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 20px; }
  table { width: 100%; border-collapse: collapse; }
  th { text-align: left; color: #555; font-size: 11px; text-transform: uppercase; letter-spacing: 1px; padding: 0 12px 12px; }
  td { padding: 11px 12px; font-size: 13px; border-top: 1px solid #222; }
  tr:hover td { background: #222; }
  .tag { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; }
  .tag.paid { background: #cc220022; color: #cc2200; }
  .tag.free { background: #44cc8822; color: #44cc88; }
  .empty { color: #555; font-style: italic; text-align: center; padding: 40px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>💀 FocusGuard</h1>
    <p>Stay Focused or Pay the Price</p>
  </div>
  <div class="live-label"><span class="live-dot"></span>Live</div>
</header>
<main>
  <div class="stats">
    <div class="stat-card"><div class="label">Total Sessions</div><div class="value white" id="s-total">—</div></div>
    <div class="stat-card"><div class="label">Total Distractions</div><div class="value red" id="s-distr">—</div></div>
    <div class="stat-card"><div class="label">Total Charged</div><div class="value" id="s-charged">—</div></div>
    <div class="stat-card"><div class="label">Avg Distractions</div><div class="value white" id="s-avg">—</div></div>
  </div>

  <div class="charts">
    <div class="chart-card">
      <h2>Distractions per Session</h2>
      <canvas id="barChart" height="90"></canvas>
    </div>
    <div class="chart-card">
      <h2>Charged per Session ($)</h2>
      <canvas id="lineChart" height="180"></canvas>
    </div>
  </div>

  <div class="table-card">
    <h2>Recent Sessions</h2>
    <div id="table-container"></div>
  </div>
</main>

<script>
let barChart, lineChart;

async function load() {
  const res  = await fetch('/api/sessions');
  const data = await res.json();

  const totalDistr   = data.reduce((s, r) => s + (r.distractions || 0), 0);
  const totalCharged = data.reduce((s, r) => s + (r.charged || 0), 0);
  const avg = data.length ? (totalDistr / data.length).toFixed(1) : '0';

  document.getElementById('s-total').textContent   = data.length;
  document.getElementById('s-distr').textContent   = totalDistr;

  const chargedEl = document.getElementById('s-charged');
  chargedEl.textContent  = '$' + totalCharged.toFixed(2);
  chargedEl.className    = 'value ' + (totalCharged > 0 ? 'red' : 'green');
  document.getElementById('s-avg').textContent = avg;

  const recent = [...data].reverse().slice(0, 15);
  const labels = recent.map(r => (r.name || '') + ' ' + (r.date || '').slice(5, 10));
  const distrData  = recent.map(r => r.distractions || 0);
  const chargeData = recent.map(r => r.charged || 0);
  const bgColors   = recent.map(r => r.distractions > (r.free_limit || 3) ? '#cc2200cc' : '#44cc8888');

  const chartOpts = {
    plugins: { legend: { display: false } },
    scales: {
      x: { ticks: { color: '#555', font: { size: 10 } }, grid: { color: '#1f1f1f' } },
      y: { ticks: { color: '#555' }, grid: { color: '#1f1f1f' }, beginAtZero: true }
    }
  };

  if (barChart) { barChart.destroy(); }
  barChart = new Chart(document.getElementById('barChart'), {
    type: 'bar',
    data: { labels, datasets: [{ data: distrData, backgroundColor: bgColors, borderRadius: 6 }] },
    options: chartOpts,
  });

  if (lineChart) { lineChart.destroy(); }
  lineChart = new Chart(document.getElementById('lineChart'), {
    type: 'line',
    data: {
      labels: recent.map((_, i) => '#' + (recent.length - i)),
      datasets: [{
        data: chargeData, borderColor: '#cc2200', backgroundColor: '#cc220022',
        fill: true, tension: 0.4, pointBackgroundColor: '#cc2200', pointRadius: 4,
      }]
    },
    options: { ...chartOpts, scales: { ...chartOpts.scales,
      y: { ...chartOpts.scales.y, ticks: { color: '#555', callback: v => '$' + v.toFixed(2) } }
    }},
  });

  const rows = recent.map(r => {
    const paid = (r.charged || 0) > 0;
    return `<tr>
      <td>${r.date || '—'}</td>
      <td>${r.name || '—'}</td>
      <td>${r.distractions || 0}</td>
      <td>${r.free_limit || 0}</td>
      <td><span class="tag ${paid ? 'paid' : 'free'}">${paid ? '-$' + r.charged.toFixed(2) : 'Free'}</span></td>
    </tr>`;
  }).join('');

  document.getElementById('table-container').innerHTML = rows.length
    ? `<table><thead><tr><th>Date</th><th>Name</th><th>Distractions</th><th>Free Limit</th><th>Charged</th></tr></thead><tbody>${rows}</tbody></table>`
    : '<p class="empty">No sessions yet.</p>';
}

load();
setInterval(load, 10000);
</script>
</body>
</html>
"""
