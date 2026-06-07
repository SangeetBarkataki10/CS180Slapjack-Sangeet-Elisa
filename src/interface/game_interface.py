"""Slapjack Game Interface Layer

The interface layer provides game orchestration and coordination between
the engine (game logic) and storage (persistence).

Architecture position:
    interface -> engine -> storage

This layer:
- Manages game session state
- Coordinates engine operations with storage
- Validates turn order and game status
- Formats results for presentation
"""

from src.engine.engine import SlapjackEngine, GameState
from src.storage.storage_handler import (
    save_game_state,
    update_after_play,
    update_after_slap,
    mark_game_complete,
)


class GameInterface:
    """High-level game API coordinating engine and storage."""

    def __init__(self):
        """Initialize an interface with no active game session."""
        self._current_state: GameState | None = None
        self._session_id: str | None = None

    def start_game(self, session_id: str = "default") -> dict:
        """Start a new game session.

        Returns:
            - success: { status: "started", humanHandSize: 26, cpuHandSize: 26, currentTurn: "human" }
            - session_in_progress: { status: "session_in_progress", message: str }
            - deck_error: { status: "deck_error", message: str }
        """
        if self._current_state is not None and self._current_state.status == "playing":
            return {
                "status": "session_in_progress",
                "message": "A game is already in progress. Start over?",
            }

        try:
            self._session_id = session_id
            self._current_state = SlapjackEngine.new_game()

            # Persist initial state
            game_state_payload = {
                "sessionId": session_id,
                "humanHand": [c.to_dict() for c in self._current_state.player_hand],
                "cpuHand": [c.to_dict() for c in self._current_state.cpu_hand],
                "pile": [],
                "currentTurn": "human",
                "status": "active",
            }
            result = save_game_state(game_state_payload)
            if result.get("status") != "saved":
                return {"status": "deck_error", "message": "Failed to save game state."}

            return {
                "status": "started",
                "humanHandSize": len(self._current_state.player_hand),
                "cpuHandSize": len(self._current_state.cpu_hand),
                "currentTurn": "human",
            }
        except Exception as e:
            return {"status": "deck_error", "message": f"Deck error: {str(e)}"}

    def play_card(self, player_id: str) -> dict:
        """Human player plays a card.

        Args:
            player_id: "human" or "cpu"

        Returns:
            - success: { status: "played", card: { suit, rank }, nextTurn: str }
            - not_your_turn: { status: "not_your_turn", message: str }
            - game_not_active: { status: "game_not_active", message: str }
        """
        if self._current_state is None or self._current_state.status != "playing":
            return {
                "status": "game_not_active",
                "message": "Game has not started or is already over.",
            }

        # Map player_id to engine convention
        if player_id == "human":
            engine_player = "player"
        elif player_id == "cpu":
            engine_player = "cpu"
        else:
            return {"status": "game_not_active", "message": "Invalid player_id."}

        if self._current_state.whose_turn != engine_player:
            return {
                "status": "not_your_turn",
                "message": f"It is not {player_id}'s turn.",
            }

        # Capture the card before the engine mutates the hand.
        if engine_player == "player":
            played_card = self._current_state.player_hand[0] if self._current_state.player_hand else None
        else:
            played_card = self._current_state.cpu_hand[0] if self._current_state.cpu_hand else None

        self._current_state = SlapjackEngine.play_card(self._current_state)

        # Persist the play
        if played_card:
            update_after_play(
                session_id=self._session_id,
                player_id=engine_player,
                removed_card=played_card.to_dict(),
                updated_pile=[c.to_dict() for c in self._current_state.pile],
                next_turn=self._current_state.whose_turn,
                eliminated_player=None,
                human_hand_size=len(self._current_state.player_hand),
                cpu_hand_size=len(self._current_state.cpu_hand),
            )

        return {
            "status": "played",
            "card": played_card.to_dict() if played_card else None,
            "nextTurn": "human" if self._current_state.whose_turn == "player" else "cpu",
        }

    def slap_pile(self, player_id: str, timestamp: int = 0) -> dict:
        """Attempt to slap the pile.

        Args:
            player_id: "human" or "cpu"
            timestamp: timestamp of the slap for tie-breaking

        Returns:
            - valid_slap: { status: "valid", winnerId: str, cardsWon: int }
            - invalid_slap: { status: "invalid", slapperId: str, penaltyCards: int, eliminated: bool }
            - empty_pile: { status: "empty_pile", message: str }
            - game_not_active: { status: "game_not_active", message: str }
        """
        if self._current_state is None or self._current_state.status != "playing":
            return {"status": "game_not_active", "message": "Game is not active."}

        engine_player = "player" if player_id == "human" else "cpu"

        if not self._current_state.pile:
            return {"status": "empty_pile", "message": "Nothing to slap."}

        before_state = self._current_state

        # Attempt slap
        if engine_player == "player":
            self._current_state = SlapjackEngine.player_slap(self._current_state)
        else:
            self._current_state = SlapjackEngine.cpu_slap(self._current_state)

        # Determine result
        last_result = self._current_state.last_slap_result

        if last_result == "valid" or last_result == "cpu_valid":
            cards_won = len(before_state.pile) + 1
            update_after_slap(
                {
                    "sessionId": self._session_id,
                    "winnerId": engine_player,
                    "humanHand": [c.to_dict() for c in self._current_state.player_hand],
                    "cpuHand": [c.to_dict() for c in self._current_state.cpu_hand],
                    "updatedPile": [c.to_dict() for c in self._current_state.pile],
                    "playerStatus": "active",
                }
            )
            return {
                "status": "valid",
                "winnerId": player_id,
                "cardsWon": cards_won,
            }
        elif last_result == "penalty":
            penalty_cards = 1
            eliminated = len(self._current_state.player_hand if engine_player == "player" else self._current_state.cpu_hand) == 0
            update_after_slap(
                {
                    "sessionId": self._session_id,
                    "winnerId": None,
                    "humanHand": [c.to_dict() for c in self._current_state.player_hand],
                    "cpuHand": [c.to_dict() for c in self._current_state.cpu_hand],
                    "updatedPile": [c.to_dict() for c in self._current_state.pile],
                    "playerStatus": "eliminated" if eliminated else "active",
                }
            )
            return {
                "status": "invalid",
                "slapperId": player_id,
                "penaltyCards": penalty_cards,
                "eliminated": eliminated,
            }

        return {"status": "game_not_active", "message": "Unexpected slap result."}

    def check_win_condition(self) -> dict:
        """Check if the game is over.

        Returns:
            - winner_found: { status: "game_over", winnerId: "human" | "cpu" }
            - no_winner: { status: "ongoing" }
            - game_not_started: { status: "not_started" }
        """
        if self._current_state is None:
            return {"status": "not_started"}

        if self._current_state.status == "player_won":
            mark_game_complete(
                session_id=self._session_id,
                winner_id="human",
                final_state={
                    "humanHandSize": len(self._current_state.player_hand),
                    "cpuHandSize": len(self._current_state.cpu_hand),
                    "pile": [c.to_dict() for c in self._current_state.pile],
                },
            )
            return {"status": "game_over", "winnerId": "human"}
        elif self._current_state.status == "cpu_won":
            mark_game_complete(
                session_id=self._session_id,
                winner_id="cpu",
                final_state={
                    "humanHandSize": len(self._current_state.player_hand),
                    "cpuHandSize": len(self._current_state.cpu_hand),
                    "pile": [c.to_dict() for c in self._current_state.pile],
                },
            )
            return {"status": "game_over", "winnerId": "cpu"}

        return {"status": "ongoing"}

    def get_state(self) -> GameState | None:
        """Return the current game state."""
        return self._current_state
