"""Odczyt metadanych aktów prawnych z tytułów, opisów na BIP, nazw plików i treści dokumentów."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

MONTHS = {
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6,
    "lipca": 7, "sierpnia": 8, "września": 9, "października": 10, "listopada": 11, "grudnia": 12,
}
_DATE = rf"(\d{{1,2}})\s+({'|'.join(MONTHS)})\s+(\d{{4}})|(\d{{1,2}})\.(\d{{1,2}})\.(\d{{4}})"
DATE = re.compile(_DATE, re.IGNORECASE)

_ACT = re.compile(
    r"\b(uchwał\w*|zarządzeni\w*|obwieszczeni\w*)\s+(?:nr|no)\.?\s*(\d+\s*/\s*\d{4}(?:\s*-\s*\d{2,4})?)",
    re.IGNORECASE,
)
_ACT_DATE = re.compile(rf"z\s+dnia\s+(?:{_DATE})", re.IGNORECASE)
_AMENDS = re.compile(
    r"zmieniając\w*\s+(?:uchwał\w*|zarządzeni\w*)\s+(?:nr|no)\.?\s*(\d+/\d{4})", re.IGNORECASE
)
_VALID_FROM = re.compile(rf"obowiązuj\w*\s+od\s+(?:dnia\s+)?(?:{_DATE})", re.IGNORECASE)
_VALID_TO = re.compile(rf"\bdo\s+(?:dnia\s+)?(?:{_DATE})", re.IGNORECASE)
_CONSOLIDATED = re.compile(r"tekst\w*\s+jednolit|\bt\.\s?j\.", re.IGNORECASE)
_AMENDMENT_WORDS = re.compile(r"zmieniając|w\s+sprawie\s+zmian", re.IGNORECASE)
_ENGLISH = re.compile(
    r"^(resolution|order|appendix|study regulations|regulations|the regulations)\b", re.IGNORECASE
)
_FORM = re.compile(
    r"^(?:wzór|wniosek|oświadczenie|zaświadczenie|wezwanie|upoważnienie|wykaz)\b", re.IGNORECASE
)
_REGULATION_TEXT = re.compile(r"^(?:regulamin|statut)\b", re.IGNORECASE)
_ORGANS = (
    ("samorządu studenckiego", "Samorząd Studencki"),
    ("senatu", "Senat"),
    ("rady uczelni", "Rada Uczelni"),
    ("rektora", "Rektor"),
    ("marszałka sejmu", "Marszałek Sejmu"),
)

# Nazwy plików z BIP często zawierają datę aktu i numer aktu zmienianego, np.
# zarz_3_2026_z_22_01_2026_zm_zarz_51_2021_z_dn_13_05_2021_....pdf
_FILENAME_ACT = re.compile(r"^(?:zarz|zarzadzenie|uch|uchwala)_(?:nr_)?(\d+)_(\d{4})_", re.IGNORECASE)
# Załącznik do aktu, np. zal_1_do_zarz_5_2026_z_02_02_2026_regulamin_swiadczen_dla_studentow.pdf
_FILENAME_PARENT_ACT = re.compile(r"(?:^|_)do_(zarz|uch)\w*?_(?:nr_)?(\d+)_(\d{4})(?:_|\.|$)", re.IGNORECASE)
_FILENAME_DATE = re.compile(r"_z_(?:dnia_)?(\d{1,2})_?(\d{2})_?(\d{4})")
_FILENAME_AMENDS = re.compile(r"_(?:zm|zmieniajace)_(?:zarz|uch)(?:_nr)?_(\d+)_(\d{4})", re.IGNORECASE)
_FILENAME_CYCLE = re.compile(r"(20\d{2})[_/-](20\d{2}|\d{2})(?:\D|$)")
_FILENAME_CONSOLIDATED = re.compile(r"tekst_jednolity", re.IGNORECASE)

# Klauzula kończy się kropką przed spacją (nie w środku daty typu 1.10.2026), średnikiem albo końcem tekstu.
_EFFECTIVE = re.compile(
    r"(?:(?P<subject>\w+)\s+)?(?:wchodzi|wchodzą)\s+w\s+życie\s+(?P<rest>[^;]{0,200}?)(?:\.(?=\s|$)|;|$)",
    re.IGNORECASE,
)
_ACT_SUBJECTS = {"uchwała", "zarządzenie", "obwieszczenie", "rozporządzenie", "ustawa"}
_EFFECTIVE_EVENTS = (
    ("podjęcia", "z dniem podjęcia"),
    ("podpisania", "z dniem podpisania"),
    ("wydania", "z dniem wydania"),
    ("ogłoszenia", "z dniem ogłoszenia"),
)
_APPLIES_UNTIL = re.compile(rf"z\s+mocą\s+(?:obowiązującą\s+)?do\s+(?:dnia\s+)?(?:{_DATE})", re.IGNORECASE)
_APPLIES_FROM = re.compile(rf"z\s+mocą\s+(?:obowiązującą\s+)?od\s+(?:dnia\s+)?(?:{_DATE})", re.IGNORECASE)
_TRANSITIONAL = re.compile(
    r"przepis\w*\s+przejściow\w*|stosuje\s+się\s+(?:przepisy\s+)?dotychczasow\w*"
    r"|którzy\s+rozpoczęl\w*\s+studia|do\s+(?:spraw|postępowań)\s+wszczętych",
    re.IGNORECASE,
)


@dataclass
class TitleInfo:
    kind: str | None = None
    number: str | None = None
    organ: str | None = None
    act_date: date | None = None
    amends: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    cycle: str | None = None
    consolidated: bool = False
    amendment: bool = False
    attachment: bool = False
    form: bool = False
    regulation_text: bool = False
    english: bool = False


@dataclass
class EffectiveInfo:
    clauses: list[str] = field(default_factory=list)
    main_date: date | None = None  # data wejścia w życie z głównej klauzuli aktu
    main_event: str | None = None  # np. „z dniem podjęcia”: data wynika z daty aktu
    delay_days: int = 0  # „po upływie dwóch tygodni od dnia podania do wiadomości pracowników”: dni po dacie aktu
    applies_from: date | None = None  # „z mocą od …”
    until: date | None = None  # „z mocą obowiązującą do …”: przepis czasowy
    exceptions: list[str] = field(default_factory=list)  # „z wyjątkiem § …”: inne terminy dla części przepisów
    transitional: list[str] = field(default_factory=list)


def to_date(match: re.Match[str], offset: int = 0) -> date | None:
    """Zamienia dopasowanie wzorca `DATE` (od grupy `offset` + 1) na datę."""
    groups = match.groups()[offset : offset + 6]
    try:
        if groups[0]:
            return date(int(groups[2]), MONTHS[groups[1].lower()], int(groups[0]))
        if groups[3]:
            return date(int(groups[5]), int(groups[4]), int(groups[3]))
    except (ValueError, KeyError):
        return None
    return None


def first_date(text: str) -> date | None:
    match = DATE.search(text)
    return to_date(match) if match else None


def valid_from_dates(labels: list[str]) -> list[date]:
    """Wszystkie różne daty „obowiązuje od” z opisów dokumentu, w kolejności wystąpienia."""
    found = [to_date(match) for match in _VALID_FROM.finditer(" | ".join(labels))]
    return list(dict.fromkeys(day for day in found if day))


def parse_title(labels: list[str], filename: str = "") -> TitleInfo:
    """Odczytuje rodzaj, numer, organ i datę aktu oraz cechy dokumentu z jego opisów i nazwy pliku."""
    text = " | ".join(labels)
    info = TitleInfo()
    info.english = bool(_ENGLISH.match(labels[0] if labels else "")) or bool(
        re.search(r"(_en|^appendix.*|^order.*)\.\w+$", filename, re.IGNORECASE)
    )
    if act := _ACT.search(text):
        info.kind = _kind(act.group(1))
        info.number = re.sub(r"\s+", "", act.group(2))
    lowered = text.lower()
    info.organ = next((name for key, name in _ORGANS if key in lowered), None)
    if match := _ACT_DATE.search(text):
        info.act_date = to_date(match)
    if match := _AMENDS.search(text):
        info.amends = match.group(1)
    if match := _VALID_FROM.search(text):
        info.valid_from = to_date(match)
    if match := _VALID_TO.search(text, match.end() if match else 0):
        info.valid_to = to_date(match)
    info.consolidated = bool(_CONSOLIDATED.search(text) or _FILENAME_CONSOLIDATED.search(filename))
    info.amendment = bool(info.amends or _AMENDMENT_WORDS.search(text))
    info.attachment = any(label.lower().startswith("załącznik") for label in labels) or filename.startswith("zal")
    info.form = any(_FORM.match(label) for label in labels)
    info.regulation_text = any(_REGULATION_TEXT.match(label) for label in labels)
    _fill_from_filename(info, filename)
    return info


def _fill_from_filename(info: TitleInfo, filename: str) -> None:
    if info.number is None and (match := _FILENAME_ACT.search(filename)):
        info.number = f"{match.group(1)}/{match.group(2)}"
        info.kind = info.kind or ("zarządzenie" if filename.lower().startswith("zarz") else "uchwała")
    if info.number is None and (match := _FILENAME_PARENT_ACT.search(filename)):
        info.number = f"{match.group(2)}/{match.group(3)}"
        info.kind = info.kind or ("zarządzenie" if match.group(1).lower() == "zarz" else "uchwała")
    if info.act_date is None and (match := _FILENAME_DATE.search(filename)):
        try:
            info.act_date = date(int(match.group(3)), int(match.group(2)), int(match.group(1)))
        except ValueError:
            pass
    if info.amends is None and (match := _FILENAME_AMENDS.search(filename)):
        info.amends = f"{match.group(1)}/{match.group(2)}"
        info.amendment = True
    if match := _FILENAME_CYCLE.search(filename.rsplit(".", 1)[0][-12:]):
        end = match.group(2)
        info.cycle = f"{match.group(1)}/{end if len(end) == 4 else match.group(1)[:2] + end}"


def _kind(word: str) -> str:
    word = word.lower()
    if word.startswith("uchwał"):
        return "uchwała"
    if word.startswith("zarządz"):
        return "zarządzenie"
    return "obwieszczenie"


def role_for(info: TitleInfo) -> str:
    """Rola dokumentu w historii aktu: od niej zależy, czy trafia do indeksu i na oś czasu."""
    if info.english:
        return "tlumaczenie"
    if info.organ == "Samorząd Studencki":
        return "opinia"
    # Uchwała „w sprawie zmian … i przyjęcia tekstu jednolitego” jest zmianą; tekstem jednolitym jest jej załącznik.
    if info.consolidated and (info.attachment or not info.amendment):
        return "tekst_jednolity"
    if info.amendment:
        return "zmiana"
    if info.form:
        return "formularz"
    if info.attachment and info.regulation_text:  # np. „Załącznik do Uchwały nr 49/2019 || Statut …”
        return "tekst"
    if info.attachment:
        return "zalacznik"
    if info.kind:
        return "akt_bazowy"
    if info.regulation_text or info.valid_from or info.valid_to:
        return "tekst"
    return "inny"


def main_clause_span(text: str) -> tuple[int, int] | None:
    """Położenie głównej klauzuli o wejściu w życie (tej, której podmiotem jest sam akt) w tekście."""
    matches = list(_EFFECTIVE.finditer(text))
    main = next(
        (match for match in matches if (match.group("subject") or "").lower() in _ACT_SUBJECTS),
        matches[0] if matches else None,
    )
    return main.span() if main else None


def parse_effective(text: str) -> EffectiveInfo:
    """Odczytuje z treści aktu klauzule o wejściu w życie i fragmenty przepisów przejściowych.

    Za główną uznajemy pierwszą klauzulę, której podmiotem jest sam akt („Uchwała wchodzi w życie…”);
    pozostałe zostają w `clauses` do przeglądu.
    """
    flat = re.sub(r"\s+", " ", text)
    info = EffectiveInfo()
    matches = list(_EFFECTIVE.finditer(flat))
    info.clauses = [f"wchodzi w życie {match.group('rest').strip()}" for match in matches]
    main = next(
        (match for match in matches if (match.group("subject") or "").lower() in _ACT_SUBJECTS),
        matches[0] if matches else None,
    )
    if main is not None:
        _read_main_clause(main.group("rest"), info)
    for match in _TRANSITIONAL.finditer(flat):
        start, end = max(0, match.start() - 150), min(len(flat), match.end() + 150)
        info.transitional.append(flat[start:end].strip())
    return info


def _read_main_clause(rest: str, info: EffectiveInfo) -> None:
    # W aktach PRz występuje i „z wyjątkiem”, i „za wyjątkiem” (np. zarządzenie 5/2023).
    main, *exception = re.split(r"\bza?\s+wyjątkiem\b", rest, maxsplit=1, flags=re.IGNORECASE)
    if exception:
        info.exceptions.append(f"z wyjątkiem {exception[0].strip()}")
    if match := _APPLIES_UNTIL.search(main):
        info.until = to_date(match)
        main = main[: match.start()]
    if match := _APPLIES_FROM.search(main):
        info.applies_from = to_date(match)
        main = main[: match.start()]
    lowered = main.lower()
    if (found := first_date(main)) is not None:
        info.main_date = found
    elif "do wiadomości pracowników" in lowered and re.search(r"dwóch\s+tygodni|14\s+dni", lowered):
        # Regulaminy pracy i wynagradzania (art. 104³ i 77² Kodeksu pracy): dnia podania do wiadomości akt nie podaje,
        # przyjmujemy dzień wydania aktu.
        info.main_event, info.delay_days = "po upływie dwóch tygodni od podania do wiadomości pracowników", 14
    elif "upływie" not in lowered:  # „po upływie 14 dni od dnia ogłoszenia” zostaje do przeglądu
        info.main_event = next((label for word, label in _EFFECTIVE_EVENTS if word in main.lower()), None)


def start_of_academic_year(day: date) -> date:
    """Najbliższy 1 października w dniu `day` lub później (rok akademicki zaczyna się 1 października)."""
    october_first = date(day.year, 10, 1)
    return october_first if day <= october_first else date(day.year + 1, 10, 1)


def period_from_name(filename: str) -> tuple[date, date, str] | None:
    """Okres obowiązywania dokumentu wydawanego na semestr albo rok akademicki, z nazwy pliku: „…_sem_zim_2026_27”,
    „harmonogram_2026_2027_sem_zimowy”, „hmg_2023_2024_zima” → semestr zimowy (1.10–koniec lutego), „…_sem__letni_
    2024_25”, „…_lato” → letni (1.03–30.09), „…_2026_2027”, „…_rok_akad_2025_26” → cały rok akademicki,
    „…_w_okresie_wakacyjnym_2026” → wakacje (1.07–30.09). None, gdy w nazwie nie ma takiego okresu."""
    stem = filename.rsplit(".", 1)[0].lower()
    # Daty wprost: „…_w_okresie_01062021-30092021”, „…_od_1102023_do_30062024”, „…_obowiazujacy_od_01022019” (bez
    # końca: do następnego dokumentu).
    if found := re.search(r"(?:^|_)(?:od_)?(\d{1,2})(\d{2})(\d{4})(?:(?:-|_do_)(\d{1,2})(\d{2})(\d{4}))?(?!\d)", stem):
        if found.group(4) or stem[: found.start() + 4].endswith("od_") or "_od_" in stem[: found.end()]:
            try:
                start = date(int(found.group(3)), int(found.group(2)), int(found.group(1)))
                end = date(int(found.group(6)), int(found.group(5)), int(found.group(4))) if found.group(4) else None
            except ValueError:
                start = end = None
            if start and (end is None or end > start):
                label = f"od {start:%d.%m.%Y}" + (f" do {end:%d.%m.%Y}" if end else "")
                return start, end, label
    for found in re.finditer(r"(?<!\d)(\d{4})[_-](\d{4}|\d{2})(?!\d)", stem):
        first, second = int(found.group(1)), int(found.group(2)) % 100
        if second != (first + 1) % 100:
            continue
        if re.search(r"(?:^|_)(?:sem[a-z]*_*)?zim", stem):
            return date(first, 10, 1), date(first + 1, 3, 1) - timedelta(days=1), f"semestr zimowy {first}/{first + 1}"
        if re.search(r"(?:^|_)(?:sem[a-z]*_*)?(?:let|lato)", stem):
            return date(first + 1, 3, 1), date(first + 1, 9, 30), f"semestr letni {first}/{first + 1}"
        return date(first, 10, 1), date(first + 1, 9, 30), f"rok akademicki {first}/{first + 1}"
    if found := re.search(r"wakac\w*?_(\d{4})(?!\d)", stem):
        year = int(found.group(1))
        return date(year, 7, 1), date(year, 9, 30), f"wakacje {year}"
    return None


def widen_to_year(period: tuple[date, date, str]) -> tuple[date, date, str]:
    """Semestr → cały rok akademicki (np. harmonogram semestru letniego jest potrzebny już jesienią)."""
    start, _, label = period
    first = start.year if start.month >= 10 else start.year - 1
    if not label.startswith("semestr"):
        return period
    return date(first, 10, 1), date(first + 1, 9, 30), f"rok akademicki {first}/{first + 1}"


def recruitment_window(period: tuple[date, date, str], adopted: date | None) -> tuple[date, date, str]:
    """Zasady rekrutacji na rok akademicki X/X+1: od przyjęcia uchwały (najwcześniej od czerwca roku X-1) do końca
    rekrutacji, 30 września roku X — kandydaci pytają o nie przed rozpoczęciem roku, którego dotyczą."""
    first = period[0].year if period[0].month >= 10 else period[0].year - 1
    start = date(first - 1, 6, 1)
    return max(adopted, start) if adopted else start, date(first, 9, 30), f"rekrutacja na rok {first}/{first + 1}"
