"""Clean each source, then join them into one hourly table."""

import pandas as pd

# The same timestamp can be published several times; the most reviewed version wins.
NATURE_PRIORITY = {
    "Données définitives": 0,
    "Données consolidées": 1,
    "Données temps réel": 2,
}

CONSUMPTION_RENAME = {
    "consommation": "consumption_mw",
    "solaire": "solar_mw",
    "eolien": "wind_mw",
    "hydraulique": "hydro_mw",
    "thermique": "thermal_mw",
}
WEATHER_RENAME = {
    "temperature_2m": "temperature_c",
    "wind_speed_10m": "wind_kmh",
    "relative_humidity_2m": "humidity_pct",
}
HOURLY_COLUMNS = ["timestamp", *CONSUMPTION_RENAME.values(), *WEATHER_RENAME.values()]


def clean_consumption(raw: pd.DataFrame) -> pd.DataFrame:
    """Return one row per UTC hour with the mean power (MW) over that hour."""
    df = raw.copy()
    df["timestamp"] = pd.to_datetime(df["date_heure"], utc=True)
    for column in CONSUMPTION_RENAME:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df["priority"] = df["nature"].map(NATURE_PRIORITY).fillna(len(NATURE_PRIORITY))
    df = df.sort_values(["timestamp", "priority"]).drop_duplicates("timestamp", keep="first")

    df = df.rename(columns=CONSUMPTION_RENAME)
    hourly = (
        df.set_index("timestamp")[list(CONSUMPTION_RENAME.values())]
        .resample("1h")
        .mean()
        .dropna(subset=["consumption_mw"])
        .reset_index()
    )
    return hourly


def clean_weather(raw: pd.DataFrame) -> pd.DataFrame:
    """Return one row per UTC hour with temperature, wind and humidity."""
    # 1. On travaille sur une copie pour ne pas modifier le tableau d'origine
    df = raw.copy()

    # 2. On crée la colonne timestamp à partir de "time", en heure UTC
    df["timestamp"] = pd.to_datetime(df["time"], utc=True)

    # 3. On renomme les colonnes météo avec des noms clairs
    df = df.rename(columns=WEATHER_RENAME)

    # 4. On convertit les 3 colonnes météo en nombres (texte invalide -> NaN)
    for column in WEATHER_RENAME.values():
        df[column] = pd.to_numeric(df[column], errors="coerce")

    # 5. On enlève les lignes sans température
    df = df.dropna(subset=["temperature_c"])

    # 5 bis. On enlève les lignes où la vitesse du vent est négative 
    vent_negatif = df["wind_kmh"] < 0
    df = df[~vent_negatif]

    # 6. On garde une seule ligne par heure
    df = df.drop_duplicates("timestamp")

    # 7. On garde seulement les colonnes utiles, triées par date
    columns = ["timestamp", *WEATHER_RENAME.values()]
    df = df[columns].sort_values("timestamp").reset_index(drop=True)
    return df


def build_hourly_table(consumption: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """Join consumption and weather on the hour. Hours missing on one side are dropped."""
    # On joint les deux tableaux sur la colonne timestamp
    # how="inner" : on garde seulement les heures présentes des deux côtés
    # validate="one_to_one" : erreur si une heure apparaît plusieurs fois d'un côté

    table = consumption.merge(weather, on="timestamp", how="inner", validate="one_to_one")

    # On garde les colonnes dans le bon ordre, triées par date
    table = table[HOURLY_COLUMNS].sort_values("timestamp").reset_index(drop=True)
    return table
