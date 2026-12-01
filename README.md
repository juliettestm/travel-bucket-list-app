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

L’application exige `DATABASE_URL` et utilise le pilote Psycopg pour PostgreSQL. La configuration Compose fournit cette variable automatiquement à l’application. Les identifiants par défaut de Compose sont réservés au développement local : ne les réutilisez pas sur Azure.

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

Pour l’instant, les photos sont enregistrées dans le système de fichiers du conteneur de l’application. Elles ne sont pas persistantes si ce conteneur est recréé. Azure Blob Storage n’est pas encore intégré.

## Fichiers du projet liés à Docker et PostgreSQL

| Fichier | Rôle |
| --- | --- |
| `Dockerfile` | Construit l’image de l’application Python et la démarre avec Gunicorn. |
| `docker-compose.yml` | Lance l’application et PostgreSQL, attend que la base soit prête et monte le volume persistant. |
| `requirements.txt` | Déclare Flask, Flask-SQLAlchemy, Gunicorn et le pilote Psycopg. |
| `main.py` | Configure la connexion PostgreSQL via `DATABASE_URL` et initialise les tables. |
| `.dockerignore` | Exclut notamment les environnements Python locaux et les données locales du contexte de construction. |
| `.github/workflows/ci.yml` | Construit l’application Docker et lance les tests avec PostgreSQL sur chaque push et pull request. |
| `models.py` | Décrit les modèles de données des destinations et de leurs photos. |
| `routes.py` | Gère les pages, les destinations et les téléversements actuels de photos. |
| `tests/test_app.py` | Contient les tests automatisés de l’application. |

## Travail restant pour Azure

La configuration Docker actuelle sert aux tests locaux. Le dossier d’infrastructure `travel-bucket-list-infra` contient actuellement Terraform pour créer un groupe de ressources; il ne déploie pas encore les services ci-dessous.

1. **Base Azure** : créer Azure Database for PostgreSQL, configurer réseau et TLS, puis fournir son `DATABASE_URL` à l’application comme secret Azure.
2. **Photos** : intégrer Azure Blob Storage dans les routes d’ajout, de modification et de suppression des photos. Les photos ne doivent plus dépendre du disque du conteneur.
3. **Hébergement** : publier l’image dans Azure Container Registry et déployer l’application, par exemple dans Azure Container Apps avec une adresse publique.
4. **Infrastructure et déploiement** : compléter Terraform et le workflow CI pour créer les ressources Azure, publier l’image dans Azure Container Registry et déployer l’application. Le workflow actuel vérifie les tests, mais ne déploie pas encore.
5. **Préparation à la production** : gérer les secrets (dont la clé Flask), les migrations de schéma, les sauvegardes, la journalisation et les contrôles d’accès.
