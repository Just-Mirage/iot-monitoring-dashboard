import json
from app import app, handle_mqtt_payload, telemetry_state


def test_valid_sensor_payload():
    handle_mqtt_payload('arduino/thermo', json.dumps({'temperature': 24.5, 'humidity': 41.0}).encode('utf-8'))
    assert telemetry_state['sensors']['thermo']['data'] == {'temperature': 24.5, 'humidity': 41.0}
    assert telemetry_state['sensors']['thermo']['updated'] is not None


def test_malformed_json_ignored():
    before = dict(telemetry_state['sensors']['knob']['data'])
    handle_mqtt_payload('arduino/knob', b'{broken_json')
    assert telemetry_state['sensors']['knob']['data'] == before


def test_unsupported_topic_ignored():
    handle_mqtt_payload('arduino/unknown_sensor', b'{"val": 123}')
    assert 'unknown_sensor' not in telemetry_state['sensors']


def test_flask_endpoints():
    client = app.test_client()
    res_index = client.get('/')
    assert res_index.status_code == 200

    res_health = client.get('/health')
    assert res_health.status_code == 200
    assert res_health.get_json() == {'status': 'ok'}

    res_api = client.get('/api/sensors')
    assert res_api.status_code == 200
    body = res_api.get_json()
    assert 'connected' in body
    assert set(body['sensors'].keys()) == {'thermo', 'distance', 'knob', 'movement', 'buttons'}