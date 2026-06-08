"""
Flask app for Slapjack web game.
"""

import json
from flask import Flask, render_template, request, jsonify, session

from src.engine.cpu_player import choose_cpu_action
from src.engine.engine import SlapjackEngine, GameState, Card
from src.storage.storage_handler import save_game_result, get_leaderboard, verify_connection

app = Flask(__name__, template_folder="src/interface")
app.secret_key = "slapjack-secret-key-change-in-prod"


# ── Serialization helpers ────────────────────────────────────────────────────

def state_to_session(state: GameState) -> dict:
    """Convert a GameState object into JSON-serializable session data."""
    return {
        "player_hand": [c.to_dict() for c in state.player_hand],
        "cpu_hand": [c.to_dict() for c in state.cpu_hand],
        "pile": [c.to_dict() for c in state.pile],
        "whose_turn": state.whose_turn,
        "status": state.status,
        "message": state.message,
        "last_slap_result": state.last_slap_result,
    }


def session_to_state(data: dict) -> GameState:
    """Rebuild a GameState object from Flask session data."""
    def make_card(d):
        """Create a Card from serialized card data."""
        return Card(rank=d["rank"], suit=d["suit"])

    return GameState(
        player_hand=[make_card(c) for c in data["player_hand"]],
        cpu_hand=[make_card(c) for c in data["cpu_hand"]],
        pile=[make_card(c) for c in data["pile"]],
        whose_turn=data["whose_turn"],
        status=data["status"],
        message=data["message"],
        last_slap_result=data.get("last_slap_result"),
    )


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Render the main Slapjack game page."""
    return render_template("index.html")


@app.route("/api/new_game", methods=["POST"])
def new_game():
    """Start a new game, store it in the session, and return initial state."""
    data = request.get_json()
    player_name = data.get("player_name", "Player").strip() or "Player"
    session["player_name"] = player_name
    state = SlapjackEngine.new_game()
    session["game"] = state_to_session(state)
    return jsonify(state.to_dict())


@app.route("/api/play_card", methods=["POST"])
def play_card():
    """Play the player's next card and return the updated game state."""
    if "game" not in session:
        return jsonify({"error": "No active game"}), 400
    state = session_to_state(session["game"])
    if state.whose_turn != "player":
        return jsonify({"error": "Not your turn"}), 400

    state = SlapjackEngine.play_card(state)

    # CPU auto-plays after a short delay signal (handled by frontend),
    # but if the top card is NOT a jack, we also trigger cpu play immediately
    # via the /api/cpu_turn endpoint.
    session["game"] = state_to_session(state)
    return jsonify(state.to_dict())


@app.route("/api/cpu_turn", methods=["POST"])
def cpu_turn():
    """Called by frontend after a delay to trigger CPU's card play."""
    if "game" not in session:
        return jsonify({"error": "No active game"}), 400
    state = session_to_state(session["game"])
    if state.status != "playing":
        return jsonify(state.to_dict())

    action = choose_cpu_action(state)
    if action == "slap" and SlapjackEngine.cpu_should_slap(state):
        state = SlapjackEngine.cpu_slap(state)
    elif action == "play" and state.whose_turn == "cpu":
        state = SlapjackEngine.play_card(state)

    # If CPU play revealed a Jack, give the decision adapter a slap chance.
    action = choose_cpu_action(state)
    if action == "slap" and SlapjackEngine.cpu_should_slap(state):
        state = SlapjackEngine.cpu_slap(state)

    session["game"] = state_to_session(state)

    # If the game ended, save result
    if state.status in ("player_won", "cpu_won"):
        _save_result(state)

    return jsonify(state.to_dict())


@app.route("/api/slap", methods=["POST"])
def slap():
    """Player slaps the pile."""
    if "game" not in session:
        return jsonify({"error": "No active game"}), 400
    state = session_to_state(session["game"])
    state = SlapjackEngine.player_slap(state)
    session["game"] = state_to_session(state)

    if state.status in ("player_won", "cpu_won"):
        _save_result(state)

    return jsonify(state.to_dict())


@app.route("/api/cpu_slap", methods=["POST"])
def cpu_slap_route():
    """Called by frontend after delay to resolve CPU slap contest."""
    if "game" not in session:
        return jsonify({"error": "No active game"}), 400
    state = session_to_state(session["game"])
    action = choose_cpu_action(state)
    # Only slap if player hasn't already cleared the pile.
    if action == "slap" and state.pile and SlapjackEngine.cpu_should_slap(state):
        state = SlapjackEngine.cpu_slap(state)
        session["game"] = state_to_session(state)
        if state.status in ("player_won", "cpu_won"):
            _save_result(state)
    return jsonify(state.to_dict())


@app.route("/api/leaderboard", methods=["GET"])
def leaderboard():
    """Return the saved leaderboard as JSON."""
    board = get_leaderboard()
    return jsonify(board)


@app.route("/api/verify", methods=["GET"])
def verify():
    """Return Google Sheets storage connection status as JSON."""
    result = verify_connection()
    return jsonify(result)


def _save_result(state: GameState):
    """Persist a completed game's result for the current session player."""
    player_name = session.get("player_name", "Player")
    result = "win" if state.status == "player_won" else "loss"
    save_game_result(
        player_name=player_name,
        result=result,
        player_cards=len(state.player_hand),
        cpu_cards=len(state.cpu_hand),
    )


if __name__ == "__main__":
    app.run(debug=True)
