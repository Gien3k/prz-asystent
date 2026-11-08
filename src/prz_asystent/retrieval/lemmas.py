"""Formy podstawowe słów (lematy) do wyszukiwania pełnotekstowego.

spaCy z modelem pl_core_news_lg. Tekst zamieniamy na małe litery, bo lematyzator nie odmienia wyrazów pisanych
wielką literą na początku zdania („Studentowi” zostawał bez zmian, „studentowi” → „student”).
"""

from __future__ import annotations

from collections.abc import Iterable

MODEL = "pl_core_news_lg"


class Lemmatizer:
    def __init__(self, model: str = MODEL) -> None:
        import spacy

        self.nlp = spacy.load(model, exclude=["parser", "ner", "senter"])
        self.stop_words = self.nlp.Defaults.stop_words

    def __call__(self, text: str) -> list[str]:
        return self._keep(self.nlp(text.lower()))

    def many(self, texts: Iterable[str]) -> list[list[str]]:
        return [self._keep(doc) for doc in self.nlp.pipe((text.lower() for text in texts), batch_size=64)]

    def _keep(self, doc) -> list[str]:
        return [
            token.lemma_ for token in doc
            if len(token.lemma_) > 1 and any(char.isalpha() for char in token.lemma_)
            and not token.is_stop and token.lemma_ not in self.stop_words
        ]
