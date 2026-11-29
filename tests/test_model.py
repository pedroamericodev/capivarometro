"""Quality gate of the model: a model below the minimum accuracy must not ship."""
import shutil

import pytest

import config
from model_loader import ModelIntegrityError, ModelLoader
from predictor import build_features

# The exported model reaches 68.7% on the golden dataset (notebook, section 12).
# The limits sit just below what it achieves, so a worse retrained model fails.
MINIMUM_ACCURACY = 0.67
MINIMUM_ACCURACY_BEFORE_GAME = 0.63
MINIMUM_ACCURACY_AT_MOVE_40 = 0.76


class AlwaysWhite:
    """A useless model: says white wins every game."""

    def white_chances(self, rows):
        return [1.0 for _ in rows]


def test_accuracy_on_golden_dataset_meets_minimum(predictor, evaluator):
    assert evaluator.accuracy(predictor) >= MINIMUM_ACCURACY


def test_accuracy_before_the_first_move_meets_minimum(predictor, evaluator):
    assert evaluator.accuracy(predictor, move_number=0) >= MINIMUM_ACCURACY_BEFORE_GAME


def test_accuracy_grows_as_the_game_advances(predictor, evaluator):
    at_move_40 = evaluator.accuracy(predictor, move_number=40)
    assert at_move_40 >= MINIMUM_ACCURACY_AT_MOVE_40
    assert at_move_40 > evaluator.accuracy(predictor, move_number=0)


def test_trained_model_is_approved(predictor, evaluator):
    assert evaluator.approves(predictor, MINIMUM_ACCURACY)


def test_bad_model_is_rejected(evaluator):
    assert not evaluator.approves(AlwaysWhite(), MINIMUM_ACCURACY)


def test_chance_is_a_probability(predictor):
    chance = predictor.white_chance(build_features(1500, 1500, 10, 0, True))
    assert 0 <= chance <= 1


def test_higher_rated_side_is_the_favourite(predictor):
    white_favourite = predictor.white_chance(build_features(2000, 1400, 10, 0, True))
    black_favourite = predictor.white_chance(build_features(1400, 2000, 10, 0, True))
    assert white_favourite > 0.5 > black_favourite


def test_losing_material_lowers_the_chance(predictor):
    even = predictor.white_chance(build_features(1500, 1500, 10, 0, True, move_number=20))
    queen_down = predictor.white_chance(build_features(
        1500, 1500, 10, 0, True, move_number=20, white_material=30, black_material=39))
    assert queen_down < even


def test_model_file_matches_the_registered_hash():
    assert ModelLoader(config.MODEL_PATH, config.MODEL_SHA256).load() is not None


def test_tampered_model_file_is_refused(tmp_path):
    tampered = tmp_path / "model.pkl"
    shutil.copy(config.MODEL_PATH, tampered)
    with open(tampered, "ab") as file:
        file.write(b"\x00")
    with pytest.raises(ModelIntegrityError):
        ModelLoader(tampered, config.MODEL_SHA256).load()
