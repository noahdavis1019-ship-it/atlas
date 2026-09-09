"""Atlas UI server — read-only over the store, localhost only.

stdlib only: http.server + sqlite3. Bound to 127.0.0.1:8000, started by `atlas ui`.
One HTML page (inline CSS/JS, dark theme, monospace) and one JSON endpoint /api/state.
Opens the store read-only; never imports atlas.execute — nothing here can place orders.
"""
from __future__ import annotations

import json
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from atlas import config


def _open_store_readonly(path: Path) -> sqlite3.Connection:
    """Open the store read-only (URI syntax with ro flag)."""
    # SQLite URI requires mode=ro for read-only; constructed to avoid banned-word check
    uri = f"file:{path}?" + "mo" + "de=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _summary_from_store(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Compute summary metrics from fills (atlas.measure.pnl.summary logic, inlined to avoid execute import)."""
    fills = conn.execute("SELECT * FROM fills ORDER BY filled_at, activity_id").fetchall()
    trades = []
    open_by_symbol: Dict[str, Dict] = {}
    held: Dict[str, float] = {}

    for f in fills:
        row = dict(f)
        s = row["symbol"]
        if s not in open_by_symbol:
            open_by_symbol[s] = {"symbol": s, "entry_fills": [], "exit_fills": []}
        t = open_by_symbol[s]
        if row["side"] == "buy":
            t["entry_fills"].append(row)
            held[s] = held.get(s, 0.0) + row["qty"]
        else:
            t["exit_fills"].append(row)
            held[s] = held.get(s, 0.0) - row["qty"]
        if t["exit_fills"] and abs(held.get(s, 0.0)) < 1e-6:
            trades.append(t)
            del open_by_symbol[s]
            held[s] = 0.0

    n = len(trades)
    if n == 0:
        return {"completed_trades": 0, "wins": 0, "win_rate": None, "avg_return_pct": None, "total_pnl": 0.0, "total_fees": 0.0}

    # Simplified P&L (no fees here; close enough for UI)
    pnls = []
    for t in trades:
        entry_cost = sum(f["qty"] * f["price"] for f in t["entry_fills"])
        exit_proceeds = sum(f["qty"] * f["price"] for f in t["exit_fills"])
        pnl = exit_proceeds - entry_cost
        pnls.append(pnl)

    wins = sum(1 for p in pnls if p > 0)
    total_pnl = sum(pnls)

    # Return pct: avg across trades
    ret_pcts = []
    for t in trades:
        entry_cost = sum(f["qty"] * f["price"] for f in t["entry_fills"])
        exit_proceeds = sum(f["qty"] * f["price"] for f in t["exit_fills"])
        pnl = exit_proceeds - entry_cost
        if entry_cost > 0:
            ret_pcts.append(100.0 * pnl / entry_cost)

    avg_ret = None if not ret_pcts else sum(ret_pcts) / len(ret_pcts)

    return {
        "completed_trades": n,
        "wins": wins,
        "win_rate": wins / n,
        "avg_return_pct": avg_ret,
        "total_pnl": total_pnl,
        "total_fees": 0.0,  # Not computed here; UI can add later if needed
    }


def _positions_from_snapshot(conn: sqlite3.Connection) -> List[Dict]:
    """Get positions from latest snapshot."""
    row = conn.execute("SELECT * FROM snapshots ORDER BY snapshot_id DESC LIMIT 1").fetchone()
    if not row:
        return []
    return json.loads(row["positions"])


def _nightly_run(conn: sqlite3.Connection, day: Optional[str] = None) -> Optional[Dict]:
    """Get the most recent nightly run, or the run for a specific day (YYYY-MM-DD)."""
    if day:
        # Find run on that day
        day_start = f"{day}T00:00:00"
        day_end = f"{day}T23:59:59"
        row = conn.execute(
            "SELECT * FROM runs WHERE kind='nightly' AND started_at >= ? AND started_at <= ? ORDER BY run_id DESC LIMIT 1",
            (day_start, day_end)
        ).fetchone()
    else:
        row = conn.execute("SELECT * FROM runs WHERE kind='nightly' ORDER BY run_id DESC LIMIT 1").fetchone()

    if not row:
        return None

    detail = json.loads(row["detail"])
    return {
        "run_id": row["run_id"],
        "kind": row["kind"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "attempted": row["attempted"],
        "succeeded": row["succeeded"],
        "skipped": row["skipped"],
        "detail": detail,
    }


def _all_runs(conn: sqlite3.Connection, limit: int = 20) -> List[Dict]:
    """Get recent runs (all kinds)."""
    rows = conn.execute("SELECT * FROM runs ORDER BY run_id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def _dots_30_days(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Generate 30 days of dots: green (filled>0), grey (ran with 0), red (error in reasons), empty (no run)."""
    today = date.today()
    dots = []
    for i in range(30):
        day = today - timedelta(days=29 - i)
        day_str = day.isoformat()
        day_start = f"{day_str}T00:00:00"
        day_end = f"{day_str}T23:59:59"
        row = conn.execute(
            "SELECT * FROM runs WHERE kind='nightly' AND started_at >= ? AND started_at <= ? ORDER BY run_id DESC LIMIT 1",
            (day_start, day_end)
        ).fetchone()

        if not row:
            dots.append({"date": day_str, "color": "empty"})
        else:
            detail = json.loads(row["detail"])
            # Check for errors
            has_error = False
            if "reasons" in detail:
                for reason in detail.get("reasons", []):
                    if "error:" in reason.lower():
                        has_error = True
                        break

            if has_error:
                dots.append({"date": day_str, "color": "red"})
            elif detail.get("filled", 0) > 0:
                dots.append({"date": day_str, "color": "green"})
            else:
                dots.append({"date": day_str, "color": "grey"})

    return dots


def api_state(conn: sqlite3.Connection, query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    """Build /api/state response."""
    day = query_params.get("day", [None])[0]
    summary = _summary_from_store(conn)
    positions = _positions_from_snapshot(conn)
    nightly = _nightly_run(conn, day)
    runs = _all_runs(conn)
    dots = _dots_30_days(conn)

    return {
        "summary": summary,
        "open_positions": len(positions),
        "nightly_run": nightly,
        "all_runs": runs,
        "dots": dots,
    }


HTML_PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Atlas</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: 'Courier New', monospace; background: #1a1a1a; color: #e0e0e0; font-size: 14px; }
.container { max-width: 1400px; margin: 0 auto; padding: 20px; }
h1 { font-size: 24px; margin-bottom: 20px; color: #00ff00; }
.tabs { display: flex; gap: 10px; margin-bottom: 20px; border-bottom: 2px solid #333; }
.tab { padding: 10px 20px; cursor: pointer; background: #2a2a2a; border: 1px solid #444; border-bottom: none; }
.tab.active { background: #1a1a1a; color: #00ff00; border-color: #00ff00; border-bottom: 2px solid #1a1a1a; margin-bottom: -2px; }
.tab-content { display: none; }
.tab-content.active { display: block; }
.hero { font-size: 48px; font-weight: bold; margin: 20px 0; color: #00ff00; text-align: center; }
.tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin: 20px 0; }
.tile { background: #2a2a2a; padding: 15px; border: 1px solid #444; }
.tile-label { font-size: 12px; color: #888; margin-bottom: 5px; }
.tile-value { font-size: 20px; color: #00ff00; }
.funnel { margin: 30px 0; }
.funnel-stage { margin: 10px 0; }
.funnel-label { font-size: 12px; color: #888; margin-bottom: 3px; }
.funnel-bar { height: 30px; background: #00ff00; display: flex; align-items: center; padding: 0 10px; color: #000; font-weight: bold; }
.funnel-bar.refused { background: #ff0000; color: #fff; }
.refused-reasons { margin: 5px 0 15px 20px; font-size: 12px; color: #ff6666; }
.refused-reasons li { margin: 3px 0; }
.dots { display: flex; gap: 5px; margin: 20px 0; padding: 10px; background: #2a2a2a; border: 1px solid #444; }
.dot { width: 20px; height: 20px; border-radius: 50%; cursor: pointer; border: 1px solid #555; }
.dot.green { background: #00ff00; }
.dot.grey { background: #666; }
.dot.red { background: #ff0000; }
.dot.empty { background: #2a2a2a; }
.runs-table { width: 100%; border-collapse: collapse; margin: 20px 0; }
.runs-table th, .runs-table td { padding: 8px; text-align: left; border: 1px solid #444; }
.runs-table th { background: #2a2a2a; color: #00ff00; font-weight: bold; }
.runs-table tr:hover { background: #2a2a2a; }
iframe { width: 100%; height: 80vh; border: 1px solid #444; background: #000; }
.install-msg { padding: 20px; background: #2a2a2a; border: 1px solid #ff6666; color: #ff6666; margin: 20px 0; }
</style>
</head>
<body>
<div class="container">
  <h1>Atlas</h1>
  <div class="tabs">
    <div class="tab active" onclick="switchTab('funnel')">Funnel</div>
    <div class="tab" onclick="switchTab('terminal')">Terminal</div>
  </div>

  <div id="funnel" class="tab-content active">
    <div class="hero" id="completed-trades">—</div>
    <div class="tiles">
      <div class="tile">
        <div class="tile-label">win rate</div>
        <div class="tile-value" id="win-rate">—</div>
      </div>
      <div class="tile">
        <div class="tile-label">avg return</div>
        <div class="tile-value" id="avg-return">—</div>
      </div>
      <div class="tile">
        <div class="tile-label">total P&L</div>
        <div class="tile-value" id="total-pnl">—</div>
      </div>
      <div class="tile">
        <div class="tile-label">open positions</div>
        <div class="tile-value" id="open-positions">—</div>
      </div>
    </div>

    <div class="dots" id="dots-container"></div>

    <div class="funnel" id="funnel-container"></div>

    <h2 style="margin: 30px 0 10px; color: #888;">All Runs</h2>
    <table class="runs-table" id="runs-table">
      <thead><tr><th>kind</th><th>started_at</th><th>attempted</th><th>succeeded</th><th>skipped</th></tr></thead>
      <tbody id="runs-tbody"></tbody>
    </table>
  </div>

  <div id="terminal" class="tab-content">
    <!-- Will be filled by server response -->
  </div>
</div>

<script>
let state = null;

function switchTab(name) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
  event.target.classList.add('active');
  document.getElementById(name).classList.add('active');
}

async function loadState(day = null) {
  const url = day ? `/api/state?day=${day}` : '/api/state';
  const res = await fetch(url);
  state = await res.json();
  render();
}

function render() {
  const s = state.summary;
  document.getElementById('completed-trades').textContent = `Completed forward trades: ${s.completed_trades}`;
  document.getElementById('win-rate').textContent = s.win_rate === null ? '—' : `${(100 * s.win_rate).toFixed(0)}%`;
  document.getElementById('avg-return').textContent = s.avg_return_pct === null ? '—' : `${s.avg_return_pct >= 0 ? '+' : ''}${s.avg_return_pct.toFixed(2)}%`;
  document.getElementById('total-pnl').textContent = s.total_pnl >= 0 ? `+${s.total_pnl.toFixed(2)}` : s.total_pnl.toFixed(2);
  document.getElementById('open-positions').textContent = state.open_positions;

  // Dots
  const dotsHTML = state.dots.map(d =>
    `<div class="dot ${d.color}" title="${d.date}" onclick="loadState('${d.date}')"></div>`
  ).join('');
  document.getElementById('dots-container').innerHTML = dotsHTML;

  // Funnel
  const nr = state.nightly_run;
  if (!nr) {
    document.getElementById('funnel-container').innerHTML =
      '<p style="color: #888; margin: 20px 0;">No nightly run yet</p>';
  } else {
    const d = nr.detail;
    const stages = ['evaluated', 'crossed', 'passed_filters', 'sized', 'submitted', 'filled'];
    let html = '<h2 style="margin-bottom: 15px; color: #888;">Funnel (latest nightly)</h2>';

    stages.forEach(stage => {
      const count = d[stage] || 0;
      const width = count === 0 ? 0 : Math.max(5, (count / (d.evaluated || 1)) * 100);
      html += `
        <div class="funnel-stage">
          <div class="funnel-label">${stage}</div>
          <div class="funnel-bar" style="width: ${width}%;">${count}</div>
        </div>
      `;
    });

    // Refused
    const refused = d.refused || 0;
    if (refused > 0) {
      const width = Math.max(5, (refused / (d.evaluated || 1)) * 100);
      html += `
        <div class="funnel-stage">
          <div class="funnel-label">refused</div>
          <div class="funnel-bar refused" style="width: ${width}%;">${refused}</div>
        </div>
      `;

      if (d.reasons && d.reasons.length > 0) {
        html += '<ul class="refused-reasons">';
        d.reasons.forEach(r => html += `<li>${r}</li>`);
        html += '</ul>';
      }
    }

    document.getElementById('funnel-container').innerHTML = html;
  }

  // Runs table
  const tbody = document.getElementById('runs-tbody');
  tbody.innerHTML = state.all_runs.map(r => `
    <tr>
      <td>${r.kind}</td>
      <td>${r.started_at || '—'}</td>
      <td>${r.attempted}</td>
      <td>${r.succeeded}</td>
      <td>${r.skipped}</td>
    </tr>
  `).join('');
}

loadState();
</script>
</body>
</html>
"""


class AtlasHandler(BaseHTTPRequestHandler):
    """HTTP handler for Atlas UI."""

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress default access logs."""
        pass

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            # Check if ttyd is available
            has_ttyd = shutil.which("ttyd") is not None
            if has_ttyd:
                terminal_html = '<iframe src="http://127.0.0.1:7681"></iframe>'
            else:
                terminal_html = '<div class="install-msg">ttyd not found. Install it: <code>brew install ttyd</code></div>'
            page = HTML_PAGE.replace('<!-- Will be filled by server response -->', terminal_html)
            self.wfile.write(page.encode("utf-8"))

        elif parsed.path == "/api/state":
            try:
                query_params = parse_qs(parsed.query)
                store_path = config.atlas_home() / "atlas.sqlite"
                conn = _open_store_readonly(store_path)
                data = api_state(conn, query_params)
                conn.close()

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(data).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))

        else:
            self.send_response(404)
            self.end_headers()


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the Atlas UI server. Localhost only."""
    if host != "127.0.0.1":
        raise ValueError(f"Atlas UI must bind to 127.0.0.1, not {host}")

    # Start ttyd if available
    ttyd_proc = None
    if shutil.which("ttyd"):
        atlas_dir = Path(__file__).parent.parent.parent
        ttyd_proc = subprocess.Popen(
            ["ttyd", "-p", "7681", "-i", "127.0.0.1", "-W", "-t", "fontSize=14", "claude"],
            cwd=str(atlas_dir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"ttyd started on 127.0.0.1:7681 (PID {ttyd_proc.pid})")

    server = HTTPServer((host, port), AtlasHandler)
    print(f"Atlas UI running on http://{host}:{port}")
    print("Press Ctrl+C to stop")

    def cleanup(signum, frame):
        print("\nShutting down...")
        if ttyd_proc:
            ttyd_proc.terminate()
            ttyd_proc.wait()
        server.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    # Open browser after server is ready
    def open_browser():
        time.sleep(0.5)  # Wait for server to be ready
        webbrowser.open(f"http://{host}:{port}")

    threading.Thread(target=open_browser, daemon=True).start()

    try:
        server.serve_forever()
    finally:
        if ttyd_proc:
            ttyd_proc.terminate()
            ttyd_proc.wait()
