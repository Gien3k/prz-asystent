# Aplikacja asystenta: API, strona i modele wyszukiwania (Etap 8). Bielik działa w osobnej usłudze llm
# (deploy/docker-compose.yml). Budowa z katalogu projektu: docker build -t prz-asystent-app .
# Obraz bazowy przypięty skrótem (Python 3.12.16, Debian trixie), a pakiety wersjami z constraints.txt: budowa na
# serwerze daje ten sam obraz co na komputerze deweloperskim. Nowszy obraz bazowy: docker pull python:3.12-slim
# i skrót z „docker image inspect --format '{{index .RepoDigests 0}}'”.
FROM python:3.12.16-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY constraints.txt ./
# PyTorch z CUDA 12.8: obsługuje kartę Turing (sm_75) na serwerze, sterownik pochodzi z hosta.
RUN pip install -c constraints.txt torch --index-url https://download.pytorch.org/whl/cu128

COPY pyproject.toml README.md ./
# Najpierw same zależności (warstwa z pamięci Dockera, dopóki nie zmieni się pyproject.toml), potem kod bez zależności:
# zmiana w src nie pobiera od nowa ok. 2 GB pakietów, w tym modelu spaCy z GitHuba (8.11.2026 GitHub zwracał 504
# i przebudowa po samej zmianie kodu się nie udała).
RUN mkdir -p src/prz_asystent && touch src/prz_asystent/__init__.py \
    && pip install -c constraints.txt . && pip uninstall -y prz-asystent && rm -rf src build
COPY src ./src
RUN pip install --no-deps .
COPY corpus ./corpus

# Dane (baza wersji, indeks wyszukiwania, kopie PDF, dziennik) i modele są montowane z serwera: ../data, ../models.
# Użytkownik bez uprawnień administratora; UID 1000 zwykle odpowiada pierwszemu użytkownikowi serwera, który
# jest właścicielem katalogów data/ i models/.
RUN useradd --uid 1000 --create-home asystent
USER asystent

EXPOSE 8000
CMD ["uvicorn", "prz_asystent.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
