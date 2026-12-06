"""Check the data before it is used and before it is saved."""

import pandas as pd
import pandera.pandas as pa

RAW_CONSUMPTION_SCHEMA = pa.DataFrameSchema(
    {
        "date_heure": pa.Column(str, nullable=False),
        "nature": pa.Column(
            str,
            pa.Check.isin(["Données définitives", "Données consolidées", "Données temps réel"]),
        ),
        # coerce=True: the API sometimes sends numbers as text ("28").
        "consommation": pa.Column(float, pa.Check.in_range(500, 15000), coerce=True),
        "solaire": pa.Column(float, pa.Check.ge(0), coerce=True, nullable=True),
        "eolien": pa.Column(float, pa.Check.ge(0), coerce=True, nullable=True),
        "hydraulique": pa.Column(float, coerce=True, nullable=True),
        "thermique": pa.Column(float, pa.Check.ge(0), coerce=True, nullable=True),
    },
    strict=False,  # other columns are allowed
)

HOURLY_SCHEMA = pa.DataFrameSchema(
    {
        # No fixed dtype here: pandas stores dates with different precisions depending on
        # its version. What matters is that timestamps are in UTC, unique and never missing.
        "timestamp": pa.Column(
            checks=pa.Check(lambda s: str(s.dt.tz) == "UTC", error="timestamps are in UTC"),
            unique=True,
            nullable=False,
        ),
        "consumption_mw": pa.Column(float, pa.Check.in_range(500, 15000)),
        # Exercice A : les sept autres colonnes
        # Productions : nombres positifs ou nuls, valeur manquante autorisée
        "solar_mw": pa.Column(float, pa.Check.ge(0), nullable=True),
        "wind_mw": pa.Column(float, pa.Check.ge(0), nullable=True),
        "thermal_mw": pa.Column(float, pa.Check.ge(0), nullable=True),
        # Hydraulique : peut être négatif (pompage), valeur manquante autorisée
        "hydro_mw": pa.Column(float, nullable=True),
        # Météo : chaque valeur doit rester dans une plage réaliste
        "temperature_c": pa.Column(float, pa.Check.in_range(-25, 50)),
        "wind_kmh": pa.Column(float, pa.Check.in_range(0, 250)),
        # coerce=True car le fichier stocke l'humidité en nombres entiers
        "humidity_pct": pa.Column(float, pa.Check.in_range(0, 100), coerce=True),
    },
    strict=True,  # toute colonne non décrite est refusée
    checks=pa.Check(lambda df: df["timestamp"].is_monotonic_increasing, error="timestamps sorted"),
)


def validate_consumption(df: pd.DataFrame) -> pd.DataFrame:
    """Check the raw consumption data. lazy=True reports every problem, not only the first."""
    return RAW_CONSUMPTION_SCHEMA.validate(df, lazy=True)


def validate_hourly(df: pd.DataFrame) -> pd.DataFrame:
    """Check the final hourly table before it is written to disk."""
    return HOURLY_SCHEMA.validate(df, lazy=True)
