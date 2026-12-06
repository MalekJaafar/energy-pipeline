import shutil
from pathlib import Path

import pandas as pd
import pytest
import requests

from energy_pipeline import pipeline

FROZEN = Path(__file__).resolve().parents[1] / "data" / "frozen"


@pytest.fixture
def no_internet(monkeypatch):
    def refuse(*args, **kwargs):
        raise requests.ConnectionError("no internet in this test")

    monkeypatch.setattr(requests, "get", refuse)


def data_dir_with_frozen_copy(folder: Path) -> Path:
    shutil.copytree(FROZEN, folder / "frozen")
    return folder


def test_pipeline_frozen_runs_offline(tmp_path, no_internet):
    output = pipeline.run("frozen", data_dir_with_frozen_copy(tmp_path))
    table = pd.read_parquet(output)
    assert len(table) > 10_000
    assert table["consumption_mw"].notna().all()


def test_pipeline_is_idempotent(tmp_path, no_internet):
    data_dir = data_dir_with_frozen_copy(tmp_path)
    first = pd.read_parquet(pipeline.run("frozen", data_dir))
    second = pd.read_parquet(pipeline.run("frozen", data_dir))
    assert len(second) == len(first)
    assert second["timestamp"].is_unique


def test_pipeline_works_in_path_with_spaces_and_accents(tmp_path, no_internet):
    # On crée un dossier avec des espaces et un accent dans le nom
    folder = tmp_path / "Mes données 2026"
    folder.mkdir()
    output = pipeline.run("frozen", data_dir_with_frozen_copy(folder))
    table = pd.read_parquet(output)
    assert len(table) > 10_000
    assert table["consumption_mw"].notna().all()


def test_main_exits_with_code_1_on_invalid_data(tmp_path, monkeypatch, no_internet):
    # On copie les données figées dans le dossier temporaire
    data_dir = data_dir_with_frozen_copy(tmp_path)

    # On abîme une valeur de consommation dans la copie
    file = data_dir / "frozen" / "consumption_paca.csv"
    raw = pd.read_csv(file, sep=";")
    raw.loc[0, "consommation"] = -40
    raw.to_csv(file, sep=";", index=False)

    # On dit au pipeline d'utiliser ce dossier, et on simule la ligne de commande
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setattr("sys.argv", ["pipeline", "--source", "frozen"])

    # Le programme doit s'arrêter avec le code 1
    with pytest.raises(SystemExit) as stop:
        pipeline.main()
    assert stop.value.code == 1

    # Et aucun fichier ne doit avoir été écrit
    assert not (data_dir / "processed" / pipeline.OUTPUT_NAME).exists()
