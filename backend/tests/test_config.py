"""Configuration loading tests."""

from app.config import Settings, get_settings


def test_defaults():
    s = Settings(_env_file=None)
    assert s.backend_port == 8000
    assert s.mqtt_enabled is False
    assert s.influx_enabled is False
    assert s.database_url.startswith("sqlite:///")


def test_env_override(monkeypatch):
    monkeypatch.setenv("BACKEND_PORT", "9999")
    monkeypatch.setenv("MQTT_ENABLED", "true")
    monkeypatch.setenv("MQTT_BROKER", "broker.local")
    s = Settings(_env_file=None)
    assert s.backend_port == 9999
    assert s.mqtt_enabled is True
    assert s.mqtt_broker == "broker.local"


def test_no_secret_defaults_contain_passwords():
    """Defaults must not embed real credentials."""
    s = Settings(_env_file=None)
    assert s.mqtt_password == ""
    assert s.influx_token == ""
