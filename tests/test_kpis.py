import pandas as pd
import pytest

from energy_pipeline.kpis import daily_summary, evening_peak_share, thermosensitivity


def hourly_day(day: str, consumption: list[float], temperature: float = 10.0) -> pd.DataFrame:
    """24 hours of one local (Paris) day, given as 24 consumption values."""
    local = pd.date_range(day, periods=24, freq="1h", tz="Europe/Paris")
    return pd.DataFrame(
        {
            "timestamp": local.tz_convert("UTC"),
            "consumption_mw": consumption,
            "solar_mw": 100.0,
            "wind_mw": 50.0,
            "hydro_mw": 350.0,
            "thermal_mw": 0.0,
            "temperature_c": temperature,
            "wind_kmh": 10.0,
            "humidity_pct": 60.0,
        }
    )


def test_daily_summary_peak_energy_and_share():
    consumption = [2000.0] * 24
    consumption[19] = 4000.0  # peak at 19:00 local time
    daily = daily_summary(hourly_day("2025-01-15", consumption))

    assert len(daily) == 1
    row = daily.iloc[0]
    assert row["peak_mw"] == 4000.0
    assert row["peak_hour"] == 19
    assert row["energy_gwh"] == pytest.approx(50.0)  # 23 * 2000 + 4000 MWh
    assert row["renewable_share"] == pytest.approx(24 * 500 / 50_000)


# ---------- Exercice A ----------


def test_summer_day_gives_one_row():
    # un jour d'été : à Paris on est en UTC+2
    consumption = [2000.0] * 24
    daily = daily_summary(hourly_day("2025-07-01", consumption))

    # on doit avoir une seule ligne, datée du 1er juillet
    assert len(daily) == 1
    assert str(daily.iloc[0]["date"]) == "2025-07-01"


def test_incomplete_day_is_dropped():
    # on ne garde que les 5 premières heures de la journée
    consumption = [2000.0] * 24
    hourly = hourly_day("2025-01-15", consumption).head(5)
    daily = daily_summary(hourly)

    # 5 heures < 20 heures, donc le jour est enlevé
    assert len(daily) == 0


def test_thermosensitivity_ignores_warm_days():
    # 4 jours inventés : température moyenne et consommation moyenne
    daily = pd.DataFrame(
        {
            "mean_temperature_c": [0.0, 5.0, 10.0, 25.0],
            "mean_mw": [5000.0, 4500.0, 4000.0, 9999.0],
        }
    )
    # 25 °C est au-dessus du seuil de 15 °C, donc ce jour n'est pas utilisé :
    # sur les 3 jours froids, on perd 100 MW à chaque degré gagné
    assert thermosensitivity(daily) == pytest.approx(100.0)


# ---------- Exercice B ----------


def test_evening_peak_share():
    # 4 jours inventés : 2 pics le soir (19h, 20h), 2 pics en journée (8h, 13h)
    daily = pd.DataFrame({"peak_hour": [19, 8, 20, 13]})
    # 2 jours sur 4 ont leur pic le soir
    assert evening_peak_share(daily) == pytest.approx(0.5)
