"""Pseudonymize the Lichess games dataset before publishing it.

Source: "Chess Game Dataset (Lichess)" by datasnaek on Kaggle (CC0).
The original file has Lichess usernames and the game id, which links back to
the public game page (and so to the players). This script:

- replaces white_id/black_id with sequential player codes (P00001, ...);
  the username -> code mapping is never written to disk;
- replaces the Lichess game id with a sequential game_id;
- drops created_at/last_move_at, which are not needed and help locate games.

Usage: python anonymize.py <original games.csv> <output games_anon.csv>
"""
import csv
import sys

DROPPED = {"id", "created_at", "last_move_at"}
PLAYER_COLUMNS = ("white_id", "black_id")


def player_code(username, codes):
    if username not in codes:
        codes[username] = f"P{len(codes) + 1:05d}"
    return codes[username]


def anonymize(source_path, target_path):
    codes = {}
    with open(source_path, newline="", encoding="utf-8") as source, \
            open(target_path, "w", newline="", encoding="utf-8") as target:
        reader = csv.DictReader(source)
        columns = ["game_id"] + [c for c in reader.fieldnames if c not in DROPPED]
        writer = csv.DictWriter(target, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for number, row in enumerate(reader, start=1):
            for column in PLAYER_COLUMNS:
                row[column] = player_code(row[column], codes)
            clean = {c: row[c] for c in columns if c != "game_id"}
            writer.writerow({"game_id": number, **clean})
    return len(codes)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python anonymize.py <games.csv> <games_anon.csv>")
    players = anonymize(sys.argv[1], sys.argv[2])
    print(f"{players} players pseudonymized")
