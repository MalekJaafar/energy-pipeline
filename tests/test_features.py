import pandas as pd
import pytest

from energy_pipeline.features import build_daily_features, make_target, time_split


def small_daily_table() -> pd.DataFrame:
    """30 invented days from 1 January: consumption rises by 10 MW per day from 3000."""
    # 30 dates qui se suivent, à partir du 1er janvier 2025
    dates = pd.date_range("2025-01-01", periods=30, freq="D").date
    # 3000, 3010, 3020, ... : on ajoute 10 MW chaque jour
    consumption = [3000.0 + 10 * day for day in range(30)]
    return pd.DataFrame(
        {
            "date": dates,
            "mean_mw": consumption,
            "mean_temperature_c": 10.0,
        }
    )


def test_first_row_and_lags():
    table = build_daily_features(small_daily_table())
    first = table.iloc[0]

    # les 7 premiers jours n'ont pas de "il y a 7 jours", donc on commence le 8 janvier
    assert str(first["date"]) == "2025-01-08"
    # hier = 7 janvier = 3000 + 6 * 10
    assert first["mean_mw_lag1"] == 3060.0
    # il y a 7 jours = 1er janvier = 3000
    assert first["mean_mw_lag7"] == 3000.0


def test_time_split_keeps_the_past_for_training():
    table = build_daily_features(small_daily_table())
    train, test = time_split(table, test_days=5)

    # tous les jours d'entraînement sont avant tous les jours de test
    assert train["date"].max() < test["date"].min()
    # et on a bien 5 jours de test
    assert len(test) == 5


def test_make_target_refuses_a_test_with_one_class():
    table = build_daily_features(small_daily_table())
    train, test = time_split(table, test_days=5)

    # la consommation monte tous les jours : les 5 derniers jours sont
    # tous au-dessus du seuil, donc le test ne contient que des 1
    with pytest.raises(ValueError):
        make_target(train, test)
