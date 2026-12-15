"""Narrator (reports/plan-prawdziwe-ai.md, 7.3): Bielik nadaje naturalne brzmienie tekstowi kompozytora tam, gdzie
szablon nie wystarcza — pod kontrolą wierności faktom (zasada A6).

- Wejście: wiadomość, `rozumiem`, fakty wyników (z kart), założenia, braki, propozycje i tekst kompozytora jako
  szkic. Wyjście: zwykły tekst, do 5 zdań, na „Ty”, w formach neutralnych płciowo; list nie przepisuje (są na
  kartach); o braku mówi wprost.
- Kontrola wierności: liczby, nazwiska, nazwy własne i tytuły w cudzysłowie muszą pochodzić z faktów (albo
  z wiadomości osoby); każde zadanie ma w tekście swój fakt kluczowy; długość do 700 znaków. Niezgodność albo 4 s bez
  wyniku: tekst kompozytora.
- Tryb `auto` (decyzja użytkownika 2): bez narratora przy przycisku i przy pojedynczym trafieniu pamięci szkieletów ze
  statusem `ok`; narrator nie dotyka tekstu drogi prawnej (przepisy, opis karty przez model).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..llm import LLMError
from .linker import fold, letters, word_similarity

DEADLINE = 4.0
LEADS = ("Wracając do",)  # nawiązania kompozytora do rozmowy, które narrator zachowuje na początku
MAX_TOKENS = 260
MAX_CHARS = 700
_NUMBER = re.compile(r"\d+(?:[.,/]\d+)*")
_QUOTED = re.compile(r"„([^”]{3,120})”")
_CAPITAL = re.compile(r"(?<![.!?]\s)(?<!^)(?<![\n„(])\b([A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]{2,}(?:-[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+)?)")
# Wyrazy z wielkiej litery, które nie są faktami (zwroty, skróty uczelni i systemów).
ALLOWED = {"twój", "twoja", "twoje", "twoich", "twoim", "twojej", "twojego", "politechnika", "politechniki",
           "rzeszowska", "rzeszowskiej", "prz", "krk", "usos", "ects", "ios", "pdf", "word", "studia", "karta",
           "kartę", "karcie", "formularze", "program", "studiów", "wydział", "wydziału", "dziekanat", "przycisk",
           "tabela", "tabeli", "egzaminy", "zagadnienia", "pokaż", "rozumowanie"}

PROMPT = """Jesteś doradcą akademickim Politechniki Rzeszowskiej. Piszesz krótką odpowiedź (najwyżej 5 zdań) na \
wiadomość studenta na podstawie faktów z systemu. Zasady:
- pisz na „Ty”, w formach neutralnych płciowo (bez „zrobiłeś/zrobiłaś”, „jesteś pewien”);
- używaj wyłącznie faktów z listy: nie dodawaj liczb, nazwisk, nazw przedmiotów ani zasad, których tam nie ma;
- nie przepisuj list (są na kartach pod odpowiedzią) — podsumuj i wskaż kartę;
- o braku danych mów wprost i podaj najbliższe trafienia, jeśli są;
- założenie (np. przyjęty semestr albo rocznik) nazwij jednym zdaniem;
- przy kilku prośbach odpowiedz na każdą, w tej kolejności;
- jeśli szkic zaczyna się od nawiązania do rozmowy („Wracając do Twojego kierunku…”), zacznij tak samo;
- zwracaj sam tekst odpowiedzi, bez nagłówków i bez cudzysłowów wokół całości."""


@dataclass
class Wynik:
    tekst: str
    przyjety: bool
    problemy: list[str] = field(default_factory=list)


def facts_block(results: list[Any]) -> str:
    lines = []
    for number, result in enumerate(results, 1):
        lines.append(f"Prośba {number} ({result.co}): {result.status}")
        lines += [f"- {fact.etykieta}: {fact.wartosc}" for fact in result.fakty[:24]]
        if result.brak is not None:
            info = result.brak
            lines.append(f"- brak: {info.czego}" + (f" ({info.gdzie})" if info.gdzie else "")
                         + (f"; powód: {info.powod}" if info.powod else ""))
            lines += [f"- najbliższe: {name}" for name in info.najblizsze]
            lines += [f"- dostępny rocznik: {cycle}" for cycle in info.dostepne]
        lines += [f"- założenie: {item.powod}" for item in result.zalozenia]
        labels = [choice.label for choice in (result.dopytanie.choices if result.dopytanie else [])
                  + result.przyciski][:6]
        if labels:
            lines.append("- przyciski: " + "; ".join(labels))
    return "\n".join(lines)


def _allowed_text(results: list[Any], message: str, draft: str) -> str:
    parts = [message, draft]
    for result in results:
        parts += [fact.wartosc for fact in result.fakty]
        if result.brak is not None:
            parts += [result.brak.czego, result.brak.powod or "", *result.brak.najblizsze, *result.brak.dostepne]
        parts += [item.powod for item in result.zalozenia]
        parts += [choice.label for choice in (result.dopytanie.choices if result.dopytanie else []) + result.przyciski]
    return " ".join(parts)


def _known_word(word: str, words: set[str]) -> bool:
    folded = fold(word)
    if folded in ALLOWED or folded in words:
        return True
    return any(word_similarity(folded, other) >= 0.95 or (len(folded) >= 6 and other.startswith(folded[:6]))
               for other in words)


GROUNDED = 0.5  # najmniejsza część wyrazów treściowych zdania obecna w faktach, szkicu albo wiadomości
COMMON = {fold(word) for word in (  # zwroty i słowa o aplikacji, które nie są faktami
    "jest", "przez", "oraz", "także", "tego", "tych", "które", "który", "która", "jako", "może", "można", "masz",
    "twój", "twoja", "twoje", "twoim", "twojego", "poniżej", "wynosi", "dotyczy", "znajdziesz", "szczegóły",
    "karcie", "karta", "karty", "kartę", "tabeli", "tabela", "przycisk", "przyciskiem", "informacje", "dane",
    "danych", "lista", "liście", "listę")}


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in text.replace("!", ".").replace("?", ".").replace(chr(10), ". ").split(". ")
            if part.strip()]


def _ungrounded(text: str, allowed: str) -> list[str]:
    """Zdania narratora bez oparcia (ogólniki spoza faktów: „Odpowiedzialność za zajęcia spoczywa na …”): mniej niż
    połowa wyrazów treściowych zdania (rdzenie pięcioliterowe) występuje w faktach, szkicu albo wiadomości."""
    stems = {fold(word)[:5] for word in letters(allowed) if len(word) >= 4}
    found = []
    for sentence in _sentences(text):
        words = [fold(word) for word in letters(sentence) if len(word) >= 4 and fold(word) not in COMMON]
        if len(words) >= 4 and sum(word[:5] in stems for word in words) / len(words) < GROUNDED:
            found.append(sentence[:80])
    return found


def check(text: str, results: list[Any], message: str, draft: str) -> list[str]:
    """Niezgodności tekstu narratora z faktami (pusta lista — tekst wierny)."""
    problems = []
    if not text.strip():
        return ["pusty tekst"]
    if len(text) > MAX_CHARS:
        problems.append(f"za długi tekst ({len(text)} znaków)")
    allowed = _allowed_text(results, message, draft)
    numbers = {number.replace(",", ".") for number in _NUMBER.findall(allowed)}
    for number in _NUMBER.findall(text):
        if number.replace(",", ".") not in numbers:
            problems.append(f"liczba spoza faktów: {number}")
    words = {fold(word) for word in letters(allowed)}
    for match in _CAPITAL.finditer(text):
        if not _known_word(match.group(1), words):
            problems.append(f"nazwa spoza faktów: {match.group(1)}")
    folded_allowed = fold(allowed)
    for quoted in _QUOTED.findall(text):
        if fold(quoted) not in folded_allowed and not all(_known_word(word, words) for word in letters(quoted)):
            problems.append(f"tytuł spoza faktów: „{quoted}”")
    problems += [f"zdanie spoza faktów: „{sentence}”" for sentence in _ungrounded(text, allowed)]
    folded_text = fold(text)
    for number, result in enumerate(results, 1):
        keys = [fact.wartosc for fact in result.fakty if fact.kluczowy]
        if not keys and result.brak is not None:
            keys = [result.brak.czego]
        if keys and not any(_contains(folded_text, key) for key in keys):
            problems.append(f"prośba {number} ({result.co}) bez faktu kluczowego")
    return problems


def _contains(folded_text: str, value: str) -> bool:
    """Fakt w tekście: co najmniej 60% jego wyrazów (z odmianą) — „Pracownią problemową II” zawiera fakt."""
    words = [fold(word) for word in letters(value) if len(word) > 2]
    if not words:
        return fold(value) in folded_text
    text_words = set(letters(folded_text))
    found = sum(1 for word in words if any(word_similarity(word, other) >= 0.9 or other.startswith(word[:6])
                                           for other in text_words))
    return found / len(words) >= 0.6


def narrate(llm: Any, message: str, understood: str | None, results: list[Any], draft: str) -> Wynik:
    """Tekst narratora albo — przy błędzie, przekroczeniu czasu albo niezgodności z faktami — tekst kompozytora."""
    content = (f"Wiadomość studenta: {message}\nRozumiem: {understood or message}\n\nFakty:\n{facts_block(results)}"
               f"\n\nTekst z danych (szkic do poprawy stylu, bez nowych faktów):\n{draft}")
    try:
        completion = llm.chat([{"role": "system", "content": PROMPT}, {"role": "user", "content": content}],
                              temperature=0.0, max_tokens=MAX_TOKENS, timeout=DEADLINE)
    except LLMError as error:
        return Wynik(draft, False, [f"narrator: {error}"])
    text = completion.text.strip().strip("„”\"")
    head, colon, rest = text.partition(":")
    if colon and len(head) < 60 and fold(head).startswith(("odpowiedz", "tekst", "poprawion")):
        text = rest.strip()  # „Odpowiedź na prośbę studenta: …” — wstęp o samym tekście, nie odpowiedź
    problems = check(text, results, message, draft)
    lead = next((item for item in LEADS if draft.startswith(item)), None)
    if lead is not None and not text.startswith(lead):
        problems.append(f"bez nawiązania „{lead}…” ze szkicu")
    if problems:
        return Wynik(draft, False, problems)
    return Wynik(text, True)


def applies(mode: str, source: str, results: list[Any]) -> bool:
    """Czy tura idzie przez narratora: `zawsze`, `nigdy` albo `auto` — bez narratora przycisk i pojedyncze trafienie
    pamięci szkieletów ze statusem `ok`; nigdy tekst drogi prawnej (przepisy i opis karty przez model)."""
    data = [result for result in results if not result.tekst_modelu]
    if mode == "nigdy" or not data or all(result.status == "dopytanie" for result in data):
        return False  # dopytanie zostaje w brzmieniu kompozytora (z przyciskami)
    if mode == "zawsze":
        return True
    if source == "akcja":
        return False
    return not (source == "pamiec" and len(results) == 1 and results[0].status == "ok")
