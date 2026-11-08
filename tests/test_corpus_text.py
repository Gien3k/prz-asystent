"""Tekst dokumentów spoza PDF: .docx, przepisania skanów (OCR) i okresy z nazw plików."""
import zipfile
from datetime import date

from prz_asystent.corpus import acts, pdftext


def test_docx_paragraphs_and_table_rows(tmp_path):
    word = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    xml = (f'<w:document xmlns:w="{word}"><w:body>'
           "<w:p><w:r><w:t>Księga Jakości</w:t></w:r></w:p>"
           "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Egzamin</w:t></w:r></w:p></w:tc>"
           "<w:tc><w:p><w:r><w:t>B2</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
           "<w:p><w:r><w:t>Koniec</w:t></w:r></w:p></w:body></w:document>")
    path = tmp_path / "plik.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)

    assert pdftext.extract_pages(path) == ["Księga Jakości\nEgzamin B2\nKoniec"]


def test_checked_ocr_text_replaces_scanned_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(pdftext, "OCR_DIR", tmp_path)
    (tmp_path / "skan.txt").write_text("strona pierwsza\fstrona druga", encoding="utf-8")

    assert pdftext.extract_pages(tmp_path / "skan.pdf") == ["strona pierwsza", "strona druga"]


def test_period_with_explicit_dates_in_file_name():
    assert acts.period_from_name("cennik_oplat_obowiazujacy_w_domach_studenckich_od_1102023_do_30062024.pdf")[:2] == \
        (date(2023, 10, 1), date(2024, 6, 30))
    assert acts.period_from_name("cennik_oplat_w_okresie_01062021-30092021.pdf")[:2] == (date(2021, 6, 1), date(2021, 9, 30))
    assert acts.period_from_name("cennik_oplat_obowiazujacy_od_01022019.pdf")[:2] == (date(2019, 2, 1), None)
    # Pojedyncza data bez „od” (np. dzień tekstu jednolitego) nie jest okresem.
    assert acts.period_from_name("zal_3_sposob_dokum_tj_28012025.pdf") is None
