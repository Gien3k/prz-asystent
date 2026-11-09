"""Pobiera dokumenty wskazane w corpus/sources.yaml i zapisuje spis do corpus/inventory.yaml.

Uruchom z katalogu projektu:  .venv\\Scripts\\python.exe -I -m prz_asystent.corpus.sync
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from . import acts, bip, eli, inventory, pdftext
from .http import PoliteClient
from .inventory import DOWNLOADED_ROLES, Document

CORPUS_DIR = Path("corpus")
RAW_DIR = Path("data/raw")
# Najwcześniejszy stan prawny, który system obsługuje (ustalenie z planu).
HISTORY_START = date(2019, 10, 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pobiera dokumenty korpusu i zapisuje ich spis.")
    parser.add_argument("--refresh", action="store_true", help="pobierz ponownie pliki, które są już lokalnie")
    parser.add_argument("--strony", nargs="+", metavar="FRAGMENT",
                        help="tylko strony BIP, których adres zawiera fragment; reszta spisu zostaje bez zmian")
    parser.add_argument("--eli", nargs="+", metavar="FRAGMENT",
                        help="tylko akty ELI, których identyfikator zawiera fragment (z --strony albo osobno)")
    args = parser.parse_args(argv)
    partial = bool(args.strony or args.eli)
    sys.stdout.reconfigure(encoding="utf-8")

    sources = yaml.safe_load((CORPUS_DIR / "sources.yaml").read_text(encoding="utf-8"))
    works = sources["works"]
    pages = [page for page in sources["bip_pages"]
             if not partial or any(part in (page.get("path") or page["url"]) for part in args.strony or [])]
    eli_acts = [entry for entry in sources["eli_acts"]
                if not partial or any(part in entry["eli"] for part in args.eli or [])]
    documents: list[Document] = []
    client = PoliteClient()
    try:
        for page in pages:
            print(f"BIP {page.get('path') or page['url']}")
            documents += sync_bip_page(client, page, works, refresh=args.refresh)
        for entry in eli_acts:
            print(f"ELI {entry['eli']}")
            documents += sync_eli_act(client, entry, refresh=args.refresh)
    finally:
        client.close()

    if partial:
        documents = _merge_pages(inventory.load(CORPUS_DIR / "inventory.yaml"), documents)
    # Ten sam plik bywa na kilku stronach BIP; zostawiamy pierwsze wystąpienie.
    unique: dict[str, Document] = {}
    for document in documents:
        unique.setdefault(document.id, document)
    documents = list(unique.values())
    overrides = yaml.safe_load((CORPUS_DIR / "overrides.yaml").read_text(encoding="utf-8")) or {}
    documents = inventory.apply_overrides(documents, overrides)
    inventory.save(documents, CORPUS_DIR / "inventory.yaml")
    downloaded = sum(1 for document in documents if document.path)
    print(f"Spis: {len(documents)} dokumentów, pobranych plików: {downloaded}")
    return 0


def _merge_pages(previous: list[Document], synced: list[Document]) -> list[Document]:
    """Spis po odświeżeniu części stron (`--strony`): dokumenty odświeżonych stron (to samo źródło `origin`) w miejscu
    ich dotychczasowych wpisów, dokumenty nowych stron na końcu, pozostałe bez zmian."""
    by_origin: dict[str, list[Document]] = {}
    for document in synced:
        by_origin.setdefault(document.origin, []).append(document)
    ids, origins = {document.id for document in synced}, set(by_origin)
    merged: list[Document] = []
    for document in previous:
        if document.origin in by_origin:
            merged += by_origin.pop(document.origin)
        elif document.origin not in origins and document.id not in ids:
            merged.append(document)
    return merged + [document for group in by_origin.values() for document in group]


def sync_bip_page(
    client: PoliteClient, page: dict[str, Any], works: dict[str, Any], refresh: bool
) -> list[Document]:
    url = bip.page_url(page)
    parts = urlparse(url)
    site = f"{parts.scheme}://{parts.netloc}"
    on_bip = site == bip.BIP_BASE
    target_dir = RAW_DIR / ("bip" if on_bip else parts.netloc.split(".")[0]) / parts.path.strip("/").replace("/", "_")
    if page.get("content"):
        return [_content_document(client, page, url, target_dir)]
    # Adresy plików są jednorazowe, więc pobieramy je zaraz po odczytaniu strony.
    files = bip.page_files(client, page)
    pdf_stems = {Path(file.filename).stem for file in files if file.filename.lower().endswith(".pdf")}
    documents = []
    for file in files:
        work = _work_for(page, file.filename)
        if work is None:
            continue
        # Reguła może mieć własną rolę i okres (np. cenniki akademików obok regulaminu na tej samej stronie).
        options = {**page, **_rule_for(page, file.filename)}
        info = acts.parse_title(file.labels, file.filename)
        role = acts.role_for(info)
        if re.search(r"_eng?$", Path(file.filename).stem, re.IGNORECASE):
            role = "tlumaczenie"
        elif options.get("role") and role != "tlumaczenie":
            role = options["role"]  # np. porozumienia Rektora z Samorządem: samodzielne dokumenty z okresem obowiązywania
        period = _period(options.get("period"), file, info)
        document = Document(
            id=f"{work}/{Path(file.filename).stem}" + ("" if file.filename.lower().endswith(".pdf") else "-doc"),
            work=work,
            source="bip",  # strony uczelni (BIP i strony dla studentów) — ten sam system i te same reguły dat
            origin=parts.path if on_bip else url,
            filename=file.filename,
            labels=file.labels,
            role=role,
            act_kind=info.kind,
            act_number=info.number,
            organ=info.organ,
            act_date=info.act_date,
            amends=info.amends,
            cycle=info.cycle,
            label_valid_from=period[0] if period else info.valid_from,
            label_valid_to=period[1] if period else info.valid_to,
        )
        if options.get("valid_from") and document.act_date is None and document.label_valid_from is None:
            # Plik bez daty w opisie i nazwie (procedura, program praktyk na stronie wydziału): obowiązuje od dnia
            # podanego przy stronie, jak treść stron jednostek (bieżący rok akademicki).
            document.label_valid_from = _iso_date(str(options["valid_from"]))
        if document.role not in DOWNLOADED_ROLES:
            document.note = "pominięty: brak mocy normatywnej albo wersja obcojęzyczna"
        elif options.get("period") and period is None:
            document.note = "pominięty: w nazwie pliku nie ma semestru ani roku akademickiego"
        elif not options.get("in_force") and not _in_history(document):
            document.note = f"pominięty: przestał obowiązywać przed {HISTORY_START.isoformat()}"
        elif not file.filename.lower().endswith(".pdf") and Path(file.filename).stem in pdf_stems:
            document.note = "pominięty: ten sam dokument jest też w PDF"
        else:
            local = target_dir / file.filename
            if not _download(client, file.url, local, refresh):
                document.note = "pominięty: pliku nie ma już na serwerze"
                documents.append(document)
                continue
            pages = _describe_file(document, local)
            if document.text_layer and not document.labels:
                document.labels = [_title_from(pages[0])]  # plik zdjęty ze strony: tytuł z pierwszej strony
            if period:
                document.note = f"obowiązuje: {period[2]} (okres z nazwy pliku)"
                # Tytuł widoczny w odpowiedzi; plik bez opisu i bez tekstu (skan) — nazwa pliku.
                title = document.labels[0] if document.labels else Path(file.filename).stem.replace("_", " ")
                document.labels[:1] = [f"{title} ({period[2]})"]
            if document.text_layer:
                if document.act_number is None:
                    _fill_from_header(document, pages[0])
                if document.role in {"akt_bazowy", "zmiana"}:
                    _read_effective(document, pages)
            _apply_work_rules(document, works.get(work, {}))
        documents.append(document)
    return documents


def _content_document(client: PoliteClient, page: dict[str, Any], url: str, target_dir: Path) -> Document:
    """Treść samej strony jako dokument (`content: true`), gdy zasady są tylko w HTML, a pliki obok to skany albo
    menu boczne (np. stawki i zasady Erasmusa). Tekst zapisujemy przy każdym pobraniu do pliku .txt; okres z opcji
    strony (`valid_from`, `valid_to`), tytuł z opcji `title`. Opcja `unit_info` (nazwa jednostki, np. „Centrum
    Języków Obcych”) oznacza informację jednostki ze strony WWW, a nie akt prawny: z dniem pobrania strony."""
    text = bip.page_content(client.get(url).text)
    stem = urlparse(url).path.strip("/").rsplit("/", 1)[-1]
    local = target_dir / f"{stem}.txt"
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(text, encoding="utf-8")
    document = Document(
        id=f"{page['work']}/{stem}",
        work=page["work"],
        source="bip",
        origin=url,
        filename=local.name,
        labels=[page["title"]],
        role=page.get("role", "zalacznik"),
        label_valid_from=page.get("valid_from"),
        label_valid_to=page.get("valid_to"),
        unit_info=page.get("unit_info"),
        fetched=date.today() if page.get("unit_info") else None,
    )
    _describe_file(document, local)
    if not document.text_layer:
        document.note = "pominięty: strona nie ma bloku treści"
    return document


def sync_eli_act(client: PoliteClient, entry: dict[str, Any], refresh: bool) -> list[Document]:
    work, base_eli = entry["work"], entry["eli"]
    target_dir = RAW_DIR / "eli" / base_eli.replace("/", "_")
    base = eli.act(client, base_eli)
    if entry.get("current_only"):
        # Wyciąg z ustawy spoza szkolnictwa wyższego (np. ubezpieczenie zdrowotne studentów): tylko obecne brzmienie
        # z tekstu ujednoliconego, bez historii — akt ma setki zmian, a potrzebne są pojedyncze przepisy.
        unified = _eli_document(client, work, base_eli, base, "tekst_ujednolicony", eli.UNIFIED, target_dir, refresh)
        unified.note = (f"wyciąg: tekst ujednolicony Kancelarii Sejmu, stan na {base.get('changeDate', '')[:10]}, "
                        "bez wcześniejszych brzmień")
        unified.label_valid_from = _iso_date(base.get("changeDate"))
        return [unified]
    documents = [_eli_document(client, work, base_eli, base, "akt_bazowy", eli.PUBLISHED, target_dir, refresh)]
    if eli.text_file(base, eli.UNIFIED):
        unified = _eli_document(client, work, base_eli, base, "tekst_ujednolicony", eli.UNIFIED, target_dir, refresh)
        unified.note = f"tekst ujednolicony Kancelarii Sejmu, stan na {base.get('changeDate', '')[:10]}"
        unified.label_valid_from = _iso_date(base.get("changeDate"))  # dzień, na który odpowiada ten tekst
        documents.append(unified)
    for reference in eli.references(base, "Inf. o tekście jednolitym"):
        metadata = eli.act(client, reference["id"])
        documents.append(
            _eli_document(client, work, reference["id"], metadata, "tekst_jednolity", eli.PUBLISHED, target_dir, refresh)
        )
    for reference in eli.references(base, "Akty zmieniające"):
        effective = date.fromisoformat(reference["date"]) if reference.get("date") else None
        # Teksty zmian z okresu historii: z nich składamy brzmienia między tekstami jednolitymi (Etap 9).
        if effective and effective >= HISTORY_START:
            metadata = eli.act(client, reference["id"])
            document = _eli_document(client, work, reference["id"], metadata, "zmiana", eli.PUBLISHED, target_dir, refresh)
        else:
            document = Document(
                id=f"{work}/{reference['id'].replace('/', '-')}",
                work=work,
                source="eli",
                origin=reference["id"],
                role="zmiana",
                note=f"tylko metadane: zmiana sprzed {HISTORY_START.isoformat()}",
            )
        document.effective_from = effective
        documents.append(document)
    return documents


def _eli_document(
    client: PoliteClient,
    work: str,
    act_eli: str,
    metadata: dict[str, Any],
    role: str,
    file_type: str,
    target_dir: Path,
    refresh: bool,
) -> Document:
    filename = eli.text_file(metadata, file_type)
    suffix = "-U" if file_type == eli.UNIFIED else ""
    document = Document(
        id=f"{work}/{act_eli.replace('/', '-')}{suffix}",
        work=work,
        source="eli",
        origin=act_eli,
        filename=filename,
        labels=[metadata["title"]],
        role=role,
        act_kind=(metadata.get("type") or "").lower() or None,
        act_number=metadata.get("displayAddress"),
        act_date=_iso_date(metadata.get("announcementDate")),
        effective_from=_iso_date(metadata.get("entryIntoForce")) if role == "akt_bazowy" else None,
    )
    if filename:
        local = target_dir / filename
        _download(client, eli.text_url(act_eli, file_type, filename), local, refresh)
        _describe_file(document, local)
    return document


def _period(mode: Any, file: bip.BipFile, info: acts.TitleInfo) -> tuple[date, date, str] | None:
    """Okres obowiązywania dokumentu semestralnego albo rocznego (z nazwy pliku, a gdy jej brak — z opisu na stronie:
    „… organizacji roku akademickiego 2022/2023”). `mode`: True / „semestr” — jak w nazwie, „rok” — cały rok
    akademicki (harmonogram semestru letniego potrzebny już jesienią), „rekrutacja” — okres naboru na ten rok."""
    if not mode:
        return None
    period = acts.period_from_name(file.filename) or acts.period_from_name(re.sub(r"\W+", "_", " ".join(file.labels)))
    if period is None:
        return None
    if mode == "rok":
        return acts.widen_to_year(period)
    if mode == "rekrutacja":
        return acts.recruitment_window(period, info.act_date)
    return period


def _rule_for(page: dict[str, Any], filename: str) -> dict[str, Any]:
    """Pierwsza reguła strony pasująca do nazwy pliku (bez klucza `match`); pusta, gdy strona nie ma reguł."""
    for rule in page.get("rules", []):
        if re.search(rule["match"], filename, re.IGNORECASE):
            return {key: value for key, value in rule.items() if key != "match"}
    return {}


def _work_for(page: dict[str, Any], filename: str) -> str | None:
    """Dzieło, do którego należy plik; None, gdy strona każe pomijać pliki spoza reguł."""
    if "work" in page:
        return page["work"]
    for rule in page["rules"]:
        if re.search(rule["match"], filename, re.IGNORECASE):
            return rule["work"]
    return None if page.get("skip_unmatched") else "nieprzypisane"


def _in_history(document: Document) -> bool:
    """Czy dokument mógł obowiązywać w okresie obsługiwanym przez system."""
    if document.label_valid_to and document.label_valid_to < HISTORY_START:
        return False
    return not (document.act_date and document.act_date.year < HISTORY_START.year)


def _download(client: PoliteClient, url: str, local: Path, refresh: bool) -> bool:
    """Pobiera plik; False, gdy serwer zamiast PDF zwrócił co innego (brakujący plik to obrazek GIF)."""
    if local.exists() and not refresh:
        return True
    content = client.get(url).content
    if local.suffix.lower() == ".pdf" and not content.startswith(b"%PDF"):
        return False
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(content)
    return True


def _describe_file(document: Document, local: Path) -> list[str]:
    """Zapisuje ścieżkę, sumę kontrolną i dane o tekście pliku; zwraca tekst stron PDF."""
    document.path = local.as_posix()
    document.sha256 = hashlib.sha256(local.read_bytes()).hexdigest()
    if local.suffix.lower() not in pdftext.TEXT_SUFFIXES:  # .txt: treść strony (`_content_document`)
        return []
    pages = pdftext.extract_pages(local)
    document.pages = len(pages)
    document.text_layer = pdftext.has_text_layer(pages)
    return pages


_TITLE_CHARS = 250
_LIST_LINE = re.compile(r"(?:[IVX]+\.|\d+[.)]|[a-z]\)|[-–•])\s")  # punkt treści, nie tytułu
_YEAR_END = re.compile(r"\b\d{4}/\d{2,4}\)?\.?$")  # „… w roku akademickim 2024/2025”


def _title_from(first_page: str) -> str:
    """Tytuł dokumentu z jego początku: linie do pierwszej kończącej się kropką albo rokiem akademickim
    („Porozumienie zawarte w dniu 30 października 2025 r. … w roku akademickim 2025/2026.”), bez pierwszego punktu
    treści („ZAPOMOGA” / „I. Czym jest zapomoga?”) i bez linii, która przekroczyłaby długość tytułu."""
    taken: list[str] = []
    for raw in first_page.splitlines():
        line = raw.strip()
        if not line:
            continue
        # „… 2024 r.” to nie koniec tytułu
        ends = re.search(r"(?<!\br)(?<!\bnr)\.$", line, re.IGNORECASE) or _YEAR_END.search(line)
        # Krótka linia kończąca tytuł („akademickim 2025/2026.”) wchodzi nawet ponad limit: bez niej tytuł urywa się
        # na „… w semestrze letnim w roku”, gdy strony porozumienia zajmują kilka linii.
        too_long = sum(len(part) for part in taken) + len(line) > _TITLE_CHARS and not (ends and len(line) <= 40)
        if taken and (_LIST_LINE.match(line) or too_long):
            break
        taken.append(line)
        if ends:
            break
    return re.sub(r"\s+", " ", " ".join(taken)).strip(" .")[:300]


def _fill_from_header(document: Document, first_page: str) -> None:
    """Gdy opis na BIP nie podaje aktu, odczytuje go z nagłówka pierwszej strony PDF."""
    header = re.sub(r"\s+", " ", first_page[:400]).strip()
    info = acts.parse_title([header])
    if not info.number:
        return
    document.act_kind = document.act_kind or info.kind
    document.act_number = info.number
    document.act_date = document.act_date or info.act_date
    document.amends = document.amends or info.amends
    document.organ = document.organ or info.organ
    # Plik zaczyna się od samego aktu (np. „Uchwała Nr 52/2019 … w sprawie przyjęcia Regulaminu”), więc to akt.
    if document.role in {"tekst", "inny"} and re.match(r"(uchwała|zarządzenie)\b", header, re.IGNORECASE):
        document.role = acts.role_for(info)


def _read_effective(document: Document, pages: list[str]) -> None:
    text = "\n".join(pages)
    document.mentions_consolidated = bool(re.search(r"tekst\w*\s+jednolit", text, re.IGNORECASE))
    effective = acts.parse_effective(text)
    document.effective_clauses = effective.clauses
    document.transitional = effective.transitional[:5]
    document.effective_exceptions = effective.exceptions
    document.effective_until = effective.until
    document.effective_from = effective.main_date or (document.act_date if effective.main_event else None)
    if effective.delay_days and document.effective_from:
        document.effective_from += timedelta(days=effective.delay_days)
        document.note = document.note or ("wejście w życie przybliżone: dwa tygodnie od daty aktu (dnia podania "
                                          "do wiadomości pracowników akt nie podaje)")
    if effective.applies_from:
        document.applies_from = effective.applies_from
        document.applies_basis = "klauzula „z mocą od” w akcie"


def _apply_work_rules(document: Document, work: dict[str, Any]) -> None:
    """Reguły z ustawy, które przesuwają termin stosowania (np. regulamin studiów od 1 października)."""
    rule = work.get("applies_from_rule")
    if rule != "rok_akademicki" or document.role not in {"akt_bazowy", "zmiana"}:
        return
    # Przepis czasowy („z mocą obowiązującą do…”) z założenia działa od razu, więc reguły nie stosujemy.
    if document.effective_from and not document.effective_until and not document.applies_from:
        document.applies_from = acts.start_of_academic_year(document.effective_from)
        document.applies_basis = work.get("applies_from_basis", rule)


def _iso_date(value: str | None) -> date | None:
    return date.fromisoformat(value[:10]) if value else None


if __name__ == "__main__":
    sys.exit(main())
