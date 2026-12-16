# energy-pipeline
![tests](https://github.com/MalekJaafar/energy-pipeline/actions/workflows/tests.yml/badge.svg)


Ce projet nettoie les données de consommation électrique de la région Provence-Alpes-Côte d'Azur et la météo de Marseille, puis les réunit dans un seul tableau avec une ligne par heure.

## D'où viennent les données

Une copie figée des deux fichiers se trouve dans `data/frozen/`. Elle ne change pas, ce qui permet à tout le monde d'obtenir les mêmes résultats.

| Fichier | Contenu | Source |
| `consumption_paca.csv` | Consommation et production d'électricité en PACA, toutes les 15 ou 30 minutes, depuis novembre 2024 (en MW) | ODRÉ, données régionales éCO2mix |
| `weather_marseille.csv` | Température, vitesse du vent et humidité à Marseille, toutes les heures | Open-Meteo |

## Installation

Il faut Python 3.11 ou plus récent, et Git.

Avec uv (conseillé) :

```
git clone https://github.com/MalekJaafar/energy-pipeline
cd energy-pipeline
uv sync
uv run python check_setup.py
```

`uv sync` crée l'environnement du projet et installe les packages listés dans `pyproject.toml`, aux versions enregistrées dans `uv.lock`.

Avec conda :

```
git clone https://github.com/MalekJaafar/energy-pipeline
cd energy-pipeline
conda create -n mlops python=3.12 -y
conda activate mlops
python -m pip install --upgrade pip
pip install -e . --group dev
python check_setup.py
```

Si tout est bien installé, la dernière commande se termine par `All good. You are ready for TP1.` Si une ligne affiche `[FAIL]`, la ligne juste en dessous explique quoi faire.

## Réglages

Les chemins et les constantes (dossier des données, code de la région, coordonnées de Marseille) sont dans `config.toml`. Pour lire les données depuis un autre dossier sans toucher au fichier, il suffit de définir la variable d'environnement `DATA_DIR`.

## Le pipeline

Toute la chaîne se lance avec une seule commande :
```
ingest -> validate -> transform -> validate -> save
```

Le pipeline récupère les données, vérifie la consommation brute, nettoie et joint les deux sources, revérifie le tableau final, puis l'enregistre dans `data/processed/energy_hourly.parquet`. Si une vérification échoue, rien n'est enregistré et la commande s'arrête avec une erreur.

À partir de la copie figée :

```
uv run python -m energy_pipeline.pipeline --source frozen
```

À partir des API ODRÉ et Open-Meteo, sur les 10 derniers jours :

```
uv run python -m energy_pipeline.pipeline --source api --days 10
```

On peut relancer le pipeline autant de fois qu'on veut : une heure déjà présente dans le fichier est remplacée par sa version la plus récente, jamais ajoutée en double.


## Utilisation

```python
import pandas as pd
from energy_pipeline.config import load_config
from energy_pipeline.transform import clean_consumption, clean_weather, build_hourly_table

config = load_config()
consommation = clean_consumption(
    pd.read_csv(config.data_dir / "frozen" / "consumption_paca.csv", sep=";")
)
meteo = clean_weather(pd.read_csv(config.data_dir / "frozen" / "weather_marseille.csv"))
tableau = build_hourly_table(consommation, meteo)
```

Sur les données figées, `tableau` contient 18190 lignes et 9 colonnes.

## Lancer les tests

```
uv run pytest
uv run ruff check
```

`pytest` vérifie les règles de nettoyage sur de petits tableaux faits à la main. `ruff` repère les erreurs courantes dans le code. Avec conda, on active l'environnement et on tape les mêmes commandes sans `uv run`.

## Colonnes du tableau final

Toutes les heures sont en UTC, ce qui évite les trous et les doublons au moment des changements d'heure.

| Colonne | Ce qu'elle contient | Unité |
|---|---|---|
| `timestamp` | Début de l'heure | date et heure UTC |
| `consumption_mw` | Consommation électrique moyenne sur l'heure | MW |
| `solar_mw` | Production solaire moyenne | MW |
| `wind_mw` | Production éolienne moyenne | MW |
| `hydro_mw` | Production hydraulique moyenne | MW |
| `thermal_mw` | Production thermique moyenne | MW |
| `temperature_c` | Température de l'air à 2 m | °C |
| `wind_kmh` | Vitesse du vent à 10 m | km/h |
| `humidity_pct` | Humidité relative à 2 m | % |

## Automation

Deux workflows GitHub Actions tournent automatiquement (fichiers dans `.github/workflows/`) :

- **tests** (`tests.yml`) : à chaque push et à chaque pull request, GitHub installe le projet avec `uv sync --locked`, puis lance `ruff check`, `ruff format --check` et `pytest`. Le badge en haut de ce README montre le résultat du dernier run.
- **refresh data** (`refresh.yml`) : tous les jours à 05:17 UTC (6 h 17 à Paris en hiver), GitHub lance le pipeline sur les 10 derniers jours depuis les API. Si le tableau `data/processed/energy_hourly.parquet` a changé, il est commité par `github-actions[bot]`. On peut aussi le lancer à la main avec le bouton *Run workflow*.

Les résultats se trouvent dans l'onglet **Actions** du dépôt. En cas d'échec, GitHub envoie un e-mail.

## Application

L'application montre les indicateurs, la prédiction des jours de forte demande, les types de journées et le suivi des données.

Pour la lancer, depuis la racine du projet :

```
uv run streamlit run app/streamlit_app.py
```

Elle s'ouvre dans le navigateur à l'adresse http://localhost:8501. Pour l'arrêter : Ctrl + C dans le terminal.

Les modèles utilisés sont dans `models/`. Pour les mettre à jour après un nouvel entraînement :

```
uv run python -m energy_pipeline.export_models

```

## Monitoring

Chaque matin, après le rafraîchissement, le workflow `refresh data` vérifie les données avec `python -m energy_pipeline.monitoring --check` :

- **Fraîcheur** : la dernière ligne doit avoir moins de **72 heures**.
- **Complétude** : il doit manquer au plus **2 % des heures** sur les 30 derniers jours.
- **Dérive** : les 30 derniers jours sont comparés aux mêmes jours de l'année précédente (distance de Wasserstein, seuil 0,1). La dérive est signalée dans `reports/monitoring.json` et dans l'onglet Monitoring de l'application, mais elle ne bloque pas le workflow.

**Un run rouge** veut dire que les données sont trop vieilles ou incomplètes : le rafraîchissement est cassé (API indisponible, trou dans les données…). Il faut lire la ligne `CHECK FAILED` du run, puis relancer le workflow ou combler le trou. La page Evidently complète est disponible dans les *Artifacts* du run, pendant 14 jours.