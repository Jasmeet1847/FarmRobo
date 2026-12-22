import json

import pytest

from rover.telemetry import TelemetryStore


def test_telemetry_writes_json_and_reads_legacy_literals(tmp_path):
    store = TelemetryStore(str(tmp_path / "telemetry.sqlite"))
    store.record_reading("test", {"active": False, "value": 1.25})
    store.conn.execute(
        "INSERT INTO readings(source, payload, created_at) VALUES(?, ?, ?)",
        ("legacy", "{'active': True, 'value': None}", 1.0),
    )
    store.conn.commit()

    history = store.history()

    assert history["readings"][0]["payload"] == {"active": True, "value": None}
    assert history["readings"][1]["payload"] == {"active": False, "value": 1.25}
    assert json.loads(store.conn.execute("SELECT payload FROM readings WHERE source='test'").fetchone()[0]) == {
        "active": False,
        "value": 1.25,
    }
    store.close()


def test_telemetry_rejects_non_literal_legacy_payload():
    with pytest.raises(ValueError, match="neither valid JSON nor a legacy literal"):
        TelemetryStore._decode_payload("__import__('os').system('echo unsafe')")


def test_telemetry_rejects_nonstandard_json_numbers():
    with pytest.raises(ValueError, match="Invalid JSON numeric constant"):
        TelemetryStore._decode_payload('{"value": NaN}')
