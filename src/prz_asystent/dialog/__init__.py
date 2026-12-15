"""Rozmowa: model rozumie, kod wykonuje, redaktor mówi (reports/plan-prawdziwe-ai.md).

- `tura`: orkiestrator tury — przycisk (`akcje`) albo wiadomość (szybki pas `pamiec`, inaczej `rozumienie`), potem
  `ugruntowanie`, operacje z rejestru (`operacje.REJESTR`) i pamięć rozmowy (`pamiec_rozmowy`);
- `rozumienie`: jedno wywołanie Bielika — `rozumiem` i lista zadań; `przyklady`: bank przykładów dobieranych do
  wiadomości; `pamiec`: szkielety wiadomości zrozumianych już przez model (bez wywołania modelu);
- `linker`: wzmianki z wiadomości → encje magazynu (literówki, odmiana, numer części); `czas`: rok akademicki,
  edycje przedmiotu, przesunięcia; `ugruntowanie`: zakres, czas, encje bez cichego podstawiania (zasada A3);
- `operacje`: rejestr operacji na magazynie studiów i drodze prawnej; `plan`: typy zadań po ugruntowaniu;
- `redakcja`: kompozytor tekstu z wyników; `narrator`: naturalne brzmienie pod kontrolą wierności; `jezyk`: odmiana,
  liczebniki, lematy osób;
- `state`: `ConversationState` (wersja 2: historia wymian, migawka do korekty) z serializacją i `rehydrate`;
  `suggest`, `render`: przełączniki i podpowiedzi z akcjami, pasek „Rozmawiamy o: …”.
"""
