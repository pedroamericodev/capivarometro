"""Replays a game to follow the chance of a white win move by move."""
import chess

from config import TURNING_POINT_MIN_DROP
from predictor import build_features

PIECE_VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def material(board, color):
    """Sum of piece values for one side."""
    return sum(len(board.pieces(piece, color)) * value for piece, value in PIECE_VALUES.items())


def material_by_ply(moves):
    """(white, black) material before the first move and after each half-move."""
    board = chess.Board()
    history = [(material(board, chess.WHITE), material(board, chess.BLACK))]
    for san in moves:
        board.push_san(san)
        history.append((material(board, chess.WHITE), material(board, chess.BLACK)))
    return history


def chances_by_ply(game, materials, predictor):
    """Chance of a white win before the first move and after each half-move."""
    rows = [
        build_features(game.white_rating, game.black_rating, game.base_min, game.increment_s,
                       game.rated, move_number=ply // 2, white_material=white,
                       black_material=black)
        for ply, (white, black) in enumerate(materials)
    ]
    return predictor.white_chances(rows)


def find_turning_point(moves, chances, materials, white_won):
    """The loser's move that cost them the most, or None if no move stands out.

    The chance is compared before the move and after the opponent's reply:
    a blunder only shows in the material when the piece is taken, and an even
    exchange (capture followed by recapture) cancels out. Only moves that
    lost material count: the model also reacts to the move number alone, and
    that is not something the player did.
    """
    last_ply = len(moves)
    loser_is_white = not white_won

    def loser_chance(ply):
        return chances[ply] if loser_is_white else 1 - chances[ply]

    def loser_balance(ply):
        white, black = materials[ply]
        return white - black if loser_is_white else black - white

    first_loser_ply = 1 if loser_is_white else 2
    best = None
    for ply in range(first_loser_ply, last_ply + 1, 2):
        after_reply = min(ply + 1, last_ply)
        if loser_balance(after_reply) >= loser_balance(ply - 1):
            continue
        drop = loser_chance(ply - 1) - loser_chance(after_reply)
        if best is None or drop > best["drop"]:
            best = {"ply": ply, "after_reply": after_reply, "drop": drop}
    if best is None or best["drop"] < TURNING_POINT_MIN_DROP:
        return None
    ply = best["ply"]
    return {
        "ply": ply,
        "move_number": (ply + 1) // 2,
        "color": "white" if loser_is_white else "black",
        "san": moves[ply - 1],
        "white_chance_before": chances[ply - 1],
        "white_chance_after": chances[best["after_reply"]],
    }
