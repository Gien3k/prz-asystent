#!/usr/bin/env bash
# Sprawdza, czy serwer jest gotowy do uruchomienia lokalnego Bielika (Etap 10 planu).
# Uruchom na serwerze z katalogu projektu:  bash scripts/server_check.sh > server_check.txt 2>&1
set -u

section() { printf '\n== %s ==\n' "$1"; }

section "System"
uname -srm
head -n 2 /etc/os-release

section "Karta graficzna"
nvidia-smi --query-gpu=name,compute_cap,memory.total,memory.used,driver_version --format=csv
nvidia-smi | head -n 4

section "Procesy na karcie"
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv

section "Docker"
docker --version
docker compose version

section "GPU w kontenerze (NVIDIA Container Toolkit)"
docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name --format=csv,noheader

section "Pamięć RAM"
free -h

section "Dysk w katalogu projektu"
df -h .

section "Dostęp do sieci"
for url in https://huggingface.co https://ghcr.io/v2/ https://bip.prz.edu.pl; do
  curl -sS -o /dev/null -m 15 -w "$url -> HTTP %{http_code}\n" "$url"
done

section "Progi (Etap 10)"
# Bielik Q6_K z kontekstem 24k ≈ 14,5 GB, Q8_0 z 16k ≈ 16,4 GB; modele wyszukiwania w aplikacji ok. 2 GB.
# Turing (Quadro RTX 8000) ma compute capability 7.5: bez BF16, więc modele wyszukiwania działają w FP16.
gpu_free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -n 1 | tr -d ' ')
gpu_cap=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -n 1 | tr -d ' ')
driver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n 1 | tr -d ' ')
disk_free=$(df -BG --output=avail . | tail -n 1 | tr -dc '0-9')
verdict() { if [ "$2" -ge "$3" ]; then echo "OK    $1: $4"; else echo "UWAGA $1: $4 (potrzeba $5)"; fi; }
verdict "wolna pamięć karty" "${gpu_free:-0}" 17000 "${gpu_free:-?} MiB" "≥ 17000 MiB dla Q8_0 + 16k; ≥ 15000 MiB dla Q6_K + 24k"
verdict "compute capability" "$(echo "${gpu_cap:-0}" | tr -d '.')" 75 "${gpu_cap:-?}" "≥ 7.5"
# Obraz llama.cpp (deploy/docker-compose.yml, b11804) ma dla Turinga kod PTX z CUDA 12.8: kompiluje go sterownik,
# więc musi znać tę wersję PTX (zgodność wsteczna CUDA 12.x tu nie wystarcza).
verdict "sterownik NVIDIA" "${driver%%.*}" 570 "${driver:-?}" "≥ 570 (CUDA 12.8; inaczej starszy obraz llama.cpp)"
verdict "wolne miejsce na dysku" "${disk_free:-0}" 30 "${disk_free:-?} GB" "≥ 30 GB (GGUF 9–12 GB, modele wyszukiwania ok. 3 GB, obrazy)"
