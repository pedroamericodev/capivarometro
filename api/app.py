"""Capivarometro API: chance of winning a chess game, before and during the game."""
from flask import jsonify, make_response, redirect
from flask_cors import CORS
from flask_openapi3 import Info, OpenAPI, Tag
from werkzeug.exceptions import HTTPException

import config
from game_analysis import chances_by_ply, find_turning_point, material_by_ply
from game_repository import GameRepository
from model_loader import ModelLoader
from predictor import Predictor, build_features, elo_white_chance
from schemas import (Chances, ErrorResponse, GameDetail, GamePath, GameSummary, PredictBody,
                     PredictResponse, SimilarQuery, SimilarResponse)

INFO = Info(title="Capivarômetro API", version="1.0.0",
            description="Chance de vitória numa partida de xadrez, com modelo embarcado.")
PREDICTION_TAG = Tag(name="Previsão", description="Chance antes da partida")
GAMES_TAG = Tag(name="Partidas", description="Partidas reais do conjunto de teste")
HTTP_MESSAGES = {404: "Recurso não encontrado.", 405: "Método não permitido.",
                 413: "Requisição grande demais."}


def error_response(message, status, errors=None):
    """JSON error with a generic message and, optionally, the invalid fields."""
    body = ErrorResponse(message=message, errors=errors).model_dump(exclude_none=True)
    return make_response(jsonify(body), status)


def validation_error(error):
    """Answers invalid input with the offending fields, without internal details."""
    errors = [{"field": ".".join(str(part) for part in item["loc"]), "message": item["msg"]}
              for item in error.errors()]
    return error_response("Entrada inválida.", 422, errors)


def to_chances(white_chance):
    """Chance of each side from the chance of a white win."""
    return Chances(white=round(white_chance, 4), black=round(1 - white_chance, 4))


def summarize(game, white_chance):
    """Compares what the model expected before the game with the real result."""
    return GameSummary(
        game_id=game.game_id, white_rating=game.white_rating, black_rating=game.black_rating,
        time_control=game.time_control, model_white_chance=round(white_chance, 4),
        winner=game.winner, model_correct=(white_chance >= 0.5) == game.white_won)


def pre_game_features(game):
    """Model input for a game before its first move."""
    return build_features(game.white_rating, game.black_rating, game.base_min,
                          game.increment_s, game.rated)


def average(values):
    """Mean rounded for display, or None when there is nothing to average."""
    values = list(values)
    return round(sum(values) / len(values), 4) if values else None


def create_app(model_path=config.MODEL_PATH, model_sha256=config.MODEL_SHA256):
    """Builds the API; fails to start if the model file was tampered with."""
    app = OpenAPI(__name__, info=INFO, validation_error_callback=validation_error,
                  validation_error_model=ErrorResponse)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_REQUEST_BYTES
    CORS(app, origins=config.cors_origins(), methods=["GET", "POST"])

    predictor = Predictor(ModelLoader(model_path, model_sha256).load())
    repository = GameRepository.from_files(config.GOLDEN_PATH, config.GAMES_PATH)
    games = repository.all()
    pre_game = dict(zip(
        (game.game_id for game in games),
        predictor.white_chances([pre_game_features(game) for game in games])))

    @app.get("/", doc_ui=False)
    def home():
        return redirect("/openapi/swagger")

    @app.post("/predict", tags=[PREDICTION_TAG], responses={200: PredictResponse})
    def predict(body: PredictBody):
        """Chance de vitória antes da partida, pelo modelo e pela fórmula Elo."""
        features = build_features(body.white_rating, body.black_rating, body.base_min,
                                  body.increment_s, body.rated)
        response = PredictResponse(
            model=to_chances(predictor.white_chance(features)),
            elo=to_chances(elo_white_chance(body.white_rating, body.black_rating)))
        return jsonify(response.model_dump())

    @app.get("/games/similar", tags=[GAMES_TAG], responses={200: SimilarResponse})
    def similar_games(query: SimilarQuery):
        """Partidas reais com ratings próximos: o que o modelo previa x o que aconteceu."""
        matches = repository.similar(query.white_rating, query.black_rating,
                                     config.SIMILAR_RATING_WINDOW)
        summaries = [summarize(game, pre_game[game.game_id]) for game in matches]
        response = SimilarResponse(
            count=len(summaries),
            white_win_rate=average(s.winner == "white" for s in summaries),
            model_white_chance=average(s.model_white_chance for s in summaries),
            model_accuracy=average(s.model_correct for s in summaries),
            games=summaries[:config.SIMILAR_LIST_LIMIT])
        return jsonify(response.model_dump())

    @app.get("/games/<int:game_id>", tags=[GAMES_TAG],
             responses={200: GameDetail, 404: ErrorResponse})
    def game_detail(path: GamePath):
        """Uma partida do conjunto de teste, com a chance das brancas lance a lance."""
        game = repository.get(path.game_id)
        if game is None:
            return error_response("Partida não encontrada.", 404)
        materials = material_by_ply(game.moves)
        white_chances = [round(c, 4) for c in chances_by_ply(game, materials, predictor)]
        summary = summarize(game, pre_game[game.game_id])
        response = GameDetail(
            **summary.model_dump(), rated=game.rated, victory_status=game.victory_status,
            moves=list(game.moves), white_chances=white_chances,
            turning_point=find_turning_point(game.moves, white_chances, materials,
                                             game.white_won))
        return jsonify(response.model_dump())

    @app.errorhandler(HTTPException)
    def http_error(error):
        if error.response is not None:  # already built, e.g. by validation_error
            return error.response
        return error_response(HTTP_MESSAGES.get(error.code, "Requisição inválida."), error.code)

    @app.errorhandler(Exception)
    def unexpected_error(error):
        app.logger.exception("unexpected error: %s", type(error).__name__)
        return error_response("Erro interno.", 500)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
