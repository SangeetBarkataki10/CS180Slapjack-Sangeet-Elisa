# Slapjack Web Game — Sangeet Barkataki, Elisa D'sa

## What it does

This app is a single-player Slapjack card game built with Flask and deployed via Railway. A human player plays Slapjack against an LLM-driven CPU opponent, playing cards into a central pile and slapping when a Jack appears. Whoever collects the entire deck first wins the game. The browser UI renders the full game in a popup-style table, while the backend manages game state, optional Gemini-assisted CPU decisions, Google Sheets result storage, session summaries, and leaderboard retrieval.

| Path | Description |
|------|-------------|
| `src/` | Source code directory |
| `tests/` | Test directory |
| `FUNCTIONALITY.md` | Requirement specification |
| `CONTRACT.md` | Design document (component contracts and data types) |

## Demo Video

## Setup

View our game here: https://ucrcs180slapjack-production.up.railway.app/
