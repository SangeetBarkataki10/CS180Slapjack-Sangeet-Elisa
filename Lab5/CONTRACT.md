## Part B: Architecture Mapping (add more when needed)
For each functionality, map responsibilities to components.

### Functionality 1 Mapping
- `interface` responsibilities:
  - Render the Start Game button
  - Display the game-start confirmation message with hand sizes
  - Show a restart confirmation prompt if a session is already in progress
- `engine` responsibilities:
  - Generate and shuffle a 52-card deck
  - Deal 26 cards to each player (human and CPU)
  - Initialize game state (hands, empty central pile, human goes first)
- `storage` responsibilities:
  - Persist the initial game state (human hand, CPU hand, central pile, whose turn it is)

### Functionality 2 Mapping
- `interface` responsibilities:
  - Render the Play button and capture the human's play action
  - Automatically surface the CPU's play to the UI when the engine triggers it
  - Display the newly played card on the central pile and update the turn indicator
  - Show the game-over message if either player's hand is empty
- `engine` responsibilities:
  - Validate that the acting player is the currently active player
  - Move the top card of the active player's hand to the central pile
  - On the CPU's turn: trigger the CPU play automatically without waiting for user input
  - Advance the turn to the other player
  - Trigger win condition check (Functionality 4) after each play
- `storage` responsibilities:
  - Update the active player's hand (remove top card)
  - Update the central pile (append played card)
  - Update whose turn it is

### Functionality 3 Mapping
- `interface` responsibilities:
  - Capture the human's slap action and its timestamp
  - Display the slap result (valid win or invalid penalty) for both human and CPU slaps
  - Update the pile display and both hand sizes after card transfers
- `engine` responsibilities:
  - Record the timestamp/order of slap actions to resolve simultaneous slaps
  - Evaluate whether the top card of the central pile meets a slap condition (Jack, doubles, sandwich, etc.)
  - On valid slap: transfer all pile cards to the winner's hand (shuffled to bottom)
  - On invalid slap: move 2 penalty cards (or all remaining cards) from the slapper's hand to the pile; eliminate player if hand reaches 0
  - Trigger win condition check (Functionality 4) after a valid slap
- `storage` responsibilities:
  - Update both players' hands and the central pile after every slap resolution
  - Update player status (active or eliminated)

### Functionality 4 Mapping
- `interface` responsibilities:
  - Display the game-over message when a winner is detected
  - Disable all play and slap interactions after the game ends
- `engine` responsibilities:
  - After every play or successful slap, check if either player's hand is 0
  - Identify the winner and trigger the game-over flow
  - Handle the simultaneous-elimination edge case by selecting the last player to have held cards
  - No-op silently if the game has not yet started
- `storage` responsibilities:
  - Mark the game session as complete and record the winner
  - Preserve final game state for any post-game summary or replay


## Part C: Interface Contracts (add more when needed)

For each functionality,

---

### Functionality 1: Start Game

#### `interface -> engine`
- Function(s): `startGame()`
- Input payload: none
- Return payload/status:
  - `success`: `{ status: "started", humanHandSize: 26, cpuHandSize: 26, currentTurn: "human" }`
- Failure statuses:
  - `session_in_progress`: a game is already active
  - `deck_error`: deck could not be initialized

#### `engine -> storage`
- Function(s): `saveGameState(gameState)`
- Input payload: `{ humanHand: [cards], cpuHand: [cards], pile: [], currentTurn: "human", status: "active" }`
- Return payload/status:
  - `success`: `{ status: "saved" }`
- Failure statuses:
  - `write_error`: storage failed to persist the initial state

---

### Functionality 2: Play a Card

#### `interface -> engine`
- Function(s): `playCard(playerId)`
- Input payload: `{ playerId: "human" | "cpu" }`
- Return payload/status:
  - `success`: `{ status: "played", card: { suit, rank }, nextTurn: "human" | "cpu" }`
  - `eliminated`: `{ status: "eliminated", loserId: "human" | "cpu" }`
- Failure statuses:
  - `not_your_turn`: human submitted a play action when it is the CPU's turn
  - `game_not_active`: game has not started or is already over

#### `engine -> storage`
- Function(s): `updateAfterPlay(playerId, card, nextTurn)`
- Input payload: `{ playerId: "human" | "cpu", removedCard: { suit, rank }, updatedPile: [cards], nextTurn: "human" | "cpu", eliminatedPlayer: "human" | "cpu" | null }`
- Return payload/status:
  - `success`: `{ status: "saved" }`
- Failure statuses:
  - `write_error`: storage failed to update hand, pile, or turn pointer

---

### Functionality 3: Slap the Pile

#### `interface -> engine`
- Function(s): `slapPile(playerId, timestamp)`
- Input payload: `{ playerId: "human" | "cpu", timestamp: int }`
- Return payload/status:
  - `valid_slap`: `{ status: "valid", winnerId: "human" | "cpu", cardsWon: int }`
  - `invalid_slap`: `{ status: "invalid", slapperId: "human" | "cpu", penaltyCards: int, eliminated: bool }`
  - `empty_pile`: `{ status: "empty_pile" }`
- Failure statuses:
  - `game_not_active`: game has not started or is already over

#### `engine -> storage`
- Function(s): `updateAfterSlap(slapResult)`
- Input payload: `{ winnerId: "human" | "cpu" | null, humanHand: [cards], cpuHand: [cards], updatedPile: [cards], playerStatus: "active" | "eliminated" }`
- Return payload/status:
  - `success`: `{ status: "saved" }`
- Failure statuses:
  - `write_error`: storage failed to update hands, pile, or player status

---

### Functionality 4: Check Win Condition

#### `interface -> engine`
- Function(s): `checkWinCondition()` *(called internally by engine after every play or slap; no direct interface call)*
- Input payload: none
- Return payload/status:
  - `winner_found`: `{ status: "game_over", winnerId: "human" | "cpu" }`
  - `no_winner`: `{ status: "ongoing" }`
- Failure statuses:
  - `game_not_started`: check fires before game is initialized -> no-op, return `{ status: "not_started" }`

#### `engine -> storage`
- Function(s): `markGameComplete(winnerId)`
- Input payload: `{ winnerId: "human" | "cpu", finalState: { humanHandSize: int, cpuHandSize: int, pile: [cards] } }`
- Return payload/status:
  - `success`: `{ status: "saved" }`
- Failure statuses:
  - `write_error`: storage failed to mark the session as complete