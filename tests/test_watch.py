from datetime import date
from types import SimpleNamespace

from prz_asystent.corpus import watch
from prz_asystent.corpus.bip import BipFile
from prz_asystent.corpus.inventory import Document


def test_new_bip_file_is_queued_once(monkeypatch, tmp_path):
    files = [BipFile("regulamin_2026.pdf", "u1", ["Regulamin studiów"]),
             BipFile("uchwala_12_2027.pdf", "u2", ["Uchwała nr 12/2027 Senatu PRz zmieniająca Regulamin studiów"])]
    monkeypatch.setattr(watch.bip, "parse_files", lambda html, base: files)
    client = SimpleNamespace(get=lambda url: SimpleNamespace(text=""))
    known = [Document(id="regulamin-studiow/regulamin_2026", work="regulamin-studiow", source="bip",
                      origin="/akty-prawne/regulaminy/regulaminy-studiow", filename="regulamin_2026.pdf",
                      role="tekst_jednolity")]

    found = watch.bip_news(client, {"path": "/akty-prawne/regulaminy/regulaminy-studiow",
                                    "work": "regulamin-studiow"}, known)
    queue: list = []
    new = watch.merge(queue, found, date(2027, 4, 1))
    again = watch.merge(queue, watch.bip_news(client, {"path": "/x", "work": "regulamin-studiow"}, known),
                        date(2027, 4, 8))

    assert [entry["klucz"] for entry in new] == ["bip:uchwala_12_2027.pdf"]
    assert new[0]["status"] == "do weryfikacji" and new[0]["wykryto"] == "2027-04-01"
    assert again == [] and len(queue) == 1
    path = tmp_path / "do_weryfikacji.yaml"
    watch.save_queue(path, queue)
    assert watch.load_queue(path) == queue
