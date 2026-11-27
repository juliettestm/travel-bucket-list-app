# Carnet de voyage collectif

## Introduction

Le Carnet de voyage collectif est une application web développée avec Python et Flask. Elle permet à une communauté de partager des destinations rêvées ou déjà visitées, de les retrouver sur une carte et de parcourir les idées des autres voyageurs.

Chaque destination peut contenir un pseudo, une couleur, une ville, un pays, une description et jusqu’à cinq photos. On peut modifier ou supprimer une destination depuis son formulaire d’édition.

## Fonctionnalités

- Affichage des destinations sur une carte du monde et sous forme de fiches.
- Filtres par statut (à visiter ou déjà visité) et par pseudo.
- Ajout, modification, suppression et marquage d’une destination comme visitée.
- Recherche automatique des coordonnées d’une ville.
- Ajout de cinq photos maximum par destination, de 5 Mo chacune (JPEG, PNG, GIF ou WebP).
- Couleurs attribuées aux pseudos pour les repérer sur la carte.

La carte utilise Leaflet et les tuiles OpenStreetMap. La recherche de villes utilise le service Nominatim ; ces fonctionnalités nécessitent une connexion Internet.

## Prérequis

- Python 3.8 ou plus récent.
- `pip`, fourni avec Python.
- Une connexion Internet pour la carte et la recherche de villes.

## Installer et lancer l’application avec Flask

Depuis PowerShell, placez-vous à la racine du dépôt :

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

Ouvrez ensuite <http://127.0.0.1:5000> dans votre navigateur. Le serveur lancé par `main.py` est le serveur de développement Flask ; il active le mode debug et convient au développement local, pas à une mise en production.

Si l’activation de l’environnement virtuel est bloquée par PowerShell, vous pouvez appeler directement son interpréteur :

```powershell
python -m pip install -r requirements.txt
python main.py
```

### Dépendances Python

Les dépendances déclarées dans `requirements.txt` sont :

- Flask 3.0.3 : application web et routage.
- Flask-SQLAlchemy 3.1.1 : accès à la base de données.

### Données et tests

La base SQLite est créée automatiquement par l’application dans `instance/travel.db`. Les photos ajoutées sont enregistrées dans `static/uploads/`. Ces données sont locales à l’installation et doivent être conservées séparément du code.

Pour lancer les tests depuis le dossier de l’application :

```powershell
python -m unittest discover -s tests -p test_app.py
```

## Composition du projet

| Fichier ou dossier | Rôle |
| --- | --- |
| `main.py` | Crée et configure l’application Flask, initialise SQLAlchemy et crée les tables de la base de données. Lance le serveur local lorsqu’on exécute ce fichier. |
| `routes.py` | Définit les pages et actions de l’application : accueil, ajout, modification, suppression, marquage comme visité, validation des données et recherche géographique. |
| `models.py` | Décrit les modèles SQLAlchemy `Destination` et `DestinationPhoto`, ainsi que leurs relations. |
| `requirements.txt` | Liste les dépendances Python installées avec `pip`. |
| `templates/base.html` | Structure HTML commune, navigation et pied de page. |
| `templates/index.html` | Affiche la carte, les filtres et les fiches des destinations. |
| `templates/add_destination.html` | Formulaire d’ajout ou de modification d’une destination, avec carte et gestion des photos. |
| `templates/dashboard.html` | Template de tableau de bord ; il n’est pas actuellement relié à une route de l’application. |
| `static/css/style.css` | Styles de la carte, des fiches, des formulaires et de la mise en page. |
| `static/uploads/` | Dossier où l’application enregistre les photos téléversées. |
| `instance/` | Dossier local utilisé par Flask pour la base SQLite créée au démarrage. |
| `tests/test_app.py` | Tests automatisés des routes, formulaires, validations et téléversements de photos. |
| `Dockerfile` et `.dockerignore` | Fichiers prévus pour la conteneurisation ; ils sont actuellement vides et ne permettent pas encore de construire l’image Docker. |
| `.github/workflows/ci.yml` | Emplacement prévu pour l’intégration continue ; le fichier est actuellement vide. |

## Travail restant : Docker et Azure

Le lancement Flask ci-dessus fonctionne en local. La conteneurisation et le déploiement Azure ne sont pas encore opérationnels :

1. **Dockeriser l’application** : compléter le `Dockerfile` et le `.dockerignore`, choisir un serveur adapté à la production, puis vérifier que la base et les photos restent disponibles entre les redémarrages du conteneur.
2. **Préparer Azure** : le projet d’infrastructure séparé `travel-bucket-list-infra` contient une configuration Terraform qui déclare actuellement un groupe de ressources, mais pas encore l’hébergement de l’application ni ses services de données.
3. **Connecter l’application aux services cloud** : définir la configuration par variables d’environnement, choisir l’hébergement du conteneur et remplacer les stockages locaux par des services persistants gérés sur Azure, par exemple une base de données et un stockage d’objets pour les photos.
4. **Automatiser le déploiement** : compléter le workflow GitHub Actions pour exécuter les tests, construire l’image et déployer l’application.
5. **Renforcer la préparation à la production** : désactiver le mode debug, protéger les secrets, prévoir sauvegardes et journalisation, et définir les contrôles d’accès avant d’exposer l’application sur Internet.
