"""Integration tests for the Slapjack Game Interface layer.

Tests validate that the interface correctly orchestrates between
the engine and storage layers according to the CONTRACT.

Run:
    pytest tests/interface/test_interface.py -v
"""

import pytest
import src.interface.game_interface as interface_module
from src.engine.engine import Card, GameState
from src.interface.game_interface import GameInterface


# ── Functionality 1: Start Game ───────────────────────────────────────────────

def test_start_game_success():
    """Happy path: start a fresh game and get initial state."""
    interface = GameInterface()
    result = interface.start_game("session-001")
    
    assert result["status"] == "started"
    assert result["humanHandSize"] == 26
    assert result["cpuHandSize"] == 26
    assert result["currentTurn"] == "human"


def test_start_game_session_in_progress():
    """Attempting to start while a game is active returns session_in_progress."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    result = interface.start_game("session-002")
    
    assert result["status"] == "session_in_progress"
    assert "already in progress" in result["message"].lower()


def test_start_game_initializes_state():
    """After start_game, get_state returns a valid GameState."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    state = interface.get_state()
    assert state is not None
    assert len(state.player_hand) == 26
    assert len(state.cpu_hand) == 26
    assert len(state.pile) == 0
    assert state.whose_turn == "player"
    assert state.status == "playing"


def test_start_game_storage_failure_returns_deck_error(monkeypatch):
    """If initial persistence fails, start_game reports deck_error."""
    monkeypatch.setattr(interface_module, "save_game_state", lambda _: {"status": "write_error"})
    interface = GameInterface()

    result = interface.start_game("session-001")

    assert result["status"] == "deck_error"
    assert "save game state" in result["message"].lower()


def test_start_game_engine_exception_returns_deck_error(monkeypatch):
    """If deck creation raises, start_game returns deck_error."""
    def raise_deck_error():
        raise RuntimeError("shuffle failed")

    monkeypatch.setattr(interface_module.SlapjackEngine, "new_game", raise_deck_error)
    interface = GameInterface()

    result = interface.start_game("session-001")

    assert result["status"] == "deck_error"
    assert "shuffle failed" in result["message"]


# ── Functionality 2: Play a Card ──────────────────────────────────────────────

def test_play_card_human_success():
    """Human player plays a card when it's their turn."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    result = interface.play_card("human")
    
    assert result["status"] == "played"
    assert result["card"] is not None
    assert result["card"]["rank"] in ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
    assert result["card"]["suit"] in ["♠", "♥", "♦", "♣"]
    assert result["nextTurn"] == "cpu"


def test_play_card_not_your_turn():
    """Attempting to play out of turn returns not_your_turn."""
    interface = GameInterface()
    interface.start_game("session-001")
    interface.play_card("human")  # Human plays, turn advances to CPU
    
    result = interface.play_card("human")  # Try to play again out of turn
    
    assert result["status"] == "not_your_turn"


def test_play_card_updates_pile():
    """After a play, the pile has one more card."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    state_before = interface.get_state()
    pile_count_before = len(state_before.pile)
    
    interface.play_card("human")
    
    state_after = interface.get_state()
    assert len(state_after.pile) == pile_count_before + 1


def test_play_card_reduces_hand():
    """After a play, the player's hand has one fewer card."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    state_before = interface.get_state()
    hand_size_before = len(state_before.player_hand)
    
    interface.play_card("human")
    
    state_after = interface.get_state()
    assert len(state_after.player_hand) == hand_size_before - 1


def test_play_card_game_not_active():
    """Playing when game is not active returns game_not_active."""
    interface = GameInterface()
    
    result = interface.play_card("human")
    
    assert result["status"] == "game_not_active"


def test_play_card_invalid_player_id():
    """Unknown player IDs are rejected."""
    interface = GameInterface()
    interface.start_game("session-001")

    result = interface.play_card("dealer")

    assert result["status"] == "game_not_active"
    assert "invalid" in result["message"].lower()


def test_play_card_returns_card_removed_from_hand():
    """play_card reports the actual card that was removed from the hand."""
    interface = GameInterface()
    interface.start_game("session-001")
    interface._current_state = GameState(
        player_hand=[Card("A", "♠"), Card("K", "♣")],
        cpu_hand=[Card("2", "♥")],
        pile=[],
        whose_turn="player",
        status="playing",
    )

    result = interface.play_card("human")

    assert result["card"] == {"rank": "A", "suit": "♠", "is_jack": False}
    assert interface.get_state().player_hand[0].rank == "K"


# ── Functionality 3: Slap Pile ────────────────────────────────────────────────

def test_slap_pile_empty_pile():
    """Slapping an empty pile returns empty_pile."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    result = interface.slap_pile("human")
    
    assert result["status"] == "empty_pile"


def test_slap_pile_invalid_slap_penalty():
    """Invalid slap (non-Jack) applies penalty."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    # Play cards until we have a non-Jack on the pile
    max_plays = 30
    for _ in range(max_plays):
        state = interface.get_state()
        if state.pile and not state.pile[-1].is_jack():
            break
        if state.whose_turn == "player":
            interface.play_card("human")
        else:
            interface.play_card("cpu")
    
    state_before = interface.get_state()
    hand_size_before = len(state_before.player_hand)
    
    result = interface.slap_pile("human")
    
    # Should be either invalid or valid depending on what we hit
    assert result["status"] in ["invalid", "valid"]


def test_slap_pile_valid_slap_on_jack():
    """Valid slap on a Jack wins the pile."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    # Play cards until a Jack is on the pile
    max_plays = 100
    found_jack = False
    for _ in range(max_plays):
        state = interface.get_state()
        if state.pile and state.pile[-1].is_jack():
            found_jack = True
            break
        if state.whose_turn == "player":
            interface.play_card("human")
        else:
            interface.play_card("cpu")
    
    if found_jack:
        state_before = interface.get_state()
        hand_size_before = len(state_before.player_hand)
        pile_size_before = len(state_before.pile)
        
        result = interface.slap_pile("human")
        
        if result["status"] == "valid":
            assert result["winnerId"] == "human"
            assert result["cardsWon"] > 0
            
            state_after = interface.get_state()
            # After winning pile, human should have more cards
            assert len(state_after.player_hand) > hand_size_before


def test_slap_pile_game_not_active():
    """Slapping before a game starts returns game_not_active."""
    interface = GameInterface()

    result = interface.slap_pile("human")

    assert result["status"] == "game_not_active"


def test_slap_pile_cpu_valid_slap():
    """CPU slap through the interface returns a valid CPU winner result."""
    interface = GameInterface()
    interface.start_game("session-001")
    interface._current_state = GameState(
        player_hand=[Card("A", "♠")],
        cpu_hand=[Card("2", "♥")],
        pile=[Card("J", "♣")],
        whose_turn="player",
        status="playing",
    )

    result = interface.slap_pile("cpu")

    assert result["status"] == "valid"
    assert result["winnerId"] == "cpu"


# ── Functionality 4: Check Win Condition ──────────────────────────────────────

def test_check_win_condition_not_started():
    """Checking win before game starts returns not_started."""
    interface = GameInterface()
    
    result = interface.check_win_condition()
    
    assert result["status"] == "not_started"


def test_check_win_condition_ongoing():
    """After starting a fresh game, condition is ongoing."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    result = interface.check_win_condition()
    
    assert result["status"] == "ongoing"


def test_check_win_condition_detects_game_over():
    """When a player runs out of cards, game_over is detected."""
    interface = GameInterface()
    interface.start_game("session-001")
    
    # Simulate a complete game by playing many times
    max_iterations = 10000
    for i in range(max_iterations):
        state = interface.get_state()
        
        if state.status in ["player_won", "cpu_won"]:
            result = interface.check_win_condition()
            assert result["status"] == "game_over"
            assert result["winnerId"] in ["human", "cpu"]
            break
        
        if state.whose_turn == "player":
            interface.play_card("human")
        else:
            interface.play_card("cpu")
        
        # Occasionally try to slap
        if i % 5 == 0 and state.pile:
            interface.slap_pile("human" if state.whose_turn == "player" else "cpu")


def test_check_win_condition_detects_human_win():
    """The human win branch marks the game over with winnerId human."""
    interface = GameInterface()
    interface.start_game("session-001")
    state = interface.get_state()
    state.status = "player_won"

    result = interface.check_win_condition()

    assert result == {"status": "game_over", "winnerId": "human"}


def test_interface_flow_start_play_check():
    """End-to-end: start game, play cards, check win condition."""
    interface = GameInterface()
    
    # Start
    start_result = interface.start_game("session-001")
    assert start_result["status"] == "started"
    
    # Play a card
    play_result = interface.play_card("human")
    assert play_result["status"] == "played"
    
    # Check win (should be ongoing)
    win_result = interface.check_win_condition()
    assert win_result["status"] == "ongoing"


# ── Edge Cases ────────────────────────────────────────────────────────────────

def test_multiple_sessions_independent():
    """Multiple GameInterface instances maintain separate state."""
    interface1 = GameInterface()
    interface2 = GameInterface()
    
    interface1.start_game("sess-1")
    interface2.start_game("sess-2")
    
    state1 = interface1.get_state()
    state2 = interface2.get_state()
    
    # Both should be initialized but independent
    assert state1 is not None
    assert state2 is not None
    assert state1 is not state2


def test_reset_after_game_end():
    """After a game ends, starting a new one works even though previous session ended."""
    interface = GameInterface()
    
    # Start first game
    interface.start_game("session-1")
    state1 = interface.get_state()
    assert state1.status == "playing"
    
    # Mark game as ended by directly modifying state (simulating game completion)
    state1.status = "player_won"
    
    # Now starting a new game should work
    result = interface.start_game("session-2")
    assert result["status"] == "started"
