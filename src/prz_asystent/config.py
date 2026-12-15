"""Konfiguracja wczytywana ze zmiennych środowiskowych i pliku .env."""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

JsonMode = Literal["json_schema", "json_object", "prompt"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Model językowy: dowolne API zgodne z OpenAI (dostawca w chmurze albo lokalny llama.cpp).
    llm_base_url: str = "https://api.publicai.co/v1"
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = "speakleash/Bielik-11B-v3.0-Instruct"
    # Sposób wymuszania JSON: schemat po stronie serwera, sam tryb JSON albo tylko instrukcja w prompcie.
    llm_json_mode: JsonMode = "json_schema"
    llm_temperature: float = 0.1
    llm_timeout_s: float = 120.0
    llm_max_retries: int = 2
    # Odpowiedzi deterministyczne (temperatura 0) zapisujemy, żeby powtórne przebiegi nie zużywały kredytów API.
    llm_cache_dir: Path | None = Path("data/cache/llm")
    # Do szacowania kosztu: PublicAI liczy 0,40 USD za 1 mln tokenów wejścia i wyjścia.
    llm_price_usd_per_mtok: float = 0.40

    # Wyszukiwanie: embeddingi i reranker pobierane z Hugging Face do models/hf; urządzenie „cuda” albo „cpu”
    # (domyślnie karta graficzna, jeśli jest dostępna).
    models_dir: Path = Path("models")
    search_device: str | None = None
    # Odmowa: drugi reranker ocenia, czy najlepsze wyniki w ogóle dotyczą pytania. Jego oceny są bezwzględne
    # (główny reranker tylko porządkuje kandydatów); poniżej progu system odmawia bez pytania modelu. Ocenia kilka
    # par, więc na serwerze może działać na procesorze („cpu”), bez dodatkowej pamięci karty.
    search_verifier: str | None = "bge-v2-m3"
    search_verifier_device: str | None = None
    # Skalibrowany ponownie 8.11.2026 na 127 pytaniach ewaluacji: pytania z odpowiedzią mają co najmniej -1,52 (K102),
    # pytania bez odpowiedzi w korpusie najwyżej -3,34 (B004); B008 (-0,03) odrzuca sam model.
    refusal_threshold: float = -2.5

    # Ochrona współdzielonego serwera: pytania z jednego adresu w oknie czasu (0 — bez limitu) i najdłuższa kolejka.
    rate_limit: int = 20
    rate_limit_window_s: float = 600.0
    queue_limit: int = 20
    # Za serwerem pośredniczącym (nginx) adres pytającego jest w nagłówku X-Forwarded-For; ufamy mu tylko wtedy.
    trust_forwarded_for: bool = False

    # Logowanie kontem USOS PRz (OAuth 1.0a; USOS loguje przez CAS uczelni). Klucz aplikacji ze strony dla twórców
    # USOS API. Przy logowaniu limit pytań liczymy na konto, a każde konto ma najwyżej jedno pytanie w kolejce.
    login_required: bool = False
    usos_base_url: str = "https://usosapps.prz.edu.pl"
    usos_consumer_key: SecretStr = SecretStr("")
    usos_consumer_secret: SecretStr = SecretStr("")
    # Zakresy (scopes) przy logowaniu: `studies` daje profil „Twoje studia” (kierunek, wydział, stopień, forma,
    # rocznik). Pusty — logowanie jak wcześniej, bez profilu; osoba może też wybrać /logowanie?studia=0.
    usos_scopes: str = "studies"
    # Klucz podpisu ciasteczek sesji (bez niego sesje wygasają przy ponownym uruchomieniu) i ważność sesji.
    session_secret: SecretStr = SecretStr("")
    session_days: float = 7.0
    # Adres strony widziany przez przeglądarkę (np. https://asystent.example.pl za nginx); domyślnie z nagłówka Host.
    public_url: str | None = None

    # Historia rozmów zalogowanych osób (tylko przy logowaniu): osobna baza, rozmowy nieruszane dłużej niż
    # HISTORY_DAYS dni są usuwane, na konto najwyżej HISTORY_LIMIT rozmów.
    history_db: Path = Path("data/historia.sqlite")
    # Magazyn studiów (programy, plany i karty przedmiotów z KRK) i pobieranie brakującej karty w trakcie odpowiedzi.
    studia_db: Path = Path("data/studia.sqlite")
    krk_on_demand: bool = True
    # Kolejka dociągania kart rocznika w tle dla list (semestr, karta osoby) — do 40 kart z pytania; domyślnie
    # wyłączona (hurtowe pobieranie części wydziałów czeka na decyzję; polecenie `studia karty-rocznikow`).
    # Narrator odpowiedzi (reports/plan-prawdziwe-ai.md, 7.3): auto — bez narratora przycisk i pojedyncze trafienie
    # pamięci szkieletów ze statusem „ok”; zawsze; nigdy (same szablony kompozytora).
    narrator: Literal["auto", "zawsze", "nigdy"] = "auto"
    # Dziennik nietrafionych wiadomości (pamięć szkieletów): data/logs/rozumienie-RRRR-MM.jsonl.
    memory_log: bool = True
    krk_backfill: bool = False
    krk_user_agent: str = ""  # pusty — nagłówek przeglądarki (studia/pobieranie.py: BROWSER_UA)
    history_days: int = 90
    history_limit: int = 200
    # Tryb WAL bazy historii (zapis nie blokuje odczytów). Włączany na serwerze, gdzie data/ leży na dysku Linuxa
    # (deploy/docker-compose.yml); na katalogu montowanym z Windows do kontenera WAL bywa zawodny.
    history_wal: bool = False
