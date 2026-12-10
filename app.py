import json
import threading
import time
from flask import Flask, jsonify, render_template_string
import paho.mqtt.client as mqtt

app = Flask(__name__)
data_lock = threading.Lock()

BROKER_HOST = '192.168.232.253'
BROKER_PORT = 1883
TOPICS = (
    'arduino/thermo',
    'arduino/distance',
    'arduino/knob',
    'arduino/movement',
    'arduino/buttons',
)

telemetry_state = {
    'connected': False,
    'broker': f'{BROKER_HOST}:{BROKER_PORT}',
    'sensors': {
        'thermo': {'data': {}, 'updated': None},
        'distance': {'data': {}, 'updated': None},
        'knob': {'data': {}, 'updated': None},
        'movement': {'data': {}, 'updated': None},
        'buttons': {'data': {}, 'updated': None},
    },
}


def handle_mqtt_payload(topic: str, raw_bytes: bytes) -> None:
    if not topic.startswith('arduino/'):
        return
    sensor_key = topic.split('/', 1)[1]
    if sensor_key not in telemetry_state['sensors']:
        return
    try:
        parsed = json.loads(raw_bytes.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return
    if not isinstance(parsed, dict):
        return

    with data_lock:
        telemetry_state['sensors'][sensor_key]['data'] = parsed
        telemetry_state['sensors'][sensor_key]['updated'] = round(time.time(), 2)


def _on_connect(client, userdata, flags, reason_code, properties):
    is_ok = (reason_code == 0)
    with data_lock:
        telemetry_state['connected'] = is_ok
    if is_ok:
        for t in TOPICS:
            client.subscribe(t)


def _on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    with data_lock:
        telemetry_state['connected'] = False


def _on_message(client, userdata, msg):
    handle_mqtt_payload(msg.topic, msg.payload)


def init_mqtt_client():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = _on_connect
    client.on_disconnect = _on_disconnect
    client.on_message = _on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.connect_async(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_start()
    return client


HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Arduino Telemetry Monitor</title>
    <style>
        body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }
        header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; border-bottom: 1px solid #1e293b; padding-bottom: 12px; }
        h1 { margin: 0; font-size: 22px; color: #38bdf8; }
        .badge { padding: 6px 12px; border-radius: 999px; font-weight: 600; font-size: 13px; background: #7f1d1d; color: #fecaca; }
        .badge.online { background: #14532d; color: #bbf7d0; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
        .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }
        .card h2 { margin: 0 0 10px 0; font-size: 16px; text-transform: uppercase; letter-spacing: 0.05em; color: #94a3b8; }
        pre { margin: 0; font-size: 14px; color: #f8fafc; overflow-x: auto; }
    </style>
</head>
<body>
    <header>
        <h1>Arduino Telemetry Monitor v2</h1>
        <span id="mqtt-badge" class="badge">OFFLINE</span>
    </header>
    <div class="grid">
        <div class="card"><h2>Thermo</h2><pre id="card-thermo">{}</pre></div>
        <div class="card"><h2>Distance</h2><pre id="card-distance">{}</pre></div>
        <div class="card"><h2>Knob</h2><pre id="card-knob">{}</pre></div>
        <div class="card"><h2>Movement</h2><pre id="card-movement">{}</pre></div>
        <div class="card"><h2>Buttons</h2><pre id="card-buttons">{}</pre></div>
    </div>
    <script>
        async function refreshTelemetry() {
            try {
                const res = await fetch('/api/sensors');
                const payload = await res.json();
                const badge = document.getElementById('mqtt-badge');
                if (payload.connected) {
                    badge.textContent = 'ONLINE (' + payload.broker + ')';
                    badge.classList.add('online');
                } else {
                    badge.textContent = 'OFFLINE';
                    badge.classList.remove('online');
                }
                for (const key of ['thermo', 'distance', 'knob', 'movement', 'buttons']) {
                    document.getElementById('card-' + key).textContent =
                        JSON.stringify(payload.sensors[key].data, null, 2);
                }
            } catch (e) {}
        }
        refreshTelemetry();
        setInterval(refreshTelemetry, 1000);
    </script>
</body>
</html>
'''


@app.route('/')
def dashboard():
    return render_template_string(HTML_TEMPLATE)


@app.route('/api/sensors')
def get_sensors():
    with data_lock:
        return jsonify(telemetry_state)


@app.route('/health')
def health():
    return jsonify({'status': 'ok'}), 200


if __name__ == '__main__':
    init_mqtt_client()
    app.run(host='0.0.0.0', port=5000)