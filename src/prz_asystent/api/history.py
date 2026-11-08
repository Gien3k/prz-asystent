"""Historia rozmów zalogowanych osób.

Rozmowa należy do konta (skrót identyfikatora USOS z sesji, nie sam numer). Każda wymiana to pytanie, dzień stanu
prawnego wybrany w aplikacji i odpowiedź w postaci, którą dostała strona (z podstawą prawną), więc otwarta z historii
rozmowa wygląda tak samo jak wtedy. Rozmowy nieruszane dłużej niż `days` dni są usuwane, a na jedno konto zostaje
najwyżej `limit` najnowszych rozmów. Baza jest osobna od bazy korpusu (ta jest przebudowywana od zera).
"""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS rozmowy (
    id TEXT PRIMARY KEY,
    konto TEXT NOT NULL,
    tytul TEXT NOT NULL,
    utworzono TEXT NOT NULL,
    zmieniono TEXT NOT NULL,
    tury TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS rozmowy_konta ON rozmowy (konto, zmieniono);
"""
ID = re.compile(r"[A-Za-z0-9_-]{16,32}")
MAX_TURNS = 50  # dłuższa rozmowa przestaje się zapisywać (strona i tak przekazuje modelowi tylko ostatnie wymiany)
REPEAT_MINUTES = 60  # w tym czasie to samo pytanie w nowej rozmowie zastępuje poprzednią, zamiast ją dublować
TITLE_CHARS = 80


def new_id() -> str:
    return secrets.token_urlsafe(12)  # 16 znaków


def title_of(question: str) -> str:
    """Tytuł rozmowy: pierwsze pytanie skrócone do granicy wyrazu."""
    text = " ".join(question.split())
    if len(text) <= TITLE_CHARS:
        return text
    return text[: TITLE_CHARS - 1].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


class History:
    def __init__(self, path: Path, days: int = 90, limit: int = 200,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC), wal: bool = False) -> None:
        self.path, self.days, self.limit, self.clock = path, days, limit, clock
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()  # zapis z wątku odpowiedzi i odczyty z pętli zdarzeń
        with self._db() as db:
            db.executescript(SCHEMA)
        # Tryb dziennika zapisuje się w pliku bazy, więc ustawiamy go jawnie w obie strony: wyłączenie WAL wraca
        # do zwykłego dziennika (np. po przeniesieniu bazy na katalog montowany z Windows).
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute(f"PRAGMA journal_mode={'WAL' if wal else 'DELETE'}")
        finally:
            db.close()

    def journal_mode(self) -> str:
        with self._db() as db:
            return db.execute("PRAGMA journal_mode").fetchone()[0]

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """Połączenie z zatwierdzeniem zmian i zamknięciem (sam `with sqlite3.connect()` nie zamyka pliku)."""
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def _now(self) -> str:
        return self.clock().isoformat(timespec="seconds").replace("+00:00", "Z")

    def owner(self, conversation: str) -> str | None:
        with self._db() as db:
            row = db.execute("SELECT konto FROM rozmowy WHERE id = ?", (conversation,)).fetchone()
        return row[0] if row else None

    def append(self, account: str, conversation: str, question: str, day: str | None,
               answer: dict[str, Any]) -> str | None:
        """Dopisuje wymianę do rozmowy (zakłada ją przy pierwszym pytaniu) i zwraca identyfikator rozmowy, w której
        ją zapisano; None, gdy rozmowa należy do innego konta albo jest już za długa.

        To samo pytanie zadane od nowa w nowej rozmowie (np. po odświeżeniu strony w trakcie odpowiedzi — serwer
        i tak ją kończy i zapisuje) zastępuje niedawną rozmowę z tym jednym pytaniem, zamiast ją dublować."""
        turn = {"pytanie": question, "dzien": day, "odpowiedz": answer}
        now = self._now()
        with self._lock, self._db() as db:
            row = db.execute("SELECT konto, tury FROM rozmowy WHERE id = ?", (conversation,)).fetchone()
            if row is None:
                repeated = self._repeated(db, account, question, day)
                if repeated:
                    conversation = repeated
                    db.execute("UPDATE rozmowy SET tury = ?, zmieniono = ? WHERE id = ?",
                               (json.dumps([turn], ensure_ascii=False), now, conversation))
                else:
                    db.execute("INSERT INTO rozmowy VALUES (?, ?, ?, ?, ?, ?)",
                               (conversation, account, title_of(question), now, now,
                                json.dumps([turn], ensure_ascii=False)))
            else:
                turns = json.loads(row[1])
                if row[0] != account or len(turns) >= MAX_TURNS:
                    return None
                turns.append(turn)
                db.execute("UPDATE rozmowy SET tury = ?, zmieniono = ? WHERE id = ?",
                           (json.dumps(turns, ensure_ascii=False), now, conversation))
            self._forget(db, account)
        return conversation

    def _repeated(self, db: sqlite3.Connection, account: str, question: str, day: str | None) -> str | None:
        """Niedawna (REPEAT_MINUTES) rozmowa konta z jednym pytaniem: tym samym i o ten sam dzień stanu prawnego."""
        since = (self.clock() - timedelta(minutes=REPEAT_MINUTES)).isoformat(timespec="seconds").replace("+00:00", "Z")
        wanted = " ".join(question.split()).casefold()
        for ident, turns in db.execute("SELECT id, tury FROM rozmowy WHERE konto = ? AND zmieniono >= ? "
                                       "ORDER BY zmieniono DESC", (account, since)):
            stored = json.loads(turns)
            if (len(stored) == 1 and stored[0].get("dzien") == day
                    and " ".join(stored[0]["pytanie"].split()).casefold() == wanted):
                return ident
        return None

    def list(self, account: str) -> list[dict[str, str]]:
        with self._lock, self._db() as db:
            self._forget(db, account)
            rows = db.execute("SELECT id, tytul, zmieniono FROM rozmowy WHERE konto = ? ORDER BY zmieniono DESC, "
                              "rowid DESC", (account,)).fetchall()
        return [{"id": row[0], "tytul": row[1], "zmieniono": row[2]} for row in rows]

    def get(self, account: str, conversation: str) -> dict[str, Any] | None:
        with self._db() as db:
            row = db.execute("SELECT id, tytul, zmieniono, tury FROM rozmowy WHERE id = ? AND konto = ?",
                             (conversation, account)).fetchone()
        if row is None:
            return None
        return {"id": row[0], "tytul": row[1], "zmieniono": row[2], "tury": json.loads(row[3])}

    def delete(self, account: str, conversation: str) -> bool:
        with self._lock, self._db() as db:
            return db.execute("DELETE FROM rozmowy WHERE id = ? AND konto = ?", (conversation, account)).rowcount > 0

    def clear(self, account: str) -> int:
        with self._lock, self._db() as db:
            return db.execute("DELETE FROM rozmowy WHERE konto = ?", (account,)).rowcount

    def _forget(self, db: sqlite3.Connection, account: str) -> None:
        """Rozmowy starsze niż `days` dni (wszystkich kont) i nadmiarowe rozmowy tego konta."""
        cutoff = (self.clock() - timedelta(days=self.days)).isoformat(timespec="seconds").replace("+00:00", "Z")
        db.execute("DELETE FROM rozmowy WHERE zmieniono < ?", (cutoff,))
        db.execute("DELETE FROM rozmowy WHERE konto = ? AND id NOT IN (SELECT id FROM rozmowy WHERE konto = ? "
                   "ORDER BY zmieniono DESC, rowid DESC LIMIT ?)", (account, account, self.limit))
