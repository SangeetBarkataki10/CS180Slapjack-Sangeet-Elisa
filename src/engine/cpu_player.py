"""CPU decision adapter with optional Gemini-backed action selection."""

from __future__ import annotations

import os

from src.engine.engine import GameState, SlapjackEngine


ALLOWED_ACTIONS = {"play", "slap", "wait"}
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def choose_cpu_action(state: GameState, mode: str | None = None) -> str:
    """Choose the CPU's next action, using Gemini only in smart mode."""
    selected_mode = (mode or os.environ.get("CPU_PLAYER_MODE", "normal")).lower()
    if selected_mode != "smart" or not os.environ.get("GEMINI_API_KEY"):
        return deterministic_cpu_action(state)

    try:
        action = _ask_gemini_for_action(state)
    except Exception:
        return deterministic_cpu_action(state)

    if _is_legal_action(action, state):
        return action
    return deterministic_cpu_action(state)


def deterministic_cpu_action(state: GameState) -> str:
    """Return the rule-based fallback CPU action."""
    if state.status != "playing":
        return "wait"
    if SlapjackEngine.cpu_should_slap(state):
        return "slap"
    if state.whose_turn == "cpu":
        return "play"
    return "wait"


def _ask_gemini_for_action(state: GameState) -> str:
    """Ask Gemini for one constrained CPU action."""
    from google import genai

    model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=model,
        contents=_build_prompt(state),
    )
    return _normalize_action(getattr(response, "text", ""))


def _build_prompt(state: GameState) -> str:
    """Build a compact prompt describing only the public game state."""
    top_card = state.pile[-1] if state.pile else None
    top_rank = top_card.rank if top_card else "none"
    top_suit = top_card.suit if top_card else "none"

    return (
        "You are the CPU player in a game of Slapjack.\n"
        "Rules:\n"
        "- If the top pile card is a Jack, slapping is valid.\n"
        "- If the top pile card is not a Jack, slapping is a penalty.\n"
        "- If it is the CPU turn, the CPU may play one card.\n"
        "- Return exactly one lowercase word: play, slap, or wait.\n\n"
        "Game state:\n"
        f"- CPU hand count: {len(state.cpu_hand)}\n"
        f"- Player hand count: {len(state.player_hand)}\n"
        f"- Pile count: {len(state.pile)}\n"
        f"- Top card rank: {top_rank}\n"
        f"- Top card suit: {top_suit}\n"
        f"- Whose turn: {state.whose_turn}\n"
        f"- Game status: {state.status}\n\n"
        "What should the CPU do?"
    )


def _normalize_action(text: str) -> str:
    """Extract an allowed action from a Gemini text response."""
    cleaned = text.strip().lower()
    if cleaned in ALLOWED_ACTIONS:
        return cleaned
    first_word = cleaned.replace(".", " ").replace(",", " ").split()
    if first_word and first_word[0] in ALLOWED_ACTIONS:
        return first_word[0]
    return "wait"


def _is_legal_action(action: str, state: GameState) -> bool:
    """Return True when an action is allowed for the current state."""
    if action not in ALLOWED_ACTIONS:
        return False
    if action == "play":
        return state.status == "playing" and state.whose_turn == "cpu"
    if action == "slap":
        return state.status == "playing" and SlapjackEngine.cpu_should_slap(state)
    return state.status != "playing" or state.whose_turn != "cpu"
