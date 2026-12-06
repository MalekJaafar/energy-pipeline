import pandas as pd
import pandera.errors
import pytest

from energy_pipeline.validate import validate_hourly


def small_hourly_table():
    """Un petit tableau horaire correct, avec 2 heures."""
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2025-01-01", periods=2, freq="1h", tz="UTC"),
            "consumption_mw": [3000.0, 3200.0],
            "solar_mw": [0.0, 0.0],
            "wind_mw": [10.0, 12.0],
            "hydro_mw": [500.0, -20.0],
            "thermal_mw": [90.0, 95.0],
            "temperature_c": [8.5, 8.0],
            "wind_kmh": [12.0, 15.0],
            "humidity_pct": [70.0, 72.0],
        }
    )


def test_validate_hourly_accepts_a_correct_table():
    table = small_hourly_table()
    # Aucune erreur ne doit être levée
    validate_hourly(table)


def test_validate_hourly_rejects_negative_consumption():
    table = small_hourly_table()

    # On met une consommation négative, impossible
    table.loc[0, "consumption_mw"] = -40.0
    with pytest.raises(pandera.errors.SchemaErrors):
        validate_hourly(table)
