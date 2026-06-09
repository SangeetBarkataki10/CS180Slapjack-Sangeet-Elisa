"""Flask route tests for the Slapjack web app."""

import app as app_module


def test_index_renders_game_page():
    """The home route renders the Slapjack UI."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert b"SLAPJACK" in response.data


def test_new_game_route_stores_session_and_returns_state(monkeypatch):
    """Starting a new game returns the initial serialized game state."""
    saved_states = []
    monkeypatch.setattr(app_module, "save_game_state", lambda payload: saved_states.append(payload) or {"status": "saved"})
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.post("/api/new_game", json={"player_name": "Alex"})

    assert response.status_code == 200
    data = response.get_json()
    assert data["player_hand_count"] == 26
    assert data["cpu_hand_count"] == 26
    assert data["status"] == "playing"
    assert saved_states[0]["status"] == "active"
    assert saved_states[0]["currentTurn"] == "human"
    assert len(saved_states[0]["humanHand"]) == 26


def test_new_game_blank_name_defaults_to_player():
    """Blank player names are normalized to Player in the session."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.post("/api/new_game", json={"player_name": "   "})
        with client.session_transaction() as session:
            player_name = session["player_name"]

    assert response.status_code == 200
    assert player_name == "Player"


def test_new_game_without_json_defaults_to_player():
    """Missing JSON payload starts a game with the default player name."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.post("/api/new_game")
        with client.session_transaction() as session:
            player_name = session["player_name"]

    assert response.status_code == 200
    assert response.get_json()["status"] == "playing"
    assert player_name == "Player"


def test_play_card_requires_active_game():
    """Playing without a session game returns a 400 error."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.post("/api/play_card")

    assert response.status_code == 400
    assert response.get_json() == {"error": "No active game"}


def test_play_card_route_advances_player_turn(monkeypatch):
    """Playing through the route moves one player card to the pile."""
    updates = []
    monkeypatch.setattr(app_module, "update_after_play", lambda **kwargs: updates.append(kwargs) or {"status": "saved"})
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        response = client.post("/api/play_card")

    assert response.status_code == 200
    data = response.get_json()
    assert data["player_hand_count"] == 25
    assert data["pile_count"] == 1
    assert data["whose_turn"] == "cpu"
    assert updates[0]["player_id"] == "human"
    assert updates[0]["next_turn"] == "cpu"


def test_play_card_rejects_when_not_player_turn():
    """The player cannot play twice in a row through the route."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        client.post("/api/play_card")
        response = client.post("/api/play_card")

    assert response.status_code == 400
    assert response.get_json() == {"error": "Not your turn"}


def test_cpu_turn_requires_active_game():
    """CPU turn without a session game returns a 400 error."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.post("/api/cpu_turn")

    assert response.status_code == 400
    assert response.get_json() == {"error": "No active game"}


def test_cpu_turn_returns_finished_state_without_playing():
    """CPU turn on a completed session returns the stored finished state."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["status"] = "player_won"
            session["game"] = game
        response = client.post("/api/cpu_turn")

    assert response.status_code == 200
    assert response.get_json()["status"] == "player_won"


def test_cpu_turn_plays_and_can_save_finished_result(monkeypatch):
    """CPU turn plays a card and saves when the resulting state is complete."""
    saved = []
    completed = []
    monkeypatch.setattr(app_module, "save_game_result", lambda **kwargs: saved.append(kwargs) or "success")
    monkeypatch.setattr(app_module, "mark_game_complete", lambda **kwargs: completed.append(kwargs) or {"status": "saved"})
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["whose_turn"] = "cpu"
            game["cpu_hand"] = []
            session["game"] = game
        response = client.post("/api/cpu_turn")

    assert response.status_code == 200
    assert response.get_json()["status"] == "player_won"
    assert saved[0]["player_name"] == "Alex"
    assert saved[0]["result"] == "win"
    assert saved[0]["cards_in_hand_at_final_slap"] > 0
    assert completed[0]["winner_id"] == "human"


def test_cpu_turn_renders_jack_before_delayed_cpu_slap(monkeypatch):
    """CPU turn returns a played Jack before any delayed CPU slap."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["whose_turn"] = "cpu"
            game["cpu_hand"] = [{"rank": "J", "suit": "♠", "is_jack": True}]
            game["pile"] = []
            session["game"] = game
        response = client.post("/api/cpu_turn")

    assert response.status_code == 200
    data = response.get_json()
    assert data["last_slap_result"] is None
    assert data["top_card"] == {"rank": "J", "suit": "♠", "is_jack": True}
    assert data["whose_turn"] == "player"


def test_cpu_turn_respects_adapter_wait_after_jack(monkeypatch):
    """CPU turn does not slap when the decision adapter waits."""
    actions = iter(["play", "wait"])
    monkeypatch.setattr(app_module, "choose_cpu_action", lambda _: next(actions))
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["whose_turn"] = "cpu"
            game["cpu_hand"] = [{"rank": "J", "suit": "♠", "is_jack": True}]
            game["pile"] = []
            session["game"] = game
        response = client.post("/api/cpu_turn")

    assert response.status_code == 200
    data = response.get_json()
    assert data["last_slap_result"] is None
    assert data["pile_count"] == 1


def test_cpu_turn_can_slap_before_playing(monkeypatch):
    """CPU turn can slap an existing Jack before playing another card."""
    monkeypatch.setattr(app_module, "choose_cpu_action", lambda _: "slap")
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["whose_turn"] = "cpu"
            game["pile"] = [{"rank": "J", "suit": "♠", "is_jack": True}]
            session["game"] = game
        response = client.post("/api/cpu_turn")

    assert response.status_code == 200
    data = response.get_json()
    assert data["last_slap_result"] == "cpu_valid"
    assert data["pile_count"] == 0


def test_slap_requires_active_game():
    """Slapping without a session game returns a 400 error."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.post("/api/slap")

    assert response.status_code == 400
    assert response.get_json() == {"error": "No active game"}


def test_slap_route_updates_state(monkeypatch):
    """Slapping through the route returns an updated game state."""
    updates = []
    monkeypatch.setattr(app_module, "update_after_slap", lambda payload: updates.append(payload) or {"status": "saved"})
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        response = client.post("/api/slap")

    assert response.status_code == 200
    assert response.get_json()["last_slap_result"] == "penalty"
    assert updates[0]["winnerId"] is None
    assert updates[0]["playerStatus"] == "active"


def test_slap_route_saves_finished_result(monkeypatch):
    """A slap that finishes the game is saved."""
    saved = []
    monkeypatch.setattr(app_module, "save_game_result", lambda **kwargs: saved.append(kwargs) or "success")
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["player_hand"] = []
            game["cpu_hand"] = []
            game["pile"] = [{"rank": "J", "suit": "♠", "is_jack": True}]
            session["game"] = game
        response = client.post("/api/slap")

    assert response.status_code == 200
    assert response.get_json()["status"] == "player_won"
    assert saved[0]["result"] == "win"


def test_cpu_slap_requires_active_game():
    """CPU slap without a session game returns a 400 error."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.post("/api/cpu_slap")

    assert response.status_code == 400
    assert response.get_json() == {"error": "No active game"}


def test_cpu_slap_route_noops_when_no_jack():
    """CPU slap route returns state unchanged when the top card is not a Jack."""
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["pile"] = [{"rank": "2", "suit": "♠", "is_jack": False}]
            session["game"] = game
        response = client.post("/api/cpu_slap")

    assert response.status_code == 200
    assert response.get_json()["pile_count"] == 1


def test_cpu_slap_route_respects_adapter_wait(monkeypatch):
    """CPU slap route waits when the decision adapter returns wait."""
    monkeypatch.setattr(app_module, "choose_cpu_action", lambda _: "wait")
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["pile"] = [{"rank": "J", "suit": "♠", "is_jack": True}]
            session["game"] = game
        response = client.post("/api/cpu_slap")

    assert response.status_code == 200
    assert response.get_json()["last_slap_result"] is None


def test_cpu_slap_route_saves_finished_result(monkeypatch):
    """A CPU slap that finishes the game is saved as a player loss."""
    saved = []
    completed = []
    monkeypatch.setattr(app_module, "save_game_result", lambda **kwargs: saved.append(kwargs) or "success")
    monkeypatch.setattr(app_module, "mark_game_complete", lambda **kwargs: completed.append(kwargs) or {"status": "saved"})
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        client.post("/api/new_game", json={"player_name": "Alex"})
        with client.session_transaction() as session:
            game = session["game"]
            game["player_hand"] = []
            game["cpu_hand"] = [{"rank": "2", "suit": "♠", "is_jack": False}]
            game["pile"] = [{"rank": "J", "suit": "♠", "is_jack": True}]
            session["game"] = game
        response = client.post("/api/cpu_slap")

    assert response.status_code == 200
    assert response.get_json()["status"] == "cpu_won"
    assert saved[0]["result"] == "loss"
    assert saved[0]["cards_in_hand_at_final_slap"] == ""
    assert completed[0]["winner_id"] == "cpu"


def test_leaderboard_route(monkeypatch):
    """Leaderboard route returns storage leaderboard data."""
    board = [{"player_name": "Alex", "wins": 2, "games": 3}]
    monkeypatch.setattr(app_module, "get_leaderboard", lambda: board)
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.get("/api/leaderboard")

    assert response.status_code == 200
    assert response.get_json() == board


def test_results_route(monkeypatch):
    """Results route returns saved game-result rows."""
    rows = [{"player_name": "Alex", "result": "win"}]
    monkeypatch.setattr(app_module, "get_results", lambda: rows)
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.get("/api/results")

    assert response.status_code == 200
    assert response.get_json() == rows


def test_sessions_route(monkeypatch):
    """Sessions route returns saved session summary rows."""
    rows = [{"session_id": "sess-001", "status": "active"}]
    monkeypatch.setattr(app_module, "get_sessions", lambda: rows)
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.get("/api/sessions")

    assert response.status_code == 200
    assert response.get_json() == rows


def test_verify_route(monkeypatch):
    """Verify route returns storage connection status."""
    monkeypatch.setattr(app_module, "verify_connection", lambda: {"ok": True})
    app_module.app.testing = True

    with app_module.app.test_client() as client:
        response = client.get("/api/verify")

    assert response.status_code == 200
    assert response.get_json() == {"ok": True}
