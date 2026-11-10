"""Stan rozmowy i rozumienie tury (reports/plan-naprawy-konwersacji.md).

- `state`: `ConversationState` — podmiot rozmowy, rama studiów ze slotami i ich pochodzeniem, pokazane encje,
  ostatnia intencja, dopytanie; serializacja do JSON i `rehydrate` (klucze sprawdzone w magazynie).
- `lexicon`: jedyne (obok interpretera modelu) miejsce czytania surowego tekstu wiadomości — wzmianki i ich reszta.
- `intents`: rejestr intencji (sloty, argumenty, droga).
- `resolver`: `resolve_turn_intent_and_state` — zrozumienie tury przed wyborem drogi odpowiedzi.
- `interpret`: jedno wywołanie Bielika zwracające deltę slotów (`TurnDelta`), pilnowane przez kod (`guard`).
- `memory`: zapamiętanie pokazanych encji po odpowiedzi.
- `bridge`, `suggest`, `render`: nawiązanie do rozmowy, przełączniki i podpowiedzi z akcjami, opisy ramy.
"""
