import base64
import io
import json
import os
import unittest
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse
from unittest.mock import Mock, patch

import main
from models import Destination, DestinationPhoto, db

# Tests de l'API de géolocalisation et du formulaire d'ajout.
class GeocodeTests(unittest.TestCase):
    def setUp(self):
        main.app.config["TESTING"] = True
        self.client = main.app.test_client()

    @patch("routes.urlopen")
    def test_geocode_encodes_city_and_country(self, urlopen):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps([
            {
                "lat": "46.8139",
                "lon": "-71.2080",
                "display_name": "Québec, Canada"
            }
        ]).encode("utf-8")
        urlopen.return_value = response

        result = self.client.get(
            "/api/geocode?city=Qu%C3%A9bec&country=Canada"
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.get_json()["results"][0]["lat"], "46.8139")
        sent_request = urlopen.call_args.args[0]
        query = parse_qs(urlparse(sent_request.full_url).query)
        self.assertEqual(query["q"], ["Québec, Canada"])
        self.assertEqual(
            sent_request.get_header("User-agent"),
            "TravelBucketList/1.0"
        )

    @patch("routes.urlopen")
    def test_geocode_rejects_missing_city_or_country(self, urlopen):
        result = self.client.get("/api/geocode?city=Paris")

        self.assertEqual(result.status_code, 400)
        self.assertIn("error", result.get_json())
        urlopen.assert_not_called()

    @patch("routes.urlopen", side_effect=URLError("offline"))
    def test_geocode_reports_service_unavailable(self, _urlopen):
        result = self.client.get("/api/geocode?city=Paris&country=France")

        self.assertEqual(result.status_code, 502)
        self.assertIn("indisponible", result.get_json()["error"])

    def test_add_destination_form_has_predefined_colors(self):
        result = self.client.get("/add")
        html = result.get_data(as_text=True)

        self.assertEqual(result.status_code, 200)
        self.assertIn('value="#14b8a6" checked required', html)
        self.assertIn('value="#f97316"', html)
        self.assertIn("J’ai déjà visité cette destination", html)

# Tests liés à l'envoi, au stockage et à l'affichage des photos.
class PhotoUploadTests(unittest.TestCase):
    png_data = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/"
        "x8AAwMCAO+/l9sAAAAASUVORK5CYII="
    )

    def setUp(self):
        main.app.config["TESTING"] = True
        self.client = main.app.test_client()
        self.destination_id = None

    def tearDown(self):
        if self.destination_id is None:
            return

        with main.app.app_context():
            destination = db.session.get(Destination, self.destination_id)
            if destination:
                filenames = [photo.filename for photo in destination.photos]
                db.session.delete(destination)
                db.session.commit()
                upload_dir = Path(main.app.static_folder) / "uploads"
                for filename in filenames:
                    (upload_dir / filename).unlink(missing_ok=True)

    def destination_form_data(self):
        return {
            "username": "photo-test-user",
            "color": "#41cc9f",
            "city": "Paris",
            "country": "France",
            "description": "Un voyage de test",
            "latitude": "48.8566",
            "longitude": "2.3522"
        }

    def test_uploaded_photo_is_saved_and_shown_in_map_popup(self):
        form_data = self.destination_form_data()
        form_data["photos"] = [
            (io.BytesIO(self.png_data), "souvenir.png")
        ]

        result = self.client.post(
            "/add",
            data=form_data,
            content_type="multipart/form-data"
        )

        self.assertEqual(result.status_code, 302)
        with main.app.app_context():
            destination = Destination.query.order_by(
                Destination.id.desc()
            ).first()
            self.destination_id = destination.id
            photo = destination.photos[0]
            saved_path = Path(main.app.static_folder) / "uploads" / photo.filename
            self.assertTrue(saved_path.is_file())
            self.assertEqual(saved_path.read_bytes(), self.png_data)

        photo_response = self.client.get(f"/photos/{photo.filename}")
        self.assertEqual(photo_response.status_code, 200)
        self.assertEqual(photo_response.data, self.png_data)
        self.assertEqual(photo_response.mimetype, "image/png")

        map_page = self.client.get("/")
        self.assertEqual(map_page.status_code, 200)
        self.assertIn(photo.filename, map_page.get_data(as_text=True))

    def test_photo_endpoint_rejects_invalid_filename(self):
        result = self.client.get("/photos/../../main.py")

        self.assertEqual(result.status_code, 404)

    @patch("routes.read_photo", return_value=png_data)
    @patch("routes.uses_blob_storage", return_value=True)
    def test_photo_endpoint_reads_from_blob_storage(
        self, _uses_blob_storage, _read_photo
    ):
        filename = "a" * 32 + ".png"

        result = self.client.get(f"/photos/{filename}")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data, self.png_data)
        self.assertEqual(result.mimetype, "image/png")

    def test_non_image_upload_is_rejected(self):
        form_data = self.destination_form_data()
        form_data["photos"] = [
            (io.BytesIO(b"not an image"), "notes.txt")
        ]

        result = self.client.post(
            "/add",
            data=form_data,
            content_type="multipart/form-data"
        )

        self.assertEqual(result.status_code, 400)
        self.assertIn("Formats acceptés", result.get_data(as_text=True))

    @patch.dict(os.environ, {
        "AZURE_STORAGE_ACCOUNT_URL": "https://example.blob.core.windows.net",
        "AZURE_STORAGE_CONTAINER": "photos",
    })
    @patch("photo_storage._container_client")
    def test_photo_upload_uses_private_blob_storage(self, container_client):
        from photo_storage import save_photo

        save_photo(
            "a" * 32 + ".png",
            io.BytesIO(self.png_data),
        )

        container_client.return_value.upload_blob.assert_called_once()
        upload = container_client.return_value.upload_blob.call_args.kwargs
        self.assertEqual(upload["name"], "a" * 32 + ".png")
        self.assertFalse(upload["overwrite"])
        self.assertEqual(upload["content_settings"].content_type, "image/png")

# Tests de la page d'accueil et de la carte interactive.
class IndexTests(unittest.TestCase):
    def setUp(self):
        main.app.config["TESTING"] = True
        self.client = main.app.test_client()

    def test_destination_without_coordinates_does_not_break_map_script(self):
        with main.app.app_context():
            destination = Destination(
                username="Test",
                color="#14b8a6",
                city="Ville sans coordonnées",
                country="France"
            )
            db.session.add(destination)
            db.session.commit()
            destination_id = destination.id

        try:
            result = self.client.get("/")
            html = result.get_data(as_text=True)

            self.assertEqual(result.status_code, 200)
            self.assertIn("Ville sans coordonnées", html)
            self.assertNotIn("[None, None]", html)
        finally:
            with main.app.app_context():
                destination = db.session.get(Destination, destination_id)
                if destination:
                    db.session.delete(destination)
                    db.session.commit()

    def test_world_maps_do_not_repeat_or_pan_outside_bounds(self):
        for path in ("/", "/add"):
            with self.subTest(path=path):
                result = self.client.get(path)
                html = result.get_data(as_text=True)

                self.assertEqual(result.status_code, 200)
                self.assertIn("noWrap: true", html)
                self.assertIn("maxBoundsViscosity: 1", html)
                self.assertIn("minZoom: 2", html)
                self.assertIn("maxZoom: 18", html)

# Tests des règles de validation lors de la création d'une destination.
class DestinationValidationTests(unittest.TestCase):
    def setUp(self):
        main.app.config["TESTING"] = True
        self.client = main.app.test_client()

    def test_add_requires_valid_coordinates(self):
        result = self.client.post("/add", data={
            "username": "Test",
            "color": "#14b8a6",
            "city": "Paris",
            "country": "France",
            "description": "",
            "latitude": "",
            "longitude": ""
        })

        self.assertEqual(result.status_code, 400)
        self.assertIn(
            "Recherchez d’abord la ville",
            result.get_data(as_text=True)
        )

    def test_new_destination_can_be_marked_as_visited(self):
        with main.app.app_context():
            used_colors = {
                destination.color.lower()
                for destination in Destination.query.all()
            }
        color = next(
            candidate for candidate in ("#52a9d8", "#9c6ade", "#ff8c42")
            if candidate not in used_colors
        )
        destination_id = None

        try:
            result = self.client.post("/add", data={
                "username": "visited-at-creation-test",
                "color": color,
                "city": "Ville déjà visitée",
                "country": "France",
                "description": "",
                "latitude": "48.1",
                "longitude": "2.1",
                "visited": "true"
            })

            self.assertEqual(result.status_code, 302)
            with main.app.app_context():
                destination = Destination.query.filter_by(
                    city="Ville déjà visitée"
                ).one()
                destination_id = destination.id
                self.assertTrue(destination.visited)
        finally:
            if destination_id is not None:
                with main.app.app_context():
                    destination = db.session.get(Destination, destination_id)
                    if destination:
                        db.session.delete(destination)
                        db.session.commit()

# Tests des fonctionnalités de modification et suppression.
class EditDestinationTests(unittest.TestCase):
    def setUp(self):
        main.app.config["TESTING"] = True
        self.client = main.app.test_client()
        with main.app.app_context():
            destination = Destination(
                username="Voyageur",
                color="#3b82f6",
                city="Rome",
                country="Italie",
                latitude=41.9,
                longitude=12.5
            )
            db.session.add(destination)
            db.session.commit()
            self.destination_id = destination.id
            self.destination_ids = [destination.id]

    def tearDown(self):
        with main.app.app_context():
            for destination_id in self.destination_ids:
                destination = db.session.get(Destination, destination_id)
                if destination:
                    db.session.delete(destination)
            db.session.commit()

    def test_edit_updates_destination_and_visited_marker(self):
        edit_url = f"/edit/{self.destination_id}"
        edit_page = self.client.get(edit_url)
        self.assertEqual(edit_page.status_code, 200)
        self.assertIn('value="Rome"', edit_page.get_data(as_text=True))
        self.assertIn(
            f'action="/delete/{self.destination_id}"',
            edit_page.get_data(as_text=True)
        )

        result = self.client.post(edit_url, data={
            "username": "Voyageur",
            "color": "#3b82f6",
            "city": "Florence",
            "country": "Italie",
            "description": "Un futur voyage",
            "latitude": "43.7696",
            "longitude": "11.2558",
            "visited": "true"
        })

        self.assertEqual(result.status_code, 302)
        with main.app.app_context():
            destination = db.session.get(Destination, self.destination_id)
            self.assertEqual(destination.city, "Florence")
            self.assertTrue(destination.visited)

            planned_destination = Destination(
                username="Autre voyageur",
                color="#f97316",
                city="Madrid",
                country="Espagne",
                latitude=40.4168,
                longitude=-3.7038,
                visited=False
            )
            db.session.add(planned_destination)
            db.session.commit()
            self.destination_ids.append(planned_destination.id)

        index_page = self.client.get("/")
        html = index_page.get_data(as_text=True)
        self.assertIn('data-visited="true"', html)
        self.assertIn('color: "#b8860b"', html)
        self.assertIn('color: "#343a40"', html)
        self.assertIn('fillColor: "#3b82f6"', html)
        self.assertIn('value="visited"', html)
        self.assertIn('value="planned"', html)

    def test_delete_removes_destination_and_its_photo(self):
        filename = f"delete-test-{self.destination_id}.jpg"
        upload_path = Path(main.app.static_folder) / "uploads" / filename
        upload_path.parent.mkdir(parents=True, exist_ok=True)
        upload_path.write_bytes(b"test photo")
        try:
            with main.app.app_context():
                destination = db.session.get(Destination, self.destination_id)
                destination.photos.append(DestinationPhoto(filename=filename))
                db.session.commit()

            result = self.client.post(f"/delete/{self.destination_id}")

            self.assertEqual(result.status_code, 302)
            self.assertEqual(result.location, "/")
            self.assertFalse(upload_path.exists())
            with main.app.app_context():
                self.assertIsNone(
                    db.session.get(Destination, self.destination_id)
                )
                self.assertEqual(
                    DestinationPhoto.query.filter_by(filename=filename).count(),
                    0
                )
        finally:
            upload_path.unlink(missing_ok=True)

    def test_existing_pseudo_cannot_change_its_color_when_editing(self):
        result = self.client.post(f"/edit/{self.destination_id}", data={
            "username": "Voyageur",
            "color": "#abcdef",
            "city": "Rome",
            "country": "Italie",
            "description": "",
            "latitude": "41.9",
            "longitude": "12.5"
        })

        self.assertEqual(result.status_code, 400)
        self.assertIn(
            "doit conserver sa couleur",
            result.get_data(as_text=True)
        )

    def test_city_search_is_scheduled_automatically(self):
        result = self.client.get("/add")
        html = result.get_data(as_text=True)

        self.assertEqual(result.status_code, 200)
        self.assertNotIn('id="search-btn"', html)
        self.assertIn("scheduleCitySearch", html)
        self.assertIn("1000", html)

# Tests des règles d'attribution des couleurs aux utilisateurs.
class ColorOwnershipTests(unittest.TestCase):
    def setUp(self):
        main.app.config["TESTING"] = True
        self.client = main.app.test_client()
        self.owner = "color-owner-test"
        self.destination_ids = []
        with main.app.app_context():
            destination = Destination(
                username=self.owner,
                color="#123456",
                city="Couleur réservée",
                country="France",
                latitude=48.0,
                longitude=2.0
            )
            db.session.add(destination)
            db.session.commit()
            self.destination_ids.append(destination.id)

    def tearDown(self):
        with main.app.app_context():
            for destination_id in self.destination_ids:
                destination = db.session.get(Destination, destination_id)
                if destination:
                    db.session.delete(destination)
            db.session.commit()

    def form_data(self, username, color, city):
        return {
            "username": username,
            "color": color,
            "city": city,
            "country": "France",
            "description": "",
            "latitude": "48.1",
            "longitude": "2.1"
        }

    def test_color_cannot_be_reused_by_another_username(self):
        result = self.client.post(
            "/add",
            data=self.form_data("another-pseudo", "#123456", "Autre ville")
        )

        self.assertEqual(result.status_code, 400)
        self.assertIn(
            "déjà utilisée",
            result.get_data(as_text=True)
        )

    def test_owner_can_reuse_only_the_assigned_color(self):
        result = self.client.post(
            "/add",
            data=self.form_data(self.owner, "#123456", "Deuxième ville")
        )
        self.assertEqual(result.status_code, 302)

        custom_result = self.client.post(
            "/add",
            data=self.form_data(self.owner, "#abcdef", "Troisième ville")
        )
        self.assertEqual(custom_result.status_code, 400)
        self.assertIn(
            "doit conserver sa couleur",
            custom_result.get_data(as_text=True)
        )

        with main.app.app_context():
            destinations = Destination.query.filter_by(
                username=self.owner
            ).all()
            self.destination_ids.extend(
                destination.id for destination in destinations
                if destination.id not in self.destination_ids
            )
            self.assertEqual(
                {destination.color for destination in destinations},
                {"#123456"}
            )

    def test_new_username_can_claim_an_unused_custom_color(self):
        result = self.client.post(
            "/add",
            data=self.form_data("custom-color-owner", "#abcdef", "Ville custom")
        )
        self.assertEqual(result.status_code, 302)

        with main.app.app_context():
            destination = Destination.query.filter_by(
                city="Ville custom"
            ).one()
            self.destination_ids.append(destination.id)

    def test_index_lists_pseudos_for_filtering(self):
        result = self.client.get("/")
        html = result.get_data(as_text=True)

        self.assertEqual(result.status_code, 200)
        self.assertIn('id="username-filter"', html)
        self.assertIn('value="color-owner-test"', html)
        self.assertIn('data-username="color-owner-test"', html)

# Nettoyage des ressources utilisées après l'exécution des tests.
def tearDownModule():
    with main.app.app_context():
        db.session.remove()
        db.engine.dispose()


if __name__ == "__main__":
    unittest.main()