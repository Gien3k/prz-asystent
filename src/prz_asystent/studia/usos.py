"""Słownik programów USOS → kierunki KRK: id programu w USOS zaczyna się kodem wydziału i kierunku z KRK
(„EF-DI” — Informatyka: wydział E, kierunek F; „D”/„Z” — studia stacjonarne/niestacjonarne; „I”, „L”, „U”, „UI” —
stopień), czasem z przyrostkiem („BA-DI/20”, „FK/E-DL”). Stopień i formę bierzemy z opisu programu w USOS
(services/progs/programme), nie z liter identyfikatora. Metody publiczne (bez logowania i bez zakresów).

Wynik: data/raw/krk/usos-programy.json (magazyn studiów wczytuje go przy budowie).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from ..corpus.http import PoliteClient
from . import pobieranie

USOS = "https://usosapps.prz.edu.pl/services/progs"
OUTPUT = Path("data/raw/krk/usos-programy.json")
LEVELS = {"first_cycle": "pierwszego stopnia", "second_cycle": "drugiego stopnia",
          "long_cycle": "jednolite magisterskie"}
FIELDS = "id|name|faculty[id|name]|mode_of_studies|level_of_studies|level"


def krk_code(ident: str) -> str:
    """Kod kierunku KRK z id programu USOS: część przed „-” i „/” („FK/E-DL” → „FK”, „BA-DI/20” → „BA”)."""
    return re.split(r"[-/]", ident, maxsplit=1)[0]


def _pl(value) -> str | None:
    if isinstance(value, dict):
        return value.get("pl") or value.get("en")
    return value


def _form(text: str | None) -> str | None:
    text = (text or "").lower()
    if "niestacjonarn" in text or "part-time" in text or "zaoczn" in text:
        return "niestacjonarne"
    if "stacjonarn" in text or "full-time" in text:
        return "stacjonarne"
    return None


def _name_key(name: str | None) -> str:
    """Nazwa kierunku bez dopisków („Inżynieria i analiza danych, st. I-go stopnia (inż.)” → „inżynieria i analiza
    danych”)."""
    base = re.sub(r"\s*(?:,|\s[-–—]\s|\().*$", "", name or "")
    return " ".join(re.findall(r"\w+", base.lower()))


def describe(programme: dict, known: dict[str, str]) -> dict:
    """Wiersz słownika dla programu USOS; kierunek tylko wtedy, gdy program to studia I albo II stopnia (nie studia
    podyplomowe ani doktoranckie). Kod KRK z początku id, a gdy go nie ma w spisie (USOS ma czasem własny kod:
    „FS-DI” — Inżynieria i analiza danych, w KRK „FDP”) — po nazwie kierunku na tym samym wydziale."""
    ident = programme["id"]
    code = krk_code(ident)
    if code not in known:
        wanted = _name_key(_pl(programme.get("name")))
        code = next((other for other, name in known.items() if other[0] == ident[0] and _name_key(name) == wanted),
                    code)
    level = LEVELS.get(programme.get("level") or "")
    row = {"id": ident, "nazwa": _pl(programme.get("name")), "stopien": level,
           "forma": _form(_pl(programme.get("mode_of_studies"))) or _form(_pl(programme.get("name"))),
           "wydzial": _pl((programme.get("faculty") or {}).get("name")), "kierunek": None, "uwagi": None}
    if level is None:
        row["uwagi"] = f"poziom {programme.get('level') or 'nieznany'} — poza studiami I i II stopnia"
    elif code not in known:
        row["uwagi"] = f"kodu {code} nie ma w spisie KRK"
    else:
        row["kierunek"] = code
    return row


def build_mapping(output: Path = OUTPUT) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    spis = pobieranie.load_spis()
    _, aliases = pobieranie.config()
    known = {programme["W"] + programme["K"]: programme["kierunek"] for data in spis.values()
             for programme in data["wydzialy"] if programme["W"] not in aliases}
    client = PoliteClient(min_interval_s=0.5)
    ids: set[str] = set()
    try:
        for name in sorted(set(known.values())):
            start = 0
            while True:
                reply = client._client.get(f"{USOS}/search", params={"query": name, "lang": "pl", "num": "20",
                                                                     "start": str(start)}).json()
                ids |= {item["programme"]["id"] for item in reply.get("items", [])}
                if not reply.get("next_page"):
                    break
                start += 20
        rows = []
        for ident in sorted(ids):
            programme = client.get(f"{USOS}/programme?programme_id={ident}&fields={FIELDS}").json()
            rows.append(describe(programme, known))
    finally:
        client.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    mapped = [row for row in rows if row["kierunek"]]
    missing = sorted(set(known) - {row["kierunek"] for row in mapped})
    print(f"Programy USOS: {len(rows)}, przypisane do kierunków KRK: {len(mapped)}; kierunki KRK bez programu w USOS: "
          f"{', '.join(f'{code} ({known[code]})' for code in missing) or '—'}. Zapisano {output.as_posix()}")
    return 0


TERMS_URL = "https://usosapps.prz.edu.pl/services/terms/terms_index"
TERMS = Path("data/raw/usos/terminy.json")
TERM_FIELDS = "id|name|start_date|end_date|finish_date|order_key|is_active"


def download_terms(output: Path = TERMS) -> int:
    """Cykle dydaktyczne z publicznego USOS API (services/terms/terms_index): semestry zimowe („2026/27-Z”), letnie
    („2026/27-L”) i lata akademickie z datami początku, końca zajęć (`end_date`) i końca rozliczenia (`finish_date`)."""
    sys.stdout.reconfigure(encoding="utf-8")
    client = PoliteClient(min_interval_s=0.5)
    try:
        terms = client.get(f"{TERMS_URL}?active_only=false&fields={TERM_FIELDS}").json()
    finally:
        client.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(terms, ensure_ascii=False, indent=1), encoding="utf-8")
    semesters = [term for term in terms if re.search(r"-[ZL]$", term["id"])]
    print(f"Cykle dydaktyczne USOS: {len(terms)}, w tym semestrów {len(semesters)} (ostatni: "
          f"{semesters[-1]['id'] if semesters else '—'}). Zapisano {output.as_posix()}")
    return 0
