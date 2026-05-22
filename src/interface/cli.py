"""Slapjack Game CLI Interface

The CLI provides an interactive terminal interface for the full Slapjack game stack.

Architecture position:
    cli -> interface (GameInterface) -> engine -> storage

This module handles user I/O, formats game state for display, and orchestrates
game flow through the interface layer.
"""

from __future__ import annotations
from src.interface.game_interface import GameInterface

_WELCOME_BANNER = """
╔════════════════════════════════════════╗
║        SLAPJACK CARD GAME              ║
║  Type 'help' for commands or 'quit'    ║
╚════════════════════════════════════════╝
"""

_HELP_TEXT = """
COMMANDS:
  start                     - Start a new game
  play                      - Play a card (on your turn)
  slap                      - Slap the pile
  status / state            - Show game state
  help                      - Show this help
  quit / exit               - Exit the game
"""


def format_game_state(state) -> str:
    """Format current game state for display."""
    if state is None:
        return "No active game."

    lines = [
        "─" * 40,
        f"Your cards: {len(state.player_hand):2d}  |  CPU cards: {len(state.cpu_hand):2d}",
        f"Pile: {len(state.pile):2d} cards",
    ]
    
    if state.pile:
        top_card = state.pile[-1]
        lines.append(f"Top card: {top_card.rank}{top_card.suit}")
    else:
        lines.append("Top card: (empty)")
    
    lines.append(f"Turn: {'YOUR TURN' if state.whose_turn == 'player' else 'CPU turn'}")
    lines.append(f"Status: {state.status}")
    
    if state.message:
        lines.append(f"Message: {state.message}")
    
    lines.append("─" * 40)
    return "\n".join(lines)


def format_result(result: dict, state=None) -> str:
    """Convert a game result dict to human-readable string."""
    status = result.get("status", "unknown")
    message = result.get("message", "")
    
    lines = []
    
    if status == "started":
        lines.append(f"✓ Game started!")
        lines.append(f"  You: {result.get('humanHandSize', 26)} cards")
        lines.append(f"  CPU: {result.get('cpuHandSize', 26)} cards")
    
    elif status == "played":
        card = result.get("card")
        if card:
            lines.append(f"✓ Card played: {card['rank']}{card['suit']}")
        lines.append(f"  Next turn: {result.get('nextTurn')}")
    
    elif status == "valid":
        lines.append(f"✓ Valid slap! {result.get('winnerId')} wins!")
        lines.append(f"  Cards won: {result.get('cardsWon')}")
    
    elif status == "invalid":
        lines.append(f"✗ Invalid slap!")
        lines.append(f"  {result.get('slapperId')} loses {result.get('penaltyCards')} card(s)")
        if result.get("eliminated"):
            lines.append(f"  {result.get('slapperId')} is eliminated!")
    
    elif status == "game_over":
        lines.append(f"🎉 GAME OVER! {result.get('winnerId')} WINS!")
    
    elif status == "ongoing":
        lines.append("Game continues...")
    
    elif status == "not_started":
        lines.append("No active game. Type 'start' to begin.")
    
    elif status == "not_your_turn":
        lines.append(f"✗ {message}")
    
    elif status == "session_in_progress":
        lines.append(f"✗ {message}")
    
    elif status == "empty_pile":
        lines.append(f"✗ Nothing to slap!")
    
    elif status == "game_not_active":
        lines.append(f"✗ {message}")
    
    else:
        if message:
            lines.append(message)
        else:
            lines.append(f"Status: {status}")
    
    return "\n".join(lines)


def run_cli():
    """Run interactive Slapjack CLI session."""
    interface = GameInterface()
    
    print(_WELCOME_BANNER)
    
    try:
        while True:
            try:
                user_input = input("\n> ").strip().lower()
            except EOFError:
                print("\nGoodbye!")
                break
            
            if not user_input:
                continue
            
            if user_input in ("quit", "exit"):
                print("Goodbye!")
                break
            
            if user_input == "help":
                print(_HELP_TEXT)
                continue
            
            if user_input == "start":
                result = interface.start_game("cli-session")
                print(format_result(result))
                if result["status"] == "started":
                    state = interface.get_state()
                    print(format_game_state(state))
            
            elif user_input == "play":
                state = interface.get_state()
                if state is None or state.status != "playing":
                    print("✗ No active game. Type 'start' first.")
                    continue
                
                if state.whose_turn != "player":
                    print("✗ It's not your turn.")
                    continue
                
                result = interface.play_card("human")
                print(format_result(result))
                
                # Check win condition
                win_result = interface.check_win_condition()
                if win_result["status"] == "game_over":
                    print(format_result(win_result))
                else:
                    # Auto-trigger CPU play if it's now CPU's turn
                    state = interface.get_state()
                    if state.whose_turn == "cpu":
                        print("\nCPU is playing...")
                        cpu_result = interface.play_card("cpu")
                        print(format_result(cpu_result))
                        state = interface.get_state()
                        print(format_game_state(state))
                        
                        # Check win again after CPU play
                        win_result = interface.check_win_condition()
                        if win_result["status"] == "game_over":
                            print(format_result(win_result))
            
            elif user_input == "slap":
                state = interface.get_state()
                if state is None or state.status != "playing":
                    print("✗ No active game. Type 'start' first.")
                    continue
                
                result = interface.slap_pile("human")
                print(format_result(result))
                
                # Check win condition
                win_result = interface.check_win_condition()
                if win_result["status"] == "game_over":
                    print(format_result(win_result))
                else:
                    state = interface.get_state()
                    print(format_game_state(state))
            
            elif user_input in ("status", "state"):
                state = interface.get_state()
                print(format_game_state(state))
            
            else:
                print(f"Unknown command: {user_input}")
                print("Type 'help' for available commands.")
    
    except KeyboardInterrupt:
        print("\n\nGoodbye!")


if __name__ == "__main__":
    run_cli()
