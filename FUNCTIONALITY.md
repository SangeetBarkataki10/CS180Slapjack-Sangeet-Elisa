# Task 2 Worksheet (Submission File)

## Part A: Functionality

### Functionality 1: Start Game
- Input:
  - Human player enters a name and clicks the Deal Cards button to begin a new session against the CPU
- Output:
  - Confirmation of game start with each player's initial hand size and the message `"Game started! It's your turn — play a card."`
- Success:
  - A 52-card deck is shuffled and dealt evenly — 26 cards to the human and 26 to the CPU; game state is initialized, the human goes first, and a session summary is saved for storage-backed tracking
- Failure/Edge Cases:
  - Blank player name -> default to `"Player"`
  - Game is restarted after a previous game or active session -> create a fresh shuffled session and replace the browser session state
  - Storage credentials are missing or Google Sheets write fails -> gameplay still starts; storage-backed endpoints may return empty data or an error
  - Deck state is corrupted on initialization -> return `"Deck error. Please restart the game."`

### Functionality 2: Play a Card
- Input:
  - The active player takes a "play" action — human clicks the Play Card button; CPU action is triggered automatically by the frontend calling the backend CPU turn route
- Output:
  - The played card is revealed and added to the top of the central pile; the display updates to show the new top card, pile size, hand sizes, and whose turn it is next
- Success:
  - The top card of the active player's hand is moved to the central pile and the turn advances to the other player
- Failure/Edge Cases:
  - Human attempts to play out of turn -> action is rejected; display `"Not your turn"` from the API
  - Active player's hand is empty -> that player loses; display `"You have no cards left. CPU wins!"` or `"CPU has no cards left. You win!"`
  - CPU plays a Jack -> the Jack is rendered first and the player receives a short window to slap before the CPU slap route can resolve
  - Storage update fails after the play -> gameplay continues, but the session summary may not update in Google Sheets

### Functionality 3: Slap the Pile
- Input:
  - Human submits a slap action at any time during active play by clicking the Slap button or pressing Space; CPU independently decides whether to slap through the CPU decision adapter
- Output:
  - Valid slap (human wins): display `"✅ Good slap! You won N card(s)!"` with correct singular/plural wording
  - Valid slap (CPU wins): display `"🤖 CPU slapped the Jack and won N card(s)!"` with correct singular/plural wording
  - Invalid human slap: human loses 1 card as a penalty; display `"❌ Wrong slap on [card]! You lose a card."`
- Success:
  - The top card of the central pile is a Jack and the valid slapper collects all pile cards shuffled into the bottom of their hand
- Failure/Edge Cases:
  - Slap on a non-Jack -> human loses 1 card to the CPU as a penalty
  - Slap submitted when the central pile is empty -> human loses 1 card as a penalty and receives `"No cards to slap! You lose a card as penalty."`
  - CPU decision returns an illegal slap on a non-Jack -> backend rule checks prevent the CPU from slapping
  - Game has already ended -> slap is ignored and the game-over state remains unchanged

### Functionality 4: Check Win Condition
- Input:
  - Triggered automatically by the engine after every play or slap action (no direct user action)
- Output:
  - If the human wins: display `"YOU WIN!"`, final card counts, and game-over controls
  - If the CPU wins: display `"YOU LOSE"`, final card counts, and game-over controls
  - Otherwise: no game-over overlay; game continues normally
- Success:
  - One player's hand reaches 0 while the pile is empty, or a player is asked to play with no cards -> game-over message is shown, the session is marked complete, and the result is saved to Google Sheets
- Failure/Edge Cases:
  - Win check fires before the game has started -> condition is skipped or returns `"not_started"` in the interface layer
  - Result storage fails -> game-over UI still renders, but the Google Sheets `Results` worksheet may not update
  - Loss result -> saved with player name and `"loss"` status, leaving `cards_in_hand_at_final_slap` blank
  - Win result -> saved with player name, `"win"` status, and the player's final hand size at the final slap/completion point
