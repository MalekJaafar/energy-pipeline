import matplotlib.pyplot as plt
import mlflow
import pandas as pd

from energy_pipeline import features
from energy_pipeline.train import CLUSTERING_NAME, TRACKING_URI, load_hourly

mlflow.set_tracking_uri(TRACKING_URI)

# on prépare les profils : une ligne par jour, 24 colonnes h00..h23
profiles = features.daily_profiles(load_hourly())
dates = pd.to_datetime(profiles.index)


def describe(model, title, file_name):
    """Affiche les tableaux croisés et dessine le profil moyen de chaque groupe."""
    # le numéro de groupe de chaque jour
    labels = pd.Series(model.predict(profiles), index=dates, name="cluster")

    # combien de jours de chaque groupe, mois par mois
    print(title)
    print(pd.crosstab(labels.index.month, labels, rownames=["month"]))
    # combien de jours de chaque groupe, en semaine et le week-end
    weekend = pd.Series(labels.index.dayofweek >= 5, index=dates, name="weekend")
    print(pd.crosstab(weekend, labels))

    # le profil moyen de chaque groupe : 24 points
    mean_profiles = profiles.groupby(labels.values).mean()
    mean_profiles.T.plot(marker="o", figsize=(9, 4))
    plt.title(title)
    plt.xlabel("hour")

    plt.ylabel("consumption / mean of the day")
    plt.savefig(file_name)
    plt.close()


# 1. le modèle enregistré (k = 2)
model_k2 = mlflow.sklearn.load_model(f"models:/{CLUSTERING_NAME}/latest")
describe(model_k2, "k = 2 (registered model)", "reports/clusters_k2.png")

# 2. le modèle à 4 groupes : on cherche le dernier run qui s'appelle kmeans_k4
runs = mlflow.search_runs(
    experiment_names=["daily-profiles"],
    filter_string="tags.mlflow.runName = 'kmeans_k4'",
    order_by=["start_time DESC"],
)
run_id_k4 = runs.iloc[0]["run_id"]
model_k4 = mlflow.sklearn.load_model(f"runs:/{run_id_k4}/model")
describe(model_k4, "k = 4", "reports/clusters_k4.png")
