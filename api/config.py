"""Settings of the Capivarometro API: paths, model hash and accepted input ranges."""
import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parent
REPO_DIR = API_DIR.parent

MODEL_PATH = API_DIR / "model" / "capivarometro_model.pkl"
# SHA-256 printed by the notebook (section 13) when the model was exported.
MODEL_SHA256 = "f4039d3ded9d51ad212da6e98834ded32188c053e727bc2237ad2e3749b2b6c7"
GOLDEN_PATH = API_DIR / "model" / "golden_test.csv"
GAMES_PATH = REPO_DIR / "data" / "games_anon.csv"

# Same order used to train the model (notebook, section 6).
FEATURES = ("white_rating", "black_rating", "rating_diff", "base_min", "increment_s", "rated",
            "move_number", "white_material", "black_material", "material_diff")
STARTING_MATERIAL = 39

# Ranges covered by the training data; outside them the API refuses the input.
RATING_MIN, RATING_MAX = 800, 2700
BASE_MIN_MIN, BASE_MIN_MAX = 0, 180
INCREMENT_MIN, INCREMENT_MAX = 0, 180

SIMILAR_RATING_WINDOW = 50
SIMILAR_LIST_LIMIT = 50
# Smallest fall in the loser's chance that counts as the turning point of a game.
TURNING_POINT_MIN_DROP = 0.10

MAX_REQUEST_BYTES = 4096
DEFAULT_CORS_ORIGINS = "http://localhost:8000,http://127.0.0.1:8000"


def cors_origins():
    """Origins allowed to call the API (the front-end), from CORS_ORIGINS or the default."""
    raw = os.environ.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]
