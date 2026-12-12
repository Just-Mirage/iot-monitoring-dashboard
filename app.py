import json
import threading
from flask import Flask, jsonify, render_template_string
import paho.mqtt.client as mqtt

app = Flask(__name__)

BROKER_HOST = "192.168.232.253"
BROKER_PORT = 1883
TOPICS = [
    "arduino/thermo",
    "arduino/distance",
    "arduino/knob",
    "arduino/movement",
    "arduino/buttons",
]

state_lock = threading.Lock()
sensor_data = {
    "thermo": {},
    "distance": {},
    "knob": {},
    "movement": {},
    "buttons": {},
}
mqtt_connected = False


def on_connect(client, userdata, flags, rc, properties=None):
    global mqtt_connected
    if rc == 0:
        mqtt_connected = True
        for topic in TOPICS:
            client.subscribe(topic)
    else:
        mqtt_connected = False


def on_disconnect(client, userdata, disconnect_flags=None, rc=None, properties=None):
    global mqtt_connected
    mqtt_connected = False


def on_message(client, userdata, msg):
    key = msg.topic.split("/")[-1]
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
    except Exception:
        payload = {"raw": msg.payload.decode("utf-8", errors="replace")}

    with state_lock:
        if key in sensor_data:
            sensor_data[key] = payload


mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
mqtt_client.on_connect = on_connect
mqtt_client.on_disconnect = on_disconnect
mqtt_client.on_message = on_message


def start_mqtt():
    try:
        mqtt_client.connect_async(BROKER_HOST, BROKER_PORT, keepalive=60)
        mqtt_client.loop_start()
    except Exception:
        pass


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Arduino Telemetry Monitor</title>
  <style>
    :root {
      --bg: #0b0f19;
      --surface: #131a2a;
      --surface-2: #1a2338;
      --border: #26324d;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #818cf8;
      --ok: #22c55e;
      --warn: #f59e0b;
      --err: #ef4444;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      min-height: 100vh;
      background: radial-gradient(circle at top right, #162038 0%, var(--bg) 55%);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    .container {
      max-width: 1360px;
      margin: 0 auto;
      padding: 28px 24px 48px;
    }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 16px;
      padding-bottom: 22px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 26px;
    }
    .title-group h1 {
      font-size: 1.55rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      background: linear-gradient(90deg, #38bdf8, #818cf8);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .subtitle {
      font-size: 0.85rem;
      color: var(--muted);
      margin-top: 4px;
    }
    .header-right {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .clock-pill {
      padding: 7px 14px;
      border-radius: 999px;
      background: var(--surface);
      border: 1px solid var(--border);
      font-size: 0.82rem;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }
    .status-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 7px 15px;
      border-radius: 999px;
      font-size: 0.82rem;
      font-weight: 600;
      border: 1px solid;
      transition: all 0.25s ease;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
    }
    .online {
      background: rgba(34, 197, 94, 0.12);
      color: #4ade80;
      border-color: rgba(34, 197, 94, 0.35);
    }
    .online .dot {
      background: #4ade80;
      box-shadow: 0 0 8px #4ade80;
    }
    .offline {
      background: rgba(239, 68, 68, 0.12);
      color: #f87171;
      border-color: rgba(239, 68, 68, 0.35);
    }
    .offline .dot { background: #f87171; }

    .grid {
      display: grid;
      grid-template-columns: repeat(12, 1fr);
      gap: 20px;
    }
    .card {
      background: linear-gradient(180deg, rgba(26, 35, 56, 0.85), rgba(19, 26, 42, 0.95));
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 20px;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.28);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .card:hover {
      border-color: #3b4f7a;
    }
    .span-4 { grid-column: span 4; }
    .span-6 { grid-column: span 6; }
    @media (max-width: 1024px) {
      .span-4, .span-6 { grid-column: span 6; }
    }
    @media (max-width: 680px) {
      .span-4, .span-6 { grid-column: span 12; }
    }

    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
    }
    .card-title {
      font-size: 0.8rem;
      font-weight: 700;
      letter-spacing: 0.09em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .topic-tag {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.72rem;
      padding: 3px 8px;
      border-radius: 6px;
      background: rgba(56, 189, 248, 0.1);
      color: var(--accent);
    }

    /* Thermo */
    .metrics-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
    }
    .metric-box {
      background: var(--surface-2);
      border: 1px solid rgba(255,255,255,0.04);
      border-radius: 12px;
      padding: 14px;
    }
    .metric-label {
      font-size: 0.75rem;
      color: var(--muted);
      margin-bottom: 6px;
    }
    .metric-val {
      font-size: 1.75rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }
    .metric-unit {
      font-size: 0.9rem;
      color: var(--muted);
      font-weight: 500;
      margin-left: 2px;
    }
    .bar-track {
      height: 6px;
      background: #0f1624;
      border-radius: 999px;
      margin-top: 10px;
      overflow: hidden;
    }
    .bar-fill {
      height: 100%;
      border-radius: 999px;
      transition: width 0.35s ease;
    }

    /* Distance */
    .dist-hero {
      display: flex;
      align-items: baseline;
      gap: 8px;
      margin: 6px 0 14px;
    }
    .dist-num {
      font-size: 2.3rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: #38bdf8;
    }
    .ruler-ticks {
      display: flex;
      justify-content: space-between;
      font-size: 0.7rem;
      color: var(--muted);
      margin-top: 6px;
    }

    /* Knob */
    .knob-wrap {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    .dial {
      width: 88px;
      height: 88px;
      border-radius: 50%;
      background: radial-gradient(circle, #1e293b 45%, #0f172a 100%);
      border: 3px solid #334155;
      position: relative;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      box-shadow: inset 0 2px 10px rgba(0,0,0,0.5);
    }
    .dial-needle {
      position: absolute;
      width: 3px;
      height: 36px;
      background: var(--accent);
      top: 6px;
      left: calc(50% - 1.5px);
      transform-origin: 50% 38px;
      border-radius: 2px;
      transition: transform 0.2s ease;
    }
    .dial-center {
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: #64748b;
      z-index: 2;
    }
    .pill-state {
      display: inline-block;
      margin-top: 8px;
      padding: 4px 10px;
      border-radius: 8px;
      font-size: 0.75rem;
      font-weight: 700;
      letter-spacing: 0.04em;
    }
    .pill-pressed {
      background: rgba(56, 189, 248, 0.2);
      color: #38bdf8;
      border: 1px solid rgba(56, 189, 248, 0.45);
    }
    .pill-idle {
      background: rgba(148, 163, 184, 0.12);
      color: var(--muted);
      border: 1px solid rgba(148, 163, 184, 0.2);
    }

    /* Movement / Attitude */
    .attitude-wrap {
      display: grid;
      grid-template-columns: 140px 1fr;
      gap: 18px;
      align-items: center;
    }
    .horizon-box {
      width: 140px;
      height: 140px;
      border-radius: 50%;
      overflow: hidden;
      position: relative;
      border: 3px solid #334155;
      background: #0284c7;
      box-shadow: inset 0 0 18px rgba(0,0,0,0.6);
    }
    .horizon-sky-ground {
      position: absolute;
      inset: -40px;
      background: linear-gradient(to bottom, #0369a1 50%, #78350f 50%);
      transition: transform 0.2s ease-out;
    }
    .horizon-line {
      position: absolute;
      top: 50%;
      left: 0;
      right: 0;
      height: 2px;
      background: #f8fafc;
    }
    .horizon-crosshair {
      position: absolute;
      inset: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      pointer-events: none;
    }
    .horizon-crosshair::before {
      content: "";
      width: 54px;
      height: 2px;
      background: #facc15;
    }
    .axis-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
    }
    .axis-cell {
      background: var(--surface-2);
      border-radius: 10px;
      padding: 8px 10px;
      text-align: center;
    }
    .axis-name {
      font-size: 0.68rem;
      color: var(--muted);
      text-transform: uppercase;
    }
    .axis-num {
      font-size: 0.95rem;
      font-weight: 700;
      margin-top: 2px;
      font-variant-numeric: tabular-nums;
    }

    /* Buttons */
    .btn-pad {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 14px;
      margin-top: 6px;
    }
    .hw-btn {
      background: var(--surface-2);
      border: 2px solid var(--border);
      border-radius: 14px;
      padding: 18px 10px;
      text-align: center;
      transition: all 0.15s ease;
    }
    .hw-btn.active {
      background: rgba(34, 197, 94, 0.16);
      border-color: #22c55e;
      box-shadow: 0 0 20px rgba(34, 197, 94, 0.28);
      transform: translateY(1px);
    }
    .hw-btn-letter {
      font-size: 1.4rem;
      font-weight: 800;
      color: var(--text);
    }
    .hw-btn.active .hw-btn-letter { color: #4ade80; }
    .hw-btn-state {
      font-size: 0.72rem;
      color: var(--muted);
      margin-top: 4px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    .hw-btn.active .hw-btn-state { color: #86efac; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="title-group">
        <h1>Arduino Telemetry Monitor</h1>
        <div class="subtitle">Real-Time IoT Sensor Stream &bull; Live 1s Polling</div>
      </div>
      <div class="header-right">
        <div id="last-sync" class="clock-pill">Sync: --:--:--</div>
        <div id="mqtt-status" class="status-badge offline">
          <span class="dot"></span>
          <span id="mqtt-text">OFFLINE</span>
        </div>
      </div>
    </header>

    <div class="grid">
      <!-- THERMO -->
      <section class="card span-4">
        <div class="card-header">
          <span class="card-title">Environment</span>
          <span class="topic-tag">arduino/thermo</span>
        </div>
        <div class="metrics-row">
          <div class="metric-box">
            <div class="metric-label">Temperature</div>
            <div class="metric-val"><span id="temp-val">--</span><span class="metric-unit">&deg;C</span></div>
            <div class="bar-track"><div id="temp-bar" class="bar-fill" style="width:0%;background:#f59e0b;"></div></div>
          </div>
          <div class="metric-box">
            <div class="metric-label">Humidity</div>
            <div class="metric-val"><span id="hum-val">--</span><span class="metric-unit">%</span></div>
            <div class="bar-track"><div id="hum-bar" class="bar-fill" style="width:0%;background:#38bdf8;"></div></div>
          </div>
        </div>
      </section>

      <!-- DISTANCE -->
      <section class="card span-4">
        <div class="card-header">
          <span class="card-title">Proximity / Range</span>
          <span class="topic-tag">arduino/distance</span>
        </div>
        <div>
          <div class="dist-hero">
            <span id="dist-val" class="dist-num">--</span>
            <span id="dist-unit" class="metric-unit">mm</span>
          </div>
          <div class="bar-track" style="height:10px;">
            <div id="dist-bar" class="bar-fill" style="width:0%;background:linear-gradient(90deg,#38bdf8,#818cf8);"></div>
          </div>
          <div class="ruler-ticks">
            <span>0</span><span>500</span><span>1000</span><span>1500</span><span>2000+</span>
          </div>
        </div>
      </section>

      <!-- KNOB -->
      <section class="card span-4">
        <div class="card-header">
          <span class="card-title">Rotary Encoder</span>
          <span class="topic-tag">arduino/knob</span>
        </div>
        <div class="knob-wrap">
          <div>
            <div class="metric-label">Step Position</div>
            <div class="metric-val"><span id="knob-val">0</span></div>
            <span id="knob-pill" class="pill-state pill-idle">RELEASED</span>
          </div>
          <div class="dial">
            <div id="dial-needle" class="dial-needle"></div>
            <div class="dial-center"></div>
          </div>
        </div>
      </section>

      <!-- MOVEMENT -->
      <section class="card span-6">
        <div class="card-header">
          <span class="card-title">IMU Orientation &amp; Acceleration</span>
          <span class="topic-tag">arduino/movement</span>
        </div>
        <div class="attitude-wrap">
          <div class="horizon-box">
            <div id="horizon-disc" class="horizon-sky-ground">
              <div class="horizon-line"></div>
            </div>
            <div class="horizon-crosshair"></div>
          </div>
          <div class="axis-grid">
            <div class="axis-cell"><div class="axis-name">Pitch</div><div id="mov-pitch" class="axis-num">0.00</div></div>
            <div class="axis-cell"><div class="axis-name">Roll</div><div id="mov-roll" class="axis-num">0.00</div></div>
            <div class="axis-cell"><div class="axis-name">Yaw</div><div id="mov-yaw" class="axis-num">0.00</div></div>
            <div class="axis-cell"><div class="axis-name">Accel X</div><div id="mov-x" class="axis-num">0.00</div></div>
            <div class="axis-cell"><div class="axis-name">Accel Y</div><div id="mov-y" class="axis-num">0.00</div></div>
            <div class="axis-cell"><div class="axis-name">Accel Z</div><div id="mov-z" class="axis-num">0.00</div></div>
          </div>
        </div>
      </section>

      <!-- BUTTONS -->
      <section class="card span-6">
        <div class="card-header">
          <span class="card-title">Tactile Inputs</span>
          <span class="topic-tag">arduino/buttons</span>
        </div>
        <div class="btn-pad">
          <div id="btn-A" class="hw-btn">
            <div class="hw-btn-letter">A</div>
            <div class="hw-btn-state">IDLE</div>
          </div>
          <div id="btn-B" class="hw-btn">
            <div class="hw-btn-letter">B</div>
            <div class="hw-btn-state">IDLE</div>
          </div>
          <div id="btn-C" class="hw-btn">
            <div class="hw-btn-letter">C</div>
            <div class="hw-btn-state">IDLE</div>
          </div>
        </div>
      </section>
    </div>
  </div>

  <script>
    const clamp = (n, min, max) => Math.max(min, Math.min(max, n));

    async function refreshTelemetry() {
      try {
        const res = await fetch('/api/sensors');
        const payload = await res.json();
        const badge = document.getElementById('mqtt-status');
        const statusText = document.getElementById('mqtt-text');

        if (payload.connected) {
          badge.className = 'status-badge online';
          statusText.textContent = 'ONLINE (' + payload.broker + ')';
        } else {
          badge.className = 'status-badge offline';
          statusText.textContent = 'OFFLINE';
        }

        const d = payload.sensors || {};

        // Thermo
        const t = d.thermo || {};
        if (typeof t.temperature === 'number') {
          document.getElementById('temp-val').textContent = t.temperature.toFixed(1);
          document.getElementById('temp-bar').style.width = clamp((t.temperature / 50) * 100, 0, 100) + '%';
        }
        if (typeof t.humidity === 'number') {
          document.getElementById('hum-val').textContent = t.humidity.toFixed(1);
          document.getElementById('hum-bar').style.width = clamp(t.humidity, 0, 100) + '%';
        }

        // Distance
        const distObj = d.distance || {};
        const distVal = distObj.distance_mm ?? distObj.distance ?? distObj.mm ?? distObj.cm;
        if (typeof distVal === 'number') {
          document.getElementById('dist-val').textContent = distVal.toFixed(0);
          document.getElementById('dist-unit').textContent = distObj.cm !== undefined ? 'cm' : 'mm';
          document.getElementById('dist-bar').style.width = clamp((distVal / 2000) * 100, 0, 100) + '%';
        }

        // Knob
        const k = d.knob || {};
        if (typeof k.value === 'number') {
          document.getElementById('knob-val').textContent = k.value;
          document.getElementById('dial-needle').style.transform = `rotate(${k.value * 12}deg)`;
        }
        const pill = document.getElementById('knob-pill');
        if (k.pressed) {
          pill.className = 'pill-state pill-pressed';
          pill.textContent = 'PRESSED';
        } else {
          pill.className = 'pill-state pill-idle';
          pill.textContent = 'RELEASED';
        }

        // Movement
        const m = d.movement || {};
        const fmt = (v) => (typeof v === 'number' ? v.toFixed(2) : '0.00');
        document.getElementById('mov-pitch').textContent = fmt(m.pitch);
        document.getElementById('mov-roll').textContent = fmt(m.roll);
        document.getElementById('mov-yaw').textContent = fmt(m.yaw);
        document.getElementById('mov-x').textContent = fmt(m.x);
        document.getElementById('mov-y').textContent = fmt(m.y);
        document.getElementById('mov-z').textContent = fmt(m.z);
        const pitchOffset = clamp((m.pitch || 0) * 1.5, -35, 35);
        const rollAngle = clamp(m.roll || 0, -90, 90);
        document.getElementById('horizon-disc').style.transform =
          `rotate(${rollAngle}deg) translateY(${pitchOffset}px)`;

        // Buttons
        const b = d.buttons || {};
        ['A', 'B', 'C'].forEach((btn) => {
          const el = document.getElementById('btn-' + btn);
          const active = Boolean(b[btn]);
          el.className = active ? 'hw-btn active' : 'hw-btn';
          el.querySelector('.hw-btn-state').textContent = active ? 'ACTIVE' : 'IDLE';
        });

        document.getElementById('last-sync').textContent = 'Sync: ' + new Date().toLocaleTimeString();
      } catch (err) {
        console.error(err);
      }
    }
    refreshTelemetry();
    setInterval(refreshTelemetry, 1000);
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/api/sensors")
def api_sensors():
    with state_lock:
        snapshot = {k: dict(v) for k, v in sensor_data.items()}
    return jsonify({
        "connected": mqtt_connected,
        "broker": f"{BROKER_HOST}:{BROKER_PORT}",
        "sensors": snapshot,
    })


if __name__ == "__main__":
    start_mqtt()
    app.run(host="0.0.0.0", port=5000, debug=False)
