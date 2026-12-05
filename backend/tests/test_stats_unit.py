"""Partes puras das estatísticas: tempo ativo de uma condição e intervalos dos gráficos."""

from datetime import UTC, datetime, timedelta

from app.modules.stats.service import active_seconds, bucket_kind, bucket_starts

T0 = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


def test_condition_inactive_all_period() -> None:
    assert active_seconds(False, [], T0, at(60)) == 0


def test_condition_active_since_before_the_period_is_clipped_at_start() -> None:
    assert active_seconds(True, [(at(10), False)], T0, at(60)) == 600


def test_condition_still_active_is_counted_until_end() -> None:
    assert active_seconds(False, [(at(50), True)], T0, at(60)) == 600


def test_repeated_values_do_not_restart_the_interval() -> None:
    changes = [(at(0), True), (at(5), True), (at(10), False), (at(15), False), (at(20), True),
               (at(30), False)]
    assert active_seconds(False, changes, T0, at(60)) == (10 + 10) * 60


def test_empty_or_inverted_period_counts_nothing() -> None:
    assert active_seconds(True, [], at(10), at(10)) == 0
    assert active_seconds(True, [], at(10), at(5)) == 0


def test_bucket_kind_switches_after_48_hours() -> None:
    assert bucket_kind(T0, T0 + timedelta(hours=48)) == "hour"
    assert bucket_kind(T0, T0 + timedelta(hours=48, seconds=1)) == "day"


def test_hour_buckets_cover_the_period_aligned_in_sao_paulo() -> None:
    start = datetime(2026, 12, 5, 12, 30, tzinfo=UTC)  # 09:30 em São Paulo
    starts = bucket_starts(start, start + timedelta(hours=3), "hour")
    assert [s.isoformat() for s in starts] == [
        "2026-12-05T09:00:00-03:00", "2026-12-05T10:00:00-03:00",
        "2026-12-05T11:00:00-03:00", "2026-12-05T12:00:00-03:00"]


def test_day_buckets_start_at_local_midnight() -> None:
    start = datetime(2026, 12, 5, 2, 0, tzinfo=UTC)  # 23:00 do dia 4 em São Paulo
    starts = bucket_starts(start, start + timedelta(days=2), "day")
    assert [s.isoformat() for s in starts] == [
        "2026-12-04T00:00:00-03:00", "2026-12-05T00:00:00-03:00", "2026-12-06T00:00:00-03:00"]
