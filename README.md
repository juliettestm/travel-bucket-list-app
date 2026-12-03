# Carnet de voyage collectif

Application web Flask permettant de partager des destinations, de les afficher sur une carte et d’ajouter jusqu’à cinq photos par destination.

## Fonctionnalités

- Afficher, ajouter, modifier et supprimer des destinations.
- Marquer une destination comme visitée et filtrer les résultats.
- Visualiser les destinations sur une carte Leaflet.
- Rechercher les coordonnées d’une ville avec Nominatim.
- Ajouter jusqu’à cinq photos JPEG, PNG, GIF ou WebP par destination.

La carte et la recherche de villes nécessitent une connexion Internet.

## Prérequis

- Docker Desktop installé et démarré.

Python, pip et PostgreSQL n’ont pas besoin d’être installés sur l’ordinateur : ils sont utilisés dans les conteneurs Docker.

## Lancer l’application en local avec Docker

Depuis PowerShell, placez-vous dans le dossier `travel-bucket-list-app`, puis lancez :

```powershell
docker compose up --build
```

Au premier lancement, Docker construit l’image de l’application et télécharge l’image PostgreSQL. Ouvrez ensuite <http://localhost:5000>.

Compose démarre deux services :

- `app` : l’application Flask exécutée avec Gunicorn;
- `db` : PostgreSQL, utilisé pour enregistrer les destinations et leurs informations.

L’application exige `DATABASE_URL` et `SECRET_KEY`. La configuration Compose fournit ces variables automatiquement. La valeur de `SECRET_KEY` et les identifiants par défaut de Compose sont réservés au développement local : ne les réutilisez pas sur Azure.

### Arrêter et conserver la base

Dans le terminal où Compose tourne, faites `Ctrl+C`, ou utilisez :

```powershell
docker compose down
```

La base PostgreSQL reste conservée dans le volume Docker `postgres_data` lors de l’arrêt et du redémarrage.

**Attention :** cette commande supprime aussi les données PostgreSQL :

```powershell
docker compose down -v
```

### Tests

Avec les conteneurs démarrés, lancez les tests dans le conteneur de l’application :

```powershell
docker compose exec app python -m unittest discover -s tests -p test_app.py
```

## Intégration continue (CI)

Le workflow [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) s’exécute automatiquement à chaque `push` et à chaque pull request GitHub. Il :

1. construit l’image Docker et démarre l’application avec PostgreSQL via Docker Compose;
2. attend que l’application réponde;
3. exécute les tests automatisés;
4. arrête les conteneurs et supprime le volume temporaire du job, même si les tests échouent.

Le résultat et les journaux de chaque exécution sont consultables dans l’onglet **Actions** du dépôt GitHub. Cette CI vérifie le code, mais ne déploie pas encore l’application sur Azure.

## Données et stockage des photos

Les données de voyage sont enregistrées dans PostgreSQL. En local, son volume persistant est `postgres_data`; il est géré par Docker et n’est pas un dossier de base de données dans le projet.

En local, les photos sont enregistrées dans `static/uploads`. Pour utiliser Azure Blob Storage, définissez `AZURE_STORAGE_ACCOUNT_URL` et `AZURE_STORAGE_CONTAINER`; l’application s’authentifie alors avec `DefaultAzureCredential`. Sur Azure Container Apps, Terraform fournit l’identité managée et son rôle Blob Data Contributor. Le conteneur Blob reste privé : l’application sert les photos via sa route `/photos/<nom>`. Sans l’URL du compte Storage, le stockage local est utilisé, ce qui convient aux tests Docker mais n’est pas persistant après recréation du conteneur.

## Fichiers principaux du projet

| Fichier | Rôle |
| --- | --- |
| `Dockerfile` | Construit l’image de l’application Python et la démarre avec Gunicorn. |
| `docker-compose.yml` | Lance l’application et PostgreSQL, attend que la base soit prête et monte le volume persistant. |
| `requirements.txt` | Déclare Flask, Flask-SQLAlchemy, Gunicorn, Psycopg et les SDK Azure Identity/Blob Storage. |
| `main.py` | Configure la connexion PostgreSQL via `DATABASE_URL` et initialise les tables. |
| `.dockerignore` | Exclut notamment les environnements Python locaux et les données locales du contexte de construction. |
| `.github/workflows/ci.yml` | Construit l’application Docker et lance les tests avec PostgreSQL sur chaque push et pull request. |
| `models.py` | Décrit les modèles de données des destinations et de leurs photos. |
| `routes.py` | Gère les pages, les destinations et les téléversements de photos. |
| `photo_storage.py` | Utilise le stockage local en développement et Azure Blob Storage lorsqu’il est configuré. |
| `tests/test_app.py` | Contient les tests automatisés de l’application. |

## Déploiement Azure

L’application est déployée sur Azure Container Apps avec une entrée HTTPS publique :

<https://travel-bucket-list-app.graymeadow-08b515f9.francecentral.azurecontainerapps.io>

L’infrastructure est gérée avec Terraform dans le dépôt `travel-bucket-list-infra`. Les services utilisés par l’application sont :

- **PostgreSQL Flexible Server** : base de données privée. L’application reçoit sa connexion dans la variable `DATABASE_URL`.
- **Azure Blob Storage** : conteneur privé `photos`. Les images sont servies par l’application via `/photos/<nom>`; elles ne sont pas rendues publiques directement dans Blob.
- **Azure Key Vault** : coffre `kvtravel64a853243da34d00`, qui contient `database-url` et `flask-secret-key`.
- **Identité managée** : Container Apps utilise cette identité pour lire les secrets Key Vault et accéder au stockage Blob. Elle reçoit les rôles `Key Vault Secrets User` sur le coffre et `Storage Blob Data Contributor` sur le compte de stockage.
- **Azure Container Registry** : héberge l’image Docker; l’identité managée de l’application a le rôle `AcrPull`.

Le secret `database-url` contient l’URL complète de connexion PostgreSQL, donc ses identifiants. `SECRET_KEY` et `DATABASE_URL` sont fournis au conteneur sans être inscrits dans le code de l’application. Ne pas afficher ni partager les valeurs des secrets.

## Ce qu’il reste à faire

- Vérifier sur l’instance Azure la création et la lecture d’une destination, puis le téléversement et l’affichage d’une photo.
- Conserver les preuves d’exécution réussie des workflows et configurer la protection de la branche `main` dans GitHub.
