"""
Google Sheets storage for Slapjack game results.
Saves: player_name, result (win/loss), player_cards, cpu_cards, timestamp
"""

import os
from datetime import datetime
from typing import Optional

try:
    import gspread
    from google.oauth2.service_account import Credentials
    GSPREAD_AVAILABLE = True
except ImportError:
    GSPREAD_AVAILABLE = False

SHEET_NAME = "slapjack-leaderboard"
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]
HEADERS = ["player_name", "result", "player_final_cards", "cpu_final_cards", "timestamp"]


def _get_client():
    creds_path = os.environ.get("GOOGLE_CREDS_PATH", "service_account.json")
    creds = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
    return gspread.authorize(creds)


def _get_sheet():
    client = _get_client()
    return client.open(SHEET_NAME).sheet1


def verify_connection() -> dict:
    """Verify live connection to Google Sheet."""
    if not GSPREAD_AVAILABLE:
        return {"ok": False, "error": "gspread not installed"}
    try:
        sheet = _get_sheet()
        headers = sheet.row_values(1)
        row_count = len(sheet.get_all_values()) - 1
        return {
            "ok": True,
            "sheet_name": SHEET_NAME,
            "headers": headers,
            "row_count": row_count,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def save_game_result(player_name: str, result: str, player_cards: int, cpu_cards: int) -> str:
    """
    Save a completed game result.
    result: "win" or "loss"
    Returns: "success" or "error"
    """
    if not GSPREAD_AVAILABLE:
        return "error"
    try:
        sheet = _get_sheet()
        # Ensure header row exists
        if sheet.row_values(1) != HEADERS:
            sheet.insert_row(HEADERS, 1)
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        sheet.append_row([player_name, result, player_cards, cpu_cards, timestamp])
        return "success"
    except Exception as e:
        print(f"[storage] save_game_result error: {e}")
        return "error"


def get_results() -> list[dict]:
    """Return all game results as a list of dicts."""
    if not GSPREAD_AVAILABLE:
        return []
    try:
        sheet = _get_sheet()
        records = sheet.get_all_records()
        return records
    except Exception as e:
        print(f"[storage] get_results error: {e}")
        return []


def get_leaderboard(limit: int = 10) -> list[dict]:
    """Return top players by win count."""
    records = get_results()
    wins: dict[str, int] = {}
    games: dict[str, int] = {}
    for r in records:
        name = r.get("player_name", "Unknown")
        wins[name] = wins.get(name, 0) + (1 if r.get("result") == "win" else 0)
        games[name] = games.get(name, 0) + 1

    board = [
        {"player_name": name, "wins": wins[name], "games": games[name]}
        for name in wins
    ]
    board.sort(key=lambda x: x["wins"], reverse=True)
    return board[:limit]
