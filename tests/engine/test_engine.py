"""
Tests for the Slapjack game engine.
Run: pytest tests/ -v
"""

import pytest
from src.engine.engine import SlapjackEngine, GameState, Card, build_deck


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_state(player_hand=None, cpu_hand=None, pile=None, whose_turn="player"):
    return GameState(
        player_hand=player_hand or [],
        cpu_hand=cpu_hand or [],
        pile=pile or [],
        whose_turn=whose_turn,
        status="playing",
        message="",
    )


def jack_of_spades():
    return Card("J", "♠")


def two_of_hearts():
    return Card("2", "♥")


# ── Deck tests ───────────────────────────────────────────────────────────────

def test_deck_has_52_cards():
    deck = build_deck()
    assert len(deck) == 52


def test_deck_has_4_jacks():
    deck = build_deck()
    jacks = [c for c in deck if c.is_jack()]
    assert len(jacks) == 4


def test_new_game_deals_evenly():
    state = SlapjackEngine.new_game()
    assert len(state.player_hand) == 26
    assert len(state.cpu_hand) == 26
    assert len(state.pile) == 0


def test_new_game_starts_as_player_turn():
    state = SlapjackEngine.new_game()
    assert state.whose_turn == "player"
    assert state.status == "playing"


# ── Play card tests ───────────────────────────────────────────────────────────

def test_player_play_card_moves_to_pile():
    state = make_state(player_hand=[two_of_hearts(), Card("3", "♠")], cpu_hand=[Card("5", "♣")])
    state = SlapjackEngine.play_card(state)
    assert len(state.pile) == 1
    assert state.pile[0].rank == "2"
    assert len(state.player_hand) == 1


def test_player_play_card_switches_turn_to_cpu():
    state = make_state(player_hand=[two_of_hearts()], cpu_hand=[Card("5", "♣")])
    state = SlapjackEngine.play_card(state)
    assert state.whose_turn == "cpu"


def test_cpu_play_card_moves_to_pile():
    state = make_state(player_hand=[Card("5", "♣")], cpu_hand=[Card("K", "♦")], whose_turn="cpu")
    state = SlapjackEngine.play_card(state)
    assert len(state.pile) == 1
    assert state.pile[0].rank == "K"
    assert state.whose_turn == "player"


def test_play_card_no_hand_sets_status():
    state = make_state(player_hand=[], cpu_hand=[Card("5", "♣")])
    state = SlapjackEngine.play_card(state)
    assert state.status == "cpu_won"


# ── Slap tests ────────────────────────────────────────────────────────────────

def test_valid_slap_on_jack_awards_pile():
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


def test_invalid_slap_on_non_jack_applies_penalty():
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
    state = make_state(player_hand=[Card("3", "♠"), Card("4", "♣")], cpu_hand=[Card("5", "♣")], pile=[])
    before = len(state.player_hand)
    state = SlapjackEngine.player_slap(state)
    assert state.last_slap_result == "penalty"
    assert len(state.player_hand) < before


# ── CPU slap tests ────────────────────────────────────────────────────────────

def test_cpu_slap_valid_on_jack():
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


def test_cpu_should_slap_true_on_jack():
    state = make_state(pile=[jack_of_spades()])
    assert SlapjackEngine.cpu_should_slap(state) is True


def test_cpu_should_slap_false_on_non_jack():
    state = make_state(pile=[two_of_hearts()])
    assert SlapjackEngine.cpu_should_slap(state) is False


def test_cpu_should_slap_false_empty_pile():
    state = make_state(pile=[])
    assert SlapjackEngine.cpu_should_slap(state) is False


# ── Win condition tests ───────────────────────────────────────────────────────

def test_player_wins_when_cpu_runs_out():
    jack = jack_of_spades()
    state = make_state(
        player_hand=[Card("3", "♠")],
        cpu_hand=[],
        pile=[jack],
    )
    state = SlapjackEngine.player_slap(state)
    assert state.status == "player_won"


def test_cpu_wins_when_player_runs_out():
    jack = jack_of_spades()
    state = make_state(
        player_hand=[],
        cpu_hand=[Card("5", "♣")],
        pile=[jack],
    )
    state = SlapjackEngine.cpu_slap(state)
    assert state.status == "cpu_won"


def test_game_not_over_mid_game():
    state = SlapjackEngine.new_game()
    assert state.status == "playing"
