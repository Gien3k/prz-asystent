from prz_asystent.corpus import bip

# Uproszczony fragment strony BIP PRz: ten sam plik jest w treści strony i na liście plików.
HTML = """
<div id="module-descriptionversioned-content">
  <div class="text">
    <p><a href="/fcp/abc/2/public/regulaminy/studiow/zal_2026.pdf"><strong>Regulamin studiów</strong></a>
       - tekst jednolity z dnia 30 kwietnia 2026 r. (obowiązuje od 1 października 2026 r.)</p>
    <p><a href="/fcp/abc/2/public/oplaty/zarz_3_2026.pdf">ZARZĄDZENIE Nr 3/2026 REKTORA z dnia 22 stycznia 2026 r.
       (401.77 KB, pdf)</a></p>
  </div>
  <div class="files"><ul>
    <li><a class="filename" href="/download/jednorazowy-token/zal_2026.pdf" aria-describedby="file-description-1">
          <img src="pdf.png" alt="" /> Załącznik do uchwały nr 28/2026 (428.53 KB, pdf)</a>
        <p id="file-description-1">Regulamin studiów - obowiązuje od 1 października 2026 r.</p></li>
  </ul></div>
</div>
<a href="/download/menu.pdf">link spoza treści strony</a>
"""


def test_parse_files_merges_labels_of_the_same_file():
    files = {file.filename: file for file in bip.parse_files(HTML)}

    assert set(files) == {"zal_2026.pdf", "zarz_3_2026.pdf"}
    assert files["zal_2026.pdf"].labels == [
        "Regulamin studiów",
        "tekst jednolity z dnia 30 kwietnia 2026 r. (obowiązuje od 1 października 2026 r.)",
        "Załącznik do uchwały nr 28/2026",
        "Regulamin studiów - obowiązuje od 1 października 2026 r.",
    ]
    assert files["zal_2026.pdf"].url == "https://bip.prz.edu.pl/fcp/abc/2/public/regulaminy/studiow/zal_2026.pdf"


def test_parse_files_strips_size_suffix_and_empty_description():
    files = {file.filename: file for file in bip.parse_files(HTML)}

    assert files["zarz_3_2026.pdf"].labels == ["ZARZĄDZENIE Nr 3/2026 REKTORA z dnia 22 stycznia 2026 r."]


def test_files_of_student_pages_and_archived_files_on_the_same_server():
    files = bip.parse_files(HTML, "https://prz.edu.pl")
    archived = bip.archived_files(["studenci/swiadczenia/styp_rektora/2025/porozumienie_sem_zim_2025_26.pdf"],
                                  [bip.BipFile("inny.pdf", "https://bip.prz.edu.pl/fcp/xyz/2/public/inny.pdf")] + files,
                                  "https://prz.edu.pl")

    assert files[0].url.startswith("https://prz.edu.pl/fcp/abc/2/public/")
    assert archived[0].filename == "porozumienie_sem_zim_2025_26.pdf"
    assert archived[0].url == ("https://prz.edu.pl/fcp/abc/2/public/studenci/swiadczenia/styp_rektora/2025/"
                               "porozumienie_sem_zim_2025_26.pdf")
    assert bip.page_url({"path": "/akty-prawne/st-prz"}) == "https://bip.prz.edu.pl/akty-prawne/st-prz"


def test_title_from_first_page_stops_before_body():
    from prz_asystent.corpus.sync import _title_from

    assert _title_from("ZAPOMOGA\nI. Czym jest zapomoga?\nZapomoga jest świadczeniem") == "ZAPOMOGA"
    assert _title_from("Samodzielność finansowa studenta w roku akademickim 2024/2025\nStudent, który nie prowadzi") == (
        "Samodzielność finansowa studenta w roku akademickim 2024/2025")
    assert _title_from("Procedura\ndotycząca stypendium w roku akademickim\n2024/2025\nStypendium dla osób") == (
        "Procedura dotycząca stypendium w roku akademickim 2024/2025")
    assert _title_from("Porozumienie\nzawarte w dniu 28 października 2026 r.\nw sprawie stypendium.\nDziałając") == (
        "Porozumienie zawarte w dniu 28 października 2026 r. w sprawie stypendium")
    long = "Komunikat " + "dla studentów " * 15
    assert _title_from(f"{long}\n{'o świadczenia ' * 2}\nInformujemy, że od dnia") == (
        " ".join(f"{long} {'o świadczenia ' * 2}".split()))
    # Krótka linia kończąca tytuł wchodzi ponad limit (strony porozumienia zajmują trzy linie).
    agreement = ("Porozumienie\nzawarte w dniu 25 marca 2026 r., pomiędzy\n"
                 "Rektorem Politechniki Rzeszowskiej im. Ignacego Łukasiewicza\n"
                 "a Samorządem Studenckim Politechniki Rzeszowskiej\n"
                 "w sprawie stypendium rektora Politechniki Rzeszowskiej w semestrze letnim w roku\n"
                 "akademickim 2025/2026.\nDziałając na podstawie § 31 – 40 Regulaminu świadczeń")
    assert _title_from(agreement).endswith("w semestrze letnim w roku akademickim 2025/2026")


def test_page_content_keeps_table_rows_with_column_names():
    html = """<html><nav>menu</nav><div id="module-description-content"><h2>Zasady</h2><p>Ryczałt na podróż:</p>
    <table><tr><td>odległość</td><td><p>Ryczałt</p><p>green travel</p></td><td>standardowa</td></tr>
    <tr><td><p>od 500 do 1999 km</p></td><td><p>417 €</p></td><td>309 €</td></tr></table><ul><li>punkt</li></ul></div>
    </html>"""
    assert bip.page_content(html).split("\n") == [
        "Zasady", "Ryczałt na podróż:", "odległość | Ryczałt green travel | standardowa",
        "od 500 do 1999 km | green travel: 417 € | standardowa: 309 €", "punkt"]
    assert bip.page_content("<html><p>bez bloku treści</p></html>") == ""


def test_selected_pages_replace_their_documents_in_place():
    from prz_asystent.corpus.inventory import Document
    from prz_asystent.corpus.sync import _merge_pages

    def doc(name, origin):
        return Document(id=f"w/{name}", work="w", source="bip", origin=origin, role="zalacznik")

    previous = [doc("a", "/strona-1"), doc("b", "/strona-2"), doc("stary", "/strona-2"), doc("c", "/strona-3")]
    synced = [doc("b", "/strona-2"), doc("nowy", "/strona-2"), doc("d", "https://nowa.strona")]

    merged = [d.id for d in _merge_pages(previous, synced)]

    assert merged == ["w/a", "w/b", "w/nowy", "w/c", "w/d"]  # „stary” zniknął ze strony 2
