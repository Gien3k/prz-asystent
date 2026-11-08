from prz_asystent.structure.lines import Line, prepare
from prz_asystent.structure.parser import chunks, parse


def parse_text(text: str):
    lines = [Line(row.strip(), 1) for row in text.strip().splitlines() if row.strip()]
    parsed = parse(lines)
    return parsed, {chunk.id: chunk for chunk in chunks(parsed)}


def test_paragraphs_ustepy_points_and_thematic_heading():
    _, found = parse_text(
        """
        Regulamin studiów (tekst jednolity)
        Rozdział 1
        Przepisy ogólne
        § 1
        1. Regulamin określa organizację studiów.
        2. Student ma prawo do:
        1) zmiany kierunku;
        2) urlopu od zajęć.
        Urlop od zajęć
        § 2
        1. Urlopu udziela dziekan.
        2. Do urlopu stosuje się przepisy
        § 1 ust. 2 pkt 2 odpowiednio.
        """
    )

    assert list(found) == ["§1/ust1", "§1/ust2", "§2/ust1", "§2/ust2"]
    assert found["§1/ust2"].text == "2. Student ma prawo do:\n1) zmiany kierunku;\n2) urlopu od zajęć."
    # Linia zaczynająca się od odesłania „§ 1 ust. 2 …” to dalszy ciąg ustępu, a nie nowy paragraf.
    assert found["§2/ust2"].text == "2. Do urlopu stosuje się przepisy § 1 ust. 2 pkt 2 odpowiednio."
    assert found["§2/ust1"].path == ["Rozdział 1 Przepisy ogólne", "Urlop od zajęć"]


def test_merged_ustepy_are_split_but_references_are_not():
    _, found = parse_text(
        """
        § 1
        1. Pierwszy ustęp. 2. Drugi ustęp.
        3. Trzeci ustęp odsyła do ust. 4. Kolejne zdanie trzeciego ustępu.
        4. Czwarty ustęp.
        """
    )

    assert found["§1/ust2"].text == "2. Drugi ustęp."
    assert "ust. 4. Kolejne zdanie" in found["§1/ust3"].text
    assert found["§1/ust4"].text == "4. Czwarty ustęp."


def test_articles_with_inline_ustep_and_footnote_marker():
    _, found = parse_text(
        """
        DZIAŁ I
        Przepisy ogólne
        Art. 1. Ustawa określa zasady.
        Art. 2. 1. Misją systemu jest kształcenie.
        2. Uczelnie realizują misję.
        Art. 3.12) 1. Uczelnia jest autonomiczna.
        """
    )

    assert list(found) == ["art1", "art2/ust1", "art2/ust2", "art3/ust1"]
    assert found["art1"].text == "Ustawa określa zasady."
    assert found["art1"].path == ["Dział I Przepisy ogólne"]


def test_fee_tables_after_distribution_list_become_attachment():
    parsed, found = parse_text(
        """
        Zarządzenie nr 43/2026 Rektora
        § 1
        Ustala się opłaty określone w załączniku nr 1.
        § 2
        Zarządzenie wchodzi w życie z dniem podpisania.
        Otrzymują: wszystkie jednostki organizacyjne
        Opłaty za studia niestacjonarne
        Informatyka 3450
        """
    )

    assert [segment.id for segment in parsed.segments] == ["", "zal"]
    assert found["§2"].text == "Zarządzenie wchodzi w życie z dniem podpisania."
    # Wiersz tabeli kończący się kwotą nie może zniknąć jako „pozycja spisu treści” ani skleić się z innymi.
    assert found["zal/fragment1"].text.splitlines() == ["Opłaty za studia niestacjonarne", "Informatyka 3450"]


def test_attachment_heading_repeated_on_each_page_starts_one_attachment():
    parsed, found = parse_text(
        """
        § 1
        Ustala się opłaty.
        Otrzymują: wszystkie jednostki
        Załącznik nr 1
        Budownictwo 3650
        Załącznik nr 1
        Geodezja 3700
        Załącznik nr 2
        Cudzoziemcy 2000
        """
    )

    assert [segment.id for segment in parsed.segments] == ["", "zal1", "zal2"]
    assert found["zal1/fragment1"].text.splitlines() == ["Budownictwo 3650", "Geodezja 3700"]


def test_numbered_attachment_with_own_paragraphs():
    _, found = parse_text(
        """
        § 1
        Regulamin określa świadczenia.
        Załącznik nr 3 do Regulaminu
        Sposób ustalania dochodu
        § 1
        1. Dochód ustala się na podstawie zaświadczeń.
        """
    )

    assert found["zal3/§1/ust1"].text == "1. Dochód ustala się na podstawie zaświadczeń."
    assert found["zal3/§1/ust1"].path == ["Sposób ustalania dochodu"]


def test_act_followed_by_table_of_contents_and_regulation():
    parsed, found = parse_text(
        """
        Uchwała nr 26/2021 Senatu
        § 1
        Uchwala się regulamin.
        § 2
        Uchwała wchodzi w życie z dniem 1 października 2021 r.
        1. Przepisy ogólne 4
        Prawa i obowiązki studenta 12
        Organizacja studiów 17
        Rozdział 1
        Przepisy ogólne
        § 1
        1. Regulamin określa organizację studiów.
        § 2
        Student ma prawa.
        § 3
        Student ma obowiązki.
        """
    )

    assert [segment.id for segment in parsed.segments] == ["akt", ""]
    assert "akt/§2" in found and "§1/ust1" in found
    assert all("Organizacja studiów 17" not in chunk.text for chunk in found.values())


def test_prepare_keeps_paragraph_lines_at_page_edges_and_drops_footnotes():
    pages = [f"§ {number}\nTreść paragrafu {number}.\n{number}" for number in range(1, 7)]
    pages[2] += "\n13) Dodany przez § 1 pkt 3 rozporządzenia (Dz. U. poz. 832).\n1) w zakresie dalszej części przypisu"
    pages[3] = "§ 4\nUczelnia prowadzi prze-\nkazanie dokumentów.\n4"

    texts = [line.text for line in prepare(pages, footnotes=True)]

    assert [text for text in texts if text.startswith("§")] == [f"§ {number}" for number in range(1, 7)]
    # Przypis znika razem z dalszymi liniami, które wyglądają jak punkty.
    assert not any(text.startswith(("13)", "1) w zakresie")) for text in texts)
    assert "Uczelnia prowadzi przekazanie" in texts


def test_ustep_without_space_after_number():
    _, found = parse_text(
        """
        § 46.
        1. Wniosek o udzielenie urlopu student składa przed rozpoczęciem kolejnego semestru.
        2.Nie dopuszcza się udzielenia urlopu za okres miniony.
        """
    )

    assert found["§46/ust1"].text.endswith("kolejnego semestru.")
    assert found["§46/ust2"].text.startswith("2. Nie dopuszcza się")


def test_consolidated_text_marks_repeated_ustep_with_footnote_as_future_wording():
    _, found = parse_text(
        """
        Art. 77. 1. Dyplom jest dokumentem urzędowym.
        2. Uczelnia wydaje absolwentowi dyplom oraz jego 2 odpisy.
        2.16) W terminie 30 dni uczelnia wydaje dyplom w postaci elektronicznej.
        3. Wzór dyplomu zatwierdza senat.
        """
    )

    assert found["art77/ust2"].text.endswith("2 odpisy.")
    future = found["art77/ust2@po_zmianie"]
    assert future.text.startswith("2. W terminie 30 dni") and future.note == "16"
    assert "art77/ust3" in found


def test_unified_text_keeps_current_and_future_wording_apart():
    _, found = parse_text(
        """
        Art. 178. Stopień nadaje rada.
        [Art. 179. 1. Osoba, której nadano stopień, otrzymuje dyplom.]
        < Art. 179. 1. W terminie 30 dni podmiot przekazuje dyplom.>
        Art. 180. Dalszy przepis.
        """
    )

    assert "W terminie 30 dni" not in found["art179/ust1"].text
    assert "W terminie 30 dni" in found["art179@po_zmianie/ust1"].text
    assert "art180" in found
    # Znaki zamykające brzmienie nie zostają w treści przepisu.
    assert found["art179/ust1"].text.endswith("otrzymuje dyplom.")
    assert found["art179@po_zmianie/ust1"].text.endswith("przekazuje dyplom.")


def test_consolidated_text_drops_date_stamps_and_margin_notes():
    from prz_asystent.structure.lines import margin_notes

    note = ["Dodany pkt 5 w", "ust. 3 w art. 68", "wejdzie w życie z", "dn. 19.02.2027 r.", "(Dz. U. z 2026 r.",
            "poz. 187)."]
    pages = ["\n".join([f"©Kancelaria Sejmu s. {n}/5", "2026-10-16",
                        f"Art. {n}. Treść artykułu numer {n} jest dość długa, żeby nie wyglądała na notkę.", *note,
                        "Dalszy ciąg treści artykułu, który także jest wystarczająco długi."]) for n in range(1, 6)]

    texts = [line.text for line in prepare(pages, footnotes=True)]

    assert "2026-10-16" not in texts and not any("wejdzie" in text for text in texts)
    assert margin_notes(pages[:1]) == [
        "Dodany pkt 5 w ust. 3 w art. 68 wejdzie w życie z dn. 19.02.2027 r. (Dz. U. z 2026 r. poz. 187)."]


def test_more_footnote_shapes_are_dropped_from_dziennik_ustaw_pages():
    body = [f"{n}. Przepis numer {n} o studiach, dostatecznie długi, by nie był przypisem." for n in range(1, 9)]
    footnotes = ["21) W tym brzmieniu obowiązuje do wejścia w życie zmiany, o której mowa w odnośniku 3.",
                 "36) Zdanie drugie dodane przez art. 37 pkt 7 ustawy, o której mowa w odnośniku 1.",
                 "52) Wprowadzenie do wyliczenia w brzmieniu ustalonym przez art. 13 pkt 12 ustawy, o której mowa",
                 "w odnośniku 1.",
                 "53) Zdanie pierwsze ze zmianą wprowadzoną przez art. 13 pkt 9 ustawy, o której mowa w odnośniku 1.",
                 "92) Na podstawie art. 2 ust. 2 pkt 2 ustawy, o której mowa w odnośniku 3, przepisy art. 419 stosuje się"]
    pages = ["\n".join(body + footnotes)] * 5

    texts = [line.text for line in prepare(pages, footnotes=True)]

    assert not any("odnośniku" in text for text in texts) and len(texts) == 40
    # Każdy z tych przypisów sam rozpoczyna obszar przypisów strony.
    for note in [note for note in footnotes if note[0].isdigit()]:
        assert len(prepare(["\n".join(body + [note])] * 5, footnotes=True)) == 40


def test_reference_to_labour_code_split_across_lines_is_not_a_paragraph():
    _, found = parse_text(
        """
        § 22.
        1. Praca ponad normy jest pracą w godzinach nadliczbowych w rozumieniu art. 151
        § 1 Kodeksu pracy.
        2. Wykonywanie pracy w godzinach nadliczbowych jest obowiązkiem pracownika.
        § 23.
        Pracownik ma prawo do odpoczynku.
        """
    )

    assert found["§22/ust1"].text.endswith("§ 1 Kodeksu pracy.")
    assert "§22/ust2" in found and "§23" in found


def test_consolidated_text_marks_repeated_article_with_footnote_as_future_wording():
    _, found = parse_text(
        """
        Art. 178. Stopień nadaje rada.
        Art. 179.44) 1. Osoba, której nadano stopień, otrzymuje dyplom.
        2. Wzór dyplomu określa minister.
        Art. 179.45) 1. W terminie 30 dni podmiot wydaje dyplom w postaci elektronicznej.
        Art. 180. Dalszy przepis.
        """
    )

    assert found["art179/ust1"].text.endswith("otrzymuje dyplom.") and found["art179/ust1"].note == "44"
    future = found["art179@po_zmianie/ust1"]
    assert "elektronicznej" in future.text and future.note == "45"
    assert "przed zmianą" in found["art179/ust2"].unit and "art180" in found


def test_footnoted_number_alone_on_a_line_still_opens_the_unit():
    # Tekst jednolity w PDF: numer punktu (ustępu, litery) z przypisem w osobnej linii, treść w następnej.
    _, found = parse_text(
        """
        Art. 366. 1. Minister przyznaje środki finansowe:
        1) pkt 1 – publicznej uczelni zawodowej;
        2)70)
        pkt 2 – niepublicznej uczelni akademickiej:
        a)5)
        w części,
        b) w całości;
        3) pkt 3 – niepublicznej uczelni zawodowej.
        2.96)
        Jeżeli uczelnia nie zrealizowała zaleceń, przepis ust. 1 stosuje się odpowiednio.
        3. W przypadku niezrealizowania wezwania minister może zawiesić rekrutację.
        """
    )

    assert found["art366/ust1"].text.splitlines()[2:] == [
        "2) pkt 2 – niepublicznej uczelni akademickiej:", "a) w części,", "b) w całości;",
        "3) pkt 3 – niepublicznej uczelni zawodowej."]
    assert found["art366/ust2"].text.startswith("2. Jeżeli uczelnia") and found["art366/ust2"].note == "96"
    assert found["art366/ust3"].text.startswith("3. W przypadku")


def test_symbol_font_characters_and_footnoted_attachment_heading():
    pages = [
        "§ 48\nRozporządzenie wchodzi w życie po upływie 14 dni.\nZałącznik nr 138)\nWZÓR LEGITYMACJI\n"
        "1. Legitymacja ma wymiary 85,6 mm  54 mm.\n38) W brzmieniu ustalonym przez § 1 pkt 5 rozporządzenia, "
        "o którym mowa w odnośniku 1.",
        "Załącznik nr 2\nWZÓR DYPLOMU\nsymbol „” albo „”\n3. (uchylony)38)",
    ]

    texts = [line.text for line in prepare(pages, footnotes=True)]

    # Numer przypisu 38 odcięty od numeru załącznika, znaki czcionki Symbol zamienione.
    assert "Załącznik nr 1" in texts and "Załącznik nr 138)" not in texts
    assert "1. Legitymacja ma wymiary 85,6 mm – 54 mm." in texts
    assert "symbol „✓” albo „✗”" in texts and "3. (uchylony)" in texts
    found = {chunk.id: chunk for chunk in chunks(parse(prepare(pages, footnotes=True)))}
    assert found["§48"].text == "Rozporządzenie wchodzi w życie po upływie 14 dni."
    assert "zal1/fragment1" in found and "zal2/fragment1" in found


def test_reference_split_before_paragraph_number_is_not_a_paragraph():
    _, found = parse_text(
        """
        § 28
        1. Godziny ponadwymiarowe stanowią zajęcia ponad pensum, z uwzględnieniem ust. 2-3 i 7 oraz
        § 29.
        2. Nauczyciel może być zobowiązany do prowadzenia zajęć w godzinach ponadwymiarowych.
        § 29
        Zajęcia na studiach podyplomowych są prowadzone jako godziny ponadwymiarowe.
        """
    )

    assert found["§28/ust1"].text.endswith("ust. 2-3 i 7 oraz § 29.")
    assert found["§28/ust2"].text.startswith("2. Nauczyciel")
    assert found["§29"].text.startswith("Zajęcia na studiach podyplomowych")


def test_unified_text_block_and_changed_points_give_two_wordings():
    _, found = parse_text(
        """
        Art. 68. 1. W programach studiów przygotowujących do wykonywania zawodów:
        1) lekarza,
        2) nauczyciela,
        <3) psychologa>
        – uwzględnia się standardy kształcenia.
        Art. 69. 1. Dyplom jest dokumentem urzędowym.
        <2. Absolwent może złożyć wniosek o odpis.
        3. Uczelnia wydaje odpis w terminie 30 dni.>
        Art. 70. 1. Uczelnia pobiera opłaty.
        2. Uczelnia może pobierać opłaty również za:
        1) rekrutację;
        [2) wydanie odpisu dyplomu w języku obcym;]
        <2) wydanie odpisu dyplomu w języku obcym w postaci elektronicznej;>
        3) wydanie duplikatu dyplomu.
        """
    )

    before, after = found["art68/ust1"], found["art68/ust1@po_zmianie"]
    assert "psychologa" not in before.text and before.text.endswith("– uwzględnia się standardy kształcenia.")
    assert after.text.endswith("3) psychologa\n– uwzględnia się standardy kształcenia.")
    assert "przed zmianą" in before.unit and "po zmianie" in after.unit
    # Kolejne ustępy bloku „<2. … 3. …>” są brzmieniem po zmianie, tak jak pierwszy.
    assert "art69/ust2@po_zmianie" in found and "art69/ust3@po_zmianie" in found and "art69/ust3" not in found
    current, future = found["art70/ust2"].text, found["art70/ust2@po_zmianie"].text
    assert "2) wydanie odpisu dyplomu w języku obcym;\n3)" in current and "elektronicznej" not in current
    assert "w postaci elektronicznej;\n3) wydanie duplikatu" in future and "]" not in future + current


def test_calendar_grid_from_schedule_graphic_is_dropped_but_tables_stay():
    pages = ["Harmonogram semestru zimowego\n7 14 21 28 5 12 19 26 2 9 16 23 30\n1 2 3 4 5 6 7\n"
             "Informatyka 3450 3650 3850\nPunkty: 5 10 15 20 25 30\n1 października – rozpoczęcie zajęć"]

    texts = [line.text for line in prepare(pages)]

    assert texts == ["Harmonogram semestru zimowego", "Informatyka 3450 3650 3850", "Punkty: 5 10 15 20 25 30",
                     "1 października – rozpoczęcie zajęć"]


def test_two_line_chapter_title_and_thematic_heading_are_not_provisions():
    parsed, found = parse_text(
        """
        § 38
        Senat uchwala regulamin.
        Rozdział 5
        Zasady wyboru, powoływania i odwoływania
        organów Uczelni
        § 39
        1. Wybory przeprowadza Uczelniana Komisja Wyborcza.
        § 40
        1. Doktorant nie może być zatrudniony. Zakaz nie dotyczy zatrudnienia doktoranta:
        1) w celu realizacji projektu;
        2) któremu nie przysługuje stypendium doktoranckie.
        Sposób wyznaczania i zmiany promotora, promotorów lub promotora
        pomocniczego
        § 41
        1. Opiekę naukową sprawuje promotor.
        """
    )

    assert not any(chunk_id.startswith("tekst") for chunk_id in found)
    assert found["§39/ust1"].path == ["Rozdział 5 Zasady wyboru, powoływania i odwoływania organów Uczelni"]
    assert found["§40/ust1"].text.endswith("2) któremu nie przysługuje stypendium doktoranckie.")
    assert found["§41/ust1"].path[-1] == "Sposób wyznaczania i zmiany promotora, promotorów lub promotora pomocniczego"


def test_point_added_with_footnote_about_a_later_change_is_future_wording():
    lines = [Line(row.strip(), 1) for row in """
        Art. 68. 1. W programach studiów przygotowujących do wykonywania zawodów:
        1) lekarza,
        2) nauczyciela,
        3)8) psychologa
        – uwzględnia się standardy kształcenia.
        2. Standard kształcenia jest zbiorem reguł.
        1) pierwsza reguła,
        2)5) druga reguła dodana dawno.
        """.strip().splitlines() if row.strip()]

    found = {chunk.id: chunk for chunk in chunks(parse(lines, future_notes=frozenset({"8"})))}

    assert "psychologa" not in found["art68/ust1"].text and "przed zmianą" in found["art68/ust1"].unit
    after = found["art68/ust1@po_zmianie"]
    assert "3) psychologa" in after.text and after.note == "8"
    assert after.text.endswith("– uwzględnia się standardy kształcenia.")
    # Przypis o zmianie, która już obowiązuje, nie tworzy drugiego brzmienia.
    assert "art68/ust2@po_zmianie" not in found and "druga reguła" in found["art68/ust2"].text


def test_amending_act_attachment_with_second_heading_keeps_the_act_numbering():
    _, found = parse_text(
        """
        § 1
        W Regulaminie wprowadza się następujące zmiany:
        1) załącznik nr 3 do Regulaminu otrzymuje brzmienie określone w załączniku nr 2 do niniejszego zarządzenia.
        § 2
        Zarządzenie wchodzi w życie z dniem podpisania.
        Załącznik nr 1 do zarządzenia nr 17/2026
        Załącznik nr 1 do Regulaminu wynagradzania pracowników
        TABELA STAWEK
        Profesor 9000
        Załącznik nr 2 do zarządzenia nr 17/2026
        Rektora PRz z dnia 27 marca 2026 r.
        Załącznik nr 3 do Regulaminu wynagradzania pracowników
        TABELA STANOWISK
        Asystent 5000
        """
    )

    # Akt odsyła do „załącznika nr 2 do niniejszego zarządzenia” — to on, a nie „zal3” z drugiego nagłówka.
    assert "zal2/fragment1" in found and "zal3/fragment1" not in found
    assert found["zal2/fragment1"].text.startswith("TABELA STANOWISK")
    assert "Załącznik nr 3 do Regulaminu" in found["zal2/fragment1"].path[0]


def test_attachment_headings_printed_after_page_content_open_their_page():
    pages = ["§ 1\nOpłaty określają załączniki.\nOtrzymują: wszystkie jednostki.",
             "Opłaty za studia niestacjonarne\nInformatyka 3450\nZałącznik nr 1 do zarządzenia nr 25/2019",
             "Opłaty za powtarzanie zajęć\nMatematyka 300\nZałącznik nr 2 do zarządzenia nr 25/2019"]

    found = {chunk.id: chunk for chunk in chunks(parse(prepare(pages)))}

    assert found["zal1/fragment1"].text.startswith("Opłaty za studia niestacjonarne")
    assert found["zal2/fragment1"].text.startswith("Opłaty za powtarzanie zajęć")
