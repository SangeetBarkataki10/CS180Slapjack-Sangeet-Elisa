"""Storage layer tests — one test file per worksheet functionality.

Lab 5 required checks (success / exists / error) mapped to each
engine->storage contract from Part C of the worksheet.
"""

import pytest
import src.storage.storage_handler as handler
from src.storage.storage_handler import (
    get_leaderboard,
    get_results,
    save_game_result,
    save_game_state,
    update_after_play,
    update_after_slap,
    verify_connection,
    mark_game_complete,
)


class _ResultSheet:
    """Worksheet double for result and leaderboard storage helpers."""

    def __init__(self, headers=None, records=None, raise_on=None):
        """Create a configurable result worksheet."""
        self.headers = headers if headers is not None else handler.HEADERS[:]
        self.records = records if records is not None else []
        self.raise_on = set(raise_on or [])
        self.inserted_rows = []
        self.appended_rows = []

    def row_values(self, row: int) -> list:
        """Return configured headers for row one."""
        if "row_values" in self.raise_on:
            raise RuntimeError("row read failed")
        return self.headers if row == 1 else []

    def get_all_values(self) -> list:
        """Return headers plus one row per configured record."""
        if "get_all_values" in self.raise_on:
            raise RuntimeError("value read failed")
        return [self.headers] + [[record.get(header, "") for header in self.headers] for record in self.records]

    def insert_row(self, row: list, index: int) -> None:
        """Record inserted header rows."""
        if "insert_row" in self.raise_on:
            raise RuntimeError("insert failed")
        self.inserted_rows.append((row, index))
        self.headers = list(row)

    def append_row(self, row: list) -> None:
        """Record appended result rows."""
        if "append_row" in self.raise_on:
            raise RuntimeError("append failed")
        self.appended_rows.append(row)

    def get_all_records(self) -> list[dict]:
        """Return configured result records."""
        if "get_all_records" in self.raise_on:
            raise RuntimeError("records failed")
        return self.records

def _sample_game_state(session_id: str = "sess-001") -> dict:
    """Build a valid game-state payload for storage tests."""
    return {
        "sessionId":   session_id,
        "humanHand":   [{"rank": str(i), "suit": "Hearts"} for i in range(26)],
        "cpuHand":     [{"rank": str(i), "suit": "Spades"} for i in range(26)],
        "pile":        [],
        "currentTurn": "human",
        "status":      "active",
    }


class TestResultStorage:
    """Tests for completed-game result storage and leaderboard helpers."""

    def test_get_client_uses_env_credentials_and_authorizes(self, monkeypatch):
        """_get_client loads configured credentials and passes them to gspread."""
        calls = {}

        class _FakeCredentials:
            """Credentials factory double."""

            @staticmethod
            def from_service_account_file(path, scopes):
                """Record credential arguments and return a fake credential."""
                calls["creds"] = (path, scopes)
                return "creds"

        class _FakeGspread:
            """gspread double."""

            @staticmethod
            def authorize(creds):
                """Record credentials and return a fake client."""
                calls["authorized"] = creds
                return "client"

        monkeypatch.setenv("GOOGLE_CREDS_PATH", "/tmp/service.json")
        monkeypatch.setattr(handler, "Credentials", _FakeCredentials, raising=False)
        monkeypatch.setattr(handler, "gspread", _FakeGspread(), raising=False)

        assert handler._get_client() == "client"
        assert calls["creds"] == ("/tmp/service.json", handler.SCOPES)
        assert calls["authorized"] == "creds"

    def test_get_sheet_opens_configured_sheet(self, monkeypatch):
        """_get_sheet opens the configured sheet."""
        class _FakeClient:
            """Client double with an opened sheet."""

            def open(self, name):
                """Return an object with a sheet1 worksheet."""
                assert name == handler.SHEET_NAME
                return type("Book", (), {"sheet1": "worksheet"})()

        monkeypatch.setattr(handler, "_get_client", lambda: _FakeClient())

        assert handler._get_sheet() == "worksheet"

    def test_verify_connection_unavailable(self, monkeypatch):
        """Missing gspread dependency returns an unavailable status."""
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", False)

        result = verify_connection()

        assert result == {"ok": False, "error": "gspread not installed"}

    def test_verify_connection_success(self, monkeypatch):
        """Valid sheet access returns headers and row count."""
        sheet = _ResultSheet(records=[{"player_name": "A"}, {"player_name": "B"}])
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", True)
        monkeypatch.setattr(handler, "_get_sheet", lambda: sheet)

        result = verify_connection()

        assert result["ok"] is True
        assert result["headers"] == handler.HEADERS
        assert result["row_count"] == 2

    def test_verify_connection_error(self, monkeypatch):
        """Sheet read failures return an error response."""
        sheet = _ResultSheet(raise_on={"row_values"})
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", True)
        monkeypatch.setattr(handler, "_get_sheet", lambda: sheet)

        result = verify_connection()

        assert result["ok"] is False
        assert "row read failed" in result["error"]

    def test_save_game_result_unavailable(self, monkeypatch):
        """Missing gspread dependency prevents result writes."""
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", False)

        assert save_game_result("Alex", "win", 52, 0) == "error"

    def test_save_game_result_inserts_headers_and_appends(self, monkeypatch):
        """Result writes repair missing headers and append a result row."""
        sheet = _ResultSheet(headers=["wrong"])
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", True)
        monkeypatch.setattr(handler, "_get_sheet", lambda: sheet)

        result = save_game_result("Alex", "win", 52, 0)

        assert result == "success"
        assert sheet.inserted_rows == [(handler.HEADERS, 1)]
        assert sheet.appended_rows[0][:4] == ["Alex", "win", 52, 0]
        assert sheet.appended_rows[0][4].endswith("UTC")

    def test_save_game_result_error(self, monkeypatch):
        """Append failures return error."""
        sheet = _ResultSheet(raise_on={"append_row"})
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", True)
        monkeypatch.setattr(handler, "_get_sheet", lambda: sheet)

        assert save_game_result("Alex", "loss", 0, 52) == "error"

    def test_get_results_unavailable(self, monkeypatch):
        """Missing gspread dependency returns no results."""
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", False)

        assert get_results() == []

    def test_get_results_success(self, monkeypatch):
        """Result records are returned from the sheet."""
        records = [{"player_name": "Alex", "result": "win"}]
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", True)
        monkeypatch.setattr(handler, "_get_sheet", lambda: _ResultSheet(records=records))

        assert get_results() == records

    def test_get_results_error(self, monkeypatch):
        """Record read failures return an empty list."""
        monkeypatch.setattr(handler, "GSPREAD_AVAILABLE", True)
        monkeypatch.setattr(handler, "_get_sheet", lambda: _ResultSheet(raise_on={"get_all_records"}))

        assert get_results() == []

    def test_get_leaderboard_sorts_by_wins_and_limits(self, monkeypatch):
        """Leaderboard aggregates games and sorts by win count."""
        records = [
            {"player_name": "Alex", "result": "win"},
            {"player_name": "Blair", "result": "loss"},
            {"player_name": "Alex", "result": "win"},
            {"player_name": "Casey", "result": "win"},
            {"result": "win"},
        ]
        monkeypatch.setattr(handler, "get_results", lambda: records)

        result = get_leaderboard(limit=2)

        assert result == [
            {"player_name": "Alex", "wins": 2, "games": 2},
            {"player_name": "Casey", "wins": 1, "games": 1},
        ]


#functionality 1 — saveGameState

class TestSaveGameState:
    """Tests for initial game-state persistence."""

    def test_success_returns_saved(self):
        """Happy path: valid game state -> { status: 'saved' }."""
        result = save_game_state(_sample_game_state())
        assert result == {"status": "saved"}

    def test_two_sessions_both_saved(self):
        """Two different sessions can each be persisted."""
        r1 = save_game_state(_sample_game_state("sess-A"))
        r2 = save_game_state(_sample_game_state("sess-B"))
        assert r1 == {"status": "saved"}
        assert r2 == {"status": "saved"}

    def test_write_error_on_missing_key(self, monkeypatch):
        """Missing required key in payload triggers write_error."""
        import src.storage.storage_handler as h
        # Force the worksheet to raise
        class _BrokenWS:
            """Worksheet double that raises during writes."""

            def append_row(self, _):
                """Raise an error to simulate a failed worksheet write."""
                raise RuntimeError("boom")

            def col_values(self, _):
                """Return no stored session IDs."""
                return []
        monkeypatch.setattr(h, "_get_worksheet", lambda: _BrokenWS())
        result = save_game_state({})   # incomplete payload
        assert result == {"status": "write_error"}

#functionality 2 — updateAfterPlay

class TestUpdateAfterPlay:
    """Tests for persisting state after a card play."""

    def _setup(self, session_id: str = "sess-play-001"):
        """Create a saved session and return its ID."""
        save_game_state(_sample_game_state(session_id))
        return session_id

    def test_success_human_plays(self):
        """Happy path: human plays a card -> { status: 'saved' }."""
        sid = self._setup()
        result = update_after_play(
            session_id=sid,
            player_id="human",
            removed_card={"rank": "5", "suit": "Hearts"},
            updated_pile=[{"rank": "5", "suit": "Hearts"}],
            next_turn="cpu",
            eliminated_player=None,
            human_hand_size=25,
            cpu_hand_size=26,
        )
        assert result == {"status": "saved"}

    def test_success_cpu_plays(self):
        """CPU play also saves successfully."""
        sid = self._setup("sess-play-002")
        result = update_after_play(
            session_id=sid,
            player_id="cpu",
            removed_card={"rank": "K", "suit": "Spades"},
            updated_pile=[{"rank": "K", "suit": "Spades"}],
            next_turn="human",
            eliminated_player=None,
            human_hand_size=26,
            cpu_hand_size=25,
        )
        assert result == {"status": "saved"}

    def test_write_error_on_unknown_session(self):
        """Updating a session that was never saved returns write_error."""
        result = update_after_play(
            session_id="nonexistent-session",
            player_id="human",
            removed_card={"rank": "2", "suit": "Clubs"},
            updated_pile=[],
            next_turn="cpu",
            eliminated_player=None,
            human_hand_size=25,
            cpu_hand_size=26,
        )
        assert result == {"status": "write_error"}

    def test_write_error_on_update_exception(self, monkeypatch):
        """Worksheet update exceptions are converted to write_error."""
        class _BrokenUpdateWS:
            """Worksheet double that finds the session but fails updates."""

            def col_values(self, _):
                """Return a matching session row."""
                return ["session_id", "sess-play-error"]

            def update_cell(self, *_):
                """Raise an update error."""
                raise RuntimeError("update failed")

        monkeypatch.setattr(handler, "_get_worksheet", lambda: _BrokenUpdateWS())

        result = update_after_play(
            session_id="sess-play-error",
            player_id="human",
            removed_card={"rank": "2", "suit": "Clubs"},
            updated_pile=[],
            next_turn="cpu",
            eliminated_player=None,
            human_hand_size=25,
            cpu_hand_size=26,
        )

        assert result == {"status": "write_error"}

    def test_eliminated_player_sets_complete(self):
        """When eliminatedPlayer is set, storage records status as complete."""
        sid = self._setup("sess-play-003")
        result = update_after_play(
            session_id=sid,
            player_id="human",
            removed_card={"rank": "A", "suit": "Diamonds"},
            updated_pile=[],
            next_turn="cpu",
            eliminated_player="human",
            human_hand_size=0,
            cpu_hand_size=26,
        )
        assert result == {"status": "saved"}

#functionity3 — updateAfterSlap

class TestUpdateAfterSlap:
    """Tests for persisting state after slap resolution."""

    def _setup(self, session_id: str = "sess-slap-001"):
        """Create a saved session and return its ID."""
        save_game_state(_sample_game_state(session_id))
        return session_id

    def _slap_payload(self, session_id: str, winner: str = "human",
                      player_status: str = "active") -> dict:
        """Build a valid slap-result payload."""
        return {
            "sessionId":    session_id,
            "winnerId":     winner,
            "humanHand":    [{"rank": "2", "suit": "Hearts"}] * 28,
            "cpuHand":      [{"rank": "3", "suit": "Clubs"}]  * 24,
            "updatedPile":  [],
            "playerStatus": player_status,
        }

    def test_valid_slap_saves_successfully(self):
        """Valid slap outcome persists correctly."""
        sid = self._setup()
        result = update_after_slap(self._slap_payload(sid))
        assert result == {"status": "saved"}

    def test_invalid_slap_penalty_saves(self):
        """Invalid slap with penalty also persists."""
        sid = self._setup("sess-slap-002")
        payload = self._slap_payload(sid)
        payload["winnerId"] = None
        result = update_after_slap(payload)
        assert result == {"status": "saved"}

    def test_write_error_on_unknown_session(self):
        """Slap update for unknown session returns write_error."""
        result = update_after_slap(self._slap_payload("ghost-session"))
        assert result == {"status": "write_error"}

    def test_write_error_on_update_exception(self, monkeypatch):
        """Worksheet update exceptions are converted to write_error."""
        class _BrokenUpdateWS:
            """Worksheet double that finds the session but fails updates."""

            def col_values(self, _):
                """Return a matching session row."""
                return ["session_id", "sess-slap-error"]

            def update_cell(self, *_):
                """Raise an update error."""
                raise RuntimeError("update failed")

        monkeypatch.setattr(handler, "_get_worksheet", lambda: _BrokenUpdateWS())

        result = update_after_slap(self._slap_payload("sess-slap-error"))

        assert result == {"status": "write_error"}

    def test_eliminated_player_status(self):
        """Eliminated player status is accepted and saved."""
        sid = self._setup("sess-slap-003")
        result = update_after_slap(self._slap_payload(sid, player_status="eliminated"))
        assert result == {"status": "saved"}

#functionality 4 - markGameComplete

class TestMarkGameComplete:
    """Tests for marking a saved game complete."""

    def _setup(self, session_id: str = "sess-end-001"):
        """Create a saved session and return its ID."""
        save_game_state(_sample_game_state(session_id))
        return session_id

    def _final_state(self, human: int = 52, cpu: int = 0) -> dict:
        """Build a final-state payload with configurable hand sizes."""
        return {"humanHandSize": human, "cpuHandSize": cpu, "pile": []}

    def test_human_wins_saved(self):
        """Human win result saves successfully."""
        sid = self._setup()
        result = mark_game_complete(sid, "human", self._final_state(52, 0))
        assert result == {"status": "saved"}

    def test_cpu_wins_saved(self):
        """CPU win result saves successfully."""
        sid = self._setup("sess-end-002")
        result = mark_game_complete(sid, "cpu", self._final_state(0, 52))
        assert result == {"status": "saved"}

    def test_write_error_on_unknown_session(self):
        """Completing an unknown session returns write_error."""
        result = mark_game_complete("ghost-session", "human", self._final_state())
        assert result == {"status": "write_error"}

    def test_write_error_on_update_exception(self, monkeypatch):
        """Worksheet update exceptions are converted to write_error."""
        class _BrokenUpdateWS:
            """Worksheet double that finds the session but fails updates."""

            def col_values(self, _):
                """Return a matching session row."""
                return ["session_id", "sess-end-error"]

            def update_cell(self, *_):
                """Raise an update error."""
                raise RuntimeError("update failed")

        monkeypatch.setattr(handler, "_get_worksheet", lambda: _BrokenUpdateWS())

        result = mark_game_complete("sess-end-error", "human", self._final_state())

        assert result == {"status": "write_error"}

    def test_complete_after_play_sequence(self):
        """A full save->play->complete sequence all returns saved."""
        sid = self._setup("sess-end-003")
        r1 = update_after_play(
            session_id=sid,
            player_id="human",
            removed_card={"rank": "5", "suit": "Hearts"},
            updated_pile=[],
            next_turn="cpu",
            eliminated_player=None,
            human_hand_size=25,
            cpu_hand_size=26,
        )
        r2 = mark_game_complete(sid, "cpu", self._final_state(0, 52))
        assert r1 == {"status": "saved"}
        assert r2 == {"status": "saved"}
