from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

"""
Modèles de données de l'application Travel Bucket List.

Ce fichier définit les tables de la base de données :
- Destination : informations sur les voyages et leurs coordonnées.
- DestinationPhoto : photos associées aux destinations.

Les modèles sont gérés par SQLAlchemy et stockés dans PostgreSQL.
"""

db = SQLAlchemy()

class Destination(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(50), nullable=False)

    color = db.Column(db.String(20), nullable=False)

    city = db.Column(db.String(100), nullable=False)

    country = db.Column(db.String(100), nullable=False)

    description = db.Column(db.Text)

    latitude = db.Column(db.Float)

    longitude = db.Column(db.Float)

    visited = db.Column(db.Boolean, default=False)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    photos = db.relationship(
        "DestinationPhoto",
        backref="destination",
        cascade="all, delete-orphan"
    )


class DestinationPhoto(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    destination_id = db.Column(
        db.Integer,
        db.ForeignKey("destination.id"),
        nullable=False
    )

    filename = db.Column(db.String(100), nullable=False)