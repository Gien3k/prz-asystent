"""Odesłania, definicje i wzmianki o roczniku w treści przepisów."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_NUM = r"\d+[a-z]*"
_RANGE = rf"({_NUM})(?:\s*[-–]\s*{_NUM})?"  # pierwszy numer z zakresu „1–4”
_PARAGRAPH = re.compile(rf"§\s*{_RANGE}(?:\s+ust\.\s*{_RANGE})?(?:\s+pkt\s*{_RANGE})?")
_ARTICLE = re.compile(rf"\bart\.\s*{_RANGE}(?:\s+ust\.\s*{_RANGE})?(?:\s+pkt\s*{_RANGE})?(?:\s+lit\.\s*[a-z])?",
                      re.IGNORECASE)
_RELATIVE_UST = re.compile(rf"\bust\.\s*{_RANGE}")
# Dalsza część wyliczenia po odesłaniu („ i ust. 5”, „, 3 i 6”, „ oraz art. 79 ust. 2”): nazwa aktu stoi dopiero po nim
# („art. 77 ust. 2 i ust. 5 ustawy”) i dotyczy także pierwszego odesłania.
_ENUMERATION = re.compile(
    r"(?:(?:\s*(?:,|\bi\b|\boraz\b|\blub\b|\balbo\b|[–-])\s*|\s+(?=(?:ust|pkt|lit|art)\.|§))"
    r"(?:(?:(?:ust|pkt|art)\.?|§)\s*\d+[a-z]*(?:\s*[–-]\s*\d+[a-z]*)?|lit\.\s*[a-z]\b|\d+[a-z]*(?:\s*[–-]\s*\d+[a-z]*)?)"
    r")*")
# Między odesłaniem do paragrafu a „ust. …” tylko numery i spójniki: „ i 6 oraz ”, „, ”.
_CONTINUED = re.compile(r"(?:\s*(?:\d+[a-z]*|,|i|oraz|lub|albo|[–-]))*\s*")
_ATTACHMENT = re.compile(r"\bzałącznik\w*\s+nr\s+(\d+[a-z]?)", re.IGNORECASE)
# Co stoi po odesłaniu: inny akt albo ustawa.
_TARGETS = (
    (re.compile(r"^\s*(?:ust\.\s*\S+\s*)?(?:pkt\s*\S+\s*)?Statutu\b"), "statut"),
    (re.compile(r"^\s*(?:ust\.\s*\S+\s*)?(?:pkt\s*\S+\s*)?Regulaminu studiów\b"), "regulamin-studiow"),
    (re.compile(r"^\s*(?:ust\.\s*\S+\s*)?(?:pkt\s*\S+\s*)?Regulaminu świadczeń\b"), "regulamin-swiadczen"),
)
_OTHER_ACT = re.compile(r"^\s*(?:rozporządzenia|zarządzenia|uchwały|kodeksu|ustawy z dnia"
                        r"|ustawy\s+o\s+(?!szkolnictwie\s+wyższym\s+i\s+nauce))", re.IGNORECASE)
# „ustawy o podatku rolnym”, „ustawy o systemie oświaty” to inne ustawy; „ustawy o szkolnictwie wyższym i nauce” — PSWiN.
_PSWIN = re.compile(r"^\s*ustawy\b(?!\s+z\s+dnia|\s+o\s+(?!szkolnictwie\s+wyższym\s+i\s+nauce))"
                    r"|^\s*ustawy\s+z\s+dnia\s+20\s+lipca\s+2018", re.IGNORECASE)
_KEYWORD = re.compile(r"(\w{4,})\s+określon\w*\s+w\s*$")
# Sprawdzamy tylko pojęcia, które muszą dosłownie wystąpić w przepisie docelowym. Ogólne („w trybie”, „na zasadach”)
# dawały same fałszywe alarmy: przepis o trybie nie musi zawierać słowa „tryb”.
_CONCRETE_KEYWORDS = ("wzor", "wykaz", "tabel", "skal", "formular")

_CALLED = re.compile(r"zwan(?:y|a|e|ego|ej|ych|ym|ymi)\s+dalej\s+[„\"]([^”\"]{2,60})[”\"]")
_DEFINITION_ITEM = re.compile(
    r"^\d+[a-z]?\)\s+(.{2,80}?)\s+[–-]\s+(?:należy\s+przez\s+to\s+rozumieć|rozumie\s+się|oznacza)\s+(.+)$",
    re.MULTILINE,
)
_COHORT = re.compile(
    r"(?:którzy|które|która|który)\s+(?:rozpoczęli|rozpoczęły|rozpoczęła|rozpoczął|rozpoczną|rozpoczynają)"
    r"\s+studia[^.;]{0,120}"
    r"|cykl\w*\s+kształcenia\s+(?:rozpoczynając\w*\s+się\s+)?(?:od\s+)?(?:roku\s+akademickiego\s+)?\d{4}/\d{4}",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Reference:
    raw: str  # dosłowny fragment, np. „§ 30 ust. 1”
    target_work: str | None  # None: ten sam dokument; inaczej id dzieła albo „inny” (akt spoza korpusu)
    target_unit: str  # id jednostki docelowej, np. „§30/ust1”, „art86/ust1”, „zal3”
    keyword: str | None  # pojęcie sprzed odesłania („wzoru określonego w …”) do sprawdzenia w treści celu


def extract(text: str, unit_id: str, own_work: str) -> list[Reference]:
    """Odesłania z treści przepisu `unit_id` dzieła `own_work`."""
    prefix, current = _context(unit_id)
    found: list[Reference] = []
    taken: list[tuple[int, int]] = []
    for match in _PARAGRAPH.finditer(text):
        target = f"§{match.group(1)}" + (f"/ust{match.group(2)}" if match.group(2) else "")
        work = _following_work(_after_enumeration(text[match.end():]), own_work)
        found.append(Reference(match.group(0), work, target if work else prefix + target, _keyword(text, match)))
        taken.append(match.span())
    for match in _ARTICLE.finditer(text):
        target = f"art{match.group(1)}" + (f"/ust{match.group(2)}" if match.group(2) else "")
        after = _after_enumeration(text[match.end():])
        if _PSWIN.match(after) and own_work != "ustawa-pswin":
            work = "ustawa-pswin"
        elif _OTHER_ACT.match(after) or (own_work != "ustawa-pswin" and not _PSWIN.match(after)):
            work = "inny"
        else:
            work = None
        found.append(Reference(match.group(0), work, target, _keyword(text, match)))
        taken.append(match.span())
    for match in _RELATIVE_UST.finditer(text):
        if any(start <= match.start() < end for start, end in taken):
            continue
        # „§ 49 ust. 3 i 6 oraz ust. 16 i 19”: dalsze ustępy tego samego paragrafu, a nie paragrafu odsyłającego.
        previous = next((index for index in range(len(taken) - 1, -1, -1) if taken[index][1] <= match.start()
                         and _CONTINUED.fullmatch(text[taken[index][1]: match.start()])), None)
        if previous is not None and found[previous].target_work != "inny" and "/ust" in found[previous].target_unit:
            base = found[previous].target_unit.split("/ust")[0]
            found.append(Reference(match.group(0), found[previous].target_work, f"{base}/ust{match.group(1)}",
                                   _keyword(text, match)))
        elif current:
            found.append(Reference(match.group(0), None, f"{prefix}{current}/ust{match.group(1)}", _keyword(text, match)))
    for match in _ATTACHMENT.finditer(text):
        work = "inny" if _OTHER_ACT.match(text[match.end():]) else None
        found.append(Reference(match.group(0), work, f"zal{match.group(1)}", None))
    return found


def keyword_present(keyword: str, target_text: str) -> bool:
    """Czy treść celu zawiera pojęcie z odesłania (porównanie tematów wyrazów bez polskich znaków)."""
    stem = _plain(keyword)[:4]
    return stem in _plain(target_text)


def definitions(text: str) -> list[tuple[str, str]]:
    """Definiowane pojęcia: („Regulamin”, zdanie) z „zwany dalej …” i z wyliczeń „X – należy przez to rozumieć”."""
    found = [(match.group(1).strip(), _sentence_around(text, match.start())) for match in _CALLED.finditer(text)]
    found += [(match.group(1).strip(), match.group(0).strip()) for match in _DEFINITION_ITEM.finditer(text)]
    return found


def cohort_note(text: str) -> str | None:
    """Fragment, który uzależnia przepis od roku rozpoczęcia studiów (rocznika), jeśli jest."""
    match = _COHORT.search(text)
    return match.group(0).strip() if match else None


def _context(unit_id: str) -> tuple[str, str | None]:
    """Prefiks części dokumentu („zal3/”) i bieżący paragraf lub artykuł („§54”, „art75”)."""
    parts = unit_id.split("/")
    top_index = next((i for i, part in enumerate(parts) if part.startswith(("§", "art"))), None)
    if top_index is None:
        return ("/".join(parts[:-1]) + "/" if len(parts) > 1 else ""), None
    return "/".join(parts[:top_index]) + ("/" if top_index else ""), parts[top_index].split("@")[0]


def _after_enumeration(after: str) -> str:
    """Tekst po odesłaniu bez dalszej części wyliczenia (do sprawdzenia, jakiego aktu dotyczy odesłanie)."""
    return after[_ENUMERATION.match(after).end():]


def _following_work(after: str, own_work: str) -> str | None:
    for pattern, work in _TARGETS:
        if pattern.match(after):
            return None if work == own_work else work
    if _OTHER_ACT.match(after):
        return "inny"
    return None


def _keyword(text: str, match: re.Match[str]) -> str | None:
    found = _KEYWORD.search(text[: match.start()])
    if found and _plain(found.group(1)).startswith(_CONCRETE_KEYWORDS):
        return found.group(1)
    return None


def _sentence_around(text: str, position: int) -> str:
    start = max(text.rfind(".", 0, position), text.rfind("\n", 0, position)) + 1
    end = text.find(".", position)
    return text[start : end + 1 if end != -1 else len(text)].strip()


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("ł", "l"))
    return "".join(char for char in decomposed if not unicodedata.combining(char))
