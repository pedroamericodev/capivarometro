"""Request and response formats of the API (validated by pydantic)."""
from typing import List, Optional

from pydantic import BaseModel, Field

from config import (BASE_MIN_MAX, BASE_MIN_MIN, INCREMENT_MAX, INCREMENT_MIN, RATING_MAX,
                    RATING_MIN)


def rating_field():
    """A player rating inside the range covered by the training data."""
    return Field(..., ge=RATING_MIN, le=RATING_MAX, description="Rating do jogador")


class PredictBody(BaseModel):
    """Situation before the first move."""

    white_rating: int = rating_field()
    black_rating: int = rating_field()
    base_min: int = Field(..., ge=BASE_MIN_MIN, le=BASE_MIN_MAX,
                          description="Minutos iniciais do relógio")
    increment_s: int = Field(..., ge=INCREMENT_MIN, le=INCREMENT_MAX,
                             description="Segundos de incremento por lance")
    rated: bool = Field(True, description="Se a partida vale rating")


class SimilarQuery(BaseModel):
    """Ratings used to look for similar real games."""

    white_rating: int = rating_field()
    black_rating: int = rating_field()


class GamePath(BaseModel):
    """Identifies one game of the test set."""

    game_id: int = Field(..., ge=1, description="Código da partida no conjunto de teste")


class Chances(BaseModel):
    """Chance of each side winning; the two add up to 1."""

    white: float
    black: float


class PredictResponse(BaseModel):
    """Chance before the game by the trained model and by the Elo formula."""

    model: Chances = Field(..., description="Chance segundo o modelo treinado")
    elo: Chances = Field(..., description="Chance segundo a fórmula Elo")


class GameSummary(BaseModel):
    """A real game: what the model expected before it and what happened."""

    game_id: int
    white_rating: int
    black_rating: int
    time_control: str
    model_white_chance: float = Field(..., description="Chance das brancas antes do lance 1")
    winner: str
    model_correct: bool


class SimilarResponse(BaseModel):
    """Similar real games, with totals over all of them and the closest ones listed."""

    count: int
    white_win_rate: Optional[float]
    model_white_chance: Optional[float] = Field(
        None, description="Média da chance prevista para as brancas nessas partidas")
    model_accuracy: Optional[float]
    games: List[GameSummary]


class TurningPoint(BaseModel):
    """The move that turned the game against the player who lost it."""

    ply: int
    move_number: int
    color: str
    san: str
    white_chance_before: float
    white_chance_after: float


class GameDetail(GameSummary):
    """A real game with its moves and the chance of a white win along them."""

    rated: bool
    victory_status: str
    moves: List[str]
    white_chances: List[float] = Field(
        ..., description="Chance das brancas antes do lance 1 e depois de cada meio-lance")
    turning_point: Optional[TurningPoint]


class FieldError(BaseModel):
    """One invalid input field."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Generic error answer, without internal details."""

    message: str
    errors: Optional[List[FieldError]] = None
