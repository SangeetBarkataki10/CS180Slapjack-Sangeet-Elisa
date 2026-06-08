"""
Slapjack Game Engine
Single-player vs CPU. Slap rule: Jack only.
"""

import random
from dataclasses import dataclass, field
from typing import Optional


SUITS = ["♠", "♥", "♦", "♣"]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


@dataclass
class Card:
    """A single playing card with a rank and suit."""

    rank: str
    suit: str

    def is_jack(self) -> bool:
        """Return True when this card is a Jack."""
        return self.rank == "J"

    def to_dict(self) -> dict:
        """Serialize this card for JSON responses and session storage."""
        return {"rank": self.rank, "suit": self.suit, "is_jack": self.is_jack()}

    def __repr__(self):
        """Return a compact rank/suit display for messages and debugging."""
        return f"{self.rank}{self.suit}"


def build_deck() -> list[Card]:
    """Create and shuffle a standard 52-card deck."""
    deck = [Card(rank, suit) for suit in SUITS for rank in RANKS]
    random.shuffle(deck)
    return deck


@dataclass
class GameState:
    """Mutable state for one Slapjack game."""

    player_hand: list[Card] = field(default_factory=list)
    cpu_hand: list[Card] = field(default_factory=list)
    pile: list[Card] = field(default_factory=list)
    whose_turn: str = "player"  # "player" or "cpu"
    status: str = "playing"     # "playing", "player_won", "cpu_won"
    message: str = ""
    last_slap_result: Optional[str] = None  # "valid", "penalty", None

    def to_dict(self) -> dict:
        """Serialize the public game state for API responses."""
        top_card = self.pile[-1].to_dict() if self.pile else None
        return {
            "player_hand_count": len(self.player_hand),
            "cpu_hand_count": len(self.cpu_hand),
            "pile_count": len(self.pile),
            "top_card": top_card,
            "whose_turn": self.whose_turn,
            "status": self.status,
            "message": self.message,
            "last_slap_result": self.last_slap_result,
        }


class SlapjackEngine:
    """
    Core game logic. Stateless methods that operate on GameState.
    """

    @staticmethod
    def new_game() -> GameState:
        """Create a fresh shuffled game with 26 cards per side."""
        deck = build_deck()
        mid = len(deck) // 2
        state = GameState(
            player_hand=deck[:mid],
            cpu_hand=deck[mid:],
            pile=[],
            whose_turn="player",
            status="playing",
            message="Game started! It's your turn — play a card.",
        )
        return state

    @staticmethod
    def play_card(state: GameState) -> GameState:
        """Active player plays the top card from their hand onto the pile."""
        if state.status != "playing":
            state.message = "Game is already over."
            return state

        if state.whose_turn == "player":
            if not state.player_hand:
                state.status = "cpu_won"
                state.message = "You have no cards left. CPU wins!"
                return state
            card = state.player_hand.pop(0)
            state.pile.append(card)
            state.last_slap_result = None
            state.message = f"You played {card}. "
            state.whose_turn = "cpu"

        elif state.whose_turn == "cpu":
            if not state.cpu_hand:
                state.status = "player_won"
                state.message = "CPU has no cards left. You win!"
                return state
            card = state.cpu_hand.pop(0)
            state.pile.append(card)
            state.last_slap_result = None
            state.message = f"CPU played {card}. "
            state.whose_turn = "player"

        # After playing, CPU auto-slaps if the top card is a Jack
        if state.whose_turn == "player" and state.pile and state.pile[-1].is_jack():
            # CPU reacts — give player a chance first (handled by frontend timing)
            # We mark that a jack is on top; CPU will slap via cpu_action
            state.message += "A Jack appeared! Slap it!"

        return state

    @staticmethod
    def player_slap(state: GameState) -> GameState:
        """Player attempts to slap the pile."""
        if state.status != "playing":
            state.message = "Game is already over."
            return state

        if not state.pile:
            state.message = "No cards to slap! You lose a card as penalty."
            state.last_slap_result = "penalty"
            return SlapjackEngine._apply_penalty(state, "player")

        top = state.pile[-1]
        if top.is_jack():
            # Valid slap — player wins the pile
            pile_size = len(state.pile)
            state.last_slap_result = "valid"
            state = SlapjackEngine._award_pile(state, "player")
            card_word = "card" if pile_size == 1 else "cards"
            state.message = f"✅ Good slap! You won {pile_size} {card_word}!"
            state.whose_turn = "player"
        else:
            # Invalid slap — penalty
            state.last_slap_result = "penalty"
            state.message = f"❌ Wrong slap on {top}! You lose a card."
            state = SlapjackEngine._apply_penalty(state, "player")

        state = SlapjackEngine._check_win(state)
        return state

    @staticmethod
    def cpu_slap(state: GameState) -> GameState:
        """CPU attempts to slap (called internally after CPU plays or after a delay)."""
        if state.status != "playing":
            return state

        if not state.pile:
            return state

        top = state.pile[-1]
        if top.is_jack():
            state.last_slap_result = "cpu_valid"
            pile_size = len(state.pile)
            state = SlapjackEngine._award_pile(state, "cpu")
            card_word = "card" if pile_size == 1 else "cards"
            state.message = f"🤖 CPU slapped the Jack and won {pile_size} {card_word}!"
            state.whose_turn = "cpu"

        state = SlapjackEngine._check_win(state)
        return state

    @staticmethod
    def _award_pile(state: GameState, winner: str) -> GameState:
        """Give all pile cards to the winner, shuffled to bottom of their hand."""
        won_cards = state.pile[:]
        random.shuffle(won_cards)
        state.pile = []
        if winner == "player":
            state.player_hand.extend(won_cards)
        else:
            state.cpu_hand.extend(won_cards)
        return state

    @staticmethod
    def _apply_penalty(state: GameState, loser: str) -> GameState:
        """Loser gives top card of their hand to the bottom of opponent's hand."""
        if loser == "player":
            if state.player_hand:
                card = state.player_hand.pop(0)
                state.cpu_hand.append(card)
        else:
            if state.cpu_hand:
                card = state.cpu_hand.pop(0)
                state.player_hand.append(card)
        return state

    @staticmethod
    def _check_win(state: GameState) -> GameState:
        """Update status and message if either player has won."""
        if not state.player_hand and not state.pile:
            state.status = "cpu_won"
            state.message = "You're out of cards. CPU wins!"
        elif not state.cpu_hand and not state.pile:
            state.status = "player_won"
            state.message = "CPU is out of cards. You win! 🎉"
        return state

    @staticmethod
    def cpu_should_slap(state: GameState) -> bool:
        """Returns True if the CPU should slap (i.e. top card is a Jack)."""
        return bool(state.pile and state.pile[-1].is_jack())
