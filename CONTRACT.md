## Part B: Architecture Mapping (add more when needed)
For each functionality, map responsibilities to components.

### Functionality 1 Mapping
- `interface` responsibilities:
  - Render the name input and Deal Cards button
  - Display the game popup, initial hand sizes, turn indicator, and start message
  - Allow starting a fresh game from the title screen or game-over controls
- `engine` responsibilities:
  - Generate and shuffle a 52-card deck
  - Deal 26 cards to each player (human and CPU)
  - Initialize game state (hands, empty central pile, human goes first)
- `storage` responsibilities:
  - Persist a lightweight session summary to the `Sessions` worksheet
  - Create or repair Google Sheets worksheet headers when needed

### Functionality 2 Mapping
- `interface` responsibilities:
  - Render the Play Card button and capture the human's play action
  - Call the CPU turn endpoint after the configured reaction delay
  - Display the newly played card on the central pile and update the turn indicator
  - Keep a CPU-played Jack visible before a delayed CPU slap can resolve
- `engine` responsibilities:
  - Validate that the game is active before moving a card
  - Move the top card of the active player's hand to the central pile
  - Advance the turn to the other player
  - Set game-over status when a player is asked to play with no cards
- `storage` responsibilities:
  - Update session status, current turn, human hand size, CPU hand size, and pile size in the `Sessions` worksheet

### Functionality 3 Mapping
- `interface` responsibilities:
  - Capture the human's slap action from the Slap button or Space key
  - Display valid slap and invalid slap messages long enough to be legible
  - Update the pile display and both hand sizes after card transfers
- `engine` responsibilities:
  - Evaluate whether the top card of the central pile is a Jack
  - On valid human slap: transfer all pile cards to the human hand, shuffled to the bottom
  - On valid CPU slap: transfer all pile cards to the CPU hand, shuffled to the bottom
  - On invalid human slap: move 1 penalty card from human hand to CPU hand
  - Apply singular/plural card wording in slap-result messages
- `storage` responsibilities:
  - Update both hand sizes, pile size, session status, and winner ID after slap resolution

### Functionality 4 Mapping
- `interface` responsibilities:
  - Display the game-over overlay when a winner is detected
  - Disable play and slap interactions after the game ends
  - Provide Play Again, Scores, and Menu controls after game over
  - Render leaderboard aggregates and saved result rows from storage-backed endpoints
- `engine` responsibilities:
  - After play or slap actions, check if either player has won
  - Identify `player_won` or `cpu_won`
  - Leave game state unchanged if win/slap/play logic is called after game over
- `storage` responsibilities:
  - Mark the session as complete and record the winner in `Sessions`
  - Save completed game result rows in `Results` with player name, win/loss status, and cards in hand at final slap for wins
  - Read saved result rows and aggregate leaderboard data


## Part C: Interface Contracts (add more when needed)

For each functionality,

---

### Functionality 1: Start Game

#### `interface -> engine`
- Function(s): `new_game()` / `SlapjackEngine.new_game()`
- Input payload: `{ player_name: string }`
- Return payload/status:
  - `success`: `{ player_hand_count: 26, cpu_hand_count: 26, pile_count: 0, top_card: null, whose_turn: "player", status: "playing", message: string, last_slap_result: null }`
- Failure statuses:
  - `deck_error`: deck could not be initialized

#### `engine -> storage`
- Function(s): `save_game_state(game_state)`
- Input payload: `{ sessionId: string, humanHand: [cards], cpuHand: [cards], pile: [], currentTurn: "human", status: "active" }`
- Return payload/status:
  - `success`: `{ status: "saved" }`
- Failure statuses:
  - `write_error`: storage failed to persist the initial session summary

---

### Functionality 2: Play a Card

#### `interface -> engine`
- Function(s): `play_card()` / `cpu_turn()`
- Input payload:
  - Human play: active Flask session with `game`
  - CPU play: active Flask session with `game`; CPU action selected by `choose_cpu_action(state)`
- Return payload/status:
  - `success`: `{ player_hand_count: int, cpu_hand_count: int, pile_count: int, top_card: { suit, rank, is_jack } | null, whose_turn: "player" | "cpu", status: "playing" | "player_won" | "cpu_won", message: string, last_slap_result: string | null }`
- Failure statuses:
  - `not_your_turn`: human submitted a play action when it is the CPU's turn
  - `no_active_game`: game has not started in the Flask session

#### `engine -> storage`
- Function(s): `update_after_play(...)`
- Input payload: `{ session_id: string, player_id: "human" | "cpu", removed_card: { suit, rank, is_jack }, updated_pile: [cards], next_turn: "human" | "cpu", eliminated_player: "human" | "cpu" | null, human_hand_size: int, cpu_hand_size: int }`
- Return payload/status:
  - `success`: `{ status: "saved" }`
- Failure statuses:
  - `write_error`: storage failed to update session status, hand sizes, pile size, or turn pointer

---

### Functionality 3: Slap the Pile

#### `interface -> engine`
- Function(s): `slap()` / `cpu_slap_route()`
- Input payload:
  - Human slap: active Flask session with `game`
  - CPU slap: active Flask session with `game`; CPU action selected by `choose_cpu_action(state)`
- Return payload/status:
  - `valid_slap`: `{ status: "playing" | "player_won" | "cpu_won", last_slap_result: "valid" | "cpu_valid", message: string, player_hand_count: int, cpu_hand_count: int, pile_count: int }`
  - `invalid_slap`: `{ status: "playing" | "cpu_won", last_slap_result: "penalty", message: string, player_hand_count: int, cpu_hand_count: int, pile_count: int }`
- Failure statuses:
  - `no_active_game`: game has not started in the Flask session
  - `game_already_over`: engine returns the existing game-over state without changing cards

#### `engine -> storage`
- Function(s): `update_after_slap(slap_result)`
- Input payload: `{ sessionId: string, winnerId: "human" | "cpu" | null, humanHand: [cards], cpuHand: [cards], updatedPile: [cards], playerStatus: "active" | "eliminated" }`
- Return payload/status:
  - `success`: `{ status: "saved" }`
- Failure statuses:
  - `write_error`: storage failed to update hand sizes, pile size, session status, or winner ID

---

### Functionality 4: Check Win Condition

#### `interface -> engine`
- Function(s): `_check_win(state)` *(called internally by engine methods after slap actions and by play logic when a player has no cards)*
- Input payload: current `GameState`
- Return payload/status:
  - `winner_found`: `{ status: "player_won" | "cpu_won", message: string }`
  - `no_winner`: `{ status: "playing" }`
- Failure statuses:
  - `game_not_started`: interface layer returns `{ status: "not_started" }` if no state exists

#### `engine -> storage`
- Function(s): `save_game_result(...)`, `mark_game_complete(...)`
- Input payload:
  - Result row: `{ player_name: string, result: "win" | "loss", cards_in_hand_at_final_slap: int | "" }`
  - Session completion: `{ session_id: string, winner_id: "human" | "cpu", final_state: { humanHandSize: int, cpuHandSize: int, pile: [cards] } }`
- Return payload/status:
  - `success`: `"success"` for result rows; `{ status: "saved" }` for session completion
- Failure statuses:
  - `write_error`: storage failed to mark the session as complete
  - `error`: storage failed to append the completed result row
