"""Real games of the test set, the only ones the app is allowed to show."""
import csv
from dataclasses import dataclass


@dataclass(frozen=True)
class Game:
    """A finished game, without any player identification."""

    game_id: int
    white_rating: int
    black_rating: int
    base_min: int
    increment_s: int
    rated: bool
    victory_status: str
    white_won: bool
    moves: tuple

    @property
    def time_control(self):
        """Time control in the usual "minutes+increment" notation."""
        return f"{self.base_min}+{self.increment_s}"

    @property
    def winner(self):
        """Colour of the winner."""
        return "white" if self.white_won else "black"


class GameRepository:
    """Keeps the test-set games in memory and searches them by rating."""

    def __init__(self, games):
        self._games = {game.game_id: game for game in games}

    @classmethod
    def from_files(cls, golden_path, games_path):
        """Loads from the dataset only the games listed in the golden (test) file."""
        with open(golden_path, newline="", encoding="utf-8") as file:
            test_ids = {int(row["game_id"]) for row in csv.DictReader(file)}
        with open(games_path, newline="", encoding="utf-8") as file:
            games = [cls._to_game(row) for row in csv.DictReader(file)
                     if int(row["game_id"]) in test_ids]
        return cls(games)

    @staticmethod
    def _to_game(row):
        base_min, increment_s = row["increment_code"].split("+")
        return Game(
            game_id=int(row["game_id"]),
            white_rating=int(row["white_rating"]),
            black_rating=int(row["black_rating"]),
            base_min=int(base_min),
            increment_s=int(increment_s),
            rated=row["rated"].upper() == "TRUE",
            victory_status=row["victory_status"],
            white_won=row["winner"] == "white",
            moves=tuple(row["moves"].split()),
        )

    def all(self):
        """Every game of the test set."""
        return list(self._games.values())

    def get(self, game_id):
        """The game with this id, or None when it is not in the test set."""
        return self._games.get(game_id)

    def similar(self, white_rating, black_rating, window):
        """Games whose two ratings are within `window` points, closest first."""
        def distance(game):
            return (abs(game.white_rating - white_rating)
                    + abs(game.black_rating - black_rating))

        matches = [game for game in self._games.values()
                   if abs(game.white_rating - white_rating) <= window
                   and abs(game.black_rating - black_rating) <= window]
        return sorted(matches, key=lambda game: (distance(game), game.game_id))
