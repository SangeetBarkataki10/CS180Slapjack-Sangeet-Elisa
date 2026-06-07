"""Tests for the interactive CLI formatting and command loop."""

import builtins

import pytest

import src.interface.cli as cli
from src.engine.engine import Card, GameState


def _state(whose_turn="player", pile=None, message=""):
    """Build a small state for CLI display tests."""
    return GameState(
        player_hand=[Card("A", "♠")],
        cpu_hand=[Card("K", "♣")],
        pile=pile or [],
        whose_turn=whose_turn,
        status="playing",
        message=message,
    )


def test_format_game_state_none():
    """None state displays as no active game."""
    assert cli.format_game_state(None) == "No active game."


def test_format_game_state_with_empty_pile():
    """Game state formatting includes counts and empty top card."""
    output = cli.format_game_state(_state())

    assert "Your cards:  1" in output
    assert "Top card: (empty)" in output
    assert "YOUR TURN" in output


def test_format_game_state_with_top_card_cpu_turn_and_message():
    """Game state formatting includes top card, CPU turn, and message."""
    output = cli.format_game_state(_state(whose_turn="cpu", pile=[Card("J", "♥")], message="Slap it"))

    assert "Top card: J♥" in output
    assert "CPU turn" in output
    assert "Message: Slap it" in output


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"status": "started", "humanHandSize": 26, "cpuHandSize": 26}, "Game started"),
        ({"status": "played", "card": {"rank": "A", "suit": "♠"}, "nextTurn": "cpu"}, "Card played: A♠"),
        ({"status": "played", "card": None, "nextTurn": "cpu"}, "Next turn: cpu"),
        ({"status": "valid", "winnerId": "human", "cardsWon": 3}, "Valid slap"),
        ({"status": "invalid", "slapperId": "human", "penaltyCards": 1, "eliminated": True}, "is eliminated"),
        ({"status": "game_over", "winnerId": "human"}, "GAME OVER"),
        ({"status": "ongoing"}, "Game continues"),
        ({"status": "not_started"}, "No active game"),
        ({"status": "not_your_turn", "message": "Wait"}, "Wait"),
        ({"status": "session_in_progress", "message": "Already"}, "Already"),
        ({"status": "empty_pile"}, "Nothing to slap"),
        ({"status": "game_not_active", "message": "Inactive"}, "Inactive"),
        ({"status": "custom", "message": "Custom message"}, "Custom message"),
        ({"status": "custom"}, "Status: custom"),
    ],
)
def test_format_result_statuses(result, expected):
    """Each CLI result status maps to useful display text."""
    assert expected in cli.format_result(result)


def test_run_cli_eof_exits(monkeypatch, capsys):
    """EOF input exits the CLI loop."""
    monkeypatch.setattr(builtins, "input", lambda _: (_ for _ in ()).throw(EOFError()))

    cli.run_cli()

    assert "Goodbye" in capsys.readouterr().out


def test_run_cli_keyboard_interrupt_exits(monkeypatch, capsys):
    """KeyboardInterrupt is handled with a goodbye message."""
    monkeypatch.setattr(builtins, "input", lambda _: (_ for _ in ()).throw(KeyboardInterrupt()))

    cli.run_cli()

    assert "Goodbye" in capsys.readouterr().out


def test_run_cli_basic_commands(monkeypatch, capsys):
    """The command loop handles help, status, blank input, unknown input, and quit."""
    inputs = iter(["", "help", "status", "wat", "quit"])
    monkeypatch.setattr(builtins, "input", lambda _: next(inputs))

    cli.run_cli()

    output = capsys.readouterr().out
    assert "COMMANDS" in output
    assert "No active game" in output
    assert "Unknown command: wat" in output
    assert "Goodbye" in output


def test_run_cli_start_play_slap_flow(monkeypatch, capsys):
    """The CLI command loop can start, play, auto-play CPU, slap, and show state."""
    class _FakeInterface:
        """Scripted interface for exercising CLI command branches."""

        def __init__(self):
            """Initialize scripted state."""
            self.state = _state()

        def start_game(self, session_id):
            """Start command result."""
            assert session_id == "cli-session"
            return {"status": "started", "humanHandSize": 1, "cpuHandSize": 1}

        def get_state(self):
            """Return current scripted state."""
            return self.state

        def play_card(self, player_id):
            """Return a played result and advance state for CPU auto-play."""
            if player_id == "human":
                self.state.whose_turn = "cpu"
                return {"status": "played", "card": {"rank": "A", "suit": "♠"}, "nextTurn": "cpu"}
            self.state.whose_turn = "player"
            return {"status": "played", "card": {"rank": "K", "suit": "♣"}, "nextTurn": "human"}

        def check_win_condition(self):
            """Keep the scripted game ongoing."""
            return {"status": "ongoing"}

        def slap_pile(self, player_id):
            """Return a scripted invalid slap result."""
            return {"status": "invalid", "slapperId": player_id, "penaltyCards": 1, "eliminated": False}

    inputs = iter(["start", "play", "slap", "state", "quit"])
    monkeypatch.setattr(cli, "GameInterface", _FakeInterface)
    monkeypatch.setattr(builtins, "input", lambda _: next(inputs))

    cli.run_cli()

    output = capsys.readouterr().out
    assert "Game started" in output
    assert "CPU is playing" in output
    assert "Invalid slap" in output
    assert "Your cards" in output


def test_run_cli_play_and_slap_without_active_game(monkeypatch, capsys):
    """Play and slap commands report when no game is active."""
    inputs = iter(["play", "slap", "quit"])
    monkeypatch.setattr(builtins, "input", lambda _: next(inputs))

    cli.run_cli()

    output = capsys.readouterr().out
    assert output.count("No active game. Type 'start' first.") == 2


def test_run_cli_play_rejects_cpu_turn(monkeypatch, capsys):
    """Play command reports when it is not the player's turn."""
    class _FakeInterface:
        """Scripted interface with CPU turn state."""

        def __init__(self):
            """Initialize CPU-turn state."""
            self.state = _state(whose_turn="cpu")

        def get_state(self):
            """Return CPU-turn state."""
            return self.state

    inputs = iter(["play", "quit"])
    monkeypatch.setattr(cli, "GameInterface", _FakeInterface)
    monkeypatch.setattr(builtins, "input", lambda _: next(inputs))

    cli.run_cli()

    assert "It's not your turn" in capsys.readouterr().out


def test_run_cli_play_game_over_branch(monkeypatch, capsys):
    """Play command prints game-over results when check_win_condition ends the game."""
    class _FakeInterface:
        """Scripted interface that ends after player play."""

        def __init__(self):
            """Initialize player-turn state."""
            self.state = _state()

        def get_state(self):
            """Return player-turn state."""
            return self.state

        def play_card(self, player_id):
            """Return a played result."""
            return {"status": "played", "card": {"rank": "A", "suit": "♠"}, "nextTurn": "cpu"}

        def check_win_condition(self):
            """Return a game-over result."""
            return {"status": "game_over", "winnerId": "human"}

    inputs = iter(["play", "quit"])
    monkeypatch.setattr(cli, "GameInterface", _FakeInterface)
    monkeypatch.setattr(builtins, "input", lambda _: next(inputs))

    cli.run_cli()

    assert "GAME OVER" in capsys.readouterr().out


def test_run_cli_cpu_auto_play_game_over_branch(monkeypatch, capsys):
    """Play command prints game-over results after the automatic CPU play."""
    class _FakeInterface:
        """Scripted interface that ends after CPU auto-play."""

        def __init__(self):
            """Initialize player-turn state and call counter."""
            self.state = _state()
            self.checks = 0

        def get_state(self):
            """Return current scripted state."""
            return self.state

        def play_card(self, player_id):
            """Advance through human and CPU play results."""
            if player_id == "human":
                self.state.whose_turn = "cpu"
                return {"status": "played", "card": {"rank": "A", "suit": "♠"}, "nextTurn": "cpu"}
            self.state.whose_turn = "player"
            return {"status": "played", "card": {"rank": "K", "suit": "♣"}, "nextTurn": "human"}

        def check_win_condition(self):
            """Return ongoing before CPU auto-play and game-over after it."""
            self.checks += 1
            if self.checks == 1:
                return {"status": "ongoing"}
            return {"status": "game_over", "winnerId": "cpu"}

    inputs = iter(["play", "quit"])
    monkeypatch.setattr(cli, "GameInterface", _FakeInterface)
    monkeypatch.setattr(builtins, "input", lambda _: next(inputs))

    cli.run_cli()

    output = capsys.readouterr().out
    assert "CPU is playing" in output
    assert "GAME OVER" in output


def test_run_cli_slap_game_over_branch(monkeypatch, capsys):
    """Slap command prints game-over results when slap ends the game."""
    class _FakeInterface:
        """Scripted interface that ends after slap."""

        def __init__(self):
            """Initialize player-turn state."""
            self.state = _state()

        def get_state(self):
            """Return player-turn state."""
            return self.state

        def slap_pile(self, player_id):
            """Return a valid slap result."""
            return {"status": "valid", "winnerId": player_id, "cardsWon": 1}

        def check_win_condition(self):
            """Return a game-over result."""
            return {"status": "game_over", "winnerId": "human"}

    inputs = iter(["slap", "quit"])
    monkeypatch.setattr(cli, "GameInterface", _FakeInterface)
    monkeypatch.setattr(builtins, "input", lambda _: next(inputs))

    cli.run_cli()

    assert "GAME OVER" in capsys.readouterr().out
