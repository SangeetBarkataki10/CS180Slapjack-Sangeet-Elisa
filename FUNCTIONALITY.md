# Task 2 Worksheet (Submission File)

## Part A: Functionality

### Functionality 1: Start Game
- Input:
  - Human player clicks a Start Game button to begin a new session against the CPU
- Output:
  - Confirmation of game start with each player's initial hand size (for example: `"Game started. You vs. CPU. 26 cards each."`)
- Success:
  - A 52-card deck is shuffled and dealt evenly — 26 cards to the human and 26 to the CPU; game state is initialized and the human goes first
- Failure/Edge Cases:
  - Game is started while a session is already in progress -> prompt player to confirm restart; display `"A game is already in progress. Start over?"`
  - Deck state is corrupted on initialization -> return `"Deck error. Please restart the game."`

### Functionality 2: Play a Card
- Input:
  - The active player takes a "play" action — human clicks a Play button; CPU action is triggered automatically by the engine on its turn
- Output:
  - The played card is revealed and added to the top of the central pile; the display updates to show the new top card and whose turn it is next
- Success:
  - The top card of the active player's hand is moved to the central pile and the turn advances to the other player
- Failure/Edge Cases:
  - Human attempts to play out of turn -> action is rejected; display `"It is not your turn."`
  - Active player's hand is empty -> that player loses; display `"You ran out of cards. CPU wins!"` or `"CPU ran out of cards. You win!"`

### Functionality 3: Slap the Pile
- Input:
  - Human submits a slap action at any time (clicks a Slap button or presses a designated key); CPU independently decides to slap based on its internal reaction timing
- Output:
  - Valid slap (human wins): display `"You slapped first! You win the pile. (+N cards)"`
  - Valid slap (CPU wins): display `"CPU slapped first! CPU wins the pile. (+N cards)"`
  - Invalid slap: slapping player loses 2 cards as a penalty; display `"Invalid slap! [Player] loses 2 cards."`
- Success:
  - The top card of the central pile is a Jack (or another qualifying condition such as doubles or sandwich) and the first to slap collects all pile cards shuffled into the bottom of their hand
- Failure/Edge Cases:
  - Slap on a non-qualifying card -> player loses 2 cards to the bottom of the central pile; if fewer than 2 cards remain, the player loses all cards and the game ends
  - Human and CPU slap within the same tick -> the action with the earlier timestamp wins; display who won the race
  - Slap submitted when the central pile is empty -> ignored; display `"Nothing to slap."`

### Functionality 4: Check Win Condition
- Input:
  - Triggered automatically by the engine after every card play or successful slap (no direct user action)
- Output:
  - If the human wins: display `"You win! CPU is out of cards."` and end the session
  - If the CPU wins: display `"CPU wins! You are out of cards."` and end the session
  - Otherwise: no visible output; game continues normally
- Success:
  - One player holds all 52 cards or the other player's hand reaches 0 -> game-over message is shown and the game ends
- Failure/Edge Cases:
  - Both players reach 0 cards simultaneously during penalty resolution -> the player who held cards most recently is declared the winner
  - Win check fires before the game has started -> condition is skipped silently
