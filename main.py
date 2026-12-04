import os

from flask import Flask
from models import db

"""
Point d'entrée principal de l'application Travel Bucket List.

Ce fichier configure l'application Flask, initialise la
connexion à la base de données PostgreSQL, charge les
variables d'environnement nécessaires au fonctionnement
de l'application et enregistre les routes permettant
de gérer les différentes fonctionnalités du site.
"""

app = Flask(__name__)

secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    raise RuntimeError("SECRET_KEY doit être défini.")
app.config["SECRET_KEY"] = secret_key

database_url = os.environ.get("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL doit être défini pour PostgreSQL.")

if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://", "postgresql+psycopg://", 1
    )
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
elif not database_url.startswith("postgresql+psycopg://"):
    raise RuntimeError(
        "DATABASE_URL doit utiliser PostgreSQL avec le pilote psycopg."
    )
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 26 * 1024 * 1024

db.init_app(app)

with app.app_context():
    db.create_all()

from routes import *

if __name__ == "__main__":
    app.run(debug=True)