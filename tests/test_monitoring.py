from datetime import UTC, datetime

import pandas as pd

from energy_pipeline.monitoring import completeness, failed_checks, freshness


def hourly(start: str, hours: int) -> pd.DataFrame:
    return pd.DataFrame({"timestamp": pd.date_range(start, periods=hours, freq="1h", tz="UTC")})


def test_freshness_ok_when_recent():
    table = hourly("2026-01-01", 24)  # last row: 1 January, 23:00
    result = freshness(table, now=datetime(2026, 1, 2, 11, 0, tzinfo=UTC))
    assert result["age_hours"] == 12.0
    assert result["ok"]


# ---------- Exercice A ----------


def test_freshness_fails_when_nine_days_old():
    # la dernière ligne est le 1er janvier à 23h
    table = hourly("2026-01-01", 24)
    # on se place 9 jours plus tard, à la même heure
    result = freshness(table, now=datetime(2026, 1, 10, 23, 0, tzinfo=UTC))

    # 9 jours = 216 heures, c'est plus que 72 heures : la donnée est trop vieille
    assert result["age_hours"] == 216.0
    assert not result["ok"]


def test_completeness_counts_two_missing_days():
    # un tableau complet de 40 jours, une ligne par heure
    table = hourly("2026-01-01", 40 * 24)
    # on enlève 2 jours (48 heures) près de la fin : du 5 au 6 février inclus
    start_gap = pd.Timestamp("2026-02-05", tz="UTC")
    end_gap = pd.Timestamp("2026-02-07", tz="UTC")
    with_gap = table[(table["timestamp"] < start_gap) | (table["timestamp"] >= end_gap)]

    result = completeness(with_gap)

    # il manque exactement 48 heures dans les 30 derniers jours
    assert result["missing_hours"] == 48
    assert not result["ok"]


def test_failed_checks_only_for_freshness_not_for_drift():
    # cas 1 : seule la fraîcheur échoue
    only_stale = {
        "freshness": {"ok": False, "age_hours": 200.0},
        "completeness": {"ok": True, "missing_hours": 0},
        "drift": {},
    }
    assert len(failed_checks(only_stale)) == 1

    # cas 2 : seule la dérive est signalée
    only_drift = {
        "freshness": {"ok": True, "age_hours": 10.0},
        "completeness": {"ok": True, "missing_hours": 0},
        "drift": {"temperature_c": {"score": 0.4, "threshold": 0.1, "drifted": True}},
    }
    assert failed_checks(only_drift) == []
