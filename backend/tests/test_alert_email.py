"""O alerta traz toda a informação exigida (FT-001, CA-4)."""

from datetime import UTC, datetime

from app.modules.notifications.email import AlertContent, build_alert


def content(**overrides) -> AlertContent:
    base = dict(device_id="central-01", incident_id=7, kind="opened", trigger_zone=1,
                incident_zones=[1], zone_state="AL_NORMAL", central_state="ARMADA",
                degraded=False, reason="debug_button", test=True,
                occurred_at=datetime(2026, 12, 3, 17, 5, 12, tzinfo=UTC))
    return AlertContent(**base | overrides)


def test_alert_contains_required_fields() -> None:
    subject, body = build_alert(content(), "America/Sao_Paulo")
    assert subject.startswith("[TESTE] ALARME central-01")
    assert "Zona 1" in subject
    for expected in ("central-01", "Z1 — presença", "03/12/2026 14:05:12", "AL_NORMAL",
                     "ARMADA", "Modo degradado:    não", "debug_button", "Evento de teste:   SIM"):
        assert expected in body


def test_real_alarm_has_no_test_tag_and_lists_all_zones() -> None:
    subject, body = build_alert(
        content(test=False, kind="zone_added", trigger_zone=3, incident_zones=[1, 3],
                degraded=True), "America/Sao_Paulo")
    assert "TESTE" not in subject
    assert "Nova zona violada" in subject
    assert "Z1 —" in body and "Z3 —" in body
    assert "Modo degradado:    SIM" in body
