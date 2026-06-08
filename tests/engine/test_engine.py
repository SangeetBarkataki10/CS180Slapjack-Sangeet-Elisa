"""
Tests for the Slapjack game engine.
Run: pytest tests/ -v
"""

import pytest
from src.engine.engine import SlapjackEngine, GameState, Card, build_deck


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_state(player_hand=None, cpu_hand=None, pile=None, whose_turn="player"):
    """Build a GameState with defaults useful for focused engine tests."""
    return GameState(
        player_hand=player_hand or [],
        cpu_hand=cpu_hand or [],
        pile=pile or [],
        whose_turn=whose_turn,
        status="playing",
        message="",
    )


def jack_of_spades():
    """Return a Jack card for valid-slap scenarios."""
    return Card("J", "♠")


def two_of_hearts():
    """Return a non-Jack card for invalid-slap scenarios."""
    return Card("2", "♥")


# ── Deck tests ───────────────────────────────────────────────────────────────

def test_deck_has_52_cards():
    """A newly built deck contains all 52 standard cards."""
    deck = build_deck()
    assert len(deck) == 52


def test_deck_has_4_jacks():
    """A newly built deck contains four Jacks."""
    deck = build_deck()
    jacks = [c for c in deck if c.is_jack()]
    assert len(jacks) == 4


def test_new_game_deals_evenly():
    """A new game deals 26 cards to each player and starts with an empty pile."""
    state = SlapjackEngine.new_game()
    assert len(state.player_hand) == 26
    assert len(state.cpu_hand) == 26
    assert len(state.pile) == 0


def test_new_game_starts_as_player_turn():
    """A new game starts as an active player turn."""
    state = SlapjackEngine.new_game()
    assert state.whose_turn == "player"
    assert state.status == "playing"


def test_game_state_to_dict_includes_counts_and_top_card():
    """Serialized game state includes counts, status, and top-card details."""
    state = make_state(
        player_hand=[Card("A", "♠")],
        cpu_hand=[Card("K", "♣")],
        pile=[jack_of_spades()],
    )
    state.message = "Ready"
    state.last_slap_result = "valid"

    data = state.to_dict()

    assert data == {
        "player_hand_count": 1,
        "cpu_hand_count": 1,
        "pile_count": 1,
        "top_card": {"rank": "J", "suit": "♠", "is_jack": True},
        "whose_turn": "player",
        "status": "playing",
        "message": "Ready",
        "last_slap_result": "valid",
    }


# ── Play card tests ───────────────────────────────────────────────────────────

def test_player_play_card_moves_to_pile():
    """Playing as the player moves the top player card onto the pile."""
    state = make_state(player_hand=[two_of_hearts(), Card("3", "♠")], cpu_hand=[Card("5", "♣")])
    state = SlapjackEngine.play_card(state)
    assert len(state.pile) == 1
    assert state.pile[0].rank == "2"
    assert len(state.player_hand) == 1


def test_player_play_card_switches_turn_to_cpu():
    """After the player plays, the turn changes to the CPU."""
    state = make_state(player_hand=[two_of_hearts()], cpu_hand=[Card("5", "♣")])
    state = SlapjackEngine.play_card(state)
    assert state.whose_turn == "cpu"


def test_cpu_play_card_moves_to_pile():
    """Playing as the CPU moves the top CPU card onto the pile."""
    state = make_state(player_hand=[Card("5", "♣")], cpu_hand=[Card("K", "♦")], whose_turn="cpu")
    state = SlapjackEngine.play_card(state)
    assert len(state.pile) == 1
    assert state.pile[0].rank == "K"
    assert state.whose_turn == "player"


def test_play_card_no_hand_sets_status():
    """A player with no cards loses when asked to play."""
    state = make_state(player_hand=[], cpu_hand=[Card("5", "♣")])
    state = SlapjackEngine.play_card(state)
    assert state.status == "cpu_won"


def test_play_card_finished_game_noops():
    """Playing after a game is over leaves status unchanged and explains it."""
    state = make_state(player_hand=[Card("5", "♣")], cpu_hand=[Card("6", "♣")])
    state.status = "player_won"

    state = SlapjackEngine.play_card(state)

    assert state.status == "player_won"
    assert state.message == "Game is already over."


def test_cpu_play_card_no_hand_sets_player_won():
    """CPU with no cards loses when asked to play."""
    state = make_state(player_hand=[Card("5", "♣")], cpu_hand=[], whose_turn="cpu")

    state = SlapjackEngine.play_card(state)

    assert state.status == "player_won"
    assert state.message == "CPU has no cards left. You win!"


def test_cpu_play_card_jack_prompts_player_to_slap():
    """When CPU plays a Jack, the message prompts the player to slap."""
    state = make_state(player_hand=[Card("5", "♣")], cpu_hand=[jack_of_spades()], whose_turn="cpu")

    state = SlapjackEngine.play_card(state)

    assert state.whose_turn == "player"
    assert "A Jack appeared" in state.message


# ── Slap tests ────────────────────────────────────────────────────────────────

def test_valid_slap_on_jack_awards_pile():
    """A player slap on a Jack awards the pile to the player."""
    jack = jack_of_spades()
    other = two_of_hearts()
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[Card("5", "♣")],
        pile=[other, jack],
    )
    state = SlapjackEngine.player_slap(state)
    assert state.last_slap_result == "valid"
    assert len(state.pile) == 0
    assert len(state.player_hand) > 1  # won the pile cards


def test_valid_slap_message_uses_singular_card():
    """A valid slap on a one-card pile reports 1 card."""
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[Card("5", "♣")],
        pile=[jack_of_spades()],
    )

    state = SlapjackEngine.player_slap(state)

    assert state.message == "✅ Good slap! You won 1 card!"


def test_valid_slap_message_uses_plural_cards():
    """A valid slap on a multi-card pile reports the exact plural card count."""
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[Card("5", "♣")],
        pile=[two_of_hearts(), Card("4", "♣"), jack_of_spades()],
    )

    state = SlapjackEngine.player_slap(state)

    assert state.message == "✅ Good slap! You won 3 cards!"


def test_invalid_slap_on_non_jack_applies_penalty():
    """A player slap on a non-Jack removes a penalty card."""
    non_jack = two_of_hearts()
    state = make_state(
        player_hand=[Card("3", "♠"), Card("4", "♣")],
        cpu_hand=[Card("5", "♣")],
        pile=[non_jack],
    )
    before_player = len(state.player_hand)
    state = SlapjackEngine.player_slap(state)
    assert state.last_slap_result == "penalty"
    assert len(state.player_hand) < before_player


def test_slap_empty_pile_applies_penalty():
    """A player slap on an empty pile applies a penalty."""
    state = make_state(player_hand=[Card("3", "♠"), Card("4", "♣")], cpu_hand=[Card("5", "♣")], pile=[])
    before = len(state.player_hand)
    state = SlapjackEngine.player_slap(state)
    assert state.last_slap_result == "penalty"
    assert len(state.player_hand) < before


def test_player_slap_finished_game_noops():
    """Player slap after the game is over leaves status unchanged."""
    state = make_state(player_hand=[Card("3", "♠")], cpu_hand=[Card("5", "♣")], pile=[jack_of_spades()])
    state.status = "cpu_won"

    state = SlapjackEngine.player_slap(state)

    assert state.status == "cpu_won"
    assert state.message == "Game is already over."


# ── CPU slap tests ────────────────────────────────────────────────────────────

def test_cpu_slap_valid_on_jack():
    """A CPU slap on a Jack awards the pile to the CPU."""
    jack = jack_of_spades()
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[Card("5", "♣")],
        pile=[two_of_hearts(), jack],
    )
    state = SlapjackEngine.cpu_slap(state)
    assert state.last_slap_result == "cpu_valid"
    assert len(state.pile) == 0
    assert len(state.cpu_hand) > 1


def test_cpu_slap_message_uses_singular_card():
    """A CPU slap on a one-card pile reports 1 card."""
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[Card("5", "♣")],
        pile=[jack_of_spades()],
    )

    state = SlapjackEngine.cpu_slap(state)

    assert state.message == "🤖 CPU slapped the Jack and won 1 card!"


def test_cpu_slap_message_uses_plural_cards():
    """A CPU slap on a multi-card pile reports the exact plural card count."""
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[Card("5", "♣")],
        pile=[two_of_hearts(), Card("4", "♣"), jack_of_spades()],
    )

    state = SlapjackEngine.cpu_slap(state)

    assert state.message == "🤖 CPU slapped the Jack and won 3 cards!"


def test_cpu_should_slap_true_on_jack():
    """CPU slap decision is true when the top pile card is a Jack."""
    state = make_state(pile=[jack_of_spades()])
    assert SlapjackEngine.cpu_should_slap(state) is True


def test_cpu_should_slap_false_on_non_jack():
    """CPU slap decision is false when the top pile card is not a Jack."""
    state = make_state(pile=[two_of_hearts()])
    assert SlapjackEngine.cpu_should_slap(state) is False


def test_cpu_should_slap_false_empty_pile():
    """CPU slap decision is false when the pile is empty."""
    state = make_state(pile=[])
    assert SlapjackEngine.cpu_should_slap(state) is False


def test_cpu_slap_finished_game_noops():
    """CPU slap after the game is over returns the state unchanged."""
    state = make_state(player_hand=[Card("3", "♠")], cpu_hand=[Card("5", "♣")], pile=[jack_of_spades()])
    state.status = "player_won"

    result = SlapjackEngine.cpu_slap(state)

    assert result is state
    assert result.status == "player_won"


def test_cpu_slap_empty_pile_noops():
    """CPU slap with an empty pile returns the state unchanged."""
    state = make_state(player_hand=[Card("3", "♠")], cpu_hand=[Card("5", "♣")], pile=[])

    result = SlapjackEngine.cpu_slap(state)

    assert result is state
    assert result.last_slap_result is None


def test_cpu_penalty_moves_card_to_player():
    """Applying a CPU penalty transfers one CPU card to the player."""
    state = make_state(player_hand=[Card("3", "♠")], cpu_hand=[Card("5", "♣"), Card("6", "♣")])

    result = SlapjackEngine._apply_penalty(state, "cpu")

    assert len(result.cpu_hand) == 1
    assert result.player_hand[-1].rank == "5"


# ── Win condition tests ───────────────────────────────────────────────────────

def test_player_wins_when_cpu_runs_out():
    """The player wins after taking the pile when the CPU has no cards."""
    jack = jack_of_spades()
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[],
        pile=[jack],
    )
    state = SlapjackEngine.player_slap(state)
    assert state.status == "player_won"


def test_cpu_wins_when_player_runs_out():
    """The CPU wins after taking the pile when the player has no cards."""
    jack = jack_of_spades()
    state = make_state(
        player_hand=[],
        cpu_hand=[Card("5", "♣")],
        pile=[jack],
    )
    state = SlapjackEngine.cpu_slap(state)
    assert state.status == "cpu_won"


def test_game_not_over_mid_game():
    """A normal new game remains in playing status."""
    state = SlapjackEngine.new_game()
    assert state.status == "playing"
