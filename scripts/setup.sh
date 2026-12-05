#!/bin/bash
# Porneste proiectul PeCuvant.ro in Docker Swarm.
# Rulare: ./scripts/setup.sh

set -e                    # se opreste la prima comanda care da eroare
cd "$(dirname "$0")/.."   # trece in folderul proiectului, de oriunde ai rula scriptul

# 1. Porneste Docker Swarm. Daca e deja pornit, afiseaza o eroare pe care o ignoram.
docker swarm init || true

# 2. Construieste imaginile serviciilor proprii.
#    Decomenteaza linia unui serviciu cand are Dockerfile.
docker build -t pecuvant/loan-service ./loan-service
# docker build -t pecuvant/frontend ./frontend
# docker build -t pecuvant/transaction-service ./transaction-service
# docker build -t pecuvant/notification-service ./notification-service

# 3. Porneste (sau actualizeaza) stack-ul
docker stack deploy -c docker-stack.yml pecuvant

# 4. Arata starea serviciilor
docker stack services pecuvant