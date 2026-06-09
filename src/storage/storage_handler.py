"""
Google Sheets storage for Slapjack game results.
Saves: player_name, result (win/loss), cards_in_hand_at_final_slap
"""

import base64
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# If the service account JSON is provided as base64 via env, write it to a temp file.
creds_json = os.environ.get("GOOGLE_CREDS_JSON")
if creds_json and not os.environ.get("GOOGLE_CREDS_PATH"):
    creds_path = "/tmp/service_account.json"
    try:
        # Accept either raw JSON string or a base64-encoded JSON string.
        # If the value looks like JSON, write it directly, otherwise try base64 decode.
        raw = None
        s = creds_json.strip()
        if s.startswith("{") and s.endswith("}"):
            raw = s.encode("utf-8")
        else:
            try:
                raw = base64.b64decode(s)
            except Exception as e:
                print(f"[storage] GOOGLE_CREDS_JSON base64 decode failed: {e}")
                raw = None

        if raw:
            with open(creds_path, "wb") as f:
                f.write(raw)
            os.environ["GOOGLE_CREDS_PATH"] = creds_path
            print("[storage] Wrote service account credentials to", creds_path)
        else:
            print("[storage] GOOGLE_CREDS_JSON provided but could not decode or parse")
    except Exception as e:
        print(f"[storage] Error writing GOOGLE_CREDS_JSON: {e}")

try:
    import gspread
    from google.oauth2.service_account import Credentials
    GSPREAD_AVAILABLE = True
except ImportError:
    GSPREAD_AVAILABLE = False

SPREADSHEET_NAME = os.environ.get("GOOGLE_SHEET_NAME", "slapjack-leaderboard")
SHEET_NAME = SPREADSHEET_NAME
RESULTS_WORKSHEET = os.environ.get("GOOGLE_RESULTS_WORKSHEET", "Results")
SESSIONS_WORKSHEET = os.environ.get("GOOGLE_SESSIONS_WORKSHEET", "Sessions")
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]
HEADERS = ["player_name", "result", "cards_in_hand_at_final_slap"]
SESSION_HEADERS = ["session_id", "status", "current_turn", "human_size", "cpu_size", "pile_size", "winner_id"]


def _get_client():
    """Authenticate with Google Sheets and return a gspread client."""
    creds_path = os.environ.get("GOOGLE_CREDS_PATH", "service_account.json")
    creds = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
    return gspread.authorize(creds)


def _get_spreadsheet():
    """Open the configured Google Sheets spreadsheet."""
    client = _get_client()
    return client.open(SPREADSHEET_NAME)


def _get_or_create_worksheet(spreadsheet, title: str, headers: list[str]):
    """Return a worksheet by title, creating it and its headers if needed."""
    try:
        worksheet = spreadsheet.worksheet(title)
    except Exception:
        worksheet = spreadsheet.add_worksheet(title=title, rows=1000, cols=max(len(headers), 10))

    if worksheet.row_values(1) != headers:
        existing = worksheet.row_values(1)
        if existing:
            for index, header in enumerate(headers, start=1):
                worksheet.update_cell(1, index, header)
            for index in range(len(headers) + 1, len(existing) + 1):
                worksheet.update_cell(1, index, "")
        else:
            worksheet.insert_row(headers, 1)
    return worksheet


def _get_sheet():
    """Open the configured result worksheet."""
    return _get_or_create_worksheet(_get_spreadsheet(), RESULTS_WORKSHEET, HEADERS)


def _get_worksheet():
    """Return the worksheet used by session-state storage helpers."""
    return _get_or_create_worksheet(_get_spreadsheet(), SESSIONS_WORKSHEET, SESSION_HEADERS)


def verify_connection() -> dict:
    """Verify live connection to Google Sheet."""
    if not GSPREAD_AVAILABLE:
        return {"ok": False, "error": "gspread not installed"}
    try:
        results_sheet = _get_sheet()
        sessions_sheet = _get_worksheet()
        headers = results_sheet.row_values(1)
        session_headers = sessions_sheet.row_values(1)
        row_count = len(results_sheet.get_all_values()) - 1
        session_count = len(sessions_sheet.get_all_values()) - 1
        return {
            "ok": True,
            "sheet_name": SPREADSHEET_NAME,
            "results_worksheet": RESULTS_WORKSHEET,
            "sessions_worksheet": SESSIONS_WORKSHEET,
            "headers": headers,
            "session_headers": session_headers,
            "row_count": row_count,
            "session_count": session_count,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def save_game_result(player_name: str, result: str, cards_in_hand_at_final_slap: int | str = "") -> str:
    """
    Save a completed game result.
    result: "win" or "loss"
    cards_in_hand_at_final_slap: player hand size for wins, blank for losses
    Returns: "success" or "error"
    """
    if not GSPREAD_AVAILABLE:
        return "error"
    try:
        sheet = _get_sheet()
        normalized_result = result.strip().lower()
        final_slap_cards = cards_in_hand_at_final_slap if normalized_result == "win" else ""
        sheet.append_row([player_name.strip() or "Player", normalized_result, final_slap_cards])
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
        rows = sheet.get_all_values()
        return [_result_row_to_dict(row) for row in rows[1:] if _has_result_data(row)]
    except Exception as e:
        print(f"[storage] get_results error: {e}")
        return []


def _has_result_data(row: list) -> bool:
    """Return True if a sheet row contains any result data."""
    return any(str(cell).strip() for cell in row[:len(HEADERS)])


def _result_row_to_dict(row: list) -> dict:
    """Convert a result worksheet row into the public result shape."""
    values = list(row) + [""] * len(HEADERS)
    return {
        "player_name": str(values[0]).strip() or "Unknown",
        "result": str(values[1]).strip().lower(),
        "cards_in_hand_at_final_slap": values[2],
    }


def get_leaderboard(limit: int = 10) -> list[dict]:
    """Return top players by win count."""
    records = get_results()
    wins: dict[str, int] = {}
    games: dict[str, int] = {}
    for r in records:
        name = r.get("player_name", "Unknown")
        result = str(r.get("result", "")).strip().lower()
        wins[name] = wins.get(name, 0) + (1 if result == "win" else 0)
        games[name] = games.get(name, 0) + 1

    board = [
        {"player_name": name, "wins": wins[name], "games": games[name]}
        for name in wins
    ]
    board.sort(key=lambda x: x["wins"], reverse=True)
    return board[:limit]


def get_sessions() -> list[dict]:
    """Return saved game-session rows from Google Sheets."""
    if not GSPREAD_AVAILABLE:
        return []
    try:
        sheet = _get_worksheet()
        return sheet.get_all_records()
    except Exception as e:
        print(f"[storage] get_sessions error: {e}")
        return []


# Session storage helpers for worksheet-driven tests and app integration.
COL_SESSION_ID   = 1
COL_STATUS       = 2
COL_CURRENT_TURN = 3
COL_HUMAN_SIZE   = 4
COL_CPU_SIZE     = 5
COL_PILE_SIZE    = 6
COL_WINNER_ID    = 7


def _find_session_row(ws, session_id: str) -> int | None:
    """Return the 1-indexed row for a session ID, or None if missing."""
    ids = ws.col_values(COL_SESSION_ID)
    for i, val in enumerate(ids):
        if val == session_id:
            return i + 1
    return None


def save_game_state(game_state: dict) -> dict:
    """Persist the initial session state for a new game."""
    try:
        ws = _get_worksheet()
        ws.append_row([
            game_state["sessionId"],
            game_state["status"],
            game_state["currentTurn"],
            len(game_state["humanHand"]),
            len(game_state["cpuHand"]),
            len(game_state["pile"]),
            "",
        ])
        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}


def update_after_play(
    session_id: str,
    player_id: str,
    removed_card: dict,
    updated_pile: list[dict],
    next_turn: str,
    eliminated_player: str | None,
    human_hand_size: int,
    cpu_hand_size: int,
) -> dict:
    """Persist turn, hand-size, and pile-size changes after a card play."""
    try:
        ws = _get_worksheet()
        row = _find_session_row(ws, session_id)
        if row is None:
            return {"status": "write_error"}

        status = "complete" if eliminated_player else "active"
        ws.update_cell(row, COL_STATUS, status)
        ws.update_cell(row, COL_CURRENT_TURN, next_turn)
        ws.update_cell(row, COL_HUMAN_SIZE, human_hand_size)
        ws.update_cell(row, COL_CPU_SIZE, cpu_hand_size)
        ws.update_cell(row, COL_PILE_SIZE, len(updated_pile))
        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}


def update_after_slap(slap_result: dict) -> dict:
    """Persist hand-size, pile-size, and winner changes after a slap."""
    try:
        ws = _get_worksheet()
        row = _find_session_row(ws, slap_result["sessionId"])
        if row is None:
            return {"status": "write_error"}

        is_complete = slap_result["playerStatus"] == "eliminated"
        status = "complete" if is_complete else "active"

        ws.update_cell(row, COL_STATUS, status)
        ws.update_cell(row, COL_HUMAN_SIZE, len(slap_result["humanHand"]))
        ws.update_cell(row, COL_CPU_SIZE, len(slap_result["cpuHand"]))
        ws.update_cell(row, COL_PILE_SIZE, len(slap_result["updatedPile"]))
        if slap_result.get("winnerId"):
            ws.update_cell(row, COL_WINNER_ID, slap_result["winnerId"])

        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}


def mark_game_complete(session_id: str, winner_id: str, final_state: dict) -> dict:
    """Mark a saved session complete and write its final winner/state."""
    try:
        ws = _get_worksheet()
        row = _find_session_row(ws, session_id)
        if row is None:
            return {"status": "write_error"}

        ws.update_cell(row, COL_STATUS, "complete")
        ws.update_cell(row, COL_WINNER_ID, winner_id)
        ws.update_cell(row, COL_HUMAN_SIZE, final_state["humanHandSize"])
        ws.update_cell(row, COL_CPU_SIZE, final_state["cpuHandSize"])
        ws.update_cell(row, COL_PILE_SIZE, len(final_state.get("pile", [])))
        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}
