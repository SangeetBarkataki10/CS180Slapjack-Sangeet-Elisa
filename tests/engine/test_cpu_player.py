"""Tests for CPU action selection, including Gemini fallback behavior."""

import pytest

import src.engine.cpu_player as cpu_player
from src.engine.engine import Card, GameState


def make_state(player_hand=None, cpu_hand=None, pile=None, whose_turn="cpu", status="playing"):
    """Build a compact GameState for CPU decision tests."""
    return GameState(
        player_hand=player_hand or [Card("A", "♠")],
        cpu_hand=cpu_hand or [Card("2", "♣")],
        pile=pile or [],
        whose_turn=whose_turn,
        status=status,
    )


def test_deterministic_cpu_plays_on_cpu_turn():
    """The fallback CPU plays when it is CPU turn and there is no Jack."""
    assert cpu_player.deterministic_cpu_action(make_state()) == "play"


def test_deterministic_cpu_slaps_on_jack():
    """The fallback CPU slaps when the top card is a Jack."""
    state = make_state(pile=[Card("J", "♥")], whose_turn="player")

    assert cpu_player.deterministic_cpu_action(state) == "slap"


def test_deterministic_cpu_waits_when_not_cpu_turn():
    """The fallback CPU waits when it has no legal action."""
    state = make_state(whose_turn="player")

    assert cpu_player.deterministic_cpu_action(state) == "wait"


def test_deterministic_cpu_waits_when_game_over():
    """The fallback CPU waits after the game is over."""
    state = make_state(status="player_won")

    assert cpu_player.deterministic_cpu_action(state) == "wait"


def test_choose_cpu_action_normal_mode_ignores_gemini(monkeypatch):
    """Normal mode uses deterministic behavior even if Gemini is configured."""
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(cpu_player, "_ask_gemini_for_action", lambda _: "wait")

    assert cpu_player.choose_cpu_action(make_state(), mode="normal") == "play"


def test_choose_cpu_action_smart_mode_uses_legal_gemini_action(monkeypatch):
    """Smart mode returns Gemini's legal action."""
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(cpu_player, "_ask_gemini_for_action", lambda _: "slap")
    state = make_state(pile=[Card("J", "♥")], whose_turn="player")

    assert cpu_player.choose_cpu_action(state, mode="smart") == "slap"


def test_choose_cpu_action_smart_mode_falls_back_without_key(monkeypatch):
    """Smart mode falls back when no API key is configured."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(cpu_player, "_ask_gemini_for_action", lambda _: "wait")

    assert cpu_player.choose_cpu_action(make_state(), mode="smart") == "play"


def test_choose_cpu_action_smart_mode_falls_back_on_exception(monkeypatch):
    """Smart mode falls back when the Gemini call fails."""
    def raise_error(_):
        """Simulate an API failure."""
        raise RuntimeError("network down")

    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(cpu_player, "_ask_gemini_for_action", raise_error)

    assert cpu_player.choose_cpu_action(make_state(), mode="smart") == "play"


def test_choose_cpu_action_rejects_illegal_gemini_wait(monkeypatch):
    """A Gemini wait on CPU turn falls back to a legal play."""
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(cpu_player, "_ask_gemini_for_action", lambda _: "wait")

    assert cpu_player.choose_cpu_action(make_state(), mode="smart") == "play"


def test_choose_cpu_action_rejects_illegal_gemini_slap(monkeypatch):
    """A Gemini slap on a non-Jack falls back to a legal play."""
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(cpu_player, "_ask_gemini_for_action", lambda _: "slap")

    assert cpu_player.choose_cpu_action(make_state(), mode="smart") == "play"


@pytest.mark.parametrize(
    ("text", "action"),
    [
        ("play", "play"),
        ("SLAP.", "slap"),
        ("wait, because nothing is legal", "wait"),
        ("do something else", "wait"),
        ("", "wait"),
    ],
)
def test_normalize_action(text, action):
    """Gemini text is normalized to an allowed action."""
    assert cpu_player._normalize_action(text) == action


def test_build_prompt_contains_relevant_public_state():
    """The Gemini prompt contains the compact public game state."""
    state = make_state(pile=[Card("J", "♦")], whose_turn="player")

    prompt = cpu_player._build_prompt(state)

    assert "Return exactly one lowercase word" in prompt
    assert "Top card rank: J" in prompt
    assert "Top card suit: ♦" in prompt
    assert "Whose turn: player" in prompt


def test_is_legal_action_rejects_unknown_action():
    """Unknown actions are never legal."""
    assert cpu_player._is_legal_action("dance", make_state()) is False


def test_is_legal_action_rejects_play_when_not_cpu_turn():
    """Play is legal only on the CPU turn."""
    assert cpu_player._is_legal_action("play", make_state(whose_turn="player")) is False


def test_ask_gemini_for_action_uses_sdk(monkeypatch):
    """The Gemini SDK wrapper sends the prompt and normalizes the response."""
    calls = {}

    class _FakeModels:
        """Gemini model endpoint double."""

        @staticmethod
        def generate_content(model, contents):
            """Record the request and return a fake response."""
            calls["model"] = model
            calls["contents"] = contents
            return type("Response", (), {"text": "slap"})()

    class _FakeClient:
        """Gemini client double."""

        def __init__(self, api_key):
            """Record API key and attach fake model endpoint."""
            calls["api_key"] = api_key
            self.models = _FakeModels()

    fake_genai = type("FakeGenAI", (), {"Client": _FakeClient})
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    monkeypatch.setitem(__import__("sys").modules, "google", type("Google", (), {"genai": fake_genai})())

    action = cpu_player._ask_gemini_for_action(make_state(pile=[Card("J", "♣")]))

    assert action == "slap"
    assert calls["api_key"] == "fake-key"
    assert calls["model"] == "gemini-test"
    assert "CPU hand count" in calls["contents"]
