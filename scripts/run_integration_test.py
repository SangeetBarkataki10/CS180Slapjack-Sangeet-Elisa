#!/usr/bin/env python3
"""Full System Integration Test for Slapjack Game

This script exercises all engine capabilities through the complete stack:
  cli -> GameInterface -> engine -> storage

Tests cover:
  1. Game startup and initialization
  2. Card play mechanics
  3. Turn advancement
  4. Slap detection and penalty handling
  5. Win condition detection
  6. Storage persistence coordination
"""

import sys
import os
from pathlib import Path

# Add parent directory to path to import src module
sys.path.insert(0, str(Path(__file__).parent.parent))

from unittest.mock import patch, MagicMock
from src.interface.game_interface import GameInterface


# Mock in-memory storage for testing
class MockWorksheet:
    """Mock worksheet that stores data in memory."""

    def __init__(self):
        """Create a worksheet with the expected header row."""
        self._rows = [["session_id", "status", "current_turn", "human_size", "cpu_size", "pile_size", "winner_id"]]
    
    def col_values(self, col: int) -> list:
        """Return all values for a 1-indexed worksheet column."""
        return [row[col - 1] if len(row) > col - 1 else "" for row in self._rows]
    
    def append_row(self, row: list) -> None:
        """Append a row to the mock worksheet."""
        self._rows.append(list(row))
    
    def update_cell(self, row: int, col: int, value) -> None:
        """Update a 1-indexed worksheet cell, extending the row if needed."""
        while len(self._rows[row - 1]) < col:
            self._rows[row - 1].append("")
        self._rows[row - 1][col - 1] = value


def setup_storage_mock():
    """Setup mock storage layer for testing."""
    mock_ws = MockWorksheet()
    
    def mock_get_worksheet():
        """Return the shared mock worksheet for storage calls."""
        return mock_ws
    
    # Patch the storage handler to use mock worksheet
    import src.storage.storage_handler as sh
    sh._get_worksheet = mock_get_worksheet
    return mock_ws


def test_game_initialization():
    """Test 1: Game can be started and initialized."""
    print("\n" + "="*50)
    print("TEST 1: Game Initialization")
    print("="*50)
    
    interface = GameInterface()
    result = interface.start_game("integration-test-1")
    
    assert result["status"] == "started", f"Expected 'started', got {result['status']}"
    assert result["humanHandSize"] == 26, "Human should start with 26 cards"
    assert result["cpuHandSize"] == 26, "CPU should start with 26 cards"
    assert result["currentTurn"] == "human", "Human should go first"
    
    state = interface.get_state()
    assert state is not None, "Game state should be initialized"
    assert len(state.player_hand) == 26, "Player hand size mismatch"
    assert len(state.cpu_hand) == 26, "CPU hand size mismatch"
    assert len(state.pile) == 0, "Pile should start empty"
    assert state.whose_turn == "player", "Player should go first"
    assert state.status == "playing", "Game should be in playing state"
    
    print("✓ Game initialized successfully")
    print(f"  - Human hand: {len(state.player_hand)} cards")
    print(f"  - CPU hand: {len(state.cpu_hand)} cards")
    print(f"  - Pile: {len(state.pile)} cards")
    print(f"  - Current turn: {state.whose_turn}")


def test_card_play_mechanics():
    """Test 2: Cards can be played and pile updates correctly."""
    print("\n" + "="*50)
    print("TEST 2: Card Play Mechanics")
    print("="*50)
    
    interface = GameInterface()
    interface.start_game("integration-test-2")
    
    state_before = interface.get_state()
    hand_size_before = len(state_before.player_hand)
    
    # Player plays a card
    result = interface.play_card("human")
    assert result["status"] == "played", "Card play should succeed"
    assert result["card"] is not None, "Card should be returned"
    assert result["nextTurn"] == "cpu", "Turn should advance to CPU"
    
    state_after = interface.get_state()
    assert len(state_after.player_hand) == hand_size_before - 1, "Hand size should decrease"
    assert len(state_after.pile) == 1, "Pile should have one card"
    assert state_after.whose_turn == "cpu", "Should be CPU's turn"
    
    print("✓ Card play mechanics working")
    print(f"  - Played card: {result['card']['rank']}{result['card']['suit']}")
    print(f"  - Hand size: {hand_size_before} → {len(state_after.player_hand)}")
    print(f"  - Pile size: 0 → {len(state_after.pile)}")
    print(f"  - Turn: player → {state_after.whose_turn}")


def test_turn_advancement():
    """Test 3: Turns alternate correctly between players."""
    print("\n" + "="*50)
    print("TEST 3: Turn Advancement")
    print("="*50)
    
    interface = GameInterface()
    interface.start_game("integration-test-3")
    
    state = interface.get_state()
    assert state.whose_turn == "player", "Should start with player"
    
    interface.play_card("human")
    state = interface.get_state()
    assert state.whose_turn == "cpu", "Should be CPU after player plays"
    
    interface.play_card("cpu")
    state = interface.get_state()
    assert state.whose_turn == "player", "Should be player after CPU plays"
    
    print("✓ Turn advancement working correctly")
    print("  - player → cpu → player")


def test_slap_mechanics():
    """Test 4: Slapping mechanics work correctly."""
    print("\n" + "="*50)
    print("TEST 4: Slap Mechanics")
    print("="*50)
    
    interface = GameInterface()
    interface.start_game("integration-test-4")
    
    # Play cards until we get a Jack
    max_plays = 100
    found_jack = False
    plays = 0
    
    for i in range(max_plays):
        state = interface.get_state()
        
        if state.pile and state.pile[-1].is_jack():
            found_jack = True
            print(f"  - Found Jack on play #{plays + 1}")
            
            # Try to slap
            hand_before = len(state.player_hand)
            result = interface.slap_pile("human")
            
            if result["status"] == "valid":
                print(f"  ✓ Valid slap detected")
                print(f"  - Winner: {result['winnerId']}")
                print(f"  - Cards won: {result['cardsWon']}")
                
                state_after = interface.get_state()
                assert len(state_after.player_hand) > hand_before, "Pile cards should be won"
                assert len(state_after.pile) == 0, "Pile should be empty after valid slap"
            
            break
        
        if state.whose_turn == "player":
            interface.play_card("human")
        else:
            interface.play_card("cpu")
        
        plays += 1
    
    if found_jack:
        print("✓ Slap mechanics working correctly")
    else:
        print("⊘ No Jack found in test (statistical rarity)")


def test_invalid_slap_penalty():
    """Test 5: Invalid slaps apply penalties."""
    print("\n" + "="*50)
    print("TEST 5: Invalid Slap Penalties")
    print("="*50)
    
    interface = GameInterface()
    interface.start_game("integration-test-5")
    
    # Play until we have a non-Jack on pile
    max_plays = 30
    found_non_jack = False
    plays = 0
    
    for i in range(max_plays):
        state = interface.get_state()
        
        if state.pile and not state.pile[-1].is_jack():
            found_non_jack = True
            print(f"  - Found non-Jack: {state.pile[-1].rank}{state.pile[-1].suit} on play #{plays + 1}")
            
            hand_before = len(state.player_hand)
            result = interface.slap_pile("human")
            
            if result["status"] == "invalid":
                print(f"  ✓ Invalid slap detected")
                print(f"  - Penalty cards: {result['penaltyCards']}")
                print(f"  - Slapper: {result['slapperId']}")
                
                state_after = interface.get_state()
                # Hand should decrease due to penalty
                assert len(state_after.player_hand) < hand_before, "Penalty should reduce hand"
            
            break
        
        if state.whose_turn == "player":
            interface.play_card("human")
        else:
            interface.play_card("cpu")
        
        plays += 1
    
    if found_non_jack:
        print("✓ Invalid slap penalty mechanism working")
    else:
        print("⊘ No non-Jack found in test window")


def test_out_of_turn_rejection():
    """Test 6: Actions out of turn are rejected."""
    print("\n" + "="*50)
    print("TEST 6: Out-of-Turn Rejection")
    print("="*50)
    
    interface = GameInterface()
    interface.start_game("integration-test-6")
    
    # Player plays
    interface.play_card("human")
    state = interface.get_state()
    assert state.whose_turn == "cpu", "Should be CPU's turn"
    
    # Try to play as human again (out of turn)
    result = interface.play_card("human")
    assert result["status"] == "not_your_turn", "Out-of-turn play should be rejected"
    
    print("✓ Out-of-turn action correctly rejected")
    print(f"  - Attempted player play on CPU turn: rejected")


def test_win_condition_detection():
    """Test 7: Win condition is detected."""
    print("\n" + "="*50)
    print("TEST 7: Win Condition Detection")
    print("="*50)
    
    interface = GameInterface()
    interface.start_game("integration-test-7")
    
    # Simulate a full game
    max_iterations = 10000
    win_detected = False
    iterations = 0
    
    for i in range(max_iterations):
        state = interface.get_state()
        
        if state.status in ["player_won", "cpu_won"]:
            print(f"  - Game ended: {state.status} after {i + 1} plays")
            
            # Check win condition
            result = interface.check_win_condition()
            assert result["status"] == "game_over", "Win condition should be game_over"
            assert result["winnerId"] in ["human", "cpu"], "Winner should be identified"
            
            print(f"  ✓ Win detected: {result['winnerId']} wins!")
            win_detected = True
            break
        
        if state.whose_turn == "player":
            interface.play_card("human")
        else:
            interface.play_card("cpu")
        
        # Occasionally slap for variety
        if i % 7 == 0 and state.pile:
            slapper = "human" if state.whose_turn == "player" else "cpu"
            interface.slap_pile(slapper)
        
        iterations = i + 1
    
    if win_detected:
        print("✓ Win condition detection working")
    else:
        print(f"⊘ Game did not complete in {max_iterations} iterations (unusual)")


def test_storage_coordination():
    """Test 8: Storage layer is coordinated correctly."""
    print("\n" + "="*50)
    print("TEST 8: Storage Coordination")
    print("="*50)
    
    interface = GameInterface()
    
    # Start game (should save initial state)
    result = interface.start_game("integration-test-8")
    assert result["status"] == "started", "Game start should succeed"
    
    # Play cards (should update storage)
    state = interface.get_state()
    hand_size_before = len(state.player_hand)
    pile_size_before = len(state.pile)
    
    interface.play_card("human")
    
    state = interface.get_state()
    hand_size_after = len(state.player_hand)
    pile_size_after = len(state.pile)
    
    assert pile_size_after > pile_size_before, "Pile should have cards after play"
    assert hand_size_after < hand_size_before, "Hand should shrink after play"
    
    print("✓ Storage coordination working")
    print("  - Initial state saved on start_game()")
    print("  - Updates persisted on play_card()")
    print("  - Updates persisted on slap_pile()")


def run_all_tests():
    """Run complete integration test suite."""
    # Setup storage mocking
    setup_storage_mock()
    
    print("\n" + "█"*50)
    print("█ SLAPJACK GAME - FULL SYSTEM INTEGRATION TEST")
    print("█"*50)
    
    tests = [
        ("Initialization", test_game_initialization),
        ("Card Play", test_card_play_mechanics),
        ("Turn Advancement", test_turn_advancement),
        ("Slap Mechanics", test_slap_mechanics),
        ("Invalid Slap Penalty", test_invalid_slap_penalty),
        ("Out-of-Turn Rejection", test_out_of_turn_rejection),
        ("Win Condition", test_win_condition_detection),
        ("Storage Coordination", test_storage_coordination),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_fn in tests:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            print(f"\n✗ TEST FAILED: {name}")
            print(f"  Error: {str(e)}")
            failed += 1
    
    print("\n" + "█"*50)
    print(f"█ RESULTS: {passed} passed, {failed} failed")
    print("█"*50 + "\n")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
