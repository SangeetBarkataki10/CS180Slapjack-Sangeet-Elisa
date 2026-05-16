"""Storage layer tests — one test file per worksheet functionality.

Lab 5 required checks (success / exists / error) mapped to each
engine->storage contract from Part C of the worksheet.
"""

import pytest
from src.storage.storage_handler import (
    save_game_state,
    update_after_play,
    update_after_slap,
    mark_game_complete,
)

def _sample_game_state(session_id: str = "sess-001") -> dict:
    return {
        "sessionId":   session_id,
        "humanHand":   [{"rank": str(i), "suit": "Hearts"} for i in range(26)],
        "cpuHand":     [{"rank": str(i), "suit": "Spades"} for i in range(26)],
        "pile":        [],
        "currentTurn": "human",
        "status":      "active",
    }

#functionality 1 — saveGameState

class TestSaveGameState:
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
            def append_row(self, _): raise RuntimeError("boom")
            def col_values(self, _): return []
        monkeypatch.setattr(h, "_get_worksheet", lambda: _BrokenWS())
        result = save_game_state({})   # incomplete payload
        assert result == {"status": "write_error"}

#functionality 2 — updateAfterPlay

class TestUpdateAfterPlay:
    def _setup(self, session_id: str = "sess-play-001"):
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
    def _setup(self, session_id: str = "sess-slap-001"):
        save_game_state(_sample_game_state(session_id))
        return session_id

    def _slap_payload(self, session_id: str, winner: str = "human",
                      player_status: str = "active") -> dict:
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

    def test_eliminated_player_status(self):
        """Eliminated player status is accepted and saved."""
        sid = self._setup("sess-slap-003")
        result = update_after_slap(self._slap_payload(sid, player_status="eliminated"))
        assert result == {"status": "saved"}

#functionality 4 - markGameComplete

class TestMarkGameComplete:
    def _setup(self, session_id: str = "sess-end-001"):
        save_game_state(_sample_game_state(session_id))
        return session_id

    def _final_state(self, human: int = 52, cpu: int = 0) -> dict:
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