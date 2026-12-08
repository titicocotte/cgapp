# CGDB - Gestion d'association

Application de gestion d'association (club, association sportive ou culturelle) écrite en Python avec [NiceGUI](https://nicegui.io/) et PostgreSQL.

## Fonctionnalités

- **Tableau de bord** : visualisation de la saison active et raccourcis vers les modules principaux.
- **Familles & membres** : CRUD complet des familles et des membres (coordonnées, contacts d'urgence, notes médicales).
- **Adhésions** : gestion des adhésions saisonnières (tarif appliqué, certificat médical).
- **Inscriptions** : inscription des membres aux activités, suivi des effectifs par activité, détail des inscrits.
- **Configuration** : gestion des saisons, des activités et de leurs tarifs, ainsi que des règles de remises automatiques.
- **Remises** : gestion des remises manuelles et automatiques par famille ou par membre, avec bilan financier.

## Prérequis

- [PostgreSQL](https://www.postgresql.org/) installé et en cours d'exécution (local ou distant).
- [Python](https://www.python.org/) 3.10+ avec `pip` et `venv`.
- Une base de données nommée `CGDB` créée sur votre instance PostgreSQL.

## Installation rapide

### 1. Cloner le dépôt

```bash
git clone https://github.com/titicocotte/cgapp.git
cd cgdb_app
```

### 2. Créer et activer l'environnement virtuel

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Installer les dépendances

```powershell
pip install -r requirements.txt
```

### 4. Initialiser la base de données

Créez la base `CGDB` si elle n'existe pas :

```powershell
# Avec psql (ligne de commande PostgreSQL)
createdb -h localhost -U postgres CGDB
```

Puis appliquez le schéma SQL fourni :

```powershell
psql -h localhost -U postgres -d CGDB -f db/schema.sql
```

### 5. Configurer les variables d'environnement

Copiez le fichier d'exemple :

```powershell
copy .env.example .env
```

Éditez ensuite `.env` et renseignez votre mot de passe PostgreSQL :

```ini
PGHOST=localhost
PGPORT=5432
PGDATABASE=CGDB
PGUSER=postgres
PGPASSWORD=votre_vrai_mot_de_passe

PGPOOL_MIN_SIZE=1
PGPOOL_MAX_SIZE=10
PGPOOL_TIMEOUT=30.0
PGPOOL_MAX_IDLE=300.0
```

> ⚠️ Le fichier `.env` est ignoré par Git (`.gitignore`) et ne doit jamais être commité.

### 6. Lancer l'application

```powershell
python main.py
```

L'application démarre sur NiceGUI, généralement accessible à l'adresse :

**http://localhost:8080**

## Structure du projet

```
cgdb_app/
├── main.py                    # Point d'entrée NiceGUI (4 routes : /, /familles, /inscriptions, /configuration)
├── requirements.txt           # Dépendances Python
├── .env.example               # Exemple de configuration (à copier vers .env)
├── .gitignore                 # Fichiers et dossiers ignorés par Git
├── README.md                  # Ce fichier
│
├── db/
│   ├── connexion.py           # Pool de connexions psycopg_pool
│   └── schema.sql             # Schéma SQL d'initialisation de la base CGDB
│
├── pages/                     # Couche UI (NiceGUI)
│   ├── accueil.py             # Tableau de bord
│   ├── familles.py            # Point d'entrée page Familles (délègue à FamillePage)
│   ├── familles_page.py       # Classe FamillePage : état, UI, dialogues CRUD
│   ├── familles_ui.py         # Constantes de style et helpers purs (dates, tarifs)
│   ├── inscriptions.py        # Consultation des effectifs par activité
│   ├── configuration.py       # Saisons, activités, règles de remises
│   └── remises_dialogue.py    # Dialogue de gestion des remises (manuelles/automatiques)
│
├── services/                  # Couche métier + accès SQL
│   ├── activites_service.py
│   ├── adhesions_service.py
│   ├── familles_service.py
│   ├── inscriptions_service.py
│   ├── param_remises_service.py
│   ├── remises_service.py
│   └── saisons_service.py
│
├── utils/                     # Utilitaires et validation métier
│   ├── dates_fr.py            # Formatage/parsing date française (jj/mm/aaaa)
│   ├── param_remises.py       # Validation des règles de remise
│   └── remises.py             # Validation des remises (montants, types)
│
└── tests/                     # Tests unitaires (unittest)
    ├── test_param_remises.py
    └── test_remises_service.py
```

## Exécuter les tests unitaires

```powershell
python -m unittest discover -s tests -v
```

## Sécurité

- Aucun mot de passe n'est en dur dans le code source. Le mot de passe PostgreSQL doit impérativement être défini via la variable d'environnement `PGPASSWORD` (fichier `.env`).
- Le fichier `.env` est exclu du suivi Git via `.gitignore`.
- Toutes les requêtes SQL utilisent des paramètres paramétrés (pas de concaténation de chaînes) pour éviter les injections SQL.

## Licence

Ce projet est sous licence MIT.