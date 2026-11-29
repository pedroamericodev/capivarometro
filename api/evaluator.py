"""Measures a model against the golden dataset (test-set snapshots with the real result)."""
import csv

from config import FEATURES


class Evaluator:
    """Compares the predictions of a predictor with the real results."""

    def __init__(self, rows):
        self._rows = rows

    @classmethod
    def from_file(cls, golden_path):
        """Loads the golden dataset: one row per snapshot, features plus target."""
        with open(golden_path, newline="", encoding="utf-8") as file:
            return cls(list(csv.DictReader(file)))

    def accuracy(self, predictor, move_number=None):
        """Share of snapshots whose winner the predictor gets right.

        With `move_number`, only the snapshots taken at that move are used.
        """
        rows = [row for row in self._rows
                if move_number is None or int(row["move_number"]) == move_number]
        chances = predictor.white_chances(
            [[float(row[name]) for name in FEATURES] for row in rows])
        hits = sum((chance >= 0.5) == (row["target"] == "1")
                   for chance, row in zip(chances, rows))
        return hits / len(rows)

    def approves(self, predictor, minimum_accuracy):
        """True when the predictor reaches the minimum accuracy required to ship."""
        return self.accuracy(predictor) >= minimum_accuracy
