"""SlapJack storage layer.

Implements all four engine->storage contracts from the worksheet:
  save_game_state(game_state)     — Functionality 1: Start Game
  update_after_play(...)          — Functionality 2: Play a Card
  update_after_slap(slap_result)  — Functionality 3: Slap the Pile
  mark_game_complete(...)         — Functionality 4: Check Win Condition

Every function returns exactly:
  { "status": "saved" } or { "status": "write_error" }

Authentication uses service_account.json — no hardcoded secrets.
"""

from __future__ import annotations

import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

# Column indices in the Google Sheet (1-indexed)
# | session_id | status | current_turn | human_size | cpu_size | pile_size | winner_id |
COL_SESSION_ID   = 1
COL_STATUS       = 2
COL_CURRENT_TURN = 3
COL_HUMAN_SIZE   = 4
COL_CPU_SIZE     = 5
COL_PILE_SIZE    = 6
COL_WINNER_ID    = 7


#function helpers

def _get_worksheet():
    """Authenticate via service_account.json and return the Sessions worksheet."""
    creds  = Credentials.from_service_account_file("service_account.json", scopes=SCOPES)
    client = gspread.authorize(creds)
    sheet  = client.open("SlapJack Game State")
    return sheet.worksheet("Sessions")


def _find_session_row(ws, session_id: str) -> int | None:
    """Return the 1-indexed row number for a session_id, or None if not found."""
    ids = ws.col_values(COL_SESSION_ID)   # includes header row at index 0
    for i, val in enumerate(ids):
        if val == session_id:
            return i + 1                  # gspread rows are 1-indexed
    return None

#functionality 1 — saveGameState

def save_game_state(game_state: dict) -> dict:
    """Persist the initial game state when a new session starts.

    Input payload (from engine after start_game()):
        {
            "sessionId":   str,
            "humanHand":   list[dict],   # 26 cards
            "cpuHand":     list[dict],   # 26 cards
            "pile":        list,          # [] at start
            "currentTurn": "human",
            "status":      "active",
        }

    Returns:
        { "status": "saved" }        — row written successfully
        { "status": "write_error" }  — storage failure
    """
    try:
        ws = _get_worksheet()
        ws.append_row([
            game_state["sessionId"],
            game_state["status"],
            game_state["currentTurn"],
            len(game_state["humanHand"]),
            len(game_state["cpuHand"]),
            len(game_state["pile"]),
            "",                           # winner_id — empty until game ends
        ])
        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}

#functionality 2 — updateAfterPlay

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
    """Update hand sizes, pile size, and turn pointer after a card is played.

    Args:
        session_id:        Active session identifier.
        player_id:         "human" | "cpu" — who just played.
        removed_card:      The card that was moved to the pile { rank, suit }.
        updated_pile:      Current pile after the play.
        next_turn:         "human" | "cpu" — whose turn is next.
        eliminated_player: "human" | "cpu" if a player was eliminated, else None.
        human_hand_size:   Human hand size after the play.
        cpu_hand_size:     CPU hand size after the play.

    Returns:
        { "status": "saved" }        — row updated successfully
        { "status": "write_error" }  — session not found or storage failure
    """
    try:
        ws  = _get_worksheet()
        row = _find_session_row(ws, session_id)
        if row is None:
            return {"status": "write_error"}

        status = "complete" if eliminated_player else "active"
        ws.update_cell(row, COL_STATUS,       status)
        ws.update_cell(row, COL_CURRENT_TURN, next_turn)
        ws.update_cell(row, COL_HUMAN_SIZE,   human_hand_size)
        ws.update_cell(row, COL_CPU_SIZE,     cpu_hand_size)
        ws.update_cell(row, COL_PILE_SIZE,    len(updated_pile))

        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}


#functionality 3 — updateAfterSlap

def update_after_slap(slap_result: dict) -> dict:
    """Update both hands, pile, and player status after a slap is resolved.

    Input payload (from engine after slap_pile()):
        {
            "sessionId":    str,
            "winnerId":     "human" | "cpu" | None,
            "humanHand":    list[dict],
            "cpuHand":      list[dict],
            "updatedPile":  list[dict],
            "playerStatus": "active" | "eliminated",
        }

    Returns:
        { "status": "saved" }        — row updated successfully
        { "status": "write_error" }  — session not found or storage failure
    """
    try:
        ws  = _get_worksheet()
        row = _find_session_row(ws, slap_result["sessionId"])
        if row is None:
            return {"status": "write_error"}

        is_complete = slap_result["playerStatus"] == "eliminated"
        status      = "complete" if is_complete else "active"

        ws.update_cell(row, COL_STATUS,     status)
        ws.update_cell(row, COL_HUMAN_SIZE, len(slap_result["humanHand"]))
        ws.update_cell(row, COL_CPU_SIZE,   len(slap_result["cpuHand"]))
        ws.update_cell(row, COL_PILE_SIZE,  len(slap_result["updatedPile"]))

        if slap_result.get("winnerId"):
            ws.update_cell(row, COL_WINNER_ID, slap_result["winnerId"])

        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}

#functionality 4 - markGameComplete

def mark_game_complete(session_id: str, winner_id: str, final_state: dict) -> dict:
    """Mark a session as complete and record the winner.

    Input payload (from engine after check_win_condition() fires):
        {
            "winnerId":   "human" | "cpu",
            "finalState": {
                "humanHandSize": int,
                "cpuHandSize":   int,
                "pile":          list[dict],
            }
        }

    Returns:
        { "status": "saved" }        — row updated successfully
        { "status": "write_error" }  — session not found or storage failure
    """
    try:
        ws  = _get_worksheet()
        row = _find_session_row(ws, session_id)
        if row is None:
            return {"status": "write_error"}

        ws.update_cell(row, COL_STATUS,     "complete")
        ws.update_cell(row, COL_WINNER_ID,  winner_id)
        ws.update_cell(row, COL_HUMAN_SIZE, final_state["humanHandSize"])
        ws.update_cell(row, COL_CPU_SIZE,   final_state["cpuHandSize"])
        ws.update_cell(row, COL_PILE_SIZE,  len(final_state.get("pile", [])))

        return {"status": "saved"}
    except Exception:
        return {"status": "write_error"}