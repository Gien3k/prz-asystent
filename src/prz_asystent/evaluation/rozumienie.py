"""Zbiór rozumienia `eval/rozumienie.yaml` i ewaluacja rozumienia z Bielikiem (reports/plan-prawdziwe-ai.md, 9.1).

- `--sprawdz`: kontrola zbioru; `--zaburzenia`: dopisuje 50 przypadków „literowki” z generatora (stałe ziarno);
- bez opcji: każdy przypadek przez prawdziwy model (`dialog/rozumienie.py`), porównanie planu po ugruntowaniu
  z oczekiwanym (wzmianki połączone linkerem, zakres i czas rozwiązane względem ramy kontekstu), raport
  `reports/ewaluacja-rozumienia.md`; `--czesc K|S` — tylko część kontrolna albo strojeniowa.

Uruchom: `.venv\\Scripts\\python.exe -I -m prz_asystent.evaluation rozumienie [--czesc K]`.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from .zaburzenia import generate

DATASET = Path("eval/rozumienie.yaml")
REPORT = Path("reports/ewaluacja-rozumienia.md")
RUNS = Path("data/eval_runs")
DAY = date(2026, 11, 10)
GENERATED_MARK = "# ---------------------------------------------------------------- zaburzenia (generowane, nie edytować)"
# Przypadki dopisane po wygenerowaniu zaburzeń nie są ich źródłem (zbiór „literowki” się nie zmienia).
LATER_MARK = "# ---------------------------------------------------------------- poza generatorem zaburzeń (dopisane później)"
CATEGORIES = {"zgloszona": 15, "literowki": 50, "czas": 30, "zmiana": 30, "laczone": 40, "odwolania": 30, "akty": 25,
              "nieznane": 25, "dotychczasowe": 0}
OPERATIONS = ("plan", "egzaminy", "program", "przedmiot", "kto_prowadzi", "zajecia_osoby", "konsultacje", "formularz",
              "oplata", "kalkulator", "zagadnienia", "gdzie_temat", "specjalnosci", "przepisy")
ACTS = ("prosba", "powitanie", "podziekowanie", "korekta", "o_asystencie", "niejasne")
TASK_FIELDS = {"co", "przedmiot", "osoba", "numery", "to_samo", "aspekt", "temat", "czyje", "kto", "kierunek", "wydzial",
               "stopien", "forma", "rocznik", "rok", "semestr", "semestr_zmiana", "okres", "pytanie"}
CONTROL_SHARE = 0.30
GATE = 0.92
LEVELS = {"I": "pierwszego stopnia", "II": "drugiego stopnia", "jednolite": "jednolite magisterskie"}
PROGRAMME_OPS = {"plan", "egzaminy", "program", "zagadnienia", "specjalnosci"}
ENTITY_OPS = {"przedmiot", "kto_prowadzi", "oplata", "kalkulator"}
PERSON_OPS = {"zajecia_osoby", "konsultacje"}
MERGED = ENTITY_OPS | PERSON_OPS | {"formularz"}


@dataclass
class Case:
    id: str
    part: str  # K | S
    category: str
    context: str
    message: str
    expected: dict[str, Any]
    plan: list[dict[str, Any]] = field(default_factory=list)
    source: str | None = None


@dataclass
class Dataset:
    profiles: dict[str, dict[str, Any]]
    contexts: dict[str, dict[str, Any]]
    cases: list[Case]

    def part(self, name: str) -> list[Case]:
        return [case for case in self.cases if case.part == name]


def load(path: Path = DATASET) -> Dataset:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    cases = [Case(item["id"], item["czesc"], item["kategoria"], item["kontekst"], str(item["wiadomosc"]),
                  item.get("oczekiwane") or {}, item.get("plan") or [], item.get("zrodlo"))
             for item in data["przypadki"]]
    return Dataset(data.get("profile") or {}, data.get("konteksty") or {}, cases)


def problems(dataset: Dataset) -> list[str]:
    """Kontrola zbioru: identyfikatory, konteksty, pola zadań, wzmianki obecne w wiadomości, minimalne liczności
    kategorii i udział części kontrolnej."""
    found = [f"powtórzone id {ident}" for ident, count in Counter(case.id for case in dataset.cases).items()
             if count > 1]
    for name, context in dataset.contexts.items():
        if context.get("profil") and context["profil"] not in dataset.profiles:
            found.append(f"kontekst {name}: nieznany profil {context['profil']}")
    for case in dataset.cases:
        where = f"{case.id}:"
        if case.part not in ("K", "S"):
            found.append(f"{where} część {case.part}")
        if case.category not in CATEGORIES:
            found.append(f"{where} kategoria {case.category}")
        if case.context not in dataset.contexts:
            found.append(f"{where} nieznany kontekst {case.context}")
        act = case.expected.get("akt")
        if act not in ACTS:
            found.append(f"{where} akt {act}")
        tasks = case.expected.get("zadania") or []
        if (act == "prosba") != bool(tasks):
            found.append(f"{where} prośba bez zadań albo zadania przy akcie {act}")
        for task in tasks:
            if task.get("co") not in OPERATIONS:
                found.append(f"{where} operacja {task.get('co')}")
            if extra := set(task) - TASK_FIELDS:
                found.append(f"{where} nieznane pola {sorted(extra)}")
            for name in ("przedmiot", "osoba", "kierunek", "temat", "kto"):
                value = task.get(name)
                if isinstance(value, str) and value.lower() not in case.message.lower():
                    found.append(f"{where} wzmianki „{value}” ({name}) nie ma w wiadomości")
    counts = Counter(case.category for case in dataset.cases)
    for category, minimum in CATEGORIES.items():
        if counts.get(category, 0) < minimum:
            found.append(f"kategoria {category}: {counts.get(category, 0)} przypadków, wymagane {minimum}")
    if len(dataset.cases) < 300:
        found.append(f"przypadków {len(dataset.cases)}, wymagane co najmniej 300")
    control = len(dataset.part("K")) / max(1, len(dataset.cases))
    if control < CONTROL_SHARE:
        found.append(f"część kontrolna {control:.0%}, wymagane co najmniej {CONTROL_SHARE:.0%}")
    return found


def _flow(case: dict[str, Any]) -> str:
    text = yaml.safe_dump(case, allow_unicode=True, default_flow_style=True, sort_keys=False, width=100000).strip()
    return "- " + text


def write_perturbations(path: Path = DATASET, count: int = 50) -> int:
    text = path.read_text(encoding="utf-8")
    base = text.split(GENERATED_MARK, 1)[0].rstrip() + "\n"
    data = yaml.safe_load(base.split(LATER_MARK, 1)[0])
    made = generate([item for item in data["przypadki"]], count)
    lines = [GENERATED_MARK] + [_flow(item) for item in made]
    path.write_text(base + "\n".join(lines) + "\n", encoding="utf-8")
    return len(made)


def summary(dataset: Dataset) -> str:
    counts = Counter((case.category, case.part) for case in dataset.cases)
    rows = [f"{category}: {counts[(category, 'K')]} K + {counts[(category, 'S')]} S" for category in CATEGORIES]
    return (f"Przypadków: {len(dataset.cases)} (kontrolnych {len(dataset.part('K'))}, strojeniowych "
            f"{len(dataset.part('S'))}); " + "; ".join(rows))


# --- kontekst przypadku jako stan rozmowy

@dataclass
class Context:
    state: Any  # ConversationState
    profile: Any  # Profile | None
    mine: Any  # Studies | None
    profile_frame: Any  # Frame | None
    history: list[tuple[str, str]]


def make_profile(spec: dict[str, Any] | None) -> Any:
    from .audyt import make_profile as audit_profile

    return audit_profile(spec) if spec else None


def _course_entity(store: Any, frame: Any, name: str, position: int) -> Any:
    from ..dialog.state import Entity, course_key
    from ..programs.match import programs_for

    rows = programs_for(frame.to_studies(), store) or [row for row in store.rows if row.name == frame.programme]
    for row in rows:
        for course in row.courses:
            if course.name == name:
                return Entity("przedmiot", course_key(course.mk, course.name, row.cycle), position, (), name)
    raise ValueError(f"brak przedmiotu {name} w programie {frame.programme}")


def build_context(dataset: Dataset, name: str, store: Any) -> Context:
    """Stan rozmowy z opisu kontekstu (profil, podmiot, rama, ostatnia operacja, fokus, pokazane listy, dopytanie)."""
    from ..dialog.pamiec_rozmowy import _course_entities
    from ..dialog.ugruntowanie import profile_studies
    from ..dialog.state import Act, ConversationState, Entity, Frame, Pending, Subject, frame_of
    from ..answering.studies import program_card

    spec = dataset.contexts[name]
    profile = make_profile(dataset.profiles.get(spec.get("profil"))) if spec.get("profil") else None
    mine = profile_studies(profile, store) if profile is not None else None
    profile_frame = frame_of(mine, "profil") if mine is not None and mine.name else None
    subject = Subject("self") if profile_frame is not None else Subject("programme")
    frame = profile_frame or Frame()
    if spec.get("podmiot"):
        raw = spec["podmiot"]
        subject = Subject(raw["tryb"], raw.get("etykieta"), raw.get("rodzaj"))
    if spec.get("rama"):
        raw = spec["rama"]
        base = frame if subject.mode == "self" and "kierunek" not in raw else Frame()
        slots = {"programme": raw.get("kierunek"), "faculty": raw.get("wydzial"),
                 "level": LEVELS.get(raw.get("stopien"), raw.get("stopien")), "form": raw.get("forma"),
                 "cycle": raw.get("rocznik"), "semester": raw.get("semestr")}
        frame = base.with_slots("rozmowa", **{slot: value for slot, value in slots.items() if value is not None})
        if subject.mode == "self" and profile_frame is None:
            subject = Subject("programme")
    lists: dict[str, tuple] = {}
    shown = spec.get("pokazane") or {}
    if "plan" in shown:
        card = program_card("", store, frame.to_studies(mine if subject.mode == "self" else None),
                            semester=shown["plan"], semester_list=True)
        lists["przedmiot"] = _course_entities(card)
    if shown.get("przedmiot"):
        lists["przedmiot"] = tuple(_course_entity(store, frame, item, number)
                                   for number, item in enumerate(shown["przedmiot"], 1))
    if shown.get("osoba"):
        lists["osoba"] = tuple(Entity("osoba", item, number, (), item) for number, item in enumerate(shown["osoba"], 1))
    focus = {}
    for kind, value in (spec.get("fokus") or {}).items():
        focus[kind] = (_course_entity(store, frame, value, 1) if kind == "przedmiot"
                       else Entity("osoba", value, 1, (), value))
    last = None
    if spec.get("ostatnio"):
        raw = spec["ostatnio"]
        courses = tuple(_course_entity(store, frame, item, 1).key for item in raw.get("przedmioty") or [])
        last = Act(raw["co"], courses, tuple(raw.get("osoby") or []), raw.get("temat"))
    pending = None
    if spec.get("dopytanie"):
        raw = spec["dopytanie"]
        pending = Pending(Act(raw["co"]), tuple(raw.get("brakuje") or []))
    history = [(str(question), str(summary)) for question, summary in spec.get("poprzednio") or []]
    state = ConversationState(turn=max(1, len(history)) if history or last else 0, subject=subject, frame=frame,
                              lists=lists, focus=focus, last_act=last, last_frame_act=last, pending=pending)
    return Context(state, profile, mine, profile_frame, history)


# --- porównanie planów (ugruntowanie do porównania)

def _words(text: str) -> frozenset[str]:
    from ..dialog.linker import STOP, fold, prepare

    return frozenset(word[:5] for word in prepare(text, mention=True).wyrazy if word not in STOP)


def _linked(result: Any) -> Any:
    from ..dialog.linker import Brak

    if result is None:
        return None
    if isinstance(result, Brak):
        return "brak"
    hits = getattr(result, "trafienia", None) or getattr(result, "kandydaci", None) or []
    return frozenset(hit.baza if hit.rodzaj == "przedmiot" else hit.klucz for hit in hits)


def _coordinators(found: Any, store: Any) -> Any:
    """Koordynatorzy przedmiotów z trafienia linkera (konsultacje albo zajęcia osoby prowadzącej przedmiot X)."""
    from ..dialog.linker import Brak

    if found is None or isinstance(found, Brak):
        return "brak"
    hits = getattr(found, "trafienia", None) or getattr(found, "kandydaci", None) or []
    people = set()
    for hit in hits:
        card = store.card(hit.kurs.mk, hit.program.cycle, hit.kurs.card_format, fetch=False) if hit.kurs.mk else None
        if card is not None and card.coordinator:
            people.add(card.coordinator)
    return frozenset(people) or "brak"


def _base(store: Any, key: str) -> str:
    """Klucz przedmiotu z rozmowy → nazwa bazowa (ta sama encja wskazana odwołaniem i nazwą jest równa)."""
    from ..dialog.linker import prepare

    found = _find(store, key)
    return prepare(found[1].name).baza if found is not None else key


def _scope_for(task: dict[str, Any], ctx: Context, store: Any, linker: Any) -> Any:
    from ..dialog.linker import ZakresSzukania
    from ..programs.match import programs_for

    frame = ctx.state.frame
    level = LEVELS.get(task.get("stopien") or "", None)
    faculty = None
    if task.get("wydzial"):
        from ..dialog.rozumienie import faculty_short

        own = faculty_short(ctx.profile_frame.faculty) if ctx.profile_frame is not None else None
        found = linker.wydzialy(task["wydzial"], own=own)
        faculty = next(iter(_linked(found) or []), None) if found is not None and _linked(found) != "brak" else None
    if task.get("kierunek"):
        names = _linked(linker.kierunki(task["kierunek"]))
        if names and names != "brak":
            name = sorted(names)[0]
            rows = [row for row in store.rows if row.name == name and (not level or row.level == level)]
            return ZakresSzukania(programy=tuple(rows))
    if level or faculty or task.get("forma"):
        return ZakresSzukania(wydzial=faculty or _short_faculty(frame, store), stopien=level or frame.level,
                              forma=task.get("forma"))
    shown = tuple(found for entity in ctx.state.lists.get("przedmiot", ())
                  if (found := _find(store, entity.key)) is not None)
    rows = tuple(programs_for(frame.to_studies(ctx.mine if ctx.state.subject.mode == "self" else None), store)) \
        if not frame.empty else ()
    return ZakresSzukania(pokazane=shown, programy=rows)


def _find(store: Any, key: str) -> Any:
    from ..dialog.state import find_course

    return find_course(store, key)


def _short_faculty(frame: Any, store: Any) -> str | None:
    from ..answering.faculty import faculty_of
    from ..dialog.rozumienie import faculty_short

    return faculty_of("", frame.to_studies(), store) or faculty_short(frame.faculty)


def _scope_key(task: dict[str, Any], ctx: Context, store: Any, linker: Any) -> tuple | None:
    """(wydział, stopień, forma) z wiadomości różne od ramy — skrót wydziału i „mój” rozwiązane."""
    from ..dialog.rozumienie import faculty_short

    frame = ctx.state.frame
    faculty = None
    if task.get("wydzial"):
        own = faculty_short(ctx.profile_frame.faculty) if ctx.profile_frame is not None else None
        found = _linked(linker.wydzialy(task["wydzial"], own=own))
        faculty = sorted(found)[0] if found and found != "brak" else task["wydzial"]
    own_faculty = _short_faculty(frame, store) if not frame.empty else None
    if faculty == own_faculty:
        faculty = None
    level = LEVELS.get(task.get("stopien") or "")
    level = level if level and level != frame.level else None
    form = task.get("forma") if task.get("forma") and task.get("forma") != frame.form else None
    if not (faculty or level or form):
        return None
    if task.get("kierunek") and task["co"] in ENTITY_OPS:
        return None  # zakres to program wskazanego kierunku (w kluczu przedmiotów), nie wydział
    # Inny stopień albo forma bez wydziału: wydział z ramy (tabela 5.2) — „na moim wydziale” niczego nie dodaje.
    return (faculty or own_faculty, level, form)


def _reference(task: dict[str, Any], ctx: Context, kind: str, store: Any, earlier: Any = None) -> Any:
    state = ctx.state

    def name(key: str) -> str:
        return _base(store, key) if kind == "przedmiot" else key

    numbers = task.get("numery") or []
    if numbers:
        items = list(state.lists.get(kind, ())) or list(state.lists.get("przedmiot", ()))
        picked = []
        for number in numbers:
            index = len(items) + number if number < 0 else number - 1
            picked.append(name(items[index].key) if 0 <= index < len(items) else f"poza:{number}")
        return frozenset(picked)
    if task.get("to_samo"):
        if earlier is not None:
            return earlier  # „kto prowadzi X i kiedy ma konsultacje” — encja z poprzedniego zadania tej wiadomości
        entity = state.focus.get(kind)
        if entity is None and state.last_act is not None:
            keys = state.last_act.courses if kind == "przedmiot" else state.last_act.people
            if keys:
                return frozenset(name(key) for key in keys)
        return frozenset([name(entity.key)]) if entity is not None else "to_samo"
    return None


def _semester(task: dict[str, Any], ctx: Context) -> Any:
    frame = ctx.state.frame
    if task.get("semestr"):
        return task["semestr"]
    own = ctx.state.subject.mode == "self" and ctx.profile_frame is not None
    current = ctx.profile_frame.semester if own else None
    base = frame.semester or current
    if task.get("okres") == "teraz" and own:
        base = current
    if task.get("semestr_zmiana"):
        return (base or 0) + task["semestr_zmiana"] if base else "zmiana"
    if task.get("rok"):
        target = (base or 0) + 2 * task["rok"]
        return target if target >= 1 else "przed"
    return base


def _guarded(task: dict[str, Any], ctx: Context, texts: tuple[str, ...]) -> dict[str, Any]:
    """Sloty sprzeczne z ramą bez oparcia w wiadomości ani w `rozumiem` — odrzucone (jak w ugruntowaniu)."""
    from ..dialog.linker import evidence

    frame = ctx.state.frame
    task = dict(task)
    for name, slot, value in (("stopien", "level", LEVELS.get(task.get("stopien") or "")),
                              ("forma", "form", task.get("forma")),
                              ("rocznik", "cycle", (task.get("rocznik") or "")[:4] or None),
                              ("semestr", "semester", task.get("semestr")),
                              ("wydzial", "faculty", task.get("wydzial"))):
        if value is None:
            continue
        current = frame.get(slot)
        if slot == "cycle":
            current = (current or "")[:4] or None
        if value != current and not evidence(slot, value if slot != "cycle" else task["rocznik"], *texts):
            task[name] = None
    return task


def canonical(task: dict[str, Any], ctx: Context, store: Any, linker: Any, texts: tuple[str, ...] = (),
              earlier: dict[str, Any] | None = None) -> dict[str, Any]:
    """Zadanie po ugruntowaniu do porównania: encje z linkera albo z odwołania, zakres różny od ramy, czas."""
    from ..dialog.linker import mention_slots

    task = _guarded(task, ctx, texts)
    if task.get("kierunek"):
        # Stopień i forma zapisane przy nazwie kierunku („informatyki inżynierskiej”) — jak w ugruntowaniu.
        for name, value in mention_slots(task["kierunek"]).items():
            task.setdefault(name, None)
            task[name] = task[name] or value
    earlier = earlier or {}
    co = task["co"]
    frame = ctx.state.frame
    if task.get("czyje") == "moje" and ctx.profile_frame is not None:
        frame = ctx.profile_frame
    subject = ctx.state.subject
    out: dict[str, Any] = {"co": co}
    label = (task.get("kto") or "").lower()
    if task.get("czyje") == "inna_osoba" and not (subject.mode == "other_person" and (
            not label or (subject.label or "") in label or label in (subject.label or ""))):
        out["podmiot"] = "inna"
    elif task.get("czyje") == "moje" and subject.mode != "self":
        out["podmiot"] = "moje"
    scope = _scope_key(task, ctx, store, linker)
    if scope:
        out["zakres"] = scope
    if co in PROGRAMME_OPS or (co == "kalkulator" and not (task.get("przedmiot") or task.get("numery")
                                                             or task.get("to_samo"))):
        if task.get("kierunek"):
            names = _linked(linker.kierunki(task["kierunek"]))
            if names != frozenset([frame.programme]):
                out["kierunek"] = names
        if task.get("rocznik") and task["rocznik"][:4] != (frame.cycle or "")[:4]:
            out["rocznik"] = task["rocznik"][:4]
        if co in ("plan", "egzaminy") or co == "kalkulator":
            out["semestr"] = _semester(task, ctx)
    if co in ENTITY_OPS:
        reference = _reference(task, ctx, "przedmiot", store, earlier.get("przedmioty"))
        if reference is not None:
            out["przedmioty"] = reference
        elif task.get("przedmiot"):
            out["przedmioty"] = _linked(linker.przedmioty(task["przedmiot"], _scope_for(task, ctx, store, linker)))
        out["rok"] = (task.get("rok") or 0) if co in ("przedmiot", "kto_prowadzi") else 0
        if co == "przedmiot":
            # Bez aspektu i „ECTS, godziny” — ta sama odpowiedź z danych karty (semestr, ECTS, godziny, zaliczenie).
            out["aspekt"] = task.get("aspekt") if task.get("aspekt") not in (None, "ects") else "dane"
        if task.get("rocznik") and task["rocznik"][:4] != (frame.cycle or "")[:4]:
            out["rocznik"] = task["rocznik"][:4]
        if out.get("przedmioty") == "brak":
            out.pop("aspekt", None)  # nie znaleziono przedmiotu — część karty bez znaczenia
        if task.get("czyje") == "moje" and ctx.state.subject.mode != "self":
            out["podmiot"] = "moje"
    if co in PERSON_OPS:
        reference = _reference(task, ctx, "osoba", store, earlier.get("osoby"))
        if reference is not None:
            out["osoby"] = reference
        elif task.get("osoba"):
            out["osoby"] = _linked(linker.osoby(task["osoba"]))
        elif task.get("przedmiot"):
            out["osoby"] = _coordinators(linker.przedmioty(task["przedmiot"], _scope_for(task, ctx, store, linker)),
                                         store)
        elif earlier.get("osoby"):
            out["osoby"] = earlier["osoby"]  # „kto prowadzi X i kiedy ma konsultacje” — osoba z poprzedniego zadania
        out["rok"] = task.get("rok") or 0
        out["okres"] = task.get("okres") if co != "konsultacje" else None  # godziny konsultacji nie zależą od pory
        if task.get("kierunek"):
            out["gdzie"] = _linked(linker.kierunki(task["kierunek"]))
    if co == "formularz":
        out["sprawy"] = _linked(linker.sprawy(task["temat"])) if task.get("temat") else None
    if co == "gdzie_temat":
        out["temat"] = Topic(_words(task.get("temat") or ""))
    return out


class Topic(frozenset):
    """Temat treści kształcenia: równy, gdy każdy wyraz ma podobny wyraz po drugiej stronie („Rusta” — „rust”)."""

    def __eq__(self, other: object) -> bool:
        from ..dialog.linker import word_similarity

        if not isinstance(other, frozenset):
            return NotImplemented

        def near(a: str, words: frozenset) -> bool:
            return any(word_similarity(a, b) >= 0.8 or word_similarity(b, a) >= 0.8 for b in words)

        return all(near(a, other) for a in self) and all(near(b, self) for b in other)

    def __hash__(self) -> int:
        return 0

    def __repr__(self) -> str:
        return repr(sorted(self))


def _merge(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Zadania tej samej operacji i zakresu jako jedno (kilka przedmiotów albo osób naraz — „te dwa”, „i Strzałka”);
    egzaminy semestru obok planu tego semestru są już w odpowiedzi o plan."""
    merged: list[dict[str, Any]] = []
    for task in tasks:
        keys = {"przedmioty", "osoby", "sprawy"}
        same = next((other for other in merged if other["co"] == task["co"] and task["co"] in MERGED
                     and {k: v for k, v in other.items() if k not in keys} == {k: v for k, v in task.items()
                                                                               if k not in keys}), None)
        if same is not None:
            for key in keys:
                if isinstance(same.get(key), frozenset) and isinstance(task.get(key), frozenset):
                    same[key] = same[key] | task[key]
            continue
        merged.append(dict(task))
    plans = [task for task in merged if task["co"] == "plan"]
    calculators = [task for task in merged if task["co"] == "kalkulator"]
    # Kalkulator niezdania podaje też koszt powtarzania tych przedmiotów — osobna opłata niczego nie dodaje.
    return [task for task in merged if not (task["co"] == "egzaminy" and any(
        {k: v for k, v in plan.items() if k != "co"} == {k: v for k, v in task.items() if k != "co"}
        for plan in plans)) and not (task["co"] == "oplata" and any(
            isinstance(task.get("przedmioty"), frozenset) and isinstance(calc.get("przedmioty"), frozenset)
            and task["przedmioty"] <= calc["przedmioty"] for calc in calculators))]


def plan_of(found: dict[str, Any], ctx: Context, store: Any, linker: Any,
            texts: tuple[str, ...] = ()) -> tuple[str, list[dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    earlier: dict[str, Any] = {}
    for task in found.get("zadania") or []:
        made = canonical(task, ctx, store, linker, texts, earlier)
        for key in ("przedmioty", "osoby"):
            if isinstance(made.get(key), frozenset):
                earlier[key] = made[key]
        tasks.append(made)
    return found.get("akt"), sorted(_merge(tasks), key=lambda task: repr(sorted(task.items(), key=lambda kv: kv[0])))


def _show(plan: tuple[str, list[dict[str, Any]]]) -> str:
    act, tasks = plan
    def value(item: Any) -> Any:
        return sorted(item) if isinstance(item, frozenset) else item
    return act + (": " + "; ".join(", ".join(f"{key}={value(item)}" for key, item in task.items() if item not in
                                            (None, 0)) for task in tasks) if tasks else "")


# --- przebieg z modelem

def run(part: str | None = None, only: str | None = None) -> int:
    import re

    from ..config import Settings
    from ..dialog import przyklady
    from ..dialog.linker import Linker
    from ..dialog.rozumienie import context_block, zrozum
    from ..llm import LLMClient
    from ..studia.store import Studia

    sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings()
    llm = LLMClient(settings)
    store = Studia(settings.studia_db, fetch=None)
    linker = Linker(store)
    dataset = load()
    cases = [case for case in dataset.cases if (part is None or case.part == part)
             and (only is None or re.search(only, case.id))]
    rows = []
    contexts: dict[str, Context] = {}
    started = time.perf_counter()
    for case in cases:
        ctx = contexts.get(case.context) or contexts.setdefault(case.context, build_context(dataset, case.context,
                                                                                            store))
        block = context_block(ctx.state, ctx.profile_frame, DAY, ctx.history, case.message)
        examples = przyklady.render(przyklady.choose(case.message, ctx.state))
        began = time.perf_counter()
        found = zrozum(llm, block, examples)
        seconds = time.perf_counter() - began
        expected = plan_of(case.expected, ctx, store, linker, (case.message,))
        actual = plan_of(found.model_dump() if found is not None else {"akt": "blad"}, ctx, store, linker,
                         (case.message, found.rozumiem if found is not None else ""))
        ok = expected == actual
        rows.append({"id": case.id, "czesc": case.part, "kategoria": case.category, "wiadomosc": case.message,
                     "zgodny": ok, "oczekiwany": _show(expected), "model": _show(actual), "sekundy": round(seconds, 2),
                     "rozumiem": found.rozumiem if found else None,
                     "surowe": found.model_dump(exclude_defaults=True) if found else None})
        print(f"{'OK ' if ok else 'ZLE'} {case.id} {case.message[:60]}" + ("" if ok else f"\n     oczekiwany: "
              f"{_show(expected)}\n     model:      {_show(actual)}"), flush=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    suffix = f"-{part}" if part else ""
    (RUNS / f"rozumienie{suffix}-{date.today().isoformat()}.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, default=str) for row in rows) + "\n", encoding="utf-8")
    report(rows, llm, time.perf_counter() - started, settings.llm_price_usd_per_mtok)
    control = [row for row in rows if row["czesc"] == "K"]
    share = sum(row["zgodny"] for row in control) / len(control) if control else None
    print(f"Zgodnych: {sum(row['zgodny'] for row in rows)}/{len(rows)}"
          + (f"; część kontrolna {share:.1%} (bramka {GATE:.0%})" if share is not None else ""))
    return 0 if share is None or share >= GATE else 1


TASK_ORDER = ('co', 'przedmiot', 'osoba', 'numery', 'to_samo', 'aspekt', 'temat', 'czyje', 'kto', 'kierunek', 'wydzial', 'stopien', 'forma', 'rocznik', 'rok', 'semestr', 'semestr_zmiana', 'okres', 'pytanie')


def build_bank(run: Path | None = None) -> int:
    """Bank przykładów (`dialog/przyklady.jsonl`) z części strojeniowej (bez literówek): oczekiwane zrozumienie,
    `rozumiem` z przebiegu modelu, gdy był zgodny (inaczej — wiadomość), skrócony kontekst i rodzaj kontekstu."""
    from ..config import Settings
    from ..dialog import przyklady
    from ..dialog.rozumienie import context_block
    from ..studia.store import Studia

    store = Studia(Settings().studia_db, fetch=None)
    dataset = load()
    said: dict[str, str] = {}
    if run is not None and run.exists():
        for line in run.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("zgodny") and row.get("rozumiem"):
                said[row["id"]] = row["rozumiem"]
    rows = []
    contexts: dict[str, Context] = {}
    for case in dataset.part("S"):
        if case.category == "literowki":
            continue
        ctx = contexts.get(case.context) or contexts.setdefault(case.context, build_context(dataset, case.context,
                                                                                            store))
        block = context_block(ctx.state, ctx.profile_frame, DAY, ctx.history, case.message)
        understood = said.get(case.id) or case.message
        tasks = []
        for task in case.expected.get("zadania") or []:
            ordered = {name: task[name] for name in TASK_ORDER if name in task}
            if ordered["co"] == "przepisy" and "pytanie" not in ordered:
                ordered["pytanie"] = understood if understood.endswith("?") else case.message
            tasks.append(ordered)
        output = {"rozumiem": understood, "akt": case.expected["akt"], "zadania": tasks}
        rows.append({"id": case.id, "klasa": przyklady.context_class(ctx.state),
                     "kontekst": przyklady.short_context(block), "wiadomosc": case.message,
                     "wynik": przyklady.entry_json(output)})
    przyklady.BANK_PATH.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
                                   encoding="utf-8")
    przyklady.bank.cache_clear()
    print(f"Bank przykładów: {len(rows)} → {przyklady.BANK_PATH}")
    return 0


GROUNDED_ALWAYS = ("co", "numery", "to_samo", "aspekt", "okres", "rok", "semestr_zmiana", "czyje")


def _grounded_template(found: dict[str, Any], values: dict[str, list[Any]], message: str) -> dict[str, Any]:
    """Szablon szkieletu: tylko pola oparte na wiadomości (typy wzmianek, zwroty czasu i odwołania, sloty z dowodem
    w wiadomości) — wartości przepisane przez model z kontekstu nie trafiają do pamięci."""
    from ..dialog.linker import evidence, fold
    from ..dialog.pamiec import template

    shaped = template(found, values)
    slots = {"stopien": "level", "forma": "form", "rocznik": "cycle", "semestr": "semester", "wydzial": "faculty"}
    tasks = []
    for task in shaped["zadania"]:
        kept = {}
        for key, value in task.items():
            placeholder = isinstance(value, str) and value.startswith("{") and value.endswith("}")
            if key in GROUNDED_ALWAYS or placeholder:
                kept[key] = value
            elif key == "pytanie" and task.get("co") == "przepisy" and len(shaped["zadania"]) > 1 and                     not any(char.isdigit() for char in str(value)):
                kept[key] = value  # prośba łączona: część o przepisy (bez niej droga prawna dostaje całą wiadomość)
            elif key in slots:
                checked = LEVELS.get(value, value) if key == "stopien" else value
                if evidence(slots[key], checked, message):
                    kept[key] = value
            elif key in ("kto", "temat", "przedmiot", "osoba", "kierunek") and isinstance(value, str) \
                    and fold(value) in fold(message):
                kept[key] = value
        if kept.get("czyje") in ("bez_zmian",):
            kept.pop("czyje")
        tasks.append(kept)
    return {"rozumiem": "", "akt": shaped["akt"], "zadania": tasks}


def build_skeletons(runs: list[Path]) -> int:
    """Pamięć szkieletów (`dialog/szkielety.jsonl`) z przebiegów modelu: przypadki zgodne z oczekiwanym planem; szablon
    sprawdzony — po wypełnieniu wzmiankami tej samej wiadomości daje ten sam plan. Sprzeczne wpisy (ten sam szkielet
    i kontekst, inny plan) wypadają."""
    from ..config import Settings
    from ..dialog import pamiec
    from ..dialog.linker import Linker
    from ..dialog.przyklady import context_class
    from ..studia.store import Studia

    store = Studia(Settings().studia_db, fetch=None)
    linker = Linker(store)
    dataset = load()
    by_id = {case.id: case for case in dataset.cases}
    contexts: dict[str, Context] = {}
    entries: dict[tuple[str, str], dict[str, Any]] = {}
    conflicts: set[tuple[str, str]] = set()
    for run in runs:
        for line in run.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            case = by_id.get(row["id"])
            if case is None or not row.get("zgodny") or not row.get("surowe"):
                continue
            ctx = contexts.get(case.context) or contexts.setdefault(case.context, build_context(
                dataset, case.context, store))
            text, values = pamiec.shape(case.message, ctx.state, linker)
            found = {"zadania": [], **row["surowe"]}
            shaped = _grounded_template(found, values, case.message)
            filled = pamiec.fill(pamiec.Szkielet("", text, shaped), values, case.message)
            if filled is None:
                continue
            if plan_of(filled.model_dump(), ctx, store, linker, (case.message,)) != \
                    plan_of(case.expected, ctx, store, linker, (case.message,)):
                continue
            kind = pamiec.ANY if shaped["akt"] != "prosba" else context_class(ctx.state)
            key = (kind, text)
            if key in entries and entries[key]["zrozumienie"] != shaped:
                conflicts.add(key)
                continue
            entries[key] = {"klasa": kind, "szkielet": text, "zrozumienie": shaped, "zrodlo": case.id}
    kept = [entry for key, entry in entries.items() if key not in conflicts]
    pamiec.PATH.write_text("\n".join(json.dumps(entry, ensure_ascii=False) for entry in kept) + "\n",
                           encoding="utf-8")
    pamiec.load.cache_clear()
    print(f"Pamięć szkieletów: {len(kept)} wpisów (sprzecznych pominiętych: {len(conflicts)}) → {pamiec.PATH}")
    return 0


def from_log(paths: list[Path]) -> int:
    """Propozycje nowych wpisów z dziennika produkcji (nietrafione wiadomości z wynikiem modelu) do ręcznego
    przyjęcia: szkielety, które powtórzyły się co najmniej dwa razy z tym samym szablonem."""
    from collections import defaultdict

    from ..dialog import pamiec

    seen: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                seen[(entry["klasa"], entry["szkielet"])].append(entry)
    known = pamiec.load().index
    proposals = []
    for key, items in seen.items():
        shapes = {json.dumps(item["zrozumienie"], sort_keys=True, ensure_ascii=False) for item in items}
        if key not in known and len(items) >= 2 and len(shapes) == 1:
            proposals.append({"klasa": key[0], "szkielet": key[1], "zrozumienie": items[0]["zrozumienie"],
                              "zrodlo": f"dziennik ({len(items)}×)", "przyklad": items[0]["wiadomosc"]})
    target = pamiec.LOGS / "szkielety-propozycje.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in proposals), encoding="utf-8")
    print(f"Propozycji wpisów: {len(proposals)} → {target} (przejrzyj i dopisz wybrane do {pamiec.PATH})")
    return 0


def rescore(path: Path) -> int:
    """Porównanie od nowa na zapisanych odpowiedziach modelu (bez wywołań) — po zmianie ugruntowania albo zbioru."""
    from ..config import Settings
    from ..dialog.linker import Linker
    from ..studia.store import Studia

    sys.stdout.reconfigure(encoding="utf-8")
    store = Studia(Settings().studia_db, fetch=None)
    linker = Linker(store)
    dataset = load()
    by_id = {case.id: case for case in dataset.cases}
    rows: list[dict[str, Any]] = []
    contexts: dict[str, Context] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        case = by_id.get(row["id"])
        if case is None:
            continue
        ctx = contexts.get(case.context) or contexts.setdefault(case.context, build_context(dataset, case.context,
                                                                                            store))
        raw = row.get("surowe")
        model = {"rozumiem": "", "akt": "blad"} if raw is None else {"zadania": [], **raw}
        expected = plan_of(case.expected, ctx, store, linker, (case.message,))
        actual = plan_of(model, ctx, store, linker, (case.message, model.get("rozumiem") or ""))
        row.update(zgodny=expected == actual, oczekiwany=_show(expected), model=_show(actual), czesc=case.part,
                   kategoria=case.category, wiadomosc=case.message)
        rows.append(row)
    report(rows)
    print(f"Zgodnych: {sum(row['zgodny'] for row in rows)}/{len(rows)}")
    return 0


def report(rows: list[dict[str, Any]], llm: Any = None, seconds: float = 0.0, price: float = 0.4) -> None:
    by = Counter((row["kategoria"], row["czesc"]) for row in rows)
    good = Counter((row["kategoria"], row["czesc"]) for row in rows if row["zgodny"])
    parts = {name: [row for row in rows if row["czesc"] == name] for name in ("K", "S")}
    lines = ["# Ewaluacja rozumienia (Bielik)", "",
             f"Data: {date.today().isoformat()}. Zbiór `{DATASET}` (reports/plan-prawdziwe-ai.md, 9.1); porównanie "
             "planu po ugruntowaniu (wzmianki połączone linkerem, zakres i czas względem ramy kontekstu). Raport: "
             "`python -I -m prz_asystent.evaluation rozumienie`.", ""]
    for name, title in (("K", "kontrolna (bramka 92%)"), ("S", "strojeniowa")):
        items = parts[name]
        if items:
            lines.append(f"- część {title}: **{sum(row['zgodny'] for row in items)} z {len(items)}** "
                         f"({100 * sum(row['zgodny'] for row in items) / len(items):.1f}%);")
    times = sorted(row["sekundy"] for row in rows)
    if times:
        lines.append(f"- czas wywołania: mediana {times[len(times) // 2]:.2f} s, p90 "
                     f"{times[min(len(times) - 1, int(0.9 * len(times)))]:.2f} s;")
    if llm is not None:
        usage = llm.usage
        lines.append(f"- wywołania modelu: {usage.calls} (z pamięci podręcznej {usage.cached_calls}), tokeny "
                     f"{usage.prompt_tokens} / {usage.completion_tokens}, koszt ok. {usage.cost_usd(price):.3f} USD "
                     f"({seconds:.0f} s).")
    lines += ["", "| Kategoria | Kontrolna | Strojeniowa |", "|---|---|---|"]
    for category in CATEGORIES:
        cells = [f"{good[(category, name)]}/{by[(category, name)]}" if by[(category, name)] else "—"
                 for name in ("K", "S")]
        lines.append(f"| {category} | {cells[0]} | {cells[1]} |")
    lines += ["", "## Czasy i udział tur bez modelu (audyt End-to-End z Bielikiem)", ""] + _audit_timing()
    wrong = [row for row in rows if not row["zgodny"]]
    if wrong:
        lines += ["", "## Niezgodne", "", "| Id | Wiadomość | Oczekiwany | Model |", "|---|---|---|---|"]
        lines += [f"| {row['id']} | {row['wiadomosc'][:70]} | {row['oczekiwany'][:120]} | {row['model'][:120]} |"
                  for row in wrong]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _audit_timing() -> list[str]:
    """Pomiar Etapu G z ostatniego przebiegu audytu E2E (prawdziwe czasy, bez pamięci podręcznej modelu)."""
    from .audyt import RUNS_DIR, timing_lines

    runs = sorted(path for path in RUNS_DIR.glob("audyt-*.jsonl") if "przebieg" not in path.name)
    if not runs:
        return ["Brak przebiegu audytu E2E (`python -I -m prz_asystent.evaluation audyt`)."]
    turns = [turn for line in runs[-1].read_text(encoding="utf-8").splitlines() if line.strip()
             for turn in json.loads(line)["tury"]]
    return [f"Przebieg `{runs[-1].as_posix()}`.", ""] + timing_lines(turns)


def main(perturb: bool = False, check_only: bool = False, part: str | None = None, only: str | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if perturb:
        print(f"Dopisano przypadków z zaburzeniami: {write_perturbations()} → {DATASET}")
    dataset = load()
    found = problems(dataset)
    for problem in found:
        print(f"PROBLEM: {problem}")
    print(summary(dataset))
    if found:
        return 1
    if perturb or check_only:
        return 0
    return run(part, only)
