# Personal Performance Tracker

[![CI](https://github.com/babacarmoussakane19-rgb/performance-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/babacarmoussakane19-rgb/performance-tracker/actions/workflows/ci.yml)

Application de suivi d'habitudes et d'analyse de progression personnelle.

L'objectif est de dépasser la simple liste de cases à cocher : chaque activité devient une donnée
mesurable, progression partielle comprise. L'application en tire des séries (*streaks*), des scores
de régularité, des tendances et des rapports hebdomadaires et mensuels.

![Tableau de bord](docs/screenshots/dashboard.png)

| Analyses | Suivi sur téléphone (thème sombre) |
|---|---|
| ![Analyses](docs/screenshots/analytics.png) | <img src="docs/screenshots/tracking-mobile.png" alt="Suivi quotidien sur téléphone" width="280"> |

*Les captures montrent des données d'exemple générées. L'application est livrée sans aucune donnée.
Son interface est en anglais.*

## Objectifs du projet

- Suivre ses habitudes et ses objectifs au quotidien.
- Mesurer sa régularité et ses performances, pas seulement ce qui est fait ou non.
- Visualiser sa progression et la comparer d'une période à l'autre.
- Repérer les tendances et les habitudes qui demandent plus d'attention.

## Fonctionnalités

- **Habitudes** de cinq types (oui/non, quantité, durée, nombre, note sur 10) et quatre rythmes :
  tous les jours, certains jours, plusieurs fois par semaine, ou un total par semaine. Catégories,
  couleurs, icônes, archivage et restauration.
- **Suivi quotidien** avec progression partielle (45 minutes sur 60 comptent pour 75 %), notes et
  accès à tous les jours passés. La base garantit une seule saisie par habitude et par jour.
- **Séries** recalculées à partir de l'historique. Un jour de repos ne les interrompt jamais, et la
  journée en cours non plus tant qu'elle n'est pas terminée.
- **Tableau de bord** : régularité sur 26 semaines, habitudes du jour, productivité de la semaine et
  observations.
- **Analyses** de la semaine, du mois, de 7, 30 ou 90 jours ou d'une période libre, au global et par
  habitude. Chaque graphique peut s'afficher en tableau.
- **Rapports** pour chaque semaine et chaque mois terminés, avec export PDF.
- **Objectifs** (totaux, séries, cibles récurrentes) avec étapes et date d'atteinte estimée.
- **Observations** issues de règles fixes, par exemple une régularité en baisse. Un lien entre deux
  habitudes est présenté comme une association, jamais comme une cause.
- **Comptes** avec mots de passe hachés (Argon2id), cookies de session `httpOnly` et données isolées
  par utilisateur.
- Thèmes clair et sombre, sur ordinateur, tablette et téléphone.

Une comparaison ne s'affiche que si l'historique est suffisant. Sinon, l'application explique
pourquoi.

### Limites actuelles

- Les rappels n'apparaissent que si l'application est ouverte dans un onglet du navigateur.
- Un mot de passe oublié ne peut pas être réinitialisé : l'application n'envoie pas d'e-mails.
- Le blocage des connexions échouées est propre à chaque processus de l'API
  (voir [Déploiement](docs/DEPLOYMENT.md)).

## Technologies

| Partie | Choix |
|---|---|
| API | Python 3.10+, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Base de données | PostgreSQL 14+ |
| Interface | React 19, TypeScript strict, Vite, Tailwind CSS 4, shadcn/ui, Recharts, TanStack Query, React Hook Form, Zod |
| Tests | Pytest, Vitest |
| Livraison | Docker Compose, nginx, GitHub Actions |

## Architecture

```text
performance-tracker/
├── backend/
│   ├── app/
│   │   ├── api/        # Routes HTTP
│   │   ├── services/   # Cas d'usage, accès aux données
│   │   ├── domain/     # Règles métier pures : scores, séries, objectifs
│   │   ├── models/     # Tables SQLAlchemy
│   │   └── schemas/    # Validation des entrées et des sorties
│   ├── alembic/        # Migrations
│   └── test/
├── frontend/src/
│   ├── features/       # Une page par dossier
│   ├── components/     # Composants partagés et graphiques
│   └── api/            # Client et types générés depuis l'API
├── docs/
└── scripts/
```

Les règles de calcul ne dépendent ni de la base ni du Web, ce qui permet de les tester directement.
Les scores, le schéma de la base et les choix techniques sont expliqués dans
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (en anglais).

## Installation

### Avec Docker

```powershell
copy .env.example .env      # puis renseigner POSTGRES_PASSWORD et JWT_SECRET
docker compose up --build
```

L'application est sur http://localhost:8080. Les migrations s'appliquent automatiquement.

### Sans Docker

Il faut Python 3.10+, Node.js 22.12+ et PostgreSQL 14+. Les commandes sont pour PowerShell, depuis
la racine du dépôt.

**1. Base de données.** Sous Windows, si PostgreSQL est installé, ce script lance une instance
séparée sur le port 5433, sans mot de passe et sans toucher à l'instance existante :

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev-db.ps1 start   # ou : stop, status
```

Avec un autre PostgreSQL, créer les bases `performance_tracker` et `performance_tracker_test`, puis
indiquer leur adresse dans `DATABASE_URL` et `TEST_DATABASE_URL`.

**2. API**, sur http://localhost:8000 (documentation interactive sur `/docs`) :

```powershell
python -m venv .venv
.venv\Scripts\pip install -r backend\requirements-dev.txt
copy backend\.env.example backend\.env      # puis renseigner JWT_SECRET
cd backend
..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python -m uvicorn app.main:app --reload
```

**3. Interface**, dans un second terminal :

```powershell
cd frontend
npm install
npm run dev
```

Ouvrir http://localhost:5173 et créer un compte.

## Configuration

Variables de `backend/.env` :

| Variable | Requise | Rôle |
|---|---|---|
| `DATABASE_URL` | oui | `postgresql+psycopg2://utilisateur:motdepasse@hote:port/base` |
| `JWT_SECRET` | oui | Signe les sessions, 32 caractères au minimum |
| `ACCESS_TOKEN_MINUTES` | non | Durée d'une session, 7 jours par défaut |
| `COOKIE_SECURE` | non | `true` par défaut. `false` uniquement en HTTP sur localhost |
| `CORS_ORIGINS` | non | Utile seulement si l'interface est servie depuis une autre origine |

## Développement

| Tâche | Commande | Depuis |
|---|---|---|
| Tests de l'API | `..\.venv\Scripts\python -m pytest` | `backend` |
| Vérification du code | `..\.venv\Scripts\python -m ruff check .` | `backend` |
| Mise en forme | `..\.venv\Scripts\python -m ruff format .` | `backend` |
| Nouvelle migration | `..\.venv\Scripts\python -m alembic revision --autogenerate -m "..."` | `backend` |
| Tests de l'interface | `npm test` | `frontend` |
| Vérification, mise en forme, build | `npm run lint`, `npm run format`, `npm run build` | `frontend` |
| Export du schéma de l'API | `.venv\Scripts\python scripts\export-openapi.py` | racine |
| Génération des types TypeScript, après l'export | `npm run gen:api` | `frontend` |

Les tests de l'API utilisent une vraie base PostgreSQL, construite par les migrations, et chaque test
est annulé à la fin. Ils refusent toute base dont le nom ne se termine pas par `_test`.

À chaque pull request, GitHub Actions lance les tests et les vérifications, construit les images
Docker et démarre l'application complète.

## État du projet

La version 1 est fonctionnelle : tout ce qui figure dans *Fonctionnalités* est implémenté. Le détail
du travail est dans le [journal de développement](docs/DEVELOPMENT_LOG.md) (en anglais).

### Prochaines étapes

- Réinitialisation du mot de passe par e-mail, puis rappels par e-mail ou notification.
- Export de toutes ses données.
- Plusieurs séances d'une même habitude dans la journée.
- Module d'intelligence artificielle : questions en langage naturel, recommandations, prédictions.
  L'architecture le prévoit, mais rien n'est encore développé.
