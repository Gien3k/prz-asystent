"""Ugruntowanie (reports/plan-prawdziwe-ai.md, część 5): zadanie z rozumienia → `ZadanieU`.

Kod łączy wzmianki z encjami magazynu (linker, odpornie na literówki), rozwiązuje zakres (tabela 5.2) i czas
(tabela 5.3). Encja z rozmowy wchodzi tylko przez odwołanie wskazane przez model — `numery` albo `to_samo` (zasada
A3); wzmianka, której nie da się połączyć, daje „nie znaleziono” z najbliższymi trafieniami. Wartość slotu od modelu
sprzeczna z ramą i nieobecna w wiadomości ani w `rozumiem` jest odrzucana.

Różnice między operacjami (jaki argument, czy zmienia ramę) są w rejestrze (`operacje.REJESTR`), nie w gałęziach na
nazwach operacji (zasada A7).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

from ..answering.studies import current_semester
from ..programs.match import Studies, programs_for, studies as resolve_studies
from . import czas, jezyk
from .linker import Linker, Pewne, ZakresSzukania, aspekt, evidence, ilosci, zakotwiczona
from .operacje import Operacja, operacja
from .plan import ZadanieU, Zalozenie
from .rozumienie import Zadanie, faculty_short
from .state import ConversationState, Entity, Frame, Subject, find_course, frame_of

LEVELS = {"I": "pierwszego stopnia", "II": "drugiego stopnia", "jednolite": "jednolite magisterskie"}


@dataclass
class Kontekst:
    """Co ugruntowanie wie o turze poza stanem: magazyn, linker, konto osoby pytającej, dzień, wiadomość."""

    store: Any
    linker: Linker
    dzien: date
    mine: Studies | None = None  # studia z profilu rozwiązane w magazynie
    wiadomosc: str = ""
    rozumiem: str = ""
    pierwsza_tura: bool = False
    # Encje pokazane przez wcześniejsze zadania tej samej wiadomości (rodzaj → encje): zadanie bez argumentu w prośbie
    # łączonej („kto prowadzi X i kiedy ma konsultacje”) dotyczy encji z poprzedniego zadania.
    earlier: dict[str, list[Entity]] = field(default_factory=dict)
    rocznik: str | None = None  # rocznik wybrany w aplikacji (najniższe pierwszeństwo po wiadomości)
    zadan: int = 1  # zadań w wiadomości: sloty z jej brzmienia uzupełniają tylko jedyne zadanie

    @property
    def profile_frame(self) -> Frame | None:
        return frame_of(self.mine, "profil") if self.mine is not None and self.mine.name else None


def profile_studies(profile: Any, store: Any, cohort: str | None = None) -> Studies | None:
    """Studia osoby pytającej z profilu USOS rozwiązane w magazynie (nazwa z KRK, kod, wydział)."""
    if profile is None or not getattr(profile, "wlaczony", False):
        return None
    return resolve_studies("", store, profile.studies(), cohort or profile.cycle)


def _limit(store: Any, frame: Frame) -> int | None:
    rows = programs_for(frame.to_studies(), store) if not frame.empty else []
    row = next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None
    return (row.plan_semesters or row.semesters) if row is not None else None


def _kept_for(frame: Frame, slot: str, rows: list[Any]) -> bool:
    """Czy slot ramy pasuje do nowego kierunku (ten sam stopień, forma, a semestr mieści się w planie)."""
    if slot == "level":
        return any(row.level == frame.level for row in rows)
    if slot == "form":
        return any(row.form == frame.form for row in rows)
    return any((row.plan_semesters or row.semesters or 0) >= frame.semester for row in rows)


def _new_programme(frame: Frame, slots: dict[str, Any], store: Any, origin: str) -> Frame:
    rows = store.find(slots["programme"]) if hasattr(store, "find") else []
    keep = {slot: frame.get(slot) for slot in ("level", "form", "semester")
            if frame.get(slot) and slot not in slots and _kept_for(frame, slot, rows)}
    if frame.cycle and frame.origin.get("cycle") != "wyliczony" and "cycle" not in slots:
        keep["cycle"] = frame.cycle
    new = Frame().with_slots({slot: frame.origin.get(slot, "rozmowa") for slot in keep}, **keep).carried()
    return new.with_slots(origin, programme=slots["programme"])


def _without_derived_cycle(frame: Frame, origin: str) -> Frame:
    return frame.with_slots(origin, cycle=None) if frame.origin.get("cycle") == "wyliczony" else frame


def _changed(new: Frame, slots: dict[str, Any], slot: str, origin: str) -> Frame:
    """Jeden zmieniony slot i to, co od niego zależy: stopień albo wydział czyszczą specjalność (chyba że podana)
    i kod, a rocznik wyliczony liczy się od nowa; wydział bez kodu czyści kod."""
    new = new.with_slots(origin, **{slot: slots[slot]})
    if slot in ("level", "faculty"):
        new = _without_derived_cycle(new.with_slots(origin, speciality=slots.get("speciality"), code=None), origin)
    if slot == "faculty" and "code" not in slots:
        new = new.with_slots(origin, code=None)
    return new


def merge(frame: Frame, slots: dict[str, Any], store: Any, origin: str = "pytanie") -> Frame:
    """Zmiana ramy o sloty z wiadomości: nowy kierunek zachowuje stopień, formę i semestr, gdy je ma; zmiana stopnia
    albo wydziału czyści specjalność i kod; rocznik wyliczony liczy się od nowa."""
    new = frame.carried()
    if slots.get("programme") and slots["programme"] != frame.programme:
        new = _new_programme(frame, slots, store, origin)
    for slot in ("faculty", "level", "form", "cycle", "speciality", "code"):
        if slots.get(slot) and slots[slot] != new.get(slot):
            new = _changed(new, slots, slot, origin)
    if slots.get("semester") and slots["semester"] != new.semester:
        new = new.with_slots(slots.get("semester_origin", origin), semester=slots["semester"])
        new = _without_derived_cycle(new, origin)
    if new.semester and new.programme and not slots.get("semester"):
        limit = _limit(store, new)
        if limit and new.semester > limit:
            new = new.with_slots(origin, semester=None)
    return new


def own_frame(frame: Frame, kx: "Kontekst") -> Frame:
    """Rama własnych studiów przy powrocie do nich; semestr podany w rozmowie zostaje, jeśli mieści się w planie."""
    base = kx.profile_frame
    if frame.semester and frame.origin.get("semester") in ("pytanie", "wybor", "rozmowa"):
        limit = _limit(kx.store, base)
        if limit is None or frame.semester <= limit:
            base = base.with_slots("rozmowa", semester=frame.semester)
    return base


# --- podmiot i rama (tabela 5.2)

def _subject_frame(t: Zadanie, work: ConversationState, kx: Kontekst, op: Operacja) -> tuple[Subject, Frame]:
    subject, frame = work.subject, work.frame
    own = kx.profile_frame
    if op.rodzaj == "prawo":
        return subject, frame  # przepisy nie zmieniają rozmowy (dygresja prawna w rozmowie o współlokatorze)
    if t.czyje == "moje" and own is not None and (subject.mode != "self" or (
            frame.programme, frame.level, frame.form, frame.cycle) != (own.programme, own.level, own.form, own.cycle)):
        subject, frame = Subject("self"), own_frame(frame, kx)
    elif t.czyje == "inna_osoba":
        lemma, gender = jezyk.person(t.kto)
        same = subject.mode == "other_person" and (lemma is None or lemma == subject.label)
        if not same:
            subject, frame = Subject("other_person", lemma or "ta osoba", gender), Frame()
    if t.kierunek and op.rodzaj != "osoba":
        found = kx.linker.kierunki(t.kierunek)
        if isinstance(found, Pewne):
            name = found.nazwy[0]
            if name != frame.programme:
                mine = kx.mine
                if subject.mode == "self" and mine is not None and name == mine.name and own is not None:
                    frame = own
                else:
                    # Z własnych studiów na inny kierunek: tylko sloty z wiadomości (stopnia, formy ani rocznika
                    # z profilu nie przenosimy); kierunek zmieniony w rozmowie o kierunku albo o kimś — delta.
                    base = _other_programme_base(own) if subject.mode == "self" else frame
                    if subject.mode == "self":
                        subject = Subject("programme")
                    frame = merge(base, {"programme": name}, kx.store)
    return subject, frame


def _other_programme_base(own: Frame | None) -> Frame:
    """Rama innego kierunku pytanego z własnych studiów: tylko rocznik osoby pytającej (pochodzenie „profil” —
    najniższe pierwszeństwo, jak dotąd); stopień i forma tylko z wiadomości (bez nich — dopytanie o wariant)."""
    return Frame().with_slots("profil", cycle=own.cycle) if own is not None and own.cycle else Frame()


def _slot_value(name: str, value: Any, frame: Frame, kx: Kontekst) -> Any:
    """Wartość slotu od modelu, gdy ma oparcie w wiadomości albo w `rozumiem`; zgodna z ramą zawsze przechodzi."""
    if value is None or value == frame.get(name):
        return value
    return value if evidence(name, value, kx.wiadomosc, kx.rozumiem) else None


def _cycle(value: str | None) -> str | None:
    if not value or not value[:4].isdigit():
        return None
    return czas.nazwa_roku(int(value[:4]))


def _faculty(t: Zadanie, kx: Kontekst) -> str | None:
    if not t.wydzial:
        return None
    own = faculty_short(kx.profile_frame.faculty) if kx.profile_frame is not None else None
    found = kx.linker.wydzialy(t.wydzial, own=own)
    return found.trafienia[0].klucz if isinstance(found, Pewne) else None


def _frame_slots(t: Zadanie, frame: Frame, kx: Kontekst) -> dict[str, Any]:
    slots = {"level": _slot_value("level", LEVELS.get(t.stopien or ""), frame, kx),
             "form": _slot_value("form", t.forma, frame, kx),
             "cycle": _slot_value("cycle", _cycle(t.rocznik), frame, kx),
             "faculty": _faculty(t, kx),
             "semester": _slot_value("semester", t.semestr, frame, kx)}
    if not slots["cycle"] and kx.rocznik and kx.rocznik != frame.cycle and t.kierunek:
        slots["cycle"] = kx.rocznik  # rocznik z aplikacji dla kierunku z wiadomości
    return {slot: value for slot, value in slots.items() if value}


# --- czas (tabela 5.3)

def _default_semester(subject: Subject) -> Zalozenie:
    who = "ta osoba" if not subject.label or subject.label == "ta osoba" else (
        f"{'Twoja' if subject.gender == 'f' else 'Twój'} {subject.label}")
    return Zalozenie("semestr", "1", f"Nie wiem, na którym semestrze jest {who}, więc pokazuję 1. semestr. Inny "
                                     "wybierzesz przełącznikiem nad tabelą.")


def _semester(t: Zadanie, subject: Subject, frame: Frame, kx: Kontekst) -> tuple[Frame, str | None, list[Zalozenie]]:
    """Semestr planu i egzaminów: z wiadomości, przesunięty (`semestr_zmiana`, `rok`), bieżący („teraz”), z rozmowy;
    u innej osoby bez semestru — 1. semestr przyjęty domyślnie (z przełącznikiem nad tabelą)."""
    mine = kx.profile_frame
    own = subject.mode == "self" and mine is not None and (frame.programme, frame.level) == (mine.programme, mine.level)
    current = None
    if own:
        current = kx.profile_frame.semester or current_semester(frame.to_studies(kx.mine), kx.store, kx.dzien)[0]
    shifted = bool(t.semestr_zmiana or t.rok)
    if t.semestr and frame.semester == t.semestr:
        # „ja jestem na 2 semestrze” przy liście 2. semestru: ten sam semestr, ale podany przez osobę.
        stated = evidence("semester", t.semestr, kx.wiadomosc)
        return (frame.with_slots("pytanie", semester=t.semestr) if stated else frame), None, []
    if t.okres == "teraz" and own and current and not shifted:
        return frame.with_slots("profil", semester=current), None, []
    if shifted:
        base = current if (t.okres == "teraz" and own) else (frame.semester or current)
        moved = czas.semestr_przesuniety(base, t.rok or 0, t.semestr_zmiana or 0, _limit(kx.store, frame), own)
        if moved.wartosc is None:
            return frame, moved.powod, []
        return frame.with_slots("pytanie", semester=moved.wartosc), None, []
    if not frame.semester and subject.mode == "other_person" and frame.programme:
        return frame.with_slots("domyslny", semester=1), None, [_default_semester(subject)]
    return frame, None, []


# --- encje

def _pairs_shown(work: ConversationState, store: Any) -> tuple[tuple[Any, Any], ...]:
    return tuple(found for entity in work.lists.get("przedmiot", ()) if (found := find_course(store, entity.key))
                 is not None)


def _scope(t: Zadanie, frame: Frame, subject: Subject, kx: Kontekst, work: ConversationState,
           level: str | None, form: str | None, faculty: str | None) -> ZakresSzukania:
    """Zakres szukania przedmiotu: inny stopień, forma albo „mój wydział” — wydział (z wiadomości, z ramy) i stopień
    bez programu; inaczej pokazane w rozmowie i program ramy; zawsze na końcu cały magazyn (poza zakresem)."""
    if (level and level != frame.level) or (form and form != frame.form) or faculty:
        own = faculty_short(frame.faculty) or (faculty_short(kx.profile_frame.faculty) if kx.profile_frame else None)
        if frame.programme and not frame.faculty:
            from ..answering.faculty import faculty_of

            own = faculty_of("", frame.to_studies(), kx.store) or own
        return ZakresSzukania(wydzial=faculty or own, stopien=level or frame.level, forma=form)
    studies = frame.to_studies(kx.mine if subject.mode == "self" else None)
    rows = tuple(programs_for(studies, kx.store) or (programs_for(replace(studies, cycle=None), kx.store)
                                                      if studies.cycle else [])) if not frame.empty else ()
    return ZakresSzukania(pokazane=_pairs_shown(work, kx.store), programy=rows, blok=frame.speciality)


def _positions(items: tuple[Entity, ...], numbers: list[int]) -> list[Entity]:
    picked = []
    for number in numbers:
        index = len(items) + number if number < 0 else number - 1
        if 0 <= index < len(items):
            picked.append(items[index])
    return picked


def _coordinators(entities: list[Entity], store: Any) -> list[Entity]:
    """Osoby z odwołania do listy przedmiotów („kiedy ten pierwszy ma konsultacje?” po planie): koordynator karty."""
    people = []
    for entity in entities:
        found = find_course(store, entity.key)
        if found is None or not found[1].mk:
            continue
        card = store.card(found[1].mk, found[0].cycle, found[1].card_format, fetch=False)
        if card is not None and card.coordinator:
            people.append(Entity("osoba", card.coordinator, entity.position, (), card.coordinator))
    return people


def _reference(t: Zadanie, op: Operacja, work: ConversationState, store: Any) -> tuple[list[Entity], bool]:
    """(encje z odwołania, czy odwołanie było) — tylko gdy model je wskazał (`numery`, `to_samo`)."""
    kind = op.argument
    if kind not in ("przedmiot", "osoba"):
        return [], False
    if t.numery:
        items = work.lists.get(kind, ())
        if kind == "osoba" and not items:
            return _coordinators(_positions(work.lists.get("przedmiot", ()), t.numery), store), True
        return _positions(items, t.numery), True
    if t.to_samo:
        entity = work.focus.get(kind)
        if entity is not None:
            return [entity], True
        last = work.last_act
        keys = (last.courses if kind == "przedmiot" else last.people) if last is not None else ()
        if keys:
            return [Entity(kind, key, 0, ()) for key in keys], True
        if kind == "osoba" and work.focus.get("przedmiot") is not None:
            return _coordinators([work.focus["przedmiot"]], store), True
        return [], True
    return [], False


def _frame_task(t: Zadanie, op: Operacja, z: ZadanieU, slots: dict[str, Any], kx: Kontekst) -> None:
    """Rama zadania: sloty z wiadomości dla operacji o programie (dla przedmiotu — tylko kierunek i rocznik), semestr
    i czas (tabela 5.3), miejsce szukania osoby (kierunek i stopień)."""
    if op.rodzaj in ("program", "narzedzie") or (op.rodzaj == "encja" and (t.kierunek or slots.get("cycle"))):
        program_slots = slots if op.rodzaj != "encja" else {key: value for key, value in slots.items()
                                                            if key in ("cycle",) or t.kierunek}
        z.rama = merge(z.rama, program_slots, kx.store)
    if op.semestr:
        z.rama, z.brak_czasu, assumed = _semester(t, z.podmiot, z.rama, kx)
        z.zalozenia += assumed
    if op.rodzaj == "sprawa":
        z.wydzial = slots.get("faculty")
    if op.rodzaj == "osoba":
        _place(t, z, slots, kx)


def _place(t: Zadanie, z: ZadanieU, slots: dict[str, Any], kx: Kontekst) -> None:
    """Zajęcia osoby: kierunek zawężający (wzmianka), własny kierunek („u mnie na kierunku” — `czyje: moje`) albo
    wszystkie poza kierunkiem rozmowy („na innych kierunkach”)."""
    own = kx.profile_frame
    if t.kierunek and kx.linker.inne_kierunki(t.kierunek):
        z.poza = z.rama.programme or (own.programme if own is not None else None)
        return
    found = kx.linker.kierunki(t.kierunek) if t.kierunek else None
    if isinstance(found, Pewne):
        z.gdzie = found.nazwy[0]
        z.gdzie_stopien = slots.get("level") or (own.level if own is not None and own.programme == z.gdzie else None)
    elif t.czyje == "moje" and own is not None:
        z.gdzie, z.gdzie_stopien = own.programme, own.level


def _entities(t: Zadanie, op: Operacja, z: ZadanieU, work: ConversationState, kx: Kontekst,
              slots: dict[str, Any]) -> tuple[list[Entity], bool]:
    """(encje, czy było odwołanie): odwołanie wskazane przez model, osoba przez przedmiot (koordynator karty) albo
    encja wcześniejszego zadania tej samej wiadomości."""
    entities, referred = _reference(t, op, work, kx.store)
    if not entities and op.argument == "osoba" and not t.osoba and t.przedmiot:
        # Osoba wskazana przez przedmiot („kiedy ma konsultacje prowadzący drzewa decyzyjne”): koordynator karty.
        found = kx.linker.przedmioty(t.przedmiot, _task_scope(t, z, work, kx, slots))
        if isinstance(found, Pewne):
            entities = _coordinators([Entity("przedmiot", hit.klucz, 0, ()) for hit in found.trafienia[:1]], kx.store)
        referred = True
    if not entities and not referred and op.argument in kx.earlier and not (t.przedmiot or t.osoba):
        entities = list(kx.earlier[op.argument])
    return entities, referred


def _task_scope(t: Zadanie, z: ZadanieU, work: ConversationState, kx: Kontekst,
                slots: dict[str, Any]) -> ZakresSzukania:
    return _scope(t, z.rama, z.podmiot, kx, work, slots.get("level"), slots.get("form"), slots.get("faculty"))


def _link(t: Zadanie, op: Operacja, z: ZadanieU, work: ConversationState, kx: Kontekst,
          slots: dict[str, Any]) -> None:
    """Argument bez odwołania: wzmianka połączona linkerem (przedmiot w zakresie, osoba, sprawa) albo brak."""
    if op.argument == "przedmiot":
        scope = _task_scope(t, z, work, kx, slots)
        # Bez wzmianki od modelu — nazwa potoczna ze słownika w wiadomości („jak zaliczyć numerki na infie?”).
        mention = t.przedmiot or (kx.linker.przedmiot_ze_slownika(kx.wiadomosc, scope) if op.argument_wymagany
                                  else None) or (kx.linker.przedmiot_w_wiadomosci(kx.wiadomosc, scope)
                                                 if op.argument_wymagany else None)
        if mention and op.godziny:
            z.godziny, ects, mention = ilosci(mention)
            if z.godziny is None and kx.zadan == 1:
                z.godziny = ilosci(kx.wiadomosc)[0]  # „30 godzin wykładów z matematyki”, wzmianka „matematyki”
                mention = ilosci(mention, zajecia=True)[2] if z.godziny else mention
            z.aspekt = "ects" if ects and not z.aspekt else z.aspekt
        if mention:
            z.wzmianka, z.zakres = mention, scope
            z.przedmioty = kx.linker.przedmioty(mention, scope)
        elif op.argument_wymagany:
            z.brakuje = "przedmiot"
    elif op.argument == "osoba":
        if t.osoba:
            z.wzmianka, z.osoby = t.osoba, kx.linker.osoby(t.osoba)
        else:
            z.brakuje = "osoba"
    elif op.argument == "sprawa":
        if t.temat:
            z.wzmianka, z.sprawy = t.temat, kx.linker.sprawy(t.temat)
        elif t.to_samo and work.last_act is not None and work.last_act.topic:
            z.sprawy = kx.linker.sprawy(work.last_act.topic)


def _anchored(t: Zadanie, kx: Kontekst) -> Zadanie:
    """Wzmianki przedmiotu i kierunku bez oparcia w wiadomości wracają do jej brzmienia (`Linker.kotwica`): model
    rozwija skróty po swojemu („EiT” → „Elektrotechnika i informatyka”), a linker zna skróty ze słownika."""
    changes = {name: anchor for name in ("przedmiot", "kierunek")
               if (value := getattr(t, name)) and (anchor := kx.linker.kotwica(name, value, kx.wiadomosc)) != value}
    if t.wydzial and kx.wiadomosc and not zakotwiczona(t.wydzial, kx.wiadomosc):
        # „mój” przy „kolega z ZIP na WMT”: wydział zapisany w wiadomości ma pierwszeństwo.
        named = kx.linker.sloty_wiadomosci(kx.wiadomosc).get("wydzial")
        if named:
            changes["wydzial"] = named
    return t.model_copy(update=changes) if changes else t


TERM_PERIODS = {"teraz": "teraz", "zimowy": "zimowy", "letni": "letni", "wszystkie": "caly"}


def _carried_term(t: Zadanie, work: ConversationState) -> str | None:
    """„a które z nich są u mnie na kierunku?” po „a w tym semestrze?”: ta sama operacja o tym samym (`to_samo`) bez
    nowego okresu i bez przesunięcia w czasie — okres z poprzedniej tury."""
    last = work.last_act
    if not t.to_samo or t.rok or last is None or last.intent != t.co or not last.term:
        return None
    return TERM_PERIODS.get(last.term)


def _legal_question(t: Zadanie, work: ConversationState, kx: Kontekst) -> str:
    """Pytanie dla drogi prawnej w rozmowie: odpowiedź na dopytanie o to samo pytanie (rocznik, kierunek) uzupełnia
    pytanie z dopytania jej brzmieniem; inaczej pytanie od modelu w pełnym brzmieniu."""
    pending = work.pending
    if pending is not None and pending.act.intent == "przepisy" and pending.question and (
            not t.pytanie or zakotwiczona(t.pytanie, pending.question)):
        return f"{pending.question} {kx.wiadomosc}"
    return t.pytanie or kx.rozumiem or kx.wiadomosc


def _completed(t: Zadanie, kx: Kontekst) -> Zadanie:
    """Jedyne zadanie wiadomości: sloty zapisane w niej wprost, których model nie podał (`Linker.sloty_wiadomosci`);
    semestr — tylko bez przesunięcia w czasie i bez „teraz”."""
    if kx.zadan != 1 or not kx.wiadomosc:
        return t
    found = kx.linker.sloty_wiadomosci(kx.wiadomosc)
    if t.semestr_zmiana or t.rok or t.okres:
        found.pop("semestr", None)
    changes = {name: value for name, value in found.items() if getattr(t, name) is None}
    if t.czyje == "bez_zmian" and kx.linker.wlasne_studia(kx.wiadomosc):
        changes["czyje"] = "moje"  # „a u mnie kto to prowadzi?” — mocny zwrot o własnych studiach
    return t.model_copy(update=changes) if changes else t


def ugruntuj(t: Zadanie, work: ConversationState, kx: Kontekst) -> ZadanieU:
    """Jedno zadanie: podmiot i rama, zakres, czas, encje (linker albo odwołanie), założenia."""
    t = _completed(_anchored(t, kx), kx) if operacja(t.co).rodzaj != "prawo" else t
    op = operacja(t.co)
    subject, frame = _subject_frame(t, work, kx, op)
    slots = _frame_slots(t, frame, kx)
    # Aspekt karty z pola `pytanie` (albo z jedynego zadania wiadomości), gdy model go nie wpisał.
    found_aspect = t.aspekt or (aspekt(t.pytanie, kx.wiadomosc if kx.zadan == 1 else None)
                                if op.argument == "przedmiot" else None)
    z = ZadanieU(t.co, frame, subject, aspekt=found_aspect, temat=t.temat, okres=t.okres or _carried_term(t, work),
                 rok=t.rok or 0, pierwsza_tura=kx.pierwsza_tura, wlasne=subject.mode == "self")
    if op.rodzaj == "prawo":
        # Pierwsza tura z jednym zadaniem: pytanie w brzmieniu osoby; prośba łączona — tylko część o przepisy (inaczej
        # droga prawna odpowiada też na pozostałe zadania, np. „skąd pobrać formularz…”, wbrew kartom).
        z.pytanie = kx.wiadomosc if kx.pierwsza_tura and kx.zadan == 1 else _legal_question(t, work, kx)
        z.ja = t.czyje == "moje"
        z.rocznik = slots.get("cycle") or kx.linker.sloty_wiadomosci(kx.wiadomosc).get("rocznik")
        return z
    _frame_task(t, op, z, slots, kx)
    entities, referred = _entities(t, op, z, work, kx, slots)
    z.odwolanie = entities
    z.pozycje = bool(t.numery) and bool(entities)
    if not entities or op.argument == "sprawa":
        _link(t, op, z, work, kx, slots)
    if referred and not entities and op.argument_wymagany and not z.wzmianka:
        z.brakuje = op.argument  # „go”, „ten pierwszy” bez listy ani encji w rozmowie: dopytanie, bez zgadywania
    return z


def after_task(work: ConversationState, z: ZadanieU, result: Any, store: Any = None) -> ConversationState:
    """Stan roboczy po zadaniu (dla kolejnego zadania tej samej wiadomości: „kto prowadzi X i kiedy ma
    konsultacje”): encje pokazane w wyniku w centrum uwagi."""
    from .pamiec_rozmowy import remember_result

    if operacja(z.co).rodzaj == "prawo":
        return remember_result(work, z, result, store)  # dygresja prawna nie zmienia ramy rozmowy
    return remember_result(replace(work, subject=z.podmiot, frame=z.rama), z, result, store)


def shown_entities(work: ConversationState, result: Any) -> dict[str, list[Entity]]:
    """Encje, które pokazał wynik zadania (przedmiot i osoba w centrum uwagi po nim) — dla kolejnego zadania tej
    samej wiadomości."""
    found: dict[str, list[Entity]] = {}
    cards = result.karty
    if cards.subjects is not None and cards.subjects.cards and "przedmiot" in work.focus:
        found["przedmiot"] = [work.focus["przedmiot"]]
    if (cards.subjects is not None or cards.teachers is not None) and "osoba" in work.focus:
        found["osoba"] = [work.focus["osoba"]]
    return found


def is_mentioned(z: ZadanieU) -> bool:
    """Zadanie z wzmianką albo odwołaniem (do reguły „pierwsza tura bez wzmianki i bez wyniku → droga prawna”)."""
    return bool(z.wzmianka or z.odwolanie or z.rama.origin.get("programme") == "pytanie")


__all__ = ["Kontekst", "after_task", "is_mentioned", "merge", "ugruntuj"]
