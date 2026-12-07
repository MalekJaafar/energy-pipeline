import pandas as pd

from energy_pipeline.transform import clean_consumption, clean_weather


def raw_consumption(rows):
    """rows: list of (date_heure, nature, consommation)."""
    df = pd.DataFrame(rows, columns=["date_heure", "nature", "consommation"])
    for column in ["thermique", "eolien", "solaire", "hydraulique"]:
        df[column] = 10
    return df


def test_clean_consumption_averages_within_the_hour():
    raw = raw_consumption(
        [
            ("2025-01-01T00:00:00+00:00", "Données définitives", 3000),
            ("2025-01-01T00:30:00+00:00", "Données définitives", 4000),
        ]
    )
    assert clean_consumption(raw).loc[0, "consumption_mw"] == 3500.0


def test_clean_consumption_prefers_consolidated():
    raw = raw_consumption(
        [
            ("2025-01-01T00:00:00+00:00", "Données temps réel", 9999),
            ("2025-01-01T00:00:00+00:00", "Données consolidées", 3000),
        ]
    )
    result = clean_consumption(raw)

    assert len(result) == 1
    assert result.loc[0, "consumption_mw"] == 3000.0


def test_clean_consumption_converts_text_numbers():
    raw = raw_consumption(
        [
            ("2025-01-01T00:00:00+00:00", "Données définitives", "3000"),
        ]
    )
    assert clean_consumption(raw).loc[0, "consumption_mw"] == 3000.0


def test_clean_consumption_daylight_saving_day_has_24_hours():
    times = pd.date_range("2025-03-30T00:00", "2025-03-30T23:30", freq="30min", tz="UTC")
    rows = [(t.isoformat(), "Données définitives", 3000) for t in times]
    raw = raw_consumption(rows)
    result = clean_consumption(raw)
    assert result["timestamp"].nunique() == 24


def test_clean_weather_drops_negative_wind():
    # Deux heures de météo : la première a un vent négatif
    raw = pd.DataFrame(
        {
            "time": ["2025-01-01T00:00", "2025-01-01T01:00"],
            "temperature_2m": [10.0, 11.0],
            "wind_speed_10m": [-5.0, 20.0],
            "relative_humidity_2m": [80, 75],
        }
    )
    clean = clean_weather(raw)

    # Il ne doit rester qu'une seule ligne : celle avec un vent de 20 km/h
    assert len(clean) == 1
    assert clean.loc[0, "wind_kmh"] == 20.0
