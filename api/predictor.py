"""Turns game situations into the chance of a white win (model and Elo formula)."""
import warnings

import numpy as np

from config import FEATURES, STARTING_MATERIAL


def elo_white_chance(white_rating, black_rating):
    """Expected score of white by the Elo formula."""
    return 1 / (1 + 10 ** ((black_rating - white_rating) / 400))


def build_features(white_rating, black_rating, base_min, increment_s, rated,
                   move_number=0, white_material=STARTING_MATERIAL,
                   black_material=STARTING_MATERIAL):
    """One model input row; the defaults describe the position before the first move."""
    row = {
        "white_rating": white_rating,
        "black_rating": black_rating,
        "rating_diff": white_rating - black_rating,
        "base_min": base_min,
        "increment_s": increment_s,
        "rated": int(rated),
        "move_number": move_number,
        "white_material": white_material,
        "black_material": black_material,
        "material_diff": white_material - black_material,
    }
    return [row[name] for name in FEATURES]


class Predictor:
    """Wraps the trained pipeline and answers with the chance of a white win."""

    WHITE_CLASS = 1

    def __init__(self, model):
        if tuple(model[-1].feature_names_in_) != FEATURES:
            raise ValueError("model was trained with a different feature list")
        self._model = model
        self._white_column = list(model.classes_).index(self.WHITE_CLASS)

    def white_chances(self, rows):
        """Chance of a white win for each feature row."""
        if not rows:
            return []
        with warnings.catch_warnings():
            # Rows are plain lists in the FEATURES order, checked in __init__.
            warnings.filterwarnings("ignore", message="X does not have valid feature names")
            probabilities = self._model.predict_proba(np.asarray(rows, dtype=float))
        return [float(p) for p in probabilities[:, self._white_column]]

    def white_chance(self, row):
        """Chance of a white win for a single feature row."""
        return self.white_chances([row])[0]
