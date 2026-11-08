#!/usr/bin/env bash
# Pobiera modele wyszukiwania aplikacji (embeddingi, reranker, weryfikator odmów) do ../models przez kontener app,
# sprawdza, że wczytują się bez sieci, i dopiero wtedy wpisuje HF_HUB_OFFLINE=1 do deploy/.env (Etap 10): aplikacja
# nie łączy się już z Hugging Face przy starcie. Plik GGUF Bielika pobiera się osobno (README).
#
# Uruchom na serwerze z katalogu projektu:  bash scripts/pobierz_modele.sh
# Potem:                                   cd deploy && docker compose up -d
# Zmiana modeli wyszukiwania: ustaw HF_HUB_OFFLINE=0 w deploy/.env i uruchom skrypt ponownie.
set -euo pipefail
cd "$(dirname "$0")/../deploy"

# Kontener app bez usługi llm (--no-deps); zmienna z -e zastępuje HF_HUB_OFFLINE z docker-compose.yml.
check() { docker compose run --rm --no-deps -e HF_HUB_OFFLINE="$1" app python -m prz_asystent.retrieval modele; }

echo "== Modele wyszukiwania: pobranie brakujących (z siecią)"
check 0
echo "== Ten sam test bez sieci (HF_HUB_OFFLINE=1)"
if ! check 1; then
  echo "Modele nie wczytują się bez sieci: HF_HUB_OFFLINE zostaje wyłączony (deploy/.env bez zmian)." >&2
  exit 1
fi

touch .env
if grep -q '^HF_HUB_OFFLINE=' .env; then
  sed -i 's/^HF_HUB_OFFLINE=.*/HF_HUB_OFFLINE=1/' .env
else
  echo 'HF_HUB_OFFLINE=1' >> .env
fi
echo "Wpisano HF_HUB_OFFLINE=1 do deploy/.env. Zastosowanie: docker compose up -d app"
