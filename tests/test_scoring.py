"""Pytania o próg w sprawach z punktacją albo listą rankingową (answering.scoring) i ogólniki zamiast warunków."""
from prz_asystent.answering import scoring
from prz_asystent.answering.checks import check, partial_conditions
from prz_asystent.answering.prompt import Draft, Evidence, Source, answer_messages
from prz_asystent.retrieval.search import Hit

from test_answering import TODAY, entry

SWIADCZENIA = "regulamin-swiadczen"
THRESHOLD = "2. Za wyróżniające wyniki w nauce uważa się wysoką średnią ocen, równą co najmniej 4,001 lub wyższą."
POINTS = ("1. Wniosek o przyznanie stypendium rektora, o którym mowa w § 31 ust. 1, jest oceniany metodą punktową, przy "
          "czym maksymalna do uzyskania liczba punktów wynosi odpowiednio, za:\n"
          "1) wyróżniające wyniki w nauce – 100 punktów, z uwzględnieniem ust. 2;\n"
          "2) przedstawione przez studenta i uznane przez rektora (komisję stypendialną) osiągnięcia naukowe – "
          "maksymalnie 100 punktów;\n"
          "3) przedstawione przez studenta i uznane przez rektora (komisję stypendialną) osiągnięcia artystyczne – "
          "maksymalnie 100 punktów;\n"
          "4) przedstawione przez studenta i uznane przez rektora (komisję stypendialną) osiągnięcia sportowe – "
          "maksymalnie 100 punktów.")
RANKING = ("4. Stypendium rektora, o którym mowa w ust. 1, może otrzymać student, który zajmie odpowiednie miejsce na "
           "liście rankingowej oraz spełni odpowiednio następujące warunki:\n"
           "1) zaliczy co najmniej pierwszy rok studiów pierwszego lub drugiego stopnia;\n"
           "2) studiuje na pierwszym roku studiów drugiego stopnia i spełnił kryteria na ostatnim roku studiów;\n"
           "3) na wyższych latach studiów wypełni wszystkie warunki wymagane do zaliczenia roku studiów;\n"
           "4) zostanie zarejestrowany na kolejny rok studiów.")
QUESTION = "Jaką średnią muszę mieć, aby uzyskać stypendium rektora?"


def rector_sources(work: str = SWIADCZENIA) -> list[Source]:
    def source(number: int, unit: str, text: str, score: float, owner: str = SWIADCZENIA) -> Source:
        label = unit.replace("/ust", " ust. ").replace("§", "§ ")
        return Source(number, Hit(entry(number, unit, text, work=owner, label=label), score, "wyszukiwanie"),
                      "Regulamin świadczeń")
    return [source(1, "§33/ust2", THRESHOLD, 9.0), source(2, "§36/ust1", POINTS, 6.0, work),
            source(3, "§31/ust4", RANKING, 5.0, work)]


def test_threshold_question_in_points_procedure_gets_hint_from_provisions():
    listed = rector_sources()
    found = scoring.detect(QUESTION, listed)
    assert found.points == [2] and found.ranking == [3]
    assert [c.name for c in found.categories] == ["wyróżniające wyniki w nauce", "osiągnięcia naukowe",
                                                  "osiągnięcia artystyczne", "osiągnięcia sportowe"]
    hint = scoring.hint(found)
    assert "rozstrzyga miejsce na liście rankingowej [3]" in hint and "doliczają się do wyniku [2]" in hint
    system, user = answer_messages(QUESTION, TODAY, None, listed)
    assert hint in user["content"] and "ocenę punktową" not in system["content"]  # nic w poleceniu systemowym
    # Pytanie, które nie dotyczy progu: bez podpowiedzi.
    assert "ocenę punktową" not in answer_messages("Ile wynosi stypendium rektora?", TODAY, None, listed)[1]["content"]


def test_answer_with_bare_threshold_is_sent_back_for_points_and_ranking():
    listed = rector_sources()
    found = scoring.detect(QUESTION, listed, cited=[1])
    bare = "Musisz mieć średnią co najmniej 4,001 [1]."
    assert scoring.missing(found, bare, QUESTION, THRESHOLD) == [
        "o przyznaniu rozstrzyga miejsce na liście rankingowej [3]",
        "kryterium „wyróżniające wyniki w nauce” daje najwyżej 100 pkt [2]",
        "do wyniku doliczają się też punkty za: osiągnięcia naukowe, osiągnięcia artystyczne, osiągnięcia sportowe [2]"]
    full = ("Musisz mieć średnią co najmniej 4,001 [1], ale sam próg nie wystarczy: średnia daje najwyżej 100 punktów, "
            "doliczają się punkty za osiągnięcia naukowe, artystyczne i sportowe [2], a decyduje miejsce na liście "
            "rankingowej [3].")
    assert scoring.missing(found, full, QUESTION, THRESHOLD) == []
    # Pytanie bez konkretnego kryterium („ile punktów trzeba zdobyć”): nie zgadujemy, którego dotyczy — zostaje lista.
    assert found.criterion("Ile punktów trzeba zdobyć?") is None
    assert scoring.missing(found, bare, "Ile punktów trzeba zdobyć?", THRESHOLD) == [
        "o przyznaniu rozstrzyga miejsce na liście rankingowej [3]"]

    draft = Draft(przepisy=[Evidence(nr=1, cytat="co najmniej 4,001")], podstawa="pelna", odpowiedz=bare)
    problems = check(draft, listed, QUESTION).to_repair
    assert any("najwyżej 100 pkt" in problem and "osiągnięcia sportowe" in problem for problem in problems)
    assert not any("zostanie zarejestrowany" in problem for problem in problems)  # bez punktów dla lat studiów


def test_points_detection_ignores_ects_provision_references_and_other_documents():
    ects = Source(1, Hit(entry(42, "§42/ust8", "8. Po ukończeniu ostatniego semestru studiów liczba uzyskanych "
                                                "punktów ECTS nie może być mniejsza niż określona w programie, o którym "
                                                "mowa w ust. 1 pkt 3."), 9.0, "wyszukiwanie"), "Regulamin studiów")
    assert scoring.detect("Ile punktów ECTS trzeba zdobyć, żeby zaliczyć semestr?", [ects]) is None
    # Punktacja stypendium rektora w innym dokumencie niż najlepszy wynik (pytanie o dyplom z wyróżnieniem).
    honours = Source(1, Hit(entry(54, "§54/ust3", "3. Absolwent może otrzymać dyplom z wyróżnieniem, gdy jego "
                                                  "średnia wynosi co najmniej 4,600."), 9.0, "wyszukiwanie"), "Regulamin")
    question = "Jaką średnią trzeba mieć na dyplom z wyróżnieniem i stypendium rektora?"
    assert scoring.detect(question, [honours, *rector_sources()[1:]]) is None


def test_vague_reference_to_other_requirements_is_sent_back_with_named_conditions():
    listed = rector_sources()
    vague = ("Musisz mieć średnią co najmniej 4,001 [1]. Musisz również zająć odpowiednie miejsce na liście rankingowej "
             "i spełnić inne wymagania określone w przepisach (§ 31 ust. 4).")
    draft = Draft(przepisy=[Evidence(nr=1, cytat="co najmniej 4,001")], podstawa="pelna", odpowiedz=vague)
    problems = check(draft, listed, "Ile wynosi stypendium rektora?").to_repair
    (problem,) = [p for p in problems if p.startswith("ogólnik")]
    # „Spełni odpowiednio”: istota warunku (pierwszy punkt), bez wyliczania punktów dla kolejnych lat studiów;
    # o liście rankingowej odpowiedź już mówi.
    assert "„inne wymagania" in problem and "zaliczy co najmniej pierwszy rok" in problem
    assert "zostanie zarejestrowany" not in problem and "liście rankingowej" not in problem
    # Warunki wymienione albo zaprzeczenie: bez prośby.
    for fine in ("Musisz też zaliczyć co najmniej pierwszy rok studiów i zająć miejsce na liście rankingowej [3]. "
                 "Przepisy nie stawiają innych warunków.",
                 "Musisz też spełnić inne warunki, takie jak zaliczenie co najmniej pierwszego roku studiów [3]."):
        draft = Draft(przepisy=[Evidence(nr=1, cytat="co najmniej 4,001")], podstawa="pelna", odpowiedz=fine)
        assert not any(p.startswith("ogólnik") for p in check(draft, listed, "Ile wynosi stypendium rektora?").to_repair)


def test_vague_reference_to_joint_conditions_names_the_omitted_ones():
    honours = ("3. Absolwent może otrzymać dyplom z wyróżnieniem, pod warunkiem, że spełnił niżej wymienione warunki:\n"
               "1) uzyskał średnią ocen z przebiegu studiów nie niższą niż 4,600;\n"
               "2) złożył pracę dyplomową w regulaminowym terminie;\n"
               "3) postępował zgodnie z treścią ślubowania.")
    source = Source(1, Hit(entry(54, "§54/ust3", honours, label="§ 54 ust. 3"), 5.0, "wyszukiwanie"), "Regulamin")
    draft = Draft(przepisy=[Evidence(nr=1, cytat="nie niższą niż 4,600")], podstawa="pelna",
                  odpowiedz="Dyplom z wyróżnieniem wymaga spełnienia warunków określonych w § 54 ust. 3 [1].")
    (problem,) = check(draft, [source], "Jakie są zasady dyplomu?").to_repair
    assert problem.startswith("ogólnik") and "4,600" in problem and "ślubowania" in problem
    # Odpowiedź podaje część warunków: prosi o resztę kontrola warunków łącznych, bez drugiej prośby o to samo.
    draft = Draft(przepisy=[Evidence(nr=1, cytat="nie niższą niż 4,600")], podstawa="pelna",
                  odpowiedz="Potrzebna jest średnia nie niższa niż 4,600 i pozostałe warunki z § 54 ust. 3 [1].")
    (problem,) = check(draft, [source], "Jakie są zasady dyplomu?").to_repair
    assert "stawia kilka warunków" in problem and "ślubowania" in problem and "regulaminowym terminie" in problem


def test_partial_conditions_skip_provisions_met_depending_on_the_year():
    assert partial_conditions(RANKING, "Trzeba zaliczyć co najmniej pierwszy rok studiów pierwszego stopnia.") is None
