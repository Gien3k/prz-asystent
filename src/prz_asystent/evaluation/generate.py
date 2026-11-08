"""Kandydaci na pytania testowe z przepisów w bazie wersji: Bielik formułuje pytania, przepis wzorcowy znamy z góry.

Każdy kandydat przechodzi automatyczną kontrolę (fragmenty kluczowe muszą dosłownie występować w przepisie,
pytanie nie może cytować przepisu ani podawać jego numeru), a potem przegląd człowieka (eval/przeglad.yaml).

Uruchom z katalogu projektu:  .venv\\Scripts\\python.exe -I -m prz_asystent.evaluation.generate
"""

from __future__ import annotations

import random
import re
import sqlite3
import sys
from collections.abc import Iterator
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from ..config import Settings
from ..llm import LLMClient, LLMError
from ..versions.store import DB_PATH
from . import dataset
from .dataset import Gold, Question

CANDIDATES_PATH = Path("eval/kandydaci.yaml")
GLOSSARY_PATH = Path("corpus/slownik.yaml")
SEED = 2026
SIMPLE = {"regulamin-studiow": 12, "regulamin-swiadczen": 8, "statut": 5, "zasady-oplat": 3, "oplaty-powtarzanie": 1,
          "ustawa-pswin": 5, "rozporzadzenie-studia": 3}
TEMPORAL = {"regulamin-studiow": 4, "statut": 2, "ustawa-pswin": 2, "rozporzadzenie-studia": 1, "zasady-oplat": 1}
MULTI = {"regulamin-studiow": 6, "regulamin-swiadczen": 4, "statut": 3, "zasady-oplat": 2, "ustawa-pswin": 2,
         "rozporzadzenie-studia": 1}
COLLOQUIAL = 15
_ATTEMPTS = 3  # ilu kandydatów na jedno miejsce sprawdzamy, zanim się poddamy

SYSTEM = (
    "Jesteś autorem pytań testowych dla asystenta, który odpowiada studentom i pracownikom Politechniki "
    "Rzeszowskiej na pytania o regulaminy i przepisy o studiach. Pytania piszesz tak, jak zadałby je student: "
    "prostym językiem, bez numerów paragrafów i artykułów, bez cytowania przepisu."
)
_CURRENT = (
    "kind = 'przepis' AND status = '' AND cycle IS NULL AND length(text) BETWEEN 150 AND 1200 "
    "AND unit NOT LIKE 'akt%' AND unit NOT LIKE 'czesc%' AND unit NOT LIKE 'plik:%' AND unit NOT LIKE '%fragment%' "
    "AND unit NOT LIKE 'tekst%' AND lower(text) NOT LIKE '%uchylon%'"
)
# W ustawie bierzemy przepisy o studiach i studentach, a nie np. o ewaluacji jakości działalności naukowej.
_STUDENT_ARTICLES = "(path LIKE '%studi%' OR path LIKE '%Studen%' OR path LIKE '%świadcz%')"


class SimpleItem(BaseModel):
    pytanie: str = Field(description="pytanie studenta, bez numerów przepisów")
    odpowiedz: str = Field(description="krótka odpowiedź (1–2 zdania) wynikająca z przepisu")
    kluczowe: list[str] = Field(
        description="1–3 najważniejsze fragmenty odpowiedzi skopiowane dosłownie z przepisu (liczby, terminy, nazwy)"
    )


class TemporalItem(BaseModel):
    pytanie: str = Field(description="jedno pytanie, na które obie wersje przepisu odpowiadają inaczej")
    odpowiedz_wczesniej: str
    kluczowe_wczesniej: list[str] = Field(description="1–2 fragmenty skopiowane dosłownie z wcześniejszej wersji")
    odpowiedz_pozniej: str
    kluczowe_pozniej: list[str] = Field(description="1–2 fragmenty skopiowane dosłownie z późniejszej wersji")


class MultiItem(BaseModel):
    pytanie: str = Field(description="pytanie, na które pełna odpowiedź wymaga obu przepisów")
    odpowiedz: str
    kluczowe_a: list[str] = Field(description="1–2 fragmenty skopiowane dosłownie z przepisu A")
    kluczowe_b: list[str] = Field(description="1–2 fragmenty skopiowane dosłownie z przepisu B")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    settings = Settings()
    client = LLMClient(settings)
    rng = random.Random(SEED)
    today = date.today()
    questions = (
        simple_questions(db, client, rng, today)
        + temporal_questions(db, client, rng, today)
        + multi_questions(db, client, rng, today)
        + colloquial_questions(db, client, rng, today)
    )
    for question in questions:
        question.podzial = dataset.split_of(question.id)
    dataset.save(questions, CANDIDATES_PATH, "# Kandydaci wygenerowani przez: python -m prz_asystent.evaluation.generate\n"
                                             "# Przegląd i poprawki: eval/przeglad.yaml (nie edytuj tego pliku).")
    usage = client.usage
    print(f"Kandydatów: {len(questions)}; zapytań do API: {usage.calls}, z pamięci: {usage.cached_calls}; "
          f"koszt ok. {usage.cost_usd(settings.llm_price_usd_per_mtok):.3f} USD → {CANDIDATES_PATH}")
    return 0


def simple_questions(db: sqlite3.Connection, client: LLMClient, rng: random.Random, today: date) -> list[Question]:
    result = []
    for work, quota in SIMPLE.items():
        extra = f" AND {_STUDENT_ARTICLES}" if work == "ustawa-pswin" else ""
        rows = db.execute(f"SELECT * FROM provisions WHERE work = ? AND valid_to IS NULL AND {_CURRENT}{extra}",
                          (work,)).fetchall()
        rng.shuffle(rows)
        accepted = 0
        for row in rows[: quota * _ATTEMPTS]:
            if accepted == quota:
                break
            item = _ask(client, f"Przepis: {_describe(row)}\n\n{row['text']}\n\nUłóż jedno pytanie, na które "
                                "odpowiedź jest w tym przepisie. Podaj krótką odpowiedź i fragmenty kluczowe.", SimpleItem)
            keywords = _keywords(item, "kluczowe", row["text"]) if item else []
            if item and keywords and _question_ok(item.pytanie, [row["text"]]):
                result.append(_question("P", len(result) + 1, "prosta", item.pytanie, today, [row], item.odpowiedz,
                                        keywords))
                accepted += 1
    return result


def temporal_questions(db: sqlite3.Connection, client: LLMClient, rng: random.Random, today: date) -> list[Question]:
    result: list[Question] = []
    for work, quota in TEMPORAL.items():
        pairs = list(_changed_pairs(db, work))
        rng.shuffle(pairs)
        accepted = 0
        for old, new in pairs[: quota * _ATTEMPTS]:
            if accepted == quota:
                break
            old_day, new_day = _exact_day(db, old, today), _exact_day(db, new, today)
            if old_day is None or new_day is None:
                continue
            item = _ask(client, f"Przepis zmienił brzmienie.\n\nWcześniejsza wersja ({_describe(old)}, obowiązywała od "
                                f"{old['valid_from']} do {old['valid_to']}):\n{old['text']}\n\nPóźniejsza wersja "
                                f"(od {new['valid_from']}):\n{new['text']}\n\nUłóż jedno pytanie, na które odpowiedź "
                                "jest inna według każdej z wersji, i podaj obie odpowiedzi.", TemporalItem)
            if item is None:
                continue
            before = _keywords(item, "kluczowe_wczesniej", old["text"])
            after = _keywords(item, "kluczowe_pozniej", new["text"])
            differs = any(_norm(k) not in _norm(new["text"]) for k in before) or any(
                _norm(k) not in _norm(old["text"]) for k in after)
            if not (before and after and differs and _question_ok(item.pytanie, [old["text"], new["text"]])):
                continue
            number = len(result) + 1
            result.append(_question("C", number * 2 - 1, "czasowa", item.pytanie, old_day, [old],
                                    item.odpowiedz_wczesniej, before))
            result.append(_question("C", number * 2, "czasowa", item.pytanie, new_day, [new], item.odpowiedz_pozniej,
                                    after))
            accepted += 1
    return result


def multi_questions(db: sqlite3.Connection, client: LLMClient, rng: random.Random, today: date) -> list[Question]:
    result: list[Question] = []
    for work, quota in MULTI.items():
        pairs = list(_reference_pairs(db, work))
        rng.shuffle(pairs)
        accepted, used = 0, set()
        for source, target in pairs:
            if accepted == quota or len(used) >= quota * _ATTEMPTS:
                break
            if source["unit"] in used:
                continue
            used.add(source["unit"])
            item = _ask(client, f"Przepis A ({_describe(source)}) odsyła do przepisu B ({_describe(target)}).\n\n"
                                f"Przepis A:\n{source['text']}\n\nPrzepis B:\n{target['text']}\n\nUłóż jedno pytanie, "
                                "na które pełna odpowiedź wymaga obu przepisów, i podaj odpowiedź.", MultiItem)
            if item is None:
                continue
            first, second = _keywords(item, "kluczowe_a", source["text"]), _keywords(item, "kluczowe_b", target["text"])
            if first and second and _question_ok(item.pytanie, [source["text"], target["text"]]):
                result.append(_question("W", len(result) + 1, "wieloprzepisowa", item.pytanie, today, [source, target],
                                        item.odpowiedz, first + second))
                accepted += 1
    return result


def colloquial_questions(db: sqlite3.Connection, client: LLMClient, rng: random.Random, today: date) -> list[Question]:
    glossary = yaml.safe_load(GLOSSARY_PATH.read_text(encoding="utf-8"))
    pairs = [(slang, formal) for slang, terms in glossary.items() for formal in terms if formal.lower() != slang.lower()]
    rng.shuffle(pairs)
    result: list[Question] = []
    used_units: set[tuple[str, str]] = set()
    for slang, formal in pairs:
        if len(result) == COLLOQUIAL:
            break
        rows = [row for row in db.execute(f"SELECT * FROM provisions WHERE valid_to IS NULL AND {_CURRENT} "
                                          "AND lower(text) LIKE ? AND work != 'ustawa-pswin'", (f"%{formal.lower()}%",))
                if (row["work"], row["unit"]) not in used_units]
        if not rows:
            continue
        row = rng.choice(rows)
        used_units.add((row["work"], row["unit"]))
        item = _ask(client, f"Przepis: {_describe(row)}\n\n{row['text']}\n\nUłóż pytanie, jakie student napisałby na "
                            f"grupie studenckiej: potocznie, krótko, ze słowem „{slang}” zamiast „{formal}”. "
                            "Podaj krótką odpowiedź i fragmenty kluczowe.", SimpleItem)
        keywords = _keywords(item, "kluczowe", row["text"]) if item else []
        if item and keywords and slang.lower() in item.pytanie.lower() and _question_ok(item.pytanie, [row["text"]]):
            result.append(_question("K", len(result) + 1, "potoczna", item.pytanie, today, [row], item.odpowiedz,
                                    keywords, uwagi=f"„{slang}” = „{formal}”"))
    return result


# --- wybór przepisów ---


def _changed_pairs(db: sqlite3.Connection, work: str) -> Iterator[tuple[sqlite3.Row, sqlite3.Row]]:
    """Kolejne brzmienia tego samego przepisu z różnych dokumentów, zmienione, ale wciąż ten sam przepis."""
    units = db.execute("SELECT unit FROM provisions WHERE work = ? AND kind = 'przepis' AND status = '' "
                       "AND cycle IS NULL GROUP BY unit HAVING COUNT(DISTINCT text) >= 2", (work,)).fetchall()
    for (unit,) in units:
        if unit.startswith(("akt", "czesc", "plik:", "tekst")) or "fragment" in unit:
            continue
        rows = db.execute("SELECT * FROM provisions WHERE work = ? AND unit = ? AND kind = 'przepis' AND status = '' "
                          "ORDER BY valid_from", (work, unit)).fetchall()
        for old, new in zip(rows, rows[1:]):
            lengths_ok = all(120 <= len(row["text"]) <= 1200 for row in (old, new))
            ratio = SequenceMatcher(None, old["text"], new["text"], autojunk=False).ratio()
            if old["document"] != new["document"] and lengths_ok and 0.5 <= ratio <= 0.97:
                yield old, new


def _reference_pairs(db: sqlite3.Connection, work: str) -> Iterator[tuple[sqlite3.Row, sqlite3.Row]]:
    """Przepis A z rozwiązanym odesłaniem do przepisu B (obecne brzmienia obu)."""
    query = (f"SELECT p.*, r.target_unit, r.target_work FROM refs r JOIN provisions p ON p.id = r.provision "
             f"WHERE p.work = ? AND p.valid_to IS NULL AND r.resolved = 1 "
             f"AND (r.target_work IS NULL OR r.target_work = 'ustawa-pswin') AND {_CURRENT.replace('length(text)', 'length(p.text)')}")
    for source in db.execute(query, (work,)).fetchall():
        target_work = source["target_work"] or work
        target_unit = source["target_unit"]
        if target_unit == source["unit"] or source["unit"].startswith(target_unit + "/") or target_unit.startswith(
                source["unit"] + "/"):
            continue
        target = db.execute("SELECT * FROM provisions WHERE work = ? AND valid_to IS NULL AND kind = 'przepis' "
                            "AND status != 'po_zmianie' AND (unit = ? OR unit LIKE ?) ORDER BY id LIMIT 1",
                            (target_work, target_unit, f"{target_unit}/%")).fetchone()
        if target is not None and 100 <= len(target["text"]) <= 1500:
            yield source, target


def _exact_day(db: sqlite3.Connection, row: sqlite3.Row, today: date) -> date | None:
    """Dzień w okresie obowiązywania brzmienia, w którym stan prawny jest dokładny (nie przybliżony)."""
    for state in db.execute("SELECT * FROM states WHERE work = ? AND source = ? AND approximate = 0 ORDER BY start",
                            (row["work"], row["document"])):
        low = max(date.fromisoformat(state["start"]), date.fromisoformat(row["valid_from"]))
        high = min(date.fromisoformat(state["end"]) if state["end"] else today + timedelta(days=1),
                   date.fromisoformat(row["valid_to"]) if row["valid_to"] else today + timedelta(days=1))
        if high - low > timedelta(days=1):
            return min(low + timedelta(days=20), high - timedelta(days=1))
    return None


# --- Bielik i kontrola jakości ---


def _ask(client: LLMClient, prompt: str, schema: type[BaseModel]) -> BaseModel | None:
    try:
        return client.structured([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], schema,
                                 max_tokens=600)
    except LLMError:
        return None


def _keywords(item: BaseModel, field: str, text: str) -> list[str]:
    """Fragmenty kluczowe, które naprawdę występują w przepisie (resztę odrzucamy jako zmyślone)."""
    return [keyword.strip() for keyword in getattr(item, field) if keyword.strip() and _norm(keyword) in _norm(text)]


def _question_ok(question: str, texts: list[str]) -> bool:
    words = question.split()
    if not 4 <= len(words) <= 40 or re.search(r"§|\bust\.|\bart\.|\bpkt\b", question):
        return False
    normalized = [_norm(text) for text in texts]
    # Pytanie nie może przepisywać przepisu (8 kolejnych słów z jego treści).
    return not any(_norm(" ".join(words[i : i + 8])) in text for i in range(len(words) - 7) for text in normalized)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _describe(row: sqlite3.Row) -> str:
    return f"{row['label']}, {row['work']}"


def _question(prefix: str, number: int, category: str, text: str, day: date, rows: list[sqlite3.Row], answer: str,
              keywords: list[str], uwagi: str | None = None) -> Question:
    return Question(id=f"{prefix}{number:03d}", kategoria=category, pytanie=text.strip(), stan_na=day,
                    przepisy=[Gold(dzielo=row["work"], jednostka=row["unit"]) for row in rows], odpowiedz=answer.strip(),
                    kluczowe=keywords, uwagi=uwagi)


if __name__ == "__main__":
    sys.exit(main())
