"""API behaviour: valid input, refused input and what the app is allowed to show."""
import pytest

import config
from app import create_app
from model_loader import ModelIntegrityError

VALID_BODY = {"white_rating": 1800, "black_rating": 1500, "base_min": 10, "increment_s": 0}
GAME_OUTSIDE_TEST_SET = 1  # belongs to the training set


def invalid_fields(response):
    return {error["field"] for error in response.get_json()["errors"]}


def test_predict_returns_model_and_elo_chances(client):
    response = client.post("/predict", json=VALID_BODY)
    assert response.status_code == 200
    body = response.get_json()
    for source in ("model", "elo"):
        assert body[source]["white"] + body[source]["black"] == pytest.approx(1)
    assert body["model"]["white"] > 0.5
    assert body["elo"]["white"] == pytest.approx(0.849, abs=0.001)


@pytest.mark.parametrize("rating", [config.RATING_MIN, config.RATING_MAX])
def test_predict_accepts_the_limits_of_the_rating_range(client, rating):
    response = client.post("/predict", json={**VALID_BODY, "white_rating": rating})
    assert response.status_code == 200


@pytest.mark.parametrize("field, value", [
    ("white_rating", config.RATING_MAX + 1),
    ("black_rating", config.RATING_MIN - 1),
    ("white_rating", "abc"),
    ("white_rating", 1500.5),
    ("base_min", -1),
    ("increment_s", 999),
])
def test_predict_refuses_values_outside_the_dataset_range(client, field, value):
    response = client.post("/predict", json={**VALID_BODY, field: value})
    assert response.status_code == 422
    assert invalid_fields(response) == {field}


def test_predict_refuses_a_missing_field(client):
    body = {key: value for key, value in VALID_BODY.items() if key != "black_rating"}
    response = client.post("/predict", json=body)
    assert response.status_code == 422
    assert invalid_fields(response) == {"black_rating"}


def test_predict_refuses_a_body_that_is_not_json(client):
    assert client.post("/predict", data="1800 x 1500").status_code == 422


def test_predict_refuses_an_oversized_body(client):
    response = client.post("/predict", data="x" * (config.MAX_REQUEST_BYTES + 1),
                           content_type="application/json")
    assert response.status_code == 413


def test_similar_games_come_only_from_the_test_set(client, test_game_ids):
    body = client.get("/games/similar?white_rating=1500&black_rating=1500").get_json()
    assert body["count"] > 0
    assert 0 < len(body["games"]) <= config.SIMILAR_LIST_LIMIT
    for game in body["games"]:
        assert game["game_id"] in test_game_ids
        assert abs(game["white_rating"] - 1500) <= config.SIMILAR_RATING_WINDOW
        assert abs(game["black_rating"] - 1500) <= config.SIMILAR_RATING_WINDOW


def test_similar_games_summary_matches_the_listed_games(client):
    body = client.get("/games/similar?white_rating=1600&black_rating=1225").get_json()
    assert body["count"] == len(body["games"])
    white_wins = sum(game["winner"] == "white" for game in body["games"])
    assert body["white_win_rate"] == pytest.approx(white_wins / body["count"], abs=0.0001)


def test_similar_games_can_be_empty(client):
    body = client.get("/games/similar?white_rating=2700&black_rating=800").get_json()
    assert body["count"] == 0
    assert body["games"] == []


def test_similar_games_refuse_ratings_outside_the_range(client):
    response = client.get("/games/similar?white_rating=3000&black_rating=1500")
    assert response.status_code == 422


def test_game_detail_follows_the_chance_move_by_move(client, test_game_ids):
    game_id = min(test_game_ids)
    body = client.get(f"/games/{game_id}").get_json()
    assert len(body["white_chances"]) == len(body["moves"]) + 1
    assert all(0 <= chance <= 1 for chance in body["white_chances"])
    assert body["white_chances"][0] == pytest.approx(body["model_white_chance"])


def test_game_detail_has_no_player_identification(client, test_game_ids):
    body = client.get(f"/games/{min(test_game_ids)}").get_json()
    assert not {"white_id", "black_id"} & set(body)


def test_turning_point_is_a_move_of_the_player_who_lost(client):
    body = client.get("/games/9156").get_json()
    turning_point = body["turning_point"]
    assert turning_point["color"] != body["winner"]
    assert turning_point["san"] == body["moves"][turning_point["ply"] - 1]


def test_game_outside_the_test_set_is_not_found(client, test_game_ids):
    assert GAME_OUTSIDE_TEST_SET not in test_game_ids
    response = client.get(f"/games/{GAME_OUTSIDE_TEST_SET}")
    assert response.status_code == 404
    assert response.get_json() == {"message": "Partida não encontrada."}


@pytest.mark.parametrize("game_id", ["abc", "0", "-5", "1;DROP"])
def test_invalid_game_id_is_refused(client, game_id):
    assert client.get(f"/games/{game_id}").status_code in (404, 422)


def test_unknown_route_answers_with_a_generic_error(client):
    response = client.get("/admin")
    assert response.status_code == 404
    assert response.get_json() == {"message": "Recurso não encontrado."}


def test_cors_allows_only_the_front_end(client):
    def allowed_origin(origin):
        response = client.options("/predict", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST"})
        return response.headers.get("Access-Control-Allow-Origin")

    assert allowed_origin("http://localhost:8000") == "http://localhost:8000"
    assert allowed_origin("http://evil.example") is None


def test_api_does_not_start_with_a_tampered_model():
    with pytest.raises(ModelIntegrityError):
        create_app(model_sha256="0" * 64)
