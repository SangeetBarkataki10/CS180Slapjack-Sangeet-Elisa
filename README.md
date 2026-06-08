# Slapjack Web Game

## What it does

This app is a single-player Slapjack card game built with Flask. A human player starts a game against the CPU, plays cards into a central pile, slaps when a Jack appears, receives penalties for incorrect slaps, and wins or loses when one side runs out of cards. The app also includes Google Sheets-backed result storage for completed games and a leaderboard endpoint that summarizes player wins.

## Setup

Dependencies are listed in `requirements.txt`:

```bash
pip install -r requirements.txt
```

Google Sheets credentials are required for saving results, verifying storage, and loading the leaderboard:

1. Create a Google Cloud service account with access to Google Sheets and Drive.
2. Download the service account JSON file.
3. Share a Google Sheet named `slapjack-leaderboard` with the service account email.
4. Put the JSON file at `service_account.json` in the project root, or set `GOOGLE_CREDS_PATH` to its path:

```bash
export GOOGLE_CREDS_PATH=/path/to/service_account.json
```

The game UI and core gameplay can still run without credentials, but storage-backed endpoints will return empty data or an error until credentials are configured.

Optional Google Sheets configuration:

```bash
export GOOGLE_SHEET_NAME=slapjack-leaderboard
export GOOGLE_RESULTS_WORKSHEET=Results
export GOOGLE_SESSIONS_WORKSHEET=Sessions
```

The backend creates or updates the `Results` and `Sessions` worksheet headers automatically.

The CPU player can optionally use Gemini for action selection. Without these settings, the CPU uses the built-in rule-based fallback:

```bash
export GEMINI_API_KEY=your_api_key_here
export CPU_PLAYER_MODE=smart
```

Optional model override:

```bash
export GEMINI_MODEL=gemini-2.5-flash
```

## How to run

Start the Flask app from the project root:

```bash
python app.py
```

Then open `http://127.0.0.1:5000` in a browser.

## Usage examples

Start a new game:

```bash
curl -X POST http://127.0.0.1:5000/api/new_game \
  -c cookies.txt \
  -H "Content-Type: application/json" \
  -d '{"player_name":"Alex"}'
```

Expected output shape:

```json
{
  "player_hand_count": 26,
  "cpu_hand_count": 26,
  "pile_count": 0,
  "top_card": null,
  "whose_turn": "player",
  "status": "playing",
  "message": "Game started! It's your turn — play a card.",
  "last_slap_result": null
}
```

Play one card after starting a game:

```bash
curl -X POST http://127.0.0.1:5000/api/play_card \
  -b cookies.txt
```

Expected output shape. The exact `top_card` and message vary because the deck is shuffled:

```text
{
  "player_hand_count": 25,
  "cpu_hand_count": 26,
  "pile_count": 1,
  "top_card": { "rank": "<random rank>", "suit": "<random suit>", "is_jack": true or false },
  "whose_turn": "cpu",
  "status": "playing",
  "message": "You played ...",
  "last_slap_result": null
}
```

Check storage connectivity:

```bash
curl http://127.0.0.1:5000/api/verify
```

Expected output shape with valid credentials. `row_count` depends on how many saved results are in the sheet:

```json
{
  "ok": true,
  "sheet_name": "slapjack-leaderboard",
  "results_worksheet": "Results",
  "sessions_worksheet": "Sessions",
  "headers": ["player_name", "result", "player_final_cards", "cpu_final_cards", "timestamp"],
  "session_headers": ["session_id", "status", "current_turn", "human_size", "cpu_size", "pile_size", "winner_id"],
  "row_count": 0,
  "session_count": 0
}
```

Retrieve saved result rows:

```bash
curl http://127.0.0.1:5000/api/results
```

Retrieve saved session summaries:

```bash
curl http://127.0.0.1:5000/api/sessions
```
