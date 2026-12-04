# Dockerfile de l'application Travel Bucket List.
# Ce fichier permet de construire l'image Docker de l'application,
# d'installer les dépendances Python, de configurer l'environnement
# d'exécution et de lancer le serveur web Flask via Gunicorn.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN mkdir -p /app/static/uploads \
    && adduser --disabled-password --gecos "" app \
    && chown -R app:app /app

COPY --chown=app:app . .

USER app

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "main:app"]