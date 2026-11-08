from dataclasses import replace

from prz_asystent.structure.lines import Line
from prz_asystent.structure.parser import chunks, parse
from prz_asystent.versions.amend import State, amend

REGULAMIN = """
§ 15.
1. Stypendium przyznaje komisja.
2. Wniosek składa się w USOS.
§ 16.
1. Świadczenia wypłaca się co miesiąc.
2. Stara treść ustępu drugiego.
3. Ustęp do uchylenia.
§ 17.
1. Stypendium rektora otrzymuje student, który:
1) uzyskał wysoką średnią;
2) ma osiągnięcia naukowe.
"""

ACT = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) w § 15 ust. 2 otrzymuje brzmienie:
„2. Wniosek składa się w systemie USOSweb.”;
2) w § 15 po ust. 2 dodaje się ust. 2a w brzmieniu:
„2a. Komisja rozpatruje wniosek w ciągu 14 dni.”;
3) w § 16:
a) ust. 2 otrzymuje brzmienie: „2. Nowa treść ustępu drugiego.”,
b) uchyla się ust. 3;
4) w § 17 w ust. 1 po pkt 2 kropkę zastępuje się średnikiem i dodaje się pkt 3 w brzmieniu:
„3) jest laureatem olimpiady.”;
5) w § 16 ust. 1 wyrazy „co miesiąc” zastępuje się wyrazami „do 10. dnia miesiąca”;
6) w § 17 ust. 1 tiret drugie otrzymuje brzmienie: „– coś”.
§ 2
Zarządzenie wchodzi w życie z dniem podpisania.
"""


def state_of(text: str) -> State:
    found = chunks(parse([Line(row.strip(), 1) for row in text.strip().splitlines()]))
    return State({chunk.id: chunk for chunk in found}, {chunk.id: "t.j." for chunk in found})


def test_amendment_operations_are_applied_to_paragraphs():
    result = amend(state_of(REGULAMIN), ACT, "zmiana", {})
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert texts["§15/ust2"] == "2. Wniosek składa się w systemie USOSweb."
    assert texts["§15/ust2a"].startswith("2a. Komisja rozpatruje")
    assert texts["§16/ust2"] == "2. Nowa treść ustępu drugiego." and texts["§16/ust3"] == "3. (uchylony)"
    assert texts["§16/ust1"] == "1. Świadczenia wypłaca się do 10. dnia miesiąca."
    assert texts["§17/ust1"].endswith("2) ma osiągnięcia naukowe;\n3) jest laureatem olimpiady.")
    assert result.state.documents["§15/ust2"] == "zmiana" and result.state.documents["§15/ust1"] == "t.j."
    assert list(result.state.chunks).index("§15/ust2a") == list(result.state.chunks).index("§15/ust2") + 1
    assert result.applied == 6 and len(result.problems) == 1 and "tiret" in result.problems[0]


def test_whole_paragraph_and_attachment_replacement():
    act = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) § 15 otrzymuje brzmienie:
„§ 15
1. Stypendium przyznaje rektor.”;
2) uchyla się § 16;
3) zmianie ulega załącznik nr 2 do Regulaminu i otrzymuje brzmienie określone w załączniku nr 1 do niniejszego
zarządzenia.
§ 2
"""
    attachment = state_of("§ 1.\nWzór wniosku.").chunks["§1"]
    result = amend(state_of(REGULAMIN), act, "zmiana", {"zal1": [attachment.__class__(**{**vars(attachment),
                                                                                     "id": "zal1/§1"})]})
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert texts["§15/ust1"] == "1. Stypendium przyznaje rektor." and "§15/ust2" not in texts
    assert texts["§16"] == "(uchylony)" and "§16/ust1" not in texts
    assert texts["zal2/§1"] == "Wzór wniosku." and result.problems == []


def test_unterminated_quotes_unquoted_text_and_common_paragraph():
    act = """§ 1
W Regulaminie, w § 16 wprowadza się następujące zmiany:
1) ust. 1 otrzymuje brzmienie:
„1. Świadczenia wypłaca się do 10. dnia miesiąca w SZPiT "Połoniny";
2) ust. 2 otrzymuje brzmienie:
2. Treść bez cudzysłowu.
§ 2
Zarządzenie wchodzi w życie z dniem podpisania.
"""
    result = amend(state_of(REGULAMIN), act, "zmiana", {})
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert texts["§16/ust1"] == '1. Świadczenia wypłaca się do 10. dnia miesiąca w SZPiT "Połoniny";'
    assert texts["§16/ust2"] == "2. Treść bez cudzysłowu."
    assert result.problems == [] and texts["§15/ust1"] == "1. Stypendium przyznaje komisja."


def test_scope_of_unapplied_changes():
    act = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) w § 15 ust. 2 otrzymuje brzmienie: „2. Nowe.”;
2) załącznik nr 8 do Regulaminu otrzymuje brzmienie określone w załączniku nr 1 do niniejszego zarządzenia;
3) w § 17 ust. 1 tiret drugie otrzymuje brzmienie: „– coś”.
§ 2
"""
    result = amend(state_of(REGULAMIN), act, "zmiana", {})

    assert result.applied == 1 and result.scopes == ["zal8/", "§17"]


def test_temporary_provision_is_reverted_unless_changed_again():
    from prz_asystent.versions.store import _changed, _revert

    temporary = """§ 1
W Regulaminie wprowadza się następującą zmianę:
1) po § 17 dodaje się § 17a w brzmieniu:
„§ 17a
W roku akademickim 2021/2022 zajęcia mogą odbywać się zdalnie.”;
2) w § 15 ust. 2 otrzymuje brzmienie: „2. Wniosek składa się elektronicznie.”.
§ 2
"""
    before = state_of(REGULAMIN)
    after = amend(before, temporary, "9/2022", {}).state
    changed = _changed(before, after)

    restored = _revert(after, "9/2022", changed)
    assert list(restored.chunks) == list(before.chunks)
    assert restored.chunks["§15/ust2"].text == "2. Wniosek składa się w USOS." and "§17a" not in restored.chunks

    later = amend(after, "W Regulaminie wprowadza się następujące zmiany:\n1) w § 15 ust. 2 otrzymuje brzmienie: "
                         "„2. Wniosek składa się w dziekanacie.”.\n§ 2\n", "10/2022", {}).state
    assert _revert(later, "9/2022", changed) is None


def test_article_changes_in_act_amending_several_laws():
    from prz_asystent.versions.amend import ARTICLES

    ustawa = state_of("""
Art. 77. 1. Dyplom jest dokumentem urzędowym.
2. Uczelnia wydaje dyplom w terminie 30 dni.
Art. 78. Uwierzytelnienie dokumentów jest odpłatne.
""")
    act = """Art. 4. W ustawie z dnia 1 marca 2000 r. o czymś innym wprowadza się następujące zmiany:
1) w art. 77 ust. 2 otrzymuje brzmienie: „2. Inna ustawa.”;
Art. 5. W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce (Dz. U. z 2024 r. poz. 1571)
wprowadza się następujące zmiany:
1) w art. 77 ust. 2 otrzymuje brzmienie:
„2. Uczelnia wydaje dyplom w terminie 30 dni w postaci elektronicznej.”;
2) uchyla się art. 78.
Art. 6. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia.
"""
    result = amend(ustawa, act, "DU/2026/1", {}, ARTICLES, anchor=r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert texts["art77/ust2"].endswith("w postaci elektronicznej.") and texts["art78"] == "(uchylony)"
    assert result.problems == [] and result.applied == 2


def test_letters_and_introduction_to_enumeration():
    from prz_asystent.versions.amend import ARTICLES

    ustawa = state_of("""
Art. 79. 1. Uczelnia publiczna może pobierać opłaty za:
1) kształcenie na studiach niestacjonarnych;
2) powtarzanie zajęć:
a) z powodu niezadowalających wyników,
b) na studiach stacjonarnych;
3) prowadzenie studiów w języku obcym.
""")
    act = """W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce wprowadza się następujące zmiany:
1) w art. 79 w ust. 1 wprowadzenie do wyliczenia otrzymuje brzmienie: „Uczelnia może pobierać opłaty za:”;
2) w art. 79 w ust. 1 w pkt 2 lit. b otrzymuje brzmienie: „b) na studiach niestacjonarnych”;
3) w art. 79 w ust. 1 w pkt 2 po lit. b dodaje się lit. c w brzmieniu: „c) w szkole doktorskiej”;
4) w art. 79 w ust. 1 w pkt 2 uchyla się lit. a.
Art. 2. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia.
"""
    result = amend(ustawa, act, "DU/2026/2", {}, ARTICLES, anchor=r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")
    text = result.state.chunks["art79/ust1"].text

    assert result.problems == [] and result.applied == 4
    assert text.startswith("1. Uczelnia może pobierać opłaty za:\n1) kształcenie")
    # Litera b była ostatnia w punkcie, więc kończyła się średnikiem; zastąpiona zachowuje to zakończenie.
    assert "a) (uchylona);\nb) na studiach niestacjonarnych;\nc) w szkole doktorskiej;" in text


def test_single_change_does_not_take_changes_of_the_next_law():
    from prz_asystent.versions.amend import ARTICLES

    ustawa = state_of("""
Art. 22. 1. Rada uczelni składa się z członków.
2. Rada uczelni uchwala regulamin.
""")
    act = """Art. 100. W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce (Dz. U. z 2024 r.
poz. 1571) w art. 22 ust. 1 otrzymuje brzmienie:
„1. Rada uczelni składa się z 7 albo 9 członków.”.
Art. 101. W ustawie z dnia 20 marca 2025 r. o cudzoziemcach wprowadza się następujące zmiany:
1) w art. 22 ust. 2 otrzymuje brzmienie: „2. Podmiot powierzający pracę składa powiadomienie.”.
"""
    result = amend(ustawa, act, "DU/2025/621", {}, ARTICLES, anchor=r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert texts["art22/ust1"] == "1. Rada uczelni składa się z 7 albo 9 członków."
    assert texts["art22/ust2"] == "2. Rada uczelni uchwala regulamin." and result.applied == 1


def test_words_inserted_and_deleted_in_one_point():
    act = """W Regulaminie wprowadza się następujące zmiany:
1) w § 17 w ust. 1 w pkt 1 po wyrazach „wysoką średnią” dodaje się wyrazy „ze studiów”;
2) w § 17 w ust. 1 w pkt 2 skreśla się wyrazy „naukowe”.
§ 2
"""
    result = amend(state_of(REGULAMIN), act, "zmiana", {})
    text = result.state.chunks["§17/ust1"].text

    assert result.problems == []
    assert text == ("1. Stypendium rektora otrzymuje student, który:\n1) uzyskał wysoką średnią ze studiów;\n"
                    "2) ma osiągnięcia.")


def test_schedule_of_staggered_entry_into_force():
    from datetime import date

    from prz_asystent.versions.amend import schedule

    act = """Art. 13. W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce wprowadza się
następujące zmiany:
1) w art. 77 ust. 2 otrzymuje brzmienie: „2. Nowe.”;
Art. 41. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia, z wyjątkiem: 1) art. 13 pkt 3 lit. c, który
wchodzi w życie z dniem następującym po dniu ogłoszenia; 2) art. 13 pkt 12–15, 17 i 18, które wchodzą w życie z
dniem 1 października 2023 r.; 3) art. 1 pkt 7, art. 5, które wchodzą w życie z dniem 1 stycznia 2024 r.
Prezydent Rzeczypospolitej Polskiej: A. Duda
"""
    plan = schedule(act, r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")

    assert plan.later == {date(2023, 10, 1): {"12", "13", "14", "15", "17", "18"}}
    assert len(plan.unclear) == 1 and "lit. c" in plan.unclear[0] and plan.whole is None


def test_sentences_and_parts_of_provisions():
    from prz_asystent.versions.amend import ARTICLES

    # Każdy artykuł osobno: parser bierze duży skok numeracji za odesłanie.
    parsed = [state_of(text) for text in (
        """Art. 179. 1. Osoba otrzymuje dyplom doktorski oraz odpis. Na wniosek wydaje się odpisy w języku obcym.
2. Wzór dyplomu określa minister.""",
        """Art. 264. Ewaluację przeprowadza instytut badawczy oraz instytut międzynarodowy. Ewaluacja trwa rok.""",
        """Art. 271. 1. Minister, z wyłączeniem art. 7 ust. 1 pkt 4, przyznaje środki, gdy instytut badawczy oraz instytut międzynarodowy:
1) złożył wniosek;
2) uzyskał ocenę.""",
        """Art. 412. 1. Fundusz stypendialny stanowią środki finansowe.""",
        """Art. 421. 1. Środki przeznacza się na:
1) odsetki;
2) umorzenia;
3) papiery wartościowe;
4) koszty zadań wymienionych w pkt 1–3.""",
        """Art. 434. 1. Uczelnia wojskowa jest jednostką w rozumieniu ustawy o obronie (Dz. U. z 2021 r. poz. 372 i 1728).""",
        """Art. 435. 1. Rektora powołuje:
1) minister obrony narodowej,
2) minister właściwy do spraw wewnętrznych
– na wniosek senatu, po zasięgnięciu opinii ministra nadzorującego uczelnię.""",
    )]
    ustawa = State({unit: chunk for part in parsed for unit, chunk in part.chunks.items()},
                   {unit: origin for part in parsed for unit, origin in part.documents.items()})
    act = """W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce wprowadza się następujące zmiany:
1) w art. 179 w ust. 1 zdanie drugie otrzymuje brzmienie: „Na wniosek wydaje się odpis w języku angielskim.”;
2) w art. 264 w zdaniu pierwszym oraz w art. 271 w ust. 1 we wprowadzeniu do wyliczenia wyrazy „instytut badawczy
oraz instytut międzynarodowy” zastępuje się wyrazami „instytut badawczy, instytut międzynarodowy oraz CMKP”;
3) w art. 412 w ust. 1 dodaje się zdanie drugie w brzmieniu: „Środki przekazuje minister.”;
4) w art. 421 w ust. 1:
– uchyla się pkt 3,
– w pkt 4 wyrazy „pkt 1–3” zastępuje się wyrazami „pkt 1 i 2”;
5) w art. 434 w ust. 1 wyrazy „ustawy o obronie (Dz. U. z 2019 r. poz. 1541),” zastępuje się wyrazami „ustawy o obronie Ojczyzny (Dz. U. poz. 655),”;
6) w art. 435 w ust. 1 w części wspólnej po wyrazach „nadzorującego uczelnię” dodaje się przecinek i wyrazy „a dla CMKP – ministra zdrowia”;
7) w art. 179 w ust. 2 w różnym przypadku wyrazy „minister” zastępuje się wyrazami „minister nauki”.
Art. 2. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia.
"""
    result = amend(ustawa, act, "DU/2024/1897", {}, ARTICLES, anchor=r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert texts["art179/ust1"] == ("1. Osoba otrzymuje dyplom doktorski oraz odpis. "
                                    "Na wniosek wydaje się odpis w języku angielskim.")
    assert texts["art264"].startswith("Ewaluację przeprowadza instytut badawczy, instytut międzynarodowy oraz CMKP.")
    assert texts["art271/ust1"].startswith("1. Minister, z wyłączeniem art. 7 ust. 1 pkt 4, przyznaje środki, gdy "
                                           "instytut badawczy, instytut międzynarodowy oraz CMKP:")
    assert texts["art412/ust1"] == "1. Fundusz stypendialny stanowią środki finansowe. Środki przekazuje minister."
    assert texts["art421/ust1"].endswith("3) (uchylony);\n4) koszty zadań wymienionych w pkt 1 i 2.")
    # Tekst jednolity ma uaktualnione odesłanie do Dziennika Ustaw i kropkę zamiast przecinka.
    assert texts["art434/ust1"] == "1. Uczelnia wojskowa jest jednostką w rozumieniu ustawy o obronie Ojczyzny (Dz. U. poz. 655)."
    assert texts["art435/ust1"].endswith("nadzorującego uczelnię, a dla CMKP – ministra zdrowia.")
    assert result.applied == 8 and len(result.problems) == 1 and "odmienionych" in result.problems[0]


def test_act_that_does_not_mention_the_work_changes_nothing():
    from prz_asystent.versions.amend import ARTICLES

    ustawa = state_of("Art. 1. Ustawa określa zasady.")
    anchor = r"W\s+ustawie\s+z\s+dnia\s+20\s+lipca\s+2018\s+r\.\s*[–-]?\s*Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce"
    other = "Art. 1. W ustawie z dnia 12 grudnia 2013 r. o cudzoziemcach w art. 1 ust. 2 otrzymuje brzmienie: „2. Inne.”."
    garbled = "Art. 7. W ustawie z dnia 20 lipca 2018 r. Prawo o szkolnictwie\nwyższym i nauce (Dz. U. …) uchyla się art. 1."

    absent = amend(ustawa, other, "DU/2025/619", {}, ARTICLES, anchor=anchor)
    unmatched = amend(ustawa, garbled.replace("W ustawie", "Do ustawy"), "DU/2025/1", {}, ARTICLES, anchor=anchor)

    assert absent.absent and absent.problems == [] and absent.state.chunks == ustawa.chunks
    assert not unmatched.absent and unmatched.problems == ["w akcie nie ma zmian tego dzieła"]


def test_words_replaced_in_every_inflected_form():
    from prz_asystent.versions.amend import ARTICLES

    ustawa = state_of("""
Art. 182. 1. Uczelnia lub instytut badawczy lub instytut międzynarodowy prowadzi badania.
2. Środki przyznaje się instytucie badawczym lub instytucie międzynarodowym.
3. Wniosek składają instytuty badawcze lub instytuty międzynarodowe.
""")
    act = """W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce wprowadza się następujące zmiany:
1) użyte w art. 182 w ust. 1, w ust. 2 i w ust. 3, w różnej liczbie i różnym przypadku, wyrazy „instytut badawczy lub
instytut międzynarodowy” zastępuje się użytymi w odpowiedniej liczbie i odpowiednim przypadku wyrazami „instytut
badawczy, instytut międzynarodowy lub CMKP”.
Art. 2. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia.
"""
    result = amend(ustawa, act, "DU/2024/1897", {}, ARTICLES, anchor=r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert result.problems == [] and result.applied == 3
    assert texts["art182/ust1"] == "1. Uczelnia lub instytut badawczy, instytut międzynarodowy lub CMKP prowadzi badania."
    assert texts["art182/ust2"] == ("2. Środki przyznaje się instytucie badawczym, instytucie międzynarodowym lub CMKP.")
    assert texts["art182/ust3"] == "3. Wniosek składają instytuty badawcze, instytuty międzynarodowe lub CMKP."


def test_schedule_with_relative_terms_letters_and_announced_day():
    from datetime import date

    from prz_asystent.versions.amend import _day, schedule

    act = """DZIENNIK USTAW RZECZYPOSPOLITEJ POLSKIEJ
Warszawa, dnia 31 stycznia 2023 r.
Poz. 212
Art. 1. W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce wprowadza się następujące zmiany:
1) w art. 77 ust. 2 otrzymuje brzmienie: „2. Nowe.”;
Art. 7. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia, z wyjątkiem: 1) art. 1 pkt 1, pkt 9 lit. a, pkt 20
i 21, które wchodzą w życie z dniem następującym po dniu ogłoszenia; 2) art. 1 pkt 49 lit. a, który wchodzi w życie po
upływie 3 miesięcy od dnia ogłoszenia; 3) art. 1 pkt 45 lit. a i lit. b w zakresie dodawanego ust. 9b, które wchodzą
w życie z dniem 1 października 2023 r.; 4) art. 1 pkt 50, który wchodzi w życie z dniem określonym w komunikacie,
o którym mowa w art. 81; 5) art. 3, art. 9 i art. 13 ust. 2, które wchodzą w życie z dniem 1 października 2023 r.
Prezydent Rzeczypospolitej Polskiej: A. Duda
"""
    plan = schedule(act, r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")

    assert plan.later == {date(2023, 2, 1): {"1", "9/a", "20", "21"}, date(2023, 5, 1): {"49/a"},
                          date(2023, 10, 1): {"45/a", "45/b"}}
    assert plan.unknown == {"50"} and not plan.unclear and plan.whole is None
    assert _day("pierwszego dnia miesiąca następującego po upływie miesiąca od dnia ogłoszenia",
                date(2023, 6, 12)) == date(2023, 8, 1)


def test_new_chapter_with_articles():
    from prz_asystent.versions.amend import ARTICLES

    ustawa = state_of("""
DZIAŁ V
Stopnie
Rozdział 3
Nadawanie uprawnień
Art. 226. Uprawnienia nadaje RDN.
Rozdział 4
Postępowanie
Art. 227. Postępowanie prowadzi rada.
""")
    act = """W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce wprowadza się następujące zmiany:
1) w dziale V po rozdziale 3 dodaje się rozdział 3a w brzmieniu:
„Rozdział 3a
Szczególne zasady nadawania uprawnień
Art. 226a. 1. W przypadku nowej dyscypliny RDN może nadać uprawnienie.
2. Wniosek składa uczelnia.
Art. 226b. Decyzja jest ostateczna.”.
Art. 2. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia.
"""
    result = amend(ustawa, act, "DU/2023/212", {}, ARTICLES, anchor=r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")
    chunks_ = result.state.chunks

    assert result.problems == [] and list(chunks_) == ["art226", "art226a/ust1", "art226a/ust2", "art226b", "art227"]
    assert chunks_["art226b"].path == ["Dział V Stopnie", "Rozdział 3a Szczególne zasady nadawania uprawnień"]
    assert result.state.documents["art226a/ust1"] == "DU/2023/212"


def test_future_wording_survives_edits_and_listed_points_are_all_changed():
    from prz_asystent.versions.amend import ARTICLES

    ustawa = state_of("""
Art. 349. 1. Wykaz obejmuje:
1) nazwę;
2) informacje o instytucie badawczym lub instytucie międzynarodowym;
3) adres;
4) wzory instytutu badawczego lub instytutu międzynarodowego.
2. Dane są jawne.
2.16) Dane są niejawne.
""")
    act = """W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce wprowadza się następujące zmiany:
1) w art. 349 w ust. 1 w pkt 2 i 4, w różnym przypadku, wyrazy „instytut badawczy lub instytut międzynarodowy”
zastępuje się użytymi w odpowiednim przypadku wyrazami „instytut badawczy, instytut międzynarodowy lub CMKP”.
Art. 2. Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia.
"""
    result = amend(ustawa, act, "DU/2024/1897", {}, ARTICLES, anchor=r"Prawo\s+o\s+szkolnictwie\s+wyższym\s+i\s+nauce")
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert result.problems == []
    assert "2) informacje o instytucie badawczym, instytucie międzynarodowym lub CMKP;" in texts["art349/ust1"]
    assert "4) wzory instytutu badawczego, instytutu międzynarodowego lub CMKP." in texts["art349/ust1"]
    # Przyszłe brzmienie z tekstu jednolitego zostaje osobnym przepisem.
    assert texts["art349/ust2"] == "2. Dane są jawne." and texts["art349/ust2@po_zmianie"] == "2. Dane są niejawne."


def test_several_ustepy_quoted_separately_with_missing_closing_quote():
    regulamin = state_of("""
§ 6
1. Stara jednostka.
2. Stary kierownik.
3. Tryb określa statut.
""")
    act = """W Regulaminie wprowadza się następujące zmiany:
1) w § 6 ust. 1 i 2 otrzymują brzmienie:
„1. Jednostką jest Szkoła Doktorska.
„2. Szkołą Doktorską kieruje kierownik.”;
2) w § 7 skreśla się wyrazy „nic”.
§ 2
"""
    result = amend(regulamin, act, "zmiana", {})
    texts = {unit: chunk.text for unit, chunk in result.state.chunks.items()}

    assert texts["§6/ust1"] == "1. Jednostką jest Szkoła Doktorska."
    assert texts["§6/ust2"] == "2. Szkołą Doktorską kieruje kierownik." and texts["§6/ust3"] == "3. Tryb określa statut."


def test_single_change_without_enumeration_and_attachment_of_an_attachment():
    regulamin = state_of(REGULAMIN)
    replaced = """§ 1
W zarządzeniu nr 36/2019 Rektora z dnia 17 lipca 2019 r., § 16 otrzymuje brzmienie: „§ 16
1. Świadczenia wypłaca się co miesiąc na konto.”.
§ 2
Zarządzenie wchodzi w życie z dniem podpisania.
"""
    nested = """§ 1
W zarządzeniu 70/2025 Rektora z dnia 15 lipca 2025 r., zmianie ulega załącznik nr 3 do umowy na zakwaterowanie,
stanowiącej załącznik nr 4 do Regulaminu i otrzymuje brzmienie określone w załączniku do niniejszego zarządzenia.
§ 2
Pozostałe postanowienia pozostają bez zmian.
"""
    first = amend(regulamin, replaced, "zmiana", {})
    second = amend(regulamin, nested, "zmiana", {"zal": [regulamin.chunks["§16/ust1"]]})

    assert first.problems == [] and first.state.chunks["§16/ust1"].text == "1. Świadczenia wypłaca się co miesiąc na konto."
    assert second.state.chunks == regulamin.chunks and second.scopes == ["zal4/"]
    assert "załącznika do umowy" in second.problems[0]


def test_point_references_in_change_address_do_not_split_items():
    act = """§ 1
W zarządzeniu wprowadza się następujące zmiany:
1) w § 15 ust. 2 otrzymuje brzmienie: „2. Nowe.”;
2) w pkt 1 ppkt 3) załącznika nr 2 do zarządzenia litera a) otrzymuje brzmienie: „a) stawka godzinowa”;
3) w pkt 1 ppkt 4) załącznika nr 2 do zarządzenia litera a) otrzymuje brzmienie: „a) połowa stawki”.
§ 2
"""
    result = amend(state_of(REGULAMIN), act, "zmiana", {})

    # Trzy punkty (a nie pięć z „ppkt 3)” i „litera a)”); oba nienaniesione dotyczą załącznika nr 2.
    assert result.applied == 1 and result.scopes == ["zal2/", "zal2/"]


def test_single_attachment_change_and_added_paragraph_with_bare_number():
    # Osobny plik załącznika aktu (store podaje go jako segment „zal”); krótszy niż 300 znaków byłby rozdzielnikiem.
    rules = "§ 1.\nNowy regulamin nagród." + " Nagrody przyznaje rektor na wniosek dziekana." * 8
    attachment = {"zal": [replace(c, id=f"zal/{c.id}", segment="zal") for c in state_of(rules).chunks.values()]}
    act = """§ 1
Załącznik nr 14 do Regulaminu wynagradzania otrzymuje brzmienie określone w załączniku do niniejszego zarządzenia.
§ 2
Zarządzenie wchodzi w życie po upływie dwóch tygodni.
"""
    result = amend(state_of(REGULAMIN), act, "zmiana", attachment)
    assert result.applied == 1 and not result.problems
    assert result.state.chunks["zal14/§1"].text.startswith("Nowy regulamin nagród.")

    added = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) po § 16 dodaje się § 16a w brzmieniu:
„16a
1. Stypendium rektora może otrzymać również doktorant.
2. Wzór wniosku określa załącznik nr 15c.”.
§ 2
"""
    result = amend(state_of(REGULAMIN), added, "zmiana", {})
    assert "§16a" not in result.state.chunks or result.state.chunks["§16a"].text == ""
    assert result.state.chunks["§16a/ust1"].text.startswith("1. Stypendium rektora")


def test_items_without_space_attachment_without_number_word_and_changes_in_later_paragraph():
    act = """§ 1
Tworzy się nową jednostkę.
§ 2
W Regulaminie wprowadza się następujące zmiany:
1) w § 15 ust. 2 otrzymuje brzmienie: „2. Nowe brzmienie.”;
2)w § 16 ust. 1 wyrazy „co miesiąc” zastępuje się wyrazami „co kwartał”.
§ 3
Wykonanie zarządzenia powierzam:
1) prorektorowi;
2) kanclerzowi;
3) kierownikom jednostek.
§ 4
Zarządzenie wchodzi w życie z dniem podpisania.
"""
    result = amend(state_of(REGULAMIN), act, "zmiana", {})

    # „2)w § 16” bez spacji to punkt 2; punkty z § 3 (wykonanie zarządzenia) nie są zmianami Regulaminu.
    assert result.applied == 2 and not result.problems
    assert "co kwartał" in result.state.chunks["§16/ust1"].text

    rules = "§ 1.\nUmowa trójstronna o praktykę." + " Strony ustalają warunki praktyki." * 10
    attachment = {"zal4": [replace(c, id=f"zal4/{c.id}", segment="zal4") for c in state_of(rules).chunks.values()]}
    added = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) ustala się treść załącznika 7a, który otrzymuje brzmienie określone w załączniku nr 4 do niniejszego zarządzenia.
§ 2
"""
    result = amend(state_of(REGULAMIN), added, "zmiana", attachment)
    assert result.applied == 1 and any(unit.startswith("zal7a/") for unit in result.state.chunks)
    assert not any(unit.startswith("zal4/") for unit in result.state.chunks)
