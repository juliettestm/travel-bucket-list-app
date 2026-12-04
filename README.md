# Carnet de voyage collectif

Application web Flask permettant à plusieurs personnes de partager leurs idées de voyage. Les destinations sont affichées sur une carte interactive avec leur auteur, leur couleur, leur description et leurs photos.

## Fonctionnalités

- Consulter les destinations sur une carte et filtrer celles qui ont déjà été visitées.
- Ajouter, modifier et supprimer une destination.
- Associer un pseudo et une couleur aux destinations.
- Rechercher les coordonnées d’une ville à partir de son nom et de son pays.
- Ajouter jusqu’à cinq photos JPEG, PNG, GIF ou WebP par destination (5 Mo maximum par photo).

La carte, les tuiles cartographiques et la recherche de villes nécessitent une connexion Internet. La recherche utilise le service Nominatim.

## Tester l’application en local

Cette procédure sert uniquement au développement et aux tests locaux. Elle ne déploie pas l’application sur Azure ; le déploiement Azure sera réalisé séparément.

### Prérequis

- Docker Desktop installé et démarré.

Python et PostgreSQL ne doivent pas être installés localement : Docker Compose démarre les services nécessaires.

Depuis le dossier du projet, lancez :

```powershell
docker compose up --build --detach
```

Ouvrez ensuite <http://localhost:5000>.

Docker Compose démarre l’application Flask avec Gunicorn et une base PostgreSQL. La base utilise le volume Docker `postgres_data` afin que ses données restent disponibles après l’arrêt des conteneurs.

Pour arrêter l’application :

```powershell
docker compose down
```

Pour arrêter les conteneurs et supprimer également le volume de la base (et donc les données locales) :

```powershell
docker compose down --volumes
```

## Configuration

L’application requiert les variables d’environnement suivantes :

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Clé utilisée par Flask pour sécuriser les sessions. |
| `DATABASE_URL` | URL de connexion PostgreSQL. |

Docker Compose définit des valeurs adaptées au développement local. Ne réutilisez pas ces valeurs par défaut dans un environnement partagé ou de production.

Par défaut, les photos sont enregistrées dans `static/uploads`. Pour utiliser Azure Blob Storage, définissez `AZURE_STORAGE_ACCOUNT_URL` et `AZURE_STORAGE_CONTAINER`. L’application s’authentifie alors avec `DefaultAzureCredential` et enregistre les photos dans le conteneur configuré. `AZURE_CLIENT_ID` est facultative et permet de préciser l’identité managée à utiliser.

## Tests

Avec les conteneurs démarrés, exécutez :

```powershell
docker compose exec app python -m unittest discover -s tests -p test_app.py
```

Les tests vérifient notamment les pages et formulaires, la recherche de coordonnées, ainsi que l’envoi, la lecture et la validation des photos.

## Intégration continue

Le workflow [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) s’exécute lors d’un `push` ou d’une pull request. Il construit et démarre les conteneurs, attend que l’application réponde, lance les tests, puis arrête les conteneurs et supprime le volume temporaire du job. Ce workflow valide l’application ; il ne réalise pas de déploiement.

## Fichiers du projet

| Fichier | Fonction |
| --- | --- |
| `.dockerignore` | Exclut les fichiers qui ne doivent pas être envoyés au moteur Docker lors de la construction de l’image. |
| `.github/workflows/ci.yml` | Définit la CI GitHub Actions : démarrage des conteneurs, vérification de disponibilité et exécution des tests. |
| `docker-compose.yml` | Configure les conteneurs de l’application et de PostgreSQL pour les tests locaux. |
| `Dockerfile` | Construit l’image Python de l’application et la démarre avec Gunicorn. |
| `main.py` | Crée et configure l’application Flask, la connexion PostgreSQL et les tables SQLAlchemy. |
| `models.py` | Définit les modèles de données des destinations et de leurs photos. |
| `photo_storage.py` | Enregistre, lit et supprime les photos en stockage local ou dans Azure Blob Storage si celui-ci est configuré. |
| `README.md` | Présente l’application, son fonctionnement, les tests locaux et les fichiers du projet. |
| `requirements.txt` | Liste les bibliothèques Python utilisées par l’application. |
| `routes.py` | Implémente les pages et actions de l’application : destinations, photos et recherche de coordonnées. |
| `static/css/style.css` | Contient les styles visuels de l’application. |
| `templates/add_destination.html` | Affiche le formulaire d’ajout et de modification d’une destination. |
| `templates/base.html` | Définit la structure commune des pages, dont l’en-tête, la navigation et le pied de page. |
| `templates/index.html` | Affiche la page d’accueil et la carte des destinations. |
| `tests/test_app.py` | Contient les tests automatisés des routes, formulaires, photos et fonctions associées. |
