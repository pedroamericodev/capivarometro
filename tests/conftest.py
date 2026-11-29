"""Shared fixtures: the trained model, the golden dataset and an API test client."""
import csv

import pytest

import config
from app import create_app
from evaluator import Evaluator
from model_loader import ModelLoader
from predictor import Predictor


@pytest.fixture(scope="session")
def predictor():
    return Predictor(ModelLoader(config.MODEL_PATH, config.MODEL_SHA256).load())


@pytest.fixture(scope="session")
def evaluator():
    return Evaluator.from_file(config.GOLDEN_PATH)


@pytest.fixture(scope="session")
def test_game_ids():
    """Ids of the games in the test set, the only ones the API may show."""
    with open(config.GOLDEN_PATH, newline="", encoding="utf-8") as file:
        return {int(row["game_id"]) for row in csv.DictReader(file)}


@pytest.fixture(scope="session")
def client():
    return create_app().test_client()
