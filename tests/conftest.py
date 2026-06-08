"""Pytest fixtures for SlapJack storage tests.

Patches _get_worksheet with an in-memory worksheet that supports
col_values, append_row, update_cell, and the row-lookup pattern
used by all four storage functions.
"""

import pytest
import src.storage.storage_handler as handler


class _InMemoryWorksheet:
    """Small worksheet double that mimics the gspread calls used in tests."""

    def __init__(self):
        """Create a worksheet with the expected header row."""
        # Header row mirrors real sheet columns:
        # session_id | status | current_turn | human_size | cpu_size | pile_size | winner_id
        self._rows = [["session_id", "status", "current_turn", "human_size", "cpu_size", "pile_size", "winner_id"]]

    def col_values(self, col: int) -> list[str]:
        """Return all populated values from a 1-indexed column."""
        return [row[col - 1] for row in self._rows if len(row) >= col]

    def append_row(self, row: list) -> None:
        """Append a row to the in-memory worksheet."""
        self._rows.append(list(row))

    def update_cell(self, row: int, col: int, value) -> None:
        """Update a 1-indexed cell, extending the row if needed."""
        # Extend row if needed
        while len(self._rows[row - 1]) < col:
            self._rows[row - 1].append("")
        self._rows[row - 1][col - 1] = value

    def get_row(self, row: int) -> list:
        """Return a 1-indexed row from the in-memory worksheet."""
        return self._rows[row - 1]

    def get_all_values(self) -> list[list]:
        """Return all worksheet rows."""
        return self._rows

    def get_all_records(self) -> list[dict]:
        """Return all data rows as dictionaries keyed by the header row."""
        headers = self._rows[0]
        return [dict(zip(headers, row)) for row in self._rows[1:]]


@pytest.fixture(autouse=True)
def in_memory_worksheet(monkeypatch):
    """Fresh in-memory worksheet per test — no Google Sheets needed."""
    ws = _InMemoryWorksheet()
    monkeypatch.setattr(handler, "_get_worksheet", lambda: ws)
