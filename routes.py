import json
import re
import secrets
from io import BytesIO
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from azure.core.exceptions import AzureError, ResourceNotFoundError
from flask import (
    abort,
    current_app,
    jsonify,
    render_template,
    request,
    redirect,
    send_file,
    send_from_directory,
)
from main import app
from models import db, Destination, DestinationPhoto
from photo_storage import (
    delete_photo,
    photo_content_type,
    read_photo,
    save_photo,
    uses_blob_storage,
)
from sqlalchemy.exc import SQLAlchemyError

"""
Gestion des routes et des fonctionnalités de l'application Travel Bucket List.

Ce fichier contient l'ensemble de la logique métier de l'application :
- affichage des destinations ;
- ajout, modification et suppression des voyages ;
- gestion des photos ;
- recherche géographique des villes ;
- affichage des images ;
- validation des données utilisateur ;
- attribution des couleurs aux utilisateurs ;
- interaction avec la base de données et Azure Blob Storage.

Il assure la communication entre l'interface utilisateur, le stockage des données et les
services externes utilisés par le projet.
"""

MAX_PHOTOS = 5
MAX_PHOTO_SIZE = 5 * 1024 * 1024

# Vérifie et valide les photos envoyées par l'utilisateur.
def _read_uploaded_photos():

    uploads = [
        photo for photo in request.files.getlist("photos")
        if photo.filename
    ]

    if len(uploads) > MAX_PHOTOS:
        return None, f"Vous pouvez ajouter jusqu’à {MAX_PHOTOS} photos."

    validated_uploads = []
    for photo in uploads:
        photo.stream.seek(0, 2)
        size = photo.stream.tell()
        photo.stream.seek(0)

        if size > MAX_PHOTO_SIZE:
            return None, "Chaque photo doit faire 5 Mo maximum."

        header = photo.stream.read(12)
        photo.stream.seek(0)

        if header.startswith(b"\x89PNG\r\n\x1a\n"):
            extension = ".png"
        elif header.startswith(b"\xff\xd8\xff"):
            extension = ".jpg"
        elif header[:6] in (b"GIF87a", b"GIF89a"):
            extension = ".gif"
        elif header[:4] == b"RIFF" and header[8:12] == b"WEBP":
            extension = ".webp"
        else:
            return None, "Formats acceptés : JPEG, PNG, GIF et WebP."

        validated_uploads.append((photo, extension))

    return validated_uploads, None

# Normalise un pseudo afin de faciliter les comparaisons.
def _username_key(username):
    return username.strip().lower()

# Génère la liste des pseudos disponibles pour les formulaires.
def _username_options(destinations):
    usernames = {}
    for destination in destinations:
        key = _username_key(destination.username)
        usernames.setdefault(key, destination.username.strip())

    return sorted(usernames.items(), key=lambda item: item[1].lower())

# Associe chaque pseudo à sa couleur unique.
def _username_colors(destinations):
    colors = {}
    for destination in sorted(destinations, key=lambda item: item.id):
        key = _username_key(destination.username)
        colors.setdefault(key, destination.color.lower())

    return colors

# Affiche le formulaire d'ajout ou de modification d'une destination.
def _render_destination_form(destination=None, error=None, status=200):
    destinations = Destination.query.order_by(Destination.id).all()
    color_owners = {}
    for existing in destinations:
        color = existing.color.lower()
        owners = color_owners.setdefault(color, set())
        owners.add(_username_key(existing.username))

    context = {
        "destination": destination,
        "error": error,
        "color_owners": {
            color: sorted(owners)
            for color, owners in color_owners.items()
        },
        "usernames": _username_options(destinations),
        "username_colors": _username_colors(destinations)
    }
    return render_template("add_destination.html", **context), status

# Vérifie qu'une couleur est correctement attribuée à un seul pseudo.
def _validate_color_assignment(username, color, destination_id=None):
    username = username.strip()
    color = color.strip().lower()

    if not username:
        return "Le pseudo est obligatoire."

    if not re.fullmatch(r"#[0-9a-f]{6}", color):
        return "Choisissez une couleur valide."

    destinations = Destination.query.order_by(Destination.id).all()
    username_key = _username_key(username)
    assigned_color = _username_colors(destinations).get(username_key)
    if assigned_color and assigned_color != color:
        return (
            f"Le pseudo « {username} » doit conserver sa couleur "
            f"{assigned_color}."
        )

    for destination in destinations:
        if destination.id == destination_id or destination.color.lower() != color:
            continue
        if _username_key(destination.username) != username_key:
            return (
                f"Cette couleur est déjà utilisée par le pseudo "
                f"« {destination.username} ». Choisissez-en une autre."
            )

    return None

# Récupère et valide les coordonnées géographiques du formulaire.
def _read_coordinates():

    try:
        latitude = float(request.form.get("latitude", ""))
        longitude = float(request.form.get("longitude", ""))
    except (TypeError, ValueError):
        return None, None, "Recherchez d’abord la ville pour obtenir ses coordonnées."

    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None, None, "Les coordonnées de la ville sont invalides."

    return latitude, longitude, None

# Enregistre une destination et ses éventuelles photos.
def _save_destination(destination, uploads):

    db.session.add(destination)
    db.session.flush()

    saved_filenames = []

    try:
        for photo, extension in uploads:
            filename = f"{secrets.token_hex(16)}{extension}"
            save_photo(filename, photo.stream)
            saved_filenames.append(filename)
            destination.photos.append(
                DestinationPhoto(filename=filename)
            )

        db.session.commit()
    except (OSError, AzureError):
        db.session.rollback()
        _cleanup_saved_photos(saved_filenames)
        return _render_destination_form(
            destination=destination,
            error="Impossible d’enregistrer les photos. Réessayez.",
            status=500
        )
    except SQLAlchemyError:
        db.session.rollback()
        _cleanup_saved_photos(saved_filenames)
        raise

    return redirect("/")

# Supprime les photos enregistrées en cas d'erreur lors de l'enregistrement.
def _cleanup_saved_photos(filenames):
    for filename in filenames:
        try:
            delete_photo(filename)
        except (OSError, AzureError):
            current_app.logger.exception(
                "Impossible de supprimer la photo %s après l’échec "
                "de l’enregistrement.",
                filename,
            )

# Affiche la page d'accueil et la liste des destinations.
@app.route("/")
def home():

    destinations = Destination.query.all()

    return render_template(
        "index.html",
        destinations=destinations,
        usernames=_username_options(destinations)
    )

# Permet d'ajouter une nouvelle destination.
@app.route("/add", methods=["GET", "POST"])
def add_destination():

    if request.method == "POST":
        uploads, error = _read_uploaded_photos()
        if error:
            return _render_destination_form(error=error, status=400)

        latitude, longitude, error = _read_coordinates()
        if error:
            return _render_destination_form(error=error, status=400)

        username = request.form.get("username", "").strip()
        color = request.form.get("color", "").strip().lower()
        error = _validate_color_assignment(username, color)
        if error:
            return _render_destination_form(error=error, status=400)

        destination = Destination(
            username=username,
            color=color,
            city=request.form["city"],
            country=request.form["country"],
            description=request.form.get("description", ""),
            latitude=latitude,
            longitude=longitude,
            visited=request.form.get("visited") == "true"
        )

        return _save_destination(destination, uploads)

    return _render_destination_form()

# Affiche une photo enregistrée localement ou sur Azure Blob Storage.
@app.route("/photos/<filename>")
def photo_file(filename):
    if not re.fullmatch(r"[a-f0-9]{32}\.(jpg|png|gif|webp)", filename):
        abort(404)

    if uses_blob_storage():
        try:
            photo_data = read_photo(filename)
        except ResourceNotFoundError:
            abort(404)

        return send_file(
            BytesIO(photo_data),
            mimetype=photo_content_type(filename),
            download_name=filename,
            max_age=3600,
        )

    return send_from_directory(
        Path(app.static_folder) / "uploads",
        filename,
        max_age=3600,
    )

# Permet de modifier une destination existante.
@app.route("/edit/<int:destination_id>", methods=["GET", "POST"])
def edit_destination(destination_id):

    destination = Destination.query.get_or_404(destination_id)

    if request.method == "POST":
        uploads, error = _read_uploaded_photos()
        if error:
            return _render_destination_form(
                destination=destination,
                error=error,
                status=400
            )

        if len(destination.photos) + len(uploads) > MAX_PHOTOS:
            return _render_destination_form(
                destination=destination,
                error=f"Cette destination ne peut contenir que {MAX_PHOTOS} photos au total.",
                status=400
            )

        latitude, longitude, error = _read_coordinates()
        if error:
            return _render_destination_form(
                destination=destination,
                error=error,
                status=400
            )

        username = request.form.get("username", "").strip()
        color = request.form.get("color", "").strip().lower()
        error = _validate_color_assignment(
            username,
            color,
            destination_id=destination.id
        )
        if error:
            return _render_destination_form(
                destination=destination,
                error=error,
                status=400
            )

        destination.username = username
        destination.color = color
        destination.city = request.form["city"]
        destination.country = request.form["country"]
        destination.description = request.form.get("description", "")
        destination.latitude = latitude
        destination.longitude = longitude
        destination.visited = request.form.get("visited") == "true"

        return _save_destination(destination, uploads)

    return _render_destination_form(destination=destination)

# Supprime une destination ainsi que ses photos associées.
@app.route("/delete/<int:destination_id>", methods=["POST"])
def delete_destination(destination_id):

    destination = Destination.query.get_or_404(destination_id)
    photo_filenames = [photo.filename for photo in destination.photos]

    db.session.delete(destination)
    db.session.commit()

    for filename in photo_filenames:
        delete_photo(filename)

    return redirect("/")

# Recherche les coordonnées d'une ville via l'API Nominatim.
@app.route("/api/geocode")
def geocode():

    city = request.args.get("city", "").strip()
    country = request.args.get("country", "").strip()

    if not city or not country:
        return jsonify(error="Indiquez une ville et un pays."), 400

    query = urlencode({
        "q": f"{city}, {country}",
        "format": "jsonv2",
        "limit": 1
    })
    geocoding_request = Request(
        f"https://nominatim.openstreetmap.org/search?{query}",
        headers={"User-Agent": "TravelBucketList/1.0"}
    )

    try:
        with urlopen(geocoding_request, timeout=10) as response:
            results = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError):
        return jsonify(
            error="Le service de recherche est momentanément indisponible."
        ), 502

    return jsonify(results=results)

# Marque une destination comme déjà visitée.
@app.route("/visited/<int:id>")
def visited(id):

    destination = Destination.query.get_or_404(id)

    destination.visited = True

    db.session.commit()

    return redirect("/")