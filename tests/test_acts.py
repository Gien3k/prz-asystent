from datetime import date

import pytest

from prz_asystent.corpus import acts


def test_senate_resolution_amending_regulation():
    info = acts.parse_title(
        [
            "Uchwała nr 28/2026 Senatu Politechniki Rzeszowskiej im. Ignacego Łukasiewicza z dnia 30 kwietnia 2026 r.",
            "zmieniająca uchwałę nr 26/2021 Senatu Politechniki Rzeszowskiej im. Ignacego Łukasiewicza "
            "z dnia 29 kwietnia 2021 r. w sprawie przyjęcia Regulaminu studiów wyższych na Politechnice Rzeszowskiej",
        ],
        "uch_28_2026.pdf",
    )

    assert (info.kind, info.number, info.organ) == ("uchwała", "28/2026", "Senat")
    assert (info.act_date, info.amends) == (date(2026, 4, 30), "26/2021")
    assert acts.role_for(info) == "zmiana"


def test_consolidated_text_with_validity_label():
    info = acts.parse_title(
        [
            "Regulamin studiów wyższych na Politechnice Rzeszowskiej",
            "tekst jednolity z dnia 27 kwietnia 2023 r. (obowiązuje od 1 października 2023 r. do 30 września 2026 r.)",
            "Załącznik do uchwały nr 20/2023 Senatu Politechniki Rzeszowskiej z dnia 27 kwietnia 2023 r.",
        ],
        "zalacznik_do_uchwaly__nr_20_2023_senatu_politechniki_rzeszowskiej_z_dnia_27042023_r_2.pdf",
    )

    assert acts.role_for(info) == "tekst_jednolity"
    assert info.number == "20/2023"
    assert (info.valid_from, info.valid_to) == (date(2023, 10, 1), date(2026, 9, 30))


def test_resolution_adopting_consolidated_text_is_an_amendment():
    info = acts.parse_title(
        [
            "Uchwała nr 19/2023 z dnia 27 kwietnia 2023 r.",
            "w sprawie zmiany w Statucie Politechniki Rzeszowskiej im. Ignacego Łukasiewicza "
            "i przyjęcia tekstu jednolitego",
        ],
        "uchwala_nr_19_2023.pdf",
    )

    assert acts.role_for(info) == "zmiana"


def test_rector_order_amendment_read_from_filename():
    info = acts.parse_title(
        ["ZARZĄDZENIE Nr 3/2026 REKTORA POLITECHNIKI RZESZOWSKIEJ z dnia 22 stycznia 2026 r."],
        "zarz_3_2026_z_22_01_2026_zm_zarz_51_2021_z_dn_13_05_2021_w_spr_zas_pob_opl_za_usl_eduk.pdf",
    )

    assert (info.kind, info.number, info.organ) == ("zarządzenie", "3/2026", "Rektor")
    assert (info.act_date, info.amends) == (date(2026, 1, 22), "51/2021")
    assert acts.role_for(info) == "zmiana"


def test_fee_order_has_education_cycle():
    info = acts.parse_title(
        ["ZARZĄDZENIE Nr 44/2024 REKTORA POLITECHNIKI RZESZOWSKIEJ z dnia 23 maja 2024 r."],
        "zarz_44_2024_z_dnia_23_05_2024_w_spr_wysok_oplat_za_uslugi_edu_2024_25.pdf",
    )

    assert info.cycle == "2024/2025"
    assert acts.role_for(info) == "akt_bazowy"


@pytest.mark.parametrize(
    ("labels", "filename", "role"),
    [
        (
            ["Załącznik nr 13", "Kryteria oceny merytorycznej wniosków o przyznanie stypendium rektora"],
            "zal_13_kryteria_oceny_merytorycznej_wniosek_stypendium_rektora.pdf",
            "zalacznik",
        ),
        (
            ["Załącznik nr 3", "Sposób dokumentowania i zasady ustalania dochodu rodziny studenta"],
            "zal_3_sposob_dokum_i_zasady_ustalania_doch_rodz_stud_tj_28012025.pdf",
            "zalacznik",
        ),
        (
            ["Załącznik nr 11", "Wzór wniosku o przyznanie zapomogi"],
            "zal_11_wzor_wniosku_zapomoga.pdf",
            "formularz",
        ),
        (
            ["Regulamin świadczeń dla studentów Politechniki Rzeszowskiej z dnia 17 lipca 2019 r."],
            "regulamin_swiadcz_dla_studentow.pdf",
            "tekst",
        ),
        (
            ["Załącznik do Uchwały nr 49/2019", "Statut Politechniki Rzeszowskiej im. Ignacego Łukasiewicza"],
            "statut_politechniki_rzeszowskiej_im_ignacego_lukasiewicza.pdf",
            "tekst",
        ),
    ],
)
def test_attachments_forms_and_regulation_texts(labels, filename, role):
    assert acts.role_for(acts.parse_title(labels, filename)) == role


def test_parent_act_number_read_from_attachment_filename():
    info = acts.parse_title(
        ["Regulamin świadczeń dla studentów Politechniki Rzeszowskiej - tekst jednolity z dnia 2 lutego 2026 r."],
        "zal_1_do_zarz_5_2026_z_02_02_2026_regulamin_swiadczen_dla_studentow.pdf",
    )

    assert (info.kind, info.number) == ("zarządzenie", "5/2026")
    assert acts.role_for(info) == "tekst_jednolity"


def test_student_council_and_english_versions_are_not_normative():
    council = acts.parse_title(
        [
            "Uchwała nr 20/2025-2026 Parlamentu Samorządu Studenckiego Politechniki Rzeszowskiej z dnia 26 maja 2026 r.",
            "w sprawie uzgodnienia treści zmian do Regulaminu studiów wyższych",
        ],
        "00206b47e19a260629121920.pdf",
    )
    english = acts.parse_title(
        ["RESOLUTION No. 28/2026 OF THE SENATE OF THE RZESZÓW UNIVERSITY OF TECHNOLOGY of 30 April 2026"],
        "uch_28_2026_en.pdf",
    )

    assert council.number == "20/2025-2026"
    assert acts.role_for(council) == "opinia"
    assert acts.role_for(english) == "tlumaczenie"


def test_effective_date_and_transitional_provision():
    info = acts.parse_effective(
        "§ 2. Uchwała wchodzi w życie z dniem 1 października 2026 r.\n"
        "§ 3. Do studentów, którzy rozpoczęli studia przed dniem 1 października 2026 r., stosuje się ..."
    )

    assert info.main_date == date(2026, 10, 1)
    assert len(info.transitional) == 1


def test_effective_numeric_date_is_not_cut_at_dots():
    assert acts.parse_effective("Zarządzenie wchodzi w życie z dniem 1.10.2025 r.").main_date == date(2025, 10, 1)


def test_effective_on_signature_and_after_vacatio_legis():
    signature = acts.parse_effective("Zarządzenie wchodzi w życie\nz dniem podpisania.")
    assert (signature.main_date, signature.main_event) == (None, "z dniem podpisania")

    vacatio = acts.parse_effective("Ustawa wchodzi w życie po upływie 14 dni od dnia ogłoszenia.")
    assert (vacatio.main_date, vacatio.main_event) == (None, None)
    assert vacatio.clauses == ["wchodzi w życie po upływie 14 dni od dnia ogłoszenia"]


def test_temporary_amendment_has_end_date_not_start_date():
    # Uchwała nr 9/2022 Senatu PRz: zmiana regulaminu obowiązująca tylko do końca roku akademickiego.
    info = acts.parse_effective(
        "§ 3 Uchwała wchodzi w życie z dniem podjęcia, z mocą obowiązującą do dnia 30 września 2022 r."
    )

    assert (info.main_date, info.main_event, info.until) == (None, "z dniem podjęcia", date(2022, 9, 30))


def test_exception_date_does_not_replace_main_date():
    # Zarządzenie nr 5/2026 Rektora PRz.
    info = acts.parse_effective(
        "§ 5 Zarządzenie wchodzi w życie z dniem ogłoszenia z wyjątkiem § 1 pkt 2, "
        "który wchodzi w życie z dniem 1 października 2026 r."
    )

    assert (info.main_date, info.main_event) == (None, "z dniem ogłoszenia")
    assert info.exceptions == ["z wyjątkiem § 1 pkt 2, który wchodzi w życie z dniem 1 października 2026 r"]


def test_exception_written_as_za_wyjatkiem():
    # Zarządzenie nr 5/2023 Rektora PRz; wcześniej data wyjątku była brana za datę wejścia w życie.
    info = acts.parse_effective(
        "Zarządzenie wchodzi w życie z dniem podpisania, za wyjątkiem §1 pkt 5, który wchodzi w życie "
        "25 lutego 2023 r."
    )

    assert (info.main_date, info.main_event) == (None, "z dniem podpisania")
    assert info.exceptions == ["z wyjątkiem §1 pkt 5, który wchodzi w życie 25 lutego 2023 r"]


def test_main_clause_is_the_one_about_the_act_itself():
    info = acts.parse_effective(
        "„Decyzja wchodzi w życie z dniem doręczenia.” § 4 Uchwała wchodzi w życie z dniem 1 kwietnia 2025 r."
    )

    assert info.main_date == date(2025, 4, 1)


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 4, 30), date(2026, 10, 1)),
        (date(2026, 10, 1), date(2026, 10, 1)),
        (date(2026, 11, 5), date(2027, 10, 1)),
    ],
)
def test_start_of_academic_year(day, expected):
    assert acts.start_of_academic_year(day) == expected


@pytest.mark.parametrize(("filename", "period"), [
    ("porozumienie_w_spr_styp_rektora_sem_zim_2026_27.pdf", (date(2026, 10, 1), date(2027, 2, 28), "semestr zimowy 2026/2027")),
    ("porozumienie_w_spr_styp_rektora_sem__letni_2024_25.pdf", (date(2025, 3, 1), date(2025, 9, 30), "semestr letni 2024/2025")),
    ("termin_skladania_wnioskow_styp_sem_zimowy_2027_28_listopad.pdf", (date(2027, 10, 1), date(2028, 2, 29), "semestr zimowy 2027/2028")),
    ("procedura_styp_socjalne_rok_akad_2025_26.pdf", (date(2025, 10, 1), date(2026, 9, 30), "rok akademicki 2025/2026")),
    ("dochod_uprawniajacy_studenta_do_ubiegania_sie_o_stypendium_socjalne_2026-2027.pdf",
     (date(2026, 10, 1), date(2027, 9, 30), "rok akademicki 2026/2027")),
    ("obwieszczenie_ryczalt_za_2025_29_07_2026.pdf", None),
])
def test_period_of_semester_and_academic_year_documents_from_filename(filename, period):
    assert acts.period_from_name(filename) == period


@pytest.mark.parametrize(("filename", "period"), [
    ("harmonogram_2026_2027_sem_zimowy.pdf", (date(2026, 10, 1), date(2027, 2, 28), "semestr zimowy 2026/2027")),
    ("hmg_2023_2024_lato.pdf", (date(2024, 3, 1), date(2024, 9, 30), "semestr letni 2023/2024")),
    ("cennik_zakwaterowania_w_domach_studenckich_w_okresie_wakacyjnym_2026.pdf",
     (date(2026, 7, 1), date(2026, 9, 30), "wakacje 2026")),
    ("zarz_32_2026_z_14_05_2026_w_spr_organ_roku_akad_2026_2027.pdf",
     (date(2026, 10, 1), date(2027, 9, 30), "rok akademicki 2026/2027")),
])
def test_period_of_calendar_and_housing_documents(filename, period):
    assert acts.period_from_name(filename) == period


def test_semester_widened_to_year_and_recruitment_window():
    winter = acts.period_from_name("harmonogram_2026_2027_sem_letni.pdf")
    rules = acts.period_from_name("uchwala_nr_63_2025_zasady_rekrutacji_2026_2027.pdf")

    assert acts.widen_to_year(winter) == (date(2026, 10, 1), date(2027, 9, 30), "rok akademicki 2026/2027")
    # Zasady na rok 2026/2027 przyjęte 30.06.2025 obowiązują przez całą rekrutację do 30.09.2026.
    assert acts.recruitment_window(rules, date(2025, 6, 30)) == (date(2025, 6, 30), date(2026, 9, 30),
                                                                 "rekrutacja na rok 2026/2027")
    # Uchwała o olimpiadach z 2022 r. podana na stronie naboru 2026/2027: od czerwca 2025 r.
    assert acts.recruitment_window(rules, date(2022, 6, 30))[0] == date(2025, 6, 1)
