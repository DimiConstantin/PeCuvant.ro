# La fel ca Dockerfile-ul din lab4, dar:
#  - imagine slim in loc de alpine (psycopg2 si cryptography se instaleaza direct, fara gcc)
#  - gunicorn in loc de "flask run --debug" (serverul de dezvoltare Flask nu e pentru productie)
FROM python:3.12-slim
WORKDIR /code
COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
# 2 procese worker in fiecare container; containerele (replicile) le inmulteste Swarm
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]
