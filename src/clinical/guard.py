"""Decides whether a count is safe to release.

A single count can look harmless and still expose someone when compared with an
earlier one. If one answer is 50 and a nearly identical question gives 46, the
gap describes four people. The guard remembers who was in each released group
and refuses a new group that differs from an earlier one by 1 to 9 patients.
"""

import json
import sqlite3
import threading
from collections.abc import Iterable
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

MIN_GROUP = 10

_lock = threading.Lock()


def too_close(group: frozenset[str], other: frozenset[str]) -> bool:
    return 0 < len(group ^ other) < MIN_GROUP


class Guard:
    """Keeps the query history in a private file that the API never serves."""

    def __init__(self, history_file: Path):
        history_file.parent.mkdir(parents=True, exist_ok=True)
        self.history_file = history_file
        with closing(self._connect()) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS decisions (asked_at TEXT, question TEXT, reason TEXT)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS released (members TEXT UNIQUE)")
        history_file.chmod(0o600)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.history_file, isolation_level=None, timeout=10)

    def allows(
        self, question: str, group: frozenset[str], reserved: Iterable[frozenset[str]]
    ) -> bool:
        """Check a group and record the decision as one step.

        Reserved groups count as already released, whatever order questions arrive in.
        """
        # Two questions arriving together must not both pass before either is recorded.
        with _lock, closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            earlier = [
                frozenset(json.loads(row[0]))
                for row in db.execute("SELECT members FROM released")
            ]
            reason = self._reason(group, [*reserved, *earlier])
            now = datetime.now(UTC).isoformat(timespec="seconds")
            db.execute(
                "INSERT INTO decisions VALUES (?, ?, ?)", (now, question, reason)
            )
            if reason == "released":
                members = json.dumps(sorted(group))
                db.execute("INSERT OR IGNORE INTO released VALUES (?)", (members,))
            db.execute("COMMIT")
        return reason == "released"

    @staticmethod
    def _reason(group: frozenset[str], earlier: list[frozenset[str]]) -> str:
        if len(group) < MIN_GROUP:
            return "small_group"
        # Repeating an answer that is already public reveals nothing new.
        if group in earlier:
            return "released"
        if any(too_close(group, other) for other in earlier):
            return "too_close_to_earlier_answer"
        return "released"

    def decisions(self) -> list[tuple[str, str]]:
        """Questions and reasons, for the data owner only."""
        with closing(self._connect()) as db:
            return db.execute(
                "SELECT question, reason FROM decisions ORDER BY rowid"
            ).fetchall()
